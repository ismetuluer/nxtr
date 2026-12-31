"""KINGDOM HEARTS HD 1.5+2.5 ReMIX TIM2 + .inf/.cod yazı tipi yamacısı.

`Mare.pkg`, `SettingMenu.pkg` ve `Theater.pkg` içindeki İngilizce (`uk/font/`) yazı tiplerine
(`eventfont` 8bpp CLUT TIM2 ve `menufont` 32bpp RGBA TIM2) eksik 6 Türkçe harfi (`ı İ ş Ş ğ Ğ`)
yazı tipinin kendi `i I s S ç Ç g G` gliflerinden türeterek ekler; `ç Ç ö Ö ü Ü â î û Â Î Û`
yerleşik olarak mevcuttur.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from nxceviri.core.formats.base import FormatError

TIM2_MAGIC = b"TIM2"
TURKISH_TARGET = "çğıİöşüÇĞÖŞÜâîûÂÎÛ"
TURKISH_MISSING_ORDER = ("ı", "İ", "ş", "Ş", "ğ", "Ğ")


@dataclass(frozen=True)
class FontInf:
    count: int
    atlas_w: int
    atlas_h: int
    cell_w: int
    cell_h: int
    tail: bytes


@dataclass(frozen=True)
class GlyphRec:
    codepoint: int
    x: int
    y: int
    flags: int
    advance: int


def parse_inf(data: bytes) -> FontInf:
    if len(data) < 8:
        raise FormatError("Font .inf dosyası 8 bayttan kısa.")
    cnt, w, h, gw, gh = struct.unpack_from("<HHHBB", data, 0)
    return FontInf(count=cnt, atlas_w=w, atlas_h=h, cell_w=gw, cell_h=gh, tail=data[8:])


def build_inf(inf: FontInf) -> bytes:
    return struct.pack("<HHHBB", inf.count, inf.atlas_w, inf.atlas_h, inf.cell_w, inf.cell_h) + inf.tail


def parse_cod(data: bytes, count: int) -> list[GlyphRec]:
    if len(data) < count * 8:
        raise FormatError(f"Font .cod dosyası eksik: {count} kayıt için {count * 8} bayt gerekli.")
    recs: list[GlyphRec] = []
    for i in range(count):
        cp, x, y, flags, adv = struct.unpack_from("<HHHBB", data, i * 8)
        recs.append(GlyphRec(codepoint=cp, x=x, y=y, flags=flags, advance=adv))
    return recs


def build_cod(recs: list[GlyphRec]) -> bytes:
    out = bytearray(len(recs) * 8)
    for i, r in enumerate(recs):
        struct.pack_into("<HHHBB", out, i * 8, r.codepoint, r.x, r.y, r.flags, r.advance)
    if len(out) % 16 != 0:
        out.extend(b"\xcd" * (16 - (len(out) % 16)))
    return bytes(out)


def _csm1_clut_index(i: int) -> int:
    """PS2 CSM1 256-renk CLUT karıştırma indeksi (blok içi 8..15 <-> 16..23)."""
    block = i & 31
    if 8 <= block < 16:
        return i + 8
    if 16 <= block < 24:
        return i - 8
    return i


@dataclass
class Tim2Image:
    header: bytes  # 16B dosya başlığı + pic başlığı (16 + hsz)
    width: int
    height: int
    itype: int  # 2=RGB24, 3=RGBA32, 4=4bpp, 5=8bpp
    ctype: int
    ccol: int
    pixels: bytearray
    clut: bytes
    tail: bytes

    def to_rgba(self) -> Image.Image:
        w, h = self.width, self.height
        if self.itype == 3:
            img = Image.frombytes("RGBA", (w, h), bytes(self.pixels))
            r, g, b, a = img.split()
            lo, hi = a.getextrema()
            if 0 < hi <= 128:
                lut = [255 if i >= 128 else (i * 255) // 128 for i in range(256)]
                a = a.point(lut)
                img = Image.merge("RGBA", (r, g, b, a))
            return img
        if self.itype == 2:
            return Image.frombytes("RGB", (w, h), bytes(self.pixels)).convert("RGBA")
        if self.itype == 5 and len(self.clut) >= 1024:
            # 8bpp + 256 renk RGBA32 CLUT (C hızında Pillow LUT)
            idx_img = Image.frombytes("L", (w, h), bytes(self.pixels[: w * h]))
            r = idx_img.point(self.clut[0:1024:4])
            g = idx_img.point(self.clut[1:1024:4])
            b = idx_img.point(self.clut[2:1024:4])
            a = idx_img.point(self.clut[3:1024:4])
            return Image.merge("RGBA", (r, g, b, a))
        if self.itype == 4 and len(self.clut) >= 64:
            # 4bpp + 16 renk RGBA32 CLUT
            unpacked = bytearray(w * h)
            px = 0
            limit = w * h
            for byte in self.pixels:
                if px < limit:
                    unpacked[px] = byte & 0x0F
                    px += 1
                if px < limit:
                    unpacked[px] = (byte >> 4) & 0x0F
                    px += 1
            idx_img = Image.frombytes("L", (w, h), bytes(unpacked))
            r_lut = list(self.clut[0:64:4]) + [0] * 240
            g_lut = list(self.clut[1:64:4]) + [0] * 240
            b_lut = list(self.clut[2:64:4]) + [0] * 240
            a_lut = list(self.clut[3:64:4]) + [0] * 240
            return Image.merge("RGBA", (idx_img.point(r_lut), idx_img.point(g_lut), idx_img.point(b_lut), idx_img.point(a_lut)))
        raise FormatError(f"Desteklenmeyen TIM2 piksel biçimi: itype={self.itype}, ctype={self.ctype}")

    def to_bytes(self) -> bytes:
        return self.header + bytes(self.pixels) + self.clut + self.tail


def parse_tim2(data: bytes) -> Tim2Image:
    if len(data) < 64 or data[:4] != TIM2_MAGIC:
        raise FormatError("Geçerli bir TIM2 dosyası değil.")
    _ver, align, pics = struct.unpack_from("<BBH", data, 4)
    if pics < 1:
        raise FormatError("TIM2 dosyasında görüntü yok.")
    pic_off = 16 if align == 0 else 128
    tsz, csz, isz, hsz, ccol, _pfmt, _mip, ctype, itype, w, h = struct.unpack_from("<IIIHHBBBBHH", data, pic_off)
    pix_off = pic_off + hsz
    clut_off = pix_off + isz
    end_off = clut_off + csz
    if end_off > len(data):
        raise FormatError("TIM2 verisi kesik.")
    return Tim2Image(
        header=data[:pix_off],
        width=w,
        height=h,
        itype=itype,
        ctype=ctype,
        ccol=ccol,
        pixels=bytearray(data[pix_off:clut_off]),
        clut=data[clut_off:end_off],
        tail=data[end_off:],
    )


def _cell_bpp(tm2: Tim2Image) -> int:
    if tm2.itype == 5:
        return 1
    if tm2.itype == 3:
        return 4
    raise FormatError(f"Font yaması yalnızca 8bpp (itype=5) ve 32bpp (itype=3) TIM2 destekler (gelen: {tm2.itype}).")


def _get_cell(tm2: Tim2Image, x: int, y: int, cw: int, ch: int) -> list[list[bytes]]:
    bpp = _cell_bpp(tm2)
    stride = tm2.width * bpp
    rows: list[list[bytes]] = []
    for dy in range(ch):
        base = (y + dy) * stride + x * bpp
        rows.append([bytes(tm2.pixels[base + dx * bpp : base + (dx + 1) * bpp]) for dx in range(cw)])
    return rows


def _put_cell(tm2: Tim2Image, x: int, y: int, cell: list[list[bytes]]) -> None:
    bpp = _cell_bpp(tm2)
    stride = tm2.width * bpp
    for dy, row in enumerate(cell):
        base = (y + dy) * stride + x * bpp
        for dx, px in enumerate(row):
            tm2.pixels[base + dx * bpp : base + (dx + 1) * bpp] = px


def _ink(px: bytes, tm2: Tim2Image) -> int:
    """Pikselin görünürlük (alfa) değerini 0..255 aralığında döndürür."""
    if tm2.itype == 5:
        idx = px[0]
        return tm2.clut[idx * 4 + 3] if len(tm2.clut) >= (idx + 1) * 4 else idx
    return px[3]


def _empty_px(tm2: Tim2Image) -> bytes:
    return b"\x00" * _cell_bpp(tm2)


def _bbox(cell: list[list[bytes]], tm2: Tim2Image, thresh: int = 8) -> tuple[int, int, int, int] | None:
    xs: list[int] = []
    ys: list[int] = []
    for y, row in enumerate(cell):
        for x, px in enumerate(row):
            if _ink(px, tm2) >= thresh:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _overlay(dst: list[list[bytes]], src: list[list[bytes]], dx: int, dy: int, tm2: Tim2Image) -> None:
    ch = len(dst)
    cw = len(dst[0])
    for y, row in enumerate(src):
        ty = y + dy
        if not (0 <= ty < ch):
            continue
        for x, px in enumerate(row):
            tx = x + dx
            if not (0 <= tx < cw):
                continue
            if _ink(px, tm2) > _ink(dst[ty][tx], tm2):
                dst[ty][tx] = px


def _split_dot_and_stem(cell_i: list[list[bytes]], tm2: Tim2Image) -> tuple[list[list[bytes]], list[list[bytes]]]:
    """`i` glifini üst nokta ve alt gövde olarak iki ayrı hücreye ayırır."""
    ch, cw = len(cell_i), len(cell_i[0])
    zero = _empty_px(tm2)
    row_ink = [max(_ink(px, tm2) for px in row) for row in cell_i]
    bb = _bbox(cell_i, tm2)
    if bb is None:
        return [[zero] * cw for _ in range(ch)], [row[:] for row in cell_i]
    _x0, y0, _x1, y1 = bb
    # Üstten aşağı inerek nokta ile gövde arasındaki en sığ vadiyi (boş satırı) bul
    split_y = y0 + max(2, (y1 - y0) // 3)
    best_val = 256
    for y in range(y0 + 1, min(y1, y0 + (y1 - y0) * 2 // 3)):
        if row_ink[y] < best_val:
            best_val = row_ink[y]
            split_y = y
            if best_val == 0:
                break
    dot = [[cell_i[y][x] if y < split_y else zero for x in range(cw)] for y in range(ch)]
    stem = [[cell_i[y][x] if y >= split_y else zero for x in range(cw)] for y in range(ch)]
    return dot, stem


def _extract_cedilla(cell_c: list[list[bytes]], cell_ref: list[list[bytes]], tm2: Tim2Image) -> list[list[bytes]]:
    """`ç`/`Ç` glifinin taban çizgisi altındaki çengelini ayırır."""
    ch, cw = len(cell_c), len(cell_c[0])
    zero = _empty_px(tm2)
    ref_bb = _bbox(cell_ref, tm2)
    base_y = ref_bb[3] if ref_bb else ch * 3 // 4
    return [[cell_c[y][x] if y >= base_y - 1 else zero for x in range(cw)] for y in range(ch)]


def _draw_breve(cw: int, ch: int, tm2: Tim2Image, sample_px: bytes) -> list[list[bytes]]:
    """Fontta `ă`/`˘` yoksa ğ/Ğ üstü için yumuşak kavis (breve) çizer."""
    zero = _empty_px(tm2)
    out = [[zero] * cw for _ in range(ch)]
    # 7x3 piksel yumuşak yay (x=0..6, y=0..2)
    coords = ((0, 0), (1, 1), (2, 2), (3, 2), (4, 2), (5, 1), (6, 0))
    for x, y in coords:
        if x < cw and y < ch:
            out[y][x] = sample_px
            if y + 1 < ch:
                out[y + 1][x] = sample_px
    return out


def _max_ink_pixel(cell: list[list[bytes]], tm2: Tim2Image) -> bytes:
    best = _empty_px(tm2)
    best_score = -1
    for row in cell:
        for px in row:
            a = _ink(px, tm2)
            if tm2.itype == 5 and len(tm2.clut) >= (px[0] + 1) * 4:
                r, g, b, _ = tm2.clut[px[0] * 4 : px[0] * 4 + 4]
                score = a * 4 + r + g + b if a >= 180 else a
            else:
                score = a
            if score > best_score:
                best_score = score
                best = px
    return best


def patch_kh_font(
    inf_data: bytes,
    cod_data: bytes,
    tm2_data: bytes,
) -> tuple[bytes, bytes, bytes, list[str]]:
    """`.inf`, `.cod` ve `.tm2` üçlüsüne eksik Türkçe harfleri (`ı İ ş Ş ğ Ğ`) ekler.

    Dönüş: `(yeni_inf, yeni_cod, yeni_tm2, eklenen_harfler)`
    """
    inf = parse_inf(inf_data)
    recs = parse_cod(cod_data, inf.count)
    tm2 = parse_tim2(tm2_data)
    by_cp = {r.codepoint: r for r in recs}

    missing = [ch for ch in TURKISH_MISSING_ORDER if ord(ch) not in by_cp]
    if not missing:
        return inf_data, cod_data, tm2_data, []

    cw, ch = inf.cell_w, inf.cell_h
    used = {(r.x, r.y) for r in recs}
    max_y = max((r.y for r in recs), default=0)

    def next_free_cell() -> tuple[int, int]:
        for y in range(max_y, inf.atlas_h - ch + 1, ch):
            for x in range(0, inf.atlas_w - cw + 1, cw):
                if (x, y) not in used:
                    used.add((x, y))
                    return x, y
        raise FormatError("Font atlasında yeni Türkçe glifler için boş hücre kalmadı.")

    def get_glyph(c: str) -> tuple[GlyphRec, list[list[bytes]]] | None:
        rec = by_cp.get(ord(c))
        if rec is None:
            return None
        return rec, _get_cell(tm2, rec.x, rec.y, cw, ch)

    i_pair = get_glyph("i")
    I_pair = get_glyph("I")
    s_pair = get_glyph("s")
    S_pair = get_glyph("S")
    c_pair = get_glyph("ç")
    C_pair = get_glyph("Ç")
    g_pair = get_glyph("g")
    G_pair = get_glyph("G")

    dot_cell = None
    stem_i_cell = None
    if i_pair is not None:
        dot_cell, stem_i_cell = _split_dot_and_stem(i_pair[1], tm2)

    added: list[str] = []
    for target in missing:
        new_cell: list[list[bytes]] | None = None
        adv = cw // 2
        if target == "ı" and i_pair is not None and stem_i_cell is not None:
            new_cell = stem_i_cell
            adv = i_pair[0].advance
        elif target == "İ" and I_pair is not None and dot_cell is not None:
            new_cell = [row[:] for row in I_pair[1]]
            adv = I_pair[0].advance
            bb_I = _bbox(new_cell, tm2)
            bb_d = _bbox(dot_cell, tm2)
            if bb_I and bb_d:
                cx_I = (bb_I[0] + bb_I[2]) // 2
                cx_d = (bb_d[0] + bb_d[2]) // 2
                dx = cx_I - cx_d
                dy = max(0, bb_I[1] - (bb_d[3] - bb_d[1] + 2)) - bb_d[1]
                _overlay(new_cell, dot_cell, dx, dy, tm2)
        elif target == "ş" and s_pair is not None and c_pair is not None:
            new_cell = [row[:] for row in s_pair[1]]
            adv = s_pair[0].advance
            ced = _extract_cedilla(c_pair[1], s_pair[1], tm2)
            bb_s = _bbox(new_cell, tm2)
            bb_c = _bbox(ced, tm2)
            if bb_s and bb_c:
                dx = ((bb_s[0] + bb_s[2]) // 2) - ((bb_c[0] + bb_c[2]) // 2)
                dy = (bb_s[3] - 1) - bb_c[1]
                _overlay(new_cell, ced, dx, dy, tm2)
        elif target == "Ş" and S_pair is not None and (C_pair is not None or c_pair is not None):
            new_cell = [row[:] for row in S_pair[1]]
            adv = S_pair[0].advance
            src_ced = C_pair[1] if C_pair is not None else c_pair[1]  # type: ignore[index]
            ced = _extract_cedilla(src_ced, S_pair[1], tm2)
            bb_S = _bbox(new_cell, tm2)
            bb_c = _bbox(ced, tm2)
            if bb_S and bb_c:
                dx = ((bb_S[0] + bb_S[2]) // 2) - ((bb_c[0] + bb_c[2]) // 2)
                dy = (bb_S[3] - 1) - bb_c[1]
                _overlay(new_cell, ced, dx, dy, tm2)
        elif target == "ğ" and g_pair is not None:
            new_cell = [row[:] for row in g_pair[1]]
            adv = g_pair[0].advance
            bb_g = _bbox(new_cell, tm2)
            sample = _max_ink_pixel(new_cell, tm2)
            breve = _draw_breve(cw, ch, tm2, sample)
            bb_b = _bbox(breve, tm2)
            if bb_g and bb_b:
                dx = ((bb_g[0] + bb_g[2]) // 2) - ((bb_b[0] + bb_b[2]) // 2)
                dy = max(0, bb_g[1] - 4) - bb_b[1]
                _overlay(new_cell, breve, dx, dy, tm2)
        elif target == "Ğ" and G_pair is not None:
            new_cell = [row[:] for row in G_pair[1]]
            adv = G_pair[0].advance
            bb_G = _bbox(new_cell, tm2)
            sample = _max_ink_pixel(new_cell, tm2)
            breve = _draw_breve(cw, ch, tm2, sample)
            bb_b = _bbox(breve, tm2)
            if bb_G and bb_b:
                dx = ((bb_G[0] + bb_G[2]) // 2) - ((bb_b[0] + bb_b[2]) // 2)
                dy = max(0, bb_G[1] - 4) - bb_b[1]
                _overlay(new_cell, breve, dx, dy, tm2)

        if new_cell is None:
            continue
        nx, ny = next_free_cell()
        _put_cell(tm2, nx, ny, new_cell)
        recs.append(GlyphRec(codepoint=ord(target), x=nx, y=ny, flags=0, advance=adv))
        added.append(target)

    # .cod tablosunu kod noktasına göre sırala (oyun ikili arama yapabilir)
    recs.sort(key=lambda r: r.codepoint)
    new_inf = FontInf(
        count=len(recs),
        atlas_w=inf.atlas_w,
        atlas_h=inf.atlas_h,
        cell_w=inf.cell_w,
        cell_h=inf.cell_h,
        tail=inf.tail,
    )
    return build_inf(new_inf), build_cod(recs), tm2.to_bytes(), added


def render_preview(
    inf_data: bytes,
    cod_data: bytes,
    tm2_data: bytes,
    out_path: Path,
    sample_text: str = "Pijamalı hasta yağız şoföre çabucak güvendi. İĞŞÇÖÜ âîû",
) -> Path:
    """Yamalanmış yazı tipinden yerel piksel önizlemesi PNG dosyası üretir."""
    inf = parse_inf(inf_data)
    recs = parse_cod(cod_data, inf.count)
    tm2 = parse_tim2(tm2_data)
    atlas = tm2.to_rgba()
    by_cp = {r.codepoint: r for r in recs}

    cw, ch = inf.cell_w, inf.cell_h
    pad = 12
    scale = 2
    total_w = sum(by_cp[ord(c)].advance if ord(c) in by_cp else cw // 3 for c in sample_text) + pad * 2
    canvas = Image.new("RGBA", (max(total_w, 320), ch + pad * 2), (20, 20, 24, 255))
    cursor_x = pad
    for ch_s in sample_text:
        rec = by_cp.get(ord(ch_s))
        if rec is None:
            cursor_x += cw // 3
            continue
        glyph = atlas.crop((rec.x, rec.y, rec.x + cw, rec.y + ch))
        canvas.alpha_composite(glyph, (cursor_x, pad))
        cursor_x += max(rec.advance, 1)
    canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.Resampling.NEAREST)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "PNG")
    return out_path
