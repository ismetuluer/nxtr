"""STEINS;GATE RE:BOOT M2 `mzs\\0` + `*_info.psb.m` / `*_body.bin` arşiv okuyucu ve yeniden kurucu.

Biçim:
- `mzs\\0` | açık boyut u32 LE | gövde
- gövde = zstd(veri) XOR MT19937(init_by_array(MD5(tohum + küçük_harf_dosya_adı)))[:131]
- Dizin: `<ad>_info.psb.m` (PSB v3; `file_info`: {üye: [ofset, boyut]}, `expire_suffix_list`)
- Veri: `<ad>_body.bin` (üyeler bitişik durur; hizalama gerekmez)

Bu arşiv biçimi yalnızca metin içeren `config_info.psb.m` (+ sanal `_EXEFS_MAIN`) ve
`scenario_info.psb.m` arşivlerini tarama/çıkarma/yeniden kurma için açar; `font`, `image_hd`,
`motion` arşivleri `derived_files` ve `graphics` kancaları üzerinden işlenir.
"""

from __future__ import annotations

import hashlib
import re
import struct
from collections.abc import Mapping
from typing import Any

import zstandard as zstd

from nxceviri.core.archives import psb, psb_archive
from nxceviri.core.formats.base import FormatError, GameFiles, MemberArchive

from . import exefs

MZS_MAGIC = b"mzs\0"
MZS_HEADER_SIZE = 8
MZS_KEY_STREAM_LEN = 131
_ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
_ZSTD_LEVEL = 9
_KEY_CANDIDATE_RE = re.compile(rb"[\x21-\x7e]{4,40}")

#: Metin taraması için açılacak arşiv dizinleri.
TEXT_ARCHIVE_INDICES: frozenset[str] = frozenset(
    {
        "config_info.psb.m",
        "scenario_info.psb.m",
    }
)

# STEINS;GATE RE:BOOT M2 mzs format tohumu (Switch konsol anahtarı değildir; yalnızca arşiv XOR sabiti)
_DEFAULT_MZS_SEED_HEX = "526b336e7741385a5956307956"


def _default_seed() -> bytes:
    if not _DEFAULT_MZS_SEED_HEX:
        raise FormatError("M2 mzs format tohumu yapılandırılmamış.")
    return bytes.fromhex(_DEFAULT_MZS_SEED_HEX)


def is_mzs(data: bytes) -> bool:
    return data[:4] == MZS_MAGIC


def _base_name(name: str) -> str:
    return name.replace("\\", "/").rsplit("/", 1)[-1]


