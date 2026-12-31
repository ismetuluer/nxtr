"""Skyrim BSA v105 arşiv okuyucu ve yeniden kurucu testleri (elle üretilmiş örneklerle)."""

from __future__ import annotations

import importlib.util
import struct
import sys
from collections.abc import Collection
from pathlib import Path

import lz4.frame

KLASOR = Path(__file__).resolve().parents[1]


def _load_plugin():
    if "eklenti_skyrim" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "eklenti_skyrim", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
        )
        assert spec is not None
        assert spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
    return sys.modules["eklenti_skyrim"]


class _MemByteSource:
    def __init__(self, data: bytes) -> None:
        self._data = data

    @property
    def size(self) -> int:
        return len(self._data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


class _MemGameFiles:
    def __init__(self, mapping: dict[str, bytes]) -> None:
        self._map = mapping

    @property
    def files(self) -> Collection[str]:
        return self._map.keys()

    def open(self, path: str) -> _MemByteSource:
        return _MemByteSource(self._map[path])


def _bsa_hash_str(name: str, ext: str = "") -> int:
    name = name.lower().replace("/", "\\")
    ext = ext.lower()
    if not name:
        return 0
    b = name.encode("latin1")
    h1 = b[-1] | ((b[-2] << 8) if len(b) > 2 else 0) | (len(b) << 16) | (b[0] << 24)
    if ext == ".kf":
        h1 |= 0x80
    elif ext == ".nif":
        h1 |= 0x8000
    elif ext == ".dds":
        h1 |= 0x8080
    elif ext == ".wav":
        h1 |= 0x80000000
    h2 = 0
    for ch in b[1:-2]:
        h2 = ((h2 * 0x1003F) + ch) & 0xFFFFFFFF
    h3 = 0
    for ch in ext.encode("latin1"):
        h3 = ((h3 * 0x1003F) + ch) & 0xFFFFFFFF
    h2 = (h2 + h3) & 0xFFFFFFFF
    return (h2 << 32) | (h1 & 0xFFFFFFFF)


def build_bsa_v105(
    members: dict[str, bytes],
    *,
    default_compressed: bool = False,
    embed_names: bool = False,
    toggle_compressed: set[str] | None = None,
) -> bytes:
    """Elle üretilmiş geçerli bir BSA v105 arşivi kurar."""
    toggle_compressed = toggle_compressed or set()
    by_folder: dict[str, list[tuple[str, str, bytes]]] = {}
    for full_path, data in members.items():
        norm = full_path.replace("\\", "/")
        if "/" in norm:
            folder, fname = norm.rsplit("/", 1)
        else:
            folder, fname = "", norm
        by_folder.setdefault(folder.replace("/", "\\"), []).append((full_path, fname, data))

    sorted_folders = sorted(by_folder.items(), key=lambda kv: _bsa_hash_str(kv[0]))
    aflags = 0x1 | 0x2  # has_dir_names | has_file_names
    if default_compressed:
        aflags |= 0x4
    if embed_names:
        aflags |= 0x100

    folder_count = len(sorted_folders)
    file_count = len(members)

    # Folder blocks and filename block
    folder_names_bytes = [f.encode("latin1") + b"\x00" for f, _ in sorted_folders]
    total_folder_name_len = sum(len(b) for b in folder_names_bytes)

    all_file_names: list[bytes] = []
    sorted_entries_per_folder: list[list[tuple[str, str, int, bytes]]] = []
    for _folder, flist in sorted_folders:
        items = []
        for full_path, fname, data in flist:
            if "." in fname:
                stem, ext = fname.rsplit(".", 1)
                ext = "." + ext
            else:
                stem, ext = fname, ""
            items.append((full_path, fname, _bsa_hash_str(stem, ext), data))
        items.sort(key=lambda x: x[2])
        sorted_entries_per_folder.append(items)
        for _, fname, _, _ in items:
            all_file_names.append(fname.encode("latin1") + b"\x00")

    filename_block = b"".join(all_file_names)
    total_file_name_len = len(filename_block)

    header_size = 36
    folder_records_size = folder_count * 24
    folder_blocks_size = folder_count + total_folder_name_len + file_count * 16
    data_start = header_size + folder_records_size + folder_blocks_size + total_file_name_len

    # Build data payloads
    payloads: list[tuple[int, int, bytes]] = []  # (size_raw, offset, blob)
    cur_off = data_start
    for folder, items in zip((f for f, _ in sorted_folders), sorted_entries_per_folder, strict=True):
        for full_path, fname, _nhash, data in items:
            is_comp = default_compressed ^ (full_path in toggle_compressed)
            blob = b""
            if embed_names:
                emb = (f"{folder}\\{fname}" if folder else fname).encode("latin1")
                blob += bytes([len(emb)]) + emb
            if is_comp:
                comp = lz4.frame.compress(data)
                blob += struct.pack("<I", len(data)) + comp
            else:
                blob += data
            size_raw = len(blob) | (0x40000000 if (full_path in toggle_compressed) else 0)
            payloads.append((size_raw, cur_off, blob))
            cur_off += len(blob)

    header = struct.pack(
        "<4sIIIIIIII",
        b"BSA\x00",
        105,
        header_size,
        aflags,
        folder_count,
        file_count,
        total_folder_name_len,
        total_file_name_len,
        0,
    )

    folder_records = bytearray()
    folder_blocks = bytearray()
    cur_fb_off = header_size + folder_records_size + total_file_name_len
    pidx = 0
    for (folder, _), fnb, items in zip(sorted_folders, folder_names_bytes, sorted_entries_per_folder, strict=True):
        folder_records += struct.pack("<QIIQ", _bsa_hash_str(folder), len(items), 0, cur_fb_off)
        block_len = 1 + len(fnb) + len(items) * 16
        cur_fb_off += block_len
        folder_blocks.append(len(fnb))
        folder_blocks += fnb
        for _, _, nhash, _ in items:
            size_raw, doff, _ = payloads[pidx]
            pidx += 1
            folder_blocks += struct.pack("<QII", nhash, size_raw, doff)

    return bytes(header + folder_records + folder_blocks + filename_block + b"".join(b for _, _, b in payloads))


def test_bsa_detect_open_and_read_uncompressed() -> None:
    mod = _load_plugin()
    bsa_fmt = mod.PLUGIN.archive_formats()[0]
    raw = build_bsa_v105(
        {
            "strings/test_english.strings": b"hello world",
            "interface/fontconfig.txt": b"fontlib test",
        }
    )
    assert bsa_fmt.detect("Data/Test.bsa", raw[:4096])
    assert not bsa_fmt.detect("Data/Test.bsa", b"NOPE" + raw[4:64])

    game = _MemGameFiles({"Data/Test.bsa": raw})
    arc = bsa_fmt.open(game, "Data/Test.bsa")
    assert set(arc.members().keys()) == {"strings/test_english.strings", "interface/fontconfig.txt"}
    assert arc.read("strings/test_english.strings") == b"hello world"
    assert arc.read("interface/fontconfig.txt") == b"fontlib test"


def test_bsa_compressed_and_embedded_names() -> None:
    mod = _load_plugin()
    bsa_fmt = mod.PLUGIN.archive_formats()[0]
    raw = build_bsa_v105(
        {
            "strings/a_english.strings": b"A" * 500,
            "strings/b_english.dlstrings": b"B" * 300,
        },
        default_compressed=True,
        embed_names=True,
        toggle_compressed={"strings/b_english.dlstrings"},
    )
    game = _MemGameFiles({"Data/Comp.bsa": raw})
    arc = bsa_fmt.open(game, "Data/Comp.bsa")
    assert arc.read("strings/a_english.strings") == b"A" * 500
    assert arc.read("strings/b_english.dlstrings") == b"B" * 300


def test_bsa_rebuild_preserves_unchanged_and_updates_changed() -> None:
    mod = _load_plugin()
    bsa_fmt = mod.PLUGIN.archive_formats()[0]
    raw = build_bsa_v105(
        {
            "strings/a_english.strings": b"original A",
            "strings/b_english.strings": b"original B",
            "interface/other.txt": b"untouched",
        },
        default_compressed=True,
    )
    game = _MemGameFiles({"Data/Test.bsa": raw})
    rebuilt = bsa_fmt.rebuild({"Data/Test.bsa": {"strings/a_english.strings": b"updated A!"}}, game)
    assert "Data/Test.bsa" in rebuilt
    game2 = _MemGameFiles({"Data/Test.bsa": rebuilt["Data/Test.bsa"]})
    arc2 = bsa_fmt.open(game2, "Data/Test.bsa")
    assert arc2.read("strings/a_english.strings") == b"updated A!"
    assert arc2.read("strings/b_english.strings") == b"original B"
    assert arc2.read("interface/other.txt") == b"untouched"


def test_bsa_rebuild_can_add_new_member() -> None:
    mod = _load_plugin()
    bsa_fmt = mod.PLUGIN.archive_formats()[0]
    raw = build_bsa_v105({"strings/a_english.strings": b"orig"})
    game = _MemGameFiles({"Data/Test.bsa": raw})
    rebuilt = bsa_fmt.rebuild({"Data/Test.bsa": {"interface/new.txt": b"new data"}}, game)
    game2 = _MemGameFiles({"Data/Test.bsa": rebuilt["Data/Test.bsa"]})
    arc2 = bsa_fmt.open(game2, "Data/Test.bsa")
    assert arc2.read("strings/a_english.strings") == b"orig"
    assert arc2.read("interface/new.txt") == b"new data"
