"""Professor Layton and the New World of Steam — UE5 IoStore v8 (`.utoc` + `.ucas`) okuyucu ve `_P` yazıcı.

9.2 GB'lık `L5LT_UE-Switch.ucas` dosyasını belleğe almadan yalnızca istenen varlıkları
Oodle Kraken ile açar; dışa aktarmada yalnızca değişen üyeleri sıkıştırmasız küçük bir
`L5LT_UE-Switch_NXCeviri_P.utoc` + `.ucas` yama kapsayıcısına yazar.
"""

from __future__ import annotations

import hashlib
import struct
from collections.abc import Mapping
from typing import Protocol

from nxceviri.core.formats.base import FormatError, GameFiles

from .oodle import OodleError, decompress_kraken

UTOC_MAGIC = b"-==--==--==--==-"
_NONE = 0xFFFFFFFF

MAIN_UTOC_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch.utoc"
MAIN_UCAS_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch.ucas"
PATCH_UTOC_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch_NXCeviri_P.utoc"
PATCH_UCAS_PATH = "L5LT_UE/Content/Paks/L5LT_UE-Switch_NXCeviri_P.ucas"


class _RandomAccess(Protocol):
    @property
    def size(self) -> int: ...

    def read(self, offset: int, size: int) -> bytes: ...


class IoStoreError(FormatError):
    """IoStore okuma/yazma hatası."""


class IoStoreReader:
    """UE5 IoStore v8 `.utoc` dizinini ayrıştırır ve `.ucas` üzerinden chunk okur."""

    def __init__(self, utoc_bytes: bytes, ucas: _RandomAccess) -> None:
        if len(utoc_bytes) < 144 or utoc_bytes[:16] != UTOC_MAGIC:
            raise IoStoreError("Geçerli bir UE5 .utoc dosyası değil.")
        self._utoc = utoc_bytes
        self._ucas = ucas

        (
            hdr_sz,
            entry_cnt,
            cblk_cnt,
            cblk_esz,
            cmeth_cnt,
            cmeth_len,
            cblk_sz,
        ) = struct.unpack_from("<IIIIIII", utoc_bytes, 20)
        dir_idx_sz = int(struct.unpack_from("<I", utoc_bytes, 48)[0])
        seeds_cnt, _part_sz, nohash_cnt = struct.unpack_from("<IQI", utoc_bytes, 84)

        self.entry_count = int(entry_cnt)
        self.comp_block_size = int(cblk_sz)
        self._comp_block_entry_size = int(cblk_esz)

        pos = int(hdr_sz)
        self._chunk_ids_off = pos
        pos += self.entry_count * 12
        self._off_lens_off = pos
        pos += self.entry_count * 10
        pos += int(seeds_cnt) * 4
        pos += int(nohash_cnt) * 4
        self._cblks_off = pos
        pos += int(cblk_cnt) * self._comp_block_entry_size
        self._methods: list[str] = []
        for i in range(int(cmeth_cnt)):
            raw_m = utoc_bytes[pos + i * cmeth_len : pos + (i + 1) * cmeth_len]
            self._methods.append(raw_m.split(b"\x00", 1)[0].decode("ascii", errors="replace"))
        pos += int(cmeth_cnt) * int(cmeth_len)
        self._dir_off = pos
        self._dir_sz = dir_idx_sz
        self.files: dict[str, int] = self._parse_directory_index()

    def _parse_directory_index(self) -> dict[str, int]:
        if self._dir_sz == 0:
            return {}
        d = self._utoc[self._dir_off : self._dir_off + self._dir_sz]
        dp = 0

        def read_fstr() -> str:
            nonlocal dp
            n = int(struct.unpack_from("<i", d, dp)[0])
            dp += 4
            if n == 0:
                return ""
            if n > 0:
                s = d[dp : dp + n - 1].decode("utf-8", errors="replace")
                dp += n
                return s
            s = d[dp : dp + (-n - 1) * 2].decode("utf-16-le", errors="replace")
            dp += -n * 2
            return s

        _mount = read_fstr()
        dir_cnt = int(struct.unpack_from("<I", d, dp)[0])
        dp += 4
        dirs = [struct.unpack_from("<IIII", d, dp + i * 16) for i in range(dir_cnt)]
        dp += dir_cnt * 16
        file_cnt = int(struct.unpack_from("<I", d, dp)[0])
        dp += 4
        files = [struct.unpack_from("<III", d, dp + i * 12) for i in range(file_cnt)]
        dp += file_cnt * 12
        str_cnt = int(struct.unpack_from("<I", d, dp)[0])
        dp += 4
        strs = [read_fstr() for _ in range(str_cnt)]

        result: dict[str, int] = {}

        def walk(dir_idx: int, prefix: str) -> None:
            name_i, first_child, _next_sib, first_file = dirs[dir_idx]
            cur_name = strs[name_i] if name_i != _NONE else ""
            path = f"{prefix}{cur_name}/" if cur_name else prefix
            fi = first_file
            while fi != _NONE:
                fname_i, fnext, user_data = files[fi]
                result[path + strs[fname_i]] = int(user_data)
                fi = fnext
            ci = first_child
            while ci != _NONE:
                walk(ci, path)
                ci = dirs[ci][2]

        if dir_cnt > 0:
            walk(0, "")
        return result

    def entry_size(self, entry_idx: int) -> int:
        ol = self._utoc[self._off_lens_off + entry_idx * 10 : self._off_lens_off + (entry_idx + 1) * 10]
        return int.from_bytes(ol[5:], "big")

    def read_entry(self, entry_idx: int) -> bytes:
        ol = self._utoc[self._off_lens_off + entry_idx * 10 : self._off_lens_off + (entry_idx + 1) * 10]
        off = int.from_bytes(ol[:5], "big")
        length = int.from_bytes(ol[5:], "big")
        if length == 0:
            return b""
        first_blk = off // self.comp_block_size
        last_blk = (off + length - 1) // self.comp_block_size
        out = bytearray()
        for bi in range(first_blk, last_blk + 1):
            cb = self._utoc[self._cblks_off + bi * 12 : self._cblks_off + (bi + 1) * 12]
            c_off = int.from_bytes(cb[0:5], "little")
            c_sz = int.from_bytes(cb[5:8], "little")
            u_sz = int.from_bytes(cb[8:11], "little")
            m_idx = cb[11]
            raw = self._ucas.read(c_off, c_sz)
            if m_idx == 0:
                out.extend(raw[:u_sz])
            else:
                try:
                    out.extend(decompress_kraken(raw, u_sz))
                except OodleError as exc:
                    raise IoStoreError(f"IoStore Oodle bloğu #{bi} açılamadı: {exc}") from None
        rel = off - first_blk * self.comp_block_size
        return bytes(out[rel : rel + length])

    def read_file(self, path: str) -> bytes:
        idx = self.files.get(path)
        if idx is None:
            raise IoStoreError(f"Dosya IoStore içinde bulunamadı: {path}")
        return self.read_entry(idx)

    def chunk_id_of(self, path: str) -> bytes:
        idx = self.files.get(path)
        if idx is None:
            raise IoStoreError(f"Dosya IoStore içinde bulunamadı: {path}")
        start = self._chunk_ids_off + idx * 12
        return self._utoc[start : start + 12]

    @property
    def container_id(self) -> int:
        return int(struct.unpack_from("<Q", self._utoc, 56)[0])


