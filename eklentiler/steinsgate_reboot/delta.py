"""STEINS;GATE RE:BOOT büyük arşivler için `AADL` v1 aralık-tabanlı delta üreticisi ve doğrulayıcısı.

Büyük M2 arşivleri (`image_hd_body.bin` 1.07 GB, `motion_body.bin` 520.9 MB, `font_body.bin` 91.9 MB)
için yalnızca değişen üye baytlarını saklayan `.delta` dosyaları üretir ve `apply_aadl_delta` ile
SHA-256 düzeyinde birebir doğrular (`exefs/subsdk9` kancasıyla birlikte kullanılır).

Format (`AADL` v1):
  - Başlık (32 bayt): `<4sIQIIQ` -> `b"AADL"`, `version=1`, `new_size`, `num_segs`, `reserved=0`, `data_off`
  - Segment tablosu (`num_segs` * 24 bayt): `<QQQ` -> `(virt_off, length, src_off)`
      * `src_off` bit 63 = 0 -> orijinal RomFS dosyasından oku
      * `src_off` bit 63 = 1 -> `.delta` dosyasından (`src_off & ~(1<<63)`) oku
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
    """Segment listesi ve delta veri parçalarından `AADL` v1 dosyasını paketler."""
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


def build_archive_delta(
    orig: bytes,
    new: bytes,
    plan: list[tuple[int, int, int]],
) -> tuple[bytes, int]:
    """`(new_off, length, orig_off)` planından `AADL` v1 delta üretir (`orig_off < 0` = delta verisi)."""
    segs: list[tuple[bool, int, int]] = []
    blobs: list[bytes] = []
    delta_cur = 0
    for new_off, length, orig_off in plan:
        if length <= 0:
            continue
        if orig_off < 0:
            chunk = new[new_off : new_off + length]
            segs.append((True, delta_cur, length))
            blobs.append(chunk)
            delta_cur += length
        else:
            if orig[orig_off : orig_off + length] != new[new_off : new_off + length]:
                raise ValueError(f"Orijinal segment uyuşmuyor: new={new_off:#x} orig={orig_off:#x} len={length}")
            segs.append((False, orig_off, length))
    return pack_aadl(segs, blobs), delta_cur


def apply_aadl_delta(orig: bytes, delta: bytes) -> bytes:
    """`AADL` v1 delta dosyasını `orig` üzerine uygular (SHA-256 doğrulaması için)."""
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


def verify_delta(orig: bytes, expected_new: bytes, delta: bytes) -> bool:
    """Delta uygulandığında beklenen dosya ile SHA-256'nın birebir tuttuğunu doğrular."""
    rebuilt = apply_aadl_delta(orig, delta)
    return hashlib.sha256(rebuilt).digest() == hashlib.sha256(expected_new).digest()
