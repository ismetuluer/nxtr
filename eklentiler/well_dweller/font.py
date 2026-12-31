"""Well Dweller GameMaker bitmap font yamacısı (ğ Ğ ı İ ş Ş ç Ç ö Ö ü Ü â î û Â Î Û).

Her Latin fontun kendi mevcut gliflerinden eksik Türkçe ve şapkalı harfleri türetir,
fontun kendi TPAG dikdörtgenindeki boş alana çakışmasız yerleştirir ve yeni glif kayıtlarını
`FONT` tablosuna ekler. Ek olarak yerel piksel önizlemesi üretir.
"""

from __future__ import annotations

import io
import math
from pathlib import Path

from PIL import Image, ImageDraw

from nxceviri.core.formats.base import FormatError

from . import gmwin

#: Yamanacak Latin fontlar (diyalog, başlık, alt başlık ve Scribble yedek fontu).
LATIN_FONT_NAMES: tuple[str, ...] = (
    "fnt_default",
    "fnt_default2",
    "fnt_default3",
    "fnt_title",
    "scribble_fallback_font",
)

#: Hedef Türkçe + şapkalı karakterler (18 karakter).
TARGET_CHARS: str = "çğıİöşüÇĞÖŞÜâîûÂÎÛ"


def _alpha_bbox(img: Image.Image, threshold: int = 24) -> tuple[int, int, int, int] | None:
    """Eşik üstü alfa piksellerinin sınırlayıcı kutusunu döndürür."""
    alpha = img.getchannel("A")
    mask = alpha.point(lambda a: 255 if a >= threshold else 0)
    return mask.getbbox()


def _extract_glyph_img(tex: Image.Image, fnt: gmwin.FontEntry, g: gmwin.GlyphRecord) -> Image.Image:
    x0 = fnt.tpag.src_x + g.x
    y0 = fnt.tpag.src_y + g.y
    return tex.crop((x0, y0, x0 + g.w, y0 + g.h)).copy()


def _split_components_y(img: Image.Image, threshold: int = 24) -> list[tuple[int, int]]:
    """Dikey eksende (Y) boş satırlarla ayrılan yatay mürekkep bantlarını döndürür."""
    alpha = img.getchannel("A")
    w, h = alpha.size
    buf = alpha.tobytes()
    bands: list[tuple[int, int]] = []
    in_band = False
    start = 0
    for y in range(h):
        row = buf[y * w : (y + 1) * w]
        has_ink = any(b >= threshold for b in row)
        if has_ink and not in_band:
            start = y
            in_band = True
        elif not has_ink and in_band:
            bands.append((start, y))
            in_band = False
    if in_band:
        bands.append((start, h))
    return bands


def _crop_mark_top(img: Image.Image, threshold: int = 24) -> tuple[Image.Image, int] | None:
    """Üstteki ayrı işareti (nokta, şapka, iki nokta) ve gövdeyle arasındaki boşluğu döndürür."""
    bands = _split_components_y(img, threshold)
    if len(bands) < 2:
        return None
    top_y0, top_y1 = bands[0]
    body_y0 = bands[1][0]
    sub = img.crop((0, top_y0, img.width, top_y1))
    bb = _alpha_bbox(sub, threshold)
    if bb is None:
        return None
    mark = sub.crop(bb)
    gap = max(1, body_y0 - top_y1)
    return mark, gap


def _crop_cedilla_bottom(
    cedilla_img: Image.Image,
    base_c_img: Image.Image,
    threshold: int = 24,
) -> Image.Image | None:
    """`ç`/`Ç` glifinden yalnızca taban çizgisi altındaki çengeli (cedilla) keser."""
    c_bb = _alpha_bbox(base_c_img, threshold)
    ced_bb = _alpha_bbox(cedilla_img, threshold)
    if c_bb is None or ced_bb is None:
        return None
    # Çengel, taban `c`/`C` alt kenarının hemen altından başlar (1-2 px üst üste binebilir)
    cut_y = max(ced_bb[1], c_bb[3] - 2)
    if cut_y >= ced_bb[3]:
        return None
    sub = cedilla_img.crop((0, cut_y, cedilla_img.width, ced_bb[3]))
    bb = _alpha_bbox(sub, threshold)
    if bb is None:
        return None
    return sub.crop(bb)


