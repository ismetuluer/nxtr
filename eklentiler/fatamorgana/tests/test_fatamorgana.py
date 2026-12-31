"""fatamorgana eklentisi için birim ve round-trip testleri (elle üretilmiş örneklerle)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import UnityPy

from nxceviri.core.formats.base import FormatError

PLUGIN_DIR = Path(__file__).resolve().parent.parent


def _load_plugin():
    pkg_name = "eklenti_test_fatamorgana"
    if pkg_name not in sys.modules:
        init_spec = importlib.util.spec_from_file_location(
            pkg_name,
            PLUGIN_DIR / "__init__.py" if (PLUGIN_DIR / "__init__.py").exists() else PLUGIN_DIR / "plugin.py",
            submodule_search_locations=[str(PLUGIN_DIR)],
        )
        assert init_spec is not None and init_spec.loader is not None
        pkg_mod = importlib.util.module_from_spec(init_spec)
        sys.modules[pkg_name] = pkg_mod
    spec = importlib.util.spec_from_file_location(
        f"{pkg_name}.plugin",
        PLUGIN_DIR / "plugin.py",
        submodule_search_locations=[str(PLUGIN_DIR)],
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"{pkg_name}.plugin"] = mod
    spec.loader.exec_module(mod)
    return mod.PLUGIN


def test_kirikiri_roundtrip_and_inject():
    _load_plugin()
    from eklenti_test_fatamorgana import kirikiri  # type: ignore[import-not-found]

    sample_ks = (
        "*start\r\n"
        ";Yorum satiri\r\n"
        '[title name="Chapter I: The Roses"]\r\n'
        '[SetSpeaker name="The Maid"]\r\n'
        "[tab]Welcome home, [w]Master.[l][r]\r\n"
        '[center_pos text="“My beloved [l]sister.”"]\r\n'
        '[hisout txt="A Turkish test: ğĞıİşŞçÇöÖüÜ."]\r\n'
        "[p]\r\n"
    ).encode("utf-8")

    entries = kirikiri.extract_ks("scenario", sample_ks)
    assert len(entries) >= 5
    sources = {e.key: e.source for e in entries}
    assert kirikiri.inject_ks("scenario", sample_ks, sources) == sample_ks

    # Tek satir degistir
    first_dialog = next(e for e in entries if "Welcome home" in e.source)
    assert "⟦1⟧" in first_dialog.source
    new_text = first_dialog.source.replace("Welcome home, ", "Hoş geldiniz, ").replace("Master.", "Efendim.")
    patched = kirikiri.inject_ks("scenario", sample_ks, {first_dialog.key: new_text})
    assert b"Ho\xc5\x9f geldiniz, [w]Efendim." in patched
    assert b'[SetSpeaker name="The Maid"]' in patched

    # Aynı satırda hem #T hem #L düzenlemesi (ör. [center_pos text="..."] + gövde) çakışmamalı
    both_ks = b'[center_pos text="My [l]sister."][hc]My [l]sister.[/hc][p]\r\n'
    both_entries = kirikiri.extract_ks("sc", both_ks)
    t_entry = next(e for e in both_entries if "#T1" in e.key)
    l_entry = next(e for e in both_entries if "#T" not in e.key)
    both_patched = kirikiri.inject_ks(
        "sc",
        both_ks,
        {
            t_entry.key: "Kız [l]kardeşim.".replace("[l]", "⟦1⟧"),
            l_entry.key: l_entry.source.replace("My ", "Benim ").replace("sister.", "kardeşim."),
        },
    )
    re_both = {e.key: e.source for e in kirikiri.extract_ks("sc", both_patched)}
    assert re_both[t_entry.key] == "Kız ⟦1⟧kardeşim."
    assert "Benim ⟦3⟧kardeşim." in re_both[l_entry.key]

    # Kontrol kodu bozulursa FormatError
    with pytest.raises(FormatError):
        kirikiri.inject_ks("scenario", sample_ks, {first_dialog.key: "Kodsuz metin"})


def test_csv_tables_roundtrip_and_inject():
    _load_plugin()
    from eklenti_test_fatamorgana import kirikiri  # type: ignore[import-not-found]

    sys_csv = (
        "ID,表示文字列,表示文字列\r\n"
        "7039104,ファタモルガーナの館,The House in Fata Morgana\r\n"
        "7946880,はい,Yes\r\n"
    ).encode("utf-8")

    entries = kirikiri.extract_csv("SystemMessageData", sys_csv, col_index=2)
    assert [e.source for e in entries] == ["The House in Fata Morgana", "Yes"]
    assert kirikiri.inject_csv("SystemMessageData", sys_csv, {e.key: e.source for e in entries}, col_index=2) == sys_csv

    patched = kirikiri.inject_csv("SystemMessageData", sys_csv, {entries[1].key: "Üç"}, col_index=2)
    assert "7946880,はい,Üç\r\n".encode("utf-8") in patched
    re_entries = kirikiri.extract_csv("SystemMessageData", patched, col_index=2)
    assert [e.source for e in re_entries] == ["The House in Fata Morgana", "Üç"]

    # Çoklu kolon CSV (ChapterMenuData col 6 başlık + col 8 özet)
    ch_csv = (
        "ID,a,b,c,d,jp,en,jpd,end\r\n"
        "1,,,, ,序章,Awakening,説明,You find Yourself...\r\n"
    ).encode("utf-8")
    ch_entries = kirikiri.extract_csv("ChapterMenuData#4", ch_csv, col_index=(6, 8))
    assert [e.key for e in ch_entries] == ["ChapterMenuData#4#R1", "ChapterMenuData#4#R1#C8"]
    assert kirikiri.inject_csv("ChapterMenuData#4", ch_csv, {e.key: e.source for e in ch_entries}, col_index=(6, 8)) == ch_csv
    ch_patched = kirikiri.inject_csv(
        "ChapterMenuData#4",
        ch_csv,
        {"ChapterMenuData#4#R1": "Uyanış", "ChapterMenuData#4#R1#C8": "Kendinizi buluyorsunuz..."},
        col_index=(6, 8),
    )
    re_ch = {e.key: e.source for e in kirikiri.extract_csv("ChapterMenuData#4", ch_patched, col_index=(6, 8))}
    assert re_ch == {"ChapterMenuData#4#R1": "Uyanış", "ChapterMenuData#4#R1#C8": "Kendinizi buluyorsunuz..."}


def test_plugin_detect_and_invalid():
    plugin = _load_plugin()
    assert plugin.detect("Data/resources.assets", b"\x00" * 64)
    assert plugin.detect("Data/sharedassets10.assets", b"\x00" * 64)
    assert not plugin.detect("Data/sharedassets1.assets", b"\x00" * 64)
    assert not plugin.detect("Data/level0", b"\x00" * 64)

    with pytest.raises(FormatError):
        plugin.extract(b"not a valid unity assets file")


def test_tmp_font_patch_and_preview():
    _load_plugin()
    import struct
    from PIL import Image, ImageDraw
    from eklenti_test_fatamorgana import font  # type: ignore[import-not-found]

    # Elle küçük TMP_FontAsset MonoBehaviour ve 256x256 Alpha8 atlas üret
    atlas = Image.new("L", (256, 256), 0)
    d = ImageDraw.Draw(atlas)
    # i, I, s, S, g, G, A, B, C için küçük kutular çiz
    sample_chars = [ord("A"), ord("B"), ord("C"), ord("g"), ord("G"), ord("i"), ord("I"), ord("s"), ord("S"), ord("ç"), ord("Ç")]
    glyphs_bytes = bytearray()
    for idx, code in enumerate(sample_chars):
        px = 10 + (idx % 6) * 30
        py = 20 + (idx // 6) * 40
        d.rectangle((px, py, px + 14, py + 22), fill=220)
        if code == ord("i"):
            d.rectangle((px + 4, py, px + 10, py + 5), fill=220)
            d.rectangle((px + 4, py + 6, px + 10, py + 8), fill=0)
            d.rectangle((px + 4, py + 9, px + 10, py + 22), fill=220)
        unity_y = float(py)
        glyphs_bytes.extend(struct.pack("<Iffffffff", code, float(px), unity_y, 14.0, 22.0, 1.0, 22.0, 16.0, 1.0))

    fname = b"TestFont SDF"
    header = bytearray(28) + struct.pack("<I", len(fname)) + fname + b"\x00" * 16 + struct.pack("<I", len(sample_chars))
    raw_mb = bytes(header) + bytes(glyphs_bytes) + b"\x00" * 64

    res = font.patch_tmp_font_object(raw_mb, atlas)
    assert res is not None
    new_mb, new_atlas, added = res
    assert set(added) == {"ğ", "Ğ", "ı", "İ", "ş", "Ş"}

    # Yeniden oku ve 6 harfin eklendiğini doğrula
    parsed = font.parse_tmp_monobehaviour(new_mb)
    assert parsed is not None
    codes = {g.code for g in parsed[2]}
    for ch in "ğĞıİşŞ":
        assert ord(ch) in codes

    prev = font.render_preview(parsed[2], new_atlas)
    assert prev.size[0] >= 400 and prev.size[1] == 130


def test_aadl_delta_roundtrip_and_subsdk9():
    _load_plugin()
    from eklenti_test_fatamorgana import delta  # type: ignore[import-not-found]

    # 256 KB sahte .assets verisi + ortasında küçük değişiklik
    orig = bytes((i * 37 + (i >> 8)) & 0xFF for i in range(256 * 1024))
    new = orig[:100_000] + b"TURKCE_YAMA_TEST_BLOKU_1234567890" + orig[100_033:]

    res = delta.shrink_romfs_file_to_delta(orig, new, "resources.assets")
    assert res is not None
    aadl, sha = res
    assert len(aadl) < len(new) // 10
    assert delta.apply_aadl_delta(orig, aadl) == new
    assert len(sha) == 64

    # Derlenmiş subsdk9 NSO dosyası mevcut ve NSO0 imzalı olmalı
    assert delta.SUBSDK9_PATH.is_file()
    assert delta.SUBSDK9_PATH.read_bytes()[:4] == b"NSO0"


def test_tmpro_ui_text_patch():
    _load_plugin()
    import struct
    from eklenti_test_fatamorgana import ui_text  # type: ignore[import-not-found]

    # 196 baytlık başlık (içinde CullStateChangedEvent) + "Voice" (5 bayt + 3 pad) + 32 bayt kuyruk
    prefix = b"\x00" * 40 + b"CullStateChangedEvent" + b"\x00" * (196 - 40 - len(b"CullStateChangedEvent"))
    tail = b"\xab\xcd" * 16
    raw = prefix + struct.pack("<I", 5) + b"Voice\x00\x00\x00" + tail

    patched = ui_text.patch_tmpro_monobehaviour(raw)
    assert patched is not None
    new_len = struct.unpack_from("<I", patched, 196)[0]
    new_str = patched[200 : 200 + new_len].decode("utf-8")
    assert new_str == "Konuşma"
    padded = (new_len + 3) & ~3
    assert patched[200 + padded :] == tail


def test_global_metadata_patch():
    _load_plugin()
    import struct
    from eklenti_test_fatamorgana import ui_text  # type: ignore[import-not-found]

    # Minimal geçerli IL2CPP v24 global-metadata.dat başlığı + 250..255 ve 445..447 ButtonCaption literalleri
    items: list[bytes] = [b""] * 450
    items[10] = b"Untouched"
    items[250] = b"Another"
    items[251] = b"Scroll"
    items[252] = b"Hide"
    items[253] = b"Prev"
    items[254] = b"Next"
    items[255] = b"Back"
    items[445] = b"Choose"
    items[446] = b"Voice Save"
    items[447] = b"Playback"
    data_blob = bytearray()
    table_blob = bytearray()
    for it in items:
        table_blob.extend(struct.pack("<II", len(it), len(data_blob)))
        data_blob.extend(it)
    lit_off = 32
    lit_data_off = lit_off + len(table_blob)
    header = struct.pack(
        "<IIIIIIII",
        0xFAB11BAF,
        24,
        lit_off,
        len(table_blob),
        lit_data_off,
        len(data_blob),
        0,
        0,
    )
    raw = header + bytes(table_blob) + bytes(data_blob)
    patched, count = ui_text.patch_global_metadata(raw)
    assert count == 9
    assert len(patched) > len(raw)

    # Yeni stringLiteralDataOffset üzerinden tüm literalleri geri oku
    new_data_off, new_data_sz = struct.unpack_from("<II", patched, 16)
    assert new_data_off + new_data_sz == len(patched)
    out_strings = []
    for i in (10, 250, 251, 252, 253, 254, 255, 445, 446, 447):
        l, d = struct.unpack_from("<II", patched, lit_off + i * 8)
        out_strings.append(patched[new_data_off + d : new_data_off + d + l].decode("utf-8"))
    assert out_strings == [
        "Untouched",
        "Diğer",
        "Gezin",
        "Gizle",
        "Önceki",
        "Sonraki",
        "Geri",
        "Seç",
        "Ses Kaydet",
        "Oynat",
    ]




