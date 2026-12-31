"""The House in Fata Morgana TMP_FontAsset (IL2CPP ham bayt) SDF font yamacısı."""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from typing import Any

import UnityPy
from PIL import Image, ImageDraw

TURKISH_MISSING = "ğĞıİşŞ"
PREVIEW_CHARS = "a ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü"

_GLYPH_STRUCT = struct.Struct("<Iffffffff")  # id, x, y, width, height, xOffset, yOffset, xAdvance, scale


@dataclass
class TmpGlyph:
    code: int
    x: float
    y: float
    w: float
    h: float
    xo: float
    yo: float
    adv: float
    scale: float = 1.0


def parse_tmp_monobehaviour(raw: bytes) -> tuple[str, int, list[TmpGlyph], int] | None:
    """Tip ağacı olmayan TMP_FontAsset MonoBehaviour ham baytından glif tablosunu çözer.

    Dönüş: `(font_name, count_offset, glyphs, end_offset)` veya `None`.
    """
    if len(raw) < 200:
        return None
    nlen = struct.unpack_from("<I", raw, 28)[0]
    if not (0 < nlen < 128) or 32 + nlen > len(raw):
        return None
    name = raw[32 : 32 + nlen].decode("utf-8", errors="ignore")
    if "SDF" not in name:
        return None

    # [65, 66, 67] ('A', 'B', 'C') ardışık glif desenini ara (stride=36)
    off65 = None
    limit = min(len(raw) - 108, 8000)
    for off in range(32, limit, 4):
        if (
            struct.unpack_from("<I", raw, off)[0] == 65
            and struct.unpack_from("<I", raw, off + 36)[0] == 66
            and struct.unpack_from("<I", raw, off + 72)[0] == 67
        ):
            off65 = off
            break
    if off65 is None:
        return None

    start = off65
    while start - 36 >= 32:
        prev_id = struct.unpack_from("<I", raw, start - 36)[0]
        if 0 < prev_id < 0x110000:
            start -= 36
        else:
            break
    count_offset = start - 4
    cnt = struct.unpack_from("<I", raw, count_offset)[0]
    end = start + cnt * 36
    if cnt <= 0 or end > len(raw):
        return None

    glyphs: list[TmpGlyph] = []
    for i in range(cnt):
        vals = _GLYPH_STRUCT.unpack_from(raw, start + i * 36)
        glyphs.append(TmpGlyph(*vals))
    return name, count_offset, glyphs, end


def rebuild_tmp_monobehaviour(raw: bytes, count_offset: int, old_end: int, glyphs: list[TmpGlyph]) -> bytes:
    """Güncellenmiş glif listesini ham MonoBehaviour baytlarına geri yazar."""
    head = raw[:count_offset]
    tail = raw[old_end:]
    packed = bytearray()
    packed.extend(struct.pack("<I", len(glyphs)))
    for g in glyphs:
        packed.extend(_GLYPH_STRUCT.pack(g.code, g.x, g.y, g.w, g.h, g.xo, g.yo, g.adv, g.scale))
    return head + bytes(packed) + tail


def _glyph_box(g: TmpGlyph, atlas_h: int) -> tuple[int, int, int, int]:
    """Glif koordinatını `tex.image` üst-sol (x0, y0, x1, y1) dikdörtgenine çevirir."""
    x0 = max(0, int(math.floor(g.x)) - 2)
    x1 = int(math.ceil(g.x + g.w)) + 2
    y0 = max(0, int(math.floor(g.y)) - 2)
    y1 = min(atlas_h, int(math.ceil(g.y + g.h)) + 2)
    return x0, y0, x1, y1


def _crop_glyph_alpha(atlas: Image.Image, g: TmpGlyph) -> Image.Image:
    x0, y0, x1, y1 = _glyph_box(g, atlas.height)
    return atlas.crop((x0, y0, x1, y1))


def _find_free_slot(atlas: Image.Image, glyphs: list[TmpGlyph], w: int, h: int, pad: int = 3) -> tuple[int, int] | None:
    """Atlas üzerinde mevcut gliflerle çakışmayan boş (pil_x, pil_y) konumu bulur."""
    aw, ah = atlas.size
    occupied = [_glyph_box(g, ah) for g in glyphs if g.w > 0 and g.h > 0]
    step = 4
    for py in range(pad, ah - h - pad, step):
        for px in range(pad, aw - w - pad, step):
            rx0, ry0, rx1, ry1 = px - 1, py - 1, px + w + 1, py + h + 1
            hit = False
            for ox0, oy0, ox1, oy1 in occupied:
                if rx0 < ox1 and rx1 > ox0 and ry0 < oy1 and ry1 > oy0:
                    hit = True
                    break
            if not hit:
                # Piksel seviyesinde de boş olduğundan emin ol
                region = atlas.crop((px, py, px + w, py + h))
                extrema = region.getextrema()
                if extrema and extrema[1] < 50:
                    return px, py
    return None


