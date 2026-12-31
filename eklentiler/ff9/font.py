"""FINAL FANTASY IX (Switch) font yaması: s_fa.mpc (TBUDGoStd-Bold TrueType).

Switch sürümü ana fontunu `Data/resources.assets` içindeki `embeddedasset/fa/s_fa.mpc`
TextAsset'inde saklar. Bu dosya, ilk 1024 bayt ile son 1024 baytın yer değiştirildiği bir
UnityFS AssetBundle'dır (`s0.bin`). İçindeki `TBUDGoStd-Bold` TrueType fontunda 18 Türkçe
ve şapkalı harften 13'ü (ç Ç ı ö Ö ü Ü â Â î Î û Û) yerleşiktir; eksik 5 harf (ğ Ğ İ ş Ş)
fontun kendi gliflerinden (g, G, I, s, S + uni0306 breve, cedilla, i noktası) composite /
kontur kopyasıyla türetilerek eklenir.
"""

from __future__ import annotations

import copy
import io
from pathlib import Path

import UnityPy
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from PIL import Image, ImageDraw, ImageFont

MPC_SWAP_SIZE = 1024
REQUIRED_TR_CHARS = "çÇğĞıİöÖşŞüÜâÂîÎûÛ"


def swap_mpc_ends(data: bytes) -> bytes:
    """`s_fa.mpc` / `p_fa.mpc` ilk 1024 bayt ↔ son 1024 bayt takasını açar veya geri uygular."""
    if len(data) < MPC_SWAP_SIZE * 2:
        raise ValueError(f"MPC font verisi çok kısa ({len(data)} bayt).")
    return data[-MPC_SWAP_SIZE:] + data[MPC_SWAP_SIZE:-MPC_SWAP_SIZE] + data[:MPC_SWAP_SIZE]


def _glyph_bbox(glyf: object, name: str) -> tuple[int, int, int, int]:
    g = glyf[name]  # type: ignore[index]
    g.recalcBounds(glyf)
    if getattr(g, "numberOfContours", 0) == 0:
        return (0, 0, 0, 0)
    return (int(g.xMin), int(g.yMin), int(g.xMax), int(g.yMax))


def _extract_i_dot_glyph(tt: TTFont) -> str:
    """`i` glifinin en üst konturunu (nokta) ayrı bir yardımcı glif olarak kopyalar."""
    glyf = tt["glyf"]
    hmtx = tt["hmtx"]
    cmap = tt.getBestCmap() or {}
    dot_name = "nxtr_dotaccent"
    if dot_name in glyf:
        return dot_name

    i_name = cmap.get(ord("i"))
    if not i_name or i_name not in glyf:
        raise ValueError("Fontta 'i' glifi bulunamadı; İ noktası türetilemiyor.")

    ig = glyf[i_name]
    coords, end_pts, flags = ig.getCoordinates(glyf)
    # Konturları y ortalamasına göre ayır; en yüksek kontur noktadır
    contours: list[tuple[float, int, int]] = []
    start = 0
    for ep in end_pts:
        ys = [coords[k][1] for k in range(start, ep + 1)]
        contours.append((sum(ys) / len(ys), start, ep))
        start = ep + 1

    if len(contours) < 2:
        raise ValueError("Fonttaki 'i' glifi birden fazla kontur içermiyor.")

    _, c_start, c_end = max(contours, key=lambda c: c[0])
    dot_glyph = Glyph()
    dot_glyph.numberOfContours = 1
    dot_glyph.coordinates = type(coords)(coords[c_start : c_end + 1])
    dot_glyph.endPtsOfContours = [c_end - c_start]
    dot_glyph.flags = type(flags)(flags[c_start : c_end + 1])
    dot_glyph.program = copy.deepcopy(ig.program) if hasattr(ig, "program") else None
    if dot_glyph.program is not None:
        dot_glyph.program.fromBytecode(b"")
    dot_glyph.recalcBounds(glyf)

    glyf[dot_name] = dot_glyph
    hmtx.metrics[dot_name] = (hmtx.metrics[i_name][0], int(dot_glyph.xMin))
    return dot_name


def _make_composite(
    glyf: object,
    base_name: str,
    mark_name: str,
    dx: int,
    dy: int,
) -> Glyph:
    comp_base = GlyphComponent()
    comp_base.glyphName = base_name
    comp_base.x = 0
    comp_base.y = 0
    comp_base.flags = 0x0002 | 0x0200  # ARGS_ARE_XY_VALUES | USE_MY_METRICS

    comp_mark = GlyphComponent()
    comp_mark.glyphName = mark_name
    comp_mark.x = int(dx)
    comp_mark.y = int(dy)
    comp_mark.flags = 0x0002

    g = Glyph()
    g.numberOfContours = -1
    g.components = [comp_base, comp_mark]
    g.recalcBounds(glyf)
    return g


def _add_to_cmaps(tt: TTFont, cp: int, glyph_name: str) -> None:
    for table in tt["cmap"].tables:
        if table.isUnicode():
            table.cmap[cp] = glyph_name


