"""Saf Python Oodle Kraken (0x06) sıkıştırma açıcısı.

MIT lisanslı oozextract algoritmasına dayanan temiz-oda Python uygulaması.
Yalnızca Kraken (decoder_type == 6) ile sıkıştırmasız / memset / bütün-eşleşme
bloklarını açar; Unreal Engine .pak ve IoStore .ucas bloklarını harici DLL olmadan
okumak için kullanılır.
"""

from __future__ import annotations

import struct

LARGE_BLOCK = 0x40000
_SUB_BLOCK = 0x20000
_MASK32 = 0xFFFFFFFF

_BASE_PREFIX = (0x0, 0x0, 0x2, 0x6, 0xE, 0x1E, 0x3E, 0x7E, 0xFE, 0x1FE, 0x2FE, 0x3FE)
_BITMASKS = tuple((1 << (i + 1)) - 1 for i in range(32))

# 11-bit ters çevirme tablosu (Huffman LUT oluşturma için)
_BITREV11 = tuple(int(f"{i:011b}"[::-1], 2) for i in range(2048))

# Golomb-Rice uzunluk çözümleme tabloları (8 bit → değerler + uzunluk)
_RICE_BITS2VALUE = (
    0x80000000, 0x00000007, 0x10000006, 0x00000006, 0x20000005, 0x00000105, 0x10000005, 0x00000005,
    0x30000004, 0x00000204, 0x10000104, 0x00000104, 0x20000004, 0x00010004, 0x10000004, 0x00000004,
    0x40000003, 0x00000303, 0x10000203, 0x00000203, 0x20000103, 0x00010103, 0x10000103, 0x00000103,
    0x30000003, 0x00020003, 0x10010003, 0x00010003, 0x20000003, 0x01000003, 0x10000003, 0x00000003,
    0x50000002, 0x00000402, 0x10000302, 0x00000302, 0x20000202, 0x00010202, 0x10000202, 0x00000202,
    0x30000102, 0x00020102, 0x10010102, 0x00010102, 0x20000102, 0x01000102, 0x10000102, 0x00000102,
    0x40000002, 0x00030002, 0x10020002, 0x00020002, 0x20010002, 0x01010002, 0x10010002, 0x00010002,
    0x30000002, 0x02000002, 0x11000002, 0x01000002, 0x20000002, 0x00000012, 0x10000002, 0x00000002,
    0x60000001, 0x00000501, 0x10000401, 0x00000401, 0x20000301, 0x00010301, 0x10000301, 0x00000301,
    0x30000201, 0x00020201, 0x10010201, 0x00010201, 0x20000201, 0x01000201, 0x10000201, 0x00000201,
    0x40000101, 0x00030101, 0x10020101, 0x00020101, 0x20010101, 0x01010101, 0x10010101, 0x00010101,
    0x30000101, 0x02000101, 0x11000101, 0x01000101, 0x20000101, 0x00000111, 0x10000101, 0x00000101,
    0x50000001, 0x00040001, 0x10030001, 0x00030001, 0x20020001, 0x01020001, 0x10020001, 0x00020001,
    0x30010001, 0x02010001, 0x11010001, 0x01010001, 0x20010001, 0x00010011, 0x10010001, 0x00010001,
    0x40000001, 0x03000001, 0x12000001, 0x02000001, 0x21000001, 0x01000011, 0x11000001, 0x01000001,
    0x30000001, 0x00000021, 0x10000011, 0x00000011, 0x20000001, 0x00001001, 0x10000001, 0x00000001,
    0x70000000, 0x00000600, 0x10000500, 0x00000500, 0x20000400, 0x00010400, 0x10000400, 0x00000400,
    0x30000300, 0x00020300, 0x10010300, 0x00010300, 0x20000300, 0x01000300, 0x10000300, 0x00000300,
    0x40000200, 0x00030200, 0x10020200, 0x00020200, 0x20010200, 0x01010200, 0x10010200, 0x00010200,
    0x30000200, 0x02000200, 0x11000200, 0x01000200, 0x20000200, 0x00000210, 0x10000200, 0x00000200,
    0x50000100, 0x00040100, 0x10030100, 0x00030100, 0x20020100, 0x01020100, 0x10020100, 0x00020100,
    0x30010100, 0x02010100, 0x11010100, 0x01010100, 0x20010100, 0x00010110, 0x10010100, 0x00010100,
    0x40000100, 0x03000100, 0x12000100, 0x02000100, 0x21000100, 0x01000110, 0x11000100, 0x01000100,
    0x30000100, 0x00000120, 0x10000110, 0x00000110, 0x20000100, 0x00001100, 0x10000100, 0x00000100,
    0x60000000, 0x00050000, 0x10040000, 0x00040000, 0x20030000, 0x01030000, 0x10030000, 0x00030000,
    0x30020000, 0x02020000, 0x11020000, 0x01020000, 0x20020000, 0x00020010, 0x10020000, 0x00020000,
    0x40010000, 0x03010000, 0x12010000, 0x02010000, 0x21010000, 0x01010010, 0x11010000, 0x01010000,
    0x30010000, 0x00010020, 0x10010010, 0x00010010, 0x20010000, 0x00011000, 0x10010000, 0x00010000,
    0x50000000, 0x04000000, 0x13000000, 0x03000000, 0x22000000, 0x02000010, 0x12000000, 0x02000000,
    0x31000000, 0x01000020, 0x11000010, 0x01000010, 0x21000000, 0x01001000, 0x11000000, 0x01000000,
    0x40000000, 0x00000030, 0x10000020, 0x00000020, 0x20000010, 0x00001010, 0x10000010, 0x00000010,
    0x30000000, 0x00002000, 0x10001000, 0x00001000, 0x20000000, 0x00100000, 0x10000000, 0x00000000,
)
_RICE_BITS2LEN = tuple(bin(i).count("1") for i in range(256))


class OodleError(ValueError):
    """Oodle sıkıştırma açma hatası."""


def _rol32(v: int, n: int) -> int:
    n &= 31
    return ((v << n) | (v >> (32 - n))) & _MASK32 if n else v & _MASK32


def _clz32(v: int) -> int:
    return 32 - (v & _MASK32).bit_length()


def _ctz32(v: int) -> int:
    return (v & -v).bit_length() - 1 if v else 32


def _u32_le_pad(buf: bytes | bytearray, pos: int) -> int:
    end = len(buf)
    if pos + 4 <= end:
        return int(struct.unpack_from("<I", buf, pos)[0])
    chunk = bytes(buf[pos:end]) + b"\x00" * (pos + 4 - end)
    return int(struct.unpack("<I", chunk)[0])


def _u32_be_pad(buf: bytes | bytearray, pos: int) -> int:
    end = len(buf)
    if pos + 4 <= end:
        return int(struct.unpack_from(">I", buf, pos)[0])
    chunk = bytes(buf[pos:end]) + b"\x00" * (pos + 4 - end)
    return int(struct.unpack(">I", chunk)[0])


