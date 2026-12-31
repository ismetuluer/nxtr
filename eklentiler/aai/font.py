"""Ace Attorney Investigations Collection (AAI) CFF-CID / OpenType font yamacısı.

Oyunun İngilizce/Avrupa arayüz ve diyalog fontları Fontworks Pro CID-anahtarlı OpenType (CFF-CID)
biçimindedir (`FOT-MODEMINALARGEPRO-R`, `-M`, `-B`, `FOT-UDMarugo_LargePro-DB`). Bu dört fontta
`ç Ç ö Ö ü Ü ı â î û Â Î Û` (13/18 harf) yerleşiktir; yalnızca `ğ İ ş Ğ Ş` (5 harf) eksiktir.
Yerleşik NXTR font yamacısı CID-anahtarlı CFF ve ≥200 CJK glifli fontları atladığından, bu modül
eksik glifleri fontun kendi `i`/`I`/`g`/`G`/`s`/`S`/`ö`/`Ö`/`ç`/`Ç` ölçülerinden türetip
`CFF ` (`CharStrings`, `charset`, `FDSelect`), `hmtx`, `vmtx`, `VORG`, `cmap` ve `maxp` tablolarına
sona ekleyerek (mevcut GID'leri kaydırmadan) yamar.
"""

from __future__ import annotations

import hashlib
import math
from io import BytesIO
from pathlib import Path
from typing import Any

_PATCHED_FONT_CACHE: dict[bytes, tuple[bytes, str]] = {}

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

#: AAI'nin İngilizce modunda kullandığı ve eksik Türkçe harf içeren 4 font ailesi.
TARGET_FONT_NAMES: frozenset[str] = frozenset(
    {
        "FOT-MODEMINALARGEPRO-R",
        "FOT-MODEMINALARGEPRO-M",
        "FOT-MODEMINALARGEPRO-B",
        "FOT-UDMarugo_LargePro-DB",
    }
)

#: Hedef Türkçe + şapkalı karakter kümesi (18 harf).
TURKISH_ALL = "çğıİöşüÇĞÖŞÜâîûÂÎÛ"
#: Temel 12 Türkçe harf.
TURKISH_BASIC = "çğıİöşüÇĞÖŞÜ"

#: Bu dört fontun bulunduğu tüm RomFS Unity dosyaları (ana oyun + trial).
FONT_CONTAINER_PATHS: tuple[str, ...] = (
    "Data/sharedassets0.assets",
    "Data/sharedassets4.assets",
    "Data/resources.assets",
    "Data/StreamingAssets/aa/Switch/gk_common_ui_trial_assets_all_7aabbf872783b3b64e43eac8a3de85a3.bundle",
    "Data/StreamingAssets/aa/Switch/gk_common_ingameui_assets_all_6901a89e34722814df35ae8584d95c00.bundle",
    "Data/StreamingAssets/aa/Switch/gk_common_ingameui_trial_assets_all_da754a58ebc8a41956434f12568ed615.bundle",
    "Data/StreamingAssets/aa/Switch/gk_common_title_assets_all_1c6fa3d057014c081610583845d72140.bundle",
    "Data/StreamingAssets/aa/Switch/gk_common_title_trial_assets_all_c40201fb24340a05477b253dddfd052e.bundle",
)

Contour = list[tuple[str, tuple[Any, ...]]]


def _split_contours(glyph_set: Any, glyph_name: str) -> list[tuple[Contour, tuple[float, float, float, float]]]:
    """Bir glifi ayrı kapalı konturlara ve her birinin sınır kutusuna (x0, y0, x1, y1) böler."""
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
    """Konturun yaklaşık işaretli alanı (>0 CCW, <0 CW) — yön uyumu için."""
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


def _replay(pen: Any, contour: Contour, dx: float = 0.0, dy: float = 0.0, sx: float = 1.0, sy: float = 1.0) -> None:
    tp = TransformPen(pen, (sx, 0.0, 0.0, sy, dx, dy))
    for op, args in contour:
        getattr(tp, op)(*args)


