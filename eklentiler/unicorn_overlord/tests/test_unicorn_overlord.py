"""Unicorn Overlord eklentisi testleri (elle üretilmiş küçük örneklerle)."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

from nxceviri.core.archives.cpk import CpkFile
from nxceviri.core.formats.base import FormatError


class _MemStorage:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.size = len(data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data

PLUGIN_DIR = Path(__file__).resolve().parent.parent


def _load_package():
    pkg_name = "unicorn_overlord_test_pkg"
    if pkg_name not in sys.modules:
        init_spec = importlib.util.spec_from_file_location(
            pkg_name,
            PLUGIN_DIR / "plugin.py",
            submodule_search_locations=[str(PLUGIN_DIR)],
        )
        assert init_spec is not None and init_spec.loader is not None
        pkg = importlib.util.module_from_spec(init_spec)
        pkg.__path__ = [str(PLUGIN_DIR)]
        sys.modules[pkg_name] = pkg
        init_spec.loader.exec_module(pkg)
    return sys.modules[pkg_name]


def _build_fmsb(strings: list[bytes]) -> bytes:
    count = len(strings)
    body = bytearray(b"FMSB")
    body += struct.pack("<IIIIIII", 0, 0x20, 0, 0, count, 3, 0)
    body += bytes(count * 8)
    for s in strings:
        body += s + b"\0"
    body += bytes((-len(body)) % 16)
    body += b"FEOC" + struct.pack("<III", 0, 0x10, 0)
    struct.pack_into("<I", body, 4, len(body) - 0x20 - 0x10)
    return bytes(body)


def _build_synthetic_ftex(width: int, height: int, fmt: int, raw_pixels: bytes, name: str = "SD_Test.nvt") -> bytes:
    """Elle üretilmiş küçük FTEX dosyası."""
    tex_hdr = bytearray(0x100)
    tex_hdr[0:4] = b".tex"
    struct.pack_into("<IIIIIIII", tex_hdr, 4, fmt, 1, width, height, 1, 1, 0x100, len(raw_pixels))
    nvt = bytes(tex_hdr) + raw_pixels

    ftx0 = bytearray(0x40)
    ftx0[0:4] = b"FTX0"
    struct.pack_into("<II", ftx0, 4, len(nvt), 0x40)
    chunk = bytes(ftx0) + nvt

    hdr = bytearray(0x80)
    hdr[0:4] = b"FTEX"
    struct.pack_into("<III", hdr, 4, len(chunk), 0x80, 1)
    name_b = name.encode("ascii")[:31]
    hdr[0x20 : 0x20 + len(name_b)] = name_b
    struct.pack_into("<I", hdr, 0x44, len(nvt))

    footer = b"FEOC" + struct.pack("<III", 0, 0x10, 0)
    return bytes(hdr) + chunk + footer


def _build_utf_table(table_name: str, columns: list[tuple[str, int, int]], rows: list[list[object]]) -> bytes:
    """Küçük maskesiz @UTF tablosu üretir (test CPK'sı için)."""
    # Basit: tüm sütunlar PER_ROW (0x50)
    str_pool = bytearray(b"<NULL>\0")
    str_cache: dict[str, int] = {"": 0}

    def add_str(s: str) -> int:
        if s in str_cache:
            return str_cache[s]
        off = len(str_pool)
        str_pool.extend(s.encode("utf-8") + b"\0")
        str_cache[s] = off
        return off

    name_off = add_str(table_name)
    col_defs = bytearray()
    fmts = {0: ">B", 2: ">H", 4: ">I", 6: ">Q"}
    row_len = 0
    for cname, storage, kind in columns:
        col_defs += struct.pack(">BI", storage | kind, add_str(cname))
        if storage == 0x50:
            row_len += 4 if kind == 0x0A else struct.calcsize(fmts[kind])

    row_bytes = bytearray()
    for r in rows:
        for (_, storage, kind), val in zip(columns, r, strict=True):
            if storage != 0x50:
                continue
            if kind == 0x0A:
                row_bytes += struct.pack(">I", add_str(str(val)))
            else:
                row_bytes += struct.pack(fmts[kind], int(val))

    rows_off = 24 + len(col_defs)
    str_off = rows_off + len(row_bytes)
    data_off = str_off + len(str_pool)
    head = struct.pack(">IIIIHHI", rows_off, str_off, data_off, name_off, len(columns), row_len, len(rows))
    body = head + bytes(col_defs) + bytes(row_bytes) + bytes(str_pool)
    return b"@UTF" + struct.pack(">I", len(body)) + body


def _build_synthetic_cpk(members: dict[str, bytes]) -> bytes:
    """Elle üretilmiş küçük CPK arşivi."""
    align = 2048
    toc_offset = 2048
    content_offset = 4096

    # İçerik bloğunu hizalı diz
    content = bytearray()
    toc_rows: list[list[object]] = []
    for idx, (path, blob) in enumerate(sorted(members.items())):
        pad = (-len(content)) % align
        content += bytes(pad)
        file_off = (content_offset + len(content)) - toc_offset
        folder, _, fname = path.rpartition("/")
        toc_rows.append([folder, fname, len(blob), len(blob), file_off, idx])
        content += blob

    toc_cols = [
        ("DirName", 0x50, 0x0A),
        ("FileName", 0x50, 0x0A),
        ("FileSize", 0x50, 0x04),
        ("ExtractSize", 0x50, 0x04),
        ("FileOffset", 0x50, 0x06),
        ("ID", 0x50, 0x04),
    ]
    toc_utf = _build_utf_table("CpkTocInfo", toc_cols, toc_rows)
    toc_chunk = struct.pack("<4sIQ", b"TOC ", 0, len(toc_utf)) + toc_utf
    assert len(toc_chunk) <= content_offset - toc_offset

    hdr_cols = [
        ("TocOffset", 0x50, 0x06),
        ("TocSize", 0x50, 0x06),
        ("ContentOffset", 0x50, 0x06),
        ("ContentSize", 0x50, 0x06),
        ("Files", 0x50, 0x04),
        ("Align", 0x50, 0x02),
        ("EnabledPackedSize", 0x50, 0x06),
        ("EnabledDataSize", 0x50, 0x06),
    ]
    total_sz = sum(len(b) for b in members.values())
    hdr_utf = _build_utf_table(
        "CpkHeader",
        hdr_cols,
        [[toc_offset, len(toc_chunk), content_offset, len(content), len(members), align, total_sz, total_sz]],
    )
    hdr_chunk = struct.pack("<4sIQ", b"CPK ", 0, len(hdr_utf)) + hdr_utf

    out = bytearray(content_offset)
    out[0 : len(hdr_chunk)] = hdr_chunk
    out[toc_offset : toc_offset + len(toc_chunk)] = toc_chunk
    out += content
    return bytes(out)


def test_fmsb_roundtrip_and_normalize():
    pkg = _load_package()
    plugin = pkg.PLUGIN
    assert plugin.name == "fmsb"
    assert plugin.unsupported_letters == ""

    raw = _build_fmsb([b"Hello #c(12)World#/c!", b"", b"##(START)", b"Save %s now."])
    assert plugin.detect("Unicorn_US.CPK>MsgSheet/Test.fms", raw[:64])

    entries = plugin.extract(raw)
    assert len(entries) == 2
    assert plugin.inject(raw, {e.key: e.source for e in entries}) == raw

    norm = plugin.normalize_text("Çağrı çöp üşütür Şeker İle Işık ĞÜÖÇ")
    assert "İ" not in norm and "ı" not in norm and "ğ" not in norm and "Ğ" not in norm and "ş" not in norm and "Ş" not in norm
    assert "ç" in norm and "Ç" in norm and "ö" in norm and "Ö" in norm and "ü" in norm and "Ü" in norm

    updated = plugin.inject(raw, {entries[0].key: "Merhaba ⟦1⟧Dünya⟦2⟧!"})
    re_entries = plugin.extract(updated)
    assert re_entries[0].source == "Merhaba ⟦1⟧Dünya⟦2⟧!"
    assert re_entries[1].source == entries[1].source

    with pytest.raises(FormatError):
        plugin.inject(raw, {entries[0].key: "Kod eksik!"})


def test_ftex_bc4_and_bc7_roundtrip():
    pkg = _load_package()
    ftex_mod = pkg.ftex

    # BC4: 64x64 -> 16x16 blocks * 8 bytes = 2048 bytes (Tegra aligned: gobs_x=2, bh=2 -> 2*2*512=2048)
    bc4_img = Image.new("L", (64, 64), 0)
    for y in range(16, 48):
        for x in range(20, 44):
            bc4_img.putpixel((x, y), 240)
    raw_bc4_pixels = ftex_mod.encode_bc4_swizzled(bc4_img)
    ftex_bytes = _build_synthetic_ftex(64, 64, ftex_mod.FMT_BC4, raw_bc4_pixels)
    parsed = ftex_mod.parse_ftex(ftex_bytes)
    assert len(parsed.pages) == 1
    assert ftex_mod.build_ftex(parsed, {}) == ftex_bytes

    decoded = ftex_mod.decode_page(parsed.pages[0])
    assert decoded.size == (64, 64)
    assert decoded.getpixel((30, 30))[0] > 200
    assert decoded.getpixel((2, 2))[0] < 20

    # BC7: 32x16 -> 8x4 blocks * 16 bytes -> Tegra aligned: gobs_x=2, bh=1 -> 2*1*512=1024
    bc7_img = Image.new("RGBA", (32, 16), (20, 40, 200, 255))
    raw_bc7_pixels = ftex_mod.encode_bc7_swizzled(bc7_img)
    ftex7 = _build_synthetic_ftex(32, 16, ftex_mod.FMT_BC7, raw_bc7_pixels)
    parsed7 = ftex_mod.parse_ftex(ftex7)
    assert ftex_mod.build_ftex(parsed7, {}) == ftex7
    dec7 = ftex_mod.decode_page(parsed7.pages[0])
    assert dec7.size == (32, 16)
    r, g, b, a = dec7.getpixel((10, 8))
    assert abs(r - 20) < 25 and abs(g - 40) < 25 and abs(b - 200) < 25 and a > 230


def test_cpk_ext_add_and_replace_members():
    pkg = _load_package()
    cpk_ext = pkg.cpk_ext

    orig_fms = _build_fmsb([b"Hello"])
    orig_cpk = _build_synthetic_cpk({"Debug/_Init.inc": b"INIT", "MsgSheet/UcSysMsg.fms": orig_fms})

    class FakeGame:
        files = ("Unicorn_US.CPK",)

        def open(self, path: str):
            assert path == "Unicorn_US.CPK"
            return _MemStorage(orig_cpk)

    arc = cpk_ext.UnicornCpkArchive()
    new_fms = _build_fmsb([b"Merhaba"])
    new_font = b"FTEX_DUMMY_FONT_DATA" * 8
    rebuilt = arc.rebuild(
        {"Unicorn_US.CPK": {"MsgSheet/UcSysMsg.fms": new_fms, "Font_4K/AlbertusNovaFont.ftx": new_font}},
        FakeGame(),
    )
    assert "Unicorn_US.CPK" in rebuilt

    reopened = CpkFile(_MemStorage(rebuilt["Unicorn_US.CPK"]), "Unicorn_US.CPK")
    assert reopened.read("MsgSheet/UcSysMsg.fms") == new_fms
    assert reopened.read("Font_4K/AlbertusNovaFont.ftx") == new_font
    # TOC satırları ASCII alfabetik sırada ve ID'ler sıralı olmalı (oyunun ikili araması için)
    toc_names = [
        f"{reopened.toc.get(r, 'DirName')}/{reopened.toc.get(r, 'FileName')}"
        for r in range(reopened.toc.row_count)
    ]
    toc_ids = [reopened.toc.get(r, "ID") for r in range(reopened.toc.row_count)]
    assert toc_names == ["Debug/_Init.inc", "Font_4K/AlbertusNovaFont.ftx", "MsgSheet/UcSysMsg.fms"]
    assert toc_ids == [0, 1, 2]
