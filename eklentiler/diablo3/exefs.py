"""Diablo III ExeFS main (NSO) sistem dizgisi inceleme ve IPS32 yama yardımcısı."""

from __future__ import annotations

import struct
from collections.abc import Mapping

IPS32_HEADER = b"IPS32"
IPS32_EOF = b"EEOF"
NSO_TEXT_OFFSET_BIAS = 0x100

# ExeFS main içinde tespit edilen kullanıcıya dönük sabit İngilizce sistem dizgileri
EXEFS_USER_STRINGS: tuple[tuple[str, bytes], ...] = (
    ("exefs_file_corrupt", b"File Corrupt"),
    ("exefs_host_loading", b"Host loading"),
    ("exefs_error_not_found", b"Error text not found (please report)"),
)


def build_ips32(patches: list[tuple[int, bytes]]) -> bytes:
    """(dosya_ofseti, yeni_baytlar) çiftlerinden IPS32 yaması üretir."""
    out = bytearray(IPS32_HEADER)
    for offset, payload in sorted(patches, key=lambda x: x[0]):
        if not payload or len(payload) > 0xFFFF:
            continue
        out.extend(struct.pack(">IH", offset, len(payload)))
        out.extend(payload)
    out.extend(IPS32_EOF)
    return bytes(out)


def find_exefs_strings(code: bytes) -> dict[str, int]:
    """Açılmış main bellek imajında kullanıcı sistem dizgilerinin ofsetlerini bulur."""
    found: dict[str, int] = {}
    for key, needle in EXEFS_USER_STRINGS:
        pos = code.find(b"\x00" + needle + b"\x00")
        if pos != -1:
            found[key] = pos + 1
    return found


def make_exefs_string_patch(code: bytes, translations: Mapping[str, str]) -> bytes | None:
    """Verilen çeviriler için yerinde (in-place, uzunluk aşmadan) IPS32 yaması üretir."""
    if not translations:
        return None
    offsets = find_exefs_strings(code)
    records: list[tuple[int, bytes]] = []
    orig_map = dict(EXEFS_USER_STRINGS)
    for key, text in translations.items():
        if key not in offsets:
            continue
        orig = orig_map[key]
        enc = text.encode("utf-8")
        if len(enc) > len(orig):
            continue
        padded = enc + b"\x00" * (len(orig) - len(enc))
        if padded != orig:
            records.append((offsets[key] + NSO_TEXT_OFFSET_BIAS, padded))
    if not records:
        return None
    return build_ips32(records)