def _draw_polygon(pen: Any, pts: list[tuple[float, float]], want_ccw: bool) -> None:
    """Çokgeni istenen sarım yönünde (CCW/CW) çizer."""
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


def _make_breve_points(cx: float, y_bottom: float, width: float, height: float, thickness: float) -> list[tuple[float, float]]:
    """Düzgün kavisli breve (˘) çokgeni üretir (küçük ğ ve büyük Ğ için)."""
    steps = 16
    half_w = width / 2.0
    outer: list[tuple[float, float]] = []
    inner: list[tuple[float, float]] = []
    # Alt yay: y = y_bottom + height * (t^2), t in [-1, 1]
    # Uçlarda kalınlık biraz incelip orta tabanda dolgunlaşsın (tipografik zarafet)
    for i in range(steps + 1):
        t = -1.0 + 2.0 * i / steps
        x = cx + half_w * t
        u = t * t
        y_out = y_bottom + height * u
        # Üst (iç) eğri: tabanda kalın, uçlarda ucu hafif düz kesimli
        local_t = thickness * (1.0 - 0.28 * u)
        y_in = y_out + local_t
        # Uçlarda hafif içeri kıvrım
        x_in = cx + (half_w - local_t * 0.45) * t
        outer.append((round(x), round(y_out)))
        inner.append((round(x_in), round(y_in)))
    return outer + list(reversed(inner))


def _make_cedilla_points(cx: float, y_attach: float, depth: float, stroke: float) -> list[tuple[float, float]]:
    """Taban çizgisi altına oturan zarif Türkçe çengel (ş / Ş için)."""
    # ç/Ç çengeliyle uyumlu: yukarıdan kısa boyun + sağa dönük yarım ay kanca
    # y_attach: taban harfin alt kenarından hafifçe içeri bindirme noktası
    w = max(stroke * 1.15, depth * 0.62)
    neck_w = stroke * 0.68
    y_neck_bot = y_attach - depth * 0.34
    y_bot = y_attach - depth

    # Kanca yayı (dış ve iç eğriler, 14 adım): üstten sağa, aşağı, sola kıvrılan C-kancası
    rx = w * 0.52
    ry = (y_neck_bot - y_bot) * 0.55
    arc_cx = cx + rx * 0.08
    arc_cy = y_bot + ry

    # Dış kontur: boyun sol-üst → boyun sol-alt → kanca dış yayı (saat yönünde 85° .. -135°) → kanca ucu →
    # kanca iç yayı (-135° .. 75°) → boyun sağ-alt → boyun sağ-üst
    pts: list[tuple[float, float]] = [
        (round(cx - neck_w * 0.45), round(y_attach + stroke * 0.25)),
        (round(cx + neck_w * 0.55), round(y_attach + stroke * 0.25)),
        (round(cx + neck_w * 0.40), round(y_neck_bot + stroke * 0.15)),
    ]
    steps = 12
    # Dış yay: +70° -> -135° (sağdan aşağı ve sola)
    for i in range(steps + 1):
        ang = math.radians(70.0 - 205.0 * (i / steps))
        x = arc_cx + (rx + stroke * 0.35) * math.cos(ang)
        y = arc_cy + (ry + stroke * 0.25) * math.sin(ang)
        pts.append((round(x), round(y)))
    # İç yay: -135° -> +75° (geriye)
    for i in range(steps + 1):
        ang = math.radians(-135.0 + 210.0 * (i / steps))
        irx = max(stroke * 0.22, rx - stroke * 0.48)
        iry = max(stroke * 0.18, ry - stroke * 0.46)
        x = arc_cx + irx * math.cos(ang)
        y = arc_cy + iry * math.sin(ang)
        pts.append((round(x), round(y)))
    pts.append((round(cx - neck_w * 0.45), round(y_neck_bot + stroke * 0.10)))
    return pts


