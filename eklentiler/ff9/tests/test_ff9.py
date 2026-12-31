"""FINAL FANTASY IX (Switch) eklentisi testleri. Gerçek oyun dosyası kullanılmaz; tüm örnekler elle üretilir.

Çalıştırma (depo kökünden): python -m pytest eklentiler/ff9/tests
"""

from __future__ import annotations

import importlib.util
import io
import sys
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_ff9", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None
assert SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN

from eklenti_ff9 import delta, font, mes  # noqa: E402

from nxceviri.core.formats.base import FormatError  # noqa: E402


def _make_minimal_ttf() -> bytes:
    """Türkçe ğ Ğ İ ş Ş harfleri eksik, temel Latin + kombine breve + cedilla içeren küçük TTF üretir."""
    glyphs = [
        ".notdef",
        "space",
        "g",
        "G",
        "i",
        "I",
        "s",
        "S",
        "dotlessi",
        "cedilla",
        "uni0306",  # combining breve
    ]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(glyphs)
    fb.setupCharacterMap(
        {
            0x20: "space",
            ord("g"): "g",
            ord("G"): "G",
            ord("i"): "i",
            ord("I"): "I",
            ord("s"): "s",
            ord("S"): "S",
            0x0131: "dotlessi",
            0x00B8: "cedilla",
            0x0306: "uni0306",
        }
    )

    def _rect(x0: int, y0: int, x1: int, y1: int):
        pen = TTGlyphPen(None)
        pen.moveTo((x0, y0))
        pen.lineTo((x1, y0))
        pen.lineTo((x1, y1))
        pen.lineTo((x0, y1))
        pen.closePath()
        return pen.glyph()

    def _i_glyph():
        pen = TTGlyphPen(None)
        # Gövde
        pen.moveTo((100, 0))
        pen.lineTo((200, 0))
        pen.lineTo((200, 500))
        pen.lineTo((100, 500))
        pen.closePath()
        # Üst nokta (ikinci kontur)
        pen.moveTo((100, 620))
        pen.lineTo((200, 620))
        pen.lineTo((200, 720))
        pen.lineTo((100, 720))
        pen.closePath()
        return pen.glyph()

    glyf_map = {
        ".notdef": _rect(0, 0, 500, 700),
        "space": _rect(0, 0, 0, 0),
        "g": _rect(50, -150, 450, 500),
        "G": _rect(50, 0, 550, 700),
        "i": _i_glyph(),
        "I": _rect(100, 0, 220, 700),
        "s": _rect(50, 0, 420, 500),
        "S": _rect(50, 0, 500, 700),
        "dotlessi": _rect(100, 0, 200, 500),
        "cedilla": _rect(150, -200, 250, -20),
        "uni0306": _rect(100, 560, 350, 660),
    }
    fb.setupGlyf(glyf_map)
    metrics = dict.fromkeys(glyphs, (600, 50))
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "TestFF9", "styleName": "Bold"})
    fb.setupOS2()
    fb.setupPost()
    buf = io.BytesIO()
    fb.font.save(buf)
    return buf.getvalue()


SAMPLE_MES = (
    "[LOADMES=MogNames][STRT=93,2][ZDNE]\n“Very quiet[SPED=2]...”[ENDN]"
    "[STRT=143,3][DGGR]\n“Mother[WAIT=20]!”[ENDN]"
    "[STRT=50,1]Türkçe ğĞıİşŞçÇöÖüÜ[ENDN]"
).encode()

SAMPLE_LOC_NAME = b"100:[STRT=22,1]Alexandria/Main Street[ENDN]\r\n1000:[STRT=22,1]Cleyra/Tree Roots[ENDN]\r\n"

SAMPLE_WARNING = b"\r\nHealth and Safety Notice\r\nPlease take breaks.\r\n"

SAMPLE_LOCALIZATION = (
    "KEY,English(US),English(UK),Japanese,Spanish,French,German,Italian\n"
    "Symbol,US,UK,JP,ES,FR,GR,IT\n"
    "Pause,pause_us_uk_jp_fr_gr,pause_us_uk_jp_fr_gr,pause_us_uk_jp_fr_gr,pause_es_it,pause_us_uk_jp_fr_gr,pause_us_uk_jp_fr_gr,pause_es_it\n"
    "Menu,Menu,Menu,メニュー,Menú,Menu,Menü,Menu\n"
    'SaveSlotHelp,"Saves to\\nSave Folder slot {0}.[ENDN]","Saves to\\nSave Folder slot {0}.[ENDN]",jp,es,fr,gr,it\n'
    "QuitGame,Quit Game,Quit Game,終了,Salir,Quitter,Beenden,Esci\n"
).encode()


