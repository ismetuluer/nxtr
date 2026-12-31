"""Professor Layton and the New World of Steam — UE5 `.ufont` CFF/OTF Türkçe font yamacısı.

Oyunun `L5LT_UE/Content/Data/Fonts/` altındaki 8 ana Latin/oyun fontu (`BO-GSanSrfStd-*`,
`BO-HarucraftStd-Heavy`, `BO-KakuminPro-Medium*`, `BO-TBUDMinStd-Heavy`) CFF/OpenType
biçimindedir. Bu fontlarda `ç ı ö ü Ç Ö Ü â î û Â Î Û` (13/18) yerleşiktir; yalnızca
5 Türkçe harf (`ğ İ ş Ğ Ş`) eksiktir (`BO-CetraDisplayPro-Medium` 18/18 tamdır).

Bu modül eksik harfleri her fontun kendi konturlarından türetip sona ekler (mevcut GID'leri
kaydırmaz), `.ufont` zarfını özgün son ekiyle koruyarak sarar, yeniden okuyup doğrular ve
yerel piksel önizlemesi üretir.
"""

from __future__ import annotations

import contextlib
import hashlib
import math
import struct
from collections.abc import Mapping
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

TARGET_UFONT_PATHS: tuple[str, ...] = (
    "L5LT_UE/Content/Data/Fonts/BO-GSanSrfStd-Bd-Sdf-Stream.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-GSanSrfStd-Bd-Stream.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-GSanSrfStd-Bd.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-GSanSrfStd-UB.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-HarucraftStd-Heavy.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-KakuminPro-Medium-Stream.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-KakuminPro-Medium.ufont",
    "L5LT_UE/Content/Data/Fonts/BO-TBUDMinStd-Heavy.ufont",
)

Contour = list[tuple[str, tuple[Any, ...]]]
_CACHE: dict[bytes, tuple[bytes, str]] = {}


def unwrap_ufont(data: bytes) -> tuple[bytes, bytes]:
    """`.ufont` zarfını açar: `(otf_bytes, trailing_bytes)`."""
    if len(data) < 12:
        raise ValueError(".ufont verisi çok kısa.")
    length = int(struct.unpack_from("<I", data, 0)[0])
    if 4 + length <= len(data) and data[4:8] in (b"OTTO", b"\x00\x01\x00\x00", b"true"):
        return data[4 : 4 + length], data[4 + length :]
    if data[:4] in (b"OTTO", b"\x00\x01\x00\x00", b"true"):
        return data, b""
    raise ValueError("Geçerli bir OpenType/TrueType .ufont verisi değil.")


def wrap_ufont(otf_bytes: bytes, trailing: bytes = b"") -> bytes:
    """OTF baytlarını özgün `.ufont` zarfına sarar."""
    return struct.pack("<I", len(otf_bytes)) + otf_bytes + trailing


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


def _replay(pen: Any, contour: Contour, dx: float = 0.0, dy: float = 0.0) -> None:
    tp = TransformPen(pen, (1.0, 0.0, 0.0, 1.0, dx, dy))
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
    for p in ordered[1:]:
        pen.lineTo(p)
    pen.closePath()


def _make_breve_points(
    cx: float, y_bottom: float, width: float, height: float, thickness: float
) -> list[tuple[float, float]]:
    steps = 16
    half_w = width / 2.0
    outer: list[tuple[float, float]] = []
    inner: list[tuple[float, float]] = []
    for i in range(steps + 1):
        t = -1.0 + 2.0 * i / steps
        x = cx + half_w * t
        u = t * t
        y_out = y_bottom + height * u
        local_t = thickness * (1.0 - 0.28 * u)
        y_in = y_out + local_t
        x_in = cx + (half_w - local_t * 0.45) * t
        outer.append((round(x), round(y_out)))
        inner.append((round(x_in), round(y_in)))
    return outer + list(reversed(inner))


