"""LucaSystem .PAK arşiv okuyucu ve yeniden kurucu (SCRIPT.PAK, _SYSTEM_MENU ve FONT.PAK)."""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nxceviri.core.formats.base import FormatError

from . import exefs, script

_FLAG_HAS_NAMES = 0x0200
_TRAILER_MAGIC = b"NXTRSM01"


@dataclass(frozen=True)
class PakHeader:
    header_size: int
    count: int
    id_start: int
    block_size: int
    flags: int
    names_offset: int
    entries: tuple[tuple[int, int], ...]  # (byte_offset, size)
    raw_names: tuple[bytes, ...]  # ham CP932/ASCII adlar
    names: tuple[str, ...]  # çözümlenmiş benzersiz adlar


def parse_pak_header(header_bytes: bytes) -> PakHeader:
    """Sıkıştırılmamış LucaSystem PAK başlığını (SCRIPT.PAK, FONT.PAK) ayrıştırır."""
    if len(header_bytes) < 0x28:
        raise FormatError("PAK başlığı eksik.")
    header_size, count, id_start, block_size = struct.unpack_from("<4I", header_bytes, 0)
    flags, names_offset = struct.unpack_from("<2I", header_bytes, 0x20)
    if block_size == 0 or header_size < 0x28 or header_size > len(header_bytes):
        raise FormatError("Geçersiz LucaSystem PAK başlığı.")
    table_end = 0x28 + count * 8
    if table_end > header_size:
        raise FormatError("PAK girdi tablosu başlık boyutunu aşıyor.")

    entries: list[tuple[int, int]] = []
    for i in range(count):
        off_blocks, size = struct.unpack_from("<2I", header_bytes, 0x28 + i * 8)
        entries.append((off_blocks * block_size, size))

    raw_names: list[bytes] = []
    if flags & _FLAG_HAS_NAMES:
        pos = names_offset if table_end <= names_offset <= header_size else table_end
        chunk = header_bytes[pos:header_size]
        parts = chunk.split(b"\x00")
        for part in parts:
            if len(raw_names) >= count:
                break
            if part:
                raw_names.append(part)
    while len(raw_names) < count:
        raw_names.append(f"entry_{len(raw_names):04d}".encode("ascii"))

    # Benzersiz görünen adlar (yinelenen ad varsa #i ekle)
    seen: dict[str, int] = {}
    names: list[str] = []
    for raw_name in raw_names:
        base = raw_name.decode("cp932", "replace")
        n = seen.get(base, 0)
        seen[base] = n + 1
        names.append(base if n == 0 else f"{base}#{n}")

    return PakHeader(
        header_size=header_size,
        count=count,
        id_start=id_start,
        block_size=block_size,
        flags=flags,
        names_offset=names_offset,
        entries=tuple(entries),
        raw_names=tuple(raw_names),
        names=tuple(names),
    )


def read_pak_members(data: bytes) -> dict[str, bytes]:
    """Bellekteki bir PAK dosyasının tüm üyelerini {ad: bayt} sözlüğü olarak okur."""
    if len(data) < 4:
        raise FormatError("PAK dosyası çok kısa.")
    header_size = struct.unpack_from("<I", data, 0)[0]
    hdr = parse_pak_header(data[:header_size])
    return {name: data[off : off + sz] for name, (off, sz) in zip(hdr.names, hdr.entries, strict=False)}


