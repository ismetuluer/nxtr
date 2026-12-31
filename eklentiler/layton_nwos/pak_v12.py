"""Professor Layton and the New World of Steam — UE5 PAK v11/v12 (Oodle Kraken) okuyucu ve `_P.pak` yazıcı.

Orijinal 1.09 GB `L5LT_UE-Switch.pak` (v12, Oodle) dosyasını belleğe almadan okur;
yamalanmış `.ufont` dosyalarını sıkıştırmasız küçük bir `L5LT_UE-Switch_NXCeviri_P.pak`
yama pak'ına yazar.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from nxceviri.core.archives.pak import MAGIC as PAK_MAGIC
from nxceviri.core.archives.pak import build_patch_pak, relative_to_mount
from nxceviri.core.formats.base import FormatError, GameFiles

from .oodle import OodleError, decompress_kraken

_PAK_MAGIC_BYTES = struct.pack("<I", PAK_MAGIC)
MAIN_PAK_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch.pak"
PATCH_PAK_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch_NXCeviri_P.pak"


@dataclass(frozen=True)
class PakEntry:
    path: str
    offset: int
    comp_size: int
    uncomp_size: int
    method: str
    header_size: int
    comp_block_size: int
    blocks: tuple[tuple[int, int], ...]


def _read_fstr(buf: bytes, pos: int) -> tuple[str, int]:
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n > 0:
        raw = buf[pos : pos + n]
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        return raw.decode("utf-8", errors="replace"), pos + n
    raw = buf[pos : pos + (-n) * 2]
    if raw.endswith(b"\x00\x00"):
        raw = raw[:-2]
    return raw.decode("utf-16-le", errors="replace"), pos + (-n) * 2


class PakV12Reader:
    """UE5 PAK v11/v12 (Oodle Kraken destekli) rastgele erişimli okuyucu."""

    def __init__(self, read_fn: Callable[[int, int], bytes], size: int) -> None:
        self._read = read_fn
        self._size = size
        tail_len = min(size, 512)
        tail = read_fn(size - tail_len, tail_len)
        idx = tail.rfind(_PAK_MAGIC_BYTES)
        if idx < 0:
            raise FormatError("Geçerli bir Unreal .pak dosyası değil (FPakInfo imzası bulunamadı).")

        ver, idx_off, idx_sz = struct.unpack_from("<IQQ", tail, idx + 4)
        self.version = int(ver)
        methods = [""]
        mp = idx + 44
        while mp + 32 <= len(tail):
            name = tail[mp : mp + 32].split(b"\x00", 1)[0].decode("ascii", errors="replace")
            if name:
                methods.append(name)
            mp += 32

        idx_data = read_fn(idx_off, idx_sz)
        pos = 0
        self.mount_point, pos = _read_fstr(idx_data, pos)
        _num_entries, _seed, has_path_hash = struct.unpack_from("<IQI", idx_data, pos)
        pos += 16
        if has_path_hash:
            pos += 36
        (has_full_dir,) = struct.unpack_from("<I", idx_data, pos)
        pos += 4
        if not has_full_dir:
            raise FormatError("PAK tam klasör dizini (FullDirectoryIndex) bulunamadı.")
        full_dir_off, full_dir_sz = struct.unpack_from("<QQ", idx_data, pos)
        pos += 36
        (enc_sz,) = struct.unpack_from("<I", idx_data, pos)
        pos += 4
        enc_buf = idx_data[pos : pos + enc_sz]

        self.entries: dict[str, PakEntry] = {}
        fd = read_fn(full_dir_off, full_dir_sz)
        fp = 0
        (dir_cnt,) = struct.unpack_from("<I", fd, fp)
        fp += 4
        for _ in range(dir_cnt):
            dname, fp = _read_fstr(fd, fp)
            (fcnt,) = struct.unpack_from("<I", fd, fp)
            fp += 4
            for _ in range(fcnt):
                fname, fp = _read_fstr(fd, fp)
                (enc_off,) = struct.unpack_from("<i", fd, fp)
                fp += 4
                full = (dname + fname).lstrip("/")
                (flags,) = struct.unpack_from("<I", enc_buf, enc_off)
                ep = enc_off + 4
                comp_idx = (flags >> 23) & 0x3F
                is_off_32 = (flags >> 31) & 1
                is_uncomp_32 = (flags >> 30) & 1
                is_size_32 = (flags >> 29) & 1
                block_cnt = (flags >> 6) & 0xFFFF
                block_sz_shift = flags & 0x3F
                if block_sz_shift == 0x3F:
                    (cblk_sz,) = struct.unpack_from("<I", enc_buf, ep)
                    ep += 4
                else:
                    cblk_sz = block_sz_shift << 11
                if is_off_32:
                    (off,) = struct.unpack_from("<I", enc_buf, ep)
                    ep += 4
                else:
                    (off,) = struct.unpack_from("<Q", enc_buf, ep)
                    ep += 8
                if is_uncomp_32:
                    (uncomp,) = struct.unpack_from("<I", enc_buf, ep)
                    ep += 4
                else:
                    (uncomp,) = struct.unpack_from("<Q", enc_buf, ep)
                    ep += 8
                if comp_idx != 0:
                    if is_size_32:
                        (comp,) = struct.unpack_from("<I", enc_buf, ep)
                        ep += 4
                    else:
                        (comp,) = struct.unpack_from("<Q", enc_buf, ep)
                        ep += 8
                else:
                    comp = uncomp
                hdr_sz = 53 + (4 + block_cnt * 16 if comp_idx != 0 else 0)
                blocks: list[tuple[int, int]] = []
                if comp_idx != 0:
                    if block_cnt == 1:
                        blocks.append((off + hdr_sz, off + hdr_sz + comp))
                    else:
                        bpos = off + hdr_sz
                        for _ in range(block_cnt):
                            (bsz,) = struct.unpack_from("<I", enc_buf, ep)
                            ep += 4
                            blocks.append((bpos, bpos + bsz))
                            bpos += bsz
                method = methods[comp_idx] if comp_idx < len(methods) else f"#{comp_idx}"
                self.entries[full] = PakEntry(
                    path=full,
                    offset=int(off),
                    comp_size=int(comp),
                    uncomp_size=int(uncomp),
                    method=method,
                    header_size=hdr_sz,
                    comp_block_size=int(cblk_sz) or 0x10000,
                    blocks=tuple(blocks),
                )

    def read_file(self, path: str) -> bytes:
        entry = self.entries.get(path)
        if entry is None:
            raise FormatError(f"Üye pak arşivinde bulunamadı: {path}")
        if entry.method == "":
            return self._read(entry.offset + entry.header_size, entry.uncomp_size)
        if entry.method == "Oodle":
            out = bytearray()
            rem = entry.uncomp_size
            cblk = entry.comp_block_size
            last = len(entry.blocks) - 1
            for i, (s, end) in enumerate(entry.blocks):
                raw = self._read(s, end - s)
                want = rem if i == last else min(cblk, rem)
                try:
                    out.extend(decompress_kraken(raw, want))
                except OodleError as exc:
                    raise FormatError(f"Oodle bloğu #{i} açılamadı ({path}): {exc}") from None
                rem -= want
            return bytes(out)
        raise FormatError(f"Desteklenmeyen pak sıkıştırma yöntemi ({entry.method}): {path}")


def build_font_patch_pak(files: Mapping[str, bytes], mount_point: str = "../../../") -> bytes:
    """Yamalanmış `.ufont` dosyalarından sıkıştırmasız `_P.pak` üretir."""
    rel_files = {relative_to_mount(mount_point, path): data for path, data in files.items()}
    return build_patch_pak(mount_point, rel_files, version=7)


def patch_pak_path(top: str) -> str:
    folder, _, name = top.rpartition("/")
    stem = name[:-4] if name.lower().endswith(".pak") else name
    patched = f"{stem}_NXCeviri_P.pak"
    return f"{folder}/{patched}" if folder else patched


class LaytonPakMemberArchive:
    """`MemberArchive` uygulaması: `.pak` v11/v12 (veya `_P.pak` v7) dosyalarını belleğe almadan okur."""

    def __init__(self, reader: PakV12Reader) -> None:
        self._reader = reader

    def members(self) -> Mapping[str, int]:
        return {p: e.uncomp_size for p, e in self._reader.entries.items()}

    def read(self, member: str) -> bytes:
        return self._reader.read_file(member)


class _LegacyPakMemberArchive:
    """`_NXCeviri_P.pak` (v7) doğrulaması için yerleşik `PakFile` sarmalayıcısı."""

    def __init__(self, storage: object, name: str) -> None:
        from nxceviri.core.archives.pak import PakFile

        self._pak = PakFile(storage, name)  # type: ignore[arg-type]

    def members(self) -> Mapping[str, int]:
        return {p: e.uncompressed_size for p, e in self._pak.entries.items()}

    def read(self, member: str) -> bytes:
        return self._pak.read(member)


class LaytonPakArchive:
    """`ArchiveFormat` uygulaması: UE5 PAK v12 (Oodle) okuma ve `_P.pak` yazma."""

    name = "layton_pak"
    label = "Professor Layton UE5 .pak (v12 Oodle)"
    suffixes = (".pak",)

    def detect(self, path: str, head: bytes) -> bool:
        return path.lower().endswith(".pak")

    def open(self, game: GameFiles, path: str) -> LaytonPakMemberArchive | _LegacyPakMemberArchive:
        if path not in game.files:
            raise FormatError(f"Pak dosyası bulunamadı: {path}")
        storage = game.open(path)
        tail_len = min(storage.size, 512)
        tail = storage.read(storage.size - tail_len, tail_len)
        idx = tail.rfind(_PAK_MAGIC_BYTES)
        if idx < 0:
            raise FormatError(f"Geçerli bir Unreal .pak dosyası değil: {path}")
        ver = int(struct.unpack_from("<I", tail, idx + 4)[0])
        if ver <= 9:
            return _LegacyPakMemberArchive(storage, path)
        return LaytonPakMemberArchive(PakV12Reader(storage.read, storage.size))

    def rebuild(
        self,
        changes: Mapping[str, Mapping[str, bytes]],
        game: GameFiles,
    ) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for top_path, member_changes in changes.items():
            if not member_changes:
                continue
            mount = "../../../"
            if top_path in game.files:
                st = game.open(top_path)
                try:
                    mount = PakV12Reader(st.read, st.size).mount_point
                except FormatError:
                    pass
            out[patch_pak_path(top_path)] = build_font_patch_pak(member_changes, mount_point=mount)
        return out
