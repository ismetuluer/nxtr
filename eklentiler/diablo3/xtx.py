"""NVIDIA Tegra XTX (DFvN / NVN) doku çözücü ve kodlayıcı.

Desteklenen NVN biçimleri:
- 0x01: R8_UNORM (1 BPP, font atlasları)
- 0x25: RGBA8_UNORM (4 BPP, UI dokuları)
- 0x42: BC1 / DXT1 (8 B/blok)
- 0x43: BC2 / DXT3 (16 B/blok)
- 0x44: BC3 / DXT5 (16 B/blok)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from PIL import Image

XTX_MAGIC = b"DFvN"
BLOCK_MAGIC = b"HBvN"

FMT_R8 = 0x01
FMT_RGBA8 = 0x25
FMT_BC1 = 0x42
FMT_BC2 = 0x43
FMT_BC3 = 0x44

# (bpp_or_block_bytes, block_w, block_h)
FORMAT_INFO: dict[int, tuple[int, int, int]] = {
    FMT_R8: (1, 1, 1),
    FMT_RGBA8: (4, 1, 1),
    FMT_BC1: (8, 4, 4),
    FMT_BC2: (16, 4, 4),
    FMT_BC3: (16, 4, 4),
}


@dataclass(frozen=True)
class XtxInfo:
    width: int
    height: int
    fmt: int
    mip_count: int
    data_offset: int
    data_size: int
    mip_offsets: tuple[int, ...]
    block_height_log2: int


def parse_xtx(blob: bytes) -> XtxInfo:
    """DFvN (XTX) başlığını ayrıştırır."""
    if len(blob) < 0xE0 or blob[:4] != XTX_MAGIC:
        raise ValueError("Geçerli DFvN (XTX) başlığı bulunamadı.")
    bh1 = 0x10
    if blob[bh1 : bh1 + 4] != BLOCK_MAGIC:
        raise ValueError("İlk HBvN bloğu bulunamadı.")
    info_off = bh1 + 0x24  # 0x34
    data_size, _align, w, h, _depth, _target, fmt, mip_count, _slice_sz = struct.unpack_from(
        "<QIIIIIIII", blob, info_off
    )
    mip_offs = struct.unpack_from("<17I", blob, info_off + 0x28)
    # layout_flag, block_height_log2 at 0x9c..0xa4
    bh_log2 = struct.unpack_from("<I", blob, 0xA0)[0]
    bh2 = blob.find(BLOCK_MAGIC, bh1 + 4)
    if bh2 == -1:
        raise ValueError("İkinci HBvN veri bloğu bulunamadı.")
    bh2_data_sz, bh2_data_rel = struct.unpack_from("<QQ", blob, bh2 + 8)
    data_off = bh2 + bh2_data_rel
    return XtxInfo(
        width=w,
        height=h,
        fmt=fmt,
        mip_count=max(1, mip_count),
        data_offset=data_off,
        data_size=int(bh2_data_sz or data_size),
        mip_offsets=mip_offs[: max(1, mip_count)],
        block_height_log2=min(4, max(0, bh_log2)),
    )


def _div_round_up(n: int, d: int) -> int:
    return (n + d - 1) // d


def _round_up(x: int, y: int) -> int:
    return ((x - 1) | (y - 1)) + 1 if x > 0 else 0


def _gob_block_height(height_in_blocks: int, max_log2: int = 4) -> int:
    """Tegra X1 GOB yükseklik bloğu (1, 2, 4, 8 veya 16 GOB)."""
    gobs = _div_round_up(height_in_blocks, 8)
    bh = 1 << max_log2
    while bh > 1 and (bh >> 1) >= gobs:
        bh >>= 1
    return bh


def _swizzle_core(
    width: int,
    height: int,
    bpp: int,
    block_height: int,
    src: bytes,
    to_linear: bool,
) -> bytes:
    """Tegra X1 block-linear (GOB 64x8) <-> doğrusal (linear) dönüşüm."""
    width_bytes = width * bpp
    gobs_x = _div_round_up(width_bytes, 64)
    gobs_y = _div_round_up(height, 8)
    bh = block_height
    gob_blocks_y = _div_round_up(gobs_y, bh)
    swizzled_size = gobs_x * gob_blocks_y * bh * 512
    linear_size = width_bytes * height

    dst = bytearray(linear_size if to_linear else swizzled_size)
    src_len = len(src)

    for y in range(height):
        gob_y = y >> 3
        in_gob_y = y & 7
        block_y = gob_y // bh
        in_block_y = gob_y % bh
        # GOB içindeki y bit dağılımı (Tegra X1 64x8 GOB)
        y_part = ((in_gob_y & 6) << 5) | ((in_gob_y & 1) << 4)
        row_lin = y * width_bytes

        for x in range(width):
            xb = x * bpp
            gob_x = xb >> 6
            in_gob_x = xb & 63
            gob_idx = (block_y * gobs_x + gob_x) * bh + in_block_y
            in_gob = ((in_gob_x & 32) << 3) | ((in_gob_x & 16) << 1) | (in_gob_x & 15) | y_part
            swiz_off = (gob_idx << 9) + in_gob
            lin_off = row_lin + xb
            if to_linear:
                if swiz_off + bpp <= src_len:
                    dst[lin_off : lin_off + bpp] = src[swiz_off : swiz_off + bpp]
            else:
                if swiz_off + bpp <= swizzled_size and lin_off + bpp <= src_len:
                    dst[swiz_off : swiz_off + bpp] = src[lin_off : lin_off + bpp]

    return bytes(dst)


def deswizzle_surface(data: bytes, width: int, height: int, fmt: int, max_bh_log2: int = 4) -> bytes:
    """Tegra X1 block-linear yüzeyi doğrusal (linear) baytlara çevirir."""
    bpp, bw, bh_px = FORMAT_INFO[fmt]
    w_blk = _div_round_up(width, bw)
    h_blk = _div_round_up(height, bh_px)
    block_h = _gob_block_height(h_blk, max_bh_log2)
    return _swizzle_core(w_blk, h_blk, bpp, block_h, data, to_linear=True)


def swizzle_surface(linear: bytes, width: int, height: int, fmt: int, max_bh_log2: int = 4) -> bytes:
    """Doğrusal (linear) baytları Tegra X1 block-linear düzene çevirir."""
    bpp, bw, bh_px = FORMAT_INFO[fmt]
    w_blk = _div_round_up(width, bw)
    h_blk = _div_round_up(height, bh_px)
    block_h = _gob_block_height(h_blk, max_bh_log2)
    return _swizzle_core(w_blk, h_blk, bpp, block_h, linear, to_linear=False)


def _decode_rgb565(c: int) -> tuple[int, int, int]:
    r = ((c >> 11) & 31) * 255 // 31
    g = ((c >> 5) & 63) * 255 // 63
    b = (c & 31) * 255 // 31
    return r, g, b


def _encode_rgb565(r: int, g: int, b: int) -> int:
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def _decode_bc1_color_block(block: bytes) -> list[tuple[int, int, int]]:
    c0, c1, bits = struct.unpack_from("<HHI", block, 0)
    r0, g0, b0 = _decode_rgb565(c0)
    r1, g1, b1 = _decode_rgb565(c1)
    pal = [
        (r0, g0, b0),
        (r1, g1, b1),
        ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3),
        ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3),
    ]
    return [pal[(bits >> (2 * i)) & 3] for i in range(16)]


def decode_bc3_to_rgba(linear: bytes, width: int, height: int) -> bytes:
    """Saf Python BC3 (DXT5) -> RGBA8 çözücü."""
    out = bytearray(width * height * 4)
    bx_cnt = _div_round_up(width, 4)
    by_cnt = _div_round_up(height, 4)
    pos = 0
    for by in range(by_cnt):
        for bx in range(bx_cnt):
            a0, a1 = linear[pos], linear[pos + 1]
            abits = int.from_bytes(linear[pos + 2 : pos + 8], "little")
            if a0 > a1:
                apal = [
                    a0,
                    a1,
                    (6 * a0 + a1) // 7,
                    (5 * a0 + 2 * a1) // 7,
                    (4 * a0 + 3 * a1) // 7,
                    (3 * a0 + 4 * a1) // 7,
                    (2 * a0 + 5 * a1) // 7,
                    (a0 + 6 * a1) // 7,
                ]
            else:
                apal = [
                    a0,
                    a1,
                    (4 * a0 + a1) // 5,
                    (3 * a0 + 2 * a1) // 5,
                    (2 * a0 + 3 * a1) // 5,
                    (a0 + 4 * a1) // 5,
                    0,
                    255,
                ]
            cols = _decode_bc1_color_block(linear[pos + 8 : pos + 16])
            pos += 16
            for i in range(16):
                px = bx * 4 + (i & 3)
                py = by * 4 + (i >> 2)
                if px < width and py < height:
                    r, g, b = cols[i]
                    a = apal[(abits >> (3 * i)) & 7]
                    dst = (py * width + px) * 4
                    out[dst] = r
                    out[dst + 1] = g
                    out[dst + 2] = b
                    out[dst + 3] = a
    return bytes(out)


def decode_bc2_to_rgba(linear: bytes, width: int, height: int) -> bytes:
    """Saf Python BC2 (DXT3) -> RGBA8 çözücü."""
    out = bytearray(width * height * 4)
    bx_cnt = _div_round_up(width, 4)
    by_cnt = _div_round_up(height, 4)
    pos = 0
    for by in range(by_cnt):
        for bx in range(bx_cnt):
            abits = int.from_bytes(linear[pos : pos + 8], "little")
            cols = _decode_bc1_color_block(linear[pos + 8 : pos + 16])
            pos += 16
            for i in range(16):
                px = bx * 4 + (i & 3)
                py = by * 4 + (i >> 2)
                if px < width and py < height:
                    r, g, b = cols[i]
                    a = ((abits >> (4 * i)) & 0xF) * 17
                    dst = (py * width + px) * 4
                    out[dst] = r
                    out[dst + 1] = g
                    out[dst + 2] = b
                    out[dst + 3] = a
    return bytes(out)


def _encode_bc1_color_block(pixels: list[tuple[int, int, int]]) -> bytes:
    # Bounding-box uç renkleri
    min_r = min(p[0] for p in pixels)
    min_g = min(p[1] for p in pixels)
    min_b = min(p[2] for p in pixels)
    max_r = max(p[0] for p in pixels)
    max_g = max(p[1] for p in pixels)
    max_b = max(p[2] for p in pixels)
    c0 = _encode_rgb565(max_r, max_g, max_b)
    c1 = _encode_rgb565(min_r, min_g, min_b)
    if c0 < c1:
        c0, c1 = c1, c0
    r0, g0, b0 = _decode_rgb565(c0)
    r1, g1, b1 = _decode_rgb565(c1)
    pal = [
        (r0, g0, b0),
        (r1, g1, b1),
        ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3),
        ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3),
    ]
    bits = 0
    for i, (r, g, b) in enumerate(pixels):
        best_idx = 0
        best_d = 1 << 30
        for idx, (pr, pg, pb) in enumerate(pal):
            d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
            if d < best_d:
                best_d = d
                best_idx = idx
        bits |= best_idx << (2 * i)
    return struct.pack("<HHI", c0, c1, bits)


def encode_rgba_to_bc3(rgba: bytes, width: int, height: int) -> bytes:
    """Saf Python RGBA8 -> BC3 (DXT5) kodlayıcı."""
    bx_cnt = _div_round_up(width, 4)
    by_cnt = _div_round_up(height, 4)
    out = bytearray()
    for by in range(by_cnt):
        for bx in range(bx_cnt):
            cols: list[tuple[int, int, int]] = []
            alphas: list[int] = []
            for dy in range(4):
                py = min(height - 1, by * 4 + dy)
                for dx in range(4):
                    px = min(width - 1, bx * 4 + dx)
                    off = (py * width + px) * 4
                    cols.append((rgba[off], rgba[off + 1], rgba[off + 2]))
                    alphas.append(rgba[off + 3])
            a0 = max(alphas)
            a1 = min(alphas)
            if a0 == a1:
                out.extend(bytes([a0, a1, 0, 0, 0, 0, 0, 0]))
            else:
                apal = [
                    a0,
                    a1,
                    (6 * a0 + a1) // 7,
                    (5 * a0 + 2 * a1) // 7,
                    (4 * a0 + 3 * a1) // 7,
                    (3 * a0 + 4 * a1) // 7,
                    (2 * a0 + 5 * a1) // 7,
                    (a0 + 6 * a1) // 7,
                ]
                abits = 0
                for i, a in enumerate(alphas):
                    best_idx = min(range(8), key=lambda k: abs(a - apal[k]))
                    abits |= best_idx << (3 * i)
                out.append(a0)
                out.append(a1)
                out.extend(abits.to_bytes(6, "little"))
            out.extend(_encode_bc1_color_block(cols))
    return bytes(out)


def encode_rgba_to_bc2(rgba: bytes, width: int, height: int) -> bytes:
    """Saf Python RGBA8 -> BC2 (DXT3) kodlayıcı."""
    bx_cnt = _div_round_up(width, 4)
    by_cnt = _div_round_up(height, 4)
    out = bytearray()
    for by in range(by_cnt):
        for bx in range(bx_cnt):
            cols: list[tuple[int, int, int]] = []
            abits = 0
            idx = 0
            for dy in range(4):
                py = min(height - 1, by * 4 + dy)
                for dx in range(4):
                    px = min(width - 1, bx * 4 + dx)
                    off = (py * width + px) * 4
                    cols.append((rgba[off], rgba[off + 1], rgba[off + 2]))
                    abits |= ((rgba[off + 3] + 8) // 17) << (4 * idx)
                    idx += 1
            out.extend(abits.to_bytes(8, "little"))
            out.extend(_encode_bc1_color_block(cols))
    return bytes(out)


def decode_xtx_image(blob: bytes) -> Image.Image:
    """DFvN (XTX) verisini Pillow Image'a (L veya RGBA) çözer."""
    info = parse_xtx(blob)
    mip0 = blob[info.data_offset : info.data_offset + info.data_size]
    linear = deswizzle_surface(mip0, info.width, info.height, info.fmt, info.block_height_log2)
    if info.fmt == FMT_R8:
        return Image.frombytes("L", (info.width, info.height), linear)
    if info.fmt == FMT_RGBA8:
        return Image.frombytes("RGBA", (info.width, info.height), linear)
    if info.fmt == FMT_BC3:
        rgba = decode_bc3_to_rgba(linear, info.width, info.height)
        return Image.frombytes("RGBA", (info.width, info.height), rgba)
    if info.fmt == FMT_BC2:
        rgba = decode_bc2_to_rgba(linear, info.width, info.height)
        return Image.frombytes("RGBA", (info.width, info.height), rgba)
    raise ValueError(f"Desteklenmeyen XTX doku biçimi: {info.fmt:#x}")


