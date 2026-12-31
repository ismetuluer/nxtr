"""DEAD OR ALIVE Xtreme 3 Scarlet (doax3s) eklentisi için birim testleri (elle üretilmiş örneklerle)."""

from __future__ import annotations

import importlib.util
import struct
import sys
import types
import zlib
from pathlib import Path

import pytest
from PIL import Image

from nxceviri.core.formats.base import FormatError

PLUGIN_DIR = Path(__file__).resolve().parents[1]


def _load_pkg():
    pkg_name = "doax3s_test_pkg"
    if f"{pkg_name}.plugin" in sys.modules:
        return sys.modules[f"{pkg_name}.plugin"]
    pkg = types.ModuleType(pkg_name)
    pkg.__path__ = [str(PLUGIN_DIR)]
    sys.modules[pkg_name] = pkg
    spec = importlib.util.spec_from_file_location(f"{pkg_name}.plugin", PLUGIN_DIR / "plugin.py")
    assert spec
    assert spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"{pkg_name}.plugin"] = mod
    spec.loader.exec_module(mod)
    return mod


def _align16(n: int) -> int:
    return (n + 15) & ~15


def build_strpack(strings: list[str | None], pack_id: int = 3) -> bytes:
    """Elle üretilmiş küçük STRPACK (UTF-32LE) örneği. None = l=2 boş satır."""
    cnt = len(strings)
    offs_off = 0x60
    lens_off = offs_off + _align16(cnt * 4)
    data_start = lens_off + _align16(cnt * 4)

    offsets: list[int] = []
    lengths: list[int] = []
    body = bytearray()
    cur = data_start
    for s in strings:
        offsets.append(cur)
        if s is None:
            raw = b"\x00\x00"
            lengths.append(2)
        else:
            raw = (s + "\x00").encode("utf-32-le")
            lengths.append(len(raw))
        padded = raw + b"\x00" * (_align16(len(raw)) - len(raw))
        body.extend(padded)
        cur += len(padded)

    total = cur
    hdr = bytearray(0x60)
    hdr[0:8] = b"STRPACK\x00"
    struct.pack_into("<8I", hdr, 8, 0x00010000, 0x30, total, cnt, cnt, 0, offs_off, lens_off)
    hdr[0x30:0x3C] = b"string_pack\x00"
    struct.pack_into("<II", hdr, 0x40, 1, 0x30)
    struct.pack_into("<I", hdr, 0x50, pack_id)

    off_tbl = bytearray(_align16(cnt * 4))
    for i, o in enumerate(offsets):
        struct.pack_into("<I", off_tbl, i * 4, o)
    len_tbl = bytearray(_align16(cnt * 4))
    for i, length in enumerate(lengths):
        struct.pack_into("<I", len_tbl, i * 4, length)

    return bytes(hdr) + bytes(off_tbl) + bytes(len_tbl) + bytes(body)


def _compress_lnk_chunks(data: bytes) -> bytes:
    out = bytearray()
    for pos in range(0, len(data), 0x4000):
        chunk = data[pos : pos + 0x4000]
        comp = zlib.compress(chunk)
        if len(comp) < len(chunk) and len(comp) <= 0x7FFF:
            out.extend(struct.pack("<I", 0x8000 | len(comp)))
            out.extend(comp)
            pad = _align16(4 + len(comp)) - (4 + len(comp))
            out.extend(b"\x00" * pad)
        else:
            out.extend(struct.pack("<I", len(chunk)))
            out.extend(chunk)
            pad = _align16(4 + len(chunk)) - (4 + len(chunk))
            out.extend(b"\x00" * pad)
    return bytes(out)