class _BitReader:
    __slots__ = ("buf", "p", "p_end", "bits", "bitpos")

    def __init__(self, buf: bytes | bytearray, p: int, p_end: int) -> None:
        self.buf = buf
        self.p = p
        self.p_end = p_end
        self.bits = 0
        self.bitpos = 24

    def refill(self) -> None:
        buf = self.buf
        p = self.p
        p_end = self.p_end
        bits = self.bits
        bitpos = self.bitpos
        while bitpos > 0:
            if p < p_end:
                bits |= buf[p] << bitpos
            bitpos -= 8
            p += 1
        self.p = p
        self.bits = bits & _MASK32
        self.bitpos = bitpos

    def refill_backwards(self) -> None:
        buf = self.buf
        p = self.p
        p_end = self.p_end
        bits = self.bits
        bitpos = self.bitpos
        while bitpos > 0:
            p -= 1
            if p >= p_end:
                bits |= buf[p] << bitpos
            bitpos -= 8
        self.p = p
        self.bits = bits & _MASK32
        self.bitpos = bitpos

    def read_bit(self) -> int:
        self.refill()
        r = self.bits >> 31
        self.bits = (self.bits << 1) & _MASK32
        self.bitpos += 1
        return r

    def read_bit_no_refill(self) -> int:
        r = self.bits >> 31
        self.bits = (self.bits << 1) & _MASK32
        self.bitpos += 1
        return r

    def read_bits_no_refill(self, n: int) -> int:
        r = self.bits >> (32 - n)
        self.bits = (self.bits << n) & _MASK32
        self.bitpos += n
        return r

    def read_bits_no_refill_zero(self, n: int) -> int:
        r = (self.bits >> 1) >> (31 - n)
        self.bits = (self.bits << n) & _MASK32
        self.bitpos += n
        return r

    def read_more_than_24(self, n: int) -> int:
        if n <= 24:
            rv = self.read_bits_no_refill_zero(n)
        else:
            rv = self.read_bits_no_refill(24) << (n - 24)
            self.refill()
            rv += self.read_bits_no_refill(n - 24)
        self.refill()
        return rv

    def read_more_than_24_b(self, n: int) -> int:
        if n <= 24:
            rv = self.read_bits_no_refill_zero(n)
        else:
            rv = self.read_bits_no_refill(24) << (n - 24)
            self.refill_backwards()
            rv += self.read_bits_no_refill(n - 24)
        self.refill_backwards()
        return rv

    def read_distance(self, v: int) -> int:
        if v < 0xF0:
            n = (v >> 4) + 4
            w = _rol32(self.bits | 1, n)
            self.bitpos += n
            m = (2 << n) - 1
            self.bits = w & (~m & _MASK32)
            rv = ((w & m) << 4) + (v & 0xF) - 248
        else:
            n = v - 0xF0 + 4
            w = _rol32(self.bits | 1, n)
            self.bitpos += n
            m = (2 << n) - 1
            self.bits = w & (~m & _MASK32)
            rv = 8322816 + ((w & m) << 12)
            self.refill()
            rv += self.bits >> 20
            self.bitpos += 12
            self.bits = (self.bits << 12) & _MASK32
        self.refill()
        return rv

    def read_distance_b(self, v: int) -> int:
        if v < 0xF0:
            n = (v >> 4) + 4
            w = _rol32(self.bits | 1, n)
            self.bitpos += n
            m = (2 << n) - 1
            self.bits = w & (~m & _MASK32)
            rv = ((w & m) << 4) + (v & 0xF) - 248
        else:
            n = v - 0xF0 + 4
            w = _rol32(self.bits | 1, n)
            self.bitpos += n
            m = (2 << n) - 1
            self.bits = w & (~m & _MASK32)
            rv = 8322816 + ((w & m) << 12)
            self.refill_backwards()
            rv += self.bits >> 20
            self.bitpos += 12
            self.bits = (self.bits << 12) & _MASK32
        self.refill_backwards()
        return rv

    def read_length(self) -> int:
        n = _clz32(self.bits)
        if n > 12:
            raise OodleError("Geçersiz uzunluk kodu.")
        self.bitpos += n
        self.bits = (self.bits << n) & _MASK32
        self.refill()
        n += 7
        self.bitpos += n
        rv = (self.bits >> (32 - n)) - 64
        self.bits = (self.bits << n) & _MASK32
        self.refill()
        return rv

    def read_length_b(self) -> int:
        n = _clz32(self.bits)
        if n > 12:
            raise OodleError("Geçersiz uzunluk kodu (ters).")
        self.bitpos += n
        self.bits = (self.bits << n) & _MASK32
        self.refill_backwards()
        n += 7
        self.bitpos += n
        rv = (self.bits >> (32 - n)) - 64
        self.bits = (self.bits << n) & _MASK32
        self.refill_backwards()
        return rv

    def read_fluff(self, num_symbols: int) -> int:
        if num_symbols == 256:
            return 0
        x = min(257 - num_symbols, num_symbols) * 2
        y = (x - 1).bit_length()
        v = self.bits >> (32 - y)
        z = (1 << y) - x
        if (v >> 1) >= z:
            self.bits = (self.bits << y) & _MASK32
            self.bitpos += y
            return v - z
        self.bits = (self.bits << (y - 1)) & _MASK32
        self.bitpos += y - 1
        return v >> 1


def _decode_golomb_rice_lengths(
    buf: bytes | bytearray,
    p: int,
    p_end: int,
    bitpos: int,
    total: int,
) -> tuple[bytearray, int, int]:
    dst = bytearray(total)
    if p >= p_end:
        raise OodleError("Golomb-Rice akışı erken bitti.")
    count = -bitpos
    v = buf[p] & (255 >> bitpos)
    p += 1
    out_pos = 0
    while True:
        if v == 0:
            count += 8
        else:
            x = _RICE_BITS2VALUE[v]
            lo = (count + (x & 0x0F0F0F0F)) & _MASK32
            rem = total - out_pos
            n1 = 4 if rem > 4 else rem
            dst[out_pos : out_pos + n1] = struct.pack("<I", lo)[:n1]
            if rem > 4:
                hi = (x >> 4) & 0x0F0F0F0F
                n2 = 4 if rem - 4 > 4 else rem - 4
                dst[out_pos + 4 : out_pos + 4 + n2] = struct.pack("<I", hi)[:n2]
            step = _RICE_BITS2LEN[v]
            if rem <= step:
                for _ in range(rem, step):
                    v &= v - 1
                break
            out_pos += step
            count = x >> 28
        if p >= p_end:
            raise OodleError("Golomb-Rice akışı taşma.")
        v = buf[p]
        p += 1
    new_bitpos = 0
    if (v & 1) == 0:
        if v == 0:
            raise OodleError("Golomb-Rice son bayt 0.")
        new_bitpos = 8 - _ctz32(v)
        p -= 1
    return dst, p, new_bitpos


def _decode_golomb_rice_bits(
    buf: bytes | bytearray,
    p: int,
    p_end: int,
    bitpos: int,
    dst: bytearray,
    count: int,
    bitcount: int,
) -> tuple[int, int]:
    if bitcount == 0:
        return p, bitpos
    bits_required = bitpos + bitcount * count
    bytes_required = (bits_required + 7) >> 3
    if bytes_required >= p_end - p:
        raise OodleError("Golomb-Rice bit akışı yetersiz.")
    new_p = p + (bits_required >> 3)
    new_bitpos = bits_required & 7

    mask = (1 << bitcount) - 1
    cur_p = p
    cur_bit = bitpos
    for i in range(count):
        # big-endian bit akışından bitcount bit oku
        word = _u32_be_pad(buf, cur_p)
        val = (word >> (32 - cur_bit - bitcount)) & mask
        dst[i] = ((dst[i] << bitcount) + val) & 0xFF
        cur_bit += bitcount
        cur_p += cur_bit >> 3
        cur_bit &= 7
    return new_p, new_bitpos


def _convert_to_ranges(num_symbols: int, fluff: int, syms: bytearray, br: _BitReader) -> list[tuple[int, int]]:
    sym_idx = 0
    symlen = num_symbols
    if fluff & 1:
        br.refill()
        v = syms[symlen]
        symlen += 1
        if v >= 8:
            raise OodleError("Geçersiz aralık başlangıç değeri.")
        sym_idx = br.read_bits_no_refill(v + 1) + (1 << (v + 1)) - 1
    syms_used = 0
    num_ranges = fluff >> 1
    ranges: list[tuple[int, int]] = []
    for _ in range(num_ranges):
        br.refill()
        v = syms[symlen]
        symlen += 1
        if v >= 9:
            raise OodleError("Geçersiz aralık uzunluğu.")
        num = br.read_bits_no_refill_zero(v) + (1 << v)
        v = syms[symlen]
        symlen += 1
        if v >= 8:
            raise OodleError("Geçersiz aralık boşluğu.")
        space = br.read_bits_no_refill(v + 1) + (1 << (v + 1)) - 1
        ranges.append((sym_idx, num))
        syms_used += num
        sym_idx += num + space
    if sym_idx >= 256 or syms_used >= num_symbols or sym_idx + num_symbols - syms_used > 256:
        raise OodleError("Geçersiz sembol aralığı.")
    ranges.append((sym_idx, num_symbols - syms_used))
    return ranges