def test_mes_round_trip_and_inject() -> None:
    entries = mes.extract_mes("field/485.mes", SAMPLE_MES)
    assert len(entries) == 3
    assert "⟦1⟧" in entries[0].source
    assert mes.inject_mes("field/485.mes", SAMPLE_MES, {e.key: e.source for e in entries}) == SAMPLE_MES
    assert mes.inject_mes("field/485.mes", SAMPLE_MES, {}) == SAMPLE_MES

    # Yalnızca ilk satırı değiştir
    tr0 = entries[0].source.replace("Very quiet", "Çok sessiz")
    out = mes.inject_mes("field/485.mes", SAMPLE_MES, {entries[0].key: tr0})
    assert "Çok sessiz".encode() in out
    assert b"Mother" in out
    # Geri okuyunca yeni metin gelmeli
    re_entries = mes.extract_mes("field/485.mes", out)
    assert "Çok sessiz" in re_entries[0].source
    assert re_entries[1].source == entries[1].source


def test_mes_rejects_broken_placeholder() -> None:
    entries = mes.extract_mes("field/485.mes", SAMPLE_MES)
    with pytest.raises(FormatError):
        mes.inject_mes("field/485.mes", SAMPLE_MES, {entries[0].key: "Kodsuz metin"})


def test_loc_name_round_trip_and_inject() -> None:
    entries = mes.extract_loc_name("location/loc_name.mes", SAMPLE_LOC_NAME)
    assert len(entries) == 2
    assert entries[0].key == "location/loc_name.mes#100"
    rebuilt = mes.inject_loc_name("location/loc_name.mes", SAMPLE_LOC_NAME, {e.key: e.source for e in entries})
    assert rebuilt == SAMPLE_LOC_NAME

    tr0 = entries[0].source.replace("Alexandria/Main Street", "İskenderiye/Ana Cadde")
    out = mes.inject_loc_name("location/loc_name.mes", SAMPLE_LOC_NAME, {entries[0].key: tr0})
    assert "100:[STRT=22,1]İskenderiye/Ana Cadde[ENDN]\r\n".encode() in out
    assert b"1000:[STRT=22,1]Cleyra/Tree Roots[ENDN]\r\n" in out


def test_warning_round_trip() -> None:
    entries = mes.extract_warning("title/warning", SAMPLE_WARNING)
    assert len(entries) == 1
    assert mes.inject_warning("title/warning", SAMPLE_WARNING, {e.key: e.source for e in entries}) == SAMPLE_WARNING


def test_localization_csv_skips_sprites_and_round_trips() -> None:
    entries = mes.extract_localization(SAMPLE_LOCALIZATION)
    keys = [e.key for e in entries]
    # Symbol ve Pause (sprite adı) atlanmalı
    assert "localization.txt#Symbol" not in keys
    assert "localization.txt#Pause" not in keys
    assert "localization.txt#Menu" in keys
    assert "localization.txt#SaveSlotHelp" in keys
    assert "localization.txt#QuitGame" in keys

    # Bayt-bayt round-trip
    assert mes.inject_localization(SAMPLE_LOCALIZATION, {e.key: e.source for e in entries}) == SAMPLE_LOCALIZATION
    assert mes.inject_localization(SAMPLE_LOCALIZATION, {}) == SAMPLE_LOCALIZATION

    # Değişiklik hem US hem UK sütununu güncellemeli, diğer satırları bayt-bayt korumalı
    out = mes.inject_localization(SAMPLE_LOCALIZATION, {"localization.txt#Menu": "Menü"})
    assert b"Menu,Men\xc3\xbc,Men\xc3\xbc," in out
    assert b"Pause,pause_us_uk_jp_fr_gr," in out


def test_mpc_1024_swap_is_involution() -> None:
    blob = b"A" * 1024 + b"M" * 2048 + b"Z" * 1024
    swapped = font.swap_mpc_ends(blob)
    assert swapped == b"Z" * 1024 + b"M" * 2048 + b"A" * 1024
    assert font.swap_mpc_ends(swapped) == blob


def test_ttf_font_patch_adds_missing_turkish_glyphs() -> None:
    orig_ttf = _make_minimal_ttf()
    patched_ttf, added = font.patch_ttf_bytes(orig_ttf)
    assert set(added) == set("ğĞİşŞ")

    tt = TTFont(io.BytesIO(patched_ttf))
    cmap = tt.getBestCmap()
    assert cmap is not None
    for ch in "ğĞİşŞ":
        assert ord(ch) in cmap, f"{ch} eksik!"
        gname = cmap[ord(ch)]
        assert gname in tt["glyf"]
        assert gname in tt["hmtx"].metrics


def test_aadl_delta_round_trip() -> None:
    orig = bytes((i * 37) % 256 for i in range(40_000))
    new = orig[:12_000] + b"TURKCE_YAMA_VERISI_" * 150 + orig[13_000:]
    d = delta.build_raw_delta(orig, new, probe=64, stride=512)
    assert len(d) < len(new) // 2
    assert delta.apply_aadl_delta(orig, d) == new


def test_plugin_detect_and_bad_data() -> None:
    assert PLUGIN.detect("Data/resources.assets", b"\x00" * 64)
    assert PLUGIN.detect("Data/globalgamemanagers", b"\x00" * 64)
    assert not PLUGIN.detect("Data/StreamingAssets/s1data11.bin", b"UnityFS")
    with pytest.raises(FormatError):
        PLUGIN.extract(b"NOT_A_VALID_ASSETS_FILE")
