"""Diablo III SNO v76 bitmap atlas font (.fnt) okuyucu ve Türkçe harf yamacısı.

Dört ana Latin fontta (ExocetLight, SansSerif, Serif, Script) 15 Türkçe/şapkalı harf
(ç ğ ı ö ş ü Ç Ö Ü â î û Â Î Û) yerleşiktir; yalnızca 3 büyük harf (İ Ğ Ş) eksiktir.
Bu modül eksik 3 harfi her fontun kendi gliflerinden (I + i noktası, G + ğ kavisi,
S + ş çengeli) piksel düzeyinde türetir ve dosyanın sonuna yeni bir R8 XTX atlas
sayfası + güncellenmiş glif tabloları ekleyerek mevcut hiçbir ofseti bozmadan yamar.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from PIL import Image, ImageDraw

from . import xtx

SNO_MAGIC = 0xDEADBEEF
FNT_VERSION = 76
PAGE_ENTRY_SIZE = 40
SIZE_ENTRY_SIZE = 88
GLYPH_ENTRY_SIZE = 24

TARGET_FONTS: tuple[str, ...] = (
    "Font\\ExocetLight.fnt",
    "Font\\SansSerif.fnt",
    "Font\\Serif.fnt",
    "Font\\Script.fnt",
)

# Türetilecek eksik büyük harfler: (hedef_cp, taban_cp, isaret_kaynak_cp, isaret_konum)
# konum: "top_dot" (i'den nokta), "top_breve" (ğ'den kavis), "bottom_cedilla" (ş'den çengel)
DERIVE_SPECS: tuple[tuple[int, int, int, str], ...] = (
    (0x0130, ord("I"), ord("i"), "top_dot"),  # İ
    (0x011E, ord("G"), ord("ğ"), "top_breve"),  # Ğ
    (0x015E, ord("S"), ord("ş"), "bottom_cedilla"),  # Ş
)


@dataclass
class _GlyphRec:
    u0: int
    u1: int
    rect_idx: int
    u3: int
    bearing_x: int
    bearing_y: int
    height: int
    advance_x: int
    page_idx: int
    codepoint: int
    b0: int
    b1: int

    def pack(self) -> bytes:
        return struct.pack(
            "<hhHHhhhhHHHH",
            self.u0,
            self.u1,
            self.rect_idx,
            self.u3,
            self.bearing_x,
            self.bearing_y,
            self.height,
            self.advance_x,
            self.page_idx,
            self.codepoint,
            self.b0,
            self.b1,
        )


def _unpack_glyph(data: bytes, offset: int) -> _GlyphRec:
    vals = struct.unpack_from("<hhHHhhhhHHHH", data, offset)
    return _GlyphRec(*vals)


def _crop_glyph(page_img: Image.Image, rect: tuple[float, float, float, float]) -> Image.Image:
    w, h = page_img.size
    x0 = max(0, round(rect[0] * w))
    y0 = max(0, round(rect[1] * h))
    x1 = min(w, round(rect[2] * w))
    y1 = min(h, round(rect[3] * h))
    if x1 <= x0 or y1 <= y0:
        return Image.new("L", (1, 1), 0)
    return page_img.crop((x0, y0, x1, y1))


def _trim_ink(img: Image.Image, thresh: int = 16) -> tuple[Image.Image, int, int]:
    """Görüntüdeki mürekkep (>= thresh) sınır kutusunu kırpar; (kırpılmış, x0, y0) döner."""
    w, h = img.size
    px = img.load()
    assert px is not None
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            if px[x, y] >= thresh:
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y
    if max_x < min_x:
        return Image.new("L", (1, 1), 0), 0, 0
    return img.crop((min_x, min_y, max_x + 1, max_y + 1)), min_x, min_y


def _extract_top_mark(img: Image.Image, max_rows: int) -> Image.Image:
    """Üstteki işareti (nokta veya kavis) boşluk satırına kadar ayırır."""
    w, h = img.size
    px = img.load()
    assert px is not None
    # İlk mürekkep satırını bul
    top = 0
    while top < h and all(px[x, top] < 24 for x in range(w)):
        top += 1
    if top >= h:
        return Image.new("L", (1, 1), 0)
    # Mürekkep satırları bittikten sonra boş satırı (ayrımı) bul
    end = top + 1
    limit = min(h, top + max(2, max_rows))
    found_gap = False
    while end < limit:
        if all(px[x, end] < 24 for x in range(w)):
            found_gap = True
            break
        end += 1
    if not found_gap:
        # Çok küçük punto: üst %28'ini al
        end = min(h, top + max(2, round(h * 0.28)))
    mark, _, _ = _trim_ink(img.crop((0, top, w, end)), thresh=16)
    return mark


def _extract_bottom_mark(img: Image.Image, max_rows: int) -> Image.Image:
    """Alttaki çengeli (ş'nin altı) çıkarır."""
    w, h = img.size
    take = max(2, min(h // 2, max_rows))
    mark, _, _ = _trim_ink(img.crop((0, h - take, w, h)), thresh=16)
    return mark


def _compose_glyph(
    base_img: Image.Image,
    base_rec: _GlyphRec,
    mark_src_img: Image.Image,
    mark_src_rec: _GlyphRec,
    kind: str,
) -> tuple[Image.Image, int, int]:
    """Taban harf + işareti birleştirir; (yeni_img, yeni_bearing_y, yeni_height) döner."""
    bw, bh = base_img.size
    if kind in ("top_dot", "top_breve"):
        # İşaret yüksekliği: kaynak harf ile taban harf farkı veya üst %35
        diff = max(2, mark_src_rec.bearing_y - (base_rec.bearing_y if kind == "top_dot" else 0))
        max_rows = max(3, min(mark_src_img.height // 2, diff + 2 if kind == "top_dot" else round(mark_src_img.height * 0.35)))
        mark = _extract_top_mark(mark_src_img, max_rows)
        mw, mh = mark.size
        gap = max(1, round(bh * 0.08))
        new_w = max(bw, mw)
        new_h = mh + gap + bh
        canvas = Image.new("L", (new_w, new_h), 0)
        # İşareti taban harfin üstüne yatay ortala
        mx = (new_w - mw) // 2
        bx = (new_w - bw) // 2
        canvas.paste(mark, (mx, 0))
        canvas.paste(base_img, (bx, mh + gap))
        # Taban çizgisi aynı kalır -> bearing_y ve height tam (mh + gap) artar!
        add_top = mh + gap
        return canvas, base_rec.bearing_y + add_top, base_rec.height + add_top

    # bottom_cedilla (Ş = S + ş'nin alt çengeli)
    extra_bot = max(2, mark_src_rec.height - mark_src_rec.bearing_y)
    mark = _extract_bottom_mark(mark_src_img, extra_bot + 1)
    mw, mh = mark.size
    overlap = 1 if bh >= 10 else 0
    new_w = max(bw, mw)
    new_h = bh + mh - overlap
    canvas = Image.new("L", (new_w, new_h), 0)
    bx = (new_w - bw) // 2
    mx = (new_w - mw) // 2
    # Maksimum harmanla (üst üste binen 1 px satırda mürekkep kaybolmasın)
    canvas.paste(base_img, (bx, 0))
    cpx = canvas.load()
    mpx = mark.load()
    assert cpx is not None and mpx is not None
    y_off = bh - overlap
    for y in range(mh):
        for x in range(mw):
            v = mpx[x, y]
            if v > cpx[mx + x, y_off + y]:
                cpx[mx + x, y_off + y] = v
    # Taban çizgisi üstü değişmez, yalnızca toplam yükseklik (mh - overlap) artar!
    return canvas, base_rec.bearing_y, base_rec.height + (mh - overlap)


def inspect_fnt_codepoints(data: bytes) -> list[set[int]]:
    """Bir .fnt dosyasındaki her boyutun taşıdığı Unicode kod noktalarını döndürür."""
    if len(data) < 0xE0:
        return []
    magic, ver = struct.unpack_from("<II", data, 0)
    if magic != SNO_MAGIC or ver != FNT_VERSION:
        return []
    _n_pages, n_sizes = struct.unpack_from("<II", data, 0xC8)
    st_off, st_sz = struct.unpack_from("<II", data, 0xD0)
    stride_s = st_sz // max(1, n_sizes)
    out: list[set[int]] = []
    for si in range(n_sizes):
        base = 0x10 + st_off + si * stride_s
        gcnt = struct.unpack_from("<I", data, base + 0x24)[0]
        goff = struct.unpack_from("<I", data, base + 0x28)[0]
        cps: set[int] = set()
        for gi in range(gcnt):
            cp = struct.unpack_from("<H", data, 0x10 + goff + gi * GLYPH_ENTRY_SIZE + 18)[0]
            cps.add(cp)
        out.append(cps)
    return out


def patch_fnt(data: bytes) -> tuple[bytes, list[str]]:
    """Diablo III .fnt dosyasına eksik İ, Ğ, Ş harflerini tüm boyutlara ekler.

    Döner: (yeni_fnt_baytlari, eklenen_harfler_listesi)
    """
    magic, ver = struct.unpack_from("<II", data, 0)
    if magic != SNO_MAGIC or ver != FNT_VERSION:
        raise ValueError("Geçerli Diablo III SNO v76 .fnt dosyası değil.")

    pt_off, pt_sz = struct.unpack_from("<II", data, 0xB8)
    n_pages, n_sizes = struct.unpack_from("<II", data, 0xC8)
    st_off, st_sz = struct.unpack_from("<II", data, 0xD0)
    stride_s = st_sz // n_sizes

    # Mevcut sayfaların başlıklarını ve UV rect tablolarını oku
    pages_raw: list[tuple[int, ...]] = []
    page_rects: list[list[tuple[float, float, float, float]]] = []
    for pi in range(n_pages):
        pb = 0x10 + pt_off + pi * PAGE_ENTRY_SIZE
        fields = struct.unpack_from("<10I", data, pb)
        pages_raw.append(fields)
        r_cnt, r_off = fields[7], fields[8]
        rects = [
            struct.unpack_from("<4f", data, 0x10 + r_off + ri * 16)
            for ri in range(r_cnt)
        ]
        page_rects.append(rects)

    # Sayfa görsellerini yalnızca gerektiğinde çöz (önbellekli)
    decoded_pages: dict[int, Image.Image] = {}

    def get_page_img(pi: int) -> Image.Image:
        if pi not in decoded_pages:
            f = pages_raw[pi]
            xtx_blob = data[0x10 + f[4] : 0x10 + f[4] + f[5]]
            decoded_pages[pi] = xtx.decode_xtx_image(xtx_blob)
        return decoded_pages[pi]

    # Her boyut için türetilecek yeni glifleri oluştur
    new_glyph_imgs: list[tuple[int, int, Image.Image, _GlyphRec]] = []  # (size_idx, target_cp, img, rec_template)
    per_size_glyphs: list[list[_GlyphRec]] = []
    added_chars: set[str] = set()

    for si in range(n_sizes):
        base_s = 0x10 + st_off + si * stride_s
        gcnt = struct.unpack_from("<I", data, base_s + 0x24)[0]
        goff = struct.unpack_from("<I", data, base_s + 0x28)[0]
        glyphs = [_unpack_glyph(data, 0x10 + goff + gi * GLYPH_ENTRY_SIZE) for gi in range(gcnt)]
        by_cp = {g.codepoint: g for g in glyphs}

        for target_cp, base_cp, mark_cp, kind in DERIVE_SPECS:
            if target_cp in by_cp:
                continue
            base_g = by_cp.get(base_cp)
            mark_g = by_cp.get(mark_cp)
            if base_g is None or mark_g is None:
                continue
            if base_g.page_idx >= n_pages or mark_g.page_idx >= n_pages:
                continue
            b_rects = page_rects[base_g.page_idx]
            m_rects = page_rects[mark_g.page_idx]
            if base_g.rect_idx >= len(b_rects) or mark_g.rect_idx >= len(m_rects):
                continue

            b_img = _crop_glyph(get_page_img(base_g.page_idx), b_rects[base_g.rect_idx])
            m_img = _crop_glyph(get_page_img(mark_g.page_idx), m_rects[mark_g.rect_idx])
            comp_img, new_by, new_h = _compose_glyph(b_img, base_g, m_img, mark_g, kind)
            rec = _GlyphRec(
                u0=base_g.u0,
                u1=base_g.u1,
                rect_idx=0,  # paketlemeden sonra doldurulacak
                u3=base_g.u3,
                bearing_x=base_g.bearing_x,
                bearing_y=new_by,
                height=new_h,
                advance_x=base_g.advance_x,
                page_idx=0,  # paketlemeden sonra doldurulacak
                codepoint=target_cp,
                b0=base_g.b0,
                b1=base_g.b1,
            )
            new_glyph_imgs.append((si, target_cp, comp_img, rec))
            added_chars.add(chr(target_cp))

        per_size_glyphs.append(glyphs)

    if not new_glyph_imgs:
        return data, []

    # Yeni glifleri tek sayfaya sığan en küçük 2'nin kuvveti R8 XTX atlasına paketle (Switch RAM tasarrufu)
    pad_px = 2
    atlas_w, atlas_h = 512, 512
    for cand_w, cand_h in ((128, 128), (256, 128), (256, 256), (512, 256), (512, 512)):
        tx, ty, trh = pad_px, pad_px, 0
        fits = True
        for _si, _cp, gimg, _rec in new_glyph_imgs:
            gw, gh = gimg.size
            if tx + gw + pad_px > cand_w:
                tx = pad_px
                ty += trh + pad_px
                trh = 0
            if ty + gh + pad_px > cand_h or gw + 2 * pad_px > cand_w:
                fits = False
                break
            tx += gw + pad_px
            trh = max(trh, gh)
        if fits:
            atlas_w, atlas_h = cand_w, cand_h
            break

    new_pages_imgs: list[Image.Image] = []
    new_pages_rects: list[list[tuple[float, float, float, float]]] = []
    cur_img = Image.new("L", (atlas_w, atlas_h), 0)
    cur_rects: list[tuple[float, float, float, float]] = []
    cx, cy, row_h = pad_px, pad_px, 0

    for si, _cp, gimg, rec in new_glyph_imgs:
        gw, gh = gimg.size
        if cx + gw + pad_px > atlas_w:
            cx = pad_px
            cy += row_h + pad_px
            row_h = 0
        if cy + gh + pad_px > atlas_h:
            new_pages_imgs.append(cur_img)
            new_pages_rects.append(cur_rects)
            cur_img = Image.new("L", (atlas_w, atlas_h), 0)
            cur_rects = []
            cx, cy, row_h = pad_px, pad_px, 0

        cur_img.paste(gimg, (cx, cy))
        rect = (cx / atlas_w, cy / atlas_h, (cx + gw) / atlas_w, (cy + gh) / atlas_h)
        rect_idx = len(cur_rects)
        cur_rects.append(rect)
        page_idx = n_pages + len(new_pages_imgs)
        rec.page_idx = page_idx
        rec.rect_idx = rect_idx
        per_size_glyphs[si].append(rec)

        cx += gw + pad_px
        row_h = max(row_h, gh)

    new_pages_imgs.append(cur_img)
    new_pages_rects.append(cur_rects)

    # Şablon XTX başlığı (mevcut ilk sayfadan)
    tmpl_p = pages_raw[0]
    tmpl_xtx = data[0x10 + tmpl_p[4] : 0x10 + tmpl_p[4] + tmpl_p[5]]

    # Orijinal .fnt yerleşimine birebir uy:
    # 1) Header (0x00..0xe8)
    # 2) Page Table (pt_off = 0xd8)
    # 3) Size Table (st_off = pt_off + new_pt_sz)
    # 4) Kerning blokları (varsa, ör. Script.fnt: size[i]+0x40..0x44)
    # 5) Güncellenmiş Glyph Tables (XTX'lerden ÖNCE!)
    # 6) Orijinal XTX + UV rect bölgesi (topluca kaydırılır) + Yeni XTX + UV rect sayfaları
    new_n_pages = n_pages + len(new_pages_imgs)
    new_pt_off = 0xD8
    new_pt_sz = new_n_pages * PAGE_ENTRY_SIZE
    new_st_off = new_pt_off + new_pt_sz
    new_st_sz = n_sizes * SIZE_ENTRY_SIZE

    out = bytearray(data[: 0x10 + new_pt_off])
    # Page Table + Size Table yer tutucusu
    out.extend(b"\x00" * (new_pt_sz + new_st_sz))

    def align16() -> int:
        pad = (-len(out)) & 15
        if pad:
            out.extend(b"\x00" * pad)
        return len(out) - 0x10  # 0x10-tabanlı ofset

    # Orijinal size entry kopyalarını hazırla
    size_entries = [
        bytearray(data[0x10 + st_off + si * stride_s : 0x10 + st_off + (si + 1) * stride_s])
        for si in range(n_sizes)
    ]

    # 4) Kerning bloklarını kopyala (size_entry +0x40 = kern_off, +0x44 = kern_sz)
    for si in range(n_sizes):
        k_off, k_sz = struct.unpack_from("<II", size_entries[si], 0x40)
        if k_sz > 0 and k_off > 0:
            new_koff = align16()
            out.extend(data[0x10 + k_off : 0x10 + k_off + k_sz])
            struct.pack_into("<I", size_entries[si], 0x40, new_koff)

    # 5) Güncellenmiş (codepoint sıralı) Glyph Tables — XTX'lerden ÖNCE
    for si, glyphs in enumerate(per_size_glyphs):
        glyphs.sort(key=lambda g: g.codepoint)
        new_goff = align16()
        for g in glyphs:
            out.extend(g.pack())
        new_gsz = len(glyphs) * GLYPH_ENTRY_SIZE
        struct.pack_into("<I", size_entries[si], 0x24, len(glyphs))
        struct.pack_into("<II", size_entries[si], 0x28, new_goff, new_gsz)

    # 6a) Orijinal XTX + UV rect verilerini topluca kopyala ve ofsetleri delta kadar kaydır
    old_xtx_start = min(p[4] for p in pages_raw)
    new_xtx_start = align16()
    delta = new_xtx_start - old_xtx_start
    out.extend(data[0x10 + old_xtx_start :])

    all_page_entries: list[tuple[int, ...]] = []
    for p in pages_raw:
        all_page_entries.append(
            (
                p[0],
                p[1],
                p[2],
                p[3],
                p[4] + delta,  # xtx_off
                p[5],
                p[6],
                p[7],
                p[8] + delta if p[8] else 0,  # rect_off
                p[9],
            )
        )

    # 6b) Yeni XTX sayfalarını ve UV rect tablolarını sona ekle
    for p_img, p_rects in zip(new_pages_imgs, new_pages_rects, strict=True):
        xtx_off = align16()
        xtx_bytes = xtx.build_xtx_r8(p_img, tmpl_xtx)
        out.extend(xtx_bytes)
        r_off = align16()
        for r in p_rects:
            out.extend(struct.pack("<4f", *r))
        r_sz = len(p_rects) * 16
        all_page_entries.append(
            (
                tmpl_p[0],
                tmpl_p[1],
                atlas_w,
                atlas_h,
                xtx_off,
                len(xtx_bytes),
                0xFFFFFFFF,
                len(p_rects),
                r_off,
                r_sz,
            )
        )

    # Header + Page Table + Size Table alanlarını yerlerine yaz
    struct.pack_into("<II", out, 0xB8, new_pt_off, new_pt_sz)
    struct.pack_into("<II", out, 0xC8, new_n_pages, n_sizes)
    struct.pack_into("<II", out, 0xD0, new_st_off, new_st_sz)
    for pi, pe in enumerate(all_page_entries):
        struct.pack_into("<10I", out, 0x10 + new_pt_off + pi * PAGE_ENTRY_SIZE, *pe)
    for si, se in enumerate(size_entries):
        pos = 0x10 + new_st_off + si * stride_s
        out[pos : pos + stride_s] = se

    return bytes(out), sorted(added_chars)


def render_preview(patched_fnt: bytes, title: str, sample_text: str = "AĞAÇ IŞIK İĞNE ŞAFAK çğıİöşüÇĞÖŞÜ âîû") -> Image.Image:
    """Yamalanmış .fnt dosyasının en büyük boyutundan yerel piksel önizleme görüntüsü üretir."""
    pt_off, _pt_sz = struct.unpack_from("<II", patched_fnt, 0xB8)
    n_pages, n_sizes = struct.unpack_from("<II", patched_fnt, 0xC8)
    st_off, st_sz = struct.unpack_from("<II", patched_fnt, 0xD0)
    stride_s = st_sz // n_sizes
    # En büyük boyutu seç (okunaklılık için)
    si = n_sizes - 1
    base_s = 0x10 + st_off + si * stride_s
    gcnt = struct.unpack_from("<I", patched_fnt, base_s + 0x24)[0]
    goff = struct.unpack_from("<I", patched_fnt, base_s + 0x28)[0]
    ptsize = struct.unpack_from("<f", patched_fnt, base_s + 0x54)[0]

    by_cp: dict[int, _GlyphRec] = {}
    for gi in range(gcnt):
        g = _unpack_glyph(patched_fnt, 0x10 + goff + gi * GLYPH_ENTRY_SIZE)
        by_cp[g.codepoint] = g

    decoded: dict[int, tuple[Image.Image, list[tuple[float, float, float, float]]]] = {}

    def get_page(pi: int) -> tuple[Image.Image, list[tuple[float, float, float, float]]]:
        if pi not in decoded:
            pb = 0x10 + pt_off + pi * PAGE_ENTRY_SIZE
            f = struct.unpack_from("<10I", patched_fnt, pb)
            img = xtx.decode_xtx_image(patched_fnt[0x10 + f[4] : 0x10 + f[4] + f[5]])
            rects = [struct.unpack_from("<4f", patched_fnt, 0x10 + f[8] + ri * 16) for ri in range(f[7])]
            decoded[pi] = (img, rects)
        return decoded[pi]

    # Genişlik ve yükseklik hesapla
    max_by = max((by_cp[ord(c)].bearing_y for c in sample_text if ord(c) in by_cp), default=24)
    max_below = max((by_cp[ord(c)].height - by_cp[ord(c)].bearing_y for c in sample_text if ord(c) in by_cp), default=8)
    total_w = 24 + sum((by_cp[ord(c)].advance_x if ord(c) in by_cp else 12) for c in sample_text)
    baseline_y = 28 + max_by
    canvas_h = baseline_y + max_below + 20
    canvas = Image.new("RGB", (max(420, total_w), max(72, canvas_h)), (24, 24, 28))
    draw = ImageDraw.Draw(canvas)
    draw.text((8, 4), f"{title} ({ptsize:.0f}pt)", fill=(200, 180, 120))
    # Taban çizgisi kılavuzu (koyu kırmızı)
    draw.line([(8, baseline_y), (canvas.width - 8, baseline_y)], fill=(120, 40, 40), width=1)

    pen_x = 12
    for ch in sample_text:
        g = by_cp.get(ord(ch))
        if g is None:
            pen_x += 10
            continue
        if g.page_idx < n_pages and ch != " ":
            pimg, prects = get_page(g.page_idx)
            if g.rect_idx < len(prects):
                gimg = _crop_glyph(pimg, prects[g.rect_idx])
                gx = pen_x + g.bearing_x
                gy = baseline_y - g.bearing_y
                # Yeni türetilen İ Ğ Ş harflerini altın sarısı, diğerlerini beyaz çiz
                tint = (255, 220, 100) if ch in "İĞŞ" else (240, 240, 245)
                colored = Image.new("RGB", gimg.size, tint)
                canvas.paste(colored, (gx, gy), gimg)
        pen_x += max(1, g.advance_x)

    return canvas
