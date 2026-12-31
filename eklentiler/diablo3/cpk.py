"""Blizzard Diablo III Console CPK v7 (0xA1B2C3D4) arşiv okuyucu ve yazıcı."""

from __future__ import annotations

import struct
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nxceviri.core.formats.base import FormatError

CPK_MAGIC = 0xA1B2C3D4
CPK_MAGIC_BYTES = b"\xd4\xc3\xb2\xa1"
CPK_VERSION = 7
HEADER_SIZE = 0x48
DEFAULT_BLK_SIZE = 0x10000  # 64 KB
DEFAULT_IDX_GRAN = 0x4000  # 16 KB
PATCH_TARGET_CPK = "Update/CPKs/Patch2_7_7.cpk"


def _read_bits_be(buf: bytes | memoryview, bitpos: int, width: int) -> int:
    if width == 0:
        return 0
    byte_pos = bitpos >> 3
    bit_off = bitpos & 7
    need = (bit_off + width + 7) >> 3
    val = int.from_bytes(buf[byte_pos : byte_pos + need], "big")
    shift = need * 8 - bit_off - width
    return (val >> shift) & ((1 << width) - 1)


class _BitWriterBE:
    """MSB-first bit yazıcı (1-bayt hizalı tablo üretir)."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._acc = 0
        self._nbits = 0

    def write(self, val: int, width: int) -> None:
        if width == 0:
            return
        self._acc = (self._acc << width) | (val & ((1 << width) - 1))
        self._nbits += width
        while self._nbits >= 8:
            self._nbits -= 8
            self._buf.append((self._acc >> self._nbits) & 0xFF)
            self._acc &= (1 << self._nbits) - 1

    def finish(self) -> bytes:
        if self._nbits > 0:
            self._buf.append((self._acc << (8 - self._nbits)) & 0xFF)
            self._acc = 0
            self._nbits = 0
        return bytes(self._buf)


def _bits_needed(max_val: int) -> int:
    return max(1, max_val.bit_length())


@dataclass(frozen=True)
class CpkEntry:
    name: str
    hash64: int
    voff: int
    size: int
    comp: int
    idx: int


class _BytesStorage:
    """Bellekteki baytları Storage (size, read) arayüzüyle sarar."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self.size = len(data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]


