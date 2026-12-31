"""STEINS;GATE RE:BOOT CFF / CFF-CID OpenType Türkçe font yamacısı ve yerel piksel önizleyici.

Oyunun `font_body.bin` arşivinde 12 üye vardır:
- `sarasamonoj-semibold.ttf.m`, `sarasamonosc-semibold.ttf.m`, `sarasamonotc-semibold.ttf.m`,
  `sarasauij-regular.ttf.m`: 18 Türkçe ve şapkalı harfin tamamı yerleşiktir.
- `hiragino_pro_w6.otf.m` (ana diyalog ve ruby fontu): yalnızca `ğ Ğ İ` (3 harf) eksiktir.
- `sourcehansansjp-medium.otf.m`: `ğ Ğ ı İ ş Ş` (6 harf) eksiktir.
- `hiragino_pro_w6_sc/tc.otf.m`, `sourcehansanssc/tc-medium.otf.m`: Çince (SC/TC) fontlar.
- `textfont12`, `textfont24`: PSB bitmap debug fontları.

Bu modül hem CID-anahtarlı CFF (`hiragino_pro_w6.otf`, `sourcehansansjp-medium.otf`) hem de
standart CFF OpenType fontlarına eksik Türkçe harfleri fontun kendi `g`/`G`/`i`/`I`/`s`/`S`/`ç`/`Ç`/`ö`/`Ö`
konturlarından türeterek ekler (mevcut GID'leri kaydırmadan sona ekler).
"""

from __future__ import annotations

import math
from io import BytesIO
from pathlib import Path
from typing import Any

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

TURKISH_ALL = "çğıİöşüÇĞÖŞÜâîûÂÎÛ"
TARGET_FONT_MEMBERS: tuple[str, ...] = (
    "hiragino_pro_w6.otf.m",
    "sourcehansansjp-medium.otf.m",
)

Contour = list[tuple[str, tuple[Any, ...]]]


def _split_contours(glyph_set: Any, glyph_name: str) -> list[tuple[Contour, tuple[float, float, float, float]]]:
    rp = RecordingPen()
    glyph_set[glyph_name].draw(rp)
    raw_contours: list[Contour] = []
    cur: Contour = []
    for op, args in rp.value:
        if op == "moveTo" and cur:
            raw_contours.append(cur)
            cur = []
        cur.append((op, args))
    if cur:
        raw_contours.append(cur)

    result: list[tuple[Contour, tuple[float, float, float, float]]] = []
    for c in raw_contours:
        bp = BoundsPen(glyph_set)
        for op, args in c:
            getattr(bp, op)(*args)
        if bp.bounds is not None:
            result.append((c, bp.bounds))
    return result


def _contour_signed_area(contour: Contour) -> float:
    pts: list[tuple[float, float]] = []
    for op, args in contour:
        if op in ("moveTo", "lineTo"):
            pts.append(args[0])
        elif op == "curveTo":
            pts.extend(args)
        elif op == "qCurveTo":
            pts.extend(p for p in args if p is not None)
    if len(pts) < 3:
        return 0.0
    area = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    return 0.5 * area


def _replay(
    pen: Any,
    contour: Contour,
    *,
    dx: float = 0.0,
    dy: float = 0.0,
    sx: float = 1.0,
    sy: float = 1.0,
) -> None:
    tp = TransformPen(pen, (sx, 0.0, 0.0, sy, dx, dy))
    for op, args in contour:
        getattr(tp, op)(*args)


def _draw_polygon(pen: Any, pts: list[tuple[float, float]], want_ccw: bool) -> None:
    if len(pts) < 3:
        return
    area = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    ordered = list(pts)
    if (area < 0) == want_ccw:
        ordered.reverse()
    pen.moveTo(ordered[0])
    for pt in ordered[1:]:
        pen.lineTo(pt)
    pen.closePath()


