"""KINGDOM HEARTS II Final Mix `BAR\\x01` + `MSG` (tür 2) okuyucu ve geri yazıcı.

- `BAR\\x01` kapsayıcısı: 16 bayt başlık (`BAR\\x01`, count: u32, base: u32, reserved: u32)
  + `count × 16` bayt dizin `(type: u32, name: 4s, offset: u32, size: u32)`.
- `type == 2` (`MSG`) bölümü: `u32 version (1)`, `u32 msg_count`, ardından `msg_count × 8` bayt
  `(msg_id: u32, offset: u32)` ve `0x00` sonlandırmalı KH2 uluslararası kodlamalı dizgiler.
- Metin dışı tüm BAR bölümleri (`IMGD` vb.) bayt düzeyinde korunur.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

BAR_MAGIC = b"BAR\x01"
BAR_TYPE_MSG = 2

# KH2 Uluslararası (EN/EU) tek bayt karakter tablosu (0x21..0xB3)
_KH2_TO_CHAR: dict[int, str] = {
    0x01: " ",
    0x02: "\n",
    **{0x21 + i: str(i) for i in range(10)},
    **{0x2E + i: chr(ord("A") + i) for i in range(26)},
    0x48: "!",
    0x49: "?",
    0x4A: "%",
    0x4B: "/",
    0x4F: ".",
    0x50: ",",
    0x51: ";",
    0x52: ":",
    0x54: "-",
    0x55: "–",
    0x57: "'",
    0x5A: "(",
    0x5B: ")",
    0x5C: "[",
    0x5D: "]",
    **{0x9A + i: chr(ord("a") + i) for i in range(26)},
}
_CHAR_TO_KH2: dict[str, int] = {v: k for k, v in _KH2_TO_CHAR.items()}

# KH2 kontrol kodlarının ek parametre bayt uzunlukları (OpenKH kh2_msg standardı)
_KH2_CTRL_ARGS: dict[int, int] = {
    0x03: 1,
    0x04: 1,
    0x05: 1,
    0x06: 1,
    0x07: 4,  # renk (RGBA)
    0x08: 1,
    0x09: 1,  # düğme simgesi
    0x0A: 1,  # ölçek
    0x0B: 1,  # genişlik
    0x0C: 1,
    0x0D: 1,
    0x0E: 1,
    0x0F: 1,
    0x10: 1,
    0x11: 1,
    0x12: 1,
    0x13: 2,
    0x14: 1,
    0x15: 1,
    0x16: 1,
    0x17: 1,
    0x18: 2,
    0x19: 1,
    0x1A: 1,
    0x1B: 1,
    0x1C: 1,
    0x1D: 1,
    0x1E: 1,
    0x1F: 1,
}


@dataclass(frozen=True)
class BarEntry:
    entry_type: int
    name: bytes
    offset: int
    size: int
    data: bytes


def is_kh2_bar_msg(head: bytes) -> bool:
    return len(head) >= 16 and head[:4] == BAR_MAGIC


def parse_bar(data: bytes) -> tuple[bytes, list[BarEntry]]:
    if len(data) < 16 or data[:4] != BAR_MAGIC:
        raise FormatError("Geçerli bir KH2 BAR\\x01 dosyası değil.")
    cnt, = struct.unpack_from("<I", data, 4)
    if 16 + cnt * 16 > len(data):
        raise FormatError("BAR\\x01 dizini dosya sınırını aşıyor.")
    entries: list[BarEntry] = []
    for i in range(cnt):
        etype, ename, eoff, esz = struct.unpack_from("<I4sII", data, 16 + i * 16)
        if eoff + esz > len(data):
            raise FormatError(f"BAR\\x01 girdi #{i} dosya sınırını aşıyor.")
        entries.append(BarEntry(entry_type=etype, name=ename, offset=eoff, size=esz, data=data[eoff : eoff + esz]))
    return data[:16], entries


def build_bar(header16: bytes, entries: list[BarEntry]) -> bytes:
    dir_size = 16 + len(entries) * 16
    cur = (dir_size + 15) & ~15
    dir_buf = bytearray(header16)
    struct.pack_into("<I", dir_buf, 4, len(entries))
    body = bytearray(b"\x00" * (cur - dir_size))
    for e in entries:
        eoff = dir_size + len(body)
        dir_buf.extend(struct.pack("<I4sII", e.entry_type, e.name, eoff, len(e.data)))
        body.extend(e.data)
        if len(body) % 16 != 0:
            body.extend(b"\x00" * (16 - (len(body) % 16)))
    return bytes(dir_buf) + bytes(body)


def _decode_kh2_msg_bytes(raw: bytes) -> tuple[str, tuple[ControlCode, ...]]:
    codes: list[ControlCode] = []
    parts: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b in _KH2_TO_CHAR:
            parts.append(_KH2_TO_CHAR[b])
            i += 1
        elif b in _KH2_CTRL_ARGS:
            step = 1 + _KH2_CTRL_ARGS[b]
            seq = raw[i : min(i + step, n)]
            codes.append(ControlCode(raw=seq, label=f"KH2 kod {b:02X}"))
            parts.append(placeholders.token(len(codes)))
            i += len(seq)
        else:
            seq = bytes((b,))
            codes.append(ControlCode(raw=seq, label=f"Glif {b:02X}"))
            parts.append(placeholders.token(len(codes)))
            i += 1
    return "".join(parts), tuple(codes)


def _encode_kh2_msg_text(text: str, codes: tuple[ControlCode, ...], key: str) -> bytes:
    out = bytearray()
    tok_map = {placeholders.token(i + 1): c.raw for i, c in enumerate(codes)}
    pos = 0
    while pos < len(text):
        if text[pos] == "⟦":
            end = text.find("⟧", pos)
            if end > pos:
                tok = text[pos : end + 1]
                if tok in tok_map:
                    out.extend(tok_map[tok])
                    pos = end + 1
                    continue
        ch = text[pos]
        if ch in _CHAR_TO_KH2:
            out.append(_CHAR_TO_KH2[ch])
        else:
            raise FormatError(f"'{key}' KH2 kodlamasında desteklenmeyen karakter: {ch!r}", key=key)
        pos += 1
    return bytes(out)


def _extract_msg_section(sub: bytes, sec_name: str, start_idx: int) -> list[TextEntry]:
    if len(sub) < 8:
        return []
    ver, cnt = struct.unpack_from("<II", sub, 0)
    if ver != 1 or 8 + cnt * 8 > len(sub):
        return []
    # Ofsetleri sıralayıp her dizginin sonunu 0x00'a kadar oku
    out: list[TextEntry] = []
    counts: dict[int, int] = {}
    for i in range(cnt):
        mid, moff = struct.unpack_from("<II", sub, 8 + i * 8)
        if moff >= len(sub):
            continue
        # 0x00 bitiricisine kadar (kontrol kodu parametrelerini atlayarak!) oku
        p = moff
        while p < len(sub) and sub[p] != 0:
            b = sub[p]
            p += 1 + _KH2_CTRL_ARGS.get(b, 0)
        raw = sub[moff:p]
        if not raw:
            continue
        n = counts.get(mid, 0)
        counts[mid] = n + 1
        key = f"{sec_name}:{mid:08X}" if n == 0 else f"{sec_name}:{mid:08X}#{n}"
        source, codes = _decode_kh2_msg_bytes(raw)
        out.append(TextEntry(key=key, index=start_idx + i, source=source, codes=codes))
    return out


def _inject_msg_section(sub: bytes, sec_name: str, translations: Mapping[str, str]) -> bytes:
    ver, cnt = struct.unpack_from("<II", sub, 0)
    prefix = f"{sec_name}:"
    relevant = {k: v for k, v in translations.items() if k.startswith(prefix)}
    if not relevant:
        return sub

    rows: list[tuple[int, bytes, str]] = []
    counts: dict[int, int] = {}
    for i in range(cnt):
        mid, moff = struct.unpack_from("<II", sub, 8 + i * 8)
        p = moff
        while p < len(sub) and sub[p] != 0:
            p += 1 + _KH2_CTRL_ARGS.get(sub[p], 0)
        raw = sub[moff:p]
        n = counts.get(mid, 0)
        counts[mid] = n + 1
        key = f"{sec_name}:{mid:08X}" if n == 0 else f"{sec_name}:{mid:08X}#{n}"
        rows.append((mid, raw, key))

    changed = False
    new_blobs: list[bytes] = []
    for mid, raw, key in rows:
        if key not in relevant:
            new_blobs.append(raw)
            continue
        src_tok, codes = _decode_kh2_msg_bytes(raw)
        tr_tok = relevant[key]
        probs = placeholders.problems(src_tok, tr_tok)
        if probs:
            raise FormatError(f"'{key}' çevirisinde kontrol kodu hatası: {probs[0]}", key=key)
        enc = _encode_kh2_msg_text(tr_tok, codes, key)
        if enc != raw:
            changed = True
        new_blobs.append(enc)

    if not changed:
        return sub

    hdr_sz = 8 + cnt * 8
    tbl = bytearray(struct.pack("<II", ver, cnt))
    pool = bytearray()
    for (mid, _raw, _key), blob in zip(rows, new_blobs, strict=True):
        tbl.extend(struct.pack("<II", mid, hdr_sz + len(pool)))
        pool.extend(blob + b"\x00")
    return bytes(tbl) + bytes(pool)


def extract_kh2_bar(data: bytes) -> list[TextEntry]:
    _hdr, entries = parse_bar(data)
    out: list[TextEntry] = []
    for e in entries:
        if e.entry_type == BAR_TYPE_MSG:
            sec_name = e.name.rstrip(b"\x00").decode("latin1")
            out.extend(_extract_msg_section(e.data, sec_name, len(out)))
    return out


def inject_kh2_bar(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    hdr, entries = parse_bar(data)
    changed = False
    new_entries: list[BarEntry] = []
    for e in entries:
        if e.entry_type == BAR_TYPE_MSG:
            sec_name = e.name.rstrip(b"\x00").decode("latin1")
            nd = _inject_msg_section(e.data, sec_name, translations)
            if nd != e.data:
                changed = True
            new_entries.append(BarEntry(e.entry_type, e.name, e.offset, len(nd), nd))
        else:
            new_entries.append(e)
    return build_bar(hdr, new_entries) if changed else data
