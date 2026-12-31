"""Vanillaware Switch FTEX / FTX0 / .tex (NVN) doku okuyucu ve yazıcı.

Desteklenen biçimler:
- `0x49` (73): BC4 UNORM (tek kanal, 8 bayt / 4x4 blok — Font_4K/*.ftx)
- `0x4D` (77): BC7 UNORM (RGBA, 16 bayt / 4x4 blok — Help/*.ftx, GUI/*.ftx)

Piksel verisi Tegra X1 Block-Linear (GOB = 64x8 bayt) düzenindedir.
Değişiklik yapılmayan sayfalar bayt bayt korunur; değişen sayfalarda yalnızca
değişen 4x4 bloklar yeniden kodlanır.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from PIL import Image

from nxceviri.core.formats.base import FormatError

FTEX_MAGIC = b"FTEX"
FTX0_MAGIC = b"FTX0"
TEX_MAGIC = b".tex"
FEOC_MAGIC = b"FEOC"

FMT_BC4 = 0x49
FMT_BC7 = 0x4D


@dataclass(frozen=True)
class FtexPage:
    index: int
    name: str
    fmt: int
    width: int
    height: int
    mips: int
    data_offset: int
    data_size: int
    raw_ftx0_header: bytes
    raw_tex_header: bytes
    raw_pixels: bytes


@dataclass(frozen=True)
class FtexFile:
    raw: bytes
    header_size: int
    pages: tuple[FtexPage, ...]


def tegra_block_height(height_blocks: int) -> int:
    """Tegra X1 Block-Linear blok yüksekliği (GOB cinsinden, 1..16)."""
    gob_y = (height_blocks + 7) // 8
    if gob_y <= 1:
        return 1
    bh = 1 << (gob_y - 1).bit_length()
    return min(16, bh)


def _aligned_tegra_size(width_blocks: int, height_blocks: int, bpp: int, block_height: int) -> int:
    gobs_x = (width_blocks * bpp + 63) // 64
    gob_y = (height_blocks + 7) // 8
    blocks_y = (gob_y + block_height - 1) // block_height
    return gobs_x * blocks_y * block_height * 512


def _resolve_block_height(width_blocks: int, height_blocks: int, bpp: int, data_len: int) -> int:
    bh = tegra_block_height(height_blocks)
    if _aligned_tegra_size(width_blocks, height_blocks, bpp, bh) <= data_len:
        return bh
    for cand in (16, 8, 4, 2, 1):
        if _aligned_tegra_size(width_blocks, height_blocks, bpp, cand) <= data_len:
            return cand
    return 1


def deswizzle_tegra(data: bytes, width_blocks: int, height_blocks: int, bpp: int, block_height: int | None = None) -> bytes:
    """Tegra X1 Block-Linear veriyi doğrusal 4x4 blok sırasına açar."""
    bh = _resolve_block_height(width_blocks, height_blocks, bpp, len(data)) if block_height is None else block_height
    width_bytes = width_blocks * bpp
    gobs_x = (width_bytes + 63) // 64
    bh_bytes = bh * 512
    row_blocks_bytes = gobs_x * bh_bytes
    out = bytearray(width_bytes * height_blocks)

    for y in range(height_blocks):
        by = (y // 8) // bh
        gy = (y // 8) % bh
        ly = y % 8
        row_base = by * row_blocks_bytes + gy * 512
        out_row = y * width_bytes
        y_bits = ((ly & 6) << 5) | ((ly & 1) << 4)
        for gx in range(gobs_x):
            gob_off = row_base + gx * bh_bytes + y_bits
            for x16 in range(4):
                x_byte = gx * 64 + x16 * 16
                if x_byte >= width_bytes:
                    break
                n = min(16, width_bytes - x_byte)
                in_off = gob_off + ((x16 & 2) << 7) + ((x16 & 1) << 5)
                out[out_row + x_byte : out_row + x_byte + n] = data[in_off : in_off + n]
    return bytes(out)


def swizzle_tegra(
    linear: bytes,
    width_blocks: int,
    height_blocks: int,
    bpp: int,
    block_height: int | None = None,
    target_size: int | None = None,
) -> bytes:
    """Doğrusal 4x4 blok verisini Tegra X1 Block-Linear düzenine sarar."""
    bh = tegra_block_height(height_blocks) if block_height is None else block_height
    if target_size is not None:
        bh = _resolve_block_height(width_blocks, height_blocks, bpp, target_size)
    width_bytes = width_blocks * bpp
    gobs_x = (width_bytes + 63) // 64
    bh_bytes = bh * 512
    row_blocks_bytes = gobs_x * bh_bytes
    out_len = max(_aligned_tegra_size(width_blocks, height_blocks, bpp, bh), target_size or 0)
    out = bytearray(out_len)

    for y in range(height_blocks):
        by = (y // 8) // bh
        gy = (y // 8) % bh
        ly = y % 8
        row_base = by * row_blocks_bytes + gy * 512
        in_row = y * width_bytes
        y_bits = ((ly & 6) << 5) | ((ly & 1) << 4)
        for gx in range(gobs_x):
            gob_off = row_base + gx * bh_bytes + y_bits
            for x16 in range(4):
                x_byte = gx * 64 + x16 * 16
                if x_byte >= width_bytes:
                    break
                n = min(16, width_bytes - x_byte)
                out_off = gob_off + ((x16 & 2) << 7) + ((x16 & 1) << 5)
                out[out_off : out_off + n] = linear[in_row + x_byte : in_row + x_byte + n]
    return bytes(out[:target_size] if target_size is not None else out)


# --- Saf Python BC4 (ATI1) çözücü ve kodlayıcı ---


def decode_bc4_linear(linear: bytes, width: int, height: int) -> Image.Image:
    """Doğrusal BC4 bloklarını gri tonlamalı ('L') görüntüye çözer."""
    bw = (width + 3) // 4
    bh = (height + 3) // 4
    out = bytearray(width * height)
    pos = 0
    for by in range(bh):
        py0 = by * 4
        for bx in range(bw):
            r0 = linear[pos]
            r1 = linear[pos + 1]
            bits = int.from_bytes(linear[pos + 2 : pos + 8], "little")
            pos += 8
            if r0 > r1:
                pal = (
                    r0,
                    r1,
                    (6 * r0 + 1 * r1) // 7,
                    (5 * r0 + 2 * r1) // 7,
                    (4 * r0 + 3 * r1) // 7,
                    (3 * r0 + 4 * r1) // 7,
                    (2 * r0 + 5 * r1) // 7,
                    (1 * r0 + 6 * r1) // 7,
                )
            else:
                pal = (
                    r0,
                    r1,
                    (4 * r0 + 1 * r1) // 5,
                    (3 * r0 + 2 * r1) // 5,
                    (2 * r0 + 3 * r1) // 5,
                    (1 * r0 + 4 * r1) // 5,
                    0,
                    255,
                )
            px0 = bx * 4
            for dy in range(4):
                y = py0 + dy
                if y >= height:
                    bits >>= 12
                    continue
                row_off = y * width + px0
                for dx in range(4):
                    idx = bits & 7
                    bits >>= 3
                    if px0 + dx < width:
                        out[row_off + dx] = pal[idx]
    return Image.frombytes("L", (width, height), bytes(out))


def _encode_bc4_block(vals: list[int]) -> bytes:
    lo = min(vals)
    hi = max(vals)
    if lo == hi:
        return bytes((hi, lo, 0, 0, 0, 0, 0, 0))
    # 8-seviyeli aradeğerleme (r0 > r1)
    r0, r1 = hi, lo
    pal = (
        r0,
        r1,
        (6 * r0 + 1 * r1) // 7,
        (5 * r0 + 2 * r1) // 7,
        (4 * r0 + 3 * r1) // 7,
        (3 * r0 + 4 * r1) // 7,
        (2 * r0 + 5 * r1) // 7,
        (1 * r0 + 6 * r1) // 7,
    )
    bits = 0
    for i, v in enumerate(vals):
        best_idx = 0
        best_err = abs(v - pal[0])
        for j in range(1, 8):
            err = abs(v - pal[j])
            if err < best_err:
                best_err = err
                best_idx = j
        bits |= best_idx << (i * 3)
    return bytes((r0, r1)) + bits.to_bytes(6, "little")


def encode_bc4_linear(img: Image.Image, base_linear: bytes | None = None, dirty_blocks: set[tuple[int, int]] | None = None) -> bytes:
    """Gri tonlamalı görüntüyü doğrusal BC4 bloklarına kodlar."""
    gray = img.convert("L")
    w, h = gray.size
    px = gray.tobytes()
    bw = (w + 3) // 4
    bh = (h + 3) // 4
    out = bytearray(base_linear) if (base_linear is not None and len(base_linear) == bw * bh * 8) else bytearray(bw * bh * 8)
    for by in range(bh):
        py0 = by * 4
        for bx in range(bw):
            if dirty_blocks is not None and (bx, by) not in dirty_blocks:
                continue
            vals = [0] * 16
            px0 = bx * 4
            k = 0
            for dy in range(4):
                y = min(py0 + dy, h - 1)
                row_off = y * w
                for dx in range(4):
                    x = min(px0 + dx, w - 1)
                    vals[k] = px[row_off + x]
                    k += 1
            off = (by * bw + bx) * 8
            out[off : off + 8] = _encode_bc4_block(vals)
    return bytes(out)


def encode_bc4_swizzled(img: Image.Image, target_size: int | None = None) -> bytes:
    bw = (img.width + 3) // 4
    bh = (img.height + 3) // 4
    lin = encode_bc4_linear(img)
    return swizzle_tegra(lin, bw, bh, 8, target_size=target_size)


# --- BC7 çözücü ve saf Python Mode 6 kodlayıcı ---


def decode_bc7_linear(linear: bytes, width: int, height: int) -> Image.Image:
    """Doğrusal BC7 bloklarını RGBA görüntüsüne çözer (`texture2ddecoder` ile)."""
    import texture2ddecoder

    bgra = texture2ddecoder.decode_bc7(linear, width, height)
    return Image.frombytes("RGBA", (width, height), bgra, "raw", "BGRA")


_BC7_WEIGHTS4 = (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)


def _encode_bc7_mode6_block(rgba_pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Tek bir 4x4 RGBA bloğunu BC7 Mode 6 (7-bit RGBA + 1 p-bit, 4-bit indeks) ile kodlar.

    Mode 6 bit düzeni (128 bit, küçük sonlu):
    - bit 0..6: 0b1000000 (mode 6 = 0x40, 7 bit)
    - bit 7..20: R0 (7 bit), R1 (7 bit)
    - bit 21..34: G0 (7 bit), G1 (7 bit)
    - bit 35..48: B0 (7 bit), B1 (7 bit)
    - bit 49..62: A0 (7 bit), A1 (7 bit)
    - bit 63: P0 (1 bit), bit 64: P1 (1 bit)
    - bit 65..127: 16 piksel indeksi (piksel 0 = 3 bit, piksel 1..15 = 4 bit)
    """
    # Uç noktaları kanal bazında min/max (luma + alfa uçlarına göre sıralı) seç
    mins = [min(p[c] for p in rgba_pixels) for c in range(4)]
    maxs = [max(p[c] for p in rgba_pixels) for c in range(4)]

    # Sabit renkli blok: hızlı yol
    if mins == maxs:
        ep = [v >> 1 for v in mins]
        pbit = mins[0] & 1
        bits = 0x40
        shift = 7
        for c in range(4):
            bits |= (ep[c] << shift) | (ep[c] << (shift + 7))
            shift += 14
        bits |= (pbit << 63) | (pbit << 64)
        return bits.to_bytes(16, "little")

    # En uzak iki pikseli uç nokta seç (PCA yerine hızlı ve temiz 2-uç seçimi)
    p_lo = min(rgba_pixels, key=lambda p: p[0] * 3 + p[1] * 6 + p[2] + p[3] * 2)
    p_hi = max(rgba_pixels, key=lambda p: p[0] * 3 + p[1] * 6 + p[2] + p[3] * 2)

    e0 = [c >> 1 for c in p_lo]
    e1 = [c >> 1 for c in p_hi]
    p0 = (p_lo[0] + p_lo[1] + p_lo[2] + p_lo[3]) & 1
    p1 = (p_hi[0] + p_hi[1] + p_hi[2] + p_hi[3]) & 1

    c0 = [(e0[c] << 1) | p0 for c in range(4)]
    c1 = [(e1[c] << 1) | p1 for c in range(4)]

    # 16 ara renk paleti
    pal = [
        tuple(((64 - w) * c0[ch] + w * c1[ch] + 32) >> 6 for ch in range(4))
        for w in _BC7_WEIGHTS4
    ]

    idxs = [0] * 16
    for i, px in enumerate(rgba_pixels):
        best_i = 0
        best_d = 10**9
        pr, pg, pb, pa = px
        for j, (qr, qg, qb, qa) in enumerate(pal):
            dr = pr - qr
            dg = pg - qg
            db = pb - qb
            da = pa - qa
            d = dr * dr + dg * dg + db * db + da * da * 2
            if d < best_d:
                best_d = d
                best_i = j
        idxs[i] = best_i

    # Anchor piksel 0'ın MSB'si 0 olmalı (0..7); değilse uç noktaları ve indeksleri çevir
    if idxs[0] >= 8:
        e0, e1 = e1, e0
        p0, p1 = p1, p0
        idxs = [15 - x for x in idxs]

    bits = 0x40  # mode 6 (bit 6 = 1)
    shift = 7
    for c in range(4):
        bits |= (e0[c] << shift) | (e1[c] << (shift + 7))
        shift += 14
    bits |= (p0 << 63) | (p1 << 64)
    # Piksel 0: 3 bit (bit 65..67), Piksel 1..15: 4'er bit (bit 68..127)
    bits |= (idxs[0] & 7) << 65
    pos = 68
    for i in range(1, 16):
        bits |= (idxs[i] & 15) << pos
        pos += 4
    return bits.to_bytes(16, "little")