def _draw_breve(
    pen: Any,
    cx: float,
    bottom_y: float,
    *,
    width: float,
    height: float,
    thickness: float,
    want_ccw: bool,
) -> None:
    """Yumuşak g (ğ/Ğ) için hilal biçiminde breve aksanı çizer."""
    steps = 12
    rx = width * 0.5
    ry = height
    cy = bottom_y + ry
    outer: list[tuple[float, float]] = []
    inner: list[tuple[float, float]] = []
    for i in range(steps + 1):
        ang = math.pi + (math.pi * i / steps)
        ox = cx + rx * math.cos(ang)
        oy = cy + ry * math.sin(ang)
        outer.append((round(ox, 1), round(oy, 1)))
    irx = max(rx - thickness * 0.85, rx * 0.45)
    iry = max(ry - thickness, ry * 0.35)
    for i in range(steps, -1, -1):
        ang = math.pi + (math.pi * i / steps)
        ix = cx + irx * math.cos(ang)
        iy = cy + iry * math.sin(ang) + thickness * 0.35
        inner.append((round(ix, 1), round(iy, 1)))
    _draw_polygon(pen, outer + inner, want_ccw)


def _draw_cedilla(
    pen: Any,
    cx: float,
    top_y: float,
    *,
    width: float,
    height: float,
    thickness: float,
    want_ccw: bool,
) -> None:
    """ş/Ş için çengel (cedilla) aksanı çizer."""
    hw = thickness * 0.48
    pts = [
        (cx - hw, top_y),
        (cx + hw, top_y),
        (cx + hw * 0.7, top_y - height * 0.42),
        (cx + width * 0.52, top_y - height * 0.55),
        (cx + width * 0.52, top_y - height * 0.88),
        (cx + width * 0.08, top_y - height),
        (cx - width * 0.45, top_y - height * 0.92),
        (cx - width * 0.45, top_y - height * 0.70),
        (cx + width * 0.04, top_y - height * 0.76),
        (cx + width * 0.22, top_y - height * 0.70),
        (cx + width * 0.22, top_y - height * 0.58),
        (cx - hw, top_y - height * 0.48),
    ]
    _draw_polygon(pen, [(round(x, 1), round(y, 1)) for x, y in pts], want_ccw)


def _find_dot_contour(glyph_set: Any, cmap: dict[int, str]) -> tuple[Contour, tuple[float, float, float, float]] | None:
    if ord("i") in cmap:
        contours = _split_contours(glyph_set, cmap[ord("i")])
        if len(contours) >= 2:
            # En yüksekteki kontur nokta
            return max(contours, key=lambda item: item[1][1])
    return None


def _find_cedilla_contour(
    glyph_set: Any,
    cmap: dict[int, str],
) -> tuple[Contour, tuple[float, float, float, float]] | None:
    for ch in ("ç", "Ç"):
        if ord(ch) in cmap:
            contours = _split_contours(glyph_set, cmap[ord(ch)])
            if len(contours) >= 2:
                lowest = min(contours, key=lambda item: item[1][1])
                if lowest[1][1] < 0:
                    return lowest
    return None