def patch_ttf_bytes(ttf_bytes: bytes) -> tuple[bytes, str]:
    """TrueType (`glyf`) font baytlarına eksik Türkçe harfleri (`ğ Ğ İ ş Ş`) ekler.

    Dönüş: `(yamali_ttf_baytlari, eklenen_harfler_str)`.
    """
    tt = TTFont(io.BytesIO(ttf_bytes))
    if "glyf" not in tt:
        raise ValueError("Font TrueType (glyf) biçiminde değil.")

    cmap = tt.getBestCmap() or {}
    missing = [ch for ch in REQUIRED_TR_CHARS if ord(ch) not in cmap]
    if not missing:
        return ttf_bytes, ""

    glyf = tt["glyf"]
    hmtx = tt["hmtx"]
    upm = int(tt["head"].unitsPerEm)
    gap = max(25, round(upm * 0.055))

    # Aksan gliflerini bul
    breve_name = cmap.get(0x02D8) or cmap.get(0x0306)
    cedilla_name = cmap.get(0x00B8) or cmap.get(0x0327)
    dot_name: str | None = cmap.get(0x02D9)

    added: list[str] = []
    # Hedef tarifler: (char, glyph_name, base_char, mark_kind)
    specs = [
        ("ğ", "gbreve", "g", "breve"),
        ("Ğ", "Gbreve", "G", "breve"),
        ("İ", "Idotaccent", "I", "dot"),
        ("ş", "scedilla", "s", "cedilla"),
        ("Ş", "Scedilla", "S", "cedilla"),
    ]

    for ch, gname, base_ch, mark_kind in specs:
        if ord(ch) in cmap:
            continue
        base_name = cmap.get(ord(base_ch))
        if not base_name or base_name not in glyf:
            continue

        if mark_kind == "breve":
            mark_name = breve_name
        elif mark_kind == "cedilla":
            mark_name = cedilla_name
        elif mark_kind == "dot":
            if dot_name is None:
                dot_name = _extract_i_dot_glyph(tt)
            mark_name = dot_name
        else:
            mark_name = None

        if not mark_name or mark_name not in glyf:
            continue

        bx0, by0, bx1, by1 = _glyph_bbox(glyf, base_name)
        mx0, my0, mx1, my1 = _glyph_bbox(glyf, mark_name)
        base_cx = (bx0 + bx1) / 2.0
        mark_cx = (mx0 + mx1) / 2.0
        dx = round(base_cx - mark_cx)

        dy = round(by0 - my1 + max(10, round(upm * 0.02))) if mark_kind == "cedilla" else round(by1 + gap - my0)

        new_glyph = _make_composite(glyf, base_name, mark_name, dx, dy)
        glyf[gname] = new_glyph
        adv, lsb = hmtx.metrics[base_name]
        hmtx.metrics[gname] = (adv, lsb)
        _add_to_cmaps(tt, ord(ch), gname)
        added.append(ch)

    if not added:
        return ttf_bytes, ""

    # Glyph sırasını güncelle ve DSIG varsa kaldır (değişmiş fontta geçersiz olur)
    if "DSIG" in tt:
        del tt["DSIG"]

    out = io.BytesIO()
    tt.save(out)
    return out.getvalue(), "".join(added)


def patch_s_fa_mpc(raw_mpc: bytes) -> tuple[bytes, str, bytes]:
    """`s_fa.mpc` içindeki `TBUDGoStd-Bold` fontunu yamalayıp yeniden swap'lı `s_fa.mpc` döndürür.

    Dönüş: `(yeni_s_fa_mpc, eklenen_harfler, yamali_ttf_baytlari)`.
    """
    bundle_bytes = swap_mpc_ends(raw_mpc)
    env = UnityPy.load(bundle_bytes)
    patched_ttf = b""
    added_all = ""

    for obj in env.objects:
        if obj.type.name == "Font":
            d = obj.read()
            fdata = bytes(d.m_FontData)
            if not fdata:
                continue
            new_ttf, added = patch_ttf_bytes(fdata)
            if added:
                d.m_FontData = list(new_ttf)
                d.save()
                patched_ttf = new_ttf
                added_all = added

    if not added_all:
        return raw_mpc, "", b""

    new_bundle = env.file.save()
    return swap_mpc_ends(new_bundle), added_all, patched_ttf


def render_preview(ttf_bytes: bytes, out_path: Path) -> Path:
    """Yamalanmış TTF fontuyla yerel piksel önizleme PNG'si üretir."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1100, 340), (18, 22, 34))
    draw = ImageDraw.Draw(img)
    font_lg = ImageFont.truetype(io.BytesIO(ttf_bytes), 48)
    font_md = ImageFont.truetype(io.BytesIO(ttf_bytes), 34)
    font_sm = ImageFont.truetype(io.BytesIO(ttf_bytes), 24)

    draw.text((28, 24), "FINAL FANTASY IX — TBUDGoStd-Bold (Switch)", fill=(230, 200, 120), font=font_sm)
    draw.text((28, 74), "ğ Ğ ı İ ş Ş ç Ç ö Ö ü Ü â Â î Î û Û", fill=(255, 255, 255), font=font_lg)
    draw.text((28, 154), "Pijamalı hasta yağız şoföre çabucak güvendi.", fill=(210, 230, 255), font=font_md)
    draw.text((28, 212), "İskenderiye Şatosu — Şövalye Steiner & Büyücü Vivi", fill=(190, 245, 200), font=font_md)
    draw.text(
        (28, 272),
        "ÖZEL HARF TESTİ: DAĞ, ÇAĞ, ŞEHİR, İŞIK, GÜNEŞ, ÖĞÜN, ÜZÜM",
        fill=(255, 220, 180),
        font=font_sm,
    )

    img.save(out_path, format="PNG")
    return out_path
