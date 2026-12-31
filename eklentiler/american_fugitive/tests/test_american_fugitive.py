"""american_fugitive eklentisi testleri. Gerçek oyun dosyası kullanılmaz; örnek elle üretilir.

Çalıştırma (uygulama klasöründen): python -m pytest eklentiler/american_fugitive/tests
"""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

import pytest
from UnityPy.streams import EndianBinaryWriter

from nxceviri.core.formats.base import SOURCE_LANGUAGE, FormatError

# plugin.py, uygulamadaki gibi paket olarak yüklenir: yanındaki modüller `from . import i2` ile alınabilir.
KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_american_fugitive", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None
assert SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN


def _align4(n: int) -> int:
    return (n + 3) & ~3


def _w_bytes(b: bytes) -> bytes:
    return struct.pack("<i", len(b)) + b + b"\0" * (_align4(len(b)) - len(b))


def _w_str(s: str) -> bytes:
    return _w_bytes(s.encode("utf-8"))


def _build_i2_raw(
    terms: list[tuple[str, int, str, list[str], bytes, list[str]]],
    languages: list[tuple[str, str, int]],
) -> bytes:
    """American Fugitive I2Languages MonoBehaviour ham baytlarını üretir.

    TermData sırası: Term, TermType, Description, Languages, Flags, Languages_Touch.
    """
    out = bytearray(b"\0" * 28)  # m_GameObject(12), m_Enabled(4), m_Script(12)
    out += _w_str("I2Languages")
    out += struct.pack("<iii", 1, 0, 1)  # başlık alanları
    out += struct.pack("<i", len(terms))
    for name, ttype, desc, langs, flags, touch in terms:
        out += _w_str(name)
        out += struct.pack("<i", ttype)
        out += _w_str(desc)
        out += struct.pack("<i", len(langs)) + b"".join(_w_str(s) for s in langs)
        out += _w_bytes(flags)
        out += struct.pack("<i", len(touch)) + b"".join(_w_str(s) for s in touch)
    out += struct.pack("<iii", 0, 1, 0)  # terim sonrası ara alanlar
    out += struct.pack("<i", len(languages))
    for lang_name, lang_code, lang_flags in languages:
        out += _w_str(lang_name) + _w_str(lang_code) + bytes([lang_flags, 0, 0, 0])
    out += struct.pack("<ii", 0, 0)  # kuyruk
    return bytes(out)


def _build_serialized_file(raw_objects: list[tuple[int, bytes]]) -> bytes:
    """Tip ağacı olmayan (stripped) küçük bir Unity v22 SerializedFile üretir."""
    meta = EndianBinaryWriter(endian="<")
    meta.write_string_to_null("2018.4.20f1")
    meta.write_int(38)  # Switch
    meta.write_boolean(False)  # typetree yok
    meta.write_int(1)  # tek tip: MonoBehaviour (114)
    meta.write_int(114)
    meta.write_boolean(False)
    meta.write_short(-1)
    meta.write_bytes(b"\x01" * 16)
    meta.write_bytes(b"\xaa" * 16)

    data = EndianBinaryWriter(endian="<")
    meta.write_int(len(raw_objects))
    for path_id, raw in sorted(raw_objects, key=lambda o: o[0]):
        meta.align_stream(4)
        meta.write_long(path_id)
        meta.write_long(data.Position)
        meta.write_u_int(len(raw))
        meta.write_int(0)
        data.write_bytes(raw)
        data.align_stream(8)

    meta.write_int(0)
    meta.write_int(0)
    meta.write_int(0)
    meta.write_string_to_null("")

    header_size = 48
    data_offset = header_size + len(meta.bytes)
    data_offset += -data_offset % 16
    file_size = data_offset + len(data.bytes)
    head = struct.pack(">IIIIB3xIqqq", 0, 0, 22, 0, 0, len(meta.bytes), file_size, data_offset, 0)
    body = head + meta.bytes
    return bytes(body + b"\0" * (data_offset - len(body)) + data.bytes)


def _sample_assets() -> bytes:
    languages = [
        ("Description", "", 1),
        ("English", "en", 0),
        ("French", "fr", 0),
        ("简体中文", "", 0),
    ]
    flags = b"\0\0\0\0"
    terms = [
        (
            "UI/Title",
            0,
            "Ana başlık",
            ["not", "<b>Hello</b> {[PLAYER_NAME]}", "<b>Bonjour</b> {[PLAYER_NAME]}", "你好"],
            flags,
            [],
        ),
        (
            "UI/Status",
            0,
            "",
            ["", "<#ff0000>Alert</color><br>Items: {0}", "<#ff0000>Alerte</color><br>Objets: {0}", ""],
            flags,
            [],
        ),
        (
            "UI/EmptyEn",
            0,
            "",
            ["", "", "Seulement FR", ""],
            flags,
            [],
        ),
        (
            "UI/Turkish",
            0,
            "",
            ["", "Iğdır çiçek şölen ütü", "FR", ""],
            flags,
            [],
        ),
        (
            "Asset/FontRef",
            1,  # metin değil (eTermType != 0)
            "",
            ["", "FontName", "FontName", ""],
            flags,
            [],
        ),
    ]
    raw_i2 = _build_i2_raw(terms, languages)
    dummy = b"\0" * 28 + _w_str("OtherBehaviour") + struct.pack("<i", 99)
    return _build_serialized_file([(100, dummy), (2889, raw_i2)])


