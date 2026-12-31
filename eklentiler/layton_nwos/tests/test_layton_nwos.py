"""layton_nwos eklentisi testleri. Gerçek oyun dosyası kullanılmaz; tüm örnekler elle üretilir.

Çalıştırma (uygulama klasöründen): python -m pytest eklentiler/layton_nwos/tests
"""

from __future__ import annotations

import importlib.util
import io
import struct
import sys
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from PIL import Image

from nxceviri.core.formats.base import FormatError

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_layton_nwos", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN


def _pack_fstr(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    if all(ord(c) < 128 for c in text):
        raw = text.encode("ascii") + b"\x00"
        return struct.pack("<i", len(raw)) + raw
    raw = text.encode("utf-16-le") + b"\x00\x00"
    return struct.pack("<i", -(len(raw) // 2)) + raw


def build_sample_textmaster(records: list[tuple[int, list[str]]]) -> bytes:
    """Elle üretilmiş küçük UE5 ZenPackage DA_TextMaster.uasset örneği."""
    hdr = bytearray(0x138)
    struct.pack_into("<I", hdr, 4, 0x138)  # header_size
    name = b"DA_TextMaster/Game/svn_data/Data/Master/DataAsset/DA_TextMaster"
    hdr[0x60 : 0x60 + len(name)] = name

    body = bytearray()
    body.extend(b"\x00\x03")
    body.extend(struct.pack("<I", len(records)))
    for tid, langs in records:
        assert len(langs) == 10
        body.extend(b"\x00\x17")
        body.extend(struct.pack("<Q", tid))
        for s in langs:
            body.extend(_pack_fstr(s))
    body.extend(b"\x00\x00\x00\x00")
    cooked_size = len(body)
    struct.pack_into("<Q", hdr, 0xD0, cooked_size)
    tail = struct.pack("<I", 0x9E2A83C1)
    return bytes(hdr) + bytes(body) + tail


SAMPLE_RECORDS: list[tuple[int, list[str]]] = [
    (
        1001,
        ["レイトン", "Hello World", "Hello World", "Bonjour", "Ciao", "Hallo", "Hola", "你好", "你好", "안녕"],
    ),
    (
        1002,
        [
            "パズル",
            'Press <img id="Abutton"/> to solve <color_red_01>{0}</> puzzles.',
            'Press <img id="Abutton"/> to solve <color_red_01>{0}</> puzzles.',
            "",
            "",
            "",
            "",
            "",
            "",
            "",
        ],
    ),
    (
        1003,
        ["空", "", "", "", "", "", "", "", "", ""],
    ),
    (
        1004,
        ["記号", "Café & naïve\nLine 2", "Café & naïve\nLine 2", "", "", "", "", "", "", ""],
    ),
]

SAMPLE_TM = build_sample_textmaster(SAMPLE_RECORDS)
TM_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch.utoc>L5LT_UE/Content/svn_data/Data/Master/DataAsset/DA_TextMaster.uasset"


def test_detect_and_extract_textmaster() -> None:
    assert PLUGIN.detect(TM_PATH, SAMPLE_TM[:64])
    assert not PLUGIN.detect("L5LT_UE/Content/Other.uasset", SAMPLE_TM[:64])
    assert not PLUGIN.detect(TM_PATH, b"NOT_A_VALID_ASSET")

    entries = PLUGIN.extract(SAMPLE_TM)
    assert [e.key for e in entries] == ["1001", "1002", "1004"]
    assert entries[0].source == "Hello World"
    assert "⟦1⟧" in entries[1].source and "⟦4⟧" in entries[1].source
    assert entries[2].source == "Café & naïve\nLine 2"


def test_round_trip_is_byte_identical() -> None:
    entries = PLUGIN.extract(SAMPLE_TM)
    assert PLUGIN.inject(SAMPLE_TM, {}) == SAMPLE_TM
    assert PLUGIN.inject(SAMPLE_TM, {e.key: e.source for e in entries}) == SAMPLE_TM


def test_inject_updates_en_us_and_en_gb_with_turkish_and_updates_header() -> None:
    out = PLUGIN.inject(SAMPLE_TM, {"1001": "Merhaba Dünya — ğĞıİşŞçÇöÖüÜ"})
    assert out != SAMPLE_TM
    # cooked_serial_size header alanı güncellenmiş olmalı
    hdr_sz = struct.unpack_from("<I", out, 4)[0]
    cooked_sz = struct.unpack_from("<Q", out, 0xD0)[0]
    assert cooked_sz == len(out) - hdr_sz - 4
    # Yeniden okuyunca yalnızca 1001 değişmiş olmalı
    entries = PLUGIN.extract(out)
    assert entries[0].source == "Merhaba Dünya — ğĞıİşŞçÇöÖüÜ"
    assert entries[1].source == PLUGIN.extract(SAMPLE_TM)[1].source
    assert entries[2].source == "Café & naïve\nLine 2"


def test_inject_rejects_broken_control_code_and_unknown_key() -> None:
    with pytest.raises(FormatError, match="kontrol kodu"):
        PLUGIN.inject(SAMPLE_TM, {"1002": "Kodlar silindi"})
    with pytest.raises(FormatError, match="bilinmeyen anahtar"):
        PLUGIN.inject(SAMPLE_TM, {"999999": "Bilinmeyen"})


def test_movable_and_paired_codes() -> None:
    entries = PLUGIN.extract(SAMPLE_TM)
    e1002 = entries[1]
    # Codes: <img id="Abutton"/>, <color_red_01>, {0}, </>
    assert PLUGIN.movable_code(e1002.codes[0]) is True
    assert PLUGIN.paired_code(e1002.codes[1]) == ("rich", "open")
    assert PLUGIN.movable_code(e1002.codes[2]) is True
    assert PLUGIN.paired_code(e1002.codes[3]) == ("rich", "close")


def test_iostore_roundtrip() -> None:
    iostore = importlib.import_module("eklenti_layton_nwos.iostore")
    # Küçük sentetik IoStore oluştur, oku, yama üret ve yeniden oku
    base_files = {
        "L5LT_UE/Content/svn_data/Data/Master/DataAsset/DA_TextMaster.uasset": SAMPLE_TM,
        "L5LT_UE/Content/Other/Dummy.uasset": b"DUMMY_DATA_1234",
    }
    utoc, ucas = iostore.build_synthetic_iostore(base_files)

    class _Mem:
        def __init__(self, b: bytes) -> None:
            self._b = b
            self.size = len(b)

        def read(self, offset: int, size: int) -> bytes:
            return self._b[offset : offset + size]

    reader = iostore.IoStoreReader(utoc, _Mem(ucas))
    assert set(reader.files) == set(base_files)
    assert reader.read_file("L5LT_UE/Content/Other/Dummy.uasset") == b"DUMMY_DATA_1234"

    patched_tm = PLUGIN.inject(SAMPLE_TM, {"1001": "Türkçe"})
    p_utoc, p_ucas = iostore.build_patch_iostore(
        reader, {"L5LT_UE/Content/svn_data/Data/Master/DataAsset/DA_TextMaster.uasset": patched_tm}
    )
    p_reader = iostore.IoStoreReader(p_utoc, _Mem(p_ucas))
    assert p_reader.read_file("L5LT_UE/Content/svn_data/Data/Master/DataAsset/DA_TextMaster.uasset") == patched_tm


def _make_sample_cff_otf() -> bytes:
    """ğ İ ş Ğ Ş harfleri eksik, temel Latin + ç ö ü ı Ç Ö Ü içeren küçük CFF/OTF font üretir."""
    fb = FontBuilder(1000, isTTF=False)
    glyph_names = [
        ".notdef",
        "g",
        "G",
        "s",
        "S",
        "i",
        "I",
        "c",
        "C",
        "ccedilla",
        "Ccedilla",
        "odieresis",
        "Odieresis",
        "dotlessi",
    ]
    fb.setupGlyphOrder(glyph_names)
    cmap = {
        ord("g"): "g",
        ord("G"): "G",
        ord("s"): "s",
        ord("S"): "S",
        ord("i"): "i",
        ord("I"): "I",
        ord("c"): "c",
        ord("C"): "C",
        ord("ç"): "ccedilla",
        ord("Ç"): "Ccedilla",
        ord("ö"): "odieresis",
        ord("Ö"): "Odieresis",
        ord("ı"): "dotlessi",
    }
    fb.setupCharacterMap(cmap)

    def box(x0: int, y0: int, x1: int, y1: int) -> object:
        pen = T2CharStringPen(600, None)
        pen.moveTo((x0, y0))
        pen.lineTo((x1, y0))
        pen.lineTo((x1, y1))
        pen.lineTo((x0, y1))
        pen.closePath()
        return pen.getCharString()

    def two_boxes(b1: tuple[int, int, int, int], b2: tuple[int, int, int, int]) -> object:
        pen = T2CharStringPen(600, None)
        for x0, y0, x1, y1 in (b1, b2):
            pen.moveTo((x0, y0))
            pen.lineTo((x1, y0))
            pen.lineTo((x1, y1))
            pen.lineTo((x0, y1))
            pen.closePath()
        return pen.getCharString()

    cs = {
        ".notdef": box(50, 0, 550, 700),
        "g": box(80, -150, 500, 500),
        "G": box(60, 0, 540, 700),
        "s": box(80, 0, 500, 500),
        "S": box(60, 0, 540, 700),
        "i": two_boxes((250, 0, 350, 500), (250, 580, 350, 680)),
        "I": box(250, 0, 350, 700),
        "c": box(80, 0, 500, 500),
        "C": box(60, 0, 540, 700),
        "ccedilla": two_boxes((80, 0, 500, 500), (240, -160, 340, -20)),
        "Ccedilla": two_boxes((60, 0, 540, 700), (240, -160, 340, -20)),
        "odieresis": two_boxes((80, 0, 500, 500), (150, 580, 230, 660)),
        "Odieresis": two_boxes((60, 0, 540, 700), (150, 760, 230, 840)),
        "dotlessi": box(250, 0, 350, 500),
    }
    fb.setupCFF(psName="TestLaytonFont", fontInfo={"FullName": "TestLaytonFont"}, charStringsDict=cs, privateDict={})
    fb.setupHorizontalMetrics(dict.fromkeys(glyph_names, (600, 60)))
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupNameTable({"familyName": "TestLaytonFont", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, sxHeight=500, sCapHeight=700)
    fb.setupPost()
    buf = io.BytesIO()
    fb.font.save(buf)
    return buf.getvalue()


def test_cff_ufont_patch_adds_missing_turkish_glyphs() -> None:
    font_mod = importlib.import_module("eklenti_layton_nwos.font")
    otf = _make_sample_cff_otf()
    ufont = font_mod.wrap_ufont(otf, b"\x01\x02\x03\x04")
    patched_ufont, added = font_mod.patch_ufont_bytes(ufont)
    assert set(added) >= {"ğ", "Ğ", "İ", "ş", "Ş"}
    patched_otf, trail = font_mod.unwrap_ufont(patched_ufont)
    assert trail == b"\x01\x02\x03\x04"
    tt = TTFont(io.BytesIO(patched_otf))
    cmap = tt.getBestCmap() or {}
    for ch in "ğĞİşŞ":
        assert ord(ch) in cmap


def test_texture_bgra_roundtrip() -> None:
    grafik = importlib.import_module("eklenti_layton_nwos.grafik")
    img = Image.new("RGBA", (8, 8), (10, 20, 30, 255))
    bgra = img.tobytes("raw", "BGRA")
    pf = b"PF_B8G8R8A8\x00"
    fake_uasset = (
        b"\x00" * 32
        + struct.pack("<ii", 8, 8)
        + b"\x00" * 4
        + struct.pack("<i", len(pf))
        + pf
        + bgra
        + struct.pack("<iii", 8, 8, 1)
        + b"\x00" * 16
    )
    dec = grafik.decode_uasset_texture(fake_uasset)
    assert dec is not None
    out_img, fmt, w, h = dec
    assert (fmt, w, h) == ("PF_B8G8R8A8", 8, 8)
    assert out_img.tobytes() == img.tobytes()

    new_img = Image.new("RGBA", (16, 16), (200, 100, 50, 255))
    patched = grafik.encode_uasset_texture(fake_uasset, new_img)
    assert len(patched) == len(fake_uasset)
    dec2 = grafik.decode_uasset_texture(patched)
    assert dec2 is not None
    assert dec2[0].getpixel((4, 4)) == (200, 100, 50, 255)


def test_font_patch_pak_roundtrip() -> None:
    pak_v12 = importlib.import_module("eklenti_layton_nwos.pak_v12")
    raw = b"TEST_UFONT_DATA"
    pak_bytes = pak_v12.build_font_patch_pak(
        {"L5LT_UE/Content/Data/Fonts/Test.ufont": raw},
        mount_point="../../../",
    )
    from nxceviri.core.archives.pak import PakFile

    class _Mem:
        def __init__(self, b: bytes) -> None:
            self._b = b
            self.size = len(b)

        def read(self, offset: int, size: int) -> bytes:
            return self._b[offset : offset + size]

    pf = PakFile(_Mem(pak_bytes), "test_P.pak")  # type: ignore[arg-type]
    assert pf.read("L5LT_UE/Content/Data/Fonts/Test.ufont") == raw