def _make_cedilla_points(cx: float, y_attach: float, depth: float, stroke: float) -> list[tuple[float, float]]:
    w = max(stroke * 1.15, depth * 0.62)
    neck_w = stroke * 0.68
    y_neck_bot = y_attach - depth * 0.34
    y_bot = y_attach - depth
    rx = w * 0.52
    ry = (y_neck_bot - y_bot) * 0.55
    arc_cx = cx + rx * 0.08
    arc_cy = y_bot + ry

    pts: list[tuple[float, float]] = [
        (round(cx - neck_w * 0.45), round(y_attach + stroke * 0.25)),
        (round(cx + neck_w * 0.55), round(y_attach + stroke * 0.25)),
        (round(cx + neck_w * 0.40), round(y_neck_bot + stroke * 0.15)),
    ]
    steps = 12
    for i in range(steps + 1):
        ang = math.radians(70.0 - 205.0 * (i / steps))
        px = round(arc_cx + (rx + stroke * 0.35) * math.cos(ang))
        py = round(arc_cy + (ry + stroke * 0.25) * math.sin(ang))
        pts.append((px, py))
    for i in range(steps + 1):
        ang = math.radians(-135.0 + 210.0 * (i / steps))
        irx = max(stroke * 0.22, rx - stroke * 0.48)
        iry = max(stroke * 0.18, ry - stroke * 0.46)
        pts.append((round(arc_cx + irx * math.cos(ang)), round(arc_cy + iry * math.sin(ang))))
    pts.append((round(cx - neck_w * 0.45), round(y_neck_bot + stroke * 0.10)))
    return pts


def _extract_i_dot(glyph_set: Any, cmap: dict[int, str]) -> tuple[Contour, tuple[float, float, float, float]] | None:
    for ch in ("i", "ö", "Ö"):
        gn = cmap.get(ord(ch))
        if not gn:
            continue
        cs = _split_contours(glyph_set, gn)
        if len(cs) < 2:
            continue
        cs_sorted = sorted(cs, key=lambda item: item[1][1], reverse=True)
        top_c, top_b = cs_sorted[0]
        if top_b[1] > 350:
            return top_c, top_b
    return None


def _dot_metrics(glyph_set: Any, cmap: dict[int, str], uppercase: bool) -> tuple[float, float, float]:
    primary = "Ö" if uppercase else "ö"
    gn = cmap.get(ord(primary))
    if gn:
        cs = _split_contours(glyph_set, gn)
        dots = [b for _, b in cs if b[1] > (650 if uppercase else 450)]
        if dots:
            y0 = min(b[1] for b in dots)
            y1 = max(b[3] for b in dots)
            return y0, y1, max(40.0, y1 - y0)
    dot = _extract_i_dot(glyph_set, cmap)
    if dot is not None:
        _, b = dot
        return b[1], b[3], max(40.0, b[3] - b[1])
    return (840.0, 980.0, 140.0) if uppercase else (600.0, 740.0, 140.0)


def _cedilla_depth(glyph_set: Any, cmap: dict[int, str], uppercase: bool) -> float:
    gn = cmap.get(ord("Ç" if uppercase else "ç"))
    if gn:
        bp = BoundsPen(glyph_set)
        glyph_set[gn].draw(bp)
        if bp.bounds is not None and bp.bounds[1] < -120:
            return abs(bp.bounds[1]) - 30.0
    return 220.0 if uppercase else 200.0