def _build_derived_charstring(
    ch: str,
    glyph_set: Any,
    cmap: dict[int, str],
    hmtx: Any,
    upm: int,
) -> tuple[Any, int, int] | None:
    """Eksik Türkçe harf için (T2CharString, advance_width, lsb) üretir."""
    base_map = {"ğ": "g", "Ğ": "G", "ı": "i", "İ": "I", "ş": "s", "Ş": "S"}
    base_ch = base_map.get(ch)
    if base_ch is None or ord(base_ch) not in cmap:
        return None
    base_gn = cmap[ord(base_ch)]
    adv, lsb = hmtx[base_gn]
    contours = _split_contours(glyph_set, base_gn)
    if not contours:
        return None

    # Sarım yönü (dış kontur)
    outer_area = max((abs(_contour_signed_area(c)), _contour_signed_area(c)) for c, _ in contours)[1]
    want_ccw = outer_area > 0

    pen = T2CharStringPen(adv, None)

    if ch == "ı":
        # 'i' glifinin noktasını (en yüksek küçük konturu) çıkar
        if len(contours) >= 2:
            dot = max(contours, key=lambda item: item[1][1])
            stem_contours = [c for c in contours if c is not dot]
        else:
            stem_contours = contours
        for c, _ in stem_contours:
            _replay(pen, c)
        return pen.getCharString(), adv, lsb

    # Önce taban harfin tüm konturlarını çiz
    x0 = min(b[0] for _, b in contours)
    y0 = min(b[1] for _, b in contours)
    x1 = max(b[2] for _, b in contours)
    y1 = max(b[3] for _, b in contours)
    cx = (x0 + x1) * 0.5
    bw = max(x1 - x0, upm * 0.25)

    for c, _ in contours:
        _replay(pen, c)

    if ch == "İ":
        dot_info = _find_dot_contour(glyph_set, cmap)
        gap = max(upm * 0.055, 45.0)
        if dot_info is not None:
            dc, db = dot_info
            dcx = (db[0] + db[2]) * 0.5
            _replay(pen, dc, dx=cx - dcx, dy=(y1 + gap) - db[1])
        else:
            r = max(upm * 0.055, 45.0)
            pts = [
                (cx + r * math.cos(2 * math.pi * k / 12), y1 + gap + r + r * math.sin(2 * math.pi * k / 12))
                for k in range(12)
            ]
            _draw_polygon(pen, pts, want_ccw)
        return pen.getCharString(), adv, lsb

    if ch in ("ğ", "Ğ"):
        gap = max(upm * 0.05, 40.0)
        b_width = min(bw * 0.58, upm * 0.34)
        b_height = max(upm * 0.095, 80.0)
        thick = max(upm * 0.048, 42.0)
        _draw_breve(pen, cx, y1 + gap, width=b_width, height=b_height, thickness=thick, want_ccw=want_ccw)
        return pen.getCharString(), adv, lsb

    if ch in ("ş", "Ş"):
        ced_info = _find_cedilla_contour(glyph_set, cmap)
        if ced_info is not None:
            cc, cb = ced_info
            ccx = (cb[0] + cb[2]) * 0.5
            _replay(pen, cc, dx=cx - ccx, dy=y0 - cb[3] + max(upm * 0.015, 10.0))
        else:
            c_width = min(bw * 0.42, upm * 0.24)
            c_height = max(upm * 0.17, 150.0)
            thick = max(upm * 0.05, 44.0)
            _draw_cedilla(
                pen,
                cx,
                y0 + max(upm * 0.01, 8.0),
                width=c_width,
                height=c_height,
                thickness=thick,
                want_ccw=want_ccw,
            )
        return pen.getCharString(), adv, lsb

    return None


