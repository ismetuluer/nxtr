"""Skyrim .strings/.dlstrings/.ilstrings ve Translate_*.txt biçim testleri."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

import pytest

from nxceviri.core.formats.base import FormatError

KLASOR = Path(__file__).resolve().parents[1]


def _load_plugin():
    if "eklenti_skyrim" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "eklenti_skyrim", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
        )
        assert spec is not None
        assert spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
    return sys.modules["eklenti_skyrim"].PLUGIN


def build_strings(items: list[tuple[int, str]], *, length_prefixed: bool = False) -> bytes:
    """Elle üretilmiş .strings (length_prefixed=False) veya .dlstrings/.ilstrings (True) kurar."""
    directory = bytearray()
    pool = bytearray()
    for sid, text in items:
        directory += struct.pack("<II", sid, len(pool))
        encoded = text.encode("utf-8") + b"\x00"
        if length_prefixed:
            pool += struct.pack("<I", len(encoded)) + encoded
        else:
            pool += encoded
    header = struct.pack("<II", len(items), len(pool))
    return bytes(header + directory + pool)


def build_translate_txt(lines: list[tuple[str, str]], *, encoding: str = "utf-32-le", crlf: bool = True) -> bytes:
    sep = "\r\n" if crlf else "\n"
    bom = b"\xff\xfe\x00\x00" if encoding == "utf-32-le" else b"\xff\xfe"
    body = sep.join(f"{k}\t{v}" for k, v in lines) + sep
    return bom + body.encode(encoding)


def test_strings_round_trip_and_inject() -> None:
    plugin = _load_plugin()
    raw = build_strings(
        [
            (0x00000001, "Iron Sword"),
            (0x00000002, ""),
            (0x0000000A, "Deals <mag> fire damage for <dur> seconds."),
            (0x0000000B, "Türkçe ığİöüşç"),
        ],
        length_prefixed=False,
    )
    assert plugin.detect("Data/Skyrim - Interface.bsa>strings/skyrim_english.strings", raw[:64])
    entries = plugin.extract(raw, {"source_path": "strings/skyrim_english.strings"})
    assert [e.key for e in entries] == ["00000001", "0000000a", "0000000b"]
    # Round-trip byte-identical
    assert plugin.inject(raw, {e.key: e.source for e in entries}) == raw
    assert plugin.inject(raw, {}) == raw

    # Inject translation
    out = plugin.inject(raw, {"00000001": "Demir Kılıç"})
    entries2 = plugin.extract(out, {"source_path": "strings/skyrim_english.strings"})
    assert entries2[0].source == "Demir Kılıç"
    assert entries2[1].source == entries[1].source
    assert entries2[2].source == "Türkçe ığİöüşç"


def test_dlstrings_and_ilstrings_round_trip_and_tags() -> None:
    plugin = _load_plugin()
    raw = build_strings(
        [
            (0x00000100, "<font face='$HandwrittenFont'><b>Hello</b> <Alias=Player>!</font>\n[pagebreak]\nSecond page"),
            (0x00000200, "Simple line"),
        ],
        length_prefixed=True,
    )
    assert plugin.detect("Data/Skyrim - Interface.bsa>strings/skyrim_english.dlstrings", raw[:64])
    entries = plugin.extract(raw, {"source_path": "strings/skyrim_english.dlstrings"})
    assert len(entries) == 2
    assert len(entries[0].codes) >= 5
    # Byte-identical round-trip
    assert plugin.inject(raw, {e.key: e.source for e in entries}) == raw

    # Reorder movable <Alias=Player> or keep tags intact
    tr = entries[0].source.replace("Hello", "Merhaba").replace("Second page", "İkinci sayfa")
    out = plugin.inject(raw, {"00000100": tr})
    entries2 = plugin.extract(out, {"source_path": "strings/skyrim_english.dlstrings"})
    assert "Merhaba" in entries2[0].source
    assert "İkinci sayfa" in entries2[0].source

    # Broken placeholder raises FormatError
    with pytest.raises(FormatError):
        plugin.inject(raw, {"00000100": "Missing all codes"})


def test_translate_txt_utf32_and_utf16_with_duplicates() -> None:
    plugin = _load_plugin()
    for enc in ("utf-32-le", "utf-16-le"):
        raw = build_translate_txt(
            [
                ("$NEW GAME", "NEW GAME"),
                ("$Download", "Download"),
                ("$Download", "Download Again"),
                ("$Turkish", "ığİöüşç"),
            ],
            encoding=enc,
            crlf=True,
        )
        assert plugin.detect("Data/Interface/Translate_ENGLISH.txt", raw[:64])
        entries = plugin.extract(raw, {"source_path": "Data/Interface/Translate_ENGLISH.txt"})
        assert [e.key for e in entries] == ["$NEW GAME", "$Download", "$Download#2", "$Turkish"]
        assert plugin.inject(raw, {e.key: e.source for e in entries}) == raw
        out = plugin.inject(raw, {"$NEW GAME": "YENİ OYUN", "$Download#2": "Tekrar İndir"})
        entries2 = plugin.extract(out, {"source_path": "Data/Interface/Translate_ENGLISH.txt"})
        assert entries2[0].source == "YENİ OYUN"
        assert entries2[1].source == "Download"
        assert entries2[2].source == "Tekrar İndir"

        # Newline forbidden in Translate_*.txt
        assert plugin.forbids_newline("$NEW GAME") is True
        assert plugin.forbids_newline("00000001") is False
        with pytest.raises(FormatError):
            plugin.inject(raw, {"$NEW GAME": "YENİ\nOYUN"})


def test_path_language_detection() -> None:
    plugin = _load_plugin()
    assert plugin.path_language("Data/Skyrim - Interface.bsa>strings/skyrim_english.strings") == "en"
    assert plugin.path_language("Data/Skyrim - Interface.bsa>strings/skyrim_french.dlstrings") == "fr"
    assert plugin.path_language("Data/Skyrim - Interface.bsa>strings/update_traditional.ilstrings") == "zh-hant"
    assert plugin.path_language("Data/Interface/Translate_ENGLISH.txt") == "en"
    assert plugin.path_language("Data/Interface/Translate_GERMAN.txt") == "de"
    assert plugin.path_language("Data/Interface/fontconfig.txt") is None


def test_corrupt_files_raise_format_error() -> None:
    plugin = _load_plugin()
    assert not plugin.detect("Data/foo.bin", b"RANDOM")
    with pytest.raises(FormatError):
        plugin.extract(b"\x01\x00", {"source_path": "strings/a_english.strings"})
    with pytest.raises(FormatError):
        plugin.extract(b"not a bom file", {"source_path": "Data/Interface/Translate_ENGLISH.txt"})