def mzs_key_stream(key: bytes, name: str, klen: int = MZS_KEY_STREAM_LEN) -> bytes:
    """`name` dosyası için 131 baytlık MT19937 XOR akışı üretir."""
    digest = hashlib.md5(key + _base_name(name).lower().encode("utf-8")).digest()
    seed = list(struct.unpack("<4I", digest))
    mt = psb_archive._mt19937_init_by_array(seed)
    words = psb_archive._mt19937_words(mt, (klen + 3) // 4)
    return struct.pack(f"<{len(words)}I", *words)[:klen]


def _xor_bytes(data: bytes, stream: bytes) -> bytes:
    reps = len(data) // len(stream) + 1
    full = (stream * reps)[: len(data)]
    return (int.from_bytes(data, "little") ^ int.from_bytes(full, "little")).to_bytes(len(data), "little")


def mzs_decode(blob: bytes, name: str, key: bytes | None = None, max_size: int = 256 * 1024 * 1024) -> bytes:
    """`mzs\\0` bloğunu çözer."""
    if len(blob) < MZS_HEADER_SIZE or not is_mzs(blob):
        raise FormatError(f"{_base_name(name)}: geçersiz mzs imzası.")
    size = struct.unpack_from("<I", blob, 4)[0]
    if size > max_size:
        raise FormatError(f"{_base_name(name)}: açık boyut çok büyük ({size:,} bayt).")
    seed = key if key is not None else _default_seed()
    plain = _xor_bytes(blob[MZS_HEADER_SIZE:], mzs_key_stream(seed, name))
    try:
        dec = zstd.ZstdDecompressor().decompress(plain, max_output_size=size + 64)
    except Exception as exc:
        raise FormatError(f"{_base_name(name)}: mzs/zstd açılamadı ({exc}).") from exc
    if len(dec) != size:
        raise FormatError(f"{_base_name(name)}: açılan boyut uyuşmuyor ({len(dec)} != {size}).")
    return dec


def mzs_encode(data: bytes, name: str, key: bytes | None = None) -> bytes:
    """Veriyi `mzs\\0` biçimine sıkıştırıp kodlar."""
    seed = key if key is not None else _default_seed()
    packed = zstd.ZstdCompressor(level=_ZSTD_LEVEL).compress(data)
    return MZS_MAGIC + struct.pack("<I", len(data)) + _xor_bytes(packed, mzs_key_stream(seed, name))


def find_mzs_key(code: bytes, name: str, blob: bytes) -> bytes | None:
    """Oyun kodundaki (`main` NSO) dizgelerden `blob` dosyasını açan tohumu bulur."""
    if len(blob) < MZS_HEADER_SIZE + 4 or not is_mzs(blob):
        return None
    target_xor = bytes(a ^ b for a, b in zip(blob[8:12], _ZSTD_MAGIC, strict=True))
    for cand in dict.fromkeys(_KEY_CANDIDATE_RE.findall(code)):
        if mzs_key_stream(cand, name)[:4] != target_xor:
            continue
        try:
            mzs_decode(blob, name, cand)
            return cand
        except FormatError:
            continue
    return None


def decode_member_blob(
    blob: bytes,
    member_name: str,
    suffixes: list[str],
    key: bytes | None = None,
) -> tuple[bytes, str]:
    """Arşiv üyesini çözer ve `(açık_veri, kullanılan_mzs_adı)` döndürür."""
    if not is_mzs(blob):
        return blob, member_name
    for cand in [member_name] + [member_name + s for s in suffixes]:
        try:
            return mzs_decode(blob, cand, key), cand
        except FormatError:
            continue
    raise FormatError(f"Arşiv üyesi açılamadı: {member_name}")


def body_name_for_index(index_path: str) -> str:
    if not index_path.lower().endswith("_info.psb.m"):
        raise FormatError(f"Beklenmeyen M2 arşiv dizin adı: {index_path}")
    return index_path[: -len("_info.psb.m")] + "_body.bin"


def open_mzs_index(index_path: str, index_blob: bytes, key: bytes | None = None) -> tuple[bytes, dict[str, Any]]:
    """`*_info.psb.m` dizinini açar ve `(açık_psb, kök_sözlük)` döndürür."""
    raw_psb = mzs_decode(index_blob, index_path, key)
    root = psb.Psb(raw_psb).root()
    if not isinstance(root, dict) or "file_info" not in root:
        raise FormatError(f"{index_path}: geçerli bir M2 arşiv dizini değil.")
    return raw_psb, root


def rebuild_archive(
    index_path: str,
    index_blob: bytes,
    body_data: bytes | Any,
    changes: Mapping[str, bytes],
    key: bytes | None = None,
) -> tuple[bytes, bytes]:
    """M2 `*_info.psb.m` + `*_body.bin` arşivini değişmeyen üyeleri bayt bayt koruyarak yeniden kurar.

    `body_data`: `bytes` veya `.read(offset, size)` destekleyen `Storage`.
    Dönüş: `(yeni_index_blob, yeni_body_bytes)`.
    """
    real_changes = {k: v for k, v in changes.items() if k != exefs.EXEFS_MEMBER_NAME}
    raw_index, root = open_mzs_index(index_path, index_blob, key)
    finfo = root.get("file_info") or {}
    suffixes = list(root.get("expire_suffix_list") or [])
    if not isinstance(finfo, dict):
        raise FormatError(f"{index_path}: file_info sözlüğü eksik.")

    if not real_changes:
        orig_body = body_data if isinstance(body_data, (bytes, bytearray)) else body_data.read_all()
        return index_blob, bytes(orig_body)

    def read_span(off: int, sz: int) -> bytes:
        if isinstance(body_data, (bytes, bytearray)):
            return bytes(body_data[off : off + sz])
        return bytes(body_data.read(off, sz))

    # Üyeleri mevcut ofset sırasıyla yeniden yaz; değişmeyen üyeler ham bayt olarak kopyalanır
    ordered = sorted(finfo.items(), key=lambda kv: (kv[1][0], kv[0]))
    new_body = bytearray()
    new_finfo: dict[str, list[int]] = {}

    for mname, span in ordered:
        off, sz = int(span[0]), int(span[1])
        orig_chunk = read_span(off, sz) if sz > 0 else b""
        if mname in real_changes:
            if is_mzs(orig_chunk):
                _, used_name = decode_member_blob(orig_chunk, mname, suffixes, key)
                encoded = mzs_encode(real_changes[mname], used_name, key)
            else:
                encoded = real_changes[mname]
            new_finfo[mname] = [len(new_body), len(encoded)]
            new_body.extend(encoded)
        else:
            new_finfo[mname] = [len(new_body), len(orig_chunk)]
            new_body.extend(orig_chunk)

    # Arşivde olmayan yeni üyeler varsa sona ekle
    for mname, payload in real_changes.items():
        if mname in new_finfo:
            continue
        enc_name = mname if mname.endswith(".m") else (mname + (suffixes[0] if suffixes else ".psb.m"))
        encoded = mzs_encode(payload, enc_name, key)
        new_finfo[mname] = [len(new_body), len(encoded)]
        new_body.extend(encoded)

    root["file_info"] = new_finfo
    new_index_psb = psb.replace_root(raw_index, root)
    new_index_blob = mzs_encode(new_index_psb, index_path, key)
    return new_index_blob, bytes(new_body)


class MzsArchive(MemberArchive):
    """Açık bir M2 `*_info.psb.m` + `*_body.bin` arşivi."""

    def __init__(self, game: GameFiles, index_path: str, key: bytes | None = None) -> None:
        self._index_path = index_path
        self._key = key
        self._body_path = body_name_for_index(index_path)
        if self._body_path not in game.files:
            raise FormatError(f"{index_path} için veri dosyası ({self._body_path}) bulunamadı.")
        index_blob = game.open(index_path).read_all()
        _, root = open_mzs_index(index_path, index_blob, key)
        self._suffixes: list[str] = list(root.get("expire_suffix_list") or [])
        finfo = root.get("file_info") or {}
        self._entries: dict[str, tuple[int, int]] = {
            str(k): (int(v[0]), int(v[1])) for k, v in finfo.items()
        }
        self._body = game.open(self._body_path)
        self._include_exefs = index_path.replace("\\", "/").rsplit("/", 1)[-1].lower() == "config_info.psb.m"
        self._exefs_blob = exefs.build_virtual_blob() if self._include_exefs else b""

    def members(self) -> dict[str, int]:
        out = {k: sz for k, (_off, sz) in self._entries.items()}
        if self._include_exefs:
            out[exefs.EXEFS_MEMBER_NAME] = len(self._exefs_blob)
        return out

    def read(self, member: str) -> bytes:
        if self._include_exefs and member == exefs.EXEFS_MEMBER_NAME:
            return self._exefs_blob
        span = self._entries.get(member)
        if span is None:
            raise FormatError(f"{self._index_path} içinde üye bulunamadı: {member}")
        off, sz = span
        raw = self._body.read(off, sz) if sz > 0 else b""
        dec, _ = decode_member_blob(raw, member, self._suffixes, self._key)
        return dec


class MzsArchiveFormat:
    """NXTR `ArchiveFormat` uyumlu STEINS;GATE RE:BOOT M2 `mzs\\0` arşiv biçimi."""

    name = "sgreboot_mzs"
    label = "STEINS;GATE RE:BOOT M2 arşivi (mzs/PSB)"
    suffixes = (".psb.m",)

    def detect(self, path: str, head: bytes) -> bool:
        base = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
        return base in TEXT_ARCHIVE_INDICES and is_mzs(head)

    def open(self, game: GameFiles, path: str) -> MzsArchive:
        return MzsArchive(game, path)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: GameFiles) -> dict[str, bytes]:
        outputs: dict[str, bytes] = {}
        for arc_path, member_changes in changes.items():
            real_changes = {k: v for k, v in member_changes.items() if k != exefs.EXEFS_MEMBER_NAME}
            if not real_changes:
                continue
            body_path = body_name_for_index(arc_path)
            idx_blob = game.open(arc_path).read_all()
            body_storage = game.open(body_path)
            new_idx, new_body = rebuild_archive(arc_path, idx_blob, body_storage, real_changes)
            outputs[arc_path] = new_idx
            outputs[body_path] = new_body
        return outputs
