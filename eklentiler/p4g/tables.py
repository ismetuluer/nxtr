"""Persona 4 Golden sabit genişlikli metin tabloları: MSG.TBL, AICALC.TBL, itemtbl.bin, .ctd, .ftd, .dat.

Her tablo biçimi:
- Değişiklik olmadığında orijinal baytları bayt bayt korur.
- Sabit genişlikli dizge yuvalarında `max_length` bildirir ve sığmayan çeviriyi `FormatError` ile reddeder.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import FormatError, TextEntry
from nxceviri.core.translate import placeholders

from . import containers, encoding, msg1

# ---------------------------------------------------------------------------
# Sabit genişlikli dizge yardımcıları
# ---------------------------------------------------------------------------


def _is_plausible_text_slot(raw: bytes) -> bool:
    """Bir sabit genişlikli yuvanın okunabilir metin (sayısal veri değil) olup olmadığını denetler."""
    z = raw.find(b"\x00")
    if z == -1:
        return False
    # İlk \x00'dan sonra yalnızca \x00 olmalı (sıfır dolgulu dizge)
    if any(b != 0 for b in raw[z:]):
        return False
    body = raw[:z]
    if not body:
        return True  # boş yuva geçerli
    # En az bir ASCII harf/rakam veya geçerli 2 baytlık P4G glifi olmalı; kontrol baytı olmamalı
    i = 0
    printable = 0
    while i < len(body):
        b = body[i]
        if 0x20 <= b <= 0x7E or b == 0x0A:
            printable += 1
            i += 1
        elif b >= 0x80 and b < 0xF0 and i + 1 < len(body) and body[i + 1] >= 0x80:
            printable += 1
            i += 2
        else:
            return False
    return printable > 0


def _extract_fixed_slots(
    data: bytes,
    start: int,
    count: int,
    stride: int,
    *,
    key_prefix: str,
    context_prefix: str,
    skip_placeholders: bool = False,
) -> list[TextEntry]:
    entries: list[TextEntry] = []
    for i in range(count):
        off = start + i * stride
        slot = data[off : off + stride]
        z = slot.find(b"\x00")
        raw = slot[:z] if z != -1 else slot
        if not raw:
            continue
        source, codes = encoding.decode_msg_bytes(raw, allow_control_codes=False)
        stripped = source.strip()
        if not stripped:
            continue
        if skip_placeholders and (stripped in ("Blank", "RESERVE", "00", "000") or stripped.startswith("0x")):
            continue
        entries.append(
            TextEntry(
                key=f"{key_prefix}{i:04d}",
                index=len(entries),
                source=source,
                codes=codes,
                max_length=stride - 1,
                context=f"{context_prefix}#{i}",
            )
        )
    return entries


def _inject_fixed_slots(
    data: bytes,
    start: int,
    count: int,
    stride: int,
    translations: Mapping[str, str],
    *,
    key_prefix: str,
) -> bytes:
    relevant = {k: v for k, v in translations.items() if k.startswith(key_prefix)}
    if not relevant:
        return data
    out = bytearray(data)
    changed = False
    for full_key, new_text in relevant.items():
        suffix = full_key[len(key_prefix) :]
        if not suffix.isdigit():
            raise FormatError(f"Geçersiz tablo anahtarı: '{full_key}'.", key=full_key)
        idx = int(suffix)
        if idx < 0 or idx >= count:
            raise FormatError(f"Tablo anahtarı sınır dışında: '{full_key}'.", key=full_key)
        off = start + idx * stride
        slot = data[off : off + stride]
        z = slot.find(b"\x00")
        old_raw = slot[:z] if z != -1 else slot
        old_source, codes = encoding.decode_msg_bytes(old_raw, allow_control_codes=False)
        if new_text == old_source:
            continue
        probs = placeholders.problems(old_source, new_text)
        if probs:
            raise FormatError(f"'{full_key}' yer tutucuları bozuk: {'; '.join(probs)}", key=full_key)
        encoded = encoding.encode_msg_text(new_text, codes, key=full_key)
        if len(encoded) >= stride:
            raise FormatError(
                f"'{full_key}' çevirisi sabit alana sığmıyor ({len(encoded)} bayt >= {stride} bayt).",
                f"En çok {stride - 1} bayt yazılabilir (Türkçe karakterler 2 bayt yer tutar).",
                key=full_key,
            )
        out[off : off + stride] = encoded + b"\x00" * (stride - len(encoded))
        changed = True
    return bytes(out) if changed else data


# ---------------------------------------------------------------------------
# Atlus .TBL bölümlü kapsayıcı (MSG.TBL, AICALC.TBL)
# ---------------------------------------------------------------------------


def _split_tbl_sections(data: bytes) -> list[tuple[int, int, bytes]]:
    """16 bayt hizalı `(u32 size, body)` bölümlerini listeler."""
    sections: list[tuple[int, int, bytes]] = []
    pos = 0
    n = len(data)
    while pos + 4 <= n:
        sz = struct.unpack_from("<I", data, pos)[0]
        if sz == 0 or pos + 4 + sz > n:
            break
        sections.append((pos, sz, data[pos + 4 : pos + 4 + sz]))
        pos = (pos + 4 + sz + 15) & ~15
    return sections


def _rebuild_tbl_sections(sections: list[bytes]) -> bytes:
    out = bytearray()
    for body in sections:
        out.extend(struct.pack("<I", len(body)))
        out.extend(body)
        rem = len(out) % 16
        if rem:
            out.extend(b"\x00" * (16 - rem))
    return bytes(out)


#: MSG.TBL sabit genişlikli 4 dizge bölümü: (bölüm_no, ad, adım_baytı)
_MSG_TBL_FIXED = (
    (0, "arcana", 21),
    (1, "skill", 23),
    (2, "enemy", 21),
    (3, "persona", 21),
)


def extract_msg_tbl(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    secs = _split_tbl_sections(data)
    if len(secs) < 5 or not msg1.is_msg1(secs[4][2]):
        return []
    entries: list[TextEntry] = []
    for sec_i, label, stride in _MSG_TBL_FIXED:
        body = secs[sec_i][2]
        if len(body) % stride != 0:
            continue
        cnt = len(body) // stride
        sub = _extract_fixed_slots(
            body,
            0,
            cnt,
            stride,
            key_prefix=f"{key_prefix}{label}:",
            context_prefix=f"{context_prefix}MSG.TBL/{label} ",
            skip_placeholders=True,
        )
        entries.extend(sub)
    bmd_entries = msg1.extract_msg1(
        secs[4][2],
        key_prefix=f"{key_prefix}msg:",
        context_prefix=f"{context_prefix}MSG.TBL/",
    )
    entries.extend(bmd_entries)
    return [
        TextEntry(e.key, idx, e.source, e.codes, e.max_length, e.context)
        for idx, e in enumerate(entries)
    ]


def inject_msg_tbl(data: bytes, translations: Mapping[str, str], *, key_prefix: str = "") -> bytes:
    if not translations:
        return data
    secs = _split_tbl_sections(data)
    if len(secs) < 5 or not msg1.is_msg1(secs[4][2]):
        return data
    bodies = [s[2] for s in secs]
    changed = False
    for sec_i, label, stride in _MSG_TBL_FIXED:
        body = bodies[sec_i]
        if len(body) % stride != 0:
            continue
        new_body = _inject_fixed_slots(
            body, 0, len(body) // stride, stride, translations, key_prefix=f"{key_prefix}{label}:"
        )
        if new_body != body:
            bodies[sec_i] = new_body
            changed = True
    new_bmd = msg1.inject_msg1(bodies[4], translations, key_prefix=f"{key_prefix}msg:")
    if new_bmd != bodies[4]:
        bodies[4] = new_bmd
        changed = True
    return _rebuild_tbl_sections(bodies) if changed else data


def extract_aicalc_tbl(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    secs = _split_tbl_sections(data)
    entries: list[TextEntry] = []
    for i, (_pos, _sz, body) in enumerate(secs):
        if containers.is_flw0(body):
            sub = containers.extract_flw0(
                body,
                key_prefix=f"{key_prefix}sec{i}:",
                context_prefix=f"{context_prefix}AICALC.TBL[{i}]/",
            )
            entries.extend(sub)
    return [
        TextEntry(e.key, idx, e.source, e.codes, e.max_length, e.context)
        for idx, e in enumerate(entries)
    ]


def inject_aicalc_tbl(data: bytes, translations: Mapping[str, str], *, key_prefix: str = "") -> bytes:
    if not translations:
        return data
    secs = _split_tbl_sections(data)
    bodies = [s[2] for s in secs]
    changed = False
    for i, body in enumerate(bodies):
        if containers.is_flw0(body):
            new_body = containers.inject_flw0(body, translations, key_prefix=f"{key_prefix}sec{i}:")
            if new_body != body:
                bodies[i] = new_body
                changed = True
    return _rebuild_tbl_sections(bodies) if changed else data


# ---------------------------------------------------------------------------
# init/itemtbl.bin (0x2A820..0x39820: 2.560 × 24B eşya adları)
# ---------------------------------------------------------------------------

_ITEMTBL_START = 0x2A820
_ITEMTBL_STRIDE = 24
_ITEMTBL_COUNT = 2560


def is_itemtbl(name: str, data: bytes) -> bool:
    return (
        name.lower().endswith("itemtbl.bin")
        and len(data) == _ITEMTBL_START + _ITEMTBL_COUNT * _ITEMTBL_STRIDE
        and data[_ITEMTBL_START : _ITEMTBL_START + 6] == b"Blank\x00"
    )


def extract_itemtbl(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    return _extract_fixed_slots(
        data,
        _ITEMTBL_START,
        _ITEMTBL_COUNT,
        _ITEMTBL_STRIDE,
        key_prefix=key_prefix,
        context_prefix=f"{context_prefix}Eşya ",
        skip_placeholders=True,
    )


def inject_itemtbl(data: bytes, translations: Mapping[str, str], *, key_prefix: str = "") -> bytes:
    return _inject_fixed_slots(
        data,
        _ITEMTBL_START,
        _ITEMTBL_COUNT,
        _ITEMTBL_STRIDE,
        translations,
        key_prefix=key_prefix,
    )


# ---------------------------------------------------------------------------
# Sabit genişlikli .ctd / .ftd (16B başlık) ve .dat (8B başlık) metin tabloları
# ---------------------------------------------------------------------------


def _detect_fixed_table(data: bytes, header_size: int) -> tuple[int, int] | None:
    """Sabit genişlikli dizge tablosunu doğrular; (count, stride) veya None döner."""
    if len(data) < header_size + 16:
        return None
    data_sz, count = struct.unpack_from("<II", data, 0)
    if header_size == 16:
        u0, u1 = struct.unpack_from("<II", data, 8)
        if u0 != 0 or u1 != 0:
            return None
    if count == 0 or count > 2000 or data_sz == 0 or header_size + data_sz > len(data):
        return None
    if data_sz % count != 0:
        return None
    stride = data_sz // count
    if stride < 12 or stride > 512:
        return None
    # Her yuvanın geçerli sıfır dolgulu metin olduğunu ve en az 1 boş olmayan metin bulunduğunu doğrula
    non_empty = 0
    for i in range(count):
        slot = data[header_size + i * stride : header_size + (i + 1) * stride]
        if not _is_plausible_text_slot(slot):
            return None
        if slot[0] != 0:
            non_empty += 1
    if non_empty == 0:
        return None
    return count, stride


def extract_fixed_table(
    data: bytes,
    header_size: int,
    *,
    key_prefix: str = "",
    context_prefix: str = "",
) -> list[TextEntry]:
    detected = _detect_fixed_table(data, header_size)
    if detected is None:
        return []
    count, stride = detected
    return _extract_fixed_slots(
        data,
        header_size,
        count,
        stride,
        key_prefix=key_prefix,
        context_prefix=context_prefix,
        skip_placeholders=True,
    )


def inject_fixed_table(
    data: bytes,
    header_size: int,
    translations: Mapping[str, str],
    *,
    key_prefix: str = "",
) -> bytes:
    detected = _detect_fixed_table(data, header_size)
    if detected is None:
        return data
    count, stride = detected
    return _inject_fixed_slots(
        data,
        header_size,
        count,
        stride,
        translations,
        key_prefix=key_prefix,
    )