def build_lnk_and_pkg(layer: str, magic: bytes, files: list[tuple[str, bytes, int, int, int]]) -> tuple[bytes, bytes]:
    """Elle üretilmiş küçük data_XX.lnk + package_data.bin çifti."""
    # files: (rel_path, content, hash_val, f1_type, f5_flags)
    align = 0x800
    cnt = len(files)
    hdr_sz = max(align, ((0x20 + cnt * 32) + align - 1) & ~(align - 1))
    records = []
    body = bytearray()
    cur = hdr_sz
    for _, content, _, _, _ in files:
        comp = _compress_lnk_chunks(content)
        records.append((cur, len(content), len(comp), 1))
        body.extend(comp)
        pad = ((len(comp) + align - 1) & ~(align - 1)) - len(comp)
        body.extend(b"\x00" * pad)
        cur += len(comp) + pad

    lnk = bytearray(hdr_sz)
    lnk[0:8] = magic.ljust(8, b"\x00")[:8]
    struct.pack_into("<3Q", lnk, 8, cnt, cur, align)
    for i, rec in enumerate(records):
        struct.pack_into("<4Q", lnk, 0x20 + i * 32, *rec)
    lnk_bytes = bytes(lnk) + bytes(body)

    # Build btif + pkginfo
    lnk_name = f"{layer}/data_{layer}.lnk".encode("ascii") + b"\x00"
    layer_tag = layer.encode("ascii") + b"\x00"
    file_names = bytearray()
    lnk_names = bytearray(layer_tag)
    entries_buf = bytearray()
    f9_id = 0x11223344 if layer == "00" else 0x496A9E96
    for idx, (rel, content, hval, f1, f5) in enumerate(files):
        name_off = len(file_names)
        file_names.extend(f"{layer}/{rel}".encode("ascii") + b"\x00")
        f3_off = len(lnk_names)
        lnk_names.extend(lnk_name)
        entries_buf.extend(
            struct.pack("<11I", hval, f1, name_off, f3_off, 0xFFFFFFFF, f5, len(content), 0, 0, f9_id, idx)
        )

    esz = len(entries_buf)
    nsz = esz + len(file_names)
    u2 = nsz + len(lnk_names)
    btif_raw = bytearray(0x30)
    btif_raw[0:8] = b"btif\x00\x00\x01\x00"
    struct.pack_into("<2I", btif_raw, 8, cnt, cnt)
    struct.pack_into("<4I", btif_raw, 0x20, esz, nsz, 12, u2)
    btif_raw.extend(entries_buf)
    btif_raw.extend(file_names)
    btif_raw.extend(lnk_names)
    btif_raw.extend(b"\xAA" * 96)  # 96-byte fixed tail
    btif_raw.extend(b"\x00" * (_align16(len(btif_raw)) - len(btif_raw)))

    sec0 = b"\x01" + b"\x00" * 15
    sec2 = b"\x12" + b"\x00" * 15
    sec3 = b"\x00" * 16
    sec4 = b"label\x00\x00\x00" + b"\x00" * 8
    sec5 = b"\x00" * 16
    o0 = 0x50
    o1 = o0 + len(sec0)
    o2 = o1 + len(btif_raw)
    o3 = o2 + len(sec2)
    o4 = o3 + len(sec3)
    o5 = o4 + len(sec4)
    total_pkg = o5 + len(sec5)
    pkg = bytearray(0x50)
    pkg[0:8] = b"pkginfo\x00"
    pkg[8:12] = b"\xff\x00\x01\x01"
    struct.pack_into("<4I", pkg, 0x0C, 0x30, total_pkg, 6, 6)
    struct.pack_into("<6I", pkg, 0x30, o0, o1, o2, o3, o4, o5)
    pkg_bytes = bytes(pkg) + sec0 + bytes(btif_raw) + sec2 + sec3 + sec4 + sec5
    return lnk_bytes, pkg_bytes