def _build_composite_charstring(
    tt: TTFont,
    glyph_set: Any,
    cmap: dict[int, str],
    char: str,
    private: Any,
) -> tuple[Any, int, int] | None:
    base_map = {"İ": "I", "ğ": "g", "Ğ": "G", "ş": "s", "Ş": "S", "ı": "i"}
    base_ch = base_map.get(char)
    if base_ch is None or ord(base_ch) not in cmap:
        return None
    base_gn = cmap[ord(base_ch)]
    base_contours = _split_contours(glyph_set, base_gn)
    if not base_contours:
        return None

    aw, lsb = tt["hmtx"][base_gn]
    bx0 = min(b[0] for _, b in base_contours)
    by0 = min(b[1] for _, b in base_contours)
    bx1 = max(b[2] for _, b in base_contours)
    by1 = max(b[3] for _, b in base_contours)
    bcx = (bx0 + bx1) / 2.0
    bw = max(100.0, bx1 - bx0)
    want_ccw = _contour_signed_area(base_contours[0][0]) >= 0.0

    pen = T2CharStringPen(aw, glyph_set)
    if char == "ı":
        kept = sorted(base_contours, key=lambda item: item[1][1])[:-1] if len(base_contours) >= 2 else base_contours
        for c, _ in kept:
            _replay(pen, c)
    else:
        for c, _ in base_contours:
            _replay(pen, c)
        if char == "İ":
            dot = _extract_i_dot(glyph_set, cmap)
            if dot is None:
                return None
            dot_c, dot_b = dot
            dot_cx = (dot_b[0] + dot_b[2]) / 2.0
            cap_dot_y0, _, _ = _dot_metrics(glyph_set, cmap, uppercase=True)
            target_y0 = max(by1 + 65.0, cap_dot_y0)
            _replay(pen, dot_c, dx=bcx - dot_cx, dy=target_y0 - dot_b[1])
        elif char in ("ğ", "Ğ"):
            upper = char == "Ğ"
            dot_y0, _, dot_h = _dot_metrics(glyph_set, cmap, uppercase=upper)
            gap = max(55.0, dot_h * 0.48)
            y_bot = max(by1 + gap, dot_y0)
            breve_w = min(bw * (0.58 if upper else 0.70), 420.0 if upper else 360.0)
            breve_h = max(65.0, dot_h * 0.62)
            breve_t = max(48.0, dot_h * 0.56)
            cx = bcx if upper else bx0 + bw * 0.47
            _draw_polygon(pen, _make_breve_points(cx, y_bot, breve_w, breve_h, breve_t), want_ccw)
        elif char in ("ş", "Ş"):
            upper = char == "Ş"
            depth = _cedilla_depth(glyph_set, cmap, uppercase=upper)
            _, _, dot_h = _dot_metrics(glyph_set, cmap, uppercase=upper)
            stroke = max(52.0, dot_h * 0.58)
            _draw_polygon(pen, _make_cedilla_points(bcx, by0 + 18.0, depth, stroke), want_ccw)

    return pen.getCharString(private=private), int(aw), int(lsb)


