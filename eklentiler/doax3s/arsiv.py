"""DEAD OR ALIVE Xtreme 3 Scarlet Koei Tecmo pkgi/lnk katmanlı arşiv okuyucu ve 06/ yama yazıcısı.

Oyun 00/..06/ katmanlarını (package_data.bin + data_XX.lnk) üst üste bindirerek okur.
- Okuma: 00/data_00.lnk üzerinden 00..06 birleşik sanal görünümü sunulur (en yüksek katman geçerlidir).
- Yazma: 4.1 GB'lık 00/data_00.lnk'ye HİÇ DOKUNMADAN, yalnızca değişen dosyalar en üst katman olan
  06/data_06.lnk + 06/package_data.bin içine (mevcut 06 üyeleri korunarak) yazılır.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nxceviri.core.formats.base import FormatError

LAYERS: tuple[str, ...] = ("00", "01", "02", "03", "04", "05", "06")
PRIMARY_LNK = "00/data_00.lnk"
OVERLAY_LAYER = "06"
OVERLAY_LNK = f"{OVERLAY_LAYER}/data_{OVERLAY_LAYER}.lnk"
OVERLAY_PKG = f"{OVERLAY_LAYER}/package_data.bin"

_LNK_ALIGN = 0x800
_CHUNK_SIZE = 0x4000


def _align(n: int, a: int) -> int:
    return (n + a - 1) & ~(a - 1)


@dataclass(frozen=True)
class BtifEntry:
    layer: str
    rel_path: str
    full_name: str
    hash_val: int
    file_type: int
    flags: int
    uncomp_size: int
    lnk_id: int
    lnk_idx: int
    is_loose: bool  # True if not stored inside data_XX.lnk (e.g. .tss)


def parse_btif(pkg_data: bytes, layer: str) -> list[BtifEntry]:
    if len(pkg_data) < 0x50 or pkg_data[:8] != b"pkginfo\x00":
        raise FormatError(f"{layer}/package_data.bin geçerli bir pkginfo dosyası değil.")
    hdr_sz, _total_sz, n1, _n2 = struct.unpack_from("<4I", pkg_data, 0x0C)
    if n1 < 2:
        raise FormatError(f"{layer}/package_data.bin bölüm sayısı eksik.")
    offs = struct.unpack_from(f"<{n1}I", pkg_data, hdr_sz)
    btif = pkg_data[offs[1] : offs[2]]
    if len(btif) < 0x30 or btif[:4] != b"btif":
        raise FormatError(f"{layer}/package_data.bin içinde btif bölümü bulunamadı.")
    cnt1, _cnt2 = struct.unpack_from("<2I", btif, 8)
    esz, _nsz, _u1, _u2 = struct.unpack_from("<4I", btif, 0x20)
    str_base = 0x30 + esz
    prefix = f"{layer}/"
    entries: list[BtifEntry] = []
    for i in range(cnt1):
        vals = struct.unpack_from("<11I", btif, 0x30 + i * 0x2C)
        hval, f1, name_off, _f3, _f4, f5, uncomp_sz, _f7, _f8, f9, lnk_idx = vals
        s_start = str_base + name_off
        s_end = btif.index(b"\x00", s_start)
        full_name = btif[s_start:s_end].decode("ascii", errors="replace")
        rel = full_name[len(prefix) :] if full_name.startswith(prefix) else full_name
        is_loose = f9 == 0
        entries.append(
            BtifEntry(
                layer=layer,
                rel_path=rel,
                full_name=full_name,
                hash_val=hval,
                file_type=f1,
                flags=f5,
                uncomp_size=uncomp_sz,
                lnk_id=f9,
                lnk_idx=lnk_idx,
                is_loose=is_loose,
            )
        )
    return entries


def decompress_lnk_chunks(raw: bytes, uncomp_size: int) -> bytes:
    out = bytearray()
    pos = 0
    while len(out) < uncomp_size and pos + 4 <= len(raw):
        (hdr,) = struct.unpack_from("<I", raw, pos)
        is_z = bool(hdr & 0x8000)
        sz = hdr & 0x7FFF
        if sz == 0:
            break
        payload = raw[pos + 4 : pos + 4 + sz]
        if is_z:
            out.extend(zlib.decompress(payload))
        else:
            out.extend(payload)
        pos = _align(pos + 4 + sz, 16)
    if len(out) != uncomp_size:
        raise FormatError(f"LNK açma boyutu uyuşmadı ({len(out)} != {uncomp_size}).")
    return bytes(out)


def compress_lnk_chunks(data: bytes) -> bytes:
    if not data:
        return b""
    out = bytearray()
    for pos in range(0, len(data), _CHUNK_SIZE):
        chunk = data[pos : pos + _CHUNK_SIZE]
        comp = zlib.compress(chunk, level=6)
        if len(comp) < len(chunk) and len(comp) <= 0x7FFF:
            out.extend(struct.pack("<I", 0x8000 | len(comp)))
            out.extend(comp)
            pad = _align(4 + len(comp), 16) - (4 + len(comp))
            out.extend(b"\x00" * pad)
        else:
            out.extend(struct.pack("<I", len(chunk)))
            out.extend(chunk)
            pad = _align(4 + len(chunk), 16) - (4 + len(chunk))
            out.extend(b"\x00" * pad)
    return bytes(out)


def read_lnk_raw_record(lnk_storage: Any, lnk_idx: int) -> tuple[int, int, int, int]:
    rec = lnk_storage.read(0x20 + lnk_idx * 32, 32)
    off, uncomp_sz, comp_sz, is_comp = struct.unpack("<4Q", rec)
    return off, uncomp_sz, comp_sz, is_comp


def read_lnk_entry(lnk_storage: Any, lnk_idx: int) -> bytes:
    off, uncomp_sz, comp_sz, is_comp = read_lnk_raw_record(lnk_storage, lnk_idx)
    raw = lnk_storage.read(off, comp_sz if is_comp else uncomp_sz)
    if not is_comp:
        return bytes(raw)
    return decompress_lnk_chunks(raw, uncomp_sz)


class Doax3sArchiveReader:
    """00..06 katmanlarını birleştirerek en güncel üyeleri okuyan arşiv okuyucu."""

    def __init__(self, game: Any) -> None:
        self._game = game
        self._merged: dict[str, BtifEntry] = {}
        self._lnks: dict[str, Any] = {}
        for layer in LAYERS:
            pkg_path = f"{layer}/package_data.bin"
            lnk_path = f"{layer}/data_{layer}.lnk"
            if pkg_path not in game.files or lnk_path not in game.files:
                continue
            pkg_bytes = game.open(pkg_path).read_all()
            for entry in parse_btif(pkg_bytes, layer):
                if entry.is_loose:
                    continue
                self._merged[entry.rel_path] = entry
            self._lnks[layer] = game.open(lnk_path)

    def members(self) -> dict[str, int]:
        return {rel: e.uncomp_size for rel, e in self._merged.items()}

    def read(self, member: str) -> bytes:
        entry = self._merged.get(member)
        if entry is None:
            raise FormatError(f"Arşiv üyesi bulunamadı: {member}")
        return read_lnk_entry(self._lnks[entry.layer], entry.lnk_idx)


def _rebuild_overlay_layer(
    changes: Mapping[str, bytes],
    game: Any,
    target_layer: str = OVERLAY_LAYER,
) -> dict[str, bytes]:
    """Değişen üyeleri target_layer (varsayılan 06/) katmanına yazarak küçük delta mod üretir."""
    pkg_path = f"{target_layer}/package_data.bin"
    lnk_path = f"{target_layer}/data_{target_layer}.lnk"
    if pkg_path not in game.files or lnk_path not in game.files:
        raise FormatError(f"Güncelleme katmanı bulunamadı: {pkg_path} / {lnk_path}")

    # Tüm katmanlardan referans meta (hash, file_type, flags) topla
    meta_by_rel: dict[str, BtifEntry] = {}
    for layer in LAYERS:
        p = f"{layer}/package_data.bin"
        if p in game.files:
            for e in parse_btif(game.open(p).read_all(), layer):
                if not e.is_loose:
                    meta_by_rel[e.rel_path] = e

    # Mevcut 06/ katmanını oku
    orig_pkg = game.open(pkg_path).read_all()
    orig_lnk = game.open(lnk_path)
    orig_lnk_head = orig_lnk.read(0, 0x20)
    lnk_magic = orig_lnk_head[:8]
    orig_entries = parse_btif(orig_pkg, target_layer)
    lnk_id = next((e.lnk_id for e in orig_entries if not e.is_loose), 0x496A9E96)

    # Mevcut 06/ üyeleri + yeni/güncellenen üyeler
    # Her kayıt: (rel_path, meta_entry, raw_compressed_bytes, uncomp_size, is_comp)
    final_records: list[tuple[str, BtifEntry, bytes, int, int]] = []
    seen: set[str] = set()

    def _pack_member(new_data: bytes, ref_flags: int) -> tuple[bytes, int]:
        if ref_flags & 0x40000000:
            return compress_lnk_chunks(new_data), 1
        return new_data, 0

    for e in orig_entries:
        if e.is_loose:
            continue
        seen.add(e.rel_path)
        if e.rel_path in changes:
            new_data = changes[e.rel_path]
            blob, is_c = _pack_member(new_data, e.flags)
            final_records.append((e.rel_path, e, blob, len(new_data), is_c))
        else:
            # Değişmeyen 06/ üyesini ham sıkıştırılmış baytlarıyla bayt-bayt koru
            off, usz, csz, is_c = read_lnk_raw_record(orig_lnk, e.lnk_idx)
            raw_slice = orig_lnk.read(off, csz if is_c else usz)
            final_records.append((e.rel_path, e, bytes(raw_slice), usz, is_c))

    for rel, new_data in sorted(changes.items()):
        if rel in seen:
            continue
        ref = meta_by_rel.get(rel)
        if ref is None:
            raise FormatError(f"Katman meta bilgisi bulunamadı (bilinmeyen dosya): {rel}")
        blob, is_c = _pack_member(new_data, ref.flags)
        final_records.append((rel, ref, blob, len(new_data), is_c))

    # 1. Yeni data_06.lnk oluştur
    cnt = len(final_records)
    hdr_sz = max(_LNK_ALIGN, _align(0x20 + cnt * 32, _LNK_ALIGN))
    lnk_hdr = bytearray(hdr_sz)
    lnk_hdr[0:8] = lnk_magic
    lnk_body = bytearray()
    cur = hdr_sz
    for idx, (_rel, _ref, raw_blob, usz, is_c) in enumerate(final_records):
        csz = len(raw_blob) if is_c else usz
        struct.pack_into("<4Q", lnk_hdr, 0x20 + idx * 32, cur, usz, csz, is_c)
        lnk_body.extend(raw_blob)
        padded = _align(len(raw_blob), _LNK_ALIGN)
        lnk_body.extend(b"\x00" * (padded - len(raw_blob)))
        cur += padded
    struct.pack_into("<3Q", lnk_hdr, 8, cnt, cur, _LNK_ALIGN)
    new_lnk_bytes = bytes(lnk_hdr) + bytes(lnk_body)

    # 2. Yeni 06/package_data.bin oluştur (sec[0], sec[2..5] korunur, yalnızca sec[1] btif yenilenir)
    hdr_sz_pkg, _old_total, n1, _n2 = struct.unpack_from("<4I", orig_pkg, 0x0C)
    offs = list(struct.unpack_from(f"<{n1}I", orig_pkg, hdr_sz_pkg))
    old_btif = orig_pkg[offs[1] : offs[2]]
    _old_esz, _old_nsz, old_u1, old_u2 = struct.unpack_from("<4I", old_btif, 0x20)
    # 96-bayt sabit sonluğu orijinal btif'ten koru
    old_tail_start = 0x30 + old_u2
    tail_96 = old_btif[old_tail_start : old_tail_start + 96]
    if len(tail_96) < 96:
        tail_96 = tail_96.ljust(96, b"\x00")

    lnk_name_b = f"{target_layer}/data_{target_layer}.lnk\x00".encode("ascii")
    file_names = bytearray()
    lnk_names = bytearray(f"{target_layer}\x00".encode("ascii"))
    entries_buf = bytearray()
    for idx, (rel, ref, _blob, usz, _is_c) in enumerate(final_records):
        name_off = len(file_names)
        file_names.extend(f"{target_layer}/{rel}\x00".encode("ascii"))
        f3_off = len(lnk_names)
        lnk_names.extend(lnk_name_b)
        entries_buf.extend(
            struct.pack(
                "<11I",
                ref.hash_val,
                ref.file_type,
                name_off,
                f3_off,
                0xFFFFFFFF,
                ref.flags,
                usz,
                0,
                0,
                lnk_id,
                idx,
            )
        )

    new_esz = len(entries_buf)
    new_nsz = new_esz + len(file_names)
    new_u2 = new_nsz + len(lnk_names)
    btif_buf = bytearray(0x30)
    btif_buf[0:8] = b"btif\x00\x00\x01\x00"
    struct.pack_into("<2I", btif_buf, 8, cnt, cnt)
    struct.pack_into("<4I", btif_buf, 0x20, new_esz, new_nsz, old_u1 or 12, new_u2)
    btif_buf.extend(entries_buf)
    btif_buf.extend(file_names)
    btif_buf.extend(lnk_names)
    btif_buf.extend(tail_96)
    btif_buf.extend(b"\x00" * (_align(len(btif_buf), 16) - len(btif_buf)))

    delta = len(btif_buf) - len(old_btif)
    new_offs = list(offs)
    for i in range(2, len(new_offs)):
        new_offs[i] += delta
    new_total = len(orig_pkg) + delta

    new_pkg = bytearray(orig_pkg[: offs[1]])
    struct.pack_into("<I", new_pkg, 0x10, new_total)
    struct.pack_into(f"<{n1}I", new_pkg, hdr_sz_pkg, *new_offs)
    new_pkg.extend(btif_buf)
    new_pkg.extend(orig_pkg[offs[2] :])

    return {
        lnk_path: new_lnk_bytes,
        pkg_path: bytes(new_pkg),
    }


class Doax3sArchiveFormat:
    """NXTR ArchiveFormat uygulaması: 00/data_00.lnk birleşik okuma, 06/ katmanına delta yazma."""

    name = "doax3s_lnk"
    label = "DOAX3 Scarlet LNK arşivi"
    suffixes = (".lnk",)

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/").lower()
        return norm == PRIMARY_LNK and len(head) >= 8 and head[:4] == b"b000"

    def open(self, game: Any, path: str) -> Doax3sArchiveReader:
        return Doax3sArchiveReader(game)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: Any) -> dict[str, bytes]:
        merged_changes: dict[str, bytes] = {}
        for _arch_path, members in changes.items():
            merged_changes.update(members)
        if not merged_changes:
            return {}
        return _rebuild_overlay_layer(merged_changes, game, OVERLAY_LAYER)
