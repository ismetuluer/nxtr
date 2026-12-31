"""Ace Attorney Investigations Collection (aai) eklentisi testleri.

Gerçek oyun dosyası kullanılmaz; tüm ikili örnekler ve fontlar elle üretilir.
Çalıştırma: python -m pytest eklentiler/aai/tests
"""

from __future__ import annotations

import base64
import importlib.util
import json
import struct
import sys
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from PIL import Image

from nxceviri.core.formats.base import ControlCode, FormatError

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_aai", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN

gk1 = MODULE.gk1
gk2 = MODULE.gk2
loc = MODULE.loc
font = MODULE.font
resim = MODULE.resim
delta = MODULE.delta


# --- Sentetik üreticiler ---


def build_gk1(entries: list[list[int]]) -> bytes:
    """Elle üretilmiş küçük GK1 ikili mesaj dosyası."""
    words: list[int] = [len(entries)]
    for idx, chunk in enumerate(entries):
        words.extend((idx, idx, 8 + idx, len(chunk)))
    for chunk in entries:
        words.extend(chunk)
    return struct.pack(f"<{len(words)}I", *words)


def _str_u32(text: str) -> list[int]:
    return [ord(c) for c in text]


def build_gk2(entries: list[list[int]], *, entry_size: int = 10, xor_key: int = 0x55AA) -> bytes:
    """Elle üretilmiş küçük GK2 ' TPS' ikili mesaj dosyası (8B veya 10B tablo)."""
    count = len(entries)
    data_start = 12 + count * entry_size
    payload = bytearray()
    table: list[tuple[int, int, int]] = []
    max_len = 0
    for idx, chunk in enumerate(entries):
        off = data_start + len(payload)
        wlen = len(chunk)
        max_len = max(max_len, wlen)
        table.append((off, wlen, 0xFFFFFFFF))
        enc = [(w ^ xor_key) for w in chunk] + [0 ^ xor_key]
        payload.extend(struct.pack(f"<{len(enc)}H", *enc))
    hdr = bytearray(b" TPS")
    hdr.extend(struct.pack("<HHHH", 0x0100, count, max_len, xor_key))
    for off, wlen, eid in table:
        if entry_size == 10:
            hdr.extend(struct.pack("<IHI", off, wlen, eid))
        else:
            hdr.extend(struct.pack("<HHI", off, wlen, eid))
    return bytes(hdr) + bytes(payload)


def _str_u16(text: str) -> list[int]:
    return [ord(c) for c in text]


def _rect_cs(x0: int, y0: int, x1: int, y1: int, width: int = 500) -> Any:
    pen = T2CharStringPen(width, None)
    pen.moveTo((x0, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, y1))
    pen.lineTo((x0, y1))
    pen.closePath()
    return pen.getCharString()


