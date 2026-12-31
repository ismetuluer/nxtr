"""Eski sürüm (v2.0.0) Inazuma Eleven: Victory Road Türkçe yamasını v7.3.0 `.nxproj` projesine aktarır.

Yalnızca izinli NXTR modüllerini ve Python standart kütüphanesini kullanır (`imports.py` denetiminden temiz geçer).
Kullanım (depo kökünden):
    python -m eklentiler.inazuma.yama_aktar --proj <proje.nxproj> --yama <v2_yama_klasoru_veya_cpk>
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from nxceviri.core.archives.cpk import CpkFile
from nxceviri.core.formats.base import ControlCode, FormatError
from nxceviri.core.translate import placeholders

from . import arsiv
from .plugin import PLUGIN

_PROTECTED_STATUSES = frozenset({"approved", "redacted"})


class _BytesStorage:
    """`CpkFile` için yalnızca standart kütüphaneyle bellekte bayt deposu."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    @property
    def size(self) -> int:
        return len(self._data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


@dataclass(frozen=True)
class PatchEntry:
    """Eski yamadaki tek bir metin girdisi (yer tutuculu metin + ham kontrol kodları)."""

    text: str
    raw_codes: tuple[bytes, ...]


@dataclass
class MigrationStats:
    """v2.0.0 → v7.3.0 aktarım özeti."""

    total_rows: int = 0
    ported: int = 0
    identical: int = 0
    code_mismatch: int = 0
    protected: int = 0
    missing_new: int = 0
    reordered: int = 0


def find_patch_cpk(path: Path) -> Path:
    """Doğrudan CPK dosyasını ya da yama klasörü içindeki metin CPK'sını bulur."""
    if path.is_file():
        return path
    if path.is_dir():
        for candidate in path.rglob(arsiv.TEXT_CPK_SUFFIX):
            if candidate.is_file():
                return candidate
    raise FormatError(
        f"Yama metin CPK dosyası bulunamadı: {path}",
        f"'{arsiv.TEXT_CPK_SUFFIX}' dosyasını veya onu içeren yama klasörünü verin.",
    )


def read_patch_translations(patch_path: Path) -> dict[str, dict[str, PatchEntry]]:
    """Eski yama CPK'sındaki tüm EN `.cfg.bin` girdilerini `{üye_yolu: {anahtar: PatchEntry}}` olarak okur."""
    cpk_path = find_patch_cpk(patch_path)
    storage = _BytesStorage(cpk_path.read_bytes())
    cf = CpkFile(storage, cpk_path.name)  # type: ignore[arg-type]
    out: dict[str, dict[str, PatchEntry]] = {}
    for member in sorted(cf.entries):
        if not arsiv.is_en_text_member(member):
            continue
        entries = PLUGIN.extract(cf.read(member))
        out[member] = {e.key: PatchEntry(e.source, tuple(c.raw for c in e.codes)) for e in entries}
    return out


def _remap_codes(entry: PatchEntry, target_raw_codes: tuple[bytes, ...]) -> str | None:
    """Yama girdisinin ham kontrol kodlarını hedef (v7.3.0) satırının yer tutucu numaralarına eşler.

    Sıra değişmiş serbest/çift kodlar doğru ham baytla eşleşir; ham bayt çoklu kümesi uyuşmuyorsa None döner.
    """
    if len(entry.raw_codes) != len(target_raw_codes):
        return None
    if entry.raw_codes == target_raw_codes:
        return entry.text

    # Her ham kod baytı için hedefteki 1-tabanlı yer tutucu numaraları kuyruğu
    buckets: dict[bytes, list[int]] = defaultdict(list)
    for idx, raw in enumerate(target_raw_codes, 1):
        buckets[raw].append(idx)

    remapped_tokens: list[int] = []
    for raw in entry.raw_codes:
        queue = buckets.get(raw)
        if not queue:
            return None
        remapped_tokens.append(queue.pop(0))

    pieces: list[str] = []
    for piece in placeholders.split(entry.text):
        if isinstance(piece, int):
            if piece < 1 or piece > len(remapped_tokens):
                return None
            pieces.append(placeholders.token(remapped_tokens[piece - 1]))
        else:
            pieces.append(piece)
    return "".join(pieces)


def _code_roles(raw_codes: tuple[bytes, ...]) -> placeholders.CodeRoles:
    free: list[int] = []
    pairs: dict[int, placeholders.PairRole] = {}
    for idx, raw in enumerate(raw_codes, 1):
        cc = ControlCode(raw, "")
        pair = PLUGIN.paired_code(cc)
        if pair is not None:
            pairs[idx] = pair
        elif PLUGIN.movable_code(cc):
            free.append(idx)
    return placeholders.CodeRoles(free, pairs)


def apply_to_project(proj_path: Path, patch_path: Path) -> MigrationStats:
    """v2.0.0 yama çevirilerini mevcut bir `.nxproj` veritabanına `(üye_yolu, anahtar)` ile aktarır.

    Onaylı veya redakte satırlara dokunmaz; kontrol kodları uyuşmayan satırları reddeder.
    """
    patch_map = read_patch_translations(patch_path)
    stats = MigrationStats()
    now = datetime.now(UTC).isoformat(timespec="seconds")

    conn = sqlite3.connect(proj_path)
    try:
        rows = conn.execute(
            """
            SELECT e.id, f.path, e.key, e.source, e.codes, e.translation, e.status
            FROM text_entries e
            JOIN text_files f ON f.id = e.file_id
            WHERE f.format = 'inazuma'
            """
        ).fetchall()

        updates: list[tuple[str, str, int]] = []
        for row_id, file_path, key, source, codes_json, _cur_tr, status in rows:
            stats.total_rows += 1
            if status in _PROTECTED_STATUSES:
                stats.protected += 1
                continue
            member = str(file_path).rsplit(">", 1)[-1]
            file_patch = patch_map.get(member)
            if file_patch is None or key not in file_patch:
                stats.missing_new += 1
                continue
            patch_entry = file_patch[key]
            raw_list = json.loads(str(codes_json)) if codes_json else []
            target_raw = tuple(bytes.fromhex(item[0]) for item in raw_list)
            remapped = _remap_codes(patch_entry, target_raw)
            if remapped is None or "\n" in remapped or "\r" in remapped:
                stats.code_mismatch += 1
                continue
            roles = _code_roles(target_raw)
            chk = placeholders.check(str(source), remapped, roles)
            if chk.errors:
                stats.code_mismatch += 1
                continue
            if remapped == str(source):
                stats.identical += 1
                continue
            if chk.warnings:
                stats.reordered += 1
            updates.append((remapped, now, int(row_id)))
            stats.ported += 1

        if updates:
            with conn:
                conn.executemany(
                    "UPDATE text_entries SET translation = ?, status = 'machine', updated_at = ? WHERE id = ?",
                    updates,
                )
    finally:
        conn.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Eski v2.0.0 Inazuma Eleven: Victory Road Türkçe yamasını v7.3.0 .nxproj projesine aktarır."
    )
    parser.add_argument("--proj", type=Path, required=True, help="Hedef .nxproj proje dosyası")
    parser.add_argument("--yama", type=Path, required=True, help="v2.0.0 yama klasörü veya metin CPK dosyası")
    args = parser.parse_args(argv)
    stats = apply_to_project(args.proj, args.yama)
    print(f"Toplam satır:                 {stats.total_rows:,}")
    print(f"Aktarılan çeviri (makine):    {stats.ported:,} (sıra uyarılı serbest/çift kod: {stats.reordered:,})")
    print(f"Kaynakla aynı (atlandı):      {stats.identical:,}")
    print(f"Korumalı (onaylı/redakte):    {stats.protected:,}")
    print(f"Kontrol kodu uyuşmayan (ret): {stats.code_mismatch:,}")
    print(f"v7.3.0 yeni / eksik satır:    {stats.missing_new:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
