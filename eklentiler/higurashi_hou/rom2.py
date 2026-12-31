"""Entergram ROM2 arşiv okuyucu ve yazıcı (Higurashi Hou: data.rom, patch.rom, append.rom).

Başlık (32 bayt):
  0x00..0x04: b"ROM2"
  0x04..0x08: u32 version (= 1)
  0x08..0x0C: u32 dir_table_size (veri alanı başlangıcına kadar)
  0x0C..0x10: u32 data_align (data.rom/patch.rom/append.rom: 512; patch.rmm: 1)
  0x10..0x20: ayrılmış / zaman damgası / sağlama (4 × u32)

Dizin tablosu (0x20'den başlar):
  u32 entry_count
  entry_count × 12 bayt: (name_off_flags: u32, offset_units: u32, size: u32)
    - name_off_flags bit 31: 1 = dizin, 0 = dosya
    - ad: table_off + (name_off_flags & 0x7FFFFFFF) konumundaki NUL sonlu ASCII dizgi
    - dizin ise: alt dizin tablosu = 0x20 + (offset_units << 4)
    - dosya ise: veri ofseti = offset_units * data_align, boyut = size bayt
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nxceviri.core.formats.base import FormatError

ROM2_MAGIC = b"ROM2"
HEADER_SIZE = 0x20
DIR_FLAG = 0x80000000


@dataclass(frozen=True)
class Rom2Entry:
    path: str
    offset: int  # bayt ofseti
    size: int


def _align_up(value: int, align: int) -> int:
    if align <= 1:
        return value
    rem = value % align
    return value if rem == 0 else value + (align - rem)


def read_rom2_header(read_fn: Any) -> tuple[int, int, int, bytes]:
    """(version, header_size_field, data_align, tail16) döndürür."""
    hdr = read_fn(0, HEADER_SIZE)
    if len(hdr) < HEADER_SIZE or hdr[:4] != ROM2_MAGIC:
        raise FormatError("Dosya geçerli bir ROM2 arşivi değil.", "İlk 4 bayt 'ROM2' olmalıdır.")
    version, dir_size_field, data_align = struct.unpack_from("<III", hdr, 4)
    if data_align not in (1, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096):
        raise FormatError(f"Desteklenmeyen ROM2 hizalama değeri: {data_align}")
    return version, dir_size_field, data_align, hdr[0x10:0x20]


def list_rom2_entries(read_fn: Any) -> list[Rom2Entry]:
    """ROM2 içindeki tüm dosyaları düz liste olarak döndürür (büyük arşivleri belleğe almaz)."""
    _version, _dir_size, data_align, _tail = read_rom2_header(read_fn)
    entries: list[Rom2Entry] = []

    def read_cstr(off: int) -> str:
        buf = bytearray()
        cur = off
        while len(buf) < 512:
            chunk = read_fn(cur, 64)
            if not chunk:
                break
            nul = chunk.find(b"\x00")
            if nul >= 0:
                buf.extend(chunk[:nul])
                break
            buf.extend(chunk)
            cur += len(chunk)
        return buf.decode("ascii", errors="replace")

    def walk(table_off: int, prefix: str) -> None:
        raw_count = read_fn(table_off, 4)
        if len(raw_count) < 4:
            raise FormatError("ROM2 dizin tablosu kesik.")
        count = struct.unpack("<I", raw_count)[0]
        raw_table = read_fn(table_off + 4, count * 12)
        if len(raw_table) < count * 12:
            raise FormatError("ROM2 dizin girdileri kesik.")
        vals = struct.unpack(f"<{count * 3}I", raw_table)
        for i in range(count):
            name_raw, offset_units, size = vals[i * 3 : i * 3 + 3]
            is_dir = bool(name_raw & DIR_FLAG)
            name = read_cstr(table_off + (name_raw & 0x7FFFFFFF))
            if name in (".", ".."):
                continue
            rel = f"{prefix}{name}"
            if is_dir:
                walk(HEADER_SIZE + (offset_units << 4), rel + "/")
            else:
                entries.append(Rom2Entry(path=rel, offset=offset_units * data_align, size=size))

    walk(HEADER_SIZE, "")
    return entries


def build_rom2(files: Mapping[str, bytes], *, data_align: int = 1, version: int = 1, tail16: bytes = b"\x00" * 16) -> bytes:
    """Verilen {iç_yol: bayt} sözlüğünden geçerli bir ROM2 arşivi üretir.

    `data_align=1` küçük yama arşivleri (patch.rom) için en kompakt çıktıyı verir.
    """
    if len(tail16) != 16:
        raise FormatError("ROM2 başlık kuyruğu 16 bayt olmalıdır.")

    # Dizin ağacını oluştur: node = {"dirs": {name: node}, "files": {name: bytes}}
    root: dict[str, Any] = {"dirs": {}, "files": {}}
    for rel, content in sorted(files.items()):
        norm = rel.replace("\\", "/").strip("/")
        if not norm:
            continue
        parts = norm.split("/")
        cur = root
        for part in parts[:-1]:
            cur = cur["dirs"].setdefault(part, {"dirs": {}, "files": {}})
        cur["files"][parts[-1]] = content

    # Dizin tablolarının sırasını ve bayt ofsetlerini BFS ile hesapla (0x20'den itibaren 16-bayt hizalı)
    dir_list: list[tuple[dict[str, Any], int, int]] = []  # (node, table_rel_off, parent_rel_off)
    queue: list[tuple[dict[str, Any], int]] = [(root, 0)]
    node_to_rel: dict[int, int] = {}
    node_to_size: dict[int, int] = {}
    dir_blobs: dict[int, bytes] = {}
    cursor = 0

    def dir_names(node: dict[str, Any]) -> list[tuple[str, bool]]:
        items: list[tuple[str, bool]] = [(".", True), ("..", True)]
        all_names = [(n, True) for n in node["dirs"]] + [(n, False) for n in node["files"]]
        all_names.sort(key=lambda x: x[0])
        items.extend(all_names)
        return items

    # İlk geçiş: yalnızca dizin tablosu boyutlarını hesapla (isimler + 4 + 12*N)
    pending: list[tuple[dict[str, Any], int]] = [(root, 0)]
    idx = 0
    while idx < len(pending):
        node, parent_rel = pending[idx]
        idx += 1
        items = dir_names(node)
        tbl_size = 4 + len(items) * 12
        str_size = sum(len(name.encode("ascii")) + 1 for name, _ in items)
        total_dir = tbl_size + str_size
        rel_off = cursor
        node_to_rel[id(node)] = rel_off
        node_to_size[id(node)] = total_dir
        dir_list.append((node, rel_off, parent_rel))
        cursor = _align_up(cursor + total_dir, 16)
        for name, is_dir in items:
            if is_dir and name not in (".", ".."):
                pending.append((node["dirs"][name], rel_off))

    # Dosya verilerini yerleştir
    data_start_abs = _align_up(HEADER_SIZE + cursor, data_align)
    file_offsets: dict[str, int] = {}  # normalized path -> offset_units
    data_chunks = bytearray()
    cur_abs = data_start_abs

    def place_files(node: dict[str, Any], prefix: str) -> None:
        nonlocal cur_abs
        for name, is_dir in dir_names(node):
            if name in (".", ".."):
                continue
            rel = f"{prefix}{name}"
            if is_dir:
                place_files(node["dirs"][name], rel + "/")
            else:
                payload = node["files"][name]
                aligned_abs = _align_up(cur_abs, data_align)
                if aligned_abs > cur_abs:
                    data_chunks.extend(b"\x00" * (aligned_abs - cur_abs))
                    cur_abs = aligned_abs
                file_offsets[rel] = cur_abs // data_align
                data_chunks.extend(payload)
                cur_abs += len(payload)

    place_files(root, "")

    # İkinci geçiş: dizin tablolarını üret
    dir_area = bytearray(data_start_abs - HEADER_SIZE)

    def write_dirs(node: dict[str, Any], prefix: str, rel_off: int, parent_rel: int) -> None:
        items = dir_names(node)
        tbl_size = 4 + len(items) * 12
        strings = bytearray()
        table = bytearray()
        table.extend(struct.pack("<I", len(items)))
        for name, is_dir in items:
            name_off = tbl_size + len(strings)
            strings.extend(name.encode("ascii") + b"\x00")
            if is_dir:
                if name == ".":
                    target_rel = rel_off
                    target_sz = node_to_size[id(node)]
                elif name == "..":
                    target_rel = parent_rel
                    target_sz = node_to_size[id(node)] if parent_rel == rel_off else dir_sizes_by_rel[parent_rel]
                else:
                    child = node["dirs"][name]
                    target_rel = node_to_rel[id(child)]
                    target_sz = node_to_size[id(child)]
                table.extend(struct.pack("<III", name_off | DIR_FLAG, target_rel >> 4, target_sz))
            else:
                rel = f"{prefix}{name}"
                table.extend(struct.pack("<III", name_off, file_offsets[rel], len(node["files"][name])))
        blob = bytes(table) + bytes(strings)
        dir_area[rel_off : rel_off + len(blob)] = blob
        for name, is_dir in items:
            if is_dir and name not in (".", ".."):
                write_dirs(node["dirs"][name], f"{prefix}{name}/", node_to_rel[id(node["dirs"][name])], rel_off)

    dir_sizes_by_rel = {rel_off: node_to_size[id(node)] for node, rel_off, _ in dir_list}
    write_dirs(root, "", 0, 0)

    header = struct.pack("<4sIII", ROM2_MAGIC, version, cursor, data_align) + tail16
    return header + bytes(dir_area) + bytes(data_chunks)


class Rom2Reader:
    """`ArchiveFormat.open` dönüşü: üyeleri listeler ve tek tek okur."""

    def __init__(self, storage: Any) -> None:
        self._storage = storage
        self._entries = {e.path: e for e in list_rom2_entries(storage.read)}

    def members(self) -> dict[str, int]:
        return {p: e.size for p, e in self._entries.items()}

    def read(self, member: str) -> bytes:
        norm = member.replace("\\", "/")
        entry = self._entries.get(norm)
        if entry is None:
            raise FormatError(f"ROM2 arşivinde üye bulunamadı: {norm}")
        return bytes(self._storage.read(entry.offset, entry.size))


class Rom2ArchiveFormat:
    """NXTR `ArchiveFormat` uygulaması: `.rom` (data.rom, patch.rom, append.rom)."""

    name = "higurashi_rom2"
    label = "Entergram ROM2 arşivi (.rom)"
    suffixes = (".rom",)

    def detect(self, path: str, head: bytes) -> bool:
        return head.startswith(ROM2_MAGIC)

    def open(self, game: Any, path: str) -> Rom2Reader:
        return Rom2Reader(game.open(path))

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: Any) -> dict[str, bytes]:
        """Değişiklikleri oyunun mevcut `patch.rom` (yoksa yeni) arşivinde birleştirir."""
        out: dict[str, bytes] = {}
        for arch_path, member_map in changes.items():
            if not member_map:
                continue
            reader = Rom2Reader(game.open(arch_path))
            merged: dict[str, bytes] = {m: reader.read(m) for m in reader.members()}
            merged.update({k.replace("\\", "/"): v for k, v in member_map.items()})
            out[arch_path] = build_rom2(merged, data_align=1)
        return out
