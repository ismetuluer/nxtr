"""Koei Tecmo G1N (_N1G0000) 4-bit bitmap font okuyucu ve Türkçe glif yamacısı.

FOT_SEURATPRO_B.g1n, FOT_SEURATPRO_EB.g1n ve FOT_SEURATPRO_JP.g1n fontlarında
ç, ı, ö, ü, Ç, Ö, Ü, â, î, û, Â, Î, Û yerleşiktir; eksik 5 Türkçe harf (ğ, Ğ, İ, ş, Ş)
fontun kendi g, G, I, i, s, S, ç, Ç gliflerinden 4-bit (high-nibble-first) düzeyde türetilerek
tablonun sonuna eklenir.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from PIL import Image, ImageDraw

from nxceviri.core.formats.base import FormatError

G1N_MAGIC = b"_N1G0000"
FONT_MEMBERS: tuple[str, ...] = (
    "ui/font/FOT_SEURATPRO_B.g1n",
    "ui/font/FOT_SEURATPRO_EB.g1n",
    "ui/font/FOT_SEURATPRO_JP.g1n",
)
TARGET_CHARS: tuple[str, ...] = ("ğ", "Ğ", "İ", "ş", "Ş")


@dataclass(frozen=True)
class G1nInfo:
    total_size: int
    pal_end: int
    pal_count: int
    glyph_data_off: int
    tbl_off: int
    meta_off: int
    glyph_count: int
    cell_h: int
    cell_bytes: int
    cmap: tuple[int, ...]

    def has_char(self, ch: str) -> bool:
        cp = ord(ch)
        return 0 <= cp < 65536 and self.cmap[cp] != 0


def inspect_g1n(data: bytes) -> G1nInfo:
    if len(data) < 0x20070 or data[:8] != G1N_MAGIC:
        raise FormatError("Geçerli bir G1N (_N1G0000) font dosyası değil.")
    total_sz, pal_end, pal_cnt, glyph_data_off, _u1, _u2, tbl_off = struct.unpack_from("<7I", data, 8)
    meta_off = tbl_off + 65536 * 2
    meta_sz = glyph_data_off - meta_off
    if meta_sz <= 0 or meta_sz % 12 != 0:
        raise FormatError(f"G1N metrik tablosu beklenmeyen boyutta ({meta_sz}).")
    glyph_count = meta_sz // 12
    cmap = struct.unpack_from("<65536H", data, tbl_off)
    # İlk glifin yüksekliği ve iki glif arasındaki ofset farkı hücre boyutunu verir
    _w0, h0, *_rest0, off0 = struct.unpack_from("<8BI", data, meta_off)
    if glyph_count >= 2:
        _w1, _h1, *_rest1, off1 = struct.unpack_from("<8BI", data, meta_off + 12)
        cell_bytes = off1 - off0
    else:
        cell_bytes = h0 * ((h0 + 1) // 2)
    return G1nInfo(
        total_size=total_sz,
        pal_end=pal_end,
        pal_count=pal_cnt,
        glyph_data_off=glyph_data_off,
        tbl_off=tbl_off,
        meta_off=meta_off,
        glyph_count=glyph_count,
        cell_h=h0,
        cell_bytes=cell_bytes,
        cmap=cmap,
    )


def _read_glyph_grid(data: bytes, info: G1nInfo, gid: int) -> tuple[tuple[int, ...], list[list[int]]]:
    rec = struct.unpack_from("<8BI", data, info.meta_off + gid * 12)
    w, h = rec[0], rec[1]
    goff = rec[8]
    stride = (w + 1) // 2
    raw = data[info.glyph_data_off + goff : info.glyph_data_off + goff + stride * h]
    grid: list[list[int]] = [[0] * w for _ in range(h)]
    for y in range(h):
        row_base = y * stride
        for x in range(w):
            b = raw[row_base + (x // 2)]
            grid[y][x] = (b >> 4) if (x % 2 == 0) else (b & 0xF)
    return rec, grid


def _encode_glyph_grid(grid: list[list[int]], w: int, h: int, cell_bytes: int) -> bytes:
    stride = (w + 1) // 2
    buf = bytearray(cell_bytes)
    for y in range(h):
        row = grid[y]
        row_base = y * stride
        for x in range(w):
            v = max(0, min(15, row[x]))
            bi = row_base + (x // 2)
            if x % 2 == 0:
                buf[bi] = (buf[bi] & 0x0F) | (v << 4)
            else:
                buf[bi] = (buf[bi] & 0xF0) | v
    return bytes(buf)


def _ink_bbox(grid: list[list[int]], thresh: int = 3) -> tuple[int, int, int, int] | None:
    h = len(grid)
    w = len(grid[0]) if h else 0
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            if grid[y][x] >= thresh:
                x0 = min(x0, x)
                x1 = max(x1, x)
                y0 = min(y0, y)
                y1 = max(y1, y)
    if x1 < x0:
        return None
    return (x0, y0, x1, y1)


def _extract_region(grid: list[list[int]], x0: int, y0: int, x1: int, y1: int) -> list[list[int]]:
    return [[grid[y][x] for x in range(x0, x1 + 1)] for y in range(y0, y1 + 1)]


def _blit_max(dst: list[list[int]], src: list[list[int]], ox: int, oy: int) -> None:
    dh = len(dst)
    dw = len(dst[0]) if dh else 0
    sh = len(src)
    sw = len(src[0]) if sh else 0
    for y in range(sh):
        ty = oy + y
        if 0 <= ty < dh:
            for x in range(sw):
                tx = ox + x
                if 0 <= tx < dw and src[y][x] > dst[ty][tx]:
                    dst[ty][tx] = src[y][x]


def _extract_i_dot(
    i_grid: list[list[int]],
    dotless_grid: list[list[int]] | None = None,
) -> list[list[int]] | None:
    """'i' harfinin üstündeki noktayı çıkarır (anti-aliasing ile gövdeye bağlı olsa bile)."""
    h = len(i_grid)
    w = len(i_grid[0]) if h else 0
    row_max = [max(row) if row else 0 for row in i_grid]
    y0 = next((y for y, m in enumerate(row_max) if m >= 3), None)
    if y0 is None:
        return None
    # Eğer noktasız 'ı' varsa, gövde başlangıcının üstü doğrudan noktadır
    if dotless_grid is not None:
        stem_top = next(
            (y for y, row in enumerate(dotless_grid) if row and max(row) >= 12),
            None,
        )
        if stem_top is not None and stem_top > y0 + 2:
            y1 = stem_top - 2
            # Alt kenardaki düşük anti-alias satırını kırp
            while y1 > y0 and row_max[y1] < 6:
                y1 -= 1
            x0, x1 = w, -1
            for y in range(y0, y1 + 1):
                for x in range(w):
                    if i_grid[y][x] >= 3:
                        x0 = min(x0, x)
                        x1 = max(x1, x)
            if x1 >= x0:
                return _extract_region(i_grid, x0, y0, x1, y1)
    # Yedek: tamamen boş satırla ayrılan üst parça
    row_has = [m >= 3 for m in row_max]
    y1 = y0
    while y1 + 1 < h and row_has[y1 + 1]:
        y1 += 1
    if y1 >= h // 2:
        return None
    x0, x1 = w, -1
    for y in range(y0, y1 + 1):
        for x in range(w):
            if i_grid[y][x] >= 3:
                x0 = min(x0, x)
                x1 = max(x1, x)
    if x1 < x0:
        return None
    return _extract_region(i_grid, x0, y0, x1, y1)


def _clean_dotless_i(grid: list[list[int]]) -> tuple[list[list[int]], bool]:
    """Orijinal 'ı' (U+0131) glifinin altındaki (y >= 35) artık pikselleri temizler."""
    h = len(grid)
    w = len(grid[0]) if h else 0
    # Gövde ana bloğunun bittiği ilk boş satırı bul; altındaki her şeyi sıfırla
    out = [row[:] for row in grid]
    in_stem = False
    stem_end = h
    for y in range(h):
        has_ink = any(v >= 3 for v in out[y])
        if has_ink and not in_stem:
            in_stem = True
        elif not has_ink and in_stem:
            stem_end = y
            break
    cleaned = False
    for y in range(stem_end, h):
        for x in range(w):
            if out[y][x] != 0:
                out[y][x] = 0
                cleaned = True
    return out, cleaned


def _extract_cedilla(c_grid: list[list[int]], base_bottom: int) -> list[list[int]] | None:
    """'ç'/'Ç' harfinin taban çizgisi altındaki çengelini çıkarır."""
    h = len(c_grid)
    w = len(c_grid[0]) if h else 0
    y_start = min(h - 1, base_bottom + 1)
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(y_start, h):
        for x in range(w):
            if c_grid[y][x] >= 3:
                x0 = min(x0, x)
                x1 = max(x1, x)
                y0 = min(y0, y)
                y1 = max(y1, y)
    if x1 < x0:
        return None
    return _extract_region(c_grid, x0, y0, x1, y1)


def _draw_breve(width: int, height: int) -> list[list[int]]:
    """4× süper-örnekleme ile yumuşak (SeuratPro yuvarlak uçlu) breve kavis maskesi çizer."""
    scale = 4
    sw, sh = width * scale, height * scale
    im = Image.new("L", (sw, sh), 0)
    draw = ImageDraw.Draw(im)
    # Kalın yuvarlak uçlu alt yay (U şeklinde)
    stroke = max(2 * scale, round(height * 0.44 * scale))
    pad = stroke // 2 + 1
    draw.arc(
        [pad, -sh + pad, sw - pad - 1, sh - pad - 1],
        start=18,
        end=162,
        fill=255,
        width=stroke,
    )
    small = im.resize((width, height), Image.Resampling.LANCZOS)
    px = small.load()
    assert px is not None
    return [[min(15, (int(px[x, y]) + 8) // 17) for x in range(width)] for y in range(height)]


def _shift_down(grid: list[list[int]], dy: int) -> list[list[int]]:
    if dy <= 0:
        return [row[:] for row in grid]
    h = len(grid)
    w = len(grid[0]) if h else 0
    out = [[0] * w for _ in range(h)]
    for y in range(h - dy):
        out[y + dy] = grid[y][:]
    return out


def patch_g1n_font(data: bytes) -> tuple[bytes, list[str]]:
    """Eksik Türkçe harfleri (ğ Ğ İ ş Ş) ekler ve orijinal 'ı' glifindeki alt artık noktayı temizler."""
    info = inspect_g1n(data)
    missing = [ch for ch in TARGET_CHARS if not info.has_char(ch)]

    # Donör glifleri oku
    donors: dict[str, tuple[tuple[int, ...], list[list[int]]]] = {}
    for dch in ("i", "ı", "I", "s", "S", "g", "G", "ç", "Ç", "Ö", "ö"):
        if info.has_char(dch):
            donors[dch] = _read_glyph_grid(data, info, info.cmap[ord(dch)])

    dot = (
        _extract_i_dot(donors["i"][1], donors["ı"][1] if "ı" in donors else None)
        if "i" in donors
        else None
    )

    cmap_list = list(info.cmap)
    meta_buf = bytearray(data[info.meta_off : info.glyph_data_off])
    pix_buf = bytearray(data[info.glyph_data_off :])
    next_gid = info.glyph_count
    added: list[str] = []

    # Orijinal 'ı' (U+0131) glifinin altındaki (y=40..41) artık pikselleri yerinde temizle
    if "ı" in donors:
        i_rec, i_grid = donors["ı"]
        cleaned_grid, was_dirty = _clean_dotless_i(i_grid)
        if was_dirty:
            w_i, h_i = i_rec[0], i_rec[1]
            goff_i = i_rec[8]
            stride_i = (w_i + 1) // 2
            enc_i = _encode_glyph_grid(cleaned_grid, w_i, h_i, stride_i * h_i)
            pix_buf[goff_i : goff_i + len(enc_i)] = enc_i
            added.append("ı(temiz)")

    if not missing and not added:
        return data, []

    for ch in missing:
        if ch == "İ":
            base_rec, base_grid = donors["I"]
            grid = [row[:] for row in base_grid]
            bb = _ink_bbox(grid)
            if bb and dot:
                bx0, by0, bx1, _by1 = bb
                dh, dw = len(dot), len(dot[0])
                gap = 3
                # Nokta ile gövde arasında en az 3 px boşluk bırak; üstten sığmazsa I'nın üst ucunu temizce kısalt
                oy = max(0, by0 - gap - dh)
                need_top = oy + dh + gap
                if need_top > by0:
                    # I düz dikey gövde: üst kenar yumuşatmasını koruyarak need_top'a kaydır
                    for y in range(by0, min(need_top, info.cell_h)):
                        for x in range(len(grid[y])):
                            grid[y][x] = 0
                ox = (bx0 + bx1 + 1 - dw) // 2
                _blit_max(grid, dot, ox, oy)
        elif ch in ("ş", "Ş"):
            bch = "s" if ch == "ş" else "S"
            cch = "ç" if ch == "ş" else "Ç"
            base_rec, base_grid = donors[bch]
            grid = [row[:] for row in base_grid]
            bb = _ink_bbox(grid)
            if bb and cch in donors:
                bx0, _by0, bx1, by1 = bb
                ced = _extract_cedilla(donors[cch][1], by1)
                if ced:
                    ch_h, ch_w = len(ced), len(ced[0])
                    ox = (bx0 + bx1 + 1 - ch_w) // 2
                    oy = min(info.cell_h - ch_h, by1 + 1)
                    _blit_max(grid, ced, ox, oy)
        elif ch in ("ğ", "Ğ"):
            bch = "g" if ch == "ğ" else "G"
            base_rec, base_grid = donors[bch]
            grid = [row[:] for row in base_grid]
            bb = _ink_bbox(grid)
            if bb:
                bx0, by0, bx1, _by1 = bb
                bw = bx1 - bx0 + 1
                breve_w = max(8, round(bw * 0.58))
                breve_h = max(4, round(info.cell_h * 0.14))
                breve = _draw_breve(breve_w, breve_h)
                ox = (bx0 + bx1 + 1 - breve_w) // 2
                gap = 2 if ch == "ğ" else 1
                oy = max(0, by0 - gap - breve_h)
                _blit_max(grid, breve, ox, oy)
        else:
            continue

        w, h = base_rec[0], base_rec[1]
        new_goff = len(pix_buf)
        new_rec = (*base_rec[:8], new_goff)
        meta_buf.extend(struct.pack("<8BI", *new_rec))
        pix_buf.extend(_encode_glyph_grid(grid, w, h, info.cell_bytes))
        cmap_list[ord(ch)] = next_gid
        next_gid += 1
        added.append(ch)

    new_glyph_data_off = info.meta_off + len(meta_buf)
    new_total_sz = new_glyph_data_off + len(pix_buf)

    hdr = bytearray(data[: info.tbl_off])
    struct.pack_into("<I", hdr, 0x08, new_total_sz)
    struct.pack_into("<I", hdr, 0x14, new_glyph_data_off)
    cmap_bytes = struct.pack("<65536H", *cmap_list)
    return bytes(hdr) + cmap_bytes + bytes(meta_buf) + bytes(pix_buf), added


def render_glyph(data: bytes, ch: str) -> Image.Image | None:
    """Tek bir glifi RGBA PNG (şeffaf zemin üzerine beyaz) olarak çizer."""
    info = inspect_g1n(data)
    if not info.has_char(ch):
        return None
    rec, grid = _read_glyph_grid(data, info, info.cmap[ord(ch)])
    w, h = rec[0], rec[1]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = im.load()
    assert px is not None
    for y in range(h):
        for x in range(w):
            a = grid[y][x] * 17
            if a:
                px[x, y] = (255, 255, 255, a)
    return im


def render_preview(
    data: bytes,
    sample: str = "Pijamalı hasta yağız şoföre çabucak güvendi. ĞğİıŞşÇçÖöÜü ÂâÎîÛû",
) -> Image.Image:
    """Yamalanmış G1N fontuyla yerel piksel önizlemesi üretir."""
    info = inspect_g1n(data)
    glyphs: list[tuple[int, Image.Image | None]] = []
    total_w = 24
    for ch in sample:
        if ch == " ":
            glyphs.append((info.cell_h // 3, None))
            total_w += info.cell_h // 3
        elif info.has_char(ch):
            im = render_glyph(data, ch)
            w = im.width if im else info.cell_h // 2
            glyphs.append((w + 2, im))
            total_w += w + 2
        else:
            glyphs.append((info.cell_h // 2, None))
            total_w += info.cell_h // 2

    canvas = Image.new("RGBA", (total_w, info.cell_h + 24), (24, 24, 34, 255))
    x = 12
    for adv, im in glyphs:
        if im is not None:
            canvas.alpha_composite(im, (x, 12))
        x += adv
    return canvas