def encode_bc7_linear(
    img: Image.Image,
    base_linear: bytes | None = None,
    orig_img: Image.Image | None = None,
) -> bytes:
    """RGBA görüntüyü doğrusal BC7 Mode 6 bloklarına kodlar.

    `base_linear` ve `orig_img` verilirse yalnızca pikseli değişen 4x4 bloklar
    yeniden kodlanır; geri kalan bloklar orijinal BC7 baytlarıyla korunur.
    """
    rgba = img.convert("RGBA")
    w, h = rgba.size
    bw = (w + 3) // 4
    bh = (h + 3) // 4
    px = rgba.tobytes()
    orig_px = orig_img.convert("RGBA").tobytes() if (orig_img is not None and orig_img.size == (w, h)) else None
    use_base = base_linear is not None and len(base_linear) == bw * bh * 16 and orig_px is not None
    out = bytearray(base_linear) if use_base else bytearray(bw * bh * 16)

    for by in range(bh):
        py0 = by * 4
        for bx in range(bw):
            px0 = bx * 4
            changed = not use_base
            block_px: list[tuple[int, int, int, int]] = []
            for dy in range(4):
                y = min(py0 + dy, h - 1)
                row_off = y * w * 4
                for dx in range(4):
                    x = min(px0 + dx, w - 1)
                    o = row_off + x * 4
                    p = (px[o], px[o + 1], px[o + 2], px[o + 3])
                    block_px.append(p)
                    if not changed and orig_px is not None:
                        if px[o : o + 4] != orig_px[o : o + 4]:
                            changed = True
            if changed:
                off = (by * bw + bx) * 16
                out[off : off + 16] = _encode_bc7_mode6_block(block_px)
    return bytes(out)