def _extract_i_dot(glyph_set: Any, cmap: dict[int, str]) -> tuple[Contour, tuple[float, float, float, float]] | None:
    """`i` glifinden nokta konturunu çıkarır; yoksa `ö`/`Ö`'nün sol noktasını döndürür."""
    for ch in ("i", "ö", "Ö"):
        gn = cmap.get(ord(ch))
        if not gn:
            continue
        cs = _split_contours(glyph_set, gn)
        if len(cs) < 2:
            continue
        # En yüksek y0'a sahip küçük kontur noktadır
        cs_sorted = sorted(cs, key=lambda item: item[1][1], reverse=True)
        top_c, top_b = cs_sorted[0]
        if top_b[1] > 350:
            return top_c, top_b
    return None


def _dot_metrics(glyph_set: Any, cmap: dict[int, str], uppercase: bool) -> tuple[float, float, float]:
    """`ö`/`Ö` (yoksa `i`) üzerinden (nokta_y_alt, nokta_y_üst, nokta_yüksekliği) ölçer."""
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
        h = max(40.0, b[3] - b[1])
        return b[1], b[3], h
    return (840.0, 980.0, 140.0) if uppercase else (600.0, 740.0, 140.0)


def _cedilla_depth(glyph_set: Any, cmap: dict[int, str], uppercase: bool) -> float:
    """`ç`/`Ç` glifinin taban çizgisi altındaki gerçek çengel derinliğini ölçer."""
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
    """Eksik bir Türkçe harfin (ğ İ ş Ğ Ş veya ı) T2CharString + (advanceWidth, lsb) üretimini yapar."""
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

    # Fontun dış kontur sarım yönünü `I` veya taban harften algıla (CFF'de genelde CCW > 0)
    want_ccw = _contour_signed_area(base_contours[0][0]) >= 0.0

    pen = T2CharStringPen(aw, glyph_set)

    if char == "ı":
        # `i`'nin gövdesini al, en üstteki küçük nokta konturunu at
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
            cap_dot_y0, _cap_dot_y1, _ = _dot_metrics(glyph_set, cmap, uppercase=True)
            # Noktayı I'nın üstüne, Ö noktalarının yüksekliğiyle hizalı yerleştir
            target_y0 = max(by1 + 65.0, cap_dot_y0)
            _replay(pen, dot_c, dx=bcx - dot_cx, dy=target_y0 - dot_b[1])

        elif char in ("ğ", "Ğ"):
            upper = char == "Ğ"
            dot_y0, _dot_y1, dot_h = _dot_metrics(glyph_set, cmap, uppercase=upper)
            # g'nin üst çıkıntısı x-yüksekliğinden biraz yüksek olabilir; belirgin boşluk bırak
            gap = max(55.0, dot_h * 0.48)
            y_bot = max(by1 + gap, dot_y0)
            breve_w = min(bw * (0.58 if upper else 0.70), 420.0 if upper else 360.0)
            breve_h = max(65.0, dot_h * 0.62)
            breve_t = max(48.0, dot_h * 0.56)
            # Küçük g'de üst kase solda/ortada olabilir; üst yarının merkezini kullan
            cx = bcx
            if not upper:
                # Üst yarının ağırlıklı x merkezi (g kulağı sağa taşmasın)
                cx = bx0 + bw * 0.47
            pts = _make_breve_points(cx, y_bot, breve_w, breve_h, breve_t)
            _draw_polygon(pen, pts, want_ccw)

        elif char in ("ş", "Ş"):
            upper = char == "Ş"
            depth = _cedilla_depth(glyph_set, cmap, uppercase=upper)
            _, _, dot_h = _dot_metrics(glyph_set, cmap, uppercase=upper)
            stroke = max(52.0, dot_h * 0.58)
            # Çengeli s/S alt eğrisine 15 birim bindirerek kesintisiz birleştir
            pts = _make_cedilla_points(bcx, by0 + 18.0, depth, stroke)
            _draw_polygon(pen, pts, want_ccw)

    cs = pen.getCharString(private=private)
    return cs, int(aw), int(lsb)


