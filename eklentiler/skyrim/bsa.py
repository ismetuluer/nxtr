"""Bethesda BSA v105 (Skyrim Special Edition / Switch) arşiv okuyucu ve yeniden kurucu.

Yalnızca başlık ve dizin belleğe alınır; üyeler istendikçe ofsetten okunur. Yeniden kurarken
değişmeyen üyelerin ham baytları (sıkıştırma ve gömülü ad dahil) doğrudan kopyalanır.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass

import lz4.frame

from nxceviri.core.formats.base import ByteSource, FormatError, GameFiles

MAGIC = b"BSA\x00"
VERSION_SSE = 105
HEADER_SIZE = 36

FLAG_HAS_DIR_NAMES = 0x1
FLAG_HAS_FILE_NAMES = 0x2
FLAG_COMPRESSED = 0x4
FLAG_EMBED_NAMES = 0x100
SIZE_TOGGLE_COMPRESSED = 0x40000000
SIZE_MASK = 0x3FFFFFFF


def bsa_hash(name: str, ext: str = "") -> int:
    """Standart Bethesda BSA 64-bit yol/dosya adı özeti (küçük harf, ters eğik çizgi)."""
    norm = name.lower().replace("/", "\\")
    ext_low = ext.lower()
    if not norm:
        return 0
    raw = norm.encode("latin1")
    h1 = raw[-1] | ((raw[-2] << 8) if len(raw) > 2 else 0) | (len(raw) << 16) | (raw[0] << 24)
    if ext_low == ".kf":
        h1 |= 0x80
    elif ext_low == ".nif":
        h1 |= 0x8000
    elif ext_low == ".dds":
        h1 |= 0x8080
    elif ext_low == ".wav":
        h1 |= 0x80000000
    h2 = 0
    for ch in raw[1:-2]:
        h2 = ((h2 * 0x1003F) + ch) & 0xFFFFFFFF
    h3 = 0
    for ch in ext_low.encode("latin1"):
        h3 = ((h3 * 0x1003F) + ch) & 0xFFFFFFFF
    h2 = (h2 + h3) & 0xFFFFFFFF
    return (h2 << 32) | (h1 & 0xFFFFFFFF)


def _split_folder_file(member_path: str) -> tuple[str, str]:
    norm = member_path.replace("\\", "/").strip("/")
    if "/" in norm:
        folder, fname = norm.rsplit("/", 1)
        return folder.replace("/", "\\"), fname
    return "", norm


def _file_hash(fname: str) -> int:
    if "." in fname:
        stem, ext = fname.rsplit(".", 1)
        return bsa_hash(stem, "." + ext)
    return bsa_hash(fname, "")


@dataclass
class _FileRec:
    name_hash: int
    fname: str
    full_path: str
    size_raw: int
    offset: int
    is_compressed: bool

    @property
    def raw_size(self) -> int:
        return self.size_raw & SIZE_MASK


@dataclass
class _FolderRec:
    name_hash: int
    dname: str  # ters eğik çizgili orijinal klasör adı ("" olabilir)
    pad: int
    files: list[_FileRec]


@dataclass
class _BsaIndex:
    archive_flags: int
    file_flags: int
    folders: list[_FolderRec]
    by_path: dict[str, _FileRec]
    by_lower: dict[str, _FileRec]


def _parse_index(source: ByteSource, path: str) -> _BsaIndex:
    if source.size < HEADER_SIZE:
        raise FormatError(f"BSA arşivi çok kısa: {path}")
    header = source.read(0, HEADER_SIZE)
    magic, ver, off, aflags, fc, filec, tfnamel, tfilenamel, fflags = struct.unpack("<4sIIIIIIII", header)
    if magic != MAGIC or ver != VERSION_SSE:
        raise FormatError(f"Desteklenmeyen BSA sürümü ({magic!r}, v{ver}): {path}")
    if off < HEADER_SIZE:
        raise FormatError(f"Geçersiz BSA başlık ofseti ({off}): {path}")

    fr_data = source.read(off, fc * 24)
    if len(fr_data) < fc * 24:
        raise FormatError(f"BSA klasör tablosu eksik: {path}")

    has_dir = bool(aflags & FLAG_HAS_DIR_NAMES)
    has_fn = bool(aflags & FLAG_HAS_FILE_NAMES)
    def_comp = bool(aflags & FLAG_COMPRESSED)

    fb_size = (fc if has_dir else 0) + tfnamel + filec * 16
    meta = source.read(off + fc * 24, fb_size + tfilenamel)
    if len(meta) < fb_size + tfilenamel:
        raise FormatError(f"BSA dosya dizini eksik: {path}")

    fnames = meta[fb_size:].split(b"\x00") if has_fn else []
    pos = 0
    fidx = 0
    folders: list[_FolderRec] = []
    by_path: dict[str, _FileRec] = {}
    by_lower: dict[str, _FileRec] = {}

    for i in range(fc):
        fhash, fcnt, fpad, _foff = struct.unpack_from("<QIIQ", fr_data, i * 24)
        if has_dir:
            dlen = meta[pos]
            pos += 1
            dname = meta[pos : pos + max(dlen - 1, 0)].decode("latin1")
            pos += dlen
        else:
            dname = ""
        dnorm = dname.replace("\\", "/")
        flist: list[_FileRec] = []
        for _ in range(fcnt):
            nhash, size_raw, doff = struct.unpack_from("<QII", meta, pos)
            pos += 16
            fname = fnames[fidx].decode("latin1") if fidx < len(fnames) else f"{nhash:016x}"
            fidx += 1
            is_comp = def_comp ^ bool(size_raw & SIZE_TOGGLE_COMPRESSED)
            full = f"{dnorm}/{fname}" if dnorm else fname
            rec = _FileRec(
                name_hash=nhash,
                fname=fname,
                full_path=full,
                size_raw=size_raw,
                offset=doff,
                is_compressed=is_comp,
            )
            flist.append(rec)
            by_path[full] = rec
            by_lower[full.lower()] = rec
        folders.append(_FolderRec(name_hash=fhash, dname=dname, pad=fpad, files=flist))

    return _BsaIndex(
        archive_flags=aflags,
        file_flags=fflags,
        folders=folders,
        by_path=by_path,
        by_lower=by_lower,
    )


class BsaArchive:
    """Açılmış bir BSA v105 arşivi (`MemberArchive` sözleşmesi)."""

    def __init__(self, source: ByteSource, path: str) -> None:
        self._source = source
        self._path = path
        self._index = _parse_index(source, path)
        self._members: dict[str, int] = {rec.full_path: rec.raw_size for rec in self._index.by_path.values()}

    def members(self) -> Mapping[str, int]:
        return self._members

    def read(self, member: str) -> bytes:
        norm = member.replace("\\", "/")
        rec = self._index.by_path.get(norm) or self._index.by_lower.get(norm.lower())
        if rec is None:
            raise FormatError(f"Üye BSA arşivinde bulunamadı: {member} ({self._path})")
        raw = self._source.read(rec.offset, rec.raw_size)
        if len(raw) != rec.raw_size:
            raise FormatError(f"BSA üyesi eksik okundu: {member} ({self._path})")
        pos = 0
        if self._index.archive_flags & FLAG_EMBED_NAMES:
            if not raw:
                raise FormatError(f"BSA gömülü ad baytı eksik: {member} ({self._path})")
            nlen = raw[0]
            pos = 1 + nlen
            if pos > len(raw):
                raise FormatError(f"BSA gömülü ad uzunluğu taşmış: {member} ({self._path})")
        if rec.is_compressed:
            if pos + 4 > len(raw):
                raise FormatError(f"BSA sıkıştırılmış üye başlığı eksik: {member} ({self._path})")
            uncomp_len = struct.unpack_from("<I", raw, pos)[0]
            try:
                out = bytes(lz4.frame.decompress(raw[pos + 4 :]))
            except Exception as exc:
                raise FormatError(f"BSA LZ4 açma hatası ({member}): {exc}") from exc
            if len(out) != uncomp_len:
                raise FormatError(f"BSA LZ4 boyut uyuşmazlığı ({member}): beklenen {uncomp_len}, açılan {len(out)}")
            return out
        return raw[pos:]


def _encode_member_payload(
    data: bytes,
    folder_win: str,
    fname: str,
    *,
    embed_names: bool,
    is_compressed: bool,
) -> bytes:
    parts: list[bytes] = []
    if embed_names:
        emb = (f"{folder_win}\\{fname}" if folder_win else fname).encode("latin1")
        parts.append(bytes([len(emb)]) + emb)
    if is_compressed:
        parts.append(struct.pack("<I", len(data)))
        parts.append(lz4.frame.compress(data))
    else:
        parts.append(data)
    return b"".join(parts)


def rebuild_bsa(source: ByteSource, path: str, member_updates: Mapping[str, bytes]) -> bytes:
    """Tek bir BSA v105 arşivini verilen üye değişiklikleriyle yeniden kurar."""
    idx = _parse_index(source, path)
    aflags = idx.archive_flags
    has_dir = bool(aflags & FLAG_HAS_DIR_NAMES)
    has_fn = bool(aflags & FLAG_HAS_FILE_NAMES)
    def_comp = bool(aflags & FLAG_COMPRESSED)
    embed = bool(aflags & FLAG_EMBED_NAMES)

    # Güncellemeleri küçük harfli yol ile eşle
    updates_lower: dict[str, tuple[str, bytes]] = {
        k.replace("\\", "/").lower(): (k.replace("\\", "/"), v) for k, v in member_updates.items()
    }
    matched_keys: set[str] = set()

    # Yeni eklenecek üyeler (arşivde henüz yoksa)
    new_members: list[tuple[str, bytes]] = []
    for k_low, (orig_k, data) in updates_lower.items():
        if k_low not in idx.by_lower:
            new_members.append((orig_k, data))

    folders: list[_FolderRec] = [_FolderRec(f.name_hash, f.dname, f.pad, list(f.files)) for f in idx.folders]

    if new_members:
        folder_map = {f.dname.lower(): f for f in folders}
        for full_path, _data in new_members:
            folder_win, fname = _split_folder_file(full_path)
            f_low = folder_win.lower()
            if f_low not in folder_map:
                new_folder = _FolderRec(
                    name_hash=bsa_hash(folder_win),
                    dname=folder_win,
                    pad=0,
                    files=[],
                )
                folders.append(new_folder)
                folder_map[f_low] = new_folder
            target_folder = folder_map[f_low]
            dnorm = folder_win.replace("\\", "/")
            canonical_full = f"{dnorm}/{fname}" if dnorm else fname
            target_folder.files.append(
                _FileRec(
                    name_hash=_file_hash(fname),
                    fname=fname,
                    full_path=canonical_full,
                    size_raw=0,
                    offset=0,
                    is_compressed=def_comp,
                )
            )
            target_folder.files.sort(key=lambda r: r.name_hash)
        folders.sort(key=lambda f: f.name_hash)

    folder_count = len(folders)
    file_count = sum(len(f.files) for f in folders)
    folder_names_bytes = [f.dname.encode("latin1") + b"\x00" for f in folders] if has_dir else []
    total_folder_name_len = sum(len(b) for b in folder_names_bytes)

    all_file_names = [r.fname.encode("latin1") + b"\x00" for f in folders for r in f.files] if has_fn else []
    filename_block = b"".join(all_file_names)
    total_file_name_len = len(filename_block)

    folder_records_size = folder_count * 24
    folder_blocks_size = (folder_count if has_dir else 0) + total_folder_name_len + file_count * 16
    data_start = HEADER_SIZE + folder_records_size + folder_blocks_size + total_file_name_len

    # Üye verilerini topla (değişmeyenler ham kopya)
    payloads: list[tuple[int, int, bytes]] = []  # (size_raw, data_offset, blob)
    cur_off = data_start
    for f in folders:
        for r in f.files:
            k_low = r.full_path.lower()
            if k_low in updates_lower:
                matched_keys.add(k_low)
                _, new_data = updates_lower[k_low]
                blob = _encode_member_payload(
                    new_data, f.dname, r.fname, embed_names=embed, is_compressed=r.is_compressed
                )
                toggle = SIZE_TOGGLE_COMPRESSED if (r.is_compressed != def_comp) else 0
                size_raw = len(blob) | toggle
            else:
                blob = source.read(r.offset, r.raw_size)
                size_raw = r.size_raw
            payloads.append((size_raw, cur_off, blob))
            cur_off += len(blob)

    header = struct.pack(
        "<4sIIIIIIII",
        MAGIC,
        VERSION_SSE,
        HEADER_SIZE,
        aflags,
        folder_count,
        file_count,
        total_folder_name_len,
        total_file_name_len,
        idx.file_flags,
    )

    folder_records = bytearray()
    folder_blocks = bytearray()
    cur_fb_off = HEADER_SIZE + folder_records_size + total_file_name_len
    pidx = 0
    for i, f in enumerate(folders):
        folder_records += struct.pack("<QIIQ", f.name_hash, len(f.files), f.pad, cur_fb_off)
        block_len = len(f.files) * 16
        if has_dir:
            fnb = folder_names_bytes[i]
            block_len += 1 + len(fnb)
            folder_blocks.append(len(fnb))
            folder_blocks += fnb
        cur_fb_off += block_len
        for r in f.files:
            size_raw, doff, _ = payloads[pidx]
            pidx += 1
            folder_blocks += struct.pack("<QII", r.name_hash, size_raw, doff)

    out = bytearray(cur_off)
    pos = 0
    for chunk in (header, folder_records, folder_blocks, filename_block):
        end = pos + len(chunk)
        out[pos:end] = chunk
        pos = end
    for _, _, blob in payloads:
        end = pos + len(blob)
        out[pos:end] = blob
        pos = end
    return bytes(out)


class BsaArchiveFormat:
    """NXTR `ArchiveFormat` uygulaması: Skyrim Switch BSA v105 arşivleri."""

    name = "skyrim_bsa"
    label = "Bethesda BSA v105 arşivi"
    suffixes = (".bsa",)

    def detect(self, path: str, head: bytes) -> bool:
        if len(head) < 8:
            return False
        magic, ver = struct.unpack_from("<4sI", head, 0)
        return bool(magic == MAGIC and ver == VERSION_SSE)

    def open(self, game: GameFiles, path: str) -> BsaArchive:
        return BsaArchive(game.open(path), path)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: GameFiles) -> Mapping[str, bytes]:
        out: dict[str, bytes] = {}
        for bsa_path, member_updates in changes.items():
            if not member_updates:
                continue
            out[bsa_path] = rebuild_bsa(game.open(bsa_path), bsa_path, member_updates)
        return out