class D3CpkArchive:
    """Blizzard Diablo III CPK v7 rastgele erişimli okuyucu."""

    def __init__(self, storage: Any, path: str = "") -> None:
        self._storage = storage
        self.path = path
        self.size: int = storage.size
        if self.size < HEADER_SIZE:
            raise FormatError(f"CPK dosyası çok kısa: {path}")
        hdr = storage.read(0, HEADER_SIZE)
        (
            self.magic,
            self.ver,
            self.total_sz,
            self.flags,
            self.n,
            self.n2,
            self.f6,
            b0,
            b1,
            b2,
            b3,
            b4,
            b5,
            self.seed,
            self.blk_sz,
            self.idx_gran,
        ) = struct.unpack_from("<IIQIIIIIIIIIIIII", hdr, 0)
        if self.magic != CPK_MAGIC or self.ver not in (6, 7):
            raise FormatError(f"Geçersiz Blizzard CPK başlığı: {path}")
        self.b = (b0, b1, b2, b3, b4, b5)
        self.data_off = self.f6 if (self.flags & 8) else self.f6 * self.blk_sz
        self.entries: dict[str, CpkEntry] = {}
        self.names: list[str] = []
        self._t1 = b""
        self._t2 = b""
        self._t3 = b""
        self._t4 = b""
        if self.n == 0:
            return

        t1_len = (self.n * (64 + b0 + b1 + b2) + 7) // 8
        t2_len = (self.n2 * b3 + 7) // 8
        n_phys = (self.size - self.data_off + self.idx_gran - 1) // self.idx_gran
        t3_len = (n_phys * b4 + 7) // 8
        n_virt = (self.total_sz + self.idx_gran - 1) // self.idx_gran
        t4_len = (n_virt * b5 + 7) // 8
        meta_end = HEADER_SIZE + t1_len + t2_len + t3_len + t4_len
        meta = storage.read(HEADER_SIZE, self.data_off - HEADER_SIZE)
        self._t1 = meta[:t1_len]
        self._t2 = meta[t1_len : t1_len + t2_len]
        self._t3 = meta[t1_len + t2_len : t1_len + t2_len + t3_len]
        self._t4 = meta[t1_len + t2_len + t3_len : t1_len + t2_len + t3_len + t4_len]
        name_blob = meta[meta_end - HEADER_SIZE :]
        offs = struct.unpack_from(f"<{self.n}I", name_blob, 0)
        base = self.n * 4
        for o in offs:
            p = base + o
            end = name_blob.find(b"\x00", p)
            self.names.append(name_blob[p:end].decode("ascii", "replace"))

        stride = 64 + b0 + b1 + b2
        for i in range(self.n):
            bp = i * stride
            h64 = _read_bits_be(self._t1, bp, 64)
            sz = _read_bits_be(self._t1, bp + 64, b0)
            comp = _read_bits_be(self._t1, bp + 64 + b0, b1)
            idx = _read_bits_be(self._t1, bp + 64 + b0 + b1, b2)
            voff = _read_bits_be(self._t2, idx * b3, b3)
            nm = self.names[idx]
            self.entries[nm] = CpkEntry(name=nm, hash64=h64, voff=voff, size=sz, comp=comp, idx=idx)

    def members(self) -> dict[str, int]:
        return {nm: e.size for nm, e in self.entries.items()}

    def read(self, name: str) -> bytes:
        entry = self.entries.get(name)
        if entry is None:
            raise FormatError(f"CPK içinde üye bulunamadı: {name}")
        if entry.size == 0:
            return b""
        b0, b1, b2, b3, b4, b5 = self.b
        voff = entry.voff
        file_sz = entry.size
        k_blk = _read_bits_be(self._t4, (voff // self.idx_gran) * b5, b5)
        cur_voff = _read_bits_be(self._t3, k_blk * b4, b4)
        phys = self.data_off + k_blk * self.idx_gran
        out = bytearray()
        while cur_voff < voff + file_sz:
            rem_page = self.idx_gran - ((phys - self.data_off) % self.idx_gran)
            if rem_page < 6:
                phys += rem_page
            hdr = self._storage.read(phys, 6)
            if len(hdr) < 6:
                raise FormatError(f"CPK veri akışı beklenmedik biçimde kesildi: {name}")
            usz, raw_csz = struct.unpack("<IH", hdr)
            if usz == 0 and raw_csz == 0:
                phys += self.idx_gran - ((phys - self.data_off) % self.idx_gran)
                continue
            fl = (raw_csz >> 15) & 1
            csz = raw_csz & 0x7FFF
            phys += 6
            if cur_voff + usz <= voff:
                phys += csz
                cur_voff += usz
                continue
            chunk = self._storage.read(phys, csz)
            phys += csz
            if fl != 0:
                raise FormatError(f"CPK üyesi BLZ (flag=1) sıkıştırmalı, açılamadı: {name}")
            dec = zlib.decompressobj().decompress(chunk)
            s = max(0, voff - cur_voff)
            e = min(len(dec), voff + file_sz - cur_voff)
            out.extend(dec[s:e])
            cur_voff += usz
        return bytes(out)

    def read_t3_list(self) -> list[int]:
        b4 = self.b[4]
        n_phys = (self.size - self.data_off + self.idx_gran - 1) // self.idx_gran
        return [_read_bits_be(self._t3, k * b4, b4) for k in range(n_phys)]


def open_cpk_bytes(data: bytes, path: str = "") -> D3CpkArchive:
    return D3CpkArchive(_BytesStorage(data), path=path)


def _compress_to_pages(
    items: list[tuple[int, str, bytes]],
    start_voff: int,
    idx_gran: int = DEFAULT_IDX_GRAN,
) -> tuple[bytes, list[int], list[int], int]:
    """Verilen dosyaları 16 KB sayfa sınırına uygun ZLIB kayıtları olarak sıkıştırır.

    Döner: (data_bytes, item_voffs, page_start_voffs, end_voff)
    """
    data = bytearray()
    page_voffs: list[int] = []
    item_voffs: list[int] = []
    cur_voff = start_voff

    def ensure_page_start() -> None:
        if len(data) % idx_gran == 0:
            page_voffs.append(cur_voff)

    for _h64, _nm, payload in items:
        item_voffs.append(cur_voff)
        pos = 0
        total = len(payload)
        if total == 0:
            continue
        while pos < total:
            rem_page = idx_gran - (len(data) % idx_gran)
            if rem_page < 64:
                data.extend(b"\x00" * rem_page)
                rem_page = idx_gran
            ensure_page_start()
            max_csz = rem_page - 6
            # Bir parçada en fazla 32 KB ham veri sıkıştır (csz <= max_csz garanti)
            take = min(total - pos, 32768)
            while True:
                piece = payload[pos : pos + take]
                comp = zlib.compress(piece, level=6)
                if len(comp) <= max_csz and len(comp) <= 0x7FFF:
                    break
                if take <= 256:
                    # Sayfada yer kalmadıysa sonraki 16 KB sayfaya geç
                    data.extend(b"\x00" * rem_page)
                    ensure_page_start()
                    max_csz = idx_gran - 6
                    take = min(total - pos, 16384)
                    continue
                take = max(256, take // 2)
            data.extend(struct.pack("<IH", len(piece), len(comp)))
            data.extend(comp)
            pos += len(piece)
            cur_voff += len(piece)

    return bytes(data), item_voffs, page_voffs, cur_voff


def _assemble_cpk(
    entries: list[tuple[int, str, int, int, int]],  # (hash64, name, voff, size, comp)
    data_blob: bytes,
    page_voffs: list[int],
    total_uncomp_sz: int,
    seed: int = 0x9B9E69FB,
    patch_mode: bool = True,
    blk_sz: int = DEFAULT_BLK_SIZE,
    idx_gran: int = DEFAULT_IDX_GRAN,
) -> bytes:
    """Blizzard CPK v7 dosyasını (başlık + t1/t2/t3/t4 + isimler + veri) kurar."""
    n = len(entries)
    flags = 0x0A if patch_mode else 0x02

    # Fiziksel sayfa sayısı ve sanal blok sayısı
    n_phys = max(1, (len(data_blob) + idx_gran - 1) // idx_gran)
    while len(page_voffs) < n_phys:
        page_voffs.append(total_uncomp_sz)
    n_virt = max(1, (total_uncomp_sz + idx_gran - 1) // idx_gran)

    # t4: her sanal 16 KB dilimi için ilgili fiziksel sayfa indeksi
    t4_vals: list[int] = []
    pk = 0
    for vk in range(n_virt):
        v_start = vk * idx_gran
        while pk + 1 < n_phys and page_voffs[pk + 1] <= v_start:
            pk += 1
        t4_vals.append(pk)

    max_sz = max((sz for _, _, _, sz, _ in entries), default=1)
    max_voff = max(
        max((voff for _, _, voff, _, _ in entries), default=0),
        max(page_voffs, default=0),
        total_uncomp_sz,
    )
    b0 = _bits_needed(max_sz)
    b1 = 1
    b2 = _bits_needed(max(1, n - 1))
    b3 = _bits_needed(max(1, max_voff))
    b4 = _bits_needed(max(1, max_voff))
    b5 = _bits_needed(max(1, n_phys - 1))

    # t1: 64-bit hash'e göre artan sırada!
    indexed = [(h64, sz, comp, idx) for idx, (h64, _nm, _voff, sz, comp) in enumerate(entries)]
    indexed.sort(key=lambda x: x[0])

    bw1 = _BitWriterBE()
    for h64, sz, comp, idx in indexed:
        bw1.write(h64, 64)
        bw1.write(sz, b0)
        bw1.write(comp, b1)
        bw1.write(idx, b2)
    t1 = bw1.finish()

    bw2 = _BitWriterBE()
    for _h64, _nm, voff, _sz, _comp in entries:
        bw2.write(voff, b3)
    t2 = bw2.finish()

    bw3 = _BitWriterBE()
    for pv in page_voffs[:n_phys]:
        bw3.write(pv, b4)
    t3 = bw3.finish()

    bw4 = _BitWriterBE()
    for k in t4_vals:
        bw4.write(k, b5)
    t4 = bw4.finish()

    # İsim tablosu
    name_offs: list[int] = []
    name_pool = bytearray()
    for _h64, nm, _voff, _sz, _comp in entries:
        name_offs.append(len(name_pool))
        name_pool.extend(nm.encode("ascii") + b"\x00")
    name_table = struct.pack(f"<{n}I", *name_offs) + bytes(name_pool)

    meta = t1 + t2 + t3 + t4 + name_table
    if patch_mode:
        # 1 bayt sıfır dolgusu (orijinal Patch2_7_7 düzeniyle uyumlu)
        data_off = HEADER_SIZE + len(meta)
        pad = (-data_off) & 3
        meta += b"\x00" * pad
        data_off = HEADER_SIZE + len(meta)
        f6 = data_off
    else:
        raw_end = HEADER_SIZE + len(meta)
        f6 = (raw_end + blk_sz - 1) // blk_sz
        data_off = f6 * blk_sz
        meta += b"\x00" * (data_off - raw_end)

    hdr = struct.pack(
        "<IIQIIIIIIIIIIIIII",
        CPK_MAGIC,
        CPK_VERSION,
        total_uncomp_sz,
        flags,
        n,
        n,
        f6,
        b0,
        b1,
        b2,
        b3,
        b4,
        b5,
        seed,
        blk_sz,
        idx_gran,
        0,
    )
    return hdr + meta + data_blob


def build_cpk(
    files: list[tuple[int, str, bytes]],
    seed: int = 0x9B9E69FB,
    patch_mode: bool = True,
) -> bytes:
    """Sıfırdan geçerli bir Blizzard CPK v7 arşivi oluşturur."""
    data_blob, voffs, page_voffs, total_sz = _compress_to_pages(files, start_voff=0)
    entries = [(h64, nm, voff, len(payload), 1) for (h64, nm, payload), voff in zip(files, voffs, strict=True)]
    return _assemble_cpk(entries, data_blob, page_voffs, total_sz, seed=seed, patch_mode=patch_mode)


def patch_cpk_bytes(
    base_cpk_bytes: bytes,
    replacements: Mapping[str, tuple[int, bytes]],
    additions: Mapping[str, tuple[int, bytes]],
) -> bytes:
    """Mevcut bir CPK'nın orijinal ham veri sayfalarını koruyarak üye günceller/ekler.

    Orijinaldeki BLZ (flag=1) blokları hiç açılmadan bayt-bayt korunur; yeni ve
    değiştirilen üyeler yeni 16 KB sayfalara ZLIB (flag=0) olarak eklenir.
    """
    arc = open_cpk_bytes(base_cpk_bytes)
    idx_gran = arc.idx_gran
    orig_data = base_cpk_bytes[arc.data_off :]
    orig_page_voffs = arc.read_t3_list()

    # Son fiziksel sayfayı 16 KB sınırına tamamla ki yeni sayfalar temiz başlasın
    pad_len = (-len(orig_data)) % idx_gran
    padded_orig_data = orig_data + (b"\x00" * pad_len)

    # Eklenecek / değiştirilecek tüm öğeler
    new_items: list[tuple[int, str, bytes]] = []
    for nm, (h64, payload) in replacements.items():
        new_items.append((h64, nm, payload))
    for nm, (h64, payload) in additions.items():
        if nm not in replacements:
            new_items.append((h64, nm, payload))

    new_data, new_voffs, new_page_voffs, end_voff = _compress_to_pages(
        new_items, start_voff=arc.total_sz, idx_gran=idx_gran
    )
    new_map = {nm: (h64, voff, len(payload)) for (h64, nm, payload), voff in zip(new_items, new_voffs, strict=True)}

    # Giriş listesini kur: orijinal üyeler (değişmişse yeni voff/size) + eklenenler
    entries: list[tuple[int, str, int, int, int]] = []
    seen: set[str] = set()
    for nm in arc.names:
        seen.add(nm)
        old = arc.entries[nm]
        if nm in new_map:
            h64, voff, sz = new_map[nm]
            entries.append((h64, nm, voff, sz, 1))
        else:
            entries.append((old.hash64, nm, old.voff, old.size, old.comp))
    for h64, nm, payload in new_items:
        if nm not in seen:
            _h, voff, sz = new_map[nm]
            entries.append((h64, nm, voff, sz, 1))

    combined_data = padded_orig_data + new_data
    combined_pages = orig_page_voffs + new_page_voffs
    return _assemble_cpk(
        entries,
        combined_data,
        combined_pages,
        end_voff,
        seed=arc.seed,
        patch_mode=bool(arc.flags & 8),
        blk_sz=arc.blk_sz,
        idx_gran=idx_gran,
    )


class BlizzardCpkFormat:
    """NXTR ArchiveFormat uygulaması: Blizzard Diablo III CPK v7."""

    name = "d3cpk"
    label = "Diablo III Blizzard CPK v7 (.cpk)"
    suffixes = (".cpk",)

    def detect(self, path: str, head: bytes) -> bool:
        return path.lower().endswith(".cpk") and len(head) >= 8 and head[:4] == CPK_MAGIC_BYTES

    def open(self, game: Any, path: str) -> D3CpkArchive:
        return D3CpkArchive(game.open(path), path=path)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: Any) -> dict[str, bytes]:
        """Değişen tüm CPK üyelerini tek bir küçük yama CPK'sına (Patch2_7_7.cpk) toplar.

        Böylece 79 MB CoreCommon.cpk, 399 MB Patch2_7_6.cpk ve 866 MB ClientCommon.cpk
        dosyalarını moda kopyalamak yerine yalnızca ~15–25 MB tek yama CPK'sı üretilir.
        """
        if not changes:
            return {}

        # Tüm değişikliklerin kaynak CPK'lardaki orijinal 64-bit hash'lerini topla
        replacements: dict[str, tuple[int, bytes]] = {}
        additions: dict[str, tuple[int, bytes]] = {}

        target_path = PATCH_TARGET_CPK if PATCH_TARGET_CPK in game.files else next(iter(changes.keys()))
        target_bytes = game.open(target_path).read_all()
        target_arc = open_cpk_bytes(target_bytes, path=target_path)

        opened_cache: dict[str, D3CpkArchive] = {target_path: target_arc}
        for src_cpk, member_map in changes.items():
            src_arc = opened_cache.get(src_cpk)
            if src_arc is None:
                src_arc = D3CpkArchive(game.open(src_cpk), path=src_cpk)
                opened_cache[src_cpk] = src_arc
            for member_name, new_bytes in member_map.items():
                entry = src_arc.entries.get(member_name) or target_arc.entries.get(member_name)
                if entry is None:
                    raise FormatError(f"Üye için orijinal hash64 bulunamadı: {src_cpk}>{member_name}")
                if member_name in target_arc.entries:
                    replacements[member_name] = (entry.hash64, new_bytes)
                else:
                    additions[member_name] = (entry.hash64, new_bytes)

        patched_cpk = patch_cpk_bytes(target_bytes, replacements=replacements, additions=additions)
        return {target_path: patched_cpk}