ORNEK = _sample_assets()


def test_detect_accepts_resources_assets_only() -> None:
    assert PLUGIN.detect("Data/resources.assets", ORNEK[:64])
    assert not PLUGIN.detect("Data/globalgamemanagers.assets", ORNEK[:64])
    assert not PLUGIN.detect("Data/resources.assets", b"UnityFS\0" + b"\0" * 56)
    assert not PLUGIN.detect("Data/resources.assets", b"kisa")


def test_languages_skips_empty_codes() -> None:
    assert list(PLUGIN.languages(ORNEK)) == ["en", "fr"]


def test_extract_english_and_control_codes() -> None:
    entries = PLUGIN.extract(ORNEK)
    assert [e.key for e in entries] == ["UI/Title", "UI/Status", "UI/Turkish"]
    assert entries[0].source == "⟦1⟧Hello⟦2⟧ ⟦3⟧"
    assert [c.raw for c in entries[0].codes] == [b"<b>", b"</b>", b"{[PLAYER_NAME]}"]
    assert entries[0].context == "Ana başlık"
    assert entries[1].source == "⟦1⟧Alert⟦2⟧⟦3⟧Items: ⟦4⟧"
    assert [c.raw for c in entries[1].codes] == [b"<#ff0000>", b"</color>", b"<br>", b"{0}"]


def test_extract_other_language() -> None:
    entries = PLUGIN.extract(ORNEK, {SOURCE_LANGUAGE: "fr"})
    assert [e.key for e in entries] == ["UI/Title", "UI/Status", "UI/EmptyEn", "UI/Turkish"]
    assert entries[2].source == "Seulement FR"


def test_round_trip_is_byte_identical() -> None:
    entries = PLUGIN.extract(ORNEK)
    assert PLUGIN.inject(ORNEK, {}) == ORNEK
    assert PLUGIN.inject(ORNEK, {e.key: e.source for e in entries}) == ORNEK


def test_inject_modifies_only_target_text_and_preserves_other_languages() -> None:
    out = PLUGIN.inject(ORNEK, {"UI/Title": "⟦1⟧Merhaba ğşçıİöü⟦2⟧ ⟦3⟧"})
    assert out != ORNEK
    en_entries = PLUGIN.extract(out)
    assert en_entries[0].source == "⟦1⟧Merhaba ğşçıİöü⟦2⟧ ⟦3⟧"
    assert en_entries[1].source == "⟦1⟧Alert⟦2⟧⟦3⟧Items: ⟦4⟧"
    # Fransızca sütunu değişmemiş olmalı
    fr_entries = PLUGIN.extract(out, {SOURCE_LANGUAGE: "fr"})
    assert fr_entries[0].source == "⟦1⟧Bonjour⟦2⟧ ⟦3⟧"


def test_inject_rejects_broken_placeholders_and_unknown_keys() -> None:
    with pytest.raises(FormatError):
        PLUGIN.inject(ORNEK, {"UI/Title": "Merhaba"})  # eksik ⟦1⟧ ⟦2⟧ ⟦3⟧
    with pytest.raises(FormatError):
        PLUGIN.inject(ORNEK, {"Olmayan/Anahtar": "Deneme"})


def test_code_roles_movable_and_paired() -> None:
    entries = PLUGIN.extract(ORNEK)
    c_bold_open, c_bold_close, c_param = entries[0].codes
    assert not PLUGIN.movable_code(c_bold_open)
    assert PLUGIN.movable_code(c_param)
    assert PLUGIN.paired_code(c_bold_open) == ("b", "open")
    assert PLUGIN.paired_code(c_bold_close) == ("b", "close")
    assert PLUGIN.paired_code(c_param) is None

    c_hex, c_color_close, c_br, c_num = entries[1].codes
    assert PLUGIN.paired_code(c_hex) == ("color", "open")
    assert PLUGIN.paired_code(c_color_close) == ("color", "close")
    assert PLUGIN.paired_code(c_br) is None
    assert not PLUGIN.movable_code(c_br)
    assert PLUGIN.movable_code(c_num)


def test_corrupt_or_missing_i2_raises_format_error() -> None:
    with pytest.raises(FormatError):
        PLUGIN.extract(b"bozuk veri")
    no_i2 = _build_serialized_file([(100, b"\0" * 28 + _w_str("Other") + struct.pack("<i", 1))])
    with pytest.raises(FormatError):
        PLUGIN.extract(no_i2)