def _huff_read_code_lengths_old(br: _BitReader, syms: bytearray, code_prefix: list[int]) -> int:
    if br.read_bit_no_refill():
        sym = 0
        num_symbols = 0
        avg_bits_x4 = 32
        forced_bits = br.read_bits_no_refill(2)
        thres = 1 << (31 - (20 >> forced_bits))
        skip_initial_zeros = br.read_bit()
        while sym != 256:
            if skip_initial_zeros:
                skip_initial_zeros = 0
            else:
                if (br.bits & 0xFF000000) == 0:
                    raise OodleError("Huffman eski başlık sıfır koşusu bozuk.")
                lz = _clz32(br.bits)
                sym += br.read_bits_no_refill(2 * (lz + 1)) - 1
                if sym >= 256:
                    break
            br.refill()
            if (br.bits & 0xFF000000) == 0:
                raise OodleError("Huffman eski başlık sembol sayısı bozuk.")
            lz = _clz32(br.bits)
            n = br.read_bits_no_refill(2 * (lz + 1)) - 1
            if sym + n > 256:
                raise OodleError("Huffman eski başlık taşması.")
            br.refill()
            num_symbols += n
            while n > 0:
                if br.bits < thres:
                    raise OodleError("Huffman gamma değeri taşması.")
                lz = _clz32(br.bits)
                v = br.read_bits_no_refill(lz + forced_bits + 1) + ((lz - 1) << forced_bits)
                codelen = (-(v & 1) ^ (v >> 1)) + ((avg_bits_x4 + 2) >> 2)
                if not (1 <= codelen <= 11):
                    raise OodleError(f"Geçersiz Huffman kod uzunluğu: {codelen}")
                avg_bits_x4 = codelen + ((3 * avg_bits_x4 + 2) >> 2)
                br.refill()
                syms[code_prefix[codelen]] = sym
                code_prefix[codelen] += 1
                sym += 1
                n -= 1
        if sym != 256 or num_symbols < 2:
            raise OodleError("Huffman eski başlık bitişi geçersiz.")
        return num_symbols

    num_symbols = br.read_bits_no_refill(8)
    if num_symbols == 0:
        raise OodleError("Huffman seyrek tablo boş.")
    if num_symbols == 1:
        syms[0] = br.read_bits_no_refill(8)
        return 1
    codelen_bits = br.read_bits_no_refill(3)
    if codelen_bits > 4:
        raise OodleError("Huffman seyrek codelen_bits > 4.")
    for _ in range(num_symbols):
        br.refill()
        s = br.read_bits_no_refill(8)
        codelen = br.read_bits_no_refill_zero(codelen_bits) + 1
        if codelen > 11:
            raise OodleError("Huffman seyrek kod uzunluğu > 11.")
        syms[code_prefix[codelen]] = s
        code_prefix[codelen] += 1
    return num_symbols


def _huff_read_code_lengths_new(br: _BitReader, syms: bytearray, code_prefix: list[int]) -> int:
    forced_bits = br.read_bits_no_refill(2)
    num_symbols = br.read_bits_no_refill(8) + 1
    fluff = br.read_fluff(num_symbols)
    p2 = br.p - ((24 - br.bitpos + 7) >> 3)
    bitpos2 = (br.bitpos - 24) & 7

    code_len, p2, bitpos2 = _decode_golomb_rice_lengths(br.buf, p2, br.p_end, bitpos2, num_symbols + fluff)
    p2, bitpos2 = _decode_golomb_rice_bits(br.buf, p2, br.p_end, bitpos2, code_len, num_symbols, forced_bits)

    br.bitpos = 24
    br.p = p2
    br.bits = 0
    br.refill()
    br.bits = (br.bits << bitpos2) & _MASK32
    br.bitpos += bitpos2

    running_sum = 0x1E
    for i in range(num_symbols):
        v = code_len[i]
        v = (-(v & 1)) ^ (v >> 1)
        cl = v + (running_sum >> 2) + 1
        if not (1 <= cl <= 11):
            raise OodleError(f"Huffman yeni kod uzunluğu geçersiz: {cl}")
        code_len[i] = cl
        running_sum += v

    ranges = _convert_to_ranges(num_symbols, fluff, code_len, br)
    cp = 0
    for start_sym, count in ranges:
        sym = start_sym
        for cl in code_len[cp : cp + count]:
            syms[code_prefix[cl]] = sym
            code_prefix[cl] += 1
            sym += 1
        cp += count
    return num_symbols


def _make_huff_lut(prefix_cur: list[int], syms: bytearray) -> tuple[list[int], list[int]]:
    len_lut = bytearray(2048)
    sym_lut = bytearray(2048)
    currslot = 0
    for i in range(1, 11):
        start = _BASE_PREFIX[i]
        count = prefix_cur[i] - start
        if count:
            stepsize = 1 << (11 - i)
            num_to_set = count << (11 - i)
            if currslot + num_to_set > 2048:
                raise OodleError("Huffman LUT taşması.")
            len_lut[currslot : currslot + num_to_set] = bytes([i]) * num_to_set
            for j in range(count):
                dst = currslot + stepsize * j
                sym_lut[dst : dst + stepsize] = bytes([syms[start + j]]) * stepsize
            currslot += num_to_set
    c11 = prefix_cur[11] - _BASE_PREFIX[11]
    if c11:
        len_lut[currslot : currslot + c11] = b"\x0b" * c11
        sym_lut[currslot : currslot + c11] = syms[_BASE_PREFIX[11] : _BASE_PREFIX[11] + c11]
        currslot += c11
    if currslot != 2048:
        raise OodleError(f"Huffman LUT eksik: {currslot} != 2048")
    bits2len = [len_lut[r] for r in _BITREV11]
    bits2sym = [sym_lut[r] for r in _BITREV11]
    return bits2len, bits2sym


def _huff_decode_3streams(
    buf: bytes | bytearray,
    src: int,
    src_mid: int,
    src_end: int,
    out: bytearray,
    dst: int,
    dst_end: int,
    bits2len: list[int],
    bits2sym: list[int],
) -> None:
    src_mid_org = src_mid
    src_bits = 0
    src_bitpos = 0
    src_mid_bits = 0
    src_mid_bitpos = 0
    src_end_bits = 0
    src_end_bitpos = 0

    if src_end - src_mid >= 4 and dst_end - dst >= 6:
        fast_end = dst_end - 5
        src_end -= 4
        while dst < fast_end and src <= src_mid and src_mid <= src_end:
            src_bits |= int(struct.unpack_from("<I", buf, src)[0]) << src_bitpos
            src += (31 - src_bitpos) >> 3
            src_end_bits |= int(struct.unpack_from(">I", buf, src_end)[0]) << src_end_bitpos
            src_end -= (31 - src_end_bitpos) >> 3
            src_mid_bits |= int(struct.unpack_from("<I", buf, src_mid)[0]) << src_mid_bitpos
            src_mid += (31 - src_mid_bitpos) >> 3

            src_bitpos |= 0x18
            src_end_bitpos |= 0x18
            src_mid_bitpos |= 0x18

            k = src_bits & 0x7FF
            n = bits2len[k]
            src_bits >>= n
            src_bitpos -= n
            out[dst] = bits2sym[k]

            k = src_end_bits & 0x7FF
            n = bits2len[k]
            src_end_bits >>= n
            src_end_bitpos -= n
            out[dst + 1] = bits2sym[k]

            k = src_mid_bits & 0x7FF
            n = bits2len[k]
            src_mid_bits >>= n
            src_mid_bitpos -= n
            out[dst + 2] = bits2sym[k]

            k = src_bits & 0x7FF
            n = bits2len[k]
            src_bits >>= n
            src_bitpos -= n
            out[dst + 3] = bits2sym[k]

            k = src_end_bits & 0x7FF
            n = bits2len[k]
            src_end_bits >>= n
            src_end_bitpos -= n
            out[dst + 4] = bits2sym[k]

            k = src_mid_bits & 0x7FF
            n = bits2len[k]
            src_mid_bits >>= n
            src_mid_bitpos -= n
            out[dst + 5] = bits2sym[k]

            dst += 6

        src -= src_bitpos >> 3
        src_bitpos &= 7
        src_end += 4 + (src_end_bitpos >> 3)
        src_end_bitpos &= 7
        src_mid -= src_mid_bitpos >> 3
        src_mid_bitpos &= 7

    while dst < dst_end:
        if src_mid - src <= 1:
            if src_mid - src == 1:
                src_bits |= buf[src] << src_bitpos
        else:
            src_bits |= (buf[src] | (buf[src + 1] << 8)) << src_bitpos
        k = src_bits & 0x7FF
        n = bits2len[k]
        src_bitpos -= n
        src_bits >>= n
        out[dst] = bits2sym[k]
        dst += 1
        src += (7 - src_bitpos) >> 3
        src_bitpos &= 7

        if dst < dst_end:
            if src_end - src_mid <= 1:
                if src_end - src_mid == 1:
                    mid = buf[src_mid]
                    src_end_bits |= mid << src_end_bitpos
                    src_mid_bits |= mid << src_mid_bitpos
            else:
                src_end_bits |= ((buf[src_end - 2] << 8) | buf[src_end - 1]) << src_end_bitpos
                src_mid_bits |= (buf[src_mid] | (buf[src_mid + 1] << 8)) << src_mid_bitpos
            k = src_end_bits & 0x7FF
            out[dst] = bits2sym[k]
            dst += 1
            n = bits2len[k]
            src_end_bitpos -= n
            src_end_bits >>= n
            src_end -= (7 - src_end_bitpos) >> 3
            src_end_bitpos &= 7

            if dst < dst_end:
                k = src_mid_bits & 0x7FF
                out[dst] = bits2sym[k]
                dst += 1
                n = bits2len[k]
                src_mid_bitpos -= n
                src_mid_bits >>= n
                src_mid += (7 - src_mid_bitpos) >> 3
                src_mid_bitpos &= 7

    if src != src_mid_org or src_end != src_mid:
        raise OodleError(f"Huffman akış sonu tutarsız: src={src}/{src_mid_org}, end={src_end}/{src_mid}")


