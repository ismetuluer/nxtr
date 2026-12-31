"""Unreal Engine 5 IoStore v8 (`.utoc` + `.ucas`) okuyucu (Oodle Kraken destekli).

5.6 GB'lık `FFRS-Switch.ucas` dosyasını belleğe almadan yalnızca istenen varlığın
sıkıştırılmış bloklarını okur ve `oodle.py` ile açar.
"""

from __future__ import annotations

import struct
from typing import Protocol

from .oodle import OodleError, decompress_kraken

UTOC_MAGIC = b"-==--==--==--==-"
_NONE = 0xFFFFFFFF


class _RandomAccess(Protocol):
    @property
    def size(self) -> int: ...

    def read(self, offset: int, size: int) -> bytes: ...


class IoStoreError(ValueError):
    """IoStore okuma hatası."""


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
        """Verilen dosya yolunun 12 baytlık `FIoChunkId` değerini döndürür."""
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
    """UE5 IoStore dizin indeksini (`FIoDirectoryIndexResource`) oluşturur."""
    # Düğüm ağacı: her düğüm = {"dirs": {ad: node_idx}, "files": [(ad, entry_idx)]}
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

    dir_entries: list[tuple[int, int, int, int]] = []
    file_entries: list[tuple[int, int, int]] = []

    # Önce tüm düğümler için boş kayıt aç
    for _ in nodes:
        dir_entries.append((_NONE, _NONE, _NONE, _NONE))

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

    # Kardeş (NextSiblingEntry) bağlantılarını kur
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


def build_patch_iostore(
    base: IoStoreReader,
    changes: dict[str, bytes],
    *,
    mount_point: str = "../../../",
) -> tuple[bytes, bytes]:
    """Değişen IoStore dosyalarından sıkıştırmasız küçük bir UE5 v8 `_P.utoc` + `_P.ucas` üretir."""
    if not changes:
        raise IoStoreError("IoStore yaması için değişiklik yok.")

    cblk_sz = base.comp_block_size
    paths = sorted(changes)
    chunk_ids = bytearray()
    off_lens = bytearray()
    comp_blocks = bytearray()
    ucas = bytearray()

    virtual_offset = 0
    for path in paths:
        data = changes[path]
        cid = base.chunk_id_of(path)
        chunk_ids.extend(cid)
        off_lens.extend(virtual_offset.to_bytes(5, "big"))
        off_lens.extend(len(data).to_bytes(5, "big"))

        # 64 KB bloklara böl, sıkıştırmasız (method=0) yaz
        pos = 0
        total = len(data)
        while pos < total or (total == 0 and pos == 0):
            chunk = data[pos : pos + cblk_sz]
            blk_len = len(chunk)
            ucas_off = len(ucas)
            ucas.extend(chunk)
            # 16 bayt hizalama
            pad = (-len(ucas)) & 0xF
            if pad:
                ucas.extend(b"\x00" * pad)
            comp_blocks.extend(ucas_off.to_bytes(5, "little"))
            comp_blocks.extend(blk_len.to_bytes(3, "little"))
            comp_blocks.extend(blk_len.to_bytes(3, "little"))
            comp_blocks.append(0)  # method_index = 0 (uncompressed)
            pos += blk_len
            virtual_offset += cblk_sz
            if total == 0:
                break

    entry_cnt = len(paths)
    cblk_cnt = len(comp_blocks) // 12
    dir_idx = _build_directory_index(mount_point, paths)
    nohash = b"".join(struct.pack("<I", i) for i in range(entry_cnt))
    chunk_metas = b"\x00" * (entry_cnt * 24)  # sıkıştırmasız (flags=0)

    # Yeni benzersiz container_id (orijinalle çakışmamalı)
    new_cid = (base.container_id ^ 0x4E58434556495249) & 0xFFFFFFFFFFFFFFFF
    if new_cid in (0, base.container_id, 0xFFFFFFFFFFFFFFFF):
        new_cid = 0x4E58434556495249

    hdr = bytearray(144)
    hdr[0:16] = UTOC_MAGIC
    hdr[16] = 8  # EIoStoreTocVersion::ReplaceIoChunkHashWithIoHash
    struct.pack_into(
        "<IIIIIII",
        hdr,
        20,
        144,  # header_size
        entry_cnt,
        cblk_cnt,
        12,  # comp_block_entry_size
        0,  # comp_method_count (uncompressed)
        32,  # comp_method_name_len
        cblk_sz,
    )
    struct.pack_into("<IIQ", hdr, 48, len(dir_idx), 1, new_cid)
    hdr[80] = 0x08  # EIoStoreTocReadOptions / Flags: Indexed (sıkıştırmasız)
    struct.pack_into("<IQI", hdr, 84, 0, 0xFFFFFFFFFFFFFFFF, entry_cnt)

    utoc = bytes(hdr) + bytes(chunk_ids) + bytes(off_lens) + nohash + bytes(comp_blocks) + dir_idx + chunk_metas
    return utoc, bytes(ucas)
