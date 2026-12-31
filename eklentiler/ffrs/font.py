"""FINAL FANTASY RESONANCE (UE5 `.ufont`) Türkçe font yamacısı ve yerel piksel önizleme üreticisi.

`FFRS/Content/UI/Font/FontFace/SE/*.ufont` içindeki 10 Square Enix Latin TrueType fontu
4 bayt `<I` uzunluk + ham TTF + 4 bayt `00 00 00 00` zarfındadır. Bu modül eksik Türkçe
harfleri (`ğ Ğ ı İ ş Ş` vb.) her fontun kendi çiziminden (bileşik/türetilmiş TrueType
glifleriyle) üretir, yeniden okuyup doğrular ve isteğe bağlı yerel piksel önizlemesi üretir.
"""

from __future__ import annotations

import io
import struct
from collections.abc import Mapping
from pathlib import Path

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent, GlyphCoordinates
from PIL import Image, ImageDraw, ImageFont

TURKISH_REQUIRED = "çğıİöşüÇĞÖŞÜâîû"

SE_FONT_PREFIX = "FFRS/Content/UI/Font/FontFace/SE/"
SE_FONT_SUFFIX = ".ufont"


def unwrap_ufont(data: bytes) -> tuple[bytes, bytes]:
    """`.ufont` zarfını açar: `(ttf_bytes, trailing_bytes)`."""
    if len(data) < 12:
        raise ValueError(".ufont verisi çok kısa.")
    length = int(struct.unpack_from("<I", data, 0)[0])
    if 4 + length <= len(data) and data[4:8] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return data[4 : 4 + length], data[4 + length :]
    if data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return data, b""
    raise ValueError("Geçerli bir TrueType/OpenType .ufont verisi değil.")


def wrap_ufont(ttf_bytes: bytes, trailing: bytes = b"\x00\x00\x00\x00") -> bytes:
    """TTF baytlarını `.ufont` zarfına sarar."""
    return struct.pack("<I", len(ttf_bytes)) + ttf_bytes + trailing


def _glyph_bounds(glyf_table: object, gname: str) -> tuple[int, int, int, int]:
    g = glyf_table[gname]  # type: ignore[index]
    g.recalcBounds(glyf_table)
    return int(g.xMin), int(g.yMin), int(g.xMax), int(g.yMax)


def _split_contours(glyph: Glyph, glyf_table: object) -> list[tuple[list[tuple[int, int]], list[int]]]:
    """Bir basit glifin konturlarını `(noktalar, bayraklar)` listesi olarak döndürür."""
    coords, end_pts, flags = glyph.getCoordinates(glyf_table)
    contours: list[tuple[list[tuple[int, int]], list[int]]] = []
    start = 0
    for end in end_pts:
        pts = [(int(coords[i][0]), int(coords[i][1])) for i in range(start, end + 1)]
        fl = [int(flags[i]) for i in range(start, end + 1)]
        contours.append((pts, fl))
        start = end + 1
    return contours


def _glyph_from_contours(contours: list[tuple[list[tuple[int, int]], list[int]]]) -> Glyph:
    g = Glyph()
    g.numberOfContours = len(contours)
    all_pts: list[tuple[int, int]] = []
    all_flags: list[int] = []
    end_pts: list[int] = []
    for pts, fl in contours:
        all_pts.extend(pts)
        all_flags.extend(fl)
        end_pts.append(len(all_pts) - 1)
    g.coordinates = GlyphCoordinates(all_pts)
    g.flags = bytearray(all_flags)
    g.endPtsOfContours = end_pts
    g.program = ttProgram.Program()
    return g


