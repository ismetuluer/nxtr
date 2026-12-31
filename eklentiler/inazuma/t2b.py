"""Level-5 T2B (`.cfg.bin`) metin dosyası okuyucu ve bayt düzeyinde koruyucu yazıcı.

Yapı:
- Başlık (16 bayt): ``<4I`` -> ``(n_ent, str_off, str_len, str_cnt)``.
- Düğümler (``0x10``..``str_off``): her düğüm ``crc(u32) | pcount(u8) | tür baytları | 4 bayt hizası | pcount*4``.
  Tür: ``0`` = dizge ofseti (``0xFFFFFFFF`` = boş), ``1`` = u32, ``2`` = float.
- Metin havuzu (``str_off``..``str_off + str_len``): null ile biten UTF-8 parçalar; birden çok düğüm aynı
  ofseti paylaşabilir.
- Havuz sonrası 16 bayt hizasına kadar ``0xFF`` dolgu, ardından etiket sözlüğü ve ``\\x01t2b\\xfe`` altbilgisi.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import FormatError

T2B_FOOTER_MAGIC = b"\x01t2b\xfe"
_EMPTY = 0xFFFFFFFF
_ALIGN = 16


@dataclass(frozen=True)
class TextSlot:
    """Dosyadaki tek bir çevrilebilir metin yuvası."""

    key: str
    tag: str
    crc_id: int
    sub_id: int
    variant: int
    param_pos: int  # bu yuvanın dosyadaki <I ofset konumu
    pool_offset: int  # metin havuzundaki başlangıç ofseti
    raw_bytes: bytes  # null hariç ham UTF-8 baytları


@dataclass(frozen=True)
class ParsedT2b:
    """Çözümlenmiş T2B metin dosyası."""

    n_entries: int
    str_off: int
    str_len: int
    str_cnt: int
    footer_pos: int
    slots: tuple[TextSlot, ...]
    all_str_param_positions: tuple[tuple[int, int], ...]  # (param_pos, pool_offset) — tüm boş olmayan dizge yuvaları


def looks_like_t2b_header(head: bytes) -> bool:
    """İlk 16 baytın geçerli bir T2B başlığına benzeyip benzemediğini denetler."""
    if len(head) < 16 or head[:4] == b"RDBN":
        return False
    n_ent, str_off, _str_len, _str_cnt = struct.unpack_from("<4I", head, 0)
    return bool(0 < n_ent < 5_000_000 and 16 <= str_off < 256 * 1024 * 1024 and (str_off % 4 == 0))


def _parse_footer_tags(data: bytes, footer_pos: int) -> dict[int, str]:
    if footer_pos + 16 > len(data):
        raise FormatError("T2B altbilgisi kesik.", "Dosya bozuk olabilir.")
    _f_len, f_cnt, f_str_off, f_str_len = struct.unpack_from("<4I", data, footer_pos)
    if f_cnt > 100_000 or footer_pos + 16 + f_cnt * 8 > len(data):
        raise FormatError("T2B altbilgi etiket tablosu geçersiz.", "Dosya bozuk olabilir.")
    kstr_base = footer_pos + f_str_off
    if kstr_base + f_str_len > len(data):
        raise FormatError("T2B altbilgi dizge havuzu dosya sınırını aşıyor.", "Dosya bozuk olabilir.")
    tags: dict[int, str] = {}
    kp = footer_pos + 16
    for _ in range(f_cnt):
        kcrc, koff = struct.unpack_from("<2I", data, kp)
        kp += 8
        ks = kstr_base + koff
        ke = data.find(b"\x00", ks)
        if ke < 0 or ke > len(data):
            raise FormatError("T2B altbilgi etiket adı sonlanmamış.", "Dosya bozuk olabilir.")
        tags[kcrc] = data[ks:ke].decode("ascii", errors="replace")
    return tags


def parse_text_file(data: bytes) -> ParsedT2b:
    """T2B metin dosyasını çözümler ve tüm `TEXT_INFO` / `NOUN_INFO` metin yuvalarını döndürür."""
    if len(data) < 32 or T2B_FOOTER_MAGIC not in data[-32:]:
        raise FormatError("Dosya geçerli bir Level-5 T2B (.cfg.bin) biçiminde değil.", "T2B altbilgi imzası yok.")
    n_ent, str_off, str_len, str_cnt = struct.unpack_from("<4I", data, 0)
    if str_off < 16 or str_off + str_len > len(data):
        raise FormatError("T2B başlık ofsetleri dosya sınırını aşıyor.", "Dosya bozuk olabilir.")
    footer_pos = (str_off + str_len + (_ALIGN - 1)) & ~(_ALIGN - 1)
    if footer_pos > len(data):
        raise FormatError("T2B altbilgi konumu dosya sınırını aşıyor.", "Dosya bozuk olabilir.")

    crc_to_name = _parse_footer_tags(data, footer_pos)
    pool_end = str_off + str_len

    def read_pool_bytes(off: int) -> bytes:
        start = str_off + off
        if start >= pool_end:
            raise FormatError(f"T2B dizge ofseti havuz dışında ({off:#x}).", "Dosya bozuk olabilir.")
        end = data.find(b"\x00", start, pool_end)
        if end < 0:
            raise FormatError(f"T2B dizgesi null ile sonlanmıyor ({off:#x}).", "Dosya bozuk olabilir.")
        return data[start:end]

    pos = 16
    slots: list[TextSlot] = []
    all_str_params: list[tuple[int, int]] = []
    seen_keys: dict[str, int] = {}

    for _ in range(n_ent):
        if pos + 5 > str_off:
            raise FormatError("T2B düğüm bölümü beklenenden erken bitti.", "Dosya bozuk olabilir.")
        crc, pcount = struct.unpack_from("<IB", data, pos)
        pos += 5
        n_tb = (pcount + 3) // 4
        pad = (4 - ((1 + n_tb) % 4)) % 4
        if pos + n_tb + pad + pcount * 4 > str_off:
            raise FormatError("T2B düğüm parametreleri dizge havuzuna taşıyor.", "Dosya bozuk olabilir.")
        tb = data[pos : pos + n_tb]
        pos += n_tb + pad
        types = [(tb[k // 4] >> (2 * (k % 4))) & 3 for k in range(pcount)]
        param_start = pos
        raw_vals = struct.unpack_from(f"<{pcount}I", data, pos)
        pos += pcount * 4

        for k, t in enumerate(types):
            if t == 0 and raw_vals[k] != _EMPTY:
                all_str_params.append((param_start + k * 4, raw_vals[k]))

        tag = crc_to_name.get(crc, "")
        if tag == "TEXT_INFO" and pcount >= 3 and types[2] == 0:
            off = raw_vals[2]
            if off == _EMPTY:
                continue
            raw_b = read_pool_bytes(off)
            if not raw_b:
                continue
            crc_id, sub_id = raw_vals[0], raw_vals[1]
            variant = raw_vals[3] if pcount >= 4 and types[3] == 1 else 0
            base_k = f"T:{crc_id:08x}:{sub_id}" if variant == 0 else f"T:{crc_id:08x}:{sub_id}:{variant}"
            cnt = seen_keys.get(base_k, 0)
            seen_keys[base_k] = cnt + 1
            key = base_k if cnt == 0 else f"{base_k}#{cnt}"
            slots.append(TextSlot(key, tag, crc_id, sub_id, variant, param_start + 2 * 4, off, raw_b))
        elif tag == "NOUN_INFO" and pcount >= 6 and types[5] == 0:
            off = raw_vals[5]
            if off == _EMPTY:
                continue
            raw_b = read_pool_bytes(off)
            if not raw_b:
                continue
            crc_id, sub_id = raw_vals[0], raw_vals[1]
            base_k = f"N:{crc_id:08x}:{sub_id}"
            cnt = seen_keys.get(base_k, 0)
            seen_keys[base_k] = cnt + 1
            key = base_k if cnt == 0 else f"{base_k}#{cnt}"
            slots.append(TextSlot(key, tag, crc_id, sub_id, 0, param_start + 5 * 4, off, raw_b))

    return ParsedT2b(
        n_entries=n_ent,
        str_off=str_off,
        str_len=str_len,
        str_cnt=str_cnt,
        footer_pos=footer_pos,
        slots=tuple(slots),
        all_str_param_positions=tuple(all_str_params),
    )


def rebuild_text_file(data: bytes, parsed: ParsedT2b, updates: Mapping[int, bytes]) -> bytes:
    """`updates`: ``param_pos -> yeni UTF-8 ham bayt (null hariç)`` ile T2B dosyasını yeniden kurar.

    Hiçbir bayt değişmemişse orijinal ``data`` aynen döndürülür. Paylaşılan havuz ofsetleri
    değişmeyen yuvalar için korunur; yalnızca değişen yuvalar kendi yeni dizge girdilerini alır.
    """
    if not updates:
        return data
    slot_by_pos = {s.param_pos: s for s in parsed.slots}
    effective: dict[int, bytes] = {}
    for ppos, new_raw in updates.items():
        slot = slot_by_pos.get(ppos)
        if slot is not None and new_raw != slot.raw_bytes:
            effective[ppos] = new_raw
    if not effective:
        return data

    # Orijinal havuzu null ile ayrılmış parçalara böl: (eski_ofset, parca_bayt)
    pool_raw = data[parsed.str_off : parsed.str_off + parsed.str_len]
    orig_parts: list[tuple[int, bytes]] = []
    if pool_raw:
        cur = 0
        while cur < len(pool_raw):
            end = pool_raw.find(b"\x00", cur)
            if end < 0:
                orig_parts.append((cur, pool_raw[cur:]))
                break
            orig_parts.append((cur, pool_raw[cur:end]))
            cur = end + 1

    # Hangi orijinal havuz ofsetleri hâlâ değişmeyen en az bir yuva tarafından kullanılıyor?
    kept_offsets: set[int] = set()
    for ppos, old_off in parsed.all_str_param_positions:
        if ppos not in effective:
            kept_offsets.add(old_off)

    # Yeni havuzu kur: önce orijinal sırayla korunan parçalar, sonra değişen yuvaların yeni dizgeleri.
    new_pool = bytearray()
    old_to_new: dict[int, int] = {}
    new_cnt = 0
    for old_off, part_bytes in orig_parts:
        if old_off in kept_offsets:
            old_to_new[old_off] = len(new_pool)
            new_pool.extend(part_bytes)
            new_pool.append(0)
            new_cnt += 1

    new_text_off: dict[bytes, int] = {}
    # Korunan havuzda zaten aynı bayt dizisi varsa yeniden kullanabiliriz (sadece okunan/değişmeyenlerle çakışmaz)
    for old_off, part_bytes in orig_parts:
        if old_off in old_to_new and part_bytes not in new_text_off:
            new_text_off[part_bytes] = old_to_new[old_off]

    header_and_nodes = bytearray(data[: parsed.str_off])
    for ppos, old_off in parsed.all_str_param_positions:
        if ppos in effective:
            new_raw = effective[ppos]
            target_off = new_text_off.get(new_raw)
            if target_off is None:
                target_off = len(new_pool)
                new_pool.extend(new_raw)
                new_pool.append(0)
                new_cnt += 1
                new_text_off[new_raw] = target_off
        else:
            target_off = old_to_new[old_off]
        struct.pack_into("<I", header_and_nodes, ppos, target_off)

    new_str_len = len(new_pool)
    struct.pack_into("<4I", header_and_nodes, 0, parsed.n_entries, parsed.str_off, new_str_len, new_cnt)

    pad_len = (-new_str_len) % _ALIGN
    out = bytearray(header_and_nodes)
    out.extend(new_pool)
    if pad_len:
        out.extend(b"\xff" * pad_len)
    out.extend(data[parsed.footer_pos :])
    return bytes(out)