def _pack_fstr(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    raw = text.encode("utf-8") + b"\x00"
    return struct.pack("<i", len(raw)) + raw


def _build_directory_index(mount_point: str, paths: list[str]) -> bytes:
    str_to_idx: dict[str, int] = {}
    strs: list[str] = []

    def intern(s: str) -> int:
        if s not in str_to_idx:
            str_to_idx[s] = len(strs)
            strs.append(s)
        return str_to_idx[s]

    nodes: list[dict[str, object]] = [{"name": _NONE, "children": {}, "files": []}]
    for entry_idx, full_path in enumerate(paths):
        parts = [p for p in full_path.replace("\\", "/").split("/") if p]
        cur = 0
        for part in parts[:-1]:
            children: dict[str, int] = nodes[cur]["children"]  # type: ignore[assignment]
            if part not in children:
                child_idx = len(nodes)
                children[part] = child_idx
                nodes.append({"name": intern(part), "children": {}, "files": []})
            cur = children[part]
        node_files: list[tuple[int, int]] = nodes[cur]["files"]  # type: ignore[assignment]
        node_files.append((intern(parts[-1]), entry_idx))

    dir_entries: list[tuple[int, int, int, int]] = [(_NONE, _NONE, _NONE, _NONE) for _ in nodes]
    file_entries: list[tuple[int, int, int]] = []

    for idx, node in enumerate(nodes):
        name_i: int = node["name"]  # type: ignore[assignment]
        children_map: dict[str, int] = node["children"]  # type: ignore[assignment]
        child_ids = list(children_map.values())
        first_child = child_ids[0] if child_ids else _NONE

        node_files_list: list[tuple[int, int]] = node["files"]  # type: ignore[assignment]
        first_file = len(file_entries) if node_files_list else _NONE
        for fi_pos, (fname_i, user_data) in enumerate(node_files_list):
            next_file = (first_file + fi_pos + 1) if fi_pos + 1 < len(node_files_list) else _NONE
            file_entries.append((fname_i, next_file, user_data))

        dir_entries[idx] = (name_i, first_child, _NONE, first_file)

    for node in nodes:
        children_map = node["children"]  # type: ignore[assignment]
        child_ids = list(children_map.values())
        for i in range(len(child_ids) - 1):
            c = child_ids[i]
            n_i, fc, _ns, ff = dir_entries[c]
            dir_entries[c] = (n_i, fc, child_ids[i + 1], ff)

    out = bytearray()
    out.extend(_pack_fstr(mount_point))
    out.extend(struct.pack("<I", len(dir_entries)))
    for d_ent in dir_entries:
        out.extend(struct.pack("<IIII", *d_ent))
    out.extend(struct.pack("<I", len(file_entries)))
    for f_ent in file_entries:
        out.extend(struct.pack("<III", *f_ent))
    out.extend(struct.pack("<I", len(strs)))
    for s in strs:
        out.extend(_pack_fstr(s))
    return bytes(out)


def _build_iostore_raw(
    entries: list[tuple[str, bytes, bytes]],
    *,
    container_id: int,
    cblk_sz: int = 0x10000,
    mount_point: str = "../../../",
) -> tuple[bytes, bytes]:
    """Verilen `(path, chunk_id_12b, data)` listesinden sıkıştırmasız UE5 v8 `.utoc` + `.ucas` üretir."""
    chunk_ids = bytearray()
    off_lens = bytearray()
    comp_blocks = bytearray()
    ucas = bytearray()
    paths: list[str] = []

    virtual_offset = 0
    for path, cid, data in entries:
        paths.append(path)
        chunk_ids.extend(cid)
        off_lens.extend(virtual_offset.to_bytes(5, "big"))
        off_lens.extend(len(data).to_bytes(5, "big"))

        pos = 0
        total = len(data)
        while pos < total or (total == 0 and pos == 0):
            chunk = data[pos : pos + cblk_sz]
            blk_len = len(chunk)
            ucas_off = len(ucas)
            ucas.extend(chunk)
            pad = (-len(ucas)) & 0xF
            if pad:
                ucas.extend(b"\x00" * pad)
            comp_blocks.extend(ucas_off.to_bytes(5, "little"))
            comp_blocks.extend(blk_len.to_bytes(3, "little"))
            comp_blocks.extend(blk_len.to_bytes(3, "little"))
            comp_blocks.append(0)
            pos += blk_len
            virtual_offset += cblk_sz
            if total == 0:
                break

    entry_cnt = len(paths)
    cblk_cnt = len(comp_blocks) // 12
    dir_idx = _build_directory_index(mount_point, paths)
    nohash = b"".join(struct.pack("<I", i) for i in range(entry_cnt))
    chunk_metas = b"\x00" * (entry_cnt * 24)

    hdr = bytearray(144)
    hdr[0:16] = UTOC_MAGIC
    hdr[16] = 8
    struct.pack_into(
        "<IIIIIII",
        hdr,
        20,
        144,
        entry_cnt,
        cblk_cnt,
        12,
        0,
        32,
        cblk_sz,
    )
    struct.pack_into("<IIQ", hdr, 48, len(dir_idx), 1, container_id)
    hdr[80] = 0x08
    struct.pack_into("<IQI", hdr, 84, 0, 0xFFFFFFFFFFFFFFFF, entry_cnt)

    utoc = bytes(hdr) + bytes(chunk_ids) + bytes(off_lens) + nohash + bytes(comp_blocks) + dir_idx + chunk_metas
    return utoc, bytes(ucas)


def build_synthetic_iostore(files: Mapping[str, bytes], *, mount_point: str = "../../../") -> tuple[bytes, bytes]:
    """Testler için elle üretilmiş küçük UE5 v8 `.utoc` + `.ucas` oluşturur."""
    entries: list[tuple[str, bytes, bytes]] = []
    for path in sorted(files):
        cid = hashlib.sha1(path.encode("utf-8")).digest()[:12]
        entries.append((path, cid, files[path]))
    return _build_iostore_raw(entries, container_id=0x1122334455667788, mount_point=mount_point)


def build_patch_iostore(
    base: IoStoreReader,
    changes: Mapping[str, bytes],
    *,
    mount_point: str = "../../../",
) -> tuple[bytes, bytes]:
    """Değişen IoStore dosyalarından sıkıştırmasız küçük bir UE5 v8 `_P.utoc` + `_P.ucas` üretir."""
    if not changes:
        raise IoStoreError("IoStore yaması için değişiklik yok.")
    new_cid = (base.container_id ^ 0x4E58434556495249) & 0xFFFFFFFFFFFFFFFF
    if new_cid in (0, base.container_id, 0xFFFFFFFFFFFFFFFF):
        new_cid = 0x4E58434556495249
    entries = [(path, base.chunk_id_of(path), changes[path]) for path in sorted(changes)]
    return _build_iostore_raw(
        entries,
        container_id=new_cid,
        cblk_sz=base.comp_block_size,
        mount_point=mount_point,
    )


class LaytonIoStoreMemberArchive:
    """`MemberArchive` uygulaması: yalnızca `DA_TextMaster.uasset` (ve varsa diğer üyeler) için erişim sunar."""

    def __init__(self, reader: IoStoreReader) -> None:
        self._reader = reader

    def members(self) -> Mapping[str, int]:
        # Tarama performansını yüksek tutmak için 72.000 varlığın tamamı yerine metin/yama varlıklarını listele;
        # `read()` yine de arşivdeki her üyeyi okuyabilir.
        target = "L5LT_UE/Content/svn_data/Data/Master/DataAsset/DA_TextMaster.uasset"
        if target in self._reader.files:
            return {target: self._reader.entry_size(self._reader.files[target])}
        return {p: self._reader.entry_size(idx) for p, idx in self._reader.files.items()}

    def read(self, member: str) -> bytes:
        return self._reader.read_file(member)


def patch_iostore_paths(utoc_path: str) -> tuple[str, str]:
    folder, _, name = utoc_path.rpartition("/")
    stem = name[:-5] if name.lower().endswith(".utoc") else name
    p_utoc = f"{stem}_NXCeviri_P.utoc"
    p_ucas = f"{stem}_NXCeviri_P.ucas"
    if folder:
        return f"{folder}/{p_utoc}", f"{folder}/{p_ucas}"
    return p_utoc, p_ucas


class LaytonIoStoreArchive:
    """`ArchiveFormat` uygulaması: UE5 IoStore v8 (`.utoc` + `.ucas`) okuma ve `_P` yama üretimi."""

    name = "layton_iostore"
    label = "Professor Layton UE5 IoStore (.utoc/.ucas)"
    suffixes = (".utoc",)

    def detect(self, path: str, head: bytes) -> bool:
        low = path.lower()
        if not low.endswith(".utoc") or low.endswith("/global.utoc") or low == "global.utoc":
            return False
        return len(head) >= 16 and head[:16] == UTOC_MAGIC

    def open(self, game: GameFiles, path: str) -> LaytonIoStoreMemberArchive:
        if path not in game.files:
            raise IoStoreError(f"IoStore dizini bulunamadı: {path}")
        ucas_path = path[:-5] + ".ucas"
        if ucas_path not in game.files:
            raise IoStoreError(f"Eşleşen .ucas dosyası bulunamadı: {ucas_path}")
        utoc_bytes = game.open(path).read_all()
        ucas = game.open(ucas_path)
        return LaytonIoStoreMemberArchive(IoStoreReader(utoc_bytes, ucas))

    def rebuild(
        self,
        changes: Mapping[str, Mapping[str, bytes]],
        game: GameFiles,
    ) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for top_path, member_changes in changes.items():
            if not member_changes:
                continue
            if top_path not in game.files:
                raise IoStoreError(f"IoStore dizini bulunamadı: {top_path}")
            ucas_path = top_path[:-5] + ".ucas"
            reader = IoStoreReader(game.open(top_path).read_all(), game.open(ucas_path))
            p_utoc, p_ucas = build_patch_iostore(reader, member_changes)
            utoc_out, ucas_out = patch_iostore_paths(top_path)
            out[utoc_out] = p_utoc
            out[ucas_out] = p_ucas
        return out
