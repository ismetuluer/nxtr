"""FINAL FANTASY RESONANCE için Oodle Kraken destekli Unreal .pak arşiv biçimi.

Orijinal 2.8 GB `FFRS-Switch.pak` dosyasını belleğe almadan okur (Oodle Kraken bloklarını
`oodle.py` ile açar) ve dışa aktarmada yalnızca değişen üyeleri (çevrilmiş `.locres` ve
yamalanmış `.ufont` dosyalarını) sıkıştırmasız küçük bir `FFRS-Switch_NXCeviri_P.pak` yama
pak'ına yazar.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from typing import Protocol

from nxceviri.core.archives.pak import MAGIC as PAK_MAGIC
from nxceviri.core.archives.pak import PakFile, build_patch_pak, relative_to_mount
from nxceviri.core.formats.base import FormatError, GameFiles

from .oodle import OodleError, decompress_kraken

_PAK_MAGIC_BYTES = struct.pack("<I", PAK_MAGIC)
_OODLE_BLOCK_SIZE = 0x10000


class _FileStorageLike(Protocol):
    @property
    def size(self) -> int: ...

    def read(self, offset: int, size: int) -> bytes: ...

    def read_all(self) -> bytes: ...


class _StorageAdapter:
    """`GameFiles.open` sonucunu `PakFile`'ın beklediği `Storage` protokolüne uyarlar."""

    def __init__(self, inner: _FileStorageLike) -> None:
        self._inner = inner

    @property
    def size(self) -> int:
        return self._inner.size

    def read(self, offset: int, size: int) -> bytes:
        return self._inner.read(offset, size)

    def read_all(self) -> bytes:
        return self._inner.read_all()


class OodlePakMemberArchive:
    """Tek bir `.pak` dosyasını Oodle Kraken desteğiyle okuyan `MemberArchive`."""

    def __init__(self, pak: PakFile) -> None:
        self._pak = pak

    @property
    def mount_point(self) -> str:
        return self._pak.mount_point

    @property
    def version(self) -> int:
        return self._pak.version

    def members(self) -> Mapping[str, int]:
        return {name: entry.uncompressed_size for name, entry in self._pak.entries.items()}

    def read(self, member: str) -> bytes:
        entry = self._pak.entries.get(member)
        if entry is None:
            raise FormatError(f"Üye pak arşivinde bulunamadı: {member}")
        if entry.encrypted:
            raise FormatError(f"Şifreli pak üyesi okunamıyor: {member}")
        if not entry.compression or entry.compression != "Oodle":
            return self._pak.read(member)

        if not entry.blocks:
            raw = self._pak.storage.read(entry.offset + entry.header_size, entry.size)
            try:
                return decompress_kraken(raw, entry.uncompressed_size)
            except OodleError as exc:
                raise FormatError(f"Oodle sıkıştırması açılamadı ({member}): {exc}") from None

        out = bytearray()
        remaining = entry.uncompressed_size
        last_index = len(entry.blocks) - 1
        for i, (start, end) in enumerate(entry.blocks):
            raw = self._pak.storage.read(start, end - start)
            want = remaining if i == last_index else min(_OODLE_BLOCK_SIZE, remaining)
            try:
                out.extend(decompress_kraken(raw, want))
            except OodleError as exc:
                raise FormatError(f"Oodle bloğu #{i} açılamadı ({member}): {exc}") from None
            remaining -= want
        return bytes(out)


def patch_pak_path(top: str) -> str:
    """Orijinal `.pak` yolundan Unreal `_P.pak` yama yolu üretir."""
    folder, _, name = top.rpartition("/")
    stem = name[: -len(".pak")] if name.lower().endswith(".pak") else name
    patched = f"{stem}_NXCeviri_P.pak"
    return f"{folder}/{patched}" if folder else patched


class FfrsPakArchive:
    """`ArchiveFormat` uygulaması: Oodle Kraken destekli `.pak` okuma ve `_P.pak` yazma."""

    name = "ffrs_pak"
    label = "FFRS Unreal .pak (Oodle Kraken)"
    suffixes = (".pak",)

    def detect(self, path: str, head: bytes) -> bool:
        return path.lower().endswith(".pak")

    def open(self, game: GameFiles, path: str) -> OodlePakMemberArchive:
        if path not in game.files:
            raise FormatError(f"Pak dosyası bulunamadı: {path}")
        storage = _StorageAdapter(game.open(path))
        tail_len = min(storage.size, 512)
        if tail_len < 44 or _PAK_MAGIC_BYTES not in storage.read(storage.size - tail_len, tail_len):
            raise FormatError(f"Geçerli bir Unreal .pak dosyası değil: {path}")
        # PakFile doğrudan Storage protokolünü kabul eder
        pak = PakFile(storage, path)  # type: ignore[arg-type]
        return OodlePakMemberArchive(pak)

    def rebuild(
        self,
        changes: Mapping[str, Mapping[str, bytes]],
        game: GameFiles,
    ) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for top, member_changes in sorted(changes.items()):
            if not member_changes:
                continue
            orig = self.open(game, top)
            rel_files: dict[str, bytes] = {}
            for member, data in sorted(member_changes.items()):
                rel_files[relative_to_mount(orig.mount_point, member)] = data
            built = build_patch_pak(orig.mount_point, rel_files, orig.version)
            out[patch_pak_path(top)] = built
        return out