def missing_turkish_chars(font_bytes: bytes, chars: str = TURKISH_ALL) -> str:
    """Verilen TTF/OTF baytlarında eksik Türkçe harfleri döndürür."""
    tt = TTFont(BytesIO(font_bytes))
    cmap = tt.getBestCmap() or {}
    return "".join(ch for ch in chars if ord(ch) not in cmap)


def patch_otf_turkish(font_bytes: bytes, chars: str = TURKISH_ALL) -> tuple[bytes, str]:
    """CFF-CID (veya standart CFF) OpenType fontuna eksik Türkçe harfleri ekler.

    Döndürür: ``(yamali_font_baytlari, eklenen_harfler)``.
    Eksik harf yoksa orijinal baytları ve ``""`` döndürür.
    """
    cache_key = hashlib.sha1(font_bytes).digest() + chars.encode("utf-8")
    cached = _PATCHED_FONT_CACHE.get(cache_key)
    if cached is not None:
        return cached
    tt = TTFont(BytesIO(font_bytes))
    cmap = tt.getBestCmap() or {}
    missing = [ch for ch in chars if ord(ch) not in cmap]
    if not missing:
        return font_bytes, ""
    if "CFF " not in tt:
        return font_bytes, ""

    cff = tt["CFF "].cff
    top = cff.topDictIndex[0]
    is_cid = hasattr(top, "ROS")
    glyph_set = tt.getGlyphSet()
    glyph_order = list(tt.getGlyphOrder())

    if is_cid:
        # Mevcut en büyük CID'yi bul, yenilerini üstüne ekle (eski GID'ler değişmez!)
        max_cid = 0
        for g in glyph_order:
            if g.startswith("cid"):
                try:
                    max_cid = max(max_cid, int(g[3:]))
                except ValueError:
                    pass
        # Latin gliflerinin FD indeksini `I` veya `s` üzerinden al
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
    new_glyph_names: list[str] = []
    new_cmap_entries: dict[int, str] = {}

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
        new_glyph_names.append(new_gn)
        tt["hmtx"][new_gn] = (aw, lsb)

        # Dikey metrik tabloları varsa taban harften kopyala (tutarlılık)
        base_gn = cmap.get(ord(base_map[ch]))
        if "vmtx" in tt and base_gn and base_gn in tt["vmtx"].metrics:
            tt["vmtx"][new_gn] = tt["vmtx"][base_gn]
        if "VORG" in tt and base_gn and base_gn in tt["VORG"].VOriginRecords:
            tt["VORG"].VOriginRecords[new_gn] = tt["VORG"].VOriginRecords[base_gn]

        new_cmap_entries[ord(ch)] = new_gn
        added.append(ch)

    if not added:
        return font_bytes, ""

    tt.setGlyphOrder(glyph_order)
    for st in tt["cmap"].tables:
        if st.isUnicode():
            for cp, gn in new_cmap_entries.items():
                if st.format == 4 and cp > 0xFFFF:
                    continue
                st.cmap[cp] = gn

    # Glif sayısıyla uyumsuzlaşabilecek ikincil tabloları temizle
    for drop_tag in ("DSIG", "hdmx", "LTSH", "VDMX"):
        if drop_tag in tt:
            del tt[drop_tag]

    buf = BytesIO()
    tt.save(buf)
    out = buf.getvalue()

    # Yazılan fontu yeniden açıp tüm eklenen harflerin gerçekten var olduğunu doğrula
    verify_tt = TTFont(BytesIO(out))
    verify_cmap = verify_tt.getBestCmap() or {}
    for ch in added:
        if ord(ch) not in verify_cmap:
            raise ValueError(f"Font doğrulaması başarısız: '{ch}' harfi kaydedilen fontta yok.")

    res = (out, "".join(added))
    _PATCHED_FONT_CACHE[cache_key] = res
    return res