def build_g1n(cell_h: int = 42) -> bytes:
    """Elle üretilmiş küçük G1N (_N1G0000) font örneği (i, I, s, S, g, G, ç, Ç içerir; ğĞİşŞ eksik)."""
    donors = [" ", "i", "I", "s", "S", "g", "G", "ç", "Ç", "ö", "Ö", "ü", "Ü", "ı"]
    cmap = [0] * 65536
    cell_bytes = cell_h * ((cell_h + 1) // 2)
    meta = bytearray()
    pixels = bytearray()

    def make_glyph(ch: str, w: int) -> bytes:
        stride = (w + 1) // 2
        buf = bytearray(cell_bytes)
        # Draw simple recognizable shapes for donors
        def set_px(x: int, y: int, val: int = 15) -> None:
            if 0 <= x < w and 0 <= y < cell_h:
                bi = y * stride + (x // 2)
                if x % 2 == 0:
                    buf[bi] = (buf[bi] & 0x0F) | ((val & 0xF) << 4)
                else:
                    buf[bi] = (buf[bi] & 0xF0) | (val & 0xF)

        if ch in ("i", "ı"):
            if ch == "i":
                for y in range(4, 9):
                    for x in range(3, 8):
                        set_px(x, y)
            for y in range(13, 33):
                for x in range(3, 8):
                    set_px(x, y)
        elif ch == "I":
            for y in range(7, 33):
                for x in range(3, 8):
                    set_px(x, y)
        elif ch in ("s", "S", "g", "G", "ç", "Ç", "ö", "Ö", "ü", "Ü"):
            top = 7 if ch.isupper() else 13
            for y in range(top, 33):
                for x in range(3, w - 3):
                    if y in (top, top + 1, 31, 32) or x in (3, 4, w - 4, w - 5):
                        set_px(x, y)
            if ch in ("ç", "Ç"):
                for y in range(33, 39):
                    for x in range(w // 2 - 2, w // 2 + 2):
                        set_px(x, y)
            if ch in ("ö", "Ö", "ü", "Ü"):
                for y in range(2, 6):
                    for x in (6, 7, w - 8, w - 7):
                        set_px(x, y)
        return bytes(buf)

    for gid, ch in enumerate(donors):
        if gid > 0:
            cmap[ord(ch)] = gid
        w = 11 if ch in (" ", "i", "I", "ı") else 22
        goff = gid * cell_bytes
        meta.extend(struct.pack("<8BI", w, cell_h, 0, cell_h, w, 235, 0, cell_h, goff))
        pixels.extend(make_glyph(ch, w))

    pal = bytearray()
    for i in range(16):
        pal.extend(bytes([255, 255, 255, i * 17]))

    tbl_off = 0x64
    glyph_data_off = tbl_off + 65536 * 2 + len(meta)
    total_sz = glyph_data_off + len(pixels)
    hdr = bytearray(0x24)
    hdr[0:8] = b"_N1G0000"
    struct.pack_into("<7I", hdr, 8, total_sz, tbl_off, 16, glyph_data_off, 1, 1, tbl_off)
    cmap_bytes = struct.pack("<65536H", *cmap)
    return bytes(hdr) + bytes(pal) + cmap_bytes + bytes(meta) + bytes(pixels)


def build_kslt_rgba(name: str, img: Image.Image) -> bytes:
    """Elle üretilmiş küçük KSLT (TLSK3100, fmt=0 RGBA) örneği."""
    rgba = img.convert("RGBA").tobytes()
    w, h = img.size
    name_b = name.encode("ascii") + b"\x00"
    tex_offs_base = 0x40 + 0x38
    names_base = tex_offs_base + 0x14
    tex_off = names_base + len(name_b)
    tex_hdr = bytearray(0x48)
    struct.pack_into("<IHH", tex_hdr, 0, 0, w, h)
    struct.pack_into("<4I", tex_hdr, 0x0C, 1, 1, 1, 1)
    struct.pack_into("<I", tex_hdr, 0x1C, len(rgba))
    data_sz = (tex_off - 0x14) + len(tex_hdr) + len(rgba)
    hdr = bytearray(tex_offs_base)
    hdr[0:8] = b"TLSK3100"
    struct.pack_into("<2I", hdr, 8, 1, data_sz)
    off_entry = struct.pack("<I", tex_off) + b"\x00" * 16
    return bytes(hdr) + off_entry + name_b + bytes(tex_hdr) + rgba


class _MemStorage:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.size = len(data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


class _MemGame:
    def __init__(self, files: dict[str, bytes]) -> None:
        self._files = dict(files)
        self.files = dict(files)

    def open(self, path: str) -> _MemStorage:
        return _MemStorage(self._files[path])


def test_strpack_roundtrip_and_controls() -> None:
    mod = _load_pkg()
    plugin = mod.PLUGIN
    src_data = build_strpack([
        "^01~CYAN~You sent a gift.^01~DEFAULT~",
        None,
        "Press ^00~DECIDE~ to pay %d Zack Dollars.",
        "Türkçe: ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü",
    ])
    assert plugin.detect("00/data_00.lnk>message/usa/MES_SYSTEM_USA.bin", src_data[:64])
    assert not plugin.detect("00/data_00.lnk>message/usa/MES_SYSTEM_USA.bin", b"NOT_STRP")

    entries = plugin.extract(src_data)
    assert len(entries) == 3  # None (l=2 empty) skipped
    assert "⟦1⟧" in entries[0].source
    assert "⟦2⟧" in entries[0].source
    assert "⟦1⟧" in entries[1].source
    assert "⟦2⟧" in entries[1].source

    # Byte-for-byte round-trip
    rt = plugin.inject(src_data, {e.key: e.source for e in entries})
    assert rt == src_data

    # Modify one line
    tr = entries[0].source.replace("You sent a gift.", "Bir hediye gönderdin.")
    patched = plugin.inject(src_data, {entries[0].key: tr})
    assert patched != src_data
    entries2 = plugin.extract(patched)
    assert entries2[0].source == tr
    assert entries2[1].source == entries[1].source
    assert entries2[2].source == entries[2].source

    # Corrupt placeholder raises FormatError
    with pytest.raises(FormatError):
        plugin.inject(src_data, {entries[0].key: "Kodsuz metin"})


def test_archive_overlay_rebuild_to_layer06() -> None:
    mod = _load_pkg()
    plugin = mod.PLUGIN
    arch_fmt = plugin.archive_formats()[0]

    msg0 = build_strpack(["Hello island!", "Good morning."])
    msg_uncomp = build_strpack(["Option 1"])
    dummy_tmc = b"TMC\x00" + b"\x11" * 64
    lnk00, pkg00 = build_lnk_and_pkg(
        "00",
        b"b000",
        [
            ("message/usa/MES_ZACK_USA.bin", msg0, 0x12345678, 34, 0x40000000),
            ("message/usa/MES_OPTION_USA.bin", msg_uncomp, 0x87654321, 34, 0x00000000),
        ],
    )
    lnk06, pkg06 = build_lnk_and_pkg(
        "06", b"b083", [("character/HON/test.tmc", dummy_tmc, 0x5520AB87, 25, 0x40000000)]
    )

    game = _MemGame({
        "00/data_00.lnk": lnk00,
        "00/package_data.bin": pkg00,
        "06/data_06.lnk": lnk06,
        "06/package_data.bin": pkg06,
    })
    assert arch_fmt.detect("00/data_00.lnk", lnk00[:64])
    assert not arch_fmt.detect("06/data_06.lnk", lnk06[:64])

    reader = arch_fmt.open(game, "00/data_00.lnk")
    members = reader.members()
    assert "message/usa/MES_ZACK_USA.bin" in members
    assert reader.read("message/usa/MES_ZACK_USA.bin") == msg0

    # Rebuild puts change ONLY in 06/data_06.lnk + 06/package_data.bin (not 00/data_00.lnk!)
    msg1 = build_strpack(["Merhaba ada!", "Günaydın."])
    msg_opt1 = build_strpack(["Seçenek 1"])
    out_files = arch_fmt.rebuild(
        {
            "00/data_00.lnk": {
                "message/usa/MES_ZACK_USA.bin": msg1,
                "message/usa/MES_OPTION_USA.bin": msg_opt1,
            }
        },
        game,
    )
    assert set(out_files.keys()) == {"06/data_06.lnk", "06/package_data.bin"}

    # Verify f5==0 member is stored UNCOMPRESSED (is_comp==0) in data_06.lnk!
    new_lnk = out_files["06/data_06.lnk"]
    # Entry 0=test.tmc, 1=MES_OPTION_USA (sorted), 2=MES_ZACK_USA
    _off1, _u1, _c1, is_c1 = struct.unpack_from("<4Q", new_lnk, 0x20 + 1 * 32)
    _off2, _u2, _c2, is_c2 = struct.unpack_from("<4Q", new_lnk, 0x20 + 2 * 32)
    assert is_c1 == 0
    assert is_c2 == 1

    # Re-open with overlay applied
    patched_game = _MemGame({**game._files, **out_files})
    reader2 = arch_fmt.open(patched_game, "00/data_00.lnk")
    assert reader2.read("message/usa/MES_ZACK_USA.bin") == msg1
    assert reader2.read("message/usa/MES_OPTION_USA.bin") == msg_opt1
    assert reader2.read("character/HON/test.tmc") == dummy_tmc


def test_g1n_font_patch_adds_turkish_glyphs() -> None:
    mod = _load_pkg()
    g1n_font = mod.font

    raw = build_g1n(42)
    patched, added = g1n_font.patch_g1n_font(raw)
    assert set(added) >= {"ğ", "Ğ", "İ", "ş", "Ş"}

    # Verify newly written font can be parsed and has non-empty bitmaps for all 5 glyphs
    info = g1n_font.inspect_g1n(patched)
    for ch in ("ğ", "Ğ", "İ", "ş", "Ş"):
        assert info.has_char(ch), f"Missing {ch}"
        bmp = g1n_font.render_glyph(patched, ch)
        assert bmp is not None
        assert any(bmp.tobytes())


def test_kslt_extract_and_reinject_rgba() -> None:
    mod = _load_pkg()
    resim = mod.resim

    im0 = Image.new("RGBA", (16, 8), (200, 100, 50, 255))
    kslt = build_kslt_rgba("title_test", im0)
    textures = resim.extract_kslt(kslt)
    assert len(textures) == 1
    assert textures[0].name == "title_test"
    assert textures[0].image.tobytes() == im0.tobytes()

    im1 = Image.new("RGBA", (16, 8), (10, 20, 30, 255))
    kslt2 = resim.inject_kslt(kslt, {"title_test": im1})
    textures2 = resim.extract_kslt(kslt2)
    assert textures2[0].image.tobytes() == im1.tobytes()


def build_tss_sample(eng_texts: list[str]) -> bytes:
    """Elle üretilmiş küçük TSS (tss_data / tss_info) örneği."""
    records: list[bytes] = [b"\x01" + b"\x00" * 15]  # entry 0
    for txt in eng_texts:
        records.append(b"\x34" + b"\x00" * 15)  # meta1 (i%7==1)
        records.append(b"\x36" + b"\x00" * 15)  # meta2 (i%7==2)
        jp_raw = "日本語\x00".encode("utf-32-le")
        records.append(jp_raw + b"\x00" * (_align16(len(jp_raw)) - len(jp_raw)))  # JPN (3)
        en_raw = (txt + "\x00").encode("utf-32-le")
        records.append(en_raw + b"\x00" * (_align16(len(en_raw)) - len(en_raw)))  # ENG (4)
        for _ in range(3):
            records.append(jp_raw + b"\x00" * (_align16(len(jp_raw)) - len(jp_raw)))  # CHN/SCHN/KOR

    cnt = len(records)
    body_start = _align16(0x30 + cnt * 4)
    eoffs = []
    body = bytearray()
    cur = body_start
    for rec in records:
        eoffs.append(cur)
        body.extend(rec)
        cur += len(rec)
    sec0 = bytearray(body_start)
    sec0[0:8] = b"tss_info"
    sec0[8:12] = b"\xff\x00\x01\x01"
    struct.pack_into("<4I", sec0, 0x0C, 0x30, cur, cnt, cnt)
    struct.pack_into(f"<{cnt}I", sec0, 0x30, *eoffs)
    sec0.extend(body)

    sec1 = b"tss_item" + b"\x00" * 8
    o0 = 0x50
    o1 = o0 + len(sec0)
    total = o1 + len(sec1)
    hdr = bytearray(0x50)
    hdr[0:8] = b"tss_data"
    hdr[8:12] = b"\xff\x00\x01\x01"
    struct.pack_into("<4I", hdr, 0x0C, 0x30, total, 2, 2)
    struct.pack_into("<2I", hdr, 0x30, o0, o1)
    return bytes(hdr) + bytes(sec0) + sec1


def test_tss_roundtrip_and_dedup_inject() -> None:
    mod = _load_pkg()
    plugin = mod.PLUGIN

    raw = build_tss_sample([
        "日付２ ^01~YELLOW~EXTRA XP Bonus!^01~DEFAULT~",
        "日付２ ^01~YELLOW~EXTRA XP Bonus!^01~DEFAULT~",
        "^01~DEEPPINK~日付１ Update!^01~DEFAULT~ Santa Claus swimsuits!",
    ])
    assert plugin.detect("05/system/tss/HAC_P_ASABA_1.tss", raw[:64])
    assert not plugin.detect("00/system/tss/HAC_P_ASABA_1.tss", raw[:64])

    entries = plugin.extract(raw)
    assert len(entries) == 2  # 2 unique English strings (duplicate collapsed)
    assert "⟦1⟧" in entries[0].source
    assert "⟦2⟧" in entries[0].source

    # Byte-for-byte round-trip
    rt = plugin.inject(raw, {e.key: e.source for e in entries})
    assert rt == raw

    # Modify first unique entry -> updates BOTH duplicate slots!
    tr0 = entries[0].source.replace("EXTRA XP Bonus!", "EKSTRA TP Bonusu!")
    patched = plugin.inject(raw, {entries[0].key: tr0})
    entries2 = plugin.extract(patched)
    assert len(entries2) == 2
    assert entries2[0].source == tr0
    assert entries2[1].source == entries[1].source