def build_xtx_r8(img_l: Image.Image, template_xtx: bytes) -> bytes:
    """8-bit gri tonlamalı (L) görüntüyü şablon DFvN başlığıyla yeni R8 XTX bloğuna sarar."""
    w, h = img_l.size
    linear = img_l.convert("L").tobytes()
    info = parse_xtx(template_xtx)
    swiz = swizzle_surface(linear, w, h, FMT_R8, info.block_height_log2)
    # 0x200 baytlık başlığı ve varsa sondaki EOF bloğunu şablondan koru
    hdr = bytearray(template_xtx[: info.data_offset])
    tail = template_xtx[info.data_offset + info.data_size :]
    struct.pack_into("<Q", hdr, 0x34, len(swiz))
    struct.pack_into("<II", hdr, 0x40, w, h)
    struct.pack_into("<I", hdr, 0x58, len(swiz))
    bh2 = hdr.find(BLOCK_MAGIC, 0x14)
    struct.pack_into("<Q", hdr, bh2 + 8, len(swiz))
    return bytes(hdr) + swiz + tail


def replace_xtx_rgba(template_xtx: bytes, img_rgba: Image.Image) -> bytes:
    """Mevcut DFvN (XTX) şablonunun tüm mip seviyelerini yeni RGBA görüntüyle yeniden kodlar."""
    info = parse_xtx(template_xtx)
    base_img = img_rgba.convert("RGBA")
    if base_img.size != (info.width, info.height):
        base_img = base_img.resize((info.width, info.height), Image.Resampling.LANCZOS)

    out = bytearray(template_xtx)
    for m in range(info.mip_count):
        mw = max(1, info.width >> m)
        mh = max(1, info.height >> m)
        m_img = base_img if m == 0 else base_img.resize((mw, mh), Image.Resampling.LANCZOS)
        rgba = m_img.tobytes()
        if info.fmt == FMT_RGBA8:
            linear = rgba
        elif info.fmt == FMT_BC3:
            linear = encode_rgba_to_bc3(rgba, mw, mh)
        elif info.fmt == FMT_BC2:
            linear = encode_rgba_to_bc2(rgba, mw, mh)
        else:
            raise ValueError(f"Geri yazma için desteklenmeyen XTX biçimi: {info.fmt:#x}")
        swiz = swizzle_surface(linear, mw, mh, info.fmt, info.block_height_log2)
        moff = info.data_offset + info.mip_offsets[m]
        end = min(len(out), moff + len(swiz))
        out[moff:end] = swiz[: end - moff]
    return bytes(out)
