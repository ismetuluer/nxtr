"""Diablo III SNO v50 StringList (.stl) okuyucu ve yazıcı."""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

SNO_MAGIC = 0xDEADBEEF
STL_VERSION = 50
ENTRY_SIZE = 24
HEADER_SIZE = 0x38

# Diablo III kontrol kodları: {c:FF...}, {c_gold}, {/c}, {icon:...}, {s1}, {Needed} ve gerçek printf (%d, %i, %u, %f, %.0f, %s)
# Not: Boşluk bayrağı ve büyük harf (%X, %A, %F...) bilerek dışarıda bırakılır; yoksa "% daha", "%X" gibi Türkçe yüzde ifadeleri yanlış eşleşir.
_CODE_RE = re.compile(
    r"\{/?[A-Za-z0-9_:,.\-\+\#\s]{1,64}\}"
    r"|%(?:\d+\$)?(?:\d+)?(?:\.\d+)?[diufs]"
)


def is_stl(data: bytes) -> bool:
    """Veri Diablo III SNO v50 StringList (.stl) biçiminde mi?"""
    if len(data) < HEADER_SIZE:
        return False
    magic, version = struct.unpack_from("<II", data, 0)
    if magic != SNO_MAGIC or version != STL_VERSION:
        return False
    eoff, esz = struct.unpack_from("<II", data, 0x28)
    if esz == 0:
        return True
    if eoff < 0x28 or esz % ENTRY_SIZE != 0:
        return False
    return 0x10 + eoff + esz <= len(data)


def _code_label(raw_text: str) -> str:
    if raw_text.startswith("{/"):
        return "Renk sonu"
    if raw_text.startswith("{c:") or raw_text.startswith("{c_"):
        return "Renk"
    if raw_text.startswith("{icon:"):
        return "Simge"
    if raw_text.startswith("{"):
        return "Değişken"
    return "Biçim"