def _measure_stroke_width(img: Image.Image, threshold: int = 128) -> float:
    """Harf gövdesindeki (ör. `I` veya `i`) yatay mürekkep kalınlığını ölçer."""
    bb = _alpha_bbox(img, threshold)
    if bb is None:
        return 2.0
    x0, y0, x1, y1 = bb
    alpha = img.getchannel("A")
    w = alpha.width
    buf = alpha.tobytes()
    # Gövdenin orta üçte birlik kısmındaki (serifsiz) satır genişliklerinin medyanı
    mid_y0 = y0 + (y1 - y0) // 3
    mid_y1 = max(mid_y0 + 1, y1 - (y1 - y0) // 3)
    widths: list[int] = []
    for y in range(mid_y0, mid_y1):
        row = buf[y * w + x0 : y * w + x1]
        cnt = sum(1 for b in row if b >= threshold)
        if cnt > 0:
            widths.append(cnt)
    if not widths:
        return 2.0
    widths.sort()
    return float(widths[len(widths) // 2])


def _draw_breve(width: int, height: int, stroke: float) -> Image.Image:
    """4x süper örneklemeli, yumuşak kenarlıklı (antialiased) breve (`˘`) işareti çizer."""
    ss = 4
    w = max(5, width)
    h = max(3, height)
    big = Image.new("L", (w * ss, h * ss), 0)
    draw = ImageDraw.Draw(big)
    pad = max(2, round(stroke * ss * 0.6))
    # Düzgün U/kavis yayı (yarım elips alt yayı)
    pts: list[tuple[float, float]] = []
    steps = 24
    rx = (w * ss - 2 * pad) / 2.0
    ry = max(2.0, h * ss - 2 * pad)
    cx = (w * ss - 1) / 2.0
    cy = float(pad)
    for k in range(steps + 1):
        ang = math.pi * (0.06 + 0.88 * (k / steps))
        x = cx - rx * math.cos(ang)
        y = cy + ry * math.sin(ang)
        pts.append((x, y))
    lw = max(ss, round(stroke * ss))
    draw.line(pts, fill=255, width=lw, joint="curve")
    # Uçları yumuşat
    r = lw / 2.0
    for px, py in (pts[0], pts[-1]):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=255)
    small = big.resize((w, h), Image.Resampling.LANCZOS)
    rgba = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    rgba.putalpha(small)
    return rgba


def _composite_above(
    base_img: Image.Image,
    mark: Image.Image,
    gap: int,
    extra_top_margin: int = 0,
) -> Image.Image:
    """İşareti taban harfin mürekkep merkezinin üstüne, taban çizgisini koruyarak yerleştirir."""
    bb = _alpha_bbox(base_img)
    if bb is None:
        return base_img.copy()
    bx0, by0, bx1, _ = bb
    center_x = (bx0 + bx1) / 2.0
    mx = round(center_x - mark.width / 2.0)
    my = by0 - gap - mark.height

    # Mevcut glif kutusu yüksekliğini (h) koru; işaret üstten taşarsa üst sınırı 0'a yasla (taban çizgisi kaymaz!)
    out_w = max(base_img.width, mx + mark.width)
    shift_x = max(0, -mx)
    out_w = max(out_w + shift_x, base_img.width + shift_x)
    out = Image.new("RGBA", (out_w, base_img.height), (0, 0, 0, 0))
    out.alpha_composite(base_img, (shift_x, 0))
    draw_y = max(extra_top_margin, my)
    # Eğer draw_y taban harfin üstüne değiyorsa (çok uzun büyük harf), 1 px boşluk bırakmaya çalış
    if draw_y + mark.height > by0 >= mark.height + 1:
        draw_y = by0 - mark.height - 1
    out.alpha_composite(mark, (mx + shift_x, max(0, draw_y)))
    return out


def _composite_below(base_img: Image.Image, mark: Image.Image, overlap: int = 1) -> Image.Image:
    """Çengeli (cedilla) taban harfin mürekkep alt kenarına ortalayarak yerleştirir."""
    bb = _alpha_bbox(base_img)
    if bb is None:
        return base_img.copy()
    bx0, _, bx1, by1 = bb
    center_x = (bx0 + bx1) / 2.0
    mx = round(center_x - mark.width / 2.0)
    my = by1 - overlap
    # Çengel kutunun altından taşarsa kutu yüksekliğini uzatmadan son satıra sığdır
    # (GM fontlarında her glifin y=0 hizası ortaktır; yüksekliği uzatmak tabanı kaydırmaz!)
    out_h = max(base_img.height, my + mark.height)
    out_w = max(base_img.width, mx + mark.width)
    shift_x = max(0, -mx)
    out = Image.new("RGBA", (out_w + shift_x, out_h), (0, 0, 0, 0))
    out.alpha_composite(base_img, (shift_x, 0))
    out.alpha_composite(mark, (mx + shift_x, max(0, my)))
    return out


def _make_dotless_i(i_img: Image.Image) -> Image.Image:
    """`i` glifinin üstteki noktasını yumuşak biçimde temizleyip gövdesini korur."""
    out = i_img.copy()
    bands = _split_components_y(out, threshold=20)
    if len(bands) >= 2:
        dot_y0, dot_y1 = bands[0]
        # Nokta satırlarını (gövdenin hemen üstüne kadar) temizle
        clear_end = min(bands[1][0], dot_y1 + 1)
        px = out.load()
        assert px is not None
        for y in range(dot_y0, clear_end):
            for x in range(out.width):
                px[x, y] = (0, 0, 0, 0)
    return out


def _synthesize_missing_glyphs(
    tex: Image.Image,
    fnt: gmwin.FontEntry,
) -> list[tuple[int, Image.Image, int, int]]:
    """Fontta eksik olan hedef karakterleri (code, rgba_img, shift, offset) listesi olarak üretir."""
    by_code = {g.code: g for g in fnt.glyphs}
    missing = [ch for ch in TARGET_CHARS if ord(ch) not in by_code]
    if not missing:
        return []

    def get_img(ch: str) -> Image.Image | None:
        g = by_code.get(ord(ch))
        return _extract_glyph_img(tex, fnt, g) if g is not None else None

    # Yardımcı işaretleri fontun kendi mevcut gliflerinden çıkar
    i_img = get_img("i")
    cap_i_img = get_img("I")
    dot_mark: tuple[Image.Image, int] | None = _crop_mark_top(i_img) if i_img is not None else None
    if dot_mark is None:
        dot_img = get_img(".")
        if dot_img is not None:
            bb = _alpha_bbox(dot_img)
            if bb is not None:
                dot_mark = (dot_img.crop(bb), max(1, fnt.tpag.src_h // 256 + 1))

    # İki nokta (¨) — ö/Ö varsa oradan, yoksa tek noktadan çift nokta kur
    umlaut_lower: tuple[Image.Image, int] | None = None
    umlaut_upper: tuple[Image.Image, int] | None = None
    for ch in ("ö", "ü", "ä"):
        im = get_img(ch)
        if im is not None:
            umlaut_lower = _crop_mark_top(im)
            if umlaut_lower is not None:
                break
    for ch in ("Ö", "Ü", "Ä"):
        im = get_img(ch)
        if im is not None:
            umlaut_upper = _crop_mark_top(im)
            if umlaut_upper is not None:
                break
    if umlaut_lower is None and dot_mark is not None:
        dm, dg = dot_mark
        sep = max(1, dm.width)
        pair = Image.new("RGBA", (dm.width * 2 + sep, dm.height), (0, 0, 0, 0))
        pair.alpha_composite(dm, (0, 0))
        pair.alpha_composite(dm, (dm.width + sep, 0))
        umlaut_lower = (pair, dg)
    if umlaut_upper is None:
        umlaut_upper = umlaut_lower

    # Şapka (^) — â/ê/î veya Â/Ê veya ASCII '^'
    circ_lower: tuple[Image.Image, int] | None = None
    circ_upper: tuple[Image.Image, int] | None = None
    for ch in ("â", "ê", "î", "û", "ô"):
        im = get_img(ch)
        if im is not None:
            circ_lower = _crop_mark_top(im)
            if circ_lower is not None:
                break
    for ch in ("Â", "Ê", "Ô"):
        im = get_img(ch)
        if im is not None:
            circ_upper = _crop_mark_top(im)
            if circ_upper is not None:
                break
    if circ_lower is None:
        caret = get_img("^")
        if caret is not None:
            bb = _alpha_bbox(caret)
            if bb is not None:
                circ_lower = (caret.crop(bb), max(1, dot_mark[1] if dot_mark else 1))
    if circ_upper is None:
        circ_upper = circ_lower

    # Çengel (cedilla) — ç/Ç'den, yoksa virgülden
    ced_lower: Image.Image | None = None
    ced_upper: Image.Image | None = None
    c_img = get_img("c")
    cc_img = get_img("ç")
    if c_img is not None and cc_img is not None:
        ced_lower = _crop_cedilla_bottom(cc_img, c_img)
    cap_c_img = get_img("C")
    cap_cc_img = get_img("Ç")
    if cap_c_img is not None and cap_cc_img is not None:
        ced_upper = _crop_cedilla_bottom(cap_cc_img, cap_c_img)
    if ced_lower is None:
        ced_lower = ced_upper
    if ced_upper is None:
        ced_upper = ced_lower
    if ced_lower is None:
        comma = get_img(",")
        if comma is not None:
            bb = _alpha_bbox(comma)
            if bb is not None:
                ced_lower = comma.crop(bb)
                ced_upper = ced_lower

    # Breve (˘) ölçüleri: mevcut şapka veya küçük harf genişliğinden + çizgi kalınlığından türetilir
    ref_g = get_img("g")
    ref_cap_g = get_img("G")
    ref_bb_g = _alpha_bbox(ref_g) if ref_g is not None else None
    ref_bb_cap_g = _alpha_bbox(ref_cap_g) if ref_cap_g is not None else None
    g_w = (ref_bb_g[2] - ref_bb_g[0]) if ref_bb_g else 8
    cap_g_w = (ref_bb_cap_g[2] - ref_bb_cap_g[0]) if ref_bb_cap_g else 10
    if circ_lower is not None:
        breve_w_lo = max(5, round(circ_lower[0].width * 0.92))
        breve_h_lo = max(3, round(circ_lower[0].height * 0.85))
        breve_gap_lo = circ_lower[1]
    else:
        breve_w_lo = max(5, round(g_w * 0.70))
        breve_h_lo = max(3, round(g_w * 0.36))
        breve_gap_lo = max(1, dot_mark[1] if dot_mark else 1)

    if circ_upper is not None:
        breve_w_up = max(5, round(circ_upper[0].width * 0.92))
        breve_h_up = max(3, round(circ_upper[0].height * 0.85))
        breve_gap_up = circ_upper[1]
    else:
        breve_w_up = max(5, round(cap_g_w * 0.60))
        breve_h_up = max(3, round(cap_g_w * 0.32))
        breve_gap_up = breve_gap_lo

    # Breve çizgi kalınlığını fontun kendi gövde çizgi kalınlığından (I / i) ölç:
    # İnce başlık fontları (Glass Antiqua) ince yay, kalın fontlar (Texturina Black) kalın yay alır.
    stem_lo = _measure_stroke_width(i_img) if i_img is not None else 2.0
    stem_up = _measure_stroke_width(cap_i_img) if cap_i_img is not None else stem_lo
    stroke_lo = max(1.1, min(breve_h_lo * 0.34, stem_lo * 0.62))
    stroke_up = max(1.2, min(breve_h_up * 0.34, stem_up * 0.62))
    breve_lo = _draw_breve(breve_w_lo, breve_h_lo, stroke_lo)
    breve_up = _draw_breve(breve_w_up, breve_h_up, stroke_up)

    # Üst boşluk (gap): büyük harflerde mevcut Â/Ö varsa onların boşluğu, yoksa dot_mark boşluğu
    upper_dot_gap = (
        umlaut_upper[1]
        if umlaut_upper is not None
        else (circ_upper[1] if circ_upper is not None else (dot_mark[1] if dot_mark else 1))
    )

    out: list[tuple[int, Image.Image, int, int]] = []
    for ch in missing:
        img: Image.Image | None = None
        base_rec: gmwin.GlyphRecord | None = None
        if ch == "ı" and i_img is not None:
            base_rec = by_code[ord("i")]
            img = _make_dotless_i(i_img)
        elif ch == "İ" and cap_i_img is not None and dot_mark is not None:
            base_rec = by_code[ord("I")]
            img = _composite_above(cap_i_img, dot_mark[0], upper_dot_gap)
        elif ch == "ş" and "s" in (chr(k) for k in by_code) and ced_lower is not None:
            base_rec = by_code[ord("s")]
            s_im = get_img("s")
            assert s_im is not None
            img = _composite_below(s_im, ced_lower, overlap=1)
        elif ch == "Ş" and ord("S") in by_code and ced_upper is not None:
            base_rec = by_code[ord("S")]
            cap_s_im = get_img("S")
            assert cap_s_im is not None
            img = _composite_below(cap_s_im, ced_upper, overlap=1)
        elif ch == "ğ" and ref_g is not None:
            base_rec = by_code[ord("g")]
            img = _composite_above(ref_g, breve_lo, breve_gap_lo)
        elif ch == "Ğ" and ref_cap_g is not None:
            base_rec = by_code[ord("G")]
            img = _composite_above(ref_cap_g, breve_up, breve_gap_up)
        elif ch == "Î" and cap_i_img is not None and circ_upper is not None:
            base_rec = by_code[ord("I")]
            img = _composite_above(cap_i_img, circ_upper[0], circ_upper[1])
        elif ch == "Û" and ord("U") in by_code and circ_upper is not None:
            base_rec = by_code[ord("U")]
            cap_u_im = get_img("U")
            assert cap_u_im is not None
            img = _composite_above(cap_u_im, circ_upper[0], circ_upper[1])
        elif ch == "ç" and c_img is not None and ced_lower is not None:
            base_rec = by_code[ord("c")]
            img = _composite_below(c_img, ced_lower, overlap=1)
        elif ch == "Ç" and cap_c_img is not None and ced_upper is not None:
            base_rec = by_code[ord("C")]
            img = _composite_below(cap_c_img, ced_upper, overlap=1)
        elif ch == "ö" and ord("o") in by_code and umlaut_lower is not None:
            base_rec = by_code[ord("o")]
            o_im = get_img("o")
            assert o_im is not None
            img = _composite_above(o_im, umlaut_lower[0], umlaut_lower[1])
        elif ch == "Ö" and ord("O") in by_code and umlaut_upper is not None:
            base_rec = by_code[ord("O")]
            cap_o_im = get_img("O")
            assert cap_o_im is not None
            img = _composite_above(cap_o_im, umlaut_upper[0], umlaut_upper[1])
        elif ch == "ü" and ord("u") in by_code and umlaut_lower is not None:
            base_rec = by_code[ord("u")]
            u_im = get_img("u")
            assert u_im is not None
            img = _composite_above(u_im, umlaut_lower[0], umlaut_lower[1])
        elif ch == "Ü" and ord("U") in by_code and umlaut_upper is not None:
            base_rec = by_code[ord("U")]
            cap_u_im2 = get_img("U")
            assert cap_u_im2 is not None
            img = _composite_above(cap_u_im2, umlaut_upper[0], umlaut_upper[1])
        elif ch == "â" and ord("a") in by_code and circ_lower is not None:
            base_rec = by_code[ord("a")]
            a_im = get_img("a")
            assert a_im is not None
            img = _composite_above(a_im, circ_lower[0], circ_lower[1])
        elif ch == "Â" and ord("A") in by_code and circ_upper is not None:
            base_rec = by_code[ord("A")]
            cap_a_im = get_img("A")
            assert cap_a_im is not None
            img = _composite_above(cap_a_im, circ_upper[0], circ_upper[1])
        elif ch == "î" and i_img is not None and circ_lower is not None:
            base_rec = by_code[ord("i")]
            img = _composite_above(_make_dotless_i(i_img), circ_lower[0], circ_lower[1])
        elif ch == "û" and ord("u") in by_code and circ_lower is not None:
            base_rec = by_code[ord("u")]
            u_im = get_img("u")
            assert u_im is not None
            img = _composite_above(u_im, circ_lower[0], circ_lower[1])

        if img is not None and base_rec is not None:
            # Genişlik arttıysa yatay merkez hizalaması için offset'i ayarla
            dx = (img.width - base_rec.w) // 2
            out.append((ord(ch), img, base_rec.shift, base_rec.offset - dx))
    return out


def patch_latin_fonts(
    data: bytes,
    parsed: gmwin.ParsedGmWin,
) -> tuple[list[gmwin.FontEntry], dict[int, Image.Image], list[str]]:
    """5 Latin fonta eksik Türkçe ve şapkalı harfleri ekler.

    Dönüş: (güncellenmiş tüm FontEntry listesi, değişen tex_id -> RGBA Image, font_notes).
    """
    fonts = gmwin.read_fonts(data, parsed)
    tex_cache: dict[int, Image.Image] = {}
    notes: list[str] = []

    def get_tex(tid: int) -> Image.Image:
        if tid not in tex_cache:
            tex_cache[tid] = gmwin.read_texture_image(data, parsed, tid)
        return tex_cache[tid]

    target_set = set(LATIN_FONT_NAMES)
    for fnt in fonts:
        if fnt.name not in target_set:
            continue
        tex = get_tex(fnt.tex_id)
        synthesized = _synthesize_missing_glyphs(tex, fnt)
        if not synthesized:
            continue

        # Fontun TPAG alanı içinde en alttaki dolu satırdan sonrasına satır satır yerleştir
        max_y = max((g.y + g.h for g in fnt.glyphs), default=0)
        pad = 2
        cur_x = pad
        cur_y = max_y + pad
        row_h = 0
        added_chars: list[str] = []

        for code, gimg, shift, offset in synthesized:
            gw, gh = gimg.size
            if cur_x + gw + pad > fnt.tpag.src_w:
                cur_x = pad
                cur_y += row_h + pad
                row_h = 0
            if cur_y + gh + pad > fnt.tpag.src_h:
                raise FormatError(
                    f"Font atlasında yer kalmadı: {fnt.name} "
                    f"(gerekli y={cur_y + gh + pad}, alan={fnt.tpag.src_w}x{fnt.tpag.src_h})."
                )
            # TPAG hedef bölgesini temizle ve yeni glifi çiz
            dst_x = fnt.tpag.src_x + cur_x
            dst_y = fnt.tpag.src_y + cur_y
            tex.paste(gimg, (dst_x, dst_y))
            fnt.glyphs.append(
                gmwin.GlyphRecord(
                    code=code,
                    x=cur_x,
                    y=cur_y,
                    w=gw,
                    h=gh,
                    shift=shift,
                    offset=offset,
                )
            )
            cur_x += gw + pad
            row_h = max(row_h, gh)
            added_chars.append(chr(code))

        if added_chars:
            notes.append(f"{fnt.name} ({fnt.display_name}): {' '.join(added_chars)}")

    return fonts, tex_cache, notes


def encode_png(img: Image.Image) -> bytes:
    """RGBA görüntüyü sıkıştırılmış PNG baytlarına çevirir."""
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True, compress_level=6)
    return buf.getvalue()


def render_font_preview(
    gm_data: bytes,
    out_path: Path,
    sample_text: str = "Pijamalı hasta yağız şoföre çabucak güvendi. Ğğ İı Şş Çç Öö Üü Ââ Îî Ûû",
) -> Path:
    """Yamalanmış 5 Latin fontun yerel piksel önizlemesini taban çizgisi kılavuzuyla üretir."""
    parsed = gmwin.parse_game_win(gm_data)
    fonts = {f.name: f for f in gmwin.read_fonts(gm_data, parsed)}
    tex_cache: dict[int, Image.Image] = {}

    def get_tex(tid: int) -> Image.Image:
        if tid not in tex_cache:
            tex_cache[tid] = gmwin.read_texture_image(gm_data, parsed, tid)
        return tex_cache[tid]

    rows: list[tuple[str, Image.Image, int]] = []
    for fname in LATIN_FONT_NAMES:
        fnt = fonts.get(fname)
        if fnt is None:
            continue
        tex = get_tex(fnt.tex_id)
        by_code = {g.code: g for g in fnt.glyphs}
        # Satır genişliği ve yüksekliği
        text = sample_text if fname != "fnt_title" else "WELL DWELLER — Ğğ İı Şş Çç Öö Üü Ââ Îî Ûû"
        total_w = sum(by_code[ord(c)].shift for c in text if ord(c) in by_code) + 40
        max_h = max((by_code[ord(c)].h for c in text if ord(c) in by_code), default=40) + 16
        line_img = Image.new("RGBA", (max(400, total_w), max_h), (24, 26, 32, 255))
        # Taban çizgisini 'A' glifinin mürekkep alt kenarından ölç
        ref_cap_a = by_code.get(ord("A"))
        baseline_y = max_h - 12
        if ref_cap_a is not None:
            a_im = _extract_glyph_img(tex, fnt, ref_cap_a)
            bb = _alpha_bbox(a_im)
            if bb is not None:
                baseline_y = 8 + bb[3]
        draw = ImageDraw.Draw(line_img)
        draw.line([(0, baseline_y), (line_img.width, baseline_y)], fill=(70, 140, 220, 180), width=1)
        pen_x = 16
        for ch in text:
            g = by_code.get(ord(ch))
            if g is None:
                continue
            gim = _extract_glyph_img(tex, fnt, g)
            line_img.alpha_composite(gim, (max(0, pen_x + g.offset), 8))
            pen_x += g.shift
        # Çok geniş başlık fontunu (fnt_title) 0.5x ölçekle ki önizleme okunaklı olsun
        if fname == "fnt_title" and line_img.width > 1800:
            line_img = line_img.resize((line_img.width // 2, line_img.height // 2), Image.Resampling.LANCZOS)
            baseline_y //= 2
        rows.append((f"{fname} ({fnt.display_name}, {len(fnt.glyphs)} glif)", line_img, baseline_y))

    canvas_w = max((r[1].width for r in rows), default=800) + 32
    canvas_h = sum(r[1].height + 34 for r in rows) + 24
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (18, 20, 24, 255))
    cdraw = ImageDraw.Draw(canvas)
    y = 12
    for title, row_im, _ in rows:
        cdraw.text((16, y), title, fill=(235, 220, 140, 255))
        y += 20
        canvas.alpha_composite(row_im, (16, y))
        y += row_im.height + 14

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path