def patch_unity_font_container(data: bytes, target_names: frozenset[str] = TARGET_FONT_NAMES) -> tuple[bytes, list[str]]:
    """Bir Unity .assets veya AssetBundle dosyasındaki hedef Font nesnelerini yamar.

    Döndürür: ``(yeni_baytlar, font_notlari)``. Hiçbir font değişmezse ``(data, [])``.
    """
    import UnityPy

    env = UnityPy.load(data)
    notes: list[str] = []
    changed = False

    for obj in env.objects:
        if obj.type.name != "Font":
            continue
        d = obj.read()
        name = getattr(d, "m_Name", "")
        if name not in target_names:
            continue
        raw = bytes(getattr(d, "m_FontData", b"") or b"")
        if not raw:
            continue
        patched, added = patch_otf_turkish(raw)
        if not added:
            continue
        d.m_FontData = list(patched)
        d.save()
        changed = True
        notes.append(f"{name}: +{added}")

    if not changed:
        return data, []

    if hasattr(env.file, "save"):
        # Bundle'larda LZ4 sıkıştırma ile kaydet (Switch uyumlu ve kompakt)
        try:
            out = env.file.save(packer="lz4")
        except TypeError:
            out = env.file.save()
    else:
        out = data
    return bytes(out), notes


def render_font_preview(fonts: list[tuple[str, bytes]], out_path: Path) -> Path:
    """Yamalanmış fontlar için taban çizgisi kılavuzlu yerel piksel önizlemesi üretir."""
    from PIL import Image, ImageDraw, ImageFont

    width = 1680
    row_h = 196
    height = 68 + len(fonts) * row_h
    img = Image.new("RGB", (width, height), (20, 20, 24))
    drw = ImageDraw.Draw(img)
    title_font = ImageFont.truetype(BytesIO(fonts[0][1]), 22) if fonts else ImageFont.load_default()
    label_font = ImageFont.truetype(BytesIO(fonts[0][1]), 18) if fonts else ImageFont.load_default()
    drw.text(
        (24, 18),
        "AAI Collection — Yerel Font Yaması Piksel Önizlemesi (18 Türkçe + Şapkalı Harf)",
        font=title_font,
        fill=(180, 220, 255),
    )

    sample1 = "aâ cç gğ ıiİ oö sş uü  |  AÂ CÇ GĞ Iİ OÖ SŞ UÜ"
    sample2 = "Savcı Miles Edgeworth: İtirazım var! Şüpheli fotoğraf, soğukkanlı gerçek, hâlâ rüzgârda."

    for idx, (label, raw) in enumerate(fonts):
        y0 = 60 + idx * row_h
        drw.rectangle([16, y0, width - 16, y0 + row_h - 12], outline=(65, 70, 82), fill=(28, 30, 36))
        drw.text((28, y0 + 10), label, font=label_font, fill=(255, 220, 120))
        f44 = ImageFont.truetype(BytesIO(raw), 44)
        f30 = ImageFont.truetype(BytesIO(raw), 30)
        ascent44, _ = f44.getmetrics()
        base_y1 = y0 + 44 + ascent44
        # Taban çizgisi kılavuzu (camgöbeği)
        drw.line([(28, base_y1), (width - 28, base_y1)], fill=(0, 150, 170), width=1)
        drw.text((28, y0 + 44), sample1, font=f44, fill=(245, 245, 250))

        ascent30, _ = f30.getmetrics()
        base_y2 = y0 + 122 + ascent30
        drw.line([(28, base_y2), (width - 28, base_y2)], fill=(0, 150, 170), width=1)
        drw.text((28, y0 + 122), sample2, font=f30, fill=(230, 240, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path