def _tokenize(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    codes: list[ControlCode] = []
    parts: list[str] = []
    last = 0
    for m in _CODE_RE.finditer(text):
        if m.start() > last:
            parts.append(text[last : m.start()])
        raw_str = m.group(0)
        codes.append(ControlCode(raw=raw_str.encode("utf-8"), label=_code_label(raw_str)))
        parts.append(placeholders.token(len(codes)))
        last = m.end()
    if last < len(text):
        parts.append(text[last:])
    return "".join(parts), tuple(codes)


def _detokenize(translated: str, codes: tuple[ControlCode, ...]) -> str:
    out = translated
    for i, code in enumerate(codes, start=1):
        tok = placeholders.token(i)
        out = out.replace(tok, code.raw.decode("utf-8"))
    return out


def _parse_records(data: bytes) -> tuple[int, int, list[tuple[int, int, int, int, int]]]:
    if not is_stl(data):
        raise FormatError("Bu dosya geçerli bir Diablo III StringList (.stl) dosyası değil.")
    eoff, esz = struct.unpack_from("<II", data, 0x28)
    if esz == 0:
        return eoff, 0, []
    count = esz // ENTRY_SIZE
    records: list[tuple[int, int, int, int, int]] = []
    base = 0x10 + eoff
    for i in range(count):
        pad8, str_off, str_len, name_hash, pad4 = struct.unpack_from("<QIIII", data, base + i * ENTRY_SIZE)
        records.append((pad8, str_off, str_len, name_hash, pad4))
    return eoff, esz, records


def _build_keys(records: list[tuple[int, int, int, int, int]]) -> list[str]:
    seen: dict[int, int] = {}
    keys: list[str] = []
    for _pad8, _str_off, _str_len, name_hash, _pad4 in records:
        cnt = seen.get(name_hash, 0) + 1
        seen[name_hash] = cnt
        keys.append(f"{name_hash:08x}" if cnt == 1 else f"{name_hash:08x}#{cnt}")
    return keys


def extract_stl(data: bytes) -> list[TextEntry]:
    """Diablo III .stl dosyasından tüm boş olmayan satırları çıkarır."""
    _eoff, _esz, records = _parse_records(data)
    keys = _build_keys(records)
    entries: list[TextEntry] = []
    for index, ((_pad8, str_off, str_len, _name_hash, _pad4), key) in enumerate(zip(records, keys, strict=True)):
        if str_len <= 1:
            continue
        abs_off = 0x10 + str_off
        if abs_off + str_len > len(data):
            raise FormatError(f"'{key}' dizgisi dosya sınırını aşıyor.")
        raw_bytes = data[abs_off : abs_off + str_len]
        if raw_bytes.endswith(b"\x00"):
            raw_bytes = raw_bytes[:-1]
        if not raw_bytes:
            continue
        text = raw_bytes.decode("utf-8", errors="replace")
        source, codes = _tokenize(text)
        entries.append(TextEntry(key=key, index=index, source=source, codes=codes))
    return entries


def inject_stl(data: bytes, translations: Mapping[str, str]) -> bytes:
    """Yalnızca çevirisi verilen satırları değiştirir; değişiklik yoksa veriyi bayt bayt korur."""
    if not translations:
        return data
    eoff, esz, records = _parse_records(data)
    keys = _build_keys(records)
    key_set = set(keys)
    for k in translations:
        if k not in key_set:
            raise FormatError(f"Bilinmeyen StringList anahtarı: '{k}'", key=k)

    # Önce mevcut metinleri ve kontrol kodlarını oku
    new_texts: list[bytes | None] = []
    changed = False
    for (_pad8, str_off, str_len, _name_hash, _pad4), key in zip(records, keys, strict=True):
        if str_len <= 1:
            orig_bytes = data[0x10 + str_off : 0x10 + str_off + str_len] if str_len else b""
            if key in translations and translations[key]:
                raise FormatError(f"Boş satır '{key}' çevrilemez.", key=key)
            new_texts.append(orig_bytes if str_len else None)
            continue

        abs_off = 0x10 + str_off
        raw_bytes = data[abs_off : abs_off + str_len]
        has_nul = raw_bytes.endswith(b"\x00")
        body = raw_bytes[:-1] if has_nul else raw_bytes
        orig_text = body.decode("utf-8", errors="replace")
        source, codes = _tokenize(orig_text)

        if key in translations:
            tr = translations[key]
            if tr != source:
                probs = placeholders.problems(source, tr)
                if probs:
                    raise FormatError(f"'{key}' çevirisinde kontrol kodu hatası: {'; '.join(probs)}", key=key)
                restored = _detokenize(tr, codes)
                encoded = restored.encode("utf-8") + (b"\x00" if has_nul else b"")
                new_texts.append(encoded)
                changed = True
                continue
        new_texts.append(raw_bytes)

    if not changed:
        return data

    # Başlık + yeni kayıt tablosu + 8-bayt hizalı, tekilleştirilmiş dizge havuzu
    header_prefix = bytearray(data[: 0x10 + eoff])
    pool = bytearray()
    table = bytearray()
    pool_rel_base = eoff + esz  # 0x10-tabanlı ofset
    seen_pool: dict[bytes, int] = {}

    for (pad8, orig_off, orig_len, name_hash, pad4), payload in zip(records, new_texts, strict=True):
        if payload is None:
            table.extend(struct.pack("<QIIII", pad8, orig_off, orig_len, name_hash, pad4))
            continue
        cached_off = seen_pool.get(payload)
        if cached_off is not None:
            new_off = cached_off
        else:
            new_off = pool_rel_base + len(pool)
            seen_pool[payload] = new_off
            pool.extend(payload)
            pad = (-len(pool)) & 7
            if pad:
                pool.extend(b"\x00" * pad)
        new_len = len(payload)
        table.extend(struct.pack("<QIIII", pad8, new_off, new_len, name_hash, pad4))

    return bytes(header_prefix) + bytes(table) + bytes(pool)