def patch_otf_turkish(otf_bytes: bytes, chars: str = TURKISH_ALL) -> tuple[bytes, str]:
    """CFF/OTF (CID veya name-keyed) fonta eksik Türkçe harfleri ekler ve doğrular."""
    cache_key = hashlib.sha1(otf_bytes).digest() + chars.encode("utf-8")
    cached = _CACHE.get(cache_key)
    if cached is not None:
        return cached

    tt = TTFont(BytesIO(otf_bytes))
    cmap = tt.getBestCmap() or {}
    missing = [ch for ch in chars if ord(ch) not in cmap]
    if not missing or "CFF " not in tt:
        return otf_bytes, ""

    cff = tt["CFF "].cff
    top = cff.topDictIndex[0]
    is_cid = hasattr(top, "ROS")
    glyph_set = tt.getGlyphSet()
    glyph_order = list(tt.getGlyphOrder())

    if is_cid:
        max_cid = 0
        for g in glyph_order:
            if g.startswith("cid"):
                with contextlib.suppress(ValueError):
                    max_cid = max(max_cid, int(g[3:]))
        ref_gn = cmap.get(ord("I")) or cmap.get(ord("s")) or glyph_order[1]
        ref_gid = tt.getGlyphID(ref_gn)
        latin_fd = int(top.FDSelect[ref_gid])
        private = top.FDArray[latin_fd].Private
    else:
        max_cid = 0
        latin_fd = 0
        private = getattr(top, "Private", None)

    base_map = {"İ": "I", "ğ": "g", "Ğ": "G", "ş": "s", "Ş": "S", "ı": "i"}
    added: list[str] = []
    new_cmap: dict[int, str] = {}

    for ch in missing:
        built = _build_composite_charstring(tt, glyph_set, cmap, ch, private)
        if built is None:
            continue
        cs, aw, lsb = built
        if is_cid:
            max_cid += 1
            new_gn = f"cid{max_cid:05d}"
            top.charset.append(new_gn)
            top.FDSelect.gidArray.append(latin_fd)
            top.CharStrings.charStringsIndex.append(cs)
            top.CharStrings.charStrings[new_gn] = len(top.CharStrings.charStringsIndex) - 1
        else:
            new_gn = f"uni{ord(ch):04X}"
            top.charset.append(new_gn)
            top.CharStrings.charStringsIndex.append(cs)
            top.CharStrings.charStrings[new_gn] = len(top.CharStrings.charStringsIndex) - 1

        glyph_order.append(new_gn)
        tt["hmtx"][new_gn] = (aw, lsb)
        base_gn = cmap.get(ord(base_map[ch]))
        if "vmtx" in tt and base_gn and base_gn in tt["vmtx"].metrics:
            tt["vmtx"][new_gn] = tt["vmtx"][base_gn]
        if "VORG" in tt and base_gn and base_gn in tt["VORG"].VOriginRecords:
            tt["VORG"].VOriginRecords[new_gn] = tt["VORG"].VOriginRecords[base_gn]

        new_cmap[ord(ch)] = new_gn
        added.append(ch)

    if not added:
        return otf_bytes, ""

    tt.setGlyphOrder(glyph_order)
    for st in tt["cmap"].tables:
        if st.isUnicode():
            for cp, gn in new_cmap.items():
                if st.format == 4 and cp > 0xFFFF:
                    continue
                st.cmap[cp] = gn

    for drop_tag in ("DSIG", "hdmx", "LTSH", "VDMX"):
        if drop_tag in tt:
            del tt[drop_tag]

    buf = BytesIO()
    tt.save(buf)
    out = buf.getvalue()

    verify_tt = TTFont(BytesIO(out))
    verify_cmap = verify_tt.getBestCmap() or {}
    for ch in added:
        if ord(ch) not in verify_cmap:
            raise ValueError(f"Font doğrulaması başarısız: '{ch}' harfi kaydedilen fontta yok.")

    res = (out, "".join(added))
    _CACHE[cache_key] = res
    return res


def patch_ufont_bytes(ufont_bytes: bytes, chars: str = TURKISH_ALL) -> tuple[bytes, str]:
    """`.ufont` zarfını açar, CFF/OTF fontu yamar, özgün son ekiyle yeniden sarar."""
    otf, trailing = unwrap_ufont(ufont_bytes)
    has_len_prefix = ufont_bytes[:4] not in (b"OTTO", b"\x00\x01\x00\x00", b"true")
    patched_otf, added = patch_otf_turkish(otf, chars=chars)
    if not added:
        return ufont_bytes, ""
    if has_len_prefix:
        return wrap_ufont(patched_otf, trailing), added
    return patched_otf, added


def render_font_preview(fonts: Mapping[str, bytes], out_path: Path) -> Path:
    """Yamalanmış `.ufont` dosyaları için yerel piksel önizleme PNG'si üretir."""
    sample = "Çç Ğğ Iı İi Öö Şş Üü — âîû ÂÎÛ — Pijamalı hasta yağız şoföre çabucak güvendi."
    row_h = 74
    width = 1480
    height = max(120, 32 + len(fonts) * row_h)
    img = Image.new("RGB", (width, height), (24, 26, 32))
    draw = ImageDraw.Draw(img)

    y = 18
    for name, raw in sorted(fonts.items()):
        otf, _ = unwrap_ufont(raw)
        try:
            fnt = ImageFont.truetype(BytesIO(otf), 26)
        except OSError:
            fnt = ImageFont.load_default()
        draw.text((20, y), name, fill=(160, 195, 255))
        draw.text((20, y + 22), sample, font=fnt, fill=(242, 244, 248))
        draw.line([(20, y + row_h - 8), (width - 20, y + row_h - 8)], fill=(50, 54, 66), width=1)
        y += row_h

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path
