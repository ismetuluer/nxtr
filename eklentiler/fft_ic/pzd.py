"""PZDF (diyalog/senaryo/savaş satırları) okuyucu ve bayt-korumalı yazıcı."""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import FormatError, TextEntry

from . import tags

MAGIC = b"PZDF"


def _read_cstr(data: bytes, off: int) -> str:
    if off < 0 or off >= len(data):
        raise FormatError("PZDF dizge ofseti dosya sınırları dışında.")
    end = data.find(b"\x00", off)
    if end == -1:
        raise FormatError("PZDF dizgesi NUL sonlandırıcı olmadan bitti.")
    try:
        return data[off:end].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FormatError(f"PZDF UTF-8 çözme hatası (ofset 0x{off:x}): {exc}") from exc


def parse_rows(data: bytes) -> list[tuple[str, int, int, str]]:
    """(key, entry_off, text_rel_off, raw_text) listesi döndürür."""
    if len(data) < 0x30 or data[:4] != MAGIC:
        raise FormatError("Geçersiz PZDF başlığı.")
    tbl_off, count = struct.unpack_from("<II", data, 0x20)
    if tbl_off + count * 32 > len(data):
        raise FormatError("PZDF kayıt tablosu dosya boyutunu aşıyor.")

    rows: list[tuple[str, int, int, str]] = []
    seen: dict[str, int] = {}
    for i in range(count):
        eoff = tbl_off + i * 32
        eid, text_rel = struct.unpack_from("<Ii", data, eoff)
        raw_text = _read_cstr(data, eoff + text_rel)
        base_key = str(eid)
        if base_key in seen:
            seen[base_key] += 1
            key = f"{base_key}#{seen[base_key]}"
        else:
            seen[base_key] = 0
            key = base_key
        rows.append((key, eoff, text_rel, raw_text))
    return rows


def extract(data: bytes) -> list[TextEntry]:
    entries: list[TextEntry] = []
    idx = 0
    for key, _eoff, _rel, raw_text in parse_rows(data):
        if not raw_text:
            continue
        source, codes = tags.metni_coz(raw_text)
        entries.append(TextEntry(key=key, index=idx, source=source, codes=codes))
        idx += 1
    return entries


def inject(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    rows = parse_rows(data)
    by_key: dict[str, tuple[int, str, str, tuple]] = {}
    for key, eoff, _rel, raw_text in rows:
        if not raw_text:
            continue
        source, codes = tags.metni_coz(raw_text)
        by_key[key] = (eoff, raw_text, source, codes)

    unknown = [k for k in translations if k not in by_key]
    if unknown:
        raise FormatError(f"PZDF içinde bilinmeyen anahtar: '{unknown[0]}'", key=unknown[0])

    # Değişiklik yoksa bayt bayt orijinali döndür
    changes: list[tuple[int, bytes]] = []
    for key, new_val in translations.items():
        eoff, raw_text, source, codes = by_key[key]
        if new_val == source:
            continue
        rebuilt = tags.metni_geri_yaz(key, source, new_val, codes)
        if rebuilt == raw_text:
            continue
        changes.append((eoff, rebuilt.encode("utf-8") + b"\x00"))

    if not changes:
        return data

    # Orijinal tüm baytları (eski havuz ve ses yolları dahil) koru; yeni metinleri sona ekle
    out = bytearray(data)
    if out and out[-1] != 0:
        out.append(0)
    dedup: dict[bytes, int] = {}
    for eoff, encoded in changes:
        pos = dedup.get(encoded)
        if pos is None:
            pos = len(out)
            out.extend(encoded)
            dedup[encoded] = pos
        struct.pack_into("<i", out, eoff + 4, pos - eoff)
    return bytes(out)
