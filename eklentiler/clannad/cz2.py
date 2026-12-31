"""LucaSystem CZ2 görüntü biçimi (8-bit paletli, 15/18-bit bayraklı LSB-first LZW)."""

from __future__ import annotations

import struct
from collections.abc import Callable

from nxceviri.core.formats.base import FormatError

CZ2_MAGIC = b"CZ2\x00"
_MAX_DICT = 0x3FFFF  # 18-bit kod üst sınırı (262143)
_SAFE_BLOCK_CODES = 260_000  # Oyun 0x40000'lük sözlükte taşmaması için güvenli blok sınırı


def lzw_decompress(data: bytes) -> bytes:
    """LucaSystem CZ2 15/18-bit bayraklı LZW bloğunu açar.

    Bit akışı (LSB-first):
    - 1 bit bayrak = 0 → sonraki 15 bit kod (0..32767)
    - 1 bit bayrak = 1 → sonraki 18 bit kod (32768..262143)
    Sözlük 0..255 literal + 256 boş/rezerve, ilk yeni girdi 257'den başlar.
    """
    n = len(data)
    pos = 0
    buf = 0
    nbits = 0

    prev_arr: list[int] = [-1] * 257
    byte_arr: list[int] = [*list(range(256)), 0]
    out = bytearray()
    prev_code = -1
    first_byte = 0

    while True:
        while nbits < 24 and pos < n:
            buf |= data[pos] << nbits
            nbits += 8
            pos += 1
        if nbits < 16:
            break
        if (buf & 1) == 0:
            code = (buf >> 1) & 0x7FFF
            buf >>= 16
            nbits -= 16
        else:
            if nbits < 19:
                break
            code = (buf >> 1) & 0x3FFFF
            buf >>= 19
            nbits -= 19

        if prev_code == -1:
            if code > 255:
                raise FormatError(f"CZ2 LZW ilk kodu geçersiz: {code}")
            out.append(code)
            prev_code = code
            first_byte = code
            continue

        tlen = len(byte_arr)
        stack = bytearray()
        if code < tlen:
            c = code
            while c >= 256:
                stack.append(byte_arr[c])
                c = prev_arr[c]
            stack.append(c)
            first_byte = c
        elif code == tlen:
            stack.append(first_byte)
            c = prev_code
            while c >= 256:
                stack.append(byte_arr[c])
                c = prev_arr[c]
            stack.append(c)
            first_byte = c
        else:
            raise FormatError(f"CZ2 LZW geçersiz kod: {code} >= {tlen}")

        stack.reverse()
        out.extend(stack)
        if tlen <= _MAX_DICT:
            prev_arr.append(prev_code)
            byte_arr.append(first_byte)
        prev_code = code

    return bytes(out)


def lzw_compress(data: bytes) -> bytes:
    """Veriyi LucaSystem CZ2 15/18-bit bayraklı LZW biçiminde sıkıştırır."""
    if not data:
        return b""

    out = bytearray()
    buf = 0
    nbits = 0

    def emit(code: int) -> None:
        nonlocal buf, nbits
        if code < 0x8000:
            buf |= (code << 1) << nbits
            nbits += 16
        else:
            buf |= ((code << 1) | 1) << nbits
            nbits += 19
        while nbits >= 8:
            out.append(buf & 0xFF)
            buf >>= 8
            nbits -= 8

    # (prev_code << 8) | next_byte -> dict_code
    table: dict[int, int] = {}
    next_code = 257

    prev_code = data[0]
    for b in data[1:]:
        pair = (prev_code << 8) | b
        hit = table.get(pair)
        if hit is not None:
            prev_code = hit
        else:
            emit(prev_code)
            if next_code <= _MAX_DICT:
                table[pair] = next_code
                next_code += 1
            prev_code = b
    emit(prev_code)
    if nbits > 0:
        out.append(buf & 0xFF)
    return bytes(out)


def _default_alpha_palette() -> bytes:
    """CLANNAD font atlaslarının standart 8-bit beyaz+alfa paleti."""
    return b"".join(bytes((255, 255, 255, a)) for a in range(256))


