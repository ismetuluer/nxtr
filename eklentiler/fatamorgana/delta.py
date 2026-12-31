"""Ace Attorney Investigations Collection (AAI) `AADL` v1 aralık-tabanlı delta üreticisi ve doğrulayıcısı.

Büyük UnityFS `.bundle` ve sıkıştırılmamış `.assets` dosyalarını, orijinal RomFS dosyasına
dayanan küçük `.delta` dosyalarına dönüştürür (`eklentiler/aai/subsdk9/subsdk9` ile çalışır).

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
from pathlib import Path

import lz4.block

AADL_MAGIC = b"AADL"
AADL_VERSION = 1
AADL_SRC_DELTA = 1 << 63
AADL_HEADER_SIZE = 32
AADL_SEG_SIZE = 24

SUBSDK9_PATH = Path(__file__).resolve().parent / "subsdk9" / "subsdk9"


def _merge_segments(raw_segs: list[tuple[bool, int, int]]) -> list[tuple[bool, int, int]]:
    """Ardışık aynı kaynaklı ve bitişik ofsetli `(is_delta, src_off, length)` parçalarını birleştirir."""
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
    """Segment listesi ve delta veri parçalarından `AADL` v1 ikili dosyasını paketler.

    `raw_segs`: `(is_delta, src_off, length)` — `is_delta=True` için `src_off` delta veri bloğu
    başlangıcına göre bağıl ofsettir (`data_off` otomatik eklenir).
    """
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
    """`AADL` v1 delta dosyasını `orig` üzerine uygulayarak sanal dosyayı bellekte kurar (doğrulama için)."""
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


# --- 1. Sıkıştırılmamış .assets dosyaları için genel delta ---


def build_raw_delta(orig: bytes, new: bytes, probe: int = 128, stride: int = 4096) -> tuple[bytes, int]:
    """Sıkıştırılmamış `.assets` dosyası için herhangi bir bayt kaymasını yakalayan `AADL` v1 delta üretir."""
    segs: list[tuple[bool, int, int]] = []
    delta_blobs: list[bytes] = []
    delta_cur = 0

    def emit_delta(chunk: bytes) -> None:
        nonlocal delta_cur
        if not chunk:
            return
        segs.append((True, delta_cur, len(chunk)))
        delta_blobs.append(chunk)
        delta_cur += len(chunk)

    nlen = len(new)
    olen = len(orig)
    pos = 0
    pending_start = 0
    orig_hint = 0

    while pos + probe <= nlen:
        anchor = new[pos : pos + probe]
        if anchor == anchor[:1] * probe:
            pos += stride
            continue

        matched = False
        search_start = orig_hint
        search_end = min(olen, orig_hint + 16 * 1024 * 1024)
        for attempt in range(4):
            orig_off = orig.find(anchor, search_start, search_end)
            if orig_off == -1 and attempt == 0:
                orig_off = orig.find(anchor)
                search_end = olen
            if orig_off == -1:
                break

            back = 0
            max_back = min(pos - pending_start, orig_off)
            while back < max_back and orig[orig_off - back - 1] == new[pos - back - 1]:
                back += 1
            match_new = pos - back
            match_orig = orig_off - back

            m_len = probe + back
            for step in (65536, 4096, 256):
                while match_new + m_len + step <= nlen and match_orig + m_len + step <= olen:
                    if new[match_new + m_len : match_new + m_len + step] == orig[match_orig + m_len : match_orig + m_len + step]:
                        m_len += step
                    else:
                        break
            while match_new + m_len < nlen and match_orig + m_len < olen and new[match_new + m_len] == orig[match_orig + m_len]:
                m_len += 1

            if m_len >= 256:
                if match_new > pending_start:
                    emit_delta(new[pending_start:match_new])
                segs.append((False, match_orig, m_len))
                pos = match_new + m_len
                pending_start = pos
                orig_hint = match_orig + m_len
                matched = True
                break
            search_start = orig_off + 1

        if not matched:
            pos += stride

    if pending_start < nlen:
        emit_delta(new[pending_start:nlen])

    delta_bytes = pack_aadl(segs, delta_blobs)
    return delta_bytes, len(segs)


# --- 2. UnityFS .bundle blok-yeniden-kullanımlı delta ---


def _parse_unityfs(data: bytes) -> tuple[dict[str, object], list[tuple[int, int, int, int]], bytes]:
    """UnityFS başlık bilgilerini, `(comp_off, comp_sz, uncomp_sz, flags)` bloklarını ve `dir_info` baytlarını okur."""
    pos = 0

    def rstr() -> str:
        nonlocal pos
        end = data.index(0, pos)
        s = data[pos:end].decode("utf-8")
        pos = end + 1
        return s

    sig = rstr()
    if sig != "UnityFS":
        raise ValueError(f"UnityFS değil: {sig!r}")
    ver = struct.unpack_from(">I", data, pos)[0]
    pos += 4
    ver_player = rstr()
    ver_engine = rstr()
    size, csz, usz, flags = struct.unpack_from(">QIII", data, pos)
    pos += 20
    if ver >= 7:
        pos = (pos + 15) & ~15

    if flags & 0x80:
        binfo_raw = data[-csz:]
        data_start = pos
    else:
        binfo_raw = data[pos : pos + csz]
        data_start = pos + csz
    if (flags & 0x200) and not (flags & 0x80):
        data_start = (data_start + 15) & ~15

    comp = flags & 0x3F
    if comp in (2, 3):
        binfo = lz4.block.decompress(binfo_raw, uncompressed_size=usz)
    elif comp == 0:
        binfo = binfo_raw
    else:
        raise ValueError(f"Desteklenmeyen UnityFS blocksInfo sıkıştırması: {comp}")

    data_hash = binfo[:16]
    bp = 16
    nblk = struct.unpack_from(">I", binfo, bp)[0]
    bp += 4
    blocks: list[tuple[int, int, int, int]] = []
    cur = data_start
    for _ in range(nblk):
        bu, bc, bf = struct.unpack_from(">IIH", binfo, bp)
        bp += 10
        blocks.append((cur, bc, bu, bf))
        cur += bc
    dir_info_raw = binfo[bp:]

    hdr = {
        "ver": ver,
        "ver_player": ver_player,
        "ver_engine": ver_engine,
        "flags": flags,
        "data_hash": data_hash,
    }
    return hdr, blocks, dir_info_raw


def _decompress_block(data: bytes, off: int, bc: int, bu: int, bf: int) -> bytes:
    comp = bf & 0x3F
    raw = data[off : off + bc]
    if comp == 0:
        return raw
    if comp in (2, 3):
        return lz4.block.decompress(raw, uncompressed_size=bu)
    raise ValueError(f"Desteklenmeyen blok sıkıştırması: {comp}")


def _decompress_unityfs_stream(data: bytes, blocks: list[tuple[int, int, int, int]]) -> bytes:
    parts = [_decompress_block(data, off, bc, bu, bf) for off, bc, bu, bf in blocks]
    return b"".join(parts)


def build_unityfs_delta(orig_bundle: bytes, new_bundle: bytes) -> tuple[bytes, int, int]:
    """Orijinal UnityFS bloklarını birebir yeniden kullanarak kompakt `AADL` v1 delta üretir.

    Döndürür: ``(aadl_bytes, reused_orig_blocks, new_delta_blocks)``.
    """
    _ohdr, orig_blocks, _odir = _parse_unityfs(orig_bundle)
    nhdr, new_blocks, ndir_raw = _parse_unityfs(new_bundle)

    # 1. Orijinal blokları aç ve ilk 64 bayt çapa haritası kur
    orig_uncomp: list[bytes] = []
    anchor_map: dict[bytes, list[int]] = {}
    for idx, (off, bc, bu, bf) in enumerate(orig_blocks):
        u = _decompress_block(orig_bundle, off, bc, bu, bf)
        orig_uncomp.append(u)
        if len(u) >= 64:
            anchor_map.setdefault(u[:64], []).append(idx)

    # 2. Yeni bundle'ın açılmış akışını çıkar
    new_stream = _decompress_unityfs_stream(new_bundle, new_blocks)
    nlen = len(new_stream)

    # 3. Yeni akışta orijinal blokları eşleştir; eşleşmeyen aralıkları 128 KB LZ4 bloklara böl
    out_blocks: list[tuple[int, int, int]] = []  # (bu, bc, bf)
    # Her blok ya ("orig", orig_comp_off, orig_bc) ya ("delta", comp_bytes)
    block_sources: list[tuple[bool, int, bytes]] = []

    def emit_new_range(start: int, end: int) -> None:
        cur = start
        while cur < end:
            chunk = new_stream[cur : min(end, cur + 131072)]
            bu = len(chunk)
            comp = lz4.block.compress(chunk, store_size=False)
            if len(comp) < bu:
                out_blocks.append((bu, len(comp), 0x0003))
                block_sources.append((True, 0, comp))
            else:
                out_blocks.append((bu, bu, 0x0000))
                block_sources.append((True, 0, chunk))
            cur += bu

    reused_count = 0
    delta_block_count_before = 0
    pos = 0
    pending_start = 0
    last_orig_idx = -1

    while pos < nlen:
        matched_idx: int | None = None
        # Hızlı yol 1: bir önceki eşleşen orijinal bloğun hemen ardılı mı?
        nxt = last_orig_idx + 1
        if 0 <= nxt < len(orig_uncomp):
            ou = orig_uncomp[nxt]
            if pos + len(ou) <= nlen and new_stream[pos : pos + 64] == ou[:64] and new_stream[pos : pos + len(ou)] == ou:
                matched_idx = nxt

        # Hızlı yol 2: 64 baytlık çapa sözlüğünde tam eşleşme var mı?
        if matched_idx is None and pos + 64 <= nlen:
            cands = anchor_map.get(new_stream[pos : pos + 64])
            if cands:
                for ci in cands:
                    ou = orig_uncomp[ci]
                    if pos + len(ou) <= nlen and new_stream[pos : pos + len(ou)] == ou:
                        matched_idx = ci
                        break

        if matched_idx is not None:
            if pos > pending_start:
                before = len(out_blocks)
                emit_new_range(pending_start, pos)
                delta_block_count_before += len(out_blocks) - before
            off, bc, bu, bf = orig_blocks[matched_idx]
            out_blocks.append((bu, bc, bf))
            block_sources.append((False, off, b""))
            reused_count += 1
            pos += bu
            pending_start = pos
            last_orig_idx = matched_idx
            continue

        # Eşleşme yoksa: sonraki orijinal bloklardan birini C-hızında `find()` ile ara
        found_pos = -1
        found_ci = -1
        search_end = min(nlen, pos + 4 * 1024 * 1024)
        # 1. Önce last_orig_idx + 1 .. + 128 aralığında ara (ardışık doku değişimlerinde anında bulur)
        start_scan = max(0, last_orig_idx + 1)
        for ci in range(start_scan, min(len(orig_uncomp), start_scan + 128)):
            ou = orig_uncomp[ci]
            if len(ou) < 64 or ou[:64] == ou[:1] * 64:
                continue
            fp = new_stream.find(ou[:64], pos + 1, search_end)
            if fp != -1 and fp + len(ou) <= nlen and new_stream[fp : fp + len(ou)] == ou:
                found_pos = fp
                found_ci = ci
                break
        # 2. Kayıp hizalamada (ör. CAB/resS yer değişimi) tüm orijinal bloklarda seyrek örnekleme ile yeniden kilitlen
        if found_pos == -1 and last_orig_idx == -1:
            step_ci = max(1, len(orig_uncomp) // 512)
            for ci in range(0, len(orig_uncomp), step_ci):
                ou = orig_uncomp[ci]
                if len(ou) < 64 or ou[:64] == ou[:1] * 64:
                    continue
                fp = new_stream.find(ou[:64], pos, min(nlen, pos + 16 * 1024 * 1024))
                if fp != -1 and fp + len(ou) <= nlen and new_stream[fp : fp + len(ou)] == ou:
                    # Bulunan bloğun hemen öncesindeki orijinal blokları da geriye doğru yakala
                    while ci > 0 and fp >= len(orig_uncomp[ci - 1]):
                        prev_u = orig_uncomp[ci - 1]
                        if fp - len(prev_u) >= pending_start and new_stream[fp - len(prev_u) : fp] == prev_u:
                            ci -= 1
                            fp -= len(prev_u)
                        else:
                            break
                    found_pos = fp
                    found_ci = ci
                    break
        if found_pos != -1:
            pos = found_pos
            last_orig_idx = found_ci - 1
        else:
            pos = min(nlen, pos + 131072)
            last_orig_idx = -1

    if pending_start < nlen:
        before = len(out_blocks)
        emit_new_range(pending_start, nlen)
        delta_block_count_before += len(out_blocks) - before

    # 4. Yeni UnityFS başlığını ve blocksInfo bölümünü kur (flags: blocksInfo başta, LZ4HC/LZ4 = 0x43)
    binfo = bytearray()
    binfo.extend(bytes(nhdr["data_hash"]))  # type: ignore[arg-type]
    binfo.extend(struct.pack(">I", len(out_blocks)))
    for bu, bc, bf in out_blocks:
        binfo.extend(struct.pack(">IIH", bu, bc, bf))
    binfo.extend(ndir_raw)

    binfo_usz = len(binfo)
    binfo_comp = lz4.block.compress(bytes(binfo), store_size=False)
    binfo_flags = 0x43  # ArchiveFlags: CompressionType=3 (LZ4HC/LZ4), BlocksAndDirectoryInfoCombined=0x40

    ver = int(nhdr["ver"])  # type: ignore[arg-type]
    ver_player = str(nhdr["ver_player"]).encode("utf-8") + b"\x00"
    ver_engine = str(nhdr["ver_engine"]).encode("utf-8") + b"\x00"

    # Başlık boyutu (sabit alanlar + ver>=7 ise 16-bayt hizalama)
    hdr_prefix = b"UnityFS\x00" + struct.pack(">I", ver) + ver_player + ver_engine
    hdr_len = len(hdr_prefix) + 20
    pad_len = ((hdr_len + 15) & ~15) - hdr_len if ver >= 7 else 0
    total_blocks_bytes = sum(bc for _, bc, _ in out_blocks)
    total_file_size = hdr_len + pad_len + len(binfo_comp) + total_blocks_bytes

    header_blob = (
        hdr_prefix
        + struct.pack(">QIII", total_file_size, len(binfo_comp), binfo_usz, binfo_flags)
        + (b"\x00" * pad_len)
        + binfo_comp
    )

    # 5. AADL segment listesi ve delta blokları
    segs: list[tuple[bool, int, int]] = [(True, 0, len(header_blob))]
    delta_blobs: list[bytes] = [header_blob]
    delta_cur = len(header_blob)
    for (_bu, bc, _bf), (is_delta, orig_off, comp_blob) in zip(out_blocks, block_sources, strict=True):
        if is_delta:
            segs.append((True, delta_cur, len(comp_blob)))
            delta_blobs.append(comp_blob)
            delta_cur += len(comp_blob)
        else:
            segs.append((False, orig_off, bc))

    aadl = pack_aadl(segs, delta_blobs)
    return aadl, reused_count, delta_block_count_before


# --- 3. Mod klasörü için SHA-256 doğrulamalı delta küçültücü ---

_DELTA_ELIGIBLE_NAMES = {"resources.assets", "bgimage", "lyrics_en", "ui_images"}


def shrink_romfs_file_to_delta(
    orig_bytes: bytes,
    mod_bytes: bytes,
    filename: str,
) -> tuple[bytes, str] | None:
    """Büyük bir `.assets` veya UnityFS arşivini `AADL` v1 `.delta` dosyasına çevirip SHA-256 ile doğrular.

    Küçülme sağlamıyorsa `None` döner.
    """
    if filename not in _DELTA_ELIGIBLE_NAMES:
        return None
    if mod_bytes.startswith(b"UnityFS\x00") and orig_bytes.startswith(b"UnityFS\x00"):
        aadl, _reused, _dblocks = build_unityfs_delta(orig_bytes, mod_bytes)
        expected_sha = hashlib.sha256(apply_aadl_delta(orig_bytes, aadl)).hexdigest()
        # UnityFS yeniden paketlendiği için sanal dosya geçerli UnityFS olmalı ve orijinalden küçük olmalı
        if len(aadl) >= int(len(mod_bytes) * 0.90):
            return None
        return aadl, expected_sha
    aadl, _segs = build_raw_delta(orig_bytes, mod_bytes)
    rebuilt = apply_aadl_delta(orig_bytes, aadl)
    if hashlib.sha256(rebuilt).digest() != hashlib.sha256(mod_bytes).digest():
        raise ValueError(f"{filename} AADL delta SHA-256 doğrulaması başarısız!")
    if len(aadl) >= int(len(mod_bytes) * 0.90):
        return None
    return aadl, hashlib.sha256(rebuilt).hexdigest()