def encode_bc7_swizzled(
    img: Image.Image,
    base_swizzled: bytes | None = None,
    orig_img: Image.Image | None = None,
    target_size: int | None = None,
) -> bytes:
    bw = (img.width + 3) // 4
    bh = (img.height + 3) // 4
    base_lin = deswizzle_tegra(base_swizzled, bw, bh, 16) if base_swizzled is not None else None
    lin = encode_bc7_linear(img, base_linear=base_lin, orig_img=orig_img)
    return swizzle_tegra(lin, bw, bh, 16, target_size=target_size)


# --- FTEX kapsayıcı okuyucu ve yazıcı ---


def parse_ftex(data: bytes) -> FtexFile:
    if len(data) < 0x90 or not data.startswith(FTEX_MAGIC):
        raise FormatError("FTEX dosyası değil veya kesik.")
    data_size, header_size, tex_count = struct.unpack_from("<III", data, 4)
    if header_size < 0x20 or header_size + data_size > len(data):
        raise FormatError("FTEX başlığı dosya boyutuyla uyuşmuyor.")
    pages: list[FtexPage] = []
    off = header_size
    for idx in range(tex_count):
        entry_off = 0x20 + idx * 0x30
        if entry_off + 0x30 <= header_size:
            name = data[entry_off : entry_off + 32].split(b"\0", 1)[0].decode("ascii", "replace")
        else:
            name = f"page_{idx:02d}.nvt"
        if off + 0x40 > len(data) or data[off : off + 4] != FTX0_MAGIC:
            raise FormatError(f"FTEX sayfa {idx} FTX0 başlığı bozuk.")
        ftx0_sz, ftx0_hdr_sz = struct.unpack_from("<II", data, off + 4)
        if ftx0_hdr_sz < 0x40 or off + ftx0_hdr_sz + ftx0_sz > len(data):
            raise FormatError(f"FTEX sayfa {idx} boyutu dosyanın dışına taşıyor.")
        raw_ftx0 = data[off : off + ftx0_hdr_sz]
        tex_off = off + ftx0_hdr_sz
        if data[tex_off : tex_off + 4] != TEX_MAGIC:
            raise FormatError(f"FTEX sayfa {idx} .tex imzası yok.")
        fmt, _arr, w, h, _depth, mips, d_off, d_sz = struct.unpack_from("<IIIIIIII", data, tex_off + 4)
        raw_tex_hdr = data[tex_off : tex_off + d_off]
        raw_pixels = data[tex_off + d_off : tex_off + d_off + d_sz]
        pages.append(
            FtexPage(
                index=idx,
                name=name,
                fmt=fmt,
                width=w,
                height=h,
                mips=mips,
                data_offset=d_off,
                data_size=d_sz,
                raw_ftx0_header=raw_ftx0,
                raw_tex_header=raw_tex_hdr,
                raw_pixels=raw_pixels,
            )
        )
        off += ftx0_hdr_sz + ftx0_sz
    return FtexFile(raw=data, header_size=header_size, pages=tuple(pages))


