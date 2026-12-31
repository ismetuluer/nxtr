"""`data/cpk_list.cfg.bin` (Level-5 T2B) sıkıştırılmamış dosya boyutu güncelleyici.

Oyun her sanal dosyanın sıkıştırılmamış boyutunu (`extract_size`) `data/cpk_list.cfg.bin`
içindeki `CPK_ITEM` kayıtlarında (`vals[4]`, `<I`) tutar. Metin CPK'sı yeniden kurulduğunda
değişen her üyenin 4 baytlık boyut alanı dosya yapısı bozulmadan yerinde güncellenir.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import FormatError

_CPK_ITEM_CRC = 0x36F346D3
_EMPTY = 0xFFFFFFFF


def _parse_item_param_starts(data: bytes) -> dict[str, int]:
    """`cpk_list.cfg.bin` içindeki her `CPK_ITEM` için ``sanal_yol -> param_start ofseti`` haritası."""
    if len(data) < 32 or b"\x01t2b\xfe" not in data[-32:]:
        raise FormatError("data/cpk_list.cfg.bin geçerli T2B biçiminde değil.", "Oyun dosyalarını doğrulayın.")
    n_ent, str_off, str_len, _str_cnt = struct.unpack_from("<4I", data, 0)
    if str_off < 16 or str_off + str_len > len(data):
        raise FormatError("data/cpk_list.cfg.bin başlık ofsetleri geçersiz.", "Oyun dosyalarını doğrulayın.")
    pool_end = str_off + str_len

    def read_str(off: int) -> str:
        if off == _EMPTY:
            return ""
        start = str_off + off
        end = data.find(b"\x00", start, pool_end)
        if end < 0:
            raise FormatError("data/cpk_list.cfg.bin içinde sonlanmamış dizge.", "Dosya bozuk olabilir.")
        return data[start:end].decode("utf-8", errors="replace")

    pos = 16
    starts: dict[str, int] = {}
    for _ in range(n_ent):
        if pos + 5 > str_off:
            raise FormatError("data/cpk_list.cfg.bin düğüm tablosu erken bitti.", "Dosya bozuk olabilir.")
        crc, pcount = struct.unpack_from("<IB", data, pos)
        pos += 5
        n_tb = (pcount + 3) // 4
        pad = (4 - ((1 + n_tb) % 4)) % 4
        tb = data[pos : pos + n_tb]
        pos += n_tb + pad
        param_start = pos
        pos += pcount * 4
        if pos > str_off:
            raise FormatError("data/cpk_list.cfg.bin parametreleri havuza taşıyor.", "Dosya bozuk olabilir.")
        if crc == _CPK_ITEM_CRC and pcount == 5:
            # Beklenen türler: (0, 0, 0, 0, 1) -> dir, file, pack_dir, pack_name, extract_size
            t4 = (tb[1] & 3) if n_tb > 1 else 0
            if t4 == 1:
                dir_off, file_off = struct.unpack_from("<2I", data, param_start)
                vpath = read_str(dir_off) + read_str(file_off)
                starts[vpath] = param_start
    return starts


def parse_size_offsets(data: bytes) -> dict[str, int]:
    """`cpk_list.cfg.bin` içindeki her `CPK_ITEM` için ``sanal_yol -> vals[4] ofseti`` haritası."""
    return {vpath: param_start + 4 * 4 for vpath, param_start in _parse_item_param_starts(data).items()}


def parse_pack_map(data: bytes) -> dict[str, str]:
    """`cpk_list.cfg.bin` içindeki her `CPK_ITEM` için ``sanal_yol -> cpk_yolu`` haritası."""
    if len(data) < 32 or b"\x01t2b\xfe" not in data[-32:]:
        raise FormatError("data/cpk_list.cfg.bin geçerli T2B biçiminde değil.", "Oyun dosyalarını doğrulayın.")
    n_ent, str_off, str_len, _str_cnt = struct.unpack_from("<4I", data, 0)
    if str_off < 16 or str_off + str_len > len(data):
        raise FormatError("data/cpk_list.cfg.bin başlık ofsetleri geçersiz.", "Oyun dosyalarını doğrulayın.")
    pool_end = str_off + str_len

    def read_str(off: int) -> str:
        if off == _EMPTY:
            return ""
        start = str_off + off
        end = data.find(b"\x00", start, pool_end)
        if end < 0:
            raise FormatError("data/cpk_list.cfg.bin içinde sonlanmamış dizge.", "Dosya bozuk olabilir.")
        return data[start:end].decode("utf-8", errors="replace")

    pos = 16
    packs: dict[str, str] = {}
    for _ in range(n_ent):
        if pos + 5 > str_off:
            raise FormatError("data/cpk_list.cfg.bin düğüm tablosu erken bitti.", "Dosya bozuk olabilir.")
        crc, pcount = struct.unpack_from("<IB", data, pos)
        pos += 5
        n_tb = (pcount + 3) // 4
        pad = (4 - ((1 + n_tb) % 4)) % 4
        pos += n_tb + pad
        param_start = pos
        pos += pcount * 4
        if pos > str_off:
            raise FormatError("data/cpk_list.cfg.bin parametreleri havuza taşıyor.", "Dosya bozuk olabilir.")
        if crc == _CPK_ITEM_CRC and pcount == 5:
            dir_off, file_off, pdir_off, pname_off = struct.unpack_from("<4I", data, param_start)
            pack = read_str(pdir_off) + read_str(pname_off)
            if pack:
                packs[read_str(dir_off) + read_str(file_off)] = pack
    return packs


def patch_entries(
    data: bytes,
    *,
    sizes: Mapping[str, int] | None = None,
    redirects: Mapping[str, tuple[str, int]] | None = None,
) -> bytes:
    """`cpk_list.cfg.bin` içinde boyut (`vals[4]`) ve/veya paket adı (`vals[3]`) alanlarını günceller.

    ``redirects``: ``sanal_yol -> (yeni_paket_adi, yeni_extract_size)``. Yeni paket adları T2B dizge
    havuzunun sonuna eklenir, başlıkta ``str_len``/``str_cnt`` ile 16 baytlık ``0xFF`` hizalama güncellenir
    ve dosya sonundaki anahtar tablosu/altbilgi aynen korunur.
    """
    if not sizes and not redirects:
        return data
    starts = _parse_item_param_starts(data)
    wanted_paths = list(sizes or ()) + list(redirects or ())
    missing = [path for path in wanted_paths if path not in starts]
    if missing:
        raise FormatError(
            f"data/cpk_list.cfg.bin içinde şu dosyalar bulunamadı: {', '.join(missing[:3])}",
            "Oyun güncelleme sürümü ile metin arşivi uyuşmuyor olabilir.",
        )

    if redirects:
        _n_ent, str_off, str_len, str_cnt = struct.unpack_from("<4I", data, 0)
        old_pool_end = str_off + str_len
        old_pad = (16 - (old_pool_end % 16)) % 16
        tail = data[old_pool_end + old_pad :]

        extra_pool = bytearray()
        name_offsets: dict[str, int] = {}
        added_cnt = 0
        for pack_name, _new_sz in redirects.values():
            if pack_name not in name_offsets:
                name_offsets[pack_name] = str_len + len(extra_pool)
                extra_pool.extend(pack_name.encode("utf-8") + b"\x00")
                added_cnt += 1

        new_str_len = str_len + len(extra_pool)
        new_str_cnt = str_cnt + added_cnt
        new_pool_end = str_off + new_str_len
        new_pad = (16 - (new_pool_end % 16)) % 16

        out = bytearray(data[:old_pool_end])
        out.extend(extra_pool)
        out.extend(b"\xff" * new_pad)
        out.extend(tail)
        struct.pack_into("<2I", out, 8, new_str_len, new_str_cnt)

        for path, (pack_name, new_size) in redirects.items():
            if new_size < 0 or new_size > 0xFFFFFFFF:
                raise FormatError(f"'{path}' için geçersiz boyut: {new_size}")
            pstart = starts[path]
            struct.pack_into("<I", out, pstart + 3 * 4, name_offsets[pack_name])
            struct.pack_into("<I", out, pstart + 4 * 4, new_size)
    else:
        out = bytearray(data)

    for path, new_size in (sizes or {}).items():
        if new_size < 0 or new_size > 0xFFFFFFFF:
            raise FormatError(f"'{path}' için geçersiz boyut: {new_size}")
        struct.pack_into("<I", out, starts[path] + 4 * 4, new_size)
    return bytes(out)


def patch_sizes(data: bytes, sizes: Mapping[str, int]) -> bytes:
    """`sizes`: ``sanal_yol -> yeni sıkıştırılmamış boyut`` değerlerini yerinde yazar."""
    return patch_entries(data, sizes=sizes)
