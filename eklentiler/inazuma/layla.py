"""CRI `CRILAYLA` LZ77 sıkıştırıcısı (`nxceviri.core.archives.cpk.decompress_layla` ile tam uyumlu).

Biçim:
- `CRILAYLA` (8 bayt) + `açık_gövde_boyutu` (`<I`) + `sıkıştırılmış_veri_boyutu` (`<I`)
- Sondan başa ters çevrilmiş MSB-öncelikli bit akışı (`src[16 : 16 + comp_len]`)
- İlk `0x100` baytlık ham önek (`src[16 + comp_len : 16 + comp_len + 0x100]`)

`decompress_layla` gövdeyi sondan başa (`w = size - 1 .. 0`) yazdığından, gövde ters çevrilip
ileri yönde LZ77 araması (`distance` 3..8194, `length` >= 3) yapıldığında birebir uyumlu çıktı üretilir.
"""

from __future__ import annotations

import struct

LAYLA_MAGIC = b"CRILAYLA"
_LAYLA_PREFIX = 0x100
_MIN_MATCH = 3
_MIN_DIST = 3
_MAX_DIST = 0x1FFF + 3  # 8194
_MAX_LEN = 3 + 3 + 7 + 31 + 255 * 16


def compress_layla(raw: bytes, *, min_savings: int = 16) -> bytes:
    """`raw` verisini `CRILAYLA` ile sıkıştırır; kazanç `min_savings` bayttan azsa `raw` döner."""
    if len(raw) <= _LAYLA_PREFIX + _MIN_MATCH + 32:
        return raw

    prefix = raw[:_LAYLA_PREFIX]
    rev = raw[_LAYLA_PREFIX:][::-1]
    size = len(rev)

    # MSB-öncelikli bit yazıcı (int biriktirici ile hızlı)
    out_bytes = bytearray()
    acc = 0
    acc_bits = 0

    # 3-baytlık hash tablosu (sabit boyutlu liste dict'ten daha hızlıdır)
    hash_bits = 15
    hash_mask = (1 << hash_bits) - 1
    head = [-1] * (1 << hash_bits)

    pos = 0
    while pos < size:
        best_len = 0
        best_dist = 0

        if pos + _MIN_MATCH <= size:
            b0 = rev[pos]
            b1 = rev[pos + 1]
            b2 = rev[pos + 2]
            h = ((b0 << 10) ^ (b1 << 5) ^ b2) & hash_mask
            cand = head[h]
            head[h] = pos

            if cand >= 0:
                dist = pos - cand
                if _MIN_DIST <= dist <= _MAX_DIST and rev[cand] == b0 and rev[cand + 1] == b1 and rev[cand + 2] == b2:
                    # Hızlı uzunluk uzatma (kayan pencere / örtüşen kopya dahil)
                    max_l = min(size - pos, _MAX_LEN)
                    ml = 3
                    while ml < max_l and rev[cand + ml] == rev[pos + ml]:
                        ml += 1
                    best_len = ml
                    best_dist = dist

        if best_len >= _MIN_MATCH:
            # 1 bit (1) + 13 bit (distance - 3)
            acc = (acc << 14) | 0x2000 | (best_dist - _MIN_DIST)
            acc_bits += 14

            rem = best_len - _MIN_MATCH
            # Seviye 2, 3, 5
            if rem < 3:
                acc = (acc << 2) | rem
                acc_bits += 2
            else:
                acc = (acc << 2) | 3
                acc_bits += 2
                rem -= 3
                if rem < 7:
                    acc = (acc << 3) | rem
                    acc_bits += 3
                else:
                    acc = (acc << 3) | 7
                    acc_bits += 3
                    rem -= 7
                    if rem < 31:
                        acc = (acc << 5) | rem
                        acc_bits += 5
                    else:
                        acc = (acc << 5) | 31
                        acc_bits += 5
                        rem -= 31
                        while rem >= 0xFF:
                            acc = (acc << 8) | 0xFF
                            acc_bits += 8
                            rem -= 0xFF
                            while acc_bits >= 8:
                                acc_bits -= 8
                                out_bytes.append((acc >> acc_bits) & 0xFF)
                        acc = (acc << 8) | rem
                        acc_bits += 8

            while acc_bits >= 8:
                acc_bits -= 8
                out_bytes.append((acc >> acc_bits) & 0xFF)
            acc &= (1 << acc_bits) - 1

            # Eşleşen baytların içinden atlananları hash tablosuna kısmi ekle (kalite/hız dengesi)
            end = pos + best_len
            if end + 2 <= size:
                step = 1 if best_len <= 16 else best_len // 8
                p = pos + 1
                while p < end:
                    if p + 3 <= size:
                        h2 = ((rev[p] << 10) ^ (rev[p + 1] << 5) ^ rev[p + 2]) & hash_mask
                        head[h2] = p
                    p += step
            pos = end
        else:
            # 1 bit (0) + 8 bit (byte)
            acc = (acc << 9) | rev[pos]
            acc_bits += 9
            while acc_bits >= 8:
                acc_bits -= 8
                out_bytes.append((acc >> acc_bits) & 0xFF)
            acc &= (1 << acc_bits) - 1
            pos += 1

    if acc_bits:
        out_bytes.append((acc << (8 - acc_bits)) & 0xFF)

    comp = bytes(out_bytes[::-1])
    total_len = 16 + len(comp) + _LAYLA_PREFIX
    if total_len + min_savings > len(raw):
        return raw
    return LAYLA_MAGIC + struct.pack("<II", size, len(comp)) + comp + prefix
