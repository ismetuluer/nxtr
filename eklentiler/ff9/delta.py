"""FINAL FANTASY IX `AADL` v1 aralık-tabanlı delta üreticisi ve doğrulayıcısı.

`Data/resources.assets` (~196 MB) gibi büyük sıkıştırılmamış Unity `.assets` dosyalarında
yalnızca değişen segmentleri `.delta` dosyasına yazar; değişmeyen bloklar orijinal RomFS'ten
okunur (`exefs/subsdk9` kancası ile ~196 MB yerine ~5–15 MB mod boyutu).

Format (`AADL` v1):
  - Başlık (32 bayt): `<4sIQIIQ` → `b"AADL"`, `version=1`, `new_size`, `num_segs`, `reserved=0`, `data_off`
  - Segment tablosu (`num_segs` × 24 bayt): `<QQQ` → `(virt_off, length, src_off)`
      * `src_off` bit 63 = 0 → orijinal RomFS dosyasından oku
      * `src_off` bit 63 = 1 → `.delta` dosyasından (`src_off & ~(1<<63)`) oku
  - Delta veri bloğu (`data_off` konumundan dosya sonuna kadar)
"""

from __future__ import annotations

import hashlib
import struct

AADL_MAGIC = b"AADL"
AADL_VERSION = 1
AADL_SRC_DELTA = 1 << 63
AADL_HEADER_SIZE = 32
AADL_SEG_SIZE = 24


def _merge_segments(raw_segs: list[tuple[bool, int, int]]) -> list[tuple[bool, int, int]]:
    merged: list[tuple[bool, int, int]] = []
    for is_delta, src_off, length in raw_segs:
        if length <= 0:
            continue
        if merged and merged[-1][0] == is_delta and merged[-1][1] + merged[-1][2] == src_off:
            merged[-1] = (is_delta, merged[-1][1], merged[-1][2] + length)
        else:
            merged.append((is_delta, src_off, length))
    return merged


def pack_aadl(raw_segs: list[tuple[bool, int, int]], delta_blobs: list[bytes]) -> bytes:
    merged = _merge_segments(raw_segs)
    num_segs = len(merged)
    data_off = AADL_HEADER_SIZE + num_segs * AADL_SEG_SIZE
    new_size = sum(length for _, _, length in merged)

    out = bytearray(data_off)
    struct.pack_into("<4sIQIIQ", out, 0, AADL_MAGIC, AADL_VERSION, new_size, num_segs, 0, data_off)

    virt = 0
    pos = AADL_HEADER_SIZE
    for is_delta, src_off, length in merged:
        encoded_src = ((data_off + src_off) | AADL_SRC_DELTA) if is_delta else src_off
        struct.pack_into("<QQQ", out, pos, virt, length, encoded_src)
        pos += AADL_SEG_SIZE
        virt += length

    for blob in delta_blobs:
        out.extend(blob)
    return bytes(out)


def apply_aadl_delta(orig: bytes, delta: bytes) -> bytes:
    if len(delta) < AADL_HEADER_SIZE:
        raise ValueError("AADL delta dosyası çok kısa.")
    magic, ver, new_size, num_segs, _res, _data_off = struct.unpack_from("<4sIQIIQ", delta, 0)
    if magic != AADL_MAGIC or ver != AADL_VERSION or num_segs == 0:
        raise ValueError(f"Geçersiz AADL başlığı: {magic!r} v{ver} segs={num_segs}")

    out = bytearray(new_size)
    pos = AADL_HEADER_SIZE
    for _ in range(num_segs):
        virt, length, src_off = struct.unpack_from("<QQQ", delta, pos)
        pos += AADL_SEG_SIZE
        if src_off & AADL_SRC_DELTA:
            off = src_off & ~AADL_SRC_DELTA
            out[virt : virt + length] = delta[off : off + length]
        else:
            out[virt : virt + length] = orig[src_off : src_off + length]
    return bytes(out)


def build_raw_delta(orig: bytes, new: bytes, probe: int = 128, stride: int = 4096) -> bytes:
    """Sıkıştırılmamış `.assets` dosyası için kayma-duyarlı `AADL` v1 delta üretir ve SHA-256 ile doğrular."""
    orig_index: dict[bytes, int] = {}
    for off in range(0, max(0, len(orig) - probe + 1), stride):
        key = orig[off : off + probe]
        if key not in orig_index:
            orig_index[key] = off

    segs: list[tuple[bool, int, int]] = []
    delta_blobs: list[bytes] = []
    delta_cur = 0
    pos = 0
    n = len(new)

    while pos < n:
        match_orig = -1
        if pos + probe <= n:
            cand = orig_index.get(new[pos : pos + probe])
            if cand is not None:
                match_orig = cand
        if match_orig >= 0:
            # Eşleşmeyi ileriye doğru uzat
            m_len = probe
            max_len = min(n - pos, len(orig) - match_orig)
            step = 4096
            while (
                m_len + step <= max_len
                and new[pos + m_len : pos + m_len + step] == orig[match_orig + m_len : match_orig + m_len + step]
            ):
                m_len += step
            while m_len < max_len and new[pos + m_len] == orig[match_orig + m_len]:
                m_len += 1
            segs.append((False, match_orig, m_len))
            pos += m_len
        else:
            # Sonraki eşleşmeye kadar delta olarak topla (herhangi bir bayt kaymasını yakalamak için 1 bayt adım)
            start = pos
            pos += 1
            while pos + probe <= n and new[pos : pos + probe] not in orig_index:
                pos += 1
            if pos + probe > n:
                pos = n
            blob = new[start:pos]
            segs.append((True, delta_cur, len(blob)))
            delta_blobs.append(blob)
            delta_cur += len(blob)

    delta = pack_aadl(segs, delta_blobs)
    rebuilt = apply_aadl_delta(orig, delta)
    if hashlib.sha256(rebuilt).digest() != hashlib.sha256(new).digest():
        raise ValueError("AADL delta SHA-256 doğrulaması başarısız!")
    return delta
