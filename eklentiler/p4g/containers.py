"""Atlus kapsayıcı biçimleri: FLW0 (.bf), PMD1 (.pm1), BVP (.bvp) ve PAK (.bin/.arc/.pac/.pack).

Her kapsayıcı için:
- Değişiklik olmadığında orijinal baytları aynen döndürür (bayt bayt round-trip).
- Değişiklik olduğunda yalnızca değişen gömülü MSG1 / alt üye güncellenir, diğer bölümler bozulmaz.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import FormatError, TextEntry

from . import msg1

FLW0_MAGIC = b"FLW0"
PMD1_MAGIC = b"PMD1"
_SEC_HDR = struct.Struct("<II4sIIIII")
_SEC_ENTRY = struct.Struct("<IIII")
_BVP_SLOT = struct.Struct("<III")

_FLW0_MSG_SECTION = 3
_PMD1_MSG_SECTION = 6


def is_flw0(data: bytes) -> bool:
    return len(data) >= 32 and data[8:12] == FLW0_MAGIC


def is_pmd1(data: bytes) -> bool:
    return len(data) >= 32 and data[8:12] == PMD1_MAGIC


def is_bvp(path: str, data: bytes) -> bool:
    if not path.lower().endswith(".bvp") or len(data) < 24:
        return False
    first_off = struct.unpack_from("<I", data, 4)[0]
    if first_off < 12 or first_off >= len(data):
        return False
    return msg1.is_msg1(data[first_off:])


# ---------------------------------------------------------------------------
# FLW0 (.bf)
# ---------------------------------------------------------------------------


def _flw0_sections(data: bytes) -> tuple[int, int, int, int, int, int, list[tuple[int, int, int, int]]]:
    ft, fsz, _mag, unk, sec_cnt, p0, p1, p2 = _SEC_HDR.unpack_from(data, 0)
    if sec_cnt > 64 or 32 + sec_cnt * 16 > len(data):
        raise FormatError("FLW0 bölüm tablosu bozuk.")
    secs = [_SEC_ENTRY.unpack_from(data, 32 + i * 16) for i in range(sec_cnt)]
    return ft, fsz, unk, p0, p1, p2, secs


def extract_flw0(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    if not is_flw0(data):
        raise FormatError("Dosya FLW0 (.bf) biçiminde değil.")
    _ft, _fsz, _unk, _p0, _p1, _p2, secs = _flw0_sections(data)
    for stype, esz, ecnt, off in secs:
        if stype == _FLW0_MSG_SECTION:
            size = esz * ecnt
            if size == 0 or off + size > len(data):
                return []
            sub = data[off : off + size]
            if not msg1.is_msg1(sub):
                return []
            return msg1.extract_msg1(sub, key_prefix=key_prefix, context_prefix=context_prefix)
    return []


def inject_flw0(data: bytes, translations: Mapping[str, str], *, key_prefix: str = "") -> bytes:
    if not translations:
        return data
    if not is_flw0(data):
        raise FormatError("Dosya FLW0 (.bf) biçiminde değil.")
    ft, fsz, unk, p0, p1, p2, secs = _flw0_sections(data)
    msg_idx = next((i for i, s in enumerate(secs) if s[0] == _FLW0_MSG_SECTION), None)
    if msg_idx is None:
        return data
    _stype, esz, ecnt, off = secs[msg_idx]
    old_size = esz * ecnt
    if old_size == 0 or off + old_size > len(data):
        return data
    old_bmd = data[off : off + old_size]
    if not msg1.is_msg1(old_bmd):
        return data
    new_bmd = msg1.inject_msg1(old_bmd, translations, key_prefix=key_prefix)
    if new_bmd == old_bmd:
        return data

    # Yeni MSG1 boyut farkını hesapla; sonraki tüm bölümlerin ofsetlerini ve file_size'ı güncelle.
    delta = len(new_bmd) - old_size
    out = bytearray(data[:off])
    out.extend(new_bmd)
    out.extend(data[off + old_size :])

    new_fsz = fsz + delta
    _SEC_HDR.pack_into(out, 0, ft, new_fsz, FLW0_MAGIC, unk, len(secs), p0, p1, p2)
    for i, (st, e_sz, e_cnt, s_off) in enumerate(secs):
        if i == msg_idx:
            # FLW0 bölüm 3'te esz=1, ecnt=boyut olur
            if e_sz == 1:
                _SEC_ENTRY.pack_into(out, 32 + i * 16, st, 1, len(new_bmd), s_off)
            else:
                _SEC_ENTRY.pack_into(out, 32 + i * 16, st, len(new_bmd), 1, s_off)
        elif s_off >= off + old_size:
            _SEC_ENTRY.pack_into(out, 32 + i * 16, st, e_sz, e_cnt, s_off + delta)
    return bytes(out)


# ---------------------------------------------------------------------------
# PMD1 (.pm1)
# ---------------------------------------------------------------------------


def _pmd1_sections(data: bytes) -> tuple[int, int, int, int, int, int, list[tuple[int, int, int, int]]]:
    ft, fsz, _mag, unk, sec_cnt, p0, p1, p2 = _SEC_HDR.unpack_from(data, 0)
    if sec_cnt > 128 or 32 + sec_cnt * 16 > len(data):
        raise FormatError("PMD1 bölüm tablosu bozuk.")
    secs = [_SEC_ENTRY.unpack_from(data, 32 + i * 16) for i in range(sec_cnt)]
    return ft, fsz, unk, p0, p1, p2, secs


def extract_pmd1(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    if not is_pmd1(data):
        raise FormatError("Dosya PMD1 (.pm1) biçiminde değil.")
    _ft, _fsz, _unk, _p0, _p1, _p2, secs = _pmd1_sections(data)
    for stype, esz, ecnt, off in secs:
        if stype == _PMD1_MSG_SECTION:
            size = esz * ecnt
            if size == 0 or off + size > len(data):
                return []
            sub = data[off : off + size]
            if not msg1.is_msg1(sub):
                return []
            return msg1.extract_msg1(sub, key_prefix=key_prefix, context_prefix=context_prefix)
    return []


def inject_pmd1(data: bytes, translations: Mapping[str, str], *, key_prefix: str = "") -> bytes:
    """PMD1 içindeki bölüm 6 (MSG1) bloğunu günceller.

    Önemli: PMD1'de bölüm 7/8/9 kendi içlerinde mutlak dosya ofsetleri taşıyabilir.
    Bu yüzden yeni MSG1 eskisinden küçük/eşitse yerinde (0 dolgulu) yazılır; büyükse
    dosya sonuna 16 bayt hizalı eklenir ve yalnızca bölüm 6'nın ofset/boyut alanları
    ile başlık `file_size` güncellenir — diğer hiçbir bölüm yer değiştirmez.
    """
    if not translations:
        return data
    if not is_pmd1(data):
        raise FormatError("Dosya PMD1 (.pm1) biçiminde değil.")
    ft, _fsz, unk, p0, p1, p2, secs = _pmd1_sections(data)
    msg_idx = next((i for i, s in enumerate(secs) if s[0] == _PMD1_MSG_SECTION), None)
    if msg_idx is None:
        return data
    stype, esz, ecnt, off = secs[msg_idx]
    old_size = esz * ecnt
    if old_size == 0 or off + old_size > len(data):
        return data
    old_bmd = data[off : off + old_size]
    if not msg1.is_msg1(old_bmd):
        return data
    new_bmd = msg1.inject_msg1(old_bmd, translations, key_prefix=key_prefix)
    if new_bmd == old_bmd:
        return data

    out = bytearray(data)
    if len(new_bmd) <= old_size:
        # Yerinde yaz, kalanını 0 ile doldur (diğer hiçbir bölüm kaymaz)
        padded = new_bmd + b"\x00" * (old_size - len(new_bmd))
        out[off : off + old_size] = padded
        return bytes(out)

    # Dosya sonuna 16 bayt hizalı ekle
    while len(out) % 16 != 0:
        out.append(0)
    new_off = len(out)
    out.extend(new_bmd)
    while len(out) % 16 != 0:
        out.append(0)
    new_slot_size = len(out) - new_off

    _SEC_HDR.pack_into(out, 0, ft, len(out), PMD1_MAGIC, unk, len(secs), p0, p1, p2)
    if esz == 1 and ecnt == old_size:
        _SEC_ENTRY.pack_into(out, 32 + msg_idx * 16, stype, 1, new_slot_size, new_off)
    else:
        _SEC_ENTRY.pack_into(out, 32 + msg_idx * 16, stype, new_slot_size, 1, new_off)
    return bytes(out)


# ---------------------------------------------------------------------------
# BVP (.bvp)
# ---------------------------------------------------------------------------


def _parse_bvp(data: bytes) -> list[tuple[int, int, int]]:
    if len(data) < 24:
        raise FormatError("BVP dosyası çok kısa.")
    first_off = struct.unpack_from("<I", data, 4)[0]
    if first_off < 12 or first_off > len(data):
        raise FormatError("BVP yuva tablosu bozuk.")
    n_slots = first_off // 12
    return [_BVP_SLOT.unpack_from(data, i * 12) for i in range(n_slots)]


def extract_bvp(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    slots = _parse_bvp(data)
    entries: list[TextEntry] = []
    for i, (_flag, off, sz) in enumerate(slots):
        if sz == 0 or off + sz > len(data):
            continue
        sub = data[off : off + sz]
        if not msg1.is_msg1(sub):
            continue
        sub_entries = msg1.extract_msg1(
            sub,
            key_prefix=f"{key_prefix}slot{i:03d}::",
            context_prefix=f"{context_prefix}Yuva {i:03d} / ",
        )
        for e in sub_entries:
            entries.append(
                TextEntry(
                    key=e.key,
                    index=len(entries),
                    source=e.source,
                    codes=e.codes,
                    max_length=e.max_length,
                    context=e.context,
                )
            )
    return entries


def inject_bvp(data: bytes, translations: Mapping[str, str], *, key_prefix: str = "") -> bytes:
    if not translations:
        return data
    slots = _parse_bvp(data)
    new_payloads: list[bytes] = []
    changed = False
    for i, (_flag, off, sz) in enumerate(slots):
        sub = data[off : off + sz] if sz and off + sz <= len(data) else b""
        spref = f"{key_prefix}slot{i:03d}::"
        if sub and msg1.is_msg1(sub) and any(k.startswith(spref) for k in translations):
            patched = msg1.inject_msg1(sub, translations, key_prefix=spref)
            if patched != sub:
                changed = True
            new_payloads.append(patched)
        else:
            new_payloads.append(sub)
    if not changed:
        return data

    # Yuva tablosunu ve 16 bayt hizalı gövdeleri yeniden kur
    n_slots = len(slots)
    table = bytearray(n_slots * 12)
    body = bytearray()
    base_off = n_slots * 12
    for i, ((flag, _old_off, _old_sz), payload) in enumerate(zip(slots, new_payloads, strict=True)):
        if not payload:
            _BVP_SLOT.pack_into(table, i * 12, flag, 0, 0)
            continue
        while (base_off + len(body)) % 16 != 0:
            body.append(0)
        off = base_off + len(body)
        _BVP_SLOT.pack_into(table, i * 12, flag, off, len(payload))
        body.extend(payload)
    while (base_off + len(body)) % 16 != 0:
        body.append(0)
    return bytes(table) + bytes(body)


# ---------------------------------------------------------------------------
# Atlus PAK (v1_252 ve v2_32)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PakEntry:
    name: str
    raw_name: bytes
    data: bytes


@dataclass(frozen=True)
class ParsedPak:
    variant: str  # "v1_252" veya "v2_32"
    entries: list[PakEntry]
    trailing: bytes  # dosya sonundaki ek baytlar (hizalama dolgusu)


def parse_pak(data: bytes) -> ParsedPak | None:
    """Atlus PAK (v2_32 veya v1_252) arşivini ayrıştırır; PAK değilse None döner."""
    if len(data) < 8:
        return None
    # 1. v2_32: u32 count + count × (32B ad + u32 boyut + veri)
    cnt = struct.unpack_from("<I", data, 0)[0]
    if 0 < cnt < 5000:
        pos = 4
        entries: list[PakEntry] = []
        ok = True
        for _ in range(cnt):
            if pos + 36 > len(data):
                ok = False
                break
            raw_name = data[pos : pos + 32]
            if raw_name[0] == 0:
                ok = False
                break
            z = raw_name.split(b"\x00", 1)[0]
            if not z or not all(32 <= b < 127 for b in z):
                ok = False
                break
            sz = struct.unpack_from("<I", data, pos + 32)[0]
            pos += 36
            if pos + sz > len(data):
                ok = False
                break
            entries.append(PakEntry(z.decode("ascii"), raw_name, data[pos : pos + sz]))
            pos += sz
        if ok and entries:
            return ParsedPak("v2_32", entries, data[pos:])

    # 2. v1_252: (252B ad + u32 boyut + 64B hizalı veri) ardışık
    pos = 0
    entries = []
    while pos + 256 <= len(data):
        raw_name = data[pos : pos + 252]
        if raw_name[0] == 0:
            break
        z = raw_name.split(b"\x00", 1)[0]
        if not z or not all(32 <= b < 127 for b in z):
            return None
        sz = struct.unpack_from("<I", data, pos + 252)[0]
        pos += 256
        if pos + sz > len(data):
            return None
        entries.append(PakEntry(z.decode("ascii"), raw_name, data[pos : pos + sz]))
        next_pos = (pos + sz + 63) & ~63
        if next_pos > len(data):
            pos = len(data)
            break
        pos = next_pos
    if entries:
        return ParsedPak("v1_252", entries, data[pos:])
    return None


def rebuild_pak(parsed: ParsedPak, updates: Mapping[str, bytes]) -> bytes:
    """Değişen üyelerle Atlus PAK arşivini yeniden kurar."""
    out = bytearray()
    if parsed.variant == "v2_32":
        out.extend(struct.pack("<I", len(parsed.entries)))
        for e in parsed.entries:
            payload = updates.get(e.name, e.data)
            out.extend(e.raw_name)
            out.extend(struct.pack("<I", len(payload)))
            out.extend(payload)
        out.extend(parsed.trailing)
        return bytes(out)

    if parsed.variant == "v1_252":
        for i, e in enumerate(parsed.entries):
            payload = updates.get(e.name, e.data)
            out.extend(e.raw_name)
            out.extend(struct.pack("<I", len(payload)))
            out.extend(payload)
            if i + 1 < len(parsed.entries) or parsed.trailing:
                rem = len(out) % 64
                if rem:
                    out.extend(b"\x00" * (64 - rem))
        if parsed.trailing:
            out.extend(parsed.trailing)
        return bytes(out)

    raise FormatError(f"Bilinmeyen PAK sürümü: {parsed.variant}")
