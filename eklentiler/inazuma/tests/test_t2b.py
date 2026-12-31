"""inazuma T2B metin biçimi birim testleri (elle üretilmiş örneklerle)."""

from __future__ import annotations

import pytest
from conftest import load_plugin_module
from iebuild import build_t2b_text

from nxceviri.core.formats.base import FormatError
from nxceviri.core.translate import placeholders

PLUGIN = load_plugin_module().PLUGIN

SAMPLE = build_t2b_text(
    text_rows=[
        (0x11223344, 0, "Hello, <FUL:UNMEI>!\\nWelcome to [CG]Nagumohara[C]."),
        (0x11223344, 1, "Shared line"),
        (0x55667788, 0, "Shared line"),
        (0x99AABBCC, 0, "Variant A [$gaiji_system01]", 201),
        (0x99AABBCC, 0, "Variant B <PASSIVE_COLOR>+<VALUE>%[C]", 202),
        (0xAABBCCDD, 0, "[Substitute Player] [MF] ready"),
        (0xCCDDEEFF, 0, ""),
        (0xDDEEFF00, 0, None),
    ],
    noun_rows=[
        (0x10203040, 0, "Raimon Eleven"),
        (0x10203041, 0, ""),
    ],
)


def test_detect_accepts_en_t2b_and_rejects_others() -> None:
    assert PLUGIN.detect(
        "data/packs/ef8937b0b455c4978123aab7acccdf13.cpk>data/common/text/en/system_text.cfg.bin", SAMPLE[:64]
    )
    assert PLUGIN.detect("data/common/text/en/event/ev00_00010.cfg.bin", SAMPLE[:64])
    assert not PLUGIN.detect("data/common/text/ja/system_text.cfg.bin", SAMPLE[:64])
    assert not PLUGIN.detect("data/common/text/en/system_text.bin", SAMPLE[:64])
    assert not PLUGIN.detect("data/common/text/en/system_text.cfg.bin", b"RDBN" + b"\x00" * 60)
    assert not PLUGIN.detect("data/common/text/en/system_text.cfg.bin", b"\x00" * 8)


def test_round_trip_is_byte_identical() -> None:
    entries = PLUGIN.extract(SAMPLE)
    assert len(entries) == 7
    assert PLUGIN.inject(SAMPLE, {}) == SAMPLE
    assert PLUGIN.inject(SAMPLE, {e.key: e.source for e in entries}) == SAMPLE


def test_keys_and_control_codes() -> None:
    entries = PLUGIN.extract(SAMPLE)
    keys = [e.key for e in entries]
    assert keys == [
        "T:11223344:0",
        "T:11223344:1",
        "T:55667788:0",
        "T:99aabbcc:0:201",
        "T:99aabbcc:0:202",
        "T:aabbccdd:0",
        "N:10203040:0",
    ]
    # İlk satır: <FUL:UNMEI>, \n, [CG], [C]
    e0 = entries[0]
    assert e0.source == "Hello, ⟦1⟧!⟦2⟧Welcome to ⟦3⟧Nagumohara⟦4⟧."
    assert [c.raw for c in e0.codes] == [b"<FUL:UNMEI>", b"\\n", b"[CG]", b"[C]"]
    assert PLUGIN.movable_code(e0.codes[0]) is True
    assert PLUGIN.movable_code(e0.codes[1]) is False
    assert PLUGIN.movable_code(e0.codes[2]) is False
    assert PLUGIN.movable_code(e0.codes[3]) is False
    assert PLUGIN.paired_code(e0.codes[2]) == ("color", "open")
    assert PLUGIN.paired_code(e0.codes[3]) == ("color", "close")
    assert PLUGIN.paired_code(e0.codes[0]) is None

    # Variant A & B: [$gaiji_system01] serbest, <PASSIVE_COLOR> renk açılışı
    e3, e4 = entries[3], entries[4]
    assert PLUGIN.movable_code(e3.codes[0]) is True
    assert [c.raw for c in e4.codes] == [b"<PASSIVE_COLOR>", b"<VALUE>", b"[C]"]
    assert PLUGIN.movable_code(e4.codes[0]) is False
    assert PLUGIN.paired_code(e4.codes[0]) == ("color", "open")
    assert PLUGIN.movable_code(e4.codes[1]) is True
    assert PLUGIN.paired_code(e4.codes[2]) == ("color", "close")

    # Düz İngilizce köşeli parantezler kod değildir
    e5 = entries[5]
    assert e5.source == "[Substitute Player] [MF] ready"
    assert e5.codes == ()
    assert PLUGIN.forbids_newline(e5.key) is True


def test_inject_shared_string_only_changes_target_and_supports_turkish() -> None:
    out = PLUGIN.inject(
        SAMPLE,
        {
            "T:11223344:1": "Paylaşılan satır: çÇğĞıİöÖşŞüÜ",
            "N:10203040:0": "Raimon Onbiri",
        },
    )
    again = {e.key: e.source for e in PLUGIN.extract(out)}
    assert again["T:11223344:1"] == "Paylaşılan satır: çÇğĞıİöÖşŞüÜ"
    # Aynı havuz dizgesini paylaşan öteki satır bozulmamış olmalı!
    assert again["T:55667788:0"] == "Shared line"
    assert again["N:10203040:0"] == "Raimon Onbiri"
    # Tekrar değişikliksiz inject -> bayt bayt aynı
    entries = PLUGIN.extract(out)
    assert PLUGIN.inject(out, {e.key: e.source for e in entries}) == out


def test_inject_allows_reordered_codes_under_tolerate_reorder() -> None:
    # Serbest kodun yeri değiştiğinde tolerate_reorder altında yazılabilmeli
    reordered = "Hoş geldin ⟦3⟧Nagumohara⟦4⟧!⟦2⟧Merhaba, ⟦1⟧!"
    with placeholders.tolerate_reorder():
        out = PLUGIN.inject(SAMPLE, {"T:11223344:0": reordered})
    again = {e.key: e for e in PLUGIN.extract(out)}["T:11223344:0"]
    assert [c.raw for c in again.codes] == [b"[CG]", b"[C]", b"\\n", b"<FUL:UNMEI>"]


def test_inject_errors() -> None:
    # Eksik kontrol kodu
    with pytest.raises(FormatError) as exc1:
        PLUGIN.inject(SAMPLE, {"T:11223344:0": "Merhaba"})
    assert exc1.value.key == "T:11223344:0"

    # Gerçek satır sonu yasak
    with pytest.raises(FormatError) as exc2:
        PLUGIN.inject(SAMPLE, {"T:aabbccdd:0": "ilk\nikinci"})
    assert exc2.value.key == "T:aabbccdd:0"

    # Bilinmeyen anahtar
    with pytest.raises(FormatError):
        PLUGIN.inject(SAMPLE, {"T:deadbeef:0": "Yok"})

    # Bozuk dosya
    with pytest.raises(FormatError):
        PLUGIN.extract(b"BOZUK")


def test_path_language() -> None:
    assert PLUGIN.path_language("data/packs/x.cpk>data/common/text/en/menu_text.cfg.bin") == "en"
    assert PLUGIN.path_language("data/common/text/ja/event/ev01.cfg.bin") == "ja"
    assert PLUGIN.path_language("data/common/text/zh_hans/item_text.cfg.bin") == "zh-hans"
    assert PLUGIN.path_language("data/common/text/zh_hant/item_text.cfg.bin") == "zh-hant"
    assert PLUGIN.path_language("data/common/system/app_config.cfg.bin") is None