def build_synthetic_cff_font() -> bytes:
    """i, I, g, G, s, S, ç, Ç, ö, Ö, ü, Ü taşıyan ancak ğ Ğ ı İ ş Ş eksik küçük CFF OpenType fontu."""
    glyph_order = [
        ".notdef",
        "i",
        "I",
        "g",
        "G",
        "s",
        "S",
        "ccedilla",
        "Ccedilla",
        "odieresis",
        "Odieresis",
        "udieresis",
        "Udieresis",
    ]
    fb = FontBuilder(1000, isTTF=False)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(
        {
            ord("i"): "i",
            ord("I"): "I",
            ord("g"): "g",
            ord("G"): "G",
            ord("s"): "s",
            ord("S"): "S",
            ord("ç"): "ccedilla",
            ord("Ç"): "Ccedilla",
            ord("ö"): "odieresis",
            ord("Ö"): "Odieresis",
            ord("ü"): "udieresis",
            ord("Ü"): "Udieresis",
        }
    )

    def _i_cs() -> Any:
        pen = T2CharStringPen(320, None)
        # Gövde
        pen.moveTo((100, 0)); pen.lineTo((220, 0)); pen.lineTo((220, 520)); pen.lineTo((100, 520)); pen.closePath()
        # Nokta
        pen.moveTo((100, 640)); pen.lineTo((220, 640)); pen.lineTo((220, 760)); pen.lineTo((100, 760)); pen.closePath()
        return pen.getCharString()

    def _o_dots_cs(y_top: int, dot_y: int) -> Any:
        pen = T2CharStringPen(600, None)
        pen.moveTo((60, 0)); pen.lineTo((540, 0)); pen.lineTo((540, y_top)); pen.lineTo((60, y_top)); pen.closePath()
        pen.moveTo((140, dot_y)); pen.lineTo((260, dot_y)); pen.lineTo((260, dot_y + 130)); pen.lineTo((140, dot_y + 130)); pen.closePath()
        pen.moveTo((340, dot_y)); pen.lineTo((460, dot_y)); pen.lineTo((460, dot_y + 130)); pen.lineTo((340, dot_y + 130)); pen.closePath()
        return pen.getCharString()

    charstrings = {
        ".notdef": _rect_cs(50, 0, 450, 700, 500),
        "i": _i_cs(),
        "I": _rect_cs(100, 0, 260, 760, 360),
        "g": _rect_cs(50, -250, 550, 540, 600),
        "G": _rect_cs(50, 0, 750, 780, 800),
        "s": _rect_cs(50, 0, 470, 530, 520),
        "S": _rect_cs(50, 0, 600, 780, 650),
        "ccedilla": _rect_cs(50, -240, 500, 530, 550),
        "Ccedilla": _rect_cs(50, -260, 720, 780, 770),
        "odieresis": _o_dots_cs(530, 600),
        "Odieresis": _o_dots_cs(780, 840),
        "udieresis": _o_dots_cs(530, 600),
        "Udieresis": _o_dots_cs(780, 840),
    }
    fb.setupCFF(
        psName="SynthAAI",
        fontInfo={"FullName": "SynthAAI"},
        charStringsDict=charstrings,
        privateDict={"defaultWidthX": 500, "nominalWidthX": 0},
    )
    metrics = {g: (500, 50) for g in glyph_order}
    metrics["i"] = (320, 100)
    metrics["I"] = (360, 100)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupNameTable({"familyName": "SynthAAI", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    buf = BytesIO()
    fb.font.save(buf)
    return buf.getvalue()


# --- GK1 testleri ---


def test_gk1_round_trip_and_edit() -> None:
    raw = build_gk1(
        [
            # Baştaki kod + metin + satır içi bekleme + renk + sondaki bitiş kodu
            [0xFFFFFF, 0x08, 0, 1]
            + _str_u32("Hello ")
            + [0xFFFFFF, 0x05, 0x10]
            + _str_u32("world!\nPress ")
            + [0xFFFFFF, 0x29, 0x03]
            + _str_u32(" now.")
            + [0xFFFFFF, 0x03, 0],
            # Saf kontrol kodu girdisi (metin yok)
            [0xFFFFFF, 0x03, 0],
            # İkinci metin
            _str_u32("Objection!") + [0xFFFFFF, 0x03, 0],
        ]
    )
    entries = gk1.extract_gk1_asset("gk1_test", raw)
    assert [e.key for e in entries] == ["gk1|gk1_test|0000", "gk1|gk1_test|0002"]
    assert entries[0].source == "Hello ⟦1⟧world!\nPress ⟦2⟧ now."
    assert len(entries[0].codes) == 2
    assert not PLUGIN.movable_code(entries[0].codes[0])
    assert PLUGIN.movable_code(entries[0].codes[1])

    # Değişikliksiz round-trip bayt bayt aynı
    assert gk1.inject_gk1_asset("gk1_test", raw, {e.key: e.source for e in entries}) == raw
    assert gk1.inject_gk1_asset("gk1_test", raw, {}) == raw

    # Türkçe karakterli düzenleme + satır sonuna taşınan kontrol kodları (dogrula işaret metni biçimi)
    edited = gk1.inject_gk1_asset(
        "gk1_test",
        raw,
        {
            "gk1|gk1_test|0000": "NXTR-DOGRULAMA-1⟦1⟧⟦2⟧",
            "gk1|gk1_test|0002": "İtirazım var! ğşçöüâîû",
        },
    )
    assert edited != raw
    re_entries = gk1.extract_gk1_asset("gk1_test", edited)
    assert re_entries[0].source == "NXTR-DOGRULAMA-1⟦1⟧⟦2⟧"
    assert re_entries[1].source == "İtirazım var! ğşçöüâîû"


def test_gk1_rejects_broken_placeholder_and_malformed() -> None:
    raw = build_gk1([_str_u32("Wait") + [0xFFFFFF, 0x05, 8] + _str_u32("!") + [0xFFFFFF, 0x03, 0]])
    with pytest.raises(FormatError):
        gk1.inject_gk1_asset("gk1_test", raw, {"gk1|gk1_test|0000": "Kodsuz çeviri"})
    with pytest.raises(FormatError):
        gk1.parse_gk1_binary(b"\x01\x00\x00")


# --- GK2 testleri ---


@pytest.mark.parametrize("esz", [10, 8])
def test_gk2_round_trip_and_edit(esz: int) -> None:
    raw = build_gk2(
        [
            # İki diyalog sayfası + satır içi bekleme ve renk
            [0xE100, 0, 0xE101, 0xFFFF, 0x40, 0xE107, 2]
            + _str_u16("First box.")
            + [0xE108, 0x10]
            + _str_u16("\nLine two.")
            + [0xE102, 0xE100, 1, 0xE101, 1, 2]
            + [0xE041]
            + _str_u16("Use ")
            + [0xE2B0, 3]
            + _str_u16(" key.")
            + [0xE040, 0xE102],
            # Saf betik girdisi
            [0xE10E, 0xE199, 0, 0xE19C, 0xE121],
        ],
        entry_size=esz,
    )
    entries = gk2.extract_gk2_asset("sce0_test", raw)
    assert [e.key for e in entries] == ["gk2|sce0_test|0000|000", "gk2|sce0_test|0000|001"]
    assert entries[0].source == "First box.⟦1⟧\nLine two."
    assert entries[1].source == "Use ⟦1⟧ key.⟦2⟧"
    assert PLUGIN.movable_code(entries[1].codes[0])
    assert not PLUGIN.movable_code(entries[0].codes[0])

    # Bayt bayt round-trip
    assert gk2.inject_gk2_asset("sce0_test", raw, {e.key: e.source for e in entries}) == raw
    assert gk2.inject_gk2_asset("sce0_test", raw, {}) == raw

    # Tek sayfa değiştirme + satır sonuna taşınan kodlar (dogrula işaret metni biçimi)
    edited = gk2.inject_gk2_asset(
        "sce0_test",
        raw,
        {
            "gk2|sce0_test|0000|000": "NXTR-DOGRULAMA-1⟦1⟧",
            "gk2|sce0_test|0000|001": "⟦1⟧ tuşunu kullan: ğİşıçöü⟦2⟧",
        },
    )
    re_entries = gk2.extract_gk2_asset("sce0_test", edited)
    assert re_entries[0].source == "NXTR-DOGRULAMA-1⟦1⟧"
    assert re_entries[1].source == "⟦1⟧ tuşunu kullan: ğİşıçöü⟦2⟧"

    # Eski taramadan kalan sondaki eksik ardışık kodun otomatik tamamlanması
    recovered = gk2.inject_gk2_asset("sce0_test", raw, {"gk2|sce0_test|0000|001": "⟦1⟧ tuşunu kullan!"})
    re2 = gk2.extract_gk2_asset("sce0_test", recovered)
    assert re2[1].source == "⟦1⟧ tuşunu kullan!⟦2⟧"


def test_gk2_skips_japanese_leftovers_and_rejects_bad_data() -> None:
    raw = build_gk2([_str_u16("テスト") + [0xE106]])
    assert gk2.extract_gk2_asset("Backup", raw) == []
    assert gk2.extract_gk2_asset("sce_other", raw) == []
    with pytest.raises(FormatError):
        gk2.parse_gk2_tps(b"BAD!")


# --- Font yaması testi ---


def test_font_patch_adds_missing_turkish_and_renders_preview(tmp_path: Path) -> None:
    raw = build_synthetic_cff_font()
    missing_before = font.missing_turkish_chars(raw, font.TURKISH_BASIC)
    assert set(missing_before) == set("ğĞıİşŞ")

    patched, added = font.patch_otf_turkish(raw, font.TURKISH_BASIC)
    assert set(added) == set("ğĞıİşŞ")
    assert font.missing_turkish_chars(patched, font.TURKISH_BASIC) == ""

    # Yeniden açıp her harfin boş olmayan anahatla var olduğunu doğrula
    tt = TTFont(BytesIO(patched))
    cmap = tt.getBestCmap() or {}
    for ch in font.TURKISH_BASIC:
        assert ord(ch) in cmap

    preview = font.render_font_preview([("SynthAAI", patched)], tmp_path / "preview.png")
    assert preview.is_file()
    with Image.open(preview) as im:
        assert im.size[0] >= 1000 and im.size[1] >= 200


# --- Grafik & Catalog CRC yardımcıları testi ---


def test_catalog_crc_zero_preserves_length() -> None:
    rec = json.dumps({"m_Crc": 123456789, "m_BundleSize": 9999}).encode("utf-16-le")
    asm = b"Unity.ResourceManager"
    cls = b"UnityEngine.ResourceManagement.ResourceProviders.AssetBundleRequestOptions"
    blob = bytes([7, len(asm)]) + asm + bytes([len(cls)]) + cls + struct.pack("<I", len(rec)) + rec
    cat = json.dumps({"m_ExtraDataString": base64.b64encode(blob).decode("ascii")}).encode("utf-8")

    patched = resim.patch_catalog_crc_bytes(cat, {9999})
    assert len(patched) == len(cat)
    new_blob = base64.b64decode(json.loads(patched)["m_ExtraDataString"])
    assert len(new_blob) == len(blob)
    jstart = 1 + 1 + len(asm) + 1 + len(cls) + 4
    new_rec = json.loads(new_blob[jstart:].decode("utf-16-le"))
    assert new_rec["m_Crc"] == 0


def test_numbered_gap_report_and_changed_png_detection(tmp_path: Path) -> None:
    report = resim._numbered_gap_report(
        ["Situation_0_eng.png", "Situation_1_eng.png", "Situation_2_eng.png", "eft_mark02_eng.png", "eft_mark03_eng.png", "eft_mark05_eng.png"]
    )
    assert any("Kesintisiz" in l and "Situation_" in l for l in report)
    assert any("Atlama/boşluk" in l and "[4]" in l for l in report)

    gdir = tmp_path / resim.FOLDER_NAME
    (gdir / "orijinal").mkdir(parents=True)
    (gdir / "turkce").mkdir(parents=True)
    im1 = Image.new("RGBA", (8, 8), (10, 20, 30, 255))
    im2 = Image.new("RGBA", (8, 8), (200, 20, 30, 255))
    im1.save(gdir / "orijinal" / "a_eng.png")
    im1.save(gdir / "turkce" / "a_eng.png")
    im1.save(gdir / "orijinal" / "b_eng.png")
    im2.save(gdir / "turkce" / "b_eng.png")
    changed = resim.collect_changed_pngs(tmp_path)
    assert list(changed.keys()) == ["b_eng.png"]


# --- Eklenti sözleşmesi ve detect testi ---


def test_plugin_detect_and_hooks() -> None:
    assert PLUGIN.detect("Data/StreamingAssets/aa/Switch/gk1_scriptmessage_eng_assets_all_x.bundle", b"UnityFS\x00" + b"\x00" * 56)
    assert PLUGIN.detect("Data/StreamingAssets/aa/Switch/gk2_scriptmessage_eng_trial_assets_all_x.bundle", b"UnityFS\x00" + b"\x00" * 56)
    assert PLUGIN.detect("Data/StreamingAssets/aa/Switch/localization-string-tables-english(en)_assets_all_x.bundle", b"UnityFS\x00" + b"\x00" * 56)
    assert PLUGIN.detect("Data/resources.assets", b"\x00" * 64)
    assert not PLUGIN.detect("Data/StreamingAssets/aa/Switch/gk1_scriptmessage_jpn_assets_all_x.bundle", b"UnityFS\x00" + b"\x00" * 56)
    assert not PLUGIN.detect("Data/StreamingAssets/aa/Switch/gk1_bgm_assets_all_x.bundle", b"UnityFS\x00" + b"\x00" * 56)
    assert PLUGIN.path_language("Data/StreamingAssets/aa/Switch/gk1_scriptmessage_eng_assets_all_x.bundle") == "en"
    assert PLUGIN.unsupported_letters == ""
    assert PLUGIN.graphics.folder_name == "grafik_temizleme"
    assert PLUGIN.paired_code(ControlCode(b"<color=#FF0000>", "Renk başı")) == ("color", "open")
    assert PLUGIN.paired_code(ControlCode(b"</color>", "Renk sonu")) == ("color", "close")
    assert PLUGIN.movable_code(ControlCode(b"{0}", "Değişken"))


# --- AADL delta testleri ---


def test_aadl_raw_delta_round_trip() -> None:
    import random

    orig = random.Random(42).randbytes(256 * 1024)
    new = orig[:100_000] + (b"TURKCE_YAMA_" * 400) + orig[104_000:]
    aadl, _segs = delta.build_raw_delta(orig, new)
    assert len(aadl) < len(new) // 4
    assert delta.apply_aadl_delta(orig, aadl) == new


def test_aadl_unityfs_delta_round_trip() -> None:
    import lz4.block

    def _make_bundle(blocks_uncomp: list[bytes]) -> bytes:
        binfo = bytearray(16)  # 16B hash
        binfo.extend(struct.pack(">I", len(blocks_uncomp)))
        comp_blobs: list[bytes] = []
        for u in blocks_uncomp:
            c = lz4.block.compress(u, store_size=False)
            binfo.extend(struct.pack(">IIH", len(u), len(c), 0x0003))
            comp_blobs.append(c)
        # 1 adet sahte dir_info kaydı
        binfo.extend(struct.pack(">IQQI", 1, 0, sum(len(u) for u in blocks_uncomp), 4))
        binfo.extend(b"CAB-test\x00")
        bc = lz4.block.compress(bytes(binfo), store_size=False)
        prefix = b"UnityFS\x00" + struct.pack(">I", 6) + b"5.x.x\x00" + b"2021.3.0f1\x00"
        total = len(prefix) + 20 + len(bc) + sum(len(x) for x in comp_blobs)
        return prefix + struct.pack(">QIII", total, len(bc), len(binfo), 0x43) + bc + b"".join(comp_blobs)

    base_blocks = [bytes(((b * 71 + i * 19 + (i >> 7)) & 0xFF) for i in range(131072)) for b in range(12)]
    mod_blocks = list(base_blocks)
    mod_blocks[4] = bytes(((i * 53 + 9) & 0xFF) for i in range(131072))
    orig_b = _make_bundle(base_blocks)
    new_b = _make_bundle(mod_blocks)

    aadl, reused, newb = delta.build_unityfs_delta(orig_b, new_b)
    assert reused == 11 and newb == 1
    assert len(aadl) < len(new_b) // 3
    rebuilt = delta.apply_aadl_delta(orig_b, aadl)
    _, rb_blks, _ = delta._parse_unityfs(rebuilt)
    assert delta._decompress_unityfs_stream(rebuilt, rb_blks) == b"".join(mod_blocks)