def lzw_compress_blocks(data: bytes, *, max_codes: int = _SAFE_BLOCK_CODES) -> list[tuple[bytes, int]]:
    """Veriyi her blokta en fazla `max_codes` kod olacak şekilde CZ2 LZW bloklarına sıkıştırır.

    Oyun motorunun 18-bit LZW açıcısı blok başına 0x40000 elemanlık sabit sözlük kullanır;
    sözlük dolmadan bloğu kapatıp yeni blok açmak bellek taşmasını önler.
    """
    if not data:
        return []

    blocks: list[tuple[bytes, int]] = []
    pos = 0
    n = len(data)
    while pos < n:
        block_start = pos
        out = bytearray()
        buf = 0
        nbits = 0
        emitted = 0

        def emit(code: int, target: bytearray = out) -> None:
            nonlocal buf, nbits, emitted
            if code < 0x8000:
                buf |= (code << 1) << nbits
                nbits += 16
            else:
                buf |= ((code << 1) | 1) << nbits
                nbits += 19
            emitted += 1
            while nbits >= 8:
                target.append(buf & 0xFF)
                buf >>= 8
                nbits -= 8

        table: dict[int, int] = {}
        next_code = 257
        prev_code = data[pos]
        pos += 1

        while pos < n:
            b = data[pos]
            pair = (prev_code << 8) | b
            hit = table.get(pair)
            if hit is not None:
                prev_code = hit
                pos += 1
            else:
                emit(prev_code)
                if emitted >= max_codes:
                    # Bu blok doldu; `b` yeni bloğun ilk baytı olarak kalır
                    prev_code = -1
                    break
                if next_code <= _MAX_DICT:
                    table[pair] = next_code
                    next_code += 1
                prev_code = b
                pos += 1

        if prev_code != -1:
            emit(prev_code)
        if nbits > 0:
            out.append(buf & 0xFF)
        blocks.append((bytes(out), pos - block_start))
    return blocks


def build_cz2(width: int, height: int, pixels: bytes) -> bytes:
    """8-bit paletli piksellerden geçerli bir CZ2 dosyası kurar."""
    if len(pixels) != width * height:
        raise FormatError("CZ2 piksel boyutu genişlik x yükseklik ile uyuşmuyor.")
    header = struct.pack("<4sIHHHHH", CZ2_MAGIC, 18, width, height, 8, 3, 0)
    palette = _default_alpha_palette()

    blocks = lzw_compress_blocks(pixels)

    table = bytearray(struct.pack("<I", len(blocks)))
    for comp, rsz in blocks:
        table.extend(struct.pack("<2I", len(comp), rsz))
    return header + palette + bytes(table) + b"".join(comp for comp, _ in blocks)


def decode_cz2(data: bytes) -> tuple[int, int, bytes]:
    """8-bit CZ2 dosyasını (width, height, pixels) olarak açar."""
    if len(data) < 18 or not data.startswith(CZ2_MAGIC):
        raise FormatError("Geçersiz CZ2 başlığı.")
    hdr_len, width, height, bpp = struct.unpack_from("<IHHH", data, 4)
    if bpp != 8:
        raise FormatError(f"Desteklenmeyen CZ2 bit derinliği: {bpp}")
    pos = hdr_len + 1024
    block_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    specs = [struct.unpack_from("<2I", data, pos + i * 8) for i in range(block_count)]
    pos += block_count * 8

    out = bytearray()
    for csz, rsz in specs:
        dec = lzw_decompress(data[pos : pos + csz])
        if len(dec) != rsz:
            raise FormatError(f"CZ2 blok boyutu uyuşmadı: {len(dec)} != {rsz}")
        out.extend(dec)
        pos += csz
    return width, height, bytes(out)


def patch_cz2_block0(data: bytes, patch_fn: Callable[[bytearray, int, int], None]) -> bytes:
    """Yalnızca CZ2'nin ilk bloğunu (Block 0) açar, `patch_fn` ile değiştirir ve yeniden sıkıştırır.

    Diğer bloklar (Block 1..N) bayt bayt kopyalanır; bu sayede 56 font atlası saniyeler içinde yamalanır.
    """
    if len(data) < 18 or not data.startswith(CZ2_MAGIC):
        raise FormatError("Geçersiz CZ2 başlığı.")
    hdr_len, width, height, bpp = struct.unpack_from("<IHHH", data, 4)
    if bpp != 8:
        raise FormatError(f"Desteklenmeyen CZ2 bit derinliği: {bpp}")
    table_off = hdr_len + 1024
    block_count = struct.unpack_from("<I", data, table_off)[0]
    if block_count < 1:
        raise FormatError("CZ2 dosyasında sıkıştırılmış blok yok.")
    specs = [struct.unpack_from("<2I", data, table_off + 4 + i * 8) for i in range(block_count)]
    blocks_off = table_off + 4 + block_count * 8

    csz0, rsz0 = specs[0]
    b0_pixels = bytearray(lzw_decompress(data[blocks_off : blocks_off + csz0]))
    if len(b0_pixels) != rsz0:
        raise FormatError(f"CZ2 Block 0 boyutu uyuşmadı: {len(b0_pixels)} != {rsz0}")

    patch_fn(b0_pixels, width, height)
    new_b0_blocks = lzw_compress_blocks(bytes(b0_pixels))

    total_blocks = len(new_b0_blocks) + (block_count - 1)
    new_table = bytearray(struct.pack("<I", total_blocks))
    for comp, rsz in new_b0_blocks:
        new_table.extend(struct.pack("<2I", len(comp), rsz))
    for csz, rsz in specs[1:]:
        new_table.extend(struct.pack("<2I", csz, rsz))

    rest_blocks = data[blocks_off + csz0 :]
    return data[:table_off] + bytes(new_table) + b"".join(comp for comp, _ in new_b0_blocks) + rest_blocks