def _decode_huffman(
    buf: bytes | bytearray,
    src: int,
    src_size: int,
    out: bytearray,
    dst: int,
    output_size: int,
    mode: int,
) -> int:
    src_end = src + src_size
    br = _BitReader(buf, src, src_end)
    br.refill()
    code_prefix = list(_BASE_PREFIX)
    syms = bytearray(1280)
    if not br.read_bit_no_refill():
        num_syms = _huff_read_code_lengths_old(br, syms, code_prefix)
    elif not br.read_bit_no_refill():
        num_syms = _huff_read_code_lengths_new(br, syms, code_prefix)
    else:
        raise OodleError("Geçersiz Huffman kod uzunluğu bayrağı.")
    pos = br.p - ((24 - br.bitpos) // 8)
    if num_syms == 1:
        out[dst : dst + output_size] = bytes([syms[0]]) * output_size
        return src_size
    bits2len, bits2sym = _make_huff_lut(code_prefix, syms)
    if mode == 1:
        if src_end - pos < 3:
            raise OodleError("Huffman3 başlık eksik.")
        split_mid = buf[pos] | (buf[pos + 1] << 8)
        pos += 2
        _huff_decode_3streams(buf, pos, pos + split_mid, src_end, out, dst, dst + output_size, bits2len, bits2sym)
    else:
        if src_end - pos < 6:
            raise OodleError("Huffman6 başlık eksik.")
        half = (output_size + 1) >> 1
        split_mid = buf[pos] | (buf[pos + 1] << 8) | (buf[pos + 2] << 16)
        pos += 3
        if split_mid > src_end - pos:
            raise OodleError("Huffman6 split_mid taşması.")
        src_mid = pos + split_mid
        split_left = buf[pos] | (buf[pos + 1] << 8)
        pos += 2
        if split_left + 2 > src_end - pos or src_end - src_mid < 3:
            raise OodleError("Huffman6 split_left taşması.")
        split_right = buf[src_mid] | (buf[src_mid + 1] << 8)
        if split_right + 2 > src_end - (src_mid + 2):
            raise OodleError("Huffman6 split_right taşması.")
        _huff_decode_3streams(buf, pos, pos + split_left, src_mid, out, dst, dst + half, bits2len, bits2sym)
        _huff_decode_3streams(
            buf,
            src_mid + 2,
            src_mid + 2 + split_right,
            src_end,
            out,
            dst + half,
            dst + output_size,
            bits2len,
            bits2sym,
        )
    return src_size


def _tans_decode_table(br: _BitReader, l_bits: int) -> tuple[list[int], list[int]]:
    br.refill()
    a_list: list[int] = []
    b_list: list[int] = []
    l_val = 1 << l_bits
    if br.read_bit_no_refill():
        q = br.read_bits_no_refill(3)
        num_symbols = br.read_bits_no_refill(8) + 1
        fluff = br.read_fluff(num_symbols)
        p2 = br.p - ((24 - br.bitpos + 7) >> 3)
        bitpos2 = (br.bitpos - 24) & 7
        rice, p2, bitpos2 = _decode_golomb_rice_lengths(br.buf, p2, br.p_end, bitpos2, num_symbols + fluff)
        br.bitpos = 24
        br.p = p2
        br.bits = 0
        br.refill()
        br.bits = (br.bits << bitpos2) & _MASK32
        br.bitpos += bitpos2
        ranges = _convert_to_ranges(num_symbols, fluff, rice, br)
        br.refill()
        rice_idx = 0
        average = 6
        somesum = 0
        for start_sym, count in ranges:
            sym = start_sym
            for _ in range(count):
                br.refill()
                nextra = rice[rice_idx] + q
                rice_idx += 1
                v = br.read_bits_no_refill_zero(nextra) + (1 << nextra) - (1 << q)
                avg_div4 = average >> 2
                limit = 2 * avg_div4
                if v <= limit:
                    v = avg_div4 + ((v >> 1) ^ (-(v & 1)))
                if limit > v:
                    limit = v
                v += 1
                average += limit - avg_div4
                if v == 1:
                    a_list.append(sym)
                elif v >= 2:
                    b_list.append((sym << 16) + v)
                somesum += v
                sym += 1
        if somesum != l_val:
            raise OodleError(f"TANS tablo ağırlık toplamı hatalı: {somesum} != {l_val}")
        return a_list, b_list

    seen = [False] * 256
    count = br.read_bits_no_refill(3) + 1
    bits_per_sym = l_bits.bit_length()
    max_delta_bits = br.read_bits_no_refill(bits_per_sym)
    weight = 0
    total_weights = 0
    for _ in range(count):
        br.refill()
        sym = br.read_bits_no_refill(8)
        if seen[sym]:
            raise OodleError("TANS yinelenen sembol.")
        delta = br.read_bits_no_refill(max_delta_bits)
        weight += delta
        seen[sym] = True
        if weight == 1:
            a_list.append(sym)
        else:
            b_list.append((sym << 16) + weight)
        total_weights += weight
    br.refill()
    sym = br.read_bits_no_refill(8)
    if seen[sym] or l_val - total_weights < weight or l_val - total_weights <= 1:
        raise OodleError("TANS son sembol geçersiz.")
    b_list.append((sym << 16) + (l_val - total_weights))
    a_list.sort()
    b_list.sort()
    return a_list, b_list


def _tans_init_lut(a_list: list[int], b_list: list[int], l_bits: int) -> tuple[list[int], list[int], list[int], list[int]]:
    l_val = 1 << l_bits
    a_used = len(a_list)
    slots_left = l_val - a_used
    sa = slots_left >> 2
    sb = sa + (1 if (slots_left & 3) > 0 else 0)
    p1 = sb
    sb += sa + (1 if (slots_left & 3) > 1 else 0)
    p2 = sb
    sb += sa + (1 if (slots_left & 3) > 2 else 0)
    p3 = sb
    pointers = [0, p1, p2, p3]

    lut_sym = [0] * l_val
    lut_bx = [0] * l_val
    lut_x = [0] * l_val
    lut_w = [0] * l_val

    full_mask = l_val - 1
    for i, s in enumerate(a_list):
        idx = slots_left + i
        lut_sym[idx] = s
        lut_bx[idx] = l_bits
        lut_x[idx] = full_mask
        lut_w[idx] = 0

    weights_sum = 0
    for entry in b_list:
        weight = entry & 0xFFFF
        sym = entry >> 16
        if weight > 4:
            sym_bits = weight.bit_length() - 1
            z = l_bits - sym_bits
            cur_bx = z
            cur_x = (1 << z) - 1
            cur_w = (l_val - 1) & (weight << z)
            what_to_add = 1 << z
            x = (1 << (sym_bits + 1)) - weight
            for j in range(4):
                d = pointers[j]
                y = (weight + ((weights_sum - j - 1) & 3)) >> 2
                if x >= y:
                    for _ in range(y):
                        lut_sym[d] = sym
                        lut_bx[d] = cur_bx
                        lut_x[d] = cur_x
                        lut_w[d] = cur_w
                        d += 1
                        cur_w += what_to_add
                    x -= y
                else:
                    for _ in range(x):
                        lut_sym[d] = sym
                        lut_bx[d] = cur_bx
                        lut_x[d] = cur_x
                        lut_w[d] = cur_w
                        d += 1
                        cur_w += what_to_add
                    z -= 1
                    what_to_add >>= 1
                    cur_bx = z
                    cur_w = 0
                    cur_x >>= 1
                    for _ in range(y - x):
                        lut_sym[d] = sym
                        lut_bx[d] = cur_bx
                        lut_x[d] = cur_x
                        lut_w[d] = cur_w
                        d += 1
                        cur_w += what_to_add
                    x = weight
                pointers[j] = d
        else:
            bits = ((1 << weight) - 1) << (weights_sum & 3)
            bits |= bits >> 4
            ww = weight
            for _ in range(weight):
                idx = _ctz32(bits)
                bits &= bits - 1
                d = pointers[idx]
                pointers[idx] = d + 1
                wb = ww.bit_length() - 1
                bx = l_bits - wb
                lut_sym[d] = sym
                lut_bx[d] = bx
                lut_x[d] = (1 << bx) - 1
                lut_w[d] = (l_val - 1) & (ww << bx)
                ww += 1
        weights_sum += weight
    return lut_sym, lut_bx, lut_x, lut_w


def _decode_tans(
    buf: bytes | bytearray,
    src: int,
    src_size: int,
    out: bytearray,
    dst: int,
    dst_size: int,
) -> int:
    if src_size < 8 or dst_size < 5:
        raise OodleError("TANS bloğu çok küçük.")
    src_end = src + src_size
    br = _BitReader(buf, src, src_end)
    br.refill()
    if br.read_bit_no_refill():
        raise OodleError("TANS ayrılmış bit set.")
    l_bits = br.read_bits_no_refill(2) + 8
    a_list, b_list = _tans_decode_table(br, l_bits)
    pos = br.p - ((24 - br.bitpos) // 8)
    if pos >= src_end:
        raise OodleError("TANS başlık taşması.")
    lut_sym, lut_bx, lut_x, lut_w = _tans_init_lut(a_list, b_list, l_bits)

    l_mask = (1 << l_bits) - 1
    bits_f = _u32_le_pad(buf, pos)
    pos += 4
    src_end -= 4
    bits_b = int(struct.unpack_from(">I", buf, src_end)[0])
    bitpos_f = 32
    bitpos_b = 32

    s0 = bits_f & l_mask
    s1 = bits_b & l_mask
    bits_f >>= l_bits
    bitpos_f -= l_bits
    bits_b >>= l_bits
    bitpos_b -= l_bits

    s2 = bits_f & l_mask
    s3 = bits_b & l_mask
    bits_f >>= l_bits
    bitpos_f -= l_bits
    bits_b >>= l_bits
    bitpos_b -= l_bits

    bits_f |= _u32_le_pad(buf, pos) << bitpos_f
    pos += (31 - bitpos_f) >> 3
    bitpos_f |= 24

    s4 = bits_f & l_mask
    bits_f >>= l_bits
    bitpos_f -= l_bits

    state = [s0, s1, s2, s3, s4]
    ptr_f = pos - (bitpos_f >> 3)
    bitpos_f &= 7
    ptr_b = src_end + (bitpos_b >> 3)
    bitpos_b &= 7

    dst_end = dst + dst_size - 5
    step = 0
    while dst < dst_end:
        if step < 5:
            if (step & 1) == 0:
                bits_f |= _u32_le_pad(buf, ptr_f) << bitpos_f
                ptr_f += (31 - bitpos_f) >> 3
                bitpos_f |= 24
            st = state[step]
            out[dst] = lut_sym[st]
            dst += 1
            bx = lut_bx[st]
            bitpos_f -= bx
            state[step] = (bits_f & lut_x[st]) + lut_w[st]
            bits_f >>= bx
        else:
            if (step & 1) == 1:
                bits_b |= int(struct.unpack_from(">I", buf, ptr_b - 4)[0]) << bitpos_b
                ptr_b -= (31 - bitpos_b) >> 3
                bitpos_b |= 24
            idx = step - 5
            st = state[idx]
            out[dst] = lut_sym[st]
            dst += 1
            bx = lut_bx[st]
            bitpos_b -= bx
            state[idx] = (bits_b & lut_x[st]) + lut_w[st]
            bits_b >>= bx
        step = step + 1 if step < 9 else 0

    if ptr_b + (bitpos_f >> 3) + (bitpos_b >> 3) != ptr_f:
        raise OodleError("TANS akış sonu tutarsız.")
    if (state[0] | state[1] | state[2] | state[3] | state[4]) & ~0xFF:
        raise OodleError("TANS son durumları 8 bit dışı.")
    out[dst_end : dst_end + 5] = bytes(state)
    return src_size


def _decode_rle_unpacked(
    cmd_buf: bytes | bytearray,
    cmd_ptr: int,
    cmd_end: int,
    out: bytearray,
    dst: int,
    dst_size: int,
) -> None:
    dst_end = dst + dst_size
    rle_byte = 0
    while cmd_ptr < cmd_end:
        cmd = cmd_buf[cmd_end - 1]
        if cmd == 0 or cmd > 0x2F:
            cmd_end -= 1
            copy_n = (~cmd) & 0xF
            rle_n = cmd >> 4
            if copy_n + rle_n > dst_end - dst or copy_n > cmd_end - cmd_ptr:
                raise OodleError("RLE kısa komut taşması.")
            out[dst : dst + copy_n] = cmd_buf[cmd_ptr : cmd_ptr + copy_n]
            cmd_ptr += copy_n
            dst += copy_n
            if rle_n:
                out[dst : dst + rle_n] = bytes([rle_byte]) * rle_n
                dst += rle_n
        elif cmd >= 0x10:
            cmd_end -= 2
            data = (cmd_buf[cmd_end] | (cmd_buf[cmd_end + 1] << 8)) - 4096
            copy_n = data & 0x3F
            rle_n = data >> 6
            if copy_n + rle_n > dst_end - dst or copy_n > cmd_end - cmd_ptr:
                raise OodleError("RLE uzun komut taşması.")
            out[dst : dst + copy_n] = cmd_buf[cmd_ptr : cmd_ptr + copy_n]
            cmd_ptr += copy_n
            dst += copy_n
            if rle_n:
                out[dst : dst + rle_n] = bytes([rle_byte]) * rle_n
                dst += rle_n
        elif cmd == 1:
            rle_byte = cmd_buf[cmd_ptr]
            cmd_ptr += 1
            cmd_end -= 1
        elif cmd >= 9:
            cmd_end -= 2
            rle_n = ((cmd_buf[cmd_end] | (cmd_buf[cmd_end + 1] << 8)) - 0x8FF) * 128
            if rle_n > dst_end - dst:
                raise OodleError("RLE büyük tekrar taşması.")
            out[dst : dst + rle_n] = bytes([rle_byte]) * rle_n
            dst += rle_n
        else:
            cmd_end -= 2
            copy_n = ((cmd_buf[cmd_end] | (cmd_buf[cmd_end + 1] << 8)) - 511) * 64
            if copy_n > cmd_end - cmd_ptr or copy_n > dst_end - dst:
                raise OodleError("RLE büyük kopya taşması.")
            out[dst : dst + copy_n] = cmd_buf[cmd_ptr : cmd_ptr + copy_n]
            dst += copy_n
            cmd_ptr += copy_n
    if cmd_ptr != cmd_end or dst != dst_end:
        raise OodleError("RLE sonu tutarsız.")


def _decode_rle(
    buf: bytes | bytearray,
    src: int,
    src_size: int,
    out: bytearray,
    dst: int,
    dst_size: int,
) -> int:
    if src_size == 0:
        raise OodleError("Boş RLE bloğu.")
    if src_size == 1:
        out[dst : dst + dst_size] = bytes([buf[src]]) * dst_size
        return 1
    if buf[src] != 0:
        dec_buf, used = _decode_bytes_alloc(buf, src, src + src_size, 0x40000)
        combined = bytearray(dec_buf)
        combined.extend(buf[src + used : src + src_size])
        _decode_rle_unpacked(combined, 0, len(combined), out, dst, dst_size)
    else:
        _decode_rle_unpacked(buf, src + 1, src + src_size, out, dst, dst_size)
    return src_size


def _get_block_size(buf: bytes | bytearray, src: int, src_end: int, dest_capacity: int) -> int:
    b0 = buf[src]
    chunk_type = (b0 >> 4) & 7
    if chunk_type == 0:
        if b0 >= 0x80:
            src_size = ((b0 << 8) | buf[src + 1]) & 0xFFF
            hdr = 2
        else:
            src_size = (b0 << 16) | (buf[src + 1] << 8) | buf[src + 2]
            if src_size & ~0x3FFFF:
                raise OodleError("Ayrılmış bit set (get_block_size).")
            hdr = 3
        if src_size > dest_capacity or src_size > src_end - (src + hdr):
            raise OodleError("get_block_size taşması.")
        return src_size
    if chunk_type >= 6:
        raise OodleError(f"Geçersiz chunk_type: {chunk_type}")
    if b0 >= 0x80:
        bits = (b0 << 16) | (buf[src + 1] << 8) | buf[src + 2]
        src_size = bits & 0x3FF
        dst_size = src_size + ((bits >> 10) & 0x3FF) + 1
        hdr = 3
    else:
        bits = (buf[src + 1] << 24) | (buf[src + 2] << 16) | (buf[src + 3] << 8) | buf[src + 4]
        src_size = bits & 0x3FFFF
        dst_size = (((bits >> 18) | (b0 << 14)) & 0x3FFFF) + 1
        if src_size >= dst_size:
            raise OodleError("get_block_size uzun mod hatalı.")
        hdr = 5
    if src_size > src_end - (src + hdr) or dst_size > dest_capacity:
        raise OodleError("get_block_size boyut taşması.")
    return dst_size


def _decode_multi_array(
    buf: bytes | bytearray,
    src_org: int,
    src_end: int,
    out: bytearray,
    dst: int,
    dst_end: int,
) -> tuple[int, int]:
    src = src_org
    if src_end - src < 4:
        raise OodleError("MultiArray çok kısa.")
    first = buf[src]
    src += 1
    if (first & 0x80) == 0:
        raise OodleError("MultiArray 0x80 biti eksik.")
    num_arrays = first & 0x3F
    if num_arrays == 0:
        dec, used = _decode_bytes_alloc(buf, src, src_end, dst_end - dst)
        out[dst : dst + len(dec)] = dec
        return src + used - src_org, len(dec)

    arrays: list[bytearray] = []
    offsets = [0] * num_arrays
    total_size = 0
    for _ in range(num_arrays):
        dec, used = _decode_bytes_alloc(buf, src, src_end, 0x40000)
        arrays.append(dec)
        total_size += len(dec)
        src += used

    if src_end - src < 3:
        raise OodleError("MultiArray dizin başlığı eksik.")
    q = buf[src] | (buf[src + 1] << 8)
    src += 2
    num_indexes = _get_block_size(buf, src, src_end, total_size)

    if q & 0x8000:
        raw_idx, used = _decode_bytes_alloc(buf, src, src_end, num_indexes)
        if len(raw_idx) != num_indexes:
            raise OodleError("MultiArray aralık dizini boyut uyumsuzluğu.")
        src += used
        interval_lenlog2 = bytearray(t >> 4 for t in raw_idx)
        interval_indexes = bytearray(t & 0xF for t in raw_idx)
        num_lens = num_indexes
    else:
        lenlog2_sz = num_indexes - 1
        interval_indexes, used = _decode_bytes_alloc(buf, src, src_end, num_indexes)
        if len(interval_indexes) != num_indexes:
            raise OodleError("MultiArray dizin boyut uyumsuzluğu.")
        src += used
        interval_lenlog2, used = _decode_bytes_alloc(buf, src, src_end, lenlog2_sz)
        if len(interval_lenlog2) != lenlog2_sz:
            raise OodleError("MultiArray lenlog2 boyut uyumsuzluğu.")
        src += used
        num_lens = lenlog2_sz

    varbits_complen = q & 0x3FFF
    if varbits_complen > src_end - src:
        raise OodleError("MultiArray varbits taşması.")
    src_end_actual = src + varbits_complen

    f = src
    bits_f = 0
    bitpos_f = 24
    b = src_end_actual
    bits_b = 0
    bitpos_b = 24
    decoded_intervals: list[int] = []

    for i in range(num_lens // 2):
        bits_f = (bits_f | (_u32_be_pad(buf, f) >> (24 - bitpos_f))) & _MASK32
        f += (bitpos_f + 7) >> 3
        bits_b = (bits_b | (_u32_le_pad(buf, b - 4) >> (24 - bitpos_b))) & _MASK32
        b -= (bitpos_b + 7) >> 3

        n_f = interval_lenlog2[i * 2]
        n_b = interval_lenlog2[i * 2 + 1]

        bits_f = _rol32(bits_f | 1, n_f)
        bitpos_f += n_f - 8 * ((bitpos_f + 7) >> 3)
        bits_b = _rol32(bits_b | 1, n_b)
        bitpos_b += n_b - 8 * ((bitpos_b + 7) >> 3)

        mf = _BITMASKS[n_f]
        decoded_intervals.append(bits_f & mf)
        bits_f &= ~mf & _MASK32

        mb = _BITMASKS[n_b]
        decoded_intervals.append(bits_b & mb)
        bits_b &= ~mb & _MASK32

    if num_lens & 1:
        bits_f = (bits_f | (_u32_be_pad(buf, f) >> (24 - bitpos_f))) & _MASK32
        n_f = interval_lenlog2[num_lens - 1]
        bits_f = _rol32(bits_f | 1, n_f)
        decoded_intervals.append(bits_f & _BITMASKS[n_f])

    if interval_indexes[num_indexes - 1] != 0:
        raise OodleError("MultiArray son dizin 0 değil.")

    indi = 0
    leni = 0
    start_dst = dst
    while indi < num_indexes:
        source = interval_indexes[indi]
        indi += 1
        if source == 0:
            break
        cur_len = decoded_intervals[leni]
        leni += 1
        arr = arrays[source - 1]
        off = offsets[source - 1]
        if off + cur_len > len(arr) or dst + cur_len > dst_end:
            raise OodleError("MultiArray kopya taşması.")
        out[dst : dst + cur_len] = arr[off : off + cur_len]
        offsets[source - 1] = off + cur_len
        dst += cur_len
    if q & 0x8000:
        leni += 1
    if indi != num_indexes or leni != num_lens:
        raise OodleError("MultiArray tüketim tutarsızlığı.")
    return src_end_actual - src_org, dst - start_dst


def _decode_recursive(
    buf: bytes | bytearray,
    src_org: int,
    src_size: int,
    out: bytearray,
    dst: int,
    output_size: int,
) -> int:
    if src_size < 6:
        raise OodleError("Özyinelemeli blok çok kısa.")
    src_end = src_org + src_size
    first = buf[src_org]
    n = first & 0x7F
    if n < 2:
        raise OodleError("Özyinelemeli blok sayısı < 2.")
    if (first & 0x80) == 0:
        src = src_org + 1
        cur_dst = dst
        dst_end = dst + output_size
        for _ in range(n):
            dec, used = _decode_bytes_alloc(buf, src, src_end, dst_end - cur_dst)
            out[cur_dst : cur_dst + len(dec)] = dec
            cur_dst += len(dec)
            src += used
        if cur_dst != dst_end:
            raise OodleError("Özyinelemeli blok çıktı boyutu uyumsuz.")
        return src - src_org
    used, dec_sz = _decode_multi_array(buf, src_org, src_end, out, dst, dst + output_size)
    if dec_sz != output_size:
        raise OodleError("MultiArray çıktı boyutu uyumsuz.")
    return used


def _decode_bytes_into(
    buf: bytes | bytearray,
    src_org: int,
    src_end: int,
    out: bytearray,
    dst: int,
    output_size: int,
) -> tuple[int, int]:
    """Döndürür: (tüketilen kaynak bayt, üretilen çıktı bayt)."""
    if src_end - src_org < 2:
        raise OodleError("Veri akışı çok kısa.")
    b0 = buf[src_org]
    chunk_type = (b0 >> 4) & 7
    if chunk_type == 0:
        if b0 >= 0x80:
            src_size = ((b0 << 8) | buf[src_org + 1]) & 0xFFF
            src = src_org + 2
        else:
            if src_end - src_org < 3:
                raise OodleError("Ham akış başlığı eksik.")
            src_size = (b0 << 16) | (buf[src_org + 1] << 8) | buf[src_org + 2]
            if src_size & ~0x3FFFF:
                raise OodleError("Ham akışta ayrılmış bit set.")
            src = src_org + 3
        if src_size > output_size or src_size > src_end - src:
            raise OodleError("Ham akış boyut taşması.")
        out[dst : dst + src_size] = buf[src : src + src_size]
        return src + src_size - src_org, src_size

    if b0 >= 0x80:
        if src_end - src_org < 3:
            raise OodleError("Kısa entropi başlığı eksik.")
        bits = (b0 << 16) | (buf[src_org + 1] << 8) | buf[src_org + 2]
        src_size = bits & 0x3FF
        dst_size = src_size + ((bits >> 10) & 0x3FF) + 1
        src = src_org + 3
    else:
        if src_end - src_org < 5:
            raise OodleError("Uzun entropi başlığı eksik.")
        bits = (buf[src_org + 1] << 24) | (buf[src_org + 2] << 16) | (buf[src_org + 3] << 8) | buf[src_org + 4]
        src_size = bits & 0x3FFFF
        dst_size = (((bits >> 18) | (b0 << 14)) & 0x3FFFF) + 1
        if src_size >= dst_size:
            raise OodleError("Uzun entropi başlığı tutarsız.")
        src = src_org + 5
    if src_size > src_end - src or dst_size > output_size:
        raise OodleError("Entropi akışı boyut taşması.")

    if chunk_type in (2, 4):
        used = _decode_huffman(buf, src, src_size, out, dst, dst_size, chunk_type >> 1)
    elif chunk_type == 5:
        used = _decode_recursive(buf, src, src_size, out, dst, dst_size)
    elif chunk_type == 3:
        used = _decode_rle(buf, src, src_size, out, dst, dst_size)
    elif chunk_type == 1:
        used = _decode_tans(buf, src, src_size, out, dst, dst_size)
    else:
        raise OodleError(f"Desteklenmeyen entropi türü: {chunk_type}")
    if used != src_size:
        raise OodleError(f"Entropi tüketim farkı: {used} != {src_size} (tür {chunk_type})")
    return src + src_size - src_org, dst_size


def _decode_bytes_alloc(
    buf: bytes | bytearray,
    src_org: int,
    src_end: int,
    max_output: int,
) -> tuple[bytearray, int]:
    """Boyutu baştan bilmeden yeni bir bytearray'e açar; (çıktı, tüketilen_src)."""
    if src_end - src_org < 2:
        raise OodleError("Veri akışı çok kısa.")
    b0 = buf[src_org]
    chunk_type = (b0 >> 4) & 7
    if chunk_type == 0:
        if b0 >= 0x80:
            sz = ((b0 << 8) | buf[src_org + 1]) & 0xFFF
        else:
            sz = (b0 << 16) | (buf[src_org + 1] << 8) | buf[src_org + 2]
    elif b0 >= 0x80:
        bits = (b0 << 16) | (buf[src_org + 1] << 8) | buf[src_org + 2]
        sz = (bits & 0x3FF) + ((bits >> 10) & 0x3FF) + 1
    else:
        bits = (buf[src_org + 1] << 24) | (buf[src_org + 2] << 16) | (buf[src_org + 3] << 8) | buf[src_org + 4]
        sz = (((bits >> 18) | (b0 << 14)) & 0x3FFFF) + 1
    if sz > max_output:
        raise OodleError(f"Akış çıktı boyutu sınırı aşıyor: {sz} > {max_output}")
    out = bytearray(sz)
    used, dec_sz = _decode_bytes_into(buf, src_org, src_end, out, 0, sz)
    if dec_sz != sz:
        raise OodleError("Beklenmeyen çıktı boyutu.")
    return out, used


def _unpack_offsets(
    buf: bytes | bytearray,
    src: int,
    src_end: int,
    packed_offs: bytearray,
    packed_offs_extra: bytearray | None,
    multi_dist_scale: int,
    packed_len: bytearray,
) -> tuple[list[int], list[int]]:
    br_a = _BitReader(buf, src, src_end)
    br_a.refill()
    br_b = _BitReader(buf, src_end, src)
    br_b.refill_backwards()

    if br_b.bits < 0x2000:
        raise OodleError("u32_len_stream_size kodu geçersiz.")
    n = _clz32(br_b.bits)
    br_b.bitpos += n
    br_b.bits = (br_b.bits << n) & _MASK32
    br_b.refill_backwards()
    n += 1
    u32_len_count = (br_b.bits >> (32 - n)) - 1
    br_b.bitpos += n
    br_b.bits = (br_b.bits << n) & _MASK32
    br_b.refill_backwards()

    offs_count = len(packed_offs)
    offs_stream = [0] * offs_count
    if multi_dist_scale == 0:
        i = 0
        while i < offs_count:
            offs_stream[i] = -br_a.read_distance(packed_offs[i])
            if i + 1 < offs_count:
                offs_stream[i + 1] = -br_b.read_distance_b(packed_offs[i + 1])
            i += 2
    else:
        i = 0
        while i < offs_count:
            cmd = packed_offs[i]
            sh = cmd >> 3
            if sh > 26:
                raise OodleError("Ölçekli ofset taşması.")
            offs = ((8 + (cmd & 7)) << sh) | br_a.read_more_than_24(sh)
            offs_stream[i] = 8 - offs
            if i + 1 < offs_count:
                cmd = packed_offs[i + 1]
                sh = cmd >> 3
                if sh > 26:
                    raise OodleError("Ölçekli ofset taşması (ters).")
                offs = ((8 + (cmd & 7)) << sh) | br_b.read_more_than_24_b(sh)
                offs_stream[i + 1] = 8 - offs
            i += 2
        if multi_dist_scale != 1 and packed_offs_extra is not None:
            for idx in range(offs_count):
                offs_stream[idx] = offs_stream[idx] * multi_dist_scale - packed_offs_extra[idx]

    if u32_len_count > 512:
        raise OodleError("u32_len_stream_size > 512.")
    u32_lens = [0] * u32_len_count
    for i in range(u32_len_count):
        u32_lens[i] = br_a.read_length() if (i & 1) == 0 else br_b.read_length_b()

    pa = br_a.p - ((24 - br_a.bitpos) >> 3)
    pb = br_b.p + ((24 - br_b.bitpos) >> 3)
    if pa != pb:
        raise OodleError(f"Ofset bit akışları buluşmadı: {pa} != {pb}")

    len_stream = [0] * len(packed_len)
    u32_idx = 0
    for i, v in enumerate(packed_len):
        if v == 255:
            v = u32_lens[u32_idx] + 255
            u32_idx += 1
        len_stream[i] = v + 3
    if u32_idx != u32_len_count:
        raise OodleError("u32_len_stream tam tüketilmedi.")
    return offs_stream, len_stream


def _kraken_process_subblock(
    buf: bytes | bytearray,
    src: int,
    src_used: int,
    out: bytearray,
    dst: int,
    dst_size: int,
    mode: int,
) -> None:
    if mode > 1:
        raise OodleError(f"Desteklenmeyen Kraken modu: {mode}")
    src_end = src + src_used
    if src_end - src < 13:
        raise OodleError("Kraken alt bloğu çok kısa.")

    orig_dst = dst
    if dst == 0:
        out[0:8] = buf[src : src + 8]
        dst += 8
        src += 8

    flag = buf[src]
    if flag & 0x80:
        raise OodleError("Kraken excess bytes modu desteklenmiyor.")

    lit_stream, used = _decode_bytes_alloc(buf, src, src_end, dst_size)
    src += used
    cmd_stream, used = _decode_bytes_alloc(buf, src, src_end, dst_size)
    src += used

    if src_end - src < 3:
        raise OodleError("Kraken ofset akışı eksik.")

    offs_scaling = 0
    packed_offs_extra: bytearray | None = None
    if buf[src] & 0x80:
        offs_scaling = buf[src] - 127
        src += 1
        packed_offs, used = _decode_bytes_alloc(buf, src, src_end, len(cmd_stream))
        src += used
        if offs_scaling != 1:
            packed_offs_extra, used = _decode_bytes_alloc(buf, src, src_end, len(packed_offs))
            if len(packed_offs_extra) != len(packed_offs):
                raise OodleError("Kraken ekstra ofset boyutu uyumsuz.")
            src += used
    else:
        packed_offs, used = _decode_bytes_alloc(buf, src, src_end, len(cmd_stream))
        src += used

    packed_len, used = _decode_bytes_alloc(buf, src, src_end, dst_size >> 2)
    src += used

    offs_stream, len_stream = _unpack_offsets(
        buf, src, src_end, packed_offs, packed_offs_extra, offs_scaling, packed_len
    )

    dst_end = orig_dst + dst_size
    lit_idx = 0
    len_idx = 0
    offs_idx = 0
    offs_total = len(offs_stream)
    recent = [0, 0, 0, -8, -8, -8, 0]
    last_offset = -8
    mode_0 = mode == 0

    for f in cmd_stream:
        litlen = f & 3
        offs_index = f >> 6
        matchlen = (f >> 2) & 0xF

        if litlen == 3:
            litlen = len_stream[len_idx]
            len_idx += 1

        recent[6] = offs_stream[offs_idx] if offs_idx < offs_total else 0

        if litlen:
            if mode_0:
                ref = dst + last_offset
                for j in range(litlen):
                    out[dst + j] = (lit_stream[lit_idx + j] + out[ref + j]) & 0xFF
            else:
                out[dst : dst + litlen] = lit_stream[lit_idx : lit_idx + litlen]
            dst += litlen
            lit_idx += litlen

        offset = recent[offs_index + 3]
        recent[offs_index + 1 : offs_index + 4] = recent[offs_index : offs_index + 3]
        recent[3] = offset
        last_offset = offset
        if offs_index == 3:
            offs_idx += 1

        copyfrom = dst + offset
        if matchlen != 15:
            ml = matchlen + 2
        else:
            ml = 14 + len_stream[len_idx]
            len_idx += 1

        dist = dst - copyfrom
        if dist >= ml:
            out[dst : dst + ml] = out[copyfrom : copyfrom + ml]
        elif dist == 1:
            out[dst : dst + ml] = bytes([out[copyfrom]]) * ml
        else:
            end_pos = dst + ml
            c_dst = dst
            while c_dst < end_pos:
                step = min(dist, end_pos - c_dst)
                out[c_dst : c_dst + step] = out[copyfrom : copyfrom + step]
                c_dst += step
                dist += step
        dst += ml

    if offs_idx != offs_total or len_idx != len(len_stream):
        raise OodleError("Kraken ofset/uzunluk akışı tam tüketilmedi.")

    final_len = dst_end - dst
    if final_len != len(lit_stream) - lit_idx:
        raise OodleError(f"Kraken son literal uzunluğu uyumsuz: {final_len} != {len(lit_stream) - lit_idx}")
    if final_len:
        if mode_0:
            ref = dst + last_offset
            for j in range(final_len):
                out[dst + j] = (lit_stream[lit_idx + j] + out[ref + j]) & 0xFF
        else:
            out[dst : dst + final_len] = lit_stream[lit_idx : lit_idx + final_len]


def _decode_kraken_quantum(
    buf: bytes | bytearray,
    q_start: int,
    q_len: int,
    out: bytearray,
    dst_offset: int,
    out_len: int,
) -> int:
    src = q_start
    src_end = q_start + q_len
    dst = dst_offset
    dst_end = dst_offset + out_len
    while dst < dst_end:
        dst_count = min(dst_end - dst, _SUB_BLOCK)
        if src_end - src < 4:
            raise OodleError("Kraken alt blok başlığı eksik.")
        chunkhdr = (buf[src] << 16) | (buf[src + 1] << 8) | buf[src + 2]
        if (chunkhdr & 0x800000) == 0:
            used, written = _decode_bytes_into(buf, src, src_end, out, dst, dst_count)
            if written != dst_count:
                raise OodleError("Kraken saf entropi çıktısı eksik.")
            src += used
        else:
            src += 3
            src_used = chunkhdr & 0x7FFFF
            mode = (chunkhdr >> 19) & 0xF
            if src_used > src_end - src:
                raise OodleError("Kraken alt blok boyutu taşması.")
            if src_used < dst_count:
                _kraken_process_subblock(buf, src, src_used, out, dst, dst_count, mode)
            elif src_used == dst_count and mode == 0:
                out[dst : dst + dst_count] = buf[src : src + dst_count]
            else:
                raise OodleError(f"Geçersiz Kraken alt bloğu: src_used={src_used}, dst_count={dst_count}, mode={mode}")
            src += src_used
        dst += dst_count
    return src - q_start


def decompress_kraken(data: bytes, uncompressed_size: int) -> bytes:
    """Oodle Kraken (0x06) sıkıştırılmış bir tamponu açar."""
    if uncompressed_size == 0:
        return b""
    out = bytearray(uncompressed_size)
    pos = 0
    end = len(data)
    written = 0
    uncompressed_block = False
    use_checksums = False

    while written < uncompressed_size:
        if (written & 0x3FFFF) == 0:
            if pos + 2 > end:
                raise OodleError("Oodle blok başlığı eksik.")
            b1 = data[pos]
            b2 = data[pos + 1]
            pos += 2
            if (b1 & 0xF) != 0xC or ((b1 >> 4) & 3) != 0:
                raise OodleError(f"Geçersiz Oodle blok başlığı: {b1:02X} {b2:02X}")
            uncompressed_block = bool((b1 >> 6) & 1)
            decoder_type = b2 & 0x7F
            use_checksums = bool(b2 >> 7)
            if decoder_type != 6:
                raise OodleError(f"Yalnızca Oodle Kraken (0x06) desteklenir; gelen: 0x{decoder_type:02X}")

        dst_left = min(uncompressed_size - written, LARGE_BLOCK)
        if uncompressed_block:
            if pos + dst_left > end:
                raise OodleError("Sıkıştırmasız Oodle bloğu eksik.")
            out[written : written + dst_left] = data[pos : pos + dst_left]
            pos += dst_left
            written += dst_left
            continue

        if pos + 3 > end:
            raise OodleError("Quantum başlığı eksik.")
        v = (data[pos] << 16) | (data[pos + 1] << 8) | data[pos + 2]
        pos += 3
        q_size = v & 0x3FFFF
        if q_size != 0x3FFFF:
            comp_size = q_size + 1
            if use_checksums:
                pos += 3
            if pos + comp_size > end:
                raise OodleError("Sıkıştırılmış quantum taşması.")
            consumed = _decode_kraken_quantum(data, pos, comp_size, out, written, dst_left)
            if consumed != comp_size:
                raise OodleError(f"Quantum boyutu tutmadı: {consumed} != {comp_size}")
            pos += comp_size
            written += dst_left
        elif (v >> 18) == 1:
            if pos + 1 > end:
                raise OodleError("Memset baytı eksik.")
            val = data[pos]
            pos += 1
            out[written : written + dst_left] = bytes([val]) * dst_left
            written += dst_left
        else:
            raise OodleError(f"Bilinmeyen büyük quantum başlığı: 0x{v:06X}")

    return bytes(out)
