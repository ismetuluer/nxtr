"""Unicorn Overlord 10 Latin FTEX fontu için Türkçe harf yamacısı.

Oyunun 4 Latin font ailesindeki 10 dosyanın tamamı (`AlbertusNovaFont`, `AlbertusNovaFontB`,
`AlbertusNovaFont_L`, `AlbertusNovaFont_LB`, `CongenialFont`, `CongenialFontB`,
`AiramFont`, `AiramFontB`, `ManofaFont`, `ManofaFontB`) ilk 167 karakterlik ortak Batı Avrupa
ızgarasını paylaşır. `ç Ç ö Ö ü Ü â Â î Î û Û` harfleri zaten mevcuttur; eksik olan 6 Türkçe
harf (`İ ı Ğ ğ Ş ş`) İngilizce metinlerde 0 kez geçen ve genişliği birebir eşleşen 6 yuvaya
fontun kendi taban harflerinden (`I i G g S s Ç ç`) türetilerek BC4 olarak yazılır:

  İ -> Ì (U+00CC, indeks 131)  [taban: I + i noktası]
  ı -> ì (U+00EC, indeks 135)  [taban: i noktasız]
  Ğ -> Ò (U+00D2, indeks 133)  [taban: G + breve kavisi]
  ğ -> ò (U+00F2, indeks 137)  [taban: g + breve kavisi]
  Ş -> È (U+00C8, indeks 109)  [taban: S + Ç çengeli]
  ş -> ë (U+00EB, indeks 121)  [taban: s + ç çengeli]
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PIL import Image, ImageDraw

from . import ftex

#: Dışa aktarmada metne uygulanan 6 harflik dönüşüm tablosu (US .fms'te 0 kez geçen yuvalar).
TURKISH_MAP: dict[str, str] = {
    "İ": "\u00cc",  # Ì
    "ı": "\u00ec",  # ì
    "Ğ": "\u00d2",  # Ò
    "ğ": "\u00f2",  # ò
    "Ş": "\u00c8",  # È
    "ş": "\u00eb",  # ë
}
_TRANS_TABLE = str.maketrans(TURKISH_MAP)


def normalize_turkish(text: str) -> str:
    """Türkçe metindeki `İ ı Ğ ğ Ş ş` harflerini oyunun yamalanmış font yuvalarına eşler."""
    return text.translate(_TRANS_TABLE)


# Ortak 167-karakter ızgara indeksleri
IDX_G = ord("G") - 0x20  # 39
IDX_I = ord("I") - 0x20  # 41
IDX_S = ord("S") - 0x20  # 51
IDX_g = ord("g") - 0x20  # 71
IDX_i = ord("i") - 0x20  # 73
IDX_s = ord("s") - 0x20  # 83
IDX_C_CED = 107  # Ç
IDX_c_ced = 127  # ç

SLOT_S_CED_UP = 109  # È -> Ş
SLOT_s_ced_lo = 121  # ë -> ş
SLOT_I_DOT_UP = 131  # Ì -> İ
SLOT_G_BRV_UP = 133  # Ò -> Ğ
SLOT_i_nodot = 135  # ì -> ı
SLOT_g_brv_lo = 137  # ò -> ğ


@dataclass(frozen=True)
class GridSpec:
    cols: int
    cell_w: int
    cell_h: int
    start_idx: int = 0
    x_origin: int = 0
    y_origin: int = 0


# 10 Latin font dosyasının her sayfası için ölçülmüş ızgara geometrileri
FONT_SPECS: dict[str, tuple[GridSpec, ...]] = {
    "Font_4K/AlbertusNovaFont.ftx": (GridSpec(31, 65, 77),),
    "Font_4K/AlbertusNovaFontB.ftx": (GridSpec(31, 65, 77),),
    "Font_4K/AlbertusNovaFont_L.ftx": (
        GridSpec(15, 134, 153, start_idx=0),
        GridSpec(12, 166, 203, start_idx=120),
    ),
    "Font_4K/AlbertusNovaFont_LB.ftx": (
        GridSpec(15, 134, 153, start_idx=0),
        GridSpec(12, 166, 203, start_idx=120),
    ),
    "Font_4K/CongenialFont.ftx": (GridSpec(31, 65, 77),),
    "Font_4K/CongenialFontB.ftx": (GridSpec(31, 65, 77),),
    "Font_4K/AiramFont.ftx": (GridSpec(26, 78, 88),),
    "Font_4K/AiramFontB.ftx": (GridSpec(26, 78, 88),),
    "Font_4K/ManofaFont.ftx": (GridSpec(21, 97, 101),),
    "Font_4K/ManofaFontB.ftx": (GridSpec(21, 97, 101),),
}

PATCHED_FONTS: tuple[str, ...] = tuple(FONT_SPECS.keys())


def _cell_box(spec: GridSpec, glyph_idx: int, img_w: int, img_h: int) -> tuple[int, int, int, int] | None:
    rel = glyph_idx - spec.start_idx
    if rel < 0:
        return None
    row, col = divmod(rel, spec.cols)
    x0 = spec.x_origin + col * spec.cell_w
    y0 = spec.y_origin + row * spec.cell_h
    x1 = min(x0 + spec.cell_w, img_w)
    y1 = min(y0 + spec.cell_h, img_h)
    if x0 >= img_w or y0 >= img_h or x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def _ink_bbox(cell: Image.Image, thresh: int = 24, edge_margin: int = 3) -> tuple[int, int, int, int] | None:
    """Hücredeki ana glif gövdesinin mürekkep sınır kutusunu döndürür (kenardaki komşu taşmaları yok sayar)."""
    w, h = cell.size
    px = cell.load()
    x_lo = edge_margin if w > edge_margin * 3 else 0
    x_hi = w - edge_margin if w > edge_margin * 3 else w
    # Yatay projeksiyonda en büyük (en yoğun) bağlı sütun grubunu seç
    col_sum = [sum(px[x, y] for y in range(h) if px[x, y] >= thresh) for x in range(w)]
    runs: list[tuple[int, int, int]] = []
    s: int | None = None
    acc = 0
    for x in range(x_lo, x_hi):
        if col_sum[x] > 0:
            if s is None:
                s = x
                acc = col_sum[x]
            else:
                acc += col_sum[x]
        elif s is not None:
            runs.append((acc, s, x))
            s = None
            acc = 0
    if s is not None:
        runs.append((acc, s, x_hi))
    if not runs:
        return None
    # En yoğun gövdeyi ve ona yakın (<4 px) parçaları birleştir (ör. iki parçalı harf)
    best_acc, bx0, bx1 = max(runs, key=lambda r: r[0])
    min_x, max_x = bx0, bx1
    for r_acc, rx0, rx1 in runs:
        if r_acc >= best_acc * 0.15 and (rx0 <= max_x + 4 and rx1 >= min_x - 4):
            min_x = min(min_x, rx0)
            max_x = max(max_x, rx1)

    min_y, max_y = h, -1
    for y in range(h):
        for x in range(min_x, max_x):
            if px[x, y] >= thresh:
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_y < 0:
        return None
    return (min_x, min_y, max_x, max_y + 1)


def _extract_i_dot_and_stem(i_cell: Image.Image) -> tuple[Image.Image, Image.Image, int]:
    """`i` hücresini üst nokta ve alt gövde olarak ayırır (yumuşak gri değerleri korur)."""
    w, h = i_cell.size
    px = i_cell.load()
    row_max = [max(px[x, y] for x in range(w)) for y in range(h)]
    # Üstten ilk mürekkep bandı = nokta, aradaki boşluktan sonraki bant = gövde
    in_ink = False
    bands: list[tuple[int, int]] = []
    start = 0
    for y, v in enumerate(row_max):
        if v >= 20 and not in_ink:
            start = y
            in_ink = True
        elif v < 20 and in_ink:
            bands.append((start, y))
            in_ink = False
    if in_ink:
        bands.append((start, h))

    stem = i_cell.copy()
    dot = Image.new("L", (w, h), 0)
    split_y = 0
    if len(bands) >= 2:
        split_y = (bands[0][1] + bands[1][0]) // 2
        s_px = stem.load()
        d_px = dot.load()
        for y in range(split_y):
            for x in range(w):
                d_px[x, y] = s_px[x, y]
                s_px[x, y] = 0
    else:
        # Nokta gövdeye çok yakınsa üst %28'i ayır
        bbox = _ink_bbox(i_cell)
        if bbox:
            split_y = bbox[1] + max(2, (bbox[3] - bbox[1]) * 26 // 100)
            s_px = stem.load()
            d_px = dot.load()
            for y in range(split_y):
                for x in range(w):
                    d_px[x, y] = s_px[x, y]
                    s_px[x, y] = 0
    return dot, stem, split_y


def _max_paste(dst: Image.Image, src: Image.Image, dx: int, dy: int) -> None:
    """`src` gri görüntüsünü `dst` üzerine piksel-bazlı max() ile yerleştirir."""
    dw, dh = dst.size
    sw, sh = src.size
    dpx = dst.load()
    spx = src.load()
    for y in range(sh):
        ty = y + dy
        if 0 <= ty < dh:
            for x in range(sw):
                tx = x + dx
                if 0 <= tx < dw:
                    v = spx[x, y]
                    if v > dpx[tx, ty]:
                        dpx[tx, ty] = v


def _draw_breve(cell_size: tuple[int, int], cx: float, bottom_y: float, width: float, height: float, stroke: float) -> Image.Image:
    """Yüksek çözünürlükte (4x supersample) yumuşak breve kavisi (˘) çizer."""
    scale = 4
    w, h = cell_size
    hi = Image.new("L", (w * scale, h * scale), 0)
    draw = ImageDraw.Draw(hi)
    pts: list[tuple[float, float]] = []
    steps = 24
    rx = width * 0.5
    for k in range(steps + 1):
        t = -1.0 + 2.0 * k / steps
        x = (cx + t * rx) * scale
        # U biçimli yumuşak yay: ortada aşağıda (bottom_y), uçlarda yukarıda (bottom_y - height)
        y = (bottom_y - height * (1.0 - math.sqrt(max(0.0, 1.0 - t * t * 0.92)))) * scale
        pts.append((x, y))
    pen = max(2, int(round(stroke * scale)))
    draw.line(pts, fill=245, width=pen, joint="curve")
    # Uçları yuvarlat
    r = pen * 0.45
    for px, py in (pts[0], pts[-1]):
        draw.ellipse((px - r, py - r, px + r, py + r), fill=245)
    return hi.resize((w, h), Image.Resampling.LANCZOS)


def _extract_cedilla(c_ced_cell: Image.Image, base_bottom_y: int) -> Image.Image:
    """`Ç` veya `ç` hücresinden taban çizgisinin altındaki çengeli çıkarır."""
    w, h = c_ced_cell.size
    ced = Image.new("L", (w, h), 0)
    spx = c_ced_cell.load()
    dpx = ced.load()
    cut = max(0, base_bottom_y - 2)
    for y in range(cut, h):
        for x in range(w):
            dpx[x, y] = spx[x, y]
    return ced


def _make_glyphs(
    cells: dict[int, Image.Image],
    cell_size: tuple[int, int],
) -> dict[int, Image.Image]:
    """Taban hücrelerden 6 Türkçe glifi (İ, ı, Ğ, ğ, Ş, ş) üretir."""
    out: dict[int, Image.Image] = {}
    cw, ch = cell_size

    # 1. ı (slot 135) ve İ (slot 131)
    if IDX_i in cells:
        dot, stem, _ = _extract_i_dot_and_stem(cells[IDX_i])
        out[SLOT_i_nodot] = stem

        if IDX_I in cells:
            cap_i = cells[IDX_I].copy()
            ib = _ink_bbox(cap_i)
            db = _ink_bbox(dot, edge_margin=2)
            if ib and db:
                i_cx = (ib[0] + ib[2]) / 2.0
                d_cx = (db[0] + db[2]) / 2.0
                d_h = db[3] - db[1]
                # Sadece nokta kutusunu kırp ki komşu hücre kalıntısı taşınmasın
                dot_crop = dot.crop(db)
                gap = max(2, int(round(d_h * 0.45)))
                target_top = max(1, ib[1] - gap - d_h)
                _max_paste(cap_i, dot_crop, int(round(i_cx - (db[2] - db[0]) / 2.0)), target_top)
            out[SLOT_I_DOT_UP] = cap_i

    # 2. Ğ (slot 133) ve ğ (slot 137)
    if IDX_G in cells:
        cap_g = cells[IDX_G].copy()
        gb = _ink_bbox(cap_g)
        if gb:
            gw = gb[2] - gb[0]
            gh = gb[3] - gb[1]
            cx = (gb[0] + gb[2]) / 2.0
            bw = max(8.0, gw * 0.48)
            bh = max(3.5, gh * 0.13)
            stroke = max(1.8, gh * 0.068)
            gap = max(2.0, gh * 0.065)
            bottom_y = max(bh + 2.0, gb[1] - gap)
            breve = _draw_breve(cell_size, cx, bottom_y, bw, bh, stroke)
            _max_paste(cap_g, breve, 0, 0)
        out[SLOT_G_BRV_UP] = cap_g

    if IDX_g in cells:
        lo_g = cells[IDX_g].copy()
        gb = _ink_bbox(lo_g)
        if gb:
            gw = gb[2] - gb[0]
            gh = gb[3] - gb[1]
            cx = (gb[0] + gb[2]) / 2.0
            bw = max(7.0, gw * 0.56)
            bh = max(3.2, gh * 0.12)
            stroke = max(1.6, gh * 0.062)
            gap = max(2.0, gh * 0.06)
            bottom_y = max(bh + 2.0, gb[1] - gap)
            breve = _draw_breve(cell_size, cx, bottom_y, bw, bh, stroke)
            _max_paste(lo_g, breve, 0, 0)
        out[SLOT_g_brv_lo] = lo_g

    # 3. Ş (slot 109) ve ş (slot 121)
    if IDX_S in cells:
        cap_s = cells[IDX_S].copy()
        sb = _ink_bbox(cap_s)
        if sb and IDX_C_CED in cells:
            ced = _extract_cedilla(cells[IDX_C_CED], sb[3])
            cb = _ink_bbox(ced)
            if cb:
                s_cx = (sb[0] + sb[2]) / 2.0
                c_cx = (cb[0] + cb[2]) / 2.0
                dy = (sb[3] - 1) - cb[1]
                _max_paste(cap_s, ced, int(round(s_cx - c_cx)), dy)
        out[SLOT_S_CED_UP] = cap_s

    if IDX_s in cells:
        lo_s = cells[IDX_s].copy()
        sb = _ink_bbox(lo_s)
        if sb and IDX_c_ced in cells:
            ced = _extract_cedilla(cells[IDX_c_ced], sb[3])
            cb = _ink_bbox(ced)
            if cb:
                s_cx = (sb[0] + sb[2]) / 2.0
                c_cx = (cb[0] + cb[2]) / 2.0
                dy = (sb[3] - 1) - cb[1]
                _max_paste(lo_s, ced, int(round(s_cx - c_cx)), dy)
        out[SLOT_s_ced_lo] = lo_s

    return out


def patch_font_ftex(raw: bytes, font_path: str) -> bytes:
    """Verilen Latin font FTEX dosyasındaki 6 hedef yuvaya Türkçe glifleri yazar."""
    specs = FONT_SPECS.get(font_path)
    if not specs:
        return raw

    parsed = ftex.parse_ftex(raw)
    if not parsed.pages:
        return raw

    # Sayfa 0'dan taban hücreleri oku (AlbertusNovaFont_L'de page 1 için ölçeklenerek kullanılır)
    page0 = parsed.pages[0]
    spec0 = specs[0]
    bw0, bh0 = (page0.width + 3) // 4, (page0.height + 3) // 4
    lin0 = ftex.deswizzle_tegra(page0.raw_pixels, bw0, bh0, 8)
    img0 = ftex.decode_bc4_linear(lin0, page0.width, page0.height)

    base_indices = (IDX_G, IDX_I, IDX_S, IDX_g, IDX_i, IDX_s, IDX_C_CED, IDX_c_ced)
    base_cells: dict[int, Image.Image] = {}
    for idx in base_indices:
        box = _cell_box(spec0, idx, page0.width, page0.height)
        if box:
            base_cells[idx] = img0.crop(box)

    glyphs0 = _make_glyphs(base_cells, (spec0.cell_w, spec0.cell_h))
    replaced: dict[int, bytes] = {}

    for page_idx, spec in enumerate(specs):
        if page_idx >= len(parsed.pages):
            break
        page = parsed.pages[page_idx]
        if page.fmt != ftex.FMT_BC4:
            continue
        bw, bh = (page.width + 3) // 4, (page.height + 3) // 4
        lin = lin0 if page_idx == 0 else ftex.deswizzle_tegra(page.raw_pixels, bw, bh, 8)
        img = img0.copy() if page_idx == 0 else ftex.decode_bc4_linear(lin, page.width, page.height)

        dirty_blocks: set[tuple[int, int]] = set()
        for slot_idx, glyph in glyphs0.items():
            box = _cell_box(spec, slot_idx, page.width, page.height)
            if box is None:
                continue
            bx0, by0, bx1, by1 = box
            tw, th = bx1 - bx0, by1 - by0
            g_to_paste = glyph if glyph.size == (tw, th) else glyph.resize((tw, th), Image.Resampling.LANCZOS)
            img.paste(g_to_paste, (bx0, by0))
            for by in range(by0 // 4, (by1 + 3) // 4):
                for bx in range(bx0 // 4, (bx1 + 3) // 4):
                    dirty_blocks.add((bx, by))

        if dirty_blocks:
            new_lin = ftex.encode_bc4_linear(img, base_linear=lin, dirty_blocks=dirty_blocks)
            replaced[page_idx] = ftex.swizzle_tegra(new_lin, bw, bh, 8, target_size=len(page.raw_pixels))

    return ftex.build_ftex(parsed, replaced)
