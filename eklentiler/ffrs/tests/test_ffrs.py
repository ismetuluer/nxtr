"""ffrs eklentisi testleri. Gerçek oyun dosyası kullanılmaz; tüm örnekler elle üretilir.

Çalıştırma (depo kökünden): python -m pytest -q eklentiler/ffrs/tests
"""

from __future__ import annotations

import importlib.util
import io
import struct
import sys
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from nxceviri.core.archives.pak import build_patch_pak
from nxceviri.core.formats.base import FormatError

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_ffrs", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

PLUGIN = MODULE.PLUGIN
LOCRES_MOD = sys.modules["eklenti_ffrs.locres"]
OODLE_MOD = sys.modules["eklenti_ffrs.oodle"]
FONT_MOD = sys.modules["eklenti_ffrs.font"]
GRAFIK_MOD = sys.modules["eklenti_ffrs.grafik"]
PAK_MOD = sys.modules["eklenti_ffrs.pak_oodle"]


def _fstr(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    if all(ord(c) < 0x80 for c in text):
        raw = text.encode("ascii") + b"\x00"
        return struct.pack("<i", len(raw)) + raw
    raw = text.encode("utf-16-le") + b"\x00\x00"
    return struct.pack("<i", -(len(raw) // 2)) + raw


def _build_locres_v3(namespaces: list[tuple[str, list[tuple[str, str]]]]) -> bytes:
    strings: list[str] = []
    ref_counts: list[int] = []
    str_idx: dict[str, int] = {}
    body = bytearray()
    total = sum(len(recs) for _, recs in namespaces)
    body.extend(struct.pack("<II", total, len(namespaces)))
    for ns_i, (ns_name, recs) in enumerate(namespaces):
        body.extend(struct.pack("<I", 0x1000 + ns_i))
        body.extend(_fstr(ns_name))
        body.extend(struct.pack("<I", len(recs)))
        for k_i, (k_name, text) in enumerate(recs):
            if text not in str_idx:
                str_idx[text] = len(strings)
                strings.append(text)
                ref_counts.append(0)
            idx = str_idx[text]
            ref_counts[idx] += 1
            body.extend(struct.pack("<I", 0x2000 + k_i))
            body.extend(_fstr(k_name))
            body.extend(struct.pack("<Ii", 0x3000 + k_i, idx))
    str_off = 16 + 1 + 8 + len(body)
    out = bytearray(LOCRES_MOD.LOCRES_MAGIC)
    out.append(3)
    out.extend(struct.pack("<q", str_off))
    out.extend(body)
    out.extend(struct.pack("<I", len(strings)))
    for s, rc in zip(strings, ref_counts, strict=True):
        out.extend(_fstr(s))
        out.extend(struct.pack("<i", rc))
    return bytes(out)


def _rect_glyph(x0: int, y0: int, x1: int, y1: int) -> object:
    pen = TTGlyphPen(None)
    pen.moveTo((x0, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, y1))
    pen.lineTo((x0, y1))
    pen.closePath()
    return pen.glyph()


def _build_sample_ttf() -> bytes:
    """Türkçe ğ/Ğ/ı/İ/ş/Ş eksik, diğer harfleri ve cedilla'yı içeren minimal TrueType font."""
    fb = FontBuilder(1000, isTTF=True)
    glyph_order = [
        ".notdef",
        "space",
        "g",
        "G",
        "i",
        "I",
        "s",
        "S",
        "ccedilla",
        "Ccedilla",
        "odieresis",
        "Odieresis",
        "udieresis",
        "Udieresis",
        "acircumflex",
        "icircumflex",
        "ucircumflex",
        "cedilla",
    ]
    fb.setupGlyphOrder(glyph_order)
    cmap = {
        0x20: "space",
        ord("g"): "g",
        ord("G"): "G",
        ord("i"): "i",
        ord("I"): "I",
        ord("s"): "s",
        ord("S"): "S",
        ord("ç"): "ccedilla",
        ord("Ç"): "Ccedilla",
        ord("ö"): "odieresis",
        ord("Ö"): "Odieresis",
        ord("ü"): "udieresis",
        ord("Ü"): "Udieresis",
        ord("â"): "acircumflex",
        ord("î"): "icircumflex",
        ord("û"): "ucircumflex",
        0x00B8: "cedilla",
    }
    fb.setupCharacterMap(cmap)

    # 'i' glifi iki konturlu: gövde + üst nokta
    pen_i = TTGlyphPen(None)
    pen_i.moveTo((100, 0))
    pen_i.lineTo((200, 0))
    pen_i.lineTo((200, 500))
    pen_i.lineTo((100, 500))
    pen_i.closePath()
    pen_i.moveTo((100, 600))
    pen_i.lineTo((200, 600))
    pen_i.lineTo((200, 700))
    pen_i.lineTo((100, 700))
    pen_i.closePath()

    glyf: dict[str, object] = {
        ".notdef": _rect_glyph(50, 0, 450, 700),
        "space": TTGlyphPen(None).glyph(),
        "i": pen_i.glyph(),
        "cedilla": _rect_glyph(120, -180, 220, -20),
    }
    for name in glyph_order:
        if name not in glyf:
            top = 700 if name[0].isupper() else 500
            glyf[name] = _rect_glyph(50, 0, 450, top)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({name: (550, 50) for name in glyph_order})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "TestSE", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    buf = io.BytesIO()
    fb.font.save(buf)
    return buf.getvalue()


class _MemStorage:
    def __init__(self, data: bytes) -> None:
        self._data = data

    @property
    def size(self) -> int:
        return len(self._data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


class _MemGame:
    def __init__(self, files: dict[str, bytes]) -> None:
        self._files = files
        self.files = tuple(sorted(files))

    def open(self, path: str) -> _MemStorage:
        return _MemStorage(self._files[path])


def test_locres_round_trip_and_turkish_inject() -> None:
    sample = _build_locres_v3(
        [
            (
                "ST_Menu",
                [
                    ("Title", "New Game"),
                    ("Rich", "<text>Press</> {Button} for {Count}|plural(one=turn,other=turns)"),
                    ("Empty", ""),
                ],
            )
        ]
    )
    assert PLUGIN.detect("FFRS/Content/Localization/Game/en/Game.locres", sample[:64])
    entries = PLUGIN.extract(sample)
    assert [e.key for e in entries] == ["ST_Menu/Title", "ST_Menu/Rich", "ST_Menu/Empty"]

    # Bayt bayt round-trip
    assert PLUGIN.inject(sample, {}) == sample
    assert PLUGIN.inject(sample, {e.key: e.source for e in entries}) == sample

    # Türkçe karakterle yazma ve geri okuma
    tr_text = "Yeni Oyun — ğĞıİşŞçÇöÖüÜâîû"
    patched = PLUGIN.inject(sample, {"ST_Menu/Title": tr_text})
    assert patched != sample
    re_entries = PLUGIN.extract(patched)
    assert re_entries[0].source == tr_text
    assert re_entries[1].source == entries[1].source


def test_locres_control_code_errors_and_hooks() -> None:
    sample = _build_locres_v3([("NS", [("K", "<text>Hit</> {Num}")])])
    entry = PLUGIN.extract(sample)[0]
    assert len(entry.codes) == 3
    assert PLUGIN.paired_code(entry.codes[0]) == ("rich", "open")
    assert PLUGIN.paired_code(entry.codes[1]) == ("rich", "close")
    assert PLUGIN.movable_code(entry.codes[2]) is True

    with pytest.raises(FormatError):
        PLUGIN.inject(sample, {"NS/K": "Kod silindi"})
    with pytest.raises(FormatError):
        PLUGIN.inject(sample, {"Bilinmeyen": "x"})


def test_path_language() -> None:
    assert PLUGIN.path_language("FFRS/Content/Localization/Game/en/Game.locres") == "en"
    assert PLUGIN.path_language("FFRS/Content/Localization/Game/ja/Game.locres") == "ja"
    assert PLUGIN.path_language("FFRS/Content/Localization/Game/zh-Hans/Game.locres") == "zh-hans"
    assert PLUGIN.path_language("random/file.bin") is None


def test_detect_excludes_engine_and_debug_locres() -> None:
    sample = _build_locres_v3([("NS", [("K", "Hello")])])
    head = sample[:64]
    assert PLUGIN.detect("FFRS/Content/Paks/FFRS-Switch.pak>FFRS/Content/Localization/Game/en/Game.locres", head)
    assert not PLUGIN.detect("FFRS/Content/Paks/FFRS-Switch.pak>Engine/Content/Localization/Engine/en/Engine.locres", head)
    assert not PLUGIN.detect(
        "FFRS/Content/Paks/FFRS-Switch.pak>Engine/Plugins/Online/OnlineSubsystem/Content/Localization/OnlineSubsystem/en/OnlineSubsystem.locres",
        head,
    )
    assert not PLUGIN.detect("FFRS/Content/Paks/FFRS-Switch.pak>FFRS/Content/Localization/DebugMenu/en/DebugMenu.locres", head)


def test_oodle_uncompressed_and_memset_blocks() -> None:
    # Uncompressed Kraken block: header 0x4C 0x06 + raw payload
    payload = b"Merhaba FFRS 0123456789"
    block = bytes([0x4C, 0x06]) + payload
    assert OODLE_MOD.decompress_kraken(block, len(payload)) == payload

    # Memset quantum: header 0x8C 0x06 + 3-byte quantum (1 << 18 | 0x3FFFF = 0x07FFFF) + byte 0x5A
    memset_block = bytes([0x8C, 0x06, 0x07, 0xFF, 0xFF, 0x5A])
    assert OODLE_MOD.decompress_kraken(memset_block, 128) == b"\x5a" * 128

    with pytest.raises(OODLE_MOD.OodleError):
        OODLE_MOD.decompress_kraken(b"\x00\x00", 16)


def test_pak_archive_open_and_patch_rebuild() -> None:
    orig_locres = _build_locres_v3([("NS", [("A", "Hello")])])
    pak_bytes = build_patch_pak("../../../", {"FFRS/Content/Localization/Game/en/Game.locres": orig_locres}, 7)
    game = _MemGame({"FFRS/Content/Paks/FFRS-Switch.pak": pak_bytes})

    fmt = PAK_MOD.FfrsPakArchive()
    arc = fmt.open(game, "FFRS/Content/Paks/FFRS-Switch.pak")
    member = "FFRS/Content/Localization/Game/en/Game.locres"
    assert member in arc.members()
    assert arc.read(member) == orig_locres

    new_locres = PLUGIN.inject(orig_locres, {"NS/A": "Merhaba"})
    rebuilt = fmt.rebuild({"FFRS/Content/Paks/FFRS-Switch.pak": {member: new_locres}}, game)
    patch_path = "FFRS/Content/Paks/FFRS-Switch_NXCeviri_P.pak"
    assert patch_path in rebuilt
    patch_game = _MemGame({patch_path: rebuilt[patch_path]})
    patch_arc = fmt.open(patch_game, patch_path)
    assert patch_arc.read(member) == new_locres


def test_font_patch_and_preview(tmp_path: Path) -> None:
    ttf = _build_sample_ttf()
    ufont = FONT_MOD.wrap_ufont(ttf)
    patched_ufont, added = FONT_MOD.patch_ufont(ufont)
    assert set(added) == {"ğ", "Ğ", "ı", "İ", "ş", "Ş"}

    unwrapped, trailing = FONT_MOD.unwrap_ufont(patched_ufont)
    assert trailing == b"\x00\x00\x00\x00"
    tt = TTFont(io.BytesIO(unwrapped))
    cmap = tt.getBestCmap() or {}
    for ch in FONT_MOD.TURKISH_REQUIRED:
        assert ord(ch) in cmap, f"Eksik harf: {ch}"

    prev = FONT_MOD.render_font_preview({"TestSE.ufont": patched_ufont}, tmp_path / "preview.png")
    assert prev.is_file() and prev.stat().st_size > 100


def test_uasset_bgra8_texture_decode() -> None:
    w, h = 4, 4
    # BGRA: (B=10, G=20, R=30, A=255) -> RGBA (30, 20, 10, 255)
    pixels = bytes([10, 20, 30, 255]) * (w * h)
    pf = b"PF_B8G8R8A8\x00"
    fake_uasset = (
        b"\x00" * 32
        + struct.pack("<iii", w, h, 1)
        + struct.pack("<i", len(pf))
        + pf
        + b"\x00" * 16
        + pixels
        + struct.pack("<iii", w, h, 1)
        + b"\x00" * 4
    )
    decoded = GRAFIK_MOD.decode_uasset_texture(fake_uasset)
    assert decoded is not None
    img, fmt_name, dw, dh = decoded
    assert (fmt_name, dw, dh) == ("PF_B8G8R8A8", 4, 4)
    assert img.getpixel((0, 0)) == (30, 20, 10, 255)

    # Geri kodlama (reencode) testi: (200, 100, 50, 255) yazıp geri oku
    from PIL import Image

    new_img = Image.new("RGBA", (4, 4), (200, 100, 50, 255))
    patched = GRAFIK_MOD.reencode_uasset_texture(fake_uasset, new_img)
    assert len(patched) == len(fake_uasset)
    re_dec = GRAFIK_MOD.decode_uasset_texture(patched)
    assert re_dec is not None
    assert re_dec[0].getpixel((0, 0)) == (200, 100, 50, 255)