def decode_page(page: FtexPage) -> Image.Image:
    bw = (page.width + 3) // 4
    bh = (page.height + 3) // 4
    if page.fmt == FMT_BC4:
        lin = deswizzle_tegra(page.raw_pixels, bw, bh, 8)
        return decode_bc4_linear(lin, page.width, page.height).convert("RGBA")
    if page.fmt == FMT_BC7:
        lin = deswizzle_tegra(page.raw_pixels, bw, bh, 16)
        return decode_bc7_linear(lin, page.width, page.height)
    raise FormatError(f"Desteklenmeyen FTEX doku biçimi: {page.fmt:#x}")


def build_ftex(ftex: FtexFile, replaced_pixels: dict[int, bytes]) -> bytes:
    """Yalnızca `replaced_pixels` içindeki sayfaların piksel verisini değiştirir; aksi halde bayt bayt aynı."""
    if not replaced_pixels:
        return ftex.raw
    out = bytearray(ftex.raw)
    off = ftex.header_size
    for page in ftex.pages:
        ftx0_sz = struct.unpack_from("<I", ftex.raw, off + 4)[0]
        ftx0_hdr_sz = len(page.raw_ftx0_header)
        if page.index in replaced_pixels:
            new_pix = replaced_pixels[page.index]
            if len(new_pix) != len(page.raw_pixels):
                raise FormatError(
                    f"FTEX sayfa {page.index} piksel boyutu uyuşmuyor ({len(new_pix)} != {len(page.raw_pixels)})."
                )
            pix_start = off + ftx0_hdr_sz + page.data_offset
            out[pix_start : pix_start + len(new_pix)] = new_pix
        off += ftx0_hdr_sz + ftx0_sz
    return bytes(out)