def patch_otf_font(data: bytes, target_chars: str = TURKISH_ALL) -> tuple[bytes, str]:
    """CFF / CFF-CID OpenType fontuna eksik Türkçe harfleri ekler.

    Dönüş: `(yeni_font_baytlari, eklenen_harfler)`.
    """
    tt = TTFont(BytesIO(data))
    if "CFF " not in tt:
        return data, ""

    cmap = tt.getBestCmap() or {}
    missing = [ch for ch in target_chars if ord(ch) not in cmap]
    if not missing:
        return data, ""

    glyph_set = tt.getGlyphSet()
    hmtx = tt["hmtx"]
    upm = int(tt["head"].unitsPerEm)
    cff_table = tt["CFF "].cff
    top_dict = cff_table.topDictIndex[0]
    char_strings = top_dict.CharStrings
    is_cid = hasattr(top_dict, "ROS") and top_dict.ROS is not None

    glyph_order = list(tt.getGlyphOrder())
    added: list[str] = []

    # Mevcut bir Latin harfin FDSelect indeksini bul (CID-keyed CFF için)
    latin_fd = 0
    if is_cid and hasattr(top_dict, "FDSelect") and top_dict.FDSelect is not None:
        sample_gn = cmap.get(ord("g")) or cmap.get(ord("I")) or cmap.get(ord("A"))
        if sample_gn and sample_gn in glyph_order:
            gid = glyph_order.index(sample_gn)
            latin_fd = top_dict.FDSelect[gid]

    has_vmtx = "vmtx" in tt
    has_vorg = "VORG" in tt
    default_vadv = upm
    default_tsb = int(upm * 0.12)
    if has_vmtx:
        sample_gn = cmap.get(ord("A")) or glyph_order[0]
        if sample_gn in tt["vmtx"].metrics:
            default_vadv, default_tsb = tt["vmtx"].metrics[sample_gn]

    # Yeni CID numarası (CID-keyed CFF için mevcut en büyük CID + 1)
    next_cid = 0
    if is_cid:
        max_cid = 0
        for gname in glyph_order:
            if gname.startswith("cid") and gname[3:].isdigit():
                max_cid = max(max_cid, int(gname[3:]))
        next_cid = max(max_cid + 1, len(glyph_order))

    for ch in missing:
        built = _build_derived_charstring(ch, glyph_set, cmap, hmtx, upm)
        if built is None:
            continue
        cs, adv, lsb = built

        if is_cid:
            gname = f"cid{next_cid:05d}"
            next_cid += 1
        else:
            gname = f"uni{ord(ch):04X}"
            if gname in glyph_order:
                gname = f"tr_{ord(ch):04X}"

        glyph_order.append(gname)
        top_dict.charset.append(gname)

        if is_cid:
            top_dict.FDSelect.gidArray.append(latin_fd)
            cs.private = top_dict.FDArray[latin_fd].Private
            cs.globalSubrs = cff_table.GlobalSubrs
            char_strings.charStringsIndex.append(cs)
            char_strings.charStrings[gname] = len(char_strings.charStringsIndex) - 1
        else:
            cs.private = top_dict.Private
            cs.globalSubrs = cff_table.GlobalSubrs
            if getattr(char_strings, "charStringsAreIndexed", False):
                char_strings.charStringsIndex.append(cs)
                char_strings.charStrings[gname] = len(char_strings.charStringsIndex) - 1
            else:
                char_strings[gname] = cs

        hmtx[gname] = (adv, lsb)
        if has_vmtx:
            tt["vmtx"][gname] = (default_vadv, default_tsb)
        if has_vorg and hasattr(tt["VORG"], "VOriginRecords"):
            tt["VORG"].VOriginRecords[gname] = int(tt["VORG"].defaultVertOriginY)

        # Tüm Unicode cmap alt tablolarına ekle
        for sub in tt["cmap"].tables:
            if sub.isUnicode():
                sub.cmap[ord(ch)] = gname

        added.append(ch)

    if not added:
        return data, ""

    tt.setGlyphOrder(glyph_order)
    if "maxp" in tt:
        tt["maxp"].numGlyphs = len(glyph_order)

    out = BytesIO()
    tt.save(out)
    return out.getvalue(), "".join(added)


def render_preview_png(otf_bytes: bytes, out_path: Path, title: str = "Font Önizleme") -> Path:
    """Yamalanmış OpenType fontu yerel PNG önizleme olarak çizer."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1100, 320), (24, 26, 32))
    draw = ImageDraw.Draw(img)
    f_big = ImageFont.truetype(BytesIO(otf_bytes), 42)
    f_med = ImageFont.truetype(BytesIO(otf_bytes), 28)
    lines = [
        (title, f_med, (140, 210, 255), 24),
        ("ç ğ ı İ ö ş ü  —  Ç Ğ I İ Ö Ş Ü", f_big, (255, 255, 255), 80),
        ("â î û Â Î Û  |  STEINS;GATE RE:BOOT", f_med, (215, 230, 245), 152),
        ("Pijamalı hasta yağız şoföre çabucak güvendi.", f_med, (240, 240, 220), 210),
        ("ÖĞRENCİ IŞIĞI İLE ŞEHİR ÇİÇEĞİ ÜŞÜDÜ.", f_med, (240, 240, 220), 258),
    ]
    for text, font_obj, color, y in lines:
        draw.text((32, y), text, font=font_obj, fill=color)
    img.save(out_path)
    return out_path