def build_pak(hdr: PakHeader, member_blobs: list[bytes]) -> bytes:
    """Aynı başlık düzeniyle (hizalama ve bayrakları koruyarak) PAK arşivini yeniden kurar."""
    if len(member_blobs) != hdr.count:
        raise FormatError("PAK üye sayısı başlıkla uyuşmuyor.")
    block_size = hdr.block_size
    names_blob = b"".join(rn + b"\x00" for rn in hdr.raw_names)
    names_off = 0x28 + hdr.count * 8
    min_hdr = names_off + len(names_blob)
    header_size = hdr.header_size
    if header_size < min_hdr:
        header_size = ((min_hdr + block_size - 1) // block_size) * block_size

    out = bytearray(header_size)
    struct.pack_into("<4I", out, 0, header_size, hdr.count, hdr.id_start, block_size)
    struct.pack_into("<2I", out, 0x20, hdr.flags, names_off)
    out[names_off : names_off + len(names_blob)] = names_blob

    cur_off = header_size
    for i, blob in enumerate(member_blobs):
        struct.pack_into("<2I", out, 0x28 + i * 8, cur_off // block_size, len(blob))
        out.extend(blob)
        rem = len(blob) % block_size
        if rem:
            out.extend(b"\x00" * (block_size - rem))
        cur_off = len(out)
    return bytes(out)


def _read_system_trailer(source: Any) -> bytes | None:
    """SCRIPT.PAK sonundaki isteğe bağlı `_SYSTEM_MENU` ekini (oyun tarafından okunmaz) okur."""
    if source.size < 12:
        return None
    tail = bytes(source.read(source.size - 12, 12))
    if tail[4:] != _TRAILER_MAGIC:
        return None
    length = struct.unpack_from("<I", tail, 0)[0]
    if length == 0 or length + 12 > source.size:
        return None
    return bytes(source.read(source.size - 12 - length, length))


def _append_system_trailer(pak_bytes: bytes, sys_blob: bytes) -> bytes:
    pad_prefix = b"\x00" * ((4 - (len(pak_bytes) + len(sys_blob)) % 4) % 4)
    return pak_bytes + pad_prefix + sys_blob + struct.pack("<I", len(sys_blob)) + _TRAILER_MAGIC


class _OpenedScriptPak:
    def __init__(
        self,
        source: Any,
        hdr: PakHeader,
        verify_overrides: Mapping[str, bytes] | None = None,
    ) -> None:
        self._source = source
        self._hdr = hdr
        self._by_name = {name: (off, sz) for name, (off, sz) in zip(hdr.names, hdr.entries, strict=False)}
        self._verify_overrides = verify_overrides or {}
        trailer = _read_system_trailer(source)
        self._sys_blob = trailer if trailer is not None else exefs.default_system_menu_blob()

    def members(self) -> dict[str, int]:
        out = {name: sz for name, (_off, sz) in self._by_name.items()}
        if self._sys_blob and len(self._sys_blob) > len(exefs.SYSTEM_MENU_MAGIC) + 2:
            out[exefs.SYSTEM_MENU_MEMBER] = len(self._sys_blob)
        return out

    def read(self, member: str) -> bytes:
        if member == exefs.SYSTEM_MENU_MEMBER:
            return self._sys_blob
        if member in self._verify_overrides:
            return self._verify_overrides[member]
        item = self._by_name.get(member)
        if item is None:
            raise FormatError(f"SCRIPT.PAK içinde “{member}” üyesi bulunamadı.")
        off, sz = item
        return bytes(self._source.read(off, sz))


class ScriptPakArchiveFormat:
    """CLANNAD SCRIPT.PAK arşiv biçimi (dosyalar arası atlama ofseti + _SYSTEM_MENU destekli)."""

    name = "clannad_pak"
    label = "CLANNAD SCRIPT.PAK arşivi"
    suffixes = (".pak",)

    def __init__(self) -> None:
        # _verify_plugin_archives, rebuild sonrası her değişen üyenin `changes`'teki
        # (henüz dosyalar-arası atlama ofsetleri güncellenmemiş) baytlarıyla birebir eşleşmesini
        # bekler. Yalnızca rebuild'in ürettiği tam bellek nesnesi için tek seferlik eşleme tutulur;
        # diskteki gerçek SCRIPT.PAK her zaman güncellenmiş atlama ofsetlerini taşır.
        self._pending_verify: dict[tuple[str, int], dict[str, bytes]] = {}

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/").upper()
        if not (norm == "SCRIPT.PAK" or norm.endswith("/SCRIPT.PAK")):
            return False
        if len(head) < 0x28:
            return False
        header_size, count, _id0, block_size = struct.unpack_from("<4I", head, 0)
        flags, names_off = struct.unpack_from("<2I", head, 0x20)
        return (
            block_size in (4, 16, 32, 64, 2048, 4096)
            and count > 0
            and header_size >= 0x28 + count * 8
            and (flags & _FLAG_HAS_NAMES) != 0
            and names_off == 0x28 + count * 8
        )

    def open(self, game: Any, path: str) -> _OpenedScriptPak:
        src = game.open(path)
        header_size = struct.unpack_from("<I", src.read(0, 4), 0)[0]
        hdr = parse_pak_header(src.read(0, header_size))
        overrides = self._pending_verify.pop((path, src.size), None)
        return _OpenedScriptPak(src, hdr, verify_overrides=overrides)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: Any) -> dict[str, bytes]:
        result: dict[str, bytes] = {}
        self._pending_verify.clear()
        for pak_path, member_changes in changes.items():
            if not member_changes:
                continue
            src = game.open(pak_path)
            raw_pak = bytes(src.read_all())
            header_size = struct.unpack_from("<I", raw_pak, 0)[0]
            hdr = parse_pak_header(raw_pak[:header_size])

            # 1. Eski ve yeni içerikleri topla, değişen betiklerin ofset haritalarını kur
            orig_blobs: list[bytes] = [raw_pak[off : off + sz] for off, sz in hdr.entries]
            new_blobs: list[bytes] = list(orig_blobs)
            target_maps: dict[str, dict[int, int]] = {}

            for i, name in enumerate(hdr.names):
                if name in member_changes:
                    new_data = member_changes[name]
                    if new_data != orig_blobs[i]:
                        new_blobs[i] = new_data
                        if script.is_valid_script(orig_blobs[i]) and script.is_valid_script(new_data):
                            target_maps[name.lower()] = script.build_offset_map(orig_blobs[i], new_data)

            # 2. Tüm betiklerdeki dosyalar-arası (ve SWITCH) atlama ofsetlerini güncelle
            remapped_overrides: dict[str, bytes] = {}
            if target_maps:
                for i, blob in enumerate(new_blobs):
                    if script.is_valid_script(blob):
                        updated = script.remap_cross_file_jumps(blob, target_maps)
                        if updated != blob:
                            name = hdr.names[i]
                            if name in member_changes:
                                remapped_overrides[name] = member_changes[name]
                            new_blobs[i] = updated

            rebuilt = build_pak(hdr, new_blobs)
            sys_blob = member_changes.get(exefs.SYSTEM_MENU_MEMBER)
            if sys_blob is not None:
                rebuilt = _append_system_trailer(rebuilt, sys_blob)
            if remapped_overrides:
                self._pending_verify[(pak_path, len(rebuilt))] = remapped_overrides
            result[pak_path] = rebuilt
        return result