def _build_breve_glyph(x_height: int, stem_w: int) -> Glyph:
    """Fontun x-yüksekliğine ve çizgi kalınlığına uygun temiz kuadratik yay (breve) glifi."""
    half_w = max(int(x_height * 0.28), 80)
    h = max(int(x_height * 0.19), 55)
    t = max(int(stem_w * 0.65), 24)
    y0 = x_height + max(int(x_height * 0.14), 45)
    y_top = y0 + h

    pen = TTGlyphPen(None)
    pen.moveTo((-half_w, y_top))
    pen.qCurveTo((-half_w // 2, y0 - t // 3), (0, y0), (half_w // 2, y0 - t // 3), (half_w, y_top))
    pen.lineTo((half_w - t, y_top))
    pen.qCurveTo((half_w // 2 - t // 2, y0 + t), (0, y0 + t), (-half_w // 2 + t // 2, y0 + t), (-half_w + t, y_top))
    pen.closePath()
    return pen.glyph()


def _make_composite(base_name: str, mark_name: str, dx: int, dy: int) -> Glyph:
    g = Glyph()
    g.numberOfContours = -1
    c1 = GlyphComponent()
    c1.glyphName = base_name
    c1.x = 0
    c1.y = 0
    c1.flags = 0x0002 | 0x0200  # ARGS_ARE_XY_VALUES | USE_MY_METRICS
    c2 = GlyphComponent()
    c2.glyphName = mark_name
    c2.x = int(dx)
    c2.y = int(dy)
    c2.flags = 0x0002  # ARGS_ARE_XY_VALUES
    g.components = [c1, c2]
    return g


def _add_to_cmap(tt: TTFont, codepoint: int, glyph_name: str) -> None:
    cmap = tt["cmap"]
    for table in cmap.tables:
        if table.isUnicode():
            table.cmap[codepoint] = glyph_name


def _ensure_glyph(
    tt: TTFont,
    codepoint: int,
    glyph_name: str,
    glyph: Glyph,
    advance: int,
    lsb: int,
) -> None:
    glyf = tt["glyf"]
    hmtx = tt["hmtx"]
    if glyph_name not in tt.getGlyphOrder():
        tt.setGlyphOrder([*tt.getGlyphOrder(), glyph_name])
    glyf[glyph_name] = glyph
    glyph.recalcBounds(glyf)
    hmtx[glyph_name] = (advance, lsb)
    _add_to_cmap(tt, codepoint, glyph_name)


def patch_ttf_turkish(ttf_bytes: bytes) -> tuple[bytes, str]:
    """TrueType fonta eksik Türkçe harfleri ekler. Döndürür: `(yeni_ttf, eklenen_harfler)`."""
    tt = TTFont(io.BytesIO(ttf_bytes))
    cmap = tt.getBestCmap() or {}
    missing = [ch for ch in TURKISH_REQUIRED if ord(ch) not in cmap]
    if not missing:
        return ttf_bytes, ""
    if "glyf" not in tt:
        raise ValueError("Yalnızca TrueType (glyf) fontlar desteklenir.")

    glyf = tt["glyf"]
    hmtx = tt["hmtx"]

    # Referans ölçüler
    g_i = cmap.get(ord("i"))
    g_I = cmap.get(ord("I"))
    g_g = cmap.get(ord("g"))
    g_G = cmap.get(ord("G"))
    g_s = cmap.get(ord("s"))
    g_S = cmap.get(ord("S"))

    x_height = _glyph_bounds(glyf, g_g)[3] if g_g else 500
    cap_height = _glyph_bounds(glyf, g_I)[3] if g_I else 700
    stem_w = max(40, int((_glyph_bounds(glyf, g_I)[2] - _glyph_bounds(glyf, g_I)[0]) * 0.45)) if g_I else 70

    # 1. dotlessi (ı) ve dotaccent (nokta) hazırlığı
    dot_glyph_name: str | None = cmap.get(0x02D9)
    dotless_glyph: Glyph | None = None
    dot_contours: list[tuple[list[tuple[int, int]], list[int]]] = []

    if g_i and not glyf[g_i].isComposite():
        contours = _split_contours(glyf[g_i], glyf)
        if len(contours) >= 2:
            # En yüksek min_y değerine sahip kontur üst noktadır
            top_idx = max(range(len(contours)), key=lambda k: min(pt[1] for pt in contours[k][0]))
            stem_contours = [c for k, c in enumerate(contours) if k != top_idx]
            dot_contours = [contours[top_idx]]
            dotless_glyph = _glyph_from_contours(stem_contours)

    if dot_glyph_name is None and dot_contours:
        dot_glyph_name = "tr_dotaccent"
        dot_g = _glyph_from_contours(dot_contours)
        if dot_glyph_name not in tt.getGlyphOrder():
            tt.setGlyphOrder([*tt.getGlyphOrder(), dot_glyph_name])
        glyf[dot_glyph_name] = dot_g
        dot_g.recalcBounds(glyf)
        hmtx[dot_glyph_name] = (0, int(dot_g.xMin))

    # 2. breve hazırlığı
    breve_name: str | None = cmap.get(0x02D8)
    if breve_name is None:
        breve_name = "tr_breve"
        bg = _build_breve_glyph(x_height, stem_w)
        if breve_name not in tt.getGlyphOrder():
            tt.setGlyphOrder([*tt.getGlyphOrder(), breve_name])
        glyf[breve_name] = bg
        bg.recalcBounds(glyf)
        hmtx[breve_name] = (0, int(bg.xMin))

    # 3. cedilla hazırlığı
    cedilla_name: str | None = cmap.get(0x00B8)

    added: list[str] = []

    # ı (U+0131)
    if ord("ı") not in cmap and g_i and dotless_glyph is not None:
        adv, lsb = hmtx[g_i]
        _ensure_glyph(tt, ord("ı"), "dotlessi", dotless_glyph, adv, lsb)
        added.append("ı")

    # İ (U+0130)
    if ord("İ") not in cmap and g_I and dot_glyph_name:
        bx0, _, bx1, by1 = _glyph_bounds(glyf, g_I)
        mx0, my0, mx1, _ = _glyph_bounds(glyf, dot_glyph_name)
        dx = ((bx0 + bx1) - (mx0 + mx1)) // 2
        gap = max(int(cap_height * 0.08), 35)
        dy = (by1 + gap) - my0
        adv, lsb = hmtx[g_I]
        _ensure_glyph(tt, ord("İ"), "Idotaccent", _make_composite(g_I, dot_glyph_name, dx, dy), adv, lsb)
        added.append("İ")

    # ğ (U+011F) ve Ğ (U+011E)
    for ch, base_g, gname in (("ğ", g_g, "gbreve"), ("Ğ", g_G, "Gbreve")):
        if ord(ch) not in cmap and base_g and breve_name:
            bx0, _, bx1, by1 = _glyph_bounds(glyf, base_g)
            mx0, my0, mx1, _ = _glyph_bounds(glyf, breve_name)
            dx = ((bx0 + bx1) - (mx0 + mx1)) // 2
            gap = max(int(x_height * 0.11), 35)
            dy = (by1 + gap) - my0
            adv, lsb = hmtx[base_g]
            _ensure_glyph(tt, ord(ch), gname, _make_composite(base_g, breve_name, dx, dy), adv, lsb)
            added.append(ch)

    # ş (U+015F) ve Ş (U+015E)
    for ch, base_g, gname in (("ş", g_s, "scedilla"), ("Ş", g_S, "Scedilla")):
        if ord(ch) not in cmap and base_g and cedilla_name:
            bx0, by0, bx1, _ = _glyph_bounds(glyf, base_g)
            mx0, _, mx1, my1 = _glyph_bounds(glyf, cedilla_name)
            dx = ((bx0 + bx1) - (mx0 + mx1)) // 2
            dy = by0 - my1 + max(int(stem_w * 0.25), 10)
            adv, lsb = hmtx[base_g]
            _ensure_glyph(tt, ord(ch), gname, _make_composite(base_g, cedilla_name, dx, dy), adv, lsb)
            added.append(ch)

    if not added:
        return ttf_bytes, ""

    # maxp ve post tablosu uyumu (format 2.0 yerine güvenli 3.0'a gerek kalmadan fontTools günceller)
    buf = io.BytesIO()
    tt.save(buf)
    patched = buf.getvalue()

    # Yeniden okuyup doğrula
    verify = TTFont(io.BytesIO(patched))
    vcmap = verify.getBestCmap() or {}
    still_missing = [ch for ch in TURKISH_REQUIRED if ord(ch) not in vcmap]
    if still_missing:
        raise ValueError(f"Font yaması doğrulaması başarısız; eksik kalanlar: {''.join(still_missing)}")
    return patched, "".join(added)


def patch_ufont(data: bytes) -> tuple[bytes, str]:
    """`.ufont` dosyasını açar, Türkçe harfleri yamalar ve tekrar `.ufont` zarfına sarar."""
    ttf, trailing = unwrap_ufont(data)
    patched_ttf, added = patch_ttf_turkish(ttf)
    if not added:
        return data, ""
    return wrap_ufont(patched_ttf, trailing), added


def render_font_preview(fonts: Mapping[str, bytes], out_path: Path) -> Path:
    """Yamalanmış TTF/ufont dosyalarının yerel piksel önizlemesini PNG olarak üretir."""
    sample_tr = "Pijamalı hasta yağız şoföre çabucak güvendi. ĞÜŞİÖÇ ğüşiöç âîû"
    sample_game = "FINAL FANTASY RESONANCE — Yeni Oyun · Kayıt · Ayarlar · Şövalye · İksir"
    rows = len(fonts)
    row_h = 84
    width = 1280
    height = 60 + rows * row_h
    img = Image.new("RGB", (width, height), (20, 22, 28))
    draw = ImageDraw.Draw(img)
    draw.text((20, 16), "FFRS Türkçe Font Yaması Yerel Piksel Önizlemesi", fill=(230, 200, 120))

    y = 56
    for name, raw in sorted(fonts.items()):
        ttf, _ = unwrap_ufont(raw)
        fnt = ImageFont.truetype(io.BytesIO(ttf), 24)
        draw.line([(16, y - 4), (width - 16, y - 4)], fill=(50, 56, 70), width=1)
        draw.text((20, y), name, fill=(140, 190, 255))
        draw.text((20, y + 20), sample_tr, font=fnt, fill=(245, 245, 245))
        draw.text((20, y + 50), sample_game, font=fnt, fill=(200, 220, 200))
        y += row_h

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path