def _draw_sdf_breve(w: int, h: int) -> Image.Image:
    """Yumuşak SDF kavis (breve) yaması üretir."""
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    # İnce yay çiz ve hafif mesafe alanı benzetimi için 3 katmanlı parlaklık kullan
    for inset, val in ((0, 90), (1, 165), (2, 240)):
        d.arc((inset, inset, w - 1 - inset, h - 1 - inset), start=15, end=165, fill=val, width=max(1, h // 4))
    return img


def _draw_sdf_dot(size: int) -> Image.Image:
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    for inset, val in ((0, 90), (1, 175), (2, 250)):
        if inset * 2 < size - 1:
            d.ellipse((inset, inset, size - 1 - inset, size - 1 - inset), fill=val)
    return img


def _extract_cedilla_from(atlas: Image.Image, g_ced: TmpGlyph, base_h: float) -> Image.Image | None:
    """`ç`/`Ç` glifinin altındaki çengeli (taban çizgisi altı) çıkarır."""
    crop = _crop_glyph_alpha(atlas, g_ced)
    # Taban çizgisi üstten g_ced.yo piksel aşağıdadır
    baseline_py = int(round(g_ced.yo)) + 2
    if baseline_py >= crop.height - 2:
        return None
    ced = crop.crop((0, baseline_py - 1, crop.width, crop.height))
    return ced


def _make_dotless_i(atlas: Image.Image, g_i: TmpGlyph) -> tuple[Image.Image, TmpGlyph]:
    """`i` glifinin üstündeki noktayı yumuşak biçimde temizleyerek `ı` üretir."""
    crop = _crop_glyph_alpha(atlas, g_i).copy()
    px = crop.load()
    assert px is not None
    w, h = crop.size
    # Üstten aşağı inerek boşluk (tüm satır < 128) bandını bul; üstündeki nokta satırlarını sıfırla
    gap_y = None
    seen_ink = False
    for y in range(h):
        row_max = max(px[x, y] for x in range(w))
        if row_max >= 128:
            seen_ink = True
        elif seen_ink:
            gap_y = y
            break
    if gap_y is not None:
        for y in range(gap_y + 1):
            for x in range(w):
                px[x, y] = 0
        # Gövde tepesinin SDF kenarını koru: üstte kalan satır sayısını hesapla
        cut_top = max(0, gap_y - 2)
        trimmed = crop.crop((0, cut_top, w, h))
        new_yo = g_i.yo - cut_top
        new_h = g_i.h - cut_top
        return trimmed, TmpGlyph(0x0131, 0, 0, g_i.w, max(1.0, new_h), g_i.xo, new_yo, g_i.adv, g_i.scale)
    return crop, TmpGlyph(0x0131, 0, 0, g_i.w, g_i.h, g_i.xo, g_i.yo, g_i.adv, g_i.scale)


def _compose_above(
    atlas: Image.Image,
    base_g: TmpGlyph,
    mark: Image.Image,
    code: int,
    gap: int = 2,
) -> tuple[Image.Image, TmpGlyph]:
    """Taban glifin üstüne işaret (`İ`, `ğ`, `Ğ`) yerleştirir; taban çizgisini korur."""
    base_crop = _crop_glyph_alpha(atlas, base_g)
    bw, bh = base_crop.size
    mw, mh = mark.size
    out_w = max(bw, mw)
    extra_top = mh + gap
    out_h = bh + extra_top
    canvas = Image.new("L", (out_w, out_h), 0)
    bx = (out_w - bw) // 2
    mx = (out_w - mw) // 2
    canvas.paste(base_crop, (bx, extra_top))
    # İşareti birleştir (max blend)
    cpx = canvas.load()
    mpx = mark.load()
    assert cpx is not None and mpx is not None
    for yy in range(mh):
        for xx in range(mw):
            if mpx[xx, yy] > cpx[mx + xx, yy]:
                cpx[mx + xx, yy] = mpx[xx, yy]
    return canvas, TmpGlyph(
        code=code,
        x=0,
        y=0,
        w=base_g.w + (out_w - bw),
        h=base_g.h + extra_top,
        xo=base_g.xo - (out_w - bw) / 2.0,
        yo=base_g.yo + extra_top,
        adv=base_g.adv,
        scale=base_g.scale,
    )


def _compose_below(
    atlas: Image.Image,
    base_g: TmpGlyph,
    cedilla: Image.Image,
    code: int,
) -> tuple[Image.Image, TmpGlyph]:
    """Taban glifin altına çengel (`ş`, `Ş`) yerleştirir; taban çizgisini (`yo`) korur."""
    base_crop = _crop_glyph_alpha(atlas, base_g)
    bw, bh = base_crop.size
    cw, ch = cedilla.size
    out_w = max(bw, cw)
    overlap = max(2, ch // 4)
    out_h = bh + ch - overlap
    canvas = Image.new("L", (out_w, out_h), 0)
    bx = (out_w - bw) // 2
    cx = (out_w - cw) // 2
    canvas.paste(base_crop, (bx, 0))
    cpx = canvas.load()
    mpx = cedilla.load()
    assert cpx is not None and mpx is not None
    y_start = bh - overlap
    for yy in range(ch):
        for xx in range(cw):
            if mpx[xx, yy] > cpx[cx + xx, y_start + yy]:
                cpx[cx + xx, y_start + yy] = mpx[xx, yy]
    return canvas, TmpGlyph(
        code=code,
        x=0,
        y=0,
        w=base_g.w + (out_w - bw),
        h=base_g.h + (ch - overlap),
        xo=base_g.xo - (out_w - bw) / 2.0,
        yo=base_g.yo,
        adv=base_g.adv,
        scale=base_g.scale,
    )


def patch_tmp_font_object(
    raw_mb: bytes,
    atlas_img: Image.Image,
) -> tuple[bytes, Image.Image, list[str]] | None:
    """Bir TMP_FontAsset MonoBehaviour + Alpha8 atlasına eksik Türkçe harfleri ekler.

    Dönüş: `(yeni_mb_bytes, yeni_atlas_img, eklenen_harfler)` veya atlandıysa `None`.
    """
    parsed = parse_tmp_monobehaviour(raw_mb)
    if parsed is None:
        return None
    _name, count_off, glyphs, end_off = parsed
    by_code = {g.code: g for g in glyphs}

    # Temel Latin harfler yoksa (ör. sadece rakam) atla
    if not all(ord(c) in by_code for c in ("i", "I", "s", "S", "g", "G")):
        return None

    missing = [c for c in TURKISH_MISSING if ord(c) not in by_code]
    if not missing:
        return None

    atlas = atlas_img.getchannel("A").copy() if atlas_img.mode in ("RGBA", "LA") else atlas_img.convert("L").copy()
    aw, ah = atlas.size
    added: list[str] = []

    # i noktasını bul (İ için)
    dot_img: Image.Image | None = None
    gi = by_code[ord("i")]
    icrop = _crop_glyph_alpha(atlas, gi)
    ipx = icrop.load()
    if ipx is not None:
        seen = False
        gap_y = None
        for yy in range(icrop.height):
            rmax = max(ipx[xx, yy] for xx in range(icrop.width))
            if rmax >= 128:
                seen = True
            elif seen:
                gap_y = yy
                break
        if gap_y is not None and gap_y >= 3:
            dot_img = icrop.crop((0, 0, icrop.width, gap_y))
    if dot_img is None:
        dot_img = _draw_sdf_dot(max(6, int(round(gi.w * 0.6))))

    # çengeli bul (ş/Ş için)
    ced_small = _extract_cedilla_from(atlas, by_code[ord("ç")], gi.h) if ord("ç") in by_code else None
    ced_cap = _extract_cedilla_from(atlas, by_code[ord("Ç")], by_code[ord("S")].h) if ord("Ç") in by_code else ced_small
    if ced_small is None:
        ced_small = _draw_sdf_breve(max(8, int(round(by_code[ord("s")].w * 0.45))), max(6, int(round(by_code[ord("s")].h * 0.25))))
    if ced_cap is None:
        ced_cap = ced_small

    # breve (ğ/Ğ için)
    breve_w = max(10, int(round(by_code[ord("g")].w * 0.55)))
    breve_h = max(6, int(round(by_code[ord("g")].h * 0.2)))
    breve_img = _draw_sdf_breve(breve_w, breve_h)

    builders = {
        "ı": lambda: _make_dotless_i(atlas, by_code[ord("i")]),
        "İ": lambda: _compose_above(atlas, by_code[ord("I")], dot_img, 0x0130),
        "ş": lambda: _compose_below(atlas, by_code[ord("s")], ced_small, 0x015F),
        "Ş": lambda: _compose_below(atlas, by_code[ord("S")], ced_cap, 0x015E),
        "ğ": lambda: _compose_above(atlas, by_code[ord("g")], breve_img, 0x011F),
        "Ğ": lambda: _compose_above(atlas, by_code[ord("G")], breve_img, 0x011E),
    }

    for ch in missing:
        builder = builders.get(ch)
        if builder is None:
            continue
        g_img, new_g = builder()
        slot = _find_free_slot(atlas, glyphs, g_img.width, g_img.height)
        if slot is None:
            continue
        px, py = slot
        atlas.paste(g_img, (px, py))
        unity_x = float(px + 2)
        unity_y = float(py + 2)
        placed = TmpGlyph(
            code=new_g.code,
            x=unity_x,
            y=unity_y,
            w=max(1.0, float(g_img.width - 4)),
            h=max(1.0, float(g_img.height - 4)),
            xo=new_g.xo,
            yo=new_g.yo,
            adv=new_g.adv,
            scale=new_g.scale,
        )
        glyphs.append(placed)
        by_code[placed.code] = placed
        added.append(ch)

    if not added:
        return None

    new_mb = rebuild_tmp_monobehaviour(raw_mb, count_off, end_off, glyphs)
    return new_mb, atlas, added


def render_preview(glyphs: list[TmpGlyph], atlas: Image.Image, text: str = PREVIEW_CHARS) -> Image.Image:
    """Taban çizgisi kılavuzlu yerel piksel önizlemesi üretir."""
    by_code = {g.code: g for g in glyphs}
    scale = 1.0
    baseline_y = 85
    w = 30
    for ch in text:
        g = by_code.get(ord(ch))
        w += int(round((g.adv if g else 18) * scale)) + 4
    out = Image.new("RGB", (max(400, w), 130), (24, 24, 28))
    draw = ImageDraw.Draw(out)
    # Taban çizgisi kılavuzu (kırmızı ince çizgi)
    draw.line((0, baseline_y, out.width, baseline_y), fill=(110, 40, 40), width=1)

    cur_x = 16.0
    for ch in text:
        if ch == " ":
            cur_x += 14.0
            continue
        g = by_code.get(ord(ch))
        if g is None:
            draw.rectangle((cur_x, baseline_y - 30, cur_x + 18, baseline_y), outline=(220, 60, 60))
            cur_x += 24.0
            continue
        crop = _crop_glyph_alpha(atlas, g)
        # Alpha8 SDF -> eşikli yumuşak beyaz mürekkep (>=110)
        rgba = Image.new("RGBA", crop.size, (240, 238, 230, 0))
        cpx = crop.load()
        rpx = rgba.load()
        assert cpx is not None and rpx is not None
        for yy in range(crop.height):
            for xx in range(crop.width):
                v = cpx[xx, yy]
                if v >= 105:
                    a = min(255, int((v - 105) * 255 / 45))
                    rpx[xx, yy] = (240, 238, 230, a)
        dx = int(round(cur_x + g.xo - 2))
        dy = int(round(baseline_y - g.yo - 2))
        out.paste(rgba, (dx, dy), rgba)
        cur_x += g.adv
    return out


_SKIP_CJK_FONTS = (
    "MotoyaMinchoPro",
    "MotoyaReisyoStd",
    "font_1_ant-kaku",
)


def patch_assets_fonts(data: bytes, ress_data: bytes | None = None, ress_name: str = "") -> tuple[bytes, list[str]]:
    """Verilen `.assets` dosyasındaki tüm uygun Latin TMP_FontAsset fontlarını yamalar."""
    env = UnityPy.load(data)
    if ress_data is not None and ress_name:
        env.load_file(ress_data, name=ress_name)
    tex_by_name: dict[str, Any] = {}
    for obj in env.objects:
        if obj.type.name == "Texture2D":
            d = obj.read()
            tex_by_name[getattr(d, "m_Name", "")] = d

    notes: list[str] = []
    changed = False
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        raw = obj.get_raw_data()
        parsed = parse_tmp_monobehaviour(raw)
        if parsed is None:
            continue
        fname = parsed[0]
        # Dev 4096x4096 Japonca fontları atla (İngilizce sürümde kullanılmaz, .assets'i ~90 MB şişirir)
        if fname.startswith(_SKIP_CJK_FONTS):
            continue
        tex = tex_by_name.get(f"{fname} Atlas")
        if tex is None:
            continue
        # Yalnızca Alpha8 (format 1) ve tek atlaslı fontları yamala
        if int(tex.m_TextureFormat) != 1:
            continue
        res = patch_tmp_font_object(raw, tex.image)
        if res is None:
            continue
        new_mb, new_atlas, added = res
        raw_img = new_atlas.convert("L").transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
        obj.set_raw_data(new_mb)
        tex.image_data = raw_img
        tex.m_CompleteImageSize = len(raw_img)
        tex.m_StreamData.size = 0
        tex.m_StreamData.offset = 0
        tex.m_StreamData.path = ""
        tex.save()
        notes.append(f"{fname}: +{''.join(added)}")
        changed = True

    if not changed:
        return data, []
    return env.file.save(), notes
