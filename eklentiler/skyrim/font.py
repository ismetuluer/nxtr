"""Skyrim SWF `DefineFont3` (Tag 75) ve `DefineFontAlignZones` (Tag 73) Türkçe harf yamacısı.

`interface/fonts_en.swf` içindeki 5 ana Latin vektör fontuna eksik 6 Türkçe harfi (`ğ Ğ ı İ ş Ş`)
fontun kendi vektör gliflerinden (SWF SHAPE kayıtları) türeterek ekler ve `interface/fontconfig.txt`
içindeki `validNameChars` listesini günceller.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Literal

TARGET_LETTERS = "çğıİöşüÇĞÖŞÜ"
NEEDED_CODES = (
    0x0131,  # ı
    0x0130,  # İ
    0x015F,  # ş
    0x015E,  # Ş
    0x011F,  # ğ
    0x011E,  # Ğ
)

# ---------------------------------------------------------------------------
# Bit okuyucu / yazıcı (MSB-first, SWF standardı)
# ---------------------------------------------------------------------------


class _BitReader:
    def __init__(self, data: bytes, byte_pos: int = 0) -> None:
        self._data = data
        self._bit_pos = byte_pos * 8

    @property
    def byte_pos(self) -> int:
        return (self._bit_pos + 7) // 8

    def align(self) -> None:
        rem = self._bit_pos & 7
        if rem:
            self._bit_pos += 8 - rem

    def read_ub(self, n: int) -> int:
        if n == 0:
            return 0
        val = 0
        for _ in range(n):
            b = self._data[self._bit_pos >> 3]
            bit = (b >> (7 - (self._bit_pos & 7))) & 1
            val = (val << 1) | bit
            self._bit_pos += 1
        return val

    def read_sb(self, n: int) -> int:
        if n == 0:
            return 0
        val = self.read_ub(n)
        if val & (1 << (n - 1)):
            val -= 1 << n
        return val


class _BitWriter:
    def __init__(self) -> None:
        self._buf = bytearray()
        self._cur = 0
        self._nbits = 0

    def write_ub(self, val: int, n: int) -> None:
        for i in range(n - 1, -1, -1):
            self._cur = (self._cur << 1) | ((val >> i) & 1)
            self._nbits += 1
            if self._nbits == 8:
                self._buf.append(self._cur)
                self._cur = 0
                self._nbits = 0

    def write_sb(self, val: int, n: int) -> None:
        if n == 0:
            return
        mask = (1 << n) - 1
        self.write_ub(val & mask, n)

    def align(self) -> None:
        if self._nbits:
            self._buf.append(self._cur << (8 - self._nbits))
            self._cur = 0
            self._nbits = 0

    def to_bytes(self) -> bytes:
        self.align()
        return bytes(self._buf)


def _signed_bits_needed(*values: int) -> int:
    m = 0
    for v in values:
        if v == 0:
            continue
        bits = (v.bit_length() + 1) if v > 0 else ((-v - 1).bit_length() + 1)
        m = max(m, bits)
    return m


def _read_rect(reader: _BitReader) -> tuple[int, int, int, int]:
    reader.align()
    nbits = reader.read_ub(5)
    xmin = reader.read_sb(nbits)
    xmax = reader.read_sb(nbits)
    ymin = reader.read_sb(nbits)
    ymax = reader.read_sb(nbits)
    reader.align()
    return xmin, xmax, ymin, ymax


def _write_rect(writer: _BitWriter, rect: tuple[int, int, int, int]) -> None:
    writer.align()
    xmin, xmax, ymin, ymax = rect
    nbits = _signed_bits_needed(xmin, xmax, ymin, ymax)
    writer.write_ub(nbits, 5)
    writer.write_sb(xmin, nbits)
    writer.write_sb(xmax, nbits)
    writer.write_sb(ymin, nbits)
    writer.write_sb(ymax, nbits)
    writer.align()


# ---------------------------------------------------------------------------
# SWF SHAPE ayrıştırma, kontur işleme ve yeniden kodlama
# ---------------------------------------------------------------------------

# Bir kenar: ("L", x1, y1) veya ("Q", cx, cy, x1, y1)
_Edge = tuple[Literal["L"], int, int] | tuple[Literal["Q"], int, int, int, int]


@dataclass
class _Subpath:
    fill0: int
    fill1: int
    start_x: int
    start_y: int
    edges: list[_Edge]

    def bbox(self) -> tuple[int, int, int, int]:
        xs = [self.start_x]
        ys = [self.start_y]
        for e in self.edges:
            if e[0] == "L":
                xs.append(e[1])
                ys.append(e[2])
            else:
                xs.extend((e[1], e[3]))
                ys.extend((e[2], e[4]))
        return min(xs), max(xs), min(ys), max(ys)

    def translate(self, dx: int, dy: int) -> _Subpath:
        new_edges: list[_Edge] = []
        for e in self.edges:
            if e[0] == "L":
                new_edges.append(("L", e[1] + dx, e[2] + dy))
            else:
                new_edges.append(("Q", e[1] + dx, e[2] + dy, e[3] + dx, e[4] + dy))
        return _Subpath(self.fill0, self.fill1, self.start_x + dx, self.start_y + dy, new_edges)


def _decode_shape(shape_bytes: bytes) -> list[_Subpath]:
    """SWF DefineFont3 SHAPE kaydını mutlak koordinatlı alt yollara ayırır."""
    if not shape_bytes:
        return []
    r = _BitReader(shape_bytes, 0)
    fill_bits = r.read_ub(4)
    line_bits = r.read_ub(4)
    cur_x = 0
    cur_y = 0
    fill0 = 0
    fill1 = 0
    subpaths: list[_Subpath] = []
    cur_sub: _Subpath | None = None

    while True:
        type_flag = r.read_ub(1)
        if type_flag == 0:
            flags = r.read_ub(5)
            if flags == 0:
                break  # EndShapeRecord
            state_new_styles = bool(flags & 0x10)
            state_line_style = bool(flags & 0x08)
            state_fill1 = bool(flags & 0x04)
            state_fill0 = bool(flags & 0x02)
            state_move = bool(flags & 0x01)
            if state_move:
                mbits = r.read_ub(5)
                cur_x = r.read_sb(mbits)
                cur_y = r.read_sb(mbits)
            if state_fill0:
                fill0 = r.read_ub(fill_bits)
            if state_fill1:
                fill1 = r.read_ub(fill_bits)
            if state_line_style:
                _ = r.read_ub(line_bits)
            if state_new_styles:
                # DefineFont3 gliflerinde normalde bulunmaz
                break
            if cur_sub is not None and cur_sub.edges:
                subpaths.append(cur_sub)
            cur_sub = _Subpath(fill0, fill1, cur_x, cur_y, [])
        else:
            straight = r.read_ub(1)
            nbits = r.read_ub(4) + 2
            if cur_sub is None:
                cur_sub = _Subpath(fill0, fill1, cur_x, cur_y, [])
            if straight:
                general = r.read_ub(1)
                if general:
                    dx = r.read_sb(nbits)
                    dy = r.read_sb(nbits)
                else:
                    vert = r.read_ub(1)
                    if vert:
                        dx = 0
                        dy = r.read_sb(nbits)
                    else:
                        dx = r.read_sb(nbits)
                        dy = 0
                cur_x += dx
                cur_y += dy
                cur_sub.edges.append(("L", cur_x, cur_y))
            else:
                cdx = r.read_sb(nbits)
                cdy = r.read_sb(nbits)
                adx = r.read_sb(nbits)
                ady = r.read_sb(nbits)
                cx = cur_x + cdx
                cy = cur_y + cdy
                cur_x = cx + adx
                cur_y = cy + ady
                cur_sub.edges.append(("Q", cx, cy, cur_x, cur_y))
    if cur_sub is not None and cur_sub.edges:
        subpaths.append(cur_sub)
    return subpaths


def _encode_shape(subpaths: list[_Subpath]) -> bytes:
    """Alt yolları SWF DefineFont3 SHAPE kaydına kodlar."""
    w = _BitWriter()
    w.write_ub(1, 4)  # NumFillBits = 1
    w.write_ub(0, 4)  # NumLineBits = 0
    cur_f0 = -1
    cur_f1 = -1

    for sp in subpaths:
        if not sp.edges:
            continue
        need_f0 = sp.fill0 != cur_f0
        need_f1 = sp.fill1 != cur_f1
        flags = 0x01  # StateMoveTo
        if need_f0:
            flags |= 0x02
        if need_f1:
            flags |= 0x04
        w.write_ub(0, 1)
        w.write_ub(flags, 5)
        mbits = _signed_bits_needed(sp.start_x, sp.start_y)
        w.write_ub(mbits, 5)
        w.write_sb(sp.start_x, mbits)
        w.write_sb(sp.start_y, mbits)
        if need_f0:
            w.write_ub(sp.fill0 & 1, 1)
            cur_f0 = sp.fill0
        if need_f1:
            w.write_ub(sp.fill1 & 1, 1)
            cur_f1 = sp.fill1

        cx, cy = sp.start_x, sp.start_y
        for e in sp.edges:
            if e[0] == "L":
                dx, dy = e[1] - cx, e[2] - cy
                if dx == 0 and dy == 0:
                    continue
                nb = max(2, _signed_bits_needed(dx, dy))
                w.write_ub(1, 1)  # edge
                w.write_ub(1, 1)  # straight
                w.write_ub(nb - 2, 4)
                if dx != 0 and dy != 0:
                    w.write_ub(1, 1)
                    w.write_sb(dx, nb)
                    w.write_sb(dy, nb)
                elif dx == 0:
                    w.write_ub(0, 1)
                    w.write_ub(1, 1)
                    w.write_sb(dy, nb)
                else:
                    w.write_ub(0, 1)
                    w.write_ub(0, 1)
                    w.write_sb(dx, nb)
                cx, cy = e[1], e[2]
            else:
                cdx, cdy = e[1] - cx, e[2] - cy
                adx, ady = e[3] - e[1], e[4] - e[2]
                nb = max(2, _signed_bits_needed(cdx, cdy, adx, ady))
                w.write_ub(1, 1)  # edge
                w.write_ub(0, 1)  # curved
                w.write_ub(nb - 2, 4)
                w.write_sb(cdx, nb)
                w.write_sb(cdy, nb)
                w.write_sb(adx, nb)
                w.write_sb(ady, nb)
                cx, cy = e[3], e[4]

    w.write_ub(0, 6)  # EndShapeRecord
    return w.to_bytes()


def _shapes_bbox(subpaths: list[_Subpath]) -> tuple[int, int, int, int]:
    if not subpaths:
        return (0, 0, 0, 0)
    boxes = [sp.bbox() for sp in subpaths]
    return (
        min(b[0] for b in boxes),
        max(b[1] for b in boxes),
        min(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _group_closed_contours(subpaths: list[_Subpath]) -> list[list[_Subpath]]:
    """Alt yolları bağlı kapalı konturlar halinde gruplar (y-koordinatıyla nokta/gövde ayrımı için)."""
    if len(subpaths) <= 1:
        return [subpaths] if subpaths else []
    # Her alt yol genelde tek bir kapalı konturdur; uç noktaları birleşenleri birleştir
    groups: list[list[_Subpath]] = []
    for sp in subpaths:
        groups.append([sp])
    return groups


def _make_breve(cx: int, bottom_y: int, width: int, height: int, *, fill0: int, fill1: int) -> _Subpath:
    """Üstte yay (breve) şekli üretir (ğ / Ğ için). SWF'te y aşağı artar (yukarı negatiftir)."""
    hw = max(width // 2, 400)
    thick = max(height // 3, 250)
    top_y = bottom_y - height
    # Dış yay (soldan sağa çukur), iç yay (sağdan sola)
    x_l = cx - hw
    x_r = cx + hw
    mid_outer_y = bottom_y
    mid_inner_y = bottom_y - thick
    # Sağda ve solda uç noktalar
    edges: list[_Edge] = [
        ("Q", cx, mid_outer_y + height // 2, x_r, top_y + thick // 2),
        ("L", x_r - thick // 2, top_y),
        ("Q", cx, mid_inner_y + height // 3, x_l + thick // 2, top_y),
        ("L", x_l, top_y + thick // 2),
    ]
    return _Subpath(fill0, fill1, x_l, top_y + thick // 2, edges)


def _make_cedilla(cx: int, base_y: int, width: int, height: int, *, fill0: int, fill1: int) -> _Subpath:
    """Taban çizgisinin altında çengel (cedilla) şekli üretir (ş / Ş yedeği)."""
    hw = max(width // 3, 400)
    thick = max(height // 4, 240)
    bot_y = base_y + height
    mid_y = base_y + height // 2
    edges: list[_Edge] = [
        ("L", cx + thick // 2, mid_y),
        ("Q", cx + hw, mid_y, cx + hw, bot_y - thick // 2),
        ("Q", cx + hw, bot_y + thick // 2, cx - hw // 2, bot_y + thick // 2),
        ("L", cx - hw // 2, bot_y - thick // 2),
        ("Q", cx + hw - thick, bot_y - thick // 2, cx + hw - thick, mid_y + thick // 2),
        ("L", cx - thick // 2, mid_y + thick // 2),
        ("L", cx - thick // 2, base_y),
    ]
    return _Subpath(fill0, fill1, cx - thick // 2, base_y, edges)


def _derive_turkish_glyphs(
    glyph_by_code: dict[int, tuple[bytes, int, tuple[int, int, int, int], int]],
) -> dict[int, tuple[bytes, int, tuple[int, int, int, int], int]]:
    """Mevcut Latin gliflerinden eksik `ı İ ş Ş ğ Ğ` gliflerini türetir.

    Girdi ve çıktı: `code -> (shape_bytes, advance, bounds_rect, base_code_for_align_zone)`.
    """
    derived: dict[int, tuple[bytes, int, tuple[int, int, int, int], int]] = {}
    if not all(ord(c) in glyph_by_code for c in "iIsSgG"):
        return derived

    # 1. i'nin noktası ve gövdesi
    i_shape, i_adv, _i_box, _ = glyph_by_code[ord("i")]
    i_subs = _decode_shape(i_shape)
    dot_subs: list[_Subpath] = []
    stem_subs: list[_Subpath] = []
    if len(i_subs) >= 2:
        # En yukarıdaki (ymin en küçük, ymax en küçük) kontur noktadır
        by_top = sorted(range(len(i_subs)), key=lambda idx: i_subs[idx].bbox()[3])
        dot_idx = by_top[0]
        dot_subs = [i_subs[dot_idx]]
        stem_subs = [sp for idx, sp in enumerate(i_subs) if idx != dot_idx]
    else:
        stem_subs = list(i_subs)

    # Nokta bulunamadıysa '.' glifinden al
    if not dot_subs and ord(".") in glyph_by_code:
        dot_subs = _decode_shape(glyph_by_code[ord(".")][0])

    # Doldurma stili referansı
    ref_f0 = stem_subs[0].fill0 if stem_subs else 1
    ref_f1 = stem_subs[0].fill1 if stem_subs else 0

    # ı (U+0131): noktasız i
    if 0x0131 not in glyph_by_code and stem_subs:
        s_bytes = _encode_shape(stem_subs)
        derived[0x0131] = (s_bytes, i_adv, _shapes_bbox(stem_subs), ord("i"))

    # İ (U+0130): I + nokta
    if 0x0130 not in glyph_by_code:
        cap_i_shape, cap_i_adv, _cap_i_box, _ = glyph_by_code[ord("I")]
        cap_i_subs = _decode_shape(cap_i_shape)
        if cap_i_subs and dot_subs:
            ix0, ix1, iy0, iy1 = _shapes_bbox(cap_i_subs)
            dx0, dx1, _dy0, dy1 = _shapes_bbox(dot_subs)
            gap = max((iy1 - iy0) // 10, 800)
            shift_x = ((ix0 + ix1) // 2) - ((dx0 + dx1) // 2)
            shift_y = (iy0 - gap) - dy1
            new_subs = cap_i_subs + [sp.translate(shift_x, shift_y) for sp in dot_subs]
            derived[0x0130] = (_encode_shape(new_subs), cap_i_adv, _shapes_bbox(new_subs), ord("I"))

    # Çengel (cedilla) kaynağı: ç içinde ayrı alt kontur varsa al, yoksa üret
    cedilla_subs: list[_Subpath] = []
    if ord("ç") in glyph_by_code:
        c_subs = _decode_shape(glyph_by_code[ord("ç")][0])
        if len(c_subs) >= 2:
            # En aşağıda (ymax en büyük) olan kontur çengeldir
            bot_idx = max(range(len(c_subs)), key=lambda idx: c_subs[idx].bbox()[3])
            if c_subs[bot_idx].bbox()[3] > 200:
                cedilla_subs = [c_subs[bot_idx]]

    # ş (U+015F) ve Ş (U+015E)
    for target_code, base_ch in ((0x015F, "s"), (0x015E, "S")):
        if target_code in glyph_by_code:
            continue
        b_shape, b_adv, _b_box, _ = glyph_by_code[ord(base_ch)]
        b_subs = _decode_shape(b_shape)
        if not b_subs:
            continue
        bx0, bx1, by0, by1 = _shapes_bbox(b_subs)
        bw = max(bx1 - bx0, 2000)
        bh = max(by1 - by0, 4000)
        if cedilla_subs:
            cx0, cx1, cy0, _cy1 = _shapes_bbox(cedilla_subs)
            shift_x = ((bx0 + bx1) // 2) - ((cx0 + cx1) // 2)
            shift_y = by1 - cy0 - max(bh // 25, 100)
            hook = [sp.translate(shift_x, shift_y) for sp in cedilla_subs]
        else:
            hook = [_make_cedilla((bx0 + bx1) // 2, by1 - 100, bw // 2, bh // 4, fill0=ref_f0, fill1=ref_f1)]
        new_subs = b_subs + hook
        derived[target_code] = (_encode_shape(new_subs), b_adv, _shapes_bbox(new_subs), ord(base_ch))

    # ğ (U+011F) ve Ğ (U+011E)
    for target_code, base_ch in ((0x011F, "g"), (0x011E, "G")):
        if target_code in glyph_by_code:
            continue
        b_shape, b_adv, _b_box, _ = glyph_by_code[ord(base_ch)]
        b_subs = _decode_shape(b_shape)
        if not b_subs:
            continue
        bx0, bx1, by0, by1 = _shapes_bbox(b_subs)
        bw = max(bx1 - bx0, 2400)
        bh = max(by1 - by0, 4000)
        gap = max(bh // 10, 700)
        breve = _make_breve(
            (bx0 + bx1) // 2,
            by0 - gap,
            int(bw * 0.55),
            max(bh // 5, 1200),
            fill0=ref_f0,
            fill1=ref_f1,
        )
        new_subs = [*b_subs, breve]
        derived[target_code] = (_encode_shape(new_subs), b_adv, _shapes_bbox(new_subs), ord(base_ch))

    return derived


# ---------------------------------------------------------------------------
# DefineFont3 (Tag 75) ve DefineFontAlignZones (Tag 73) yamama
# ---------------------------------------------------------------------------


def _patch_define_font3(tag: bytes) -> tuple[bytes, int, list[tuple[int, int]], str, str]:
    """Tek bir DefineFont3 etiketini yamar.

    Dönüş: `(yeni_tag, font_id, [(yeni_indeks, kaynak_indeks), ...], font_adi, eklenen_harfler)`.
    """
    fid = struct.unpack_from("<H", tag, 0)[0]
    flags = tag[2]
    lang = tag[3]
    nlen = tag[4]
    fname_raw = tag[5 : 5 + nlen]
    fname = fname_raw.decode("utf-8", errors="replace").rstrip("\x00")
    p = 5 + nlen
    num_glyphs = struct.unpack_from("<H", tag, p)[0]
    p += 2

    if num_glyphs == 0:
        return tag, fid, [], fname, ""

    has_layout = bool(flags & 0x80)
    wide_offsets = bool(flags & 0x08)
    wide_codes = bool(flags & 0x04)

    off_fmt = "<I" if wide_offsets else "<H"
    off_size = 4 if wide_offsets else 2
    offsets = [struct.unpack_from(off_fmt, tag, p + i * off_size)[0] for i in range(num_glyphs)]
    code_table_off = struct.unpack_from(off_fmt, tag, p + num_glyphs * off_size)[0]

    shapes: list[bytes] = []
    for i in range(num_glyphs):
        start = p + offsets[i]
        end = p + (offsets[i + 1] if i + 1 < num_glyphs else code_table_off)
        shapes.append(tag[start:end])

    ct_start = p + code_table_off
    if wide_codes:
        codes = list(struct.unpack_from(f"<{num_glyphs}H", tag, ct_start))
        after_ct = ct_start + num_glyphs * 2
    else:
        codes = list(tag[ct_start : ct_start + num_glyphs])
        after_ct = ct_start + num_glyphs

    # Zaten tüm hedef Türkçe harfler varsa veya Latin-1 temel harfleri yoksa (rün/sembol fontu) dokunma
    code_set = set(codes)
    if all(c in code_set for c in NEEDED_CODES):
        return tag, fid, [], fname, ""
    if not all(ord(c) in code_set for c in "iIsSgGçöü"):
        return tag, fid, [], fname, ""

    ascent = descent = leading = 0
    advances: list[int] = [0] * num_glyphs
    bounds: list[tuple[int, int, int, int]] = [(0, 0, 0, 0)] * num_glyphs
    kerning_tail = b""

    if has_layout:
        ascent, descent, leading = struct.unpack_from("<hhh", tag, after_ct)
        pos = after_ct + 6
        advances = list(struct.unpack_from(f"<{num_glyphs}h", tag, pos))
        pos += num_glyphs * 2
        br = _BitReader(tag, pos)
        bounds = [_read_rect(br) for _ in range(num_glyphs)]
        kerning_tail = tag[br.byte_pos :]
    else:
        kerning_tail = tag[after_ct:]

    code_to_orig_idx = {c: i for i, c in enumerate(codes)}
    glyph_by_code = {c: (shapes[i], advances[i], bounds[i], c) for i, c in enumerate(codes)}
    derived = _derive_turkish_glyphs(glyph_by_code)
    if not derived:
        return tag, fid, [], fname, ""

    # Birleştirip Unicode sırasına göre sırala (Scaleform ikili araması için!)
    combined: list[tuple[int, bytes, int, tuple[int, int, int, int], int]] = []
    for i, c in enumerate(codes):
        combined.append((c, shapes[i], advances[i], bounds[i], i))
    for new_c, (new_shape, new_adv, new_box, base_c) in derived.items():
        base_orig_idx = code_to_orig_idx[base_c]
        combined.append((new_c, new_shape, new_adv, new_box, base_orig_idx))
    combined.sort(key=lambda item: item[0])

    new_num = len(combined)
    new_shapes = [item[1] for item in combined]
    new_codes = [item[0] for item in combined]
    new_advances = [item[2] for item in combined]
    new_bounds = [item[3] for item in combined]
    index_map = [(new_idx, item[4]) for new_idx, item in enumerate(combined)]

    # Offset tablosu 16-bit'e sığıyor mu kontrol et
    table_bytes_16 = (new_num + 1) * 2
    total_shapes_bytes = sum(len(s) for s in new_shapes)
    use_wide_offsets = wide_offsets or (table_bytes_16 + total_shapes_bytes > 0xFFFF)
    new_flags = flags | 0x04  # WideCodes=1 (UTF-16 kod noktaları için zorunlu)
    if use_wide_offsets:
        new_flags |= 0x08

    off_fmt_out = "<I" if use_wide_offsets else "<H"
    off_size_out = 4 if use_wide_offsets else 2
    cur_off = (new_num + 1) * off_size_out
    new_offsets: list[int] = []
    for s in new_shapes:
        new_offsets.append(cur_off)
        cur_off += len(s)
    new_code_table_off = cur_off

    out = bytearray()
    out += struct.pack("<HBBB", fid, new_flags, lang, nlen)
    out += fname_raw
    out += struct.pack("<H", new_num)
    for o in new_offsets:
        out += struct.pack(off_fmt_out, o)
    out += struct.pack(off_fmt_out, new_code_table_off)
    for s in new_shapes:
        out += s
    out += struct.pack(f"<{new_num}H", *new_codes)
    if has_layout:
        out += struct.pack("<hhh", ascent, descent, leading)
        out += struct.pack(f"<{new_num}h", *new_advances)
        bw = _BitWriter()
        for rect in new_bounds:
            _write_rect(bw, rect)
        out += bw.to_bytes()
    out += kerning_tail

    added_str = "".join(chr(c) for c in sorted(derived.keys()))
    return bytes(out), fid, index_map, fname, added_str


def _patch_align_zones(tag: bytes, orig_num_glyphs: int, index_map: list[tuple[int, int]]) -> bytes:
    """DefineFontAlignZones (Tag 73) kaydını yeni glif sırasına göre günceller."""
    if len(tag) < 3 or orig_num_glyphs <= 0:
        return tag
    # Her ZONERECORD: NumZoneData(1)=2, ZoneData[2](8), ZoneMask(1) -> genelde 10 bayt
    payload = tag[3:]
    if len(payload) % orig_num_glyphs != 0:
        return tag
    rec_size = len(payload) // orig_num_glyphs
    records = [payload[i * rec_size : (i + 1) * rec_size] for i in range(orig_num_glyphs)]
    out = bytearray(tag[:3])
    for _new_idx, orig_idx in index_map:
        out += records[orig_idx]
    return bytes(out)


def _encode_swf_tag(tag_type: int, payload: bytes) -> bytes:
    if len(payload) < 0x3F:
        return struct.pack("<H", (tag_type << 6) | len(payload)) + payload
    return struct.pack("<HI", (tag_type << 6) | 0x3F, len(payload)) + payload


def patch_swf_fonts(swf_data: bytes) -> tuple[bytes, tuple[str, ...]]:
    """SWF içindeki tüm uygun DefineFont3 fontlarına eksik Türkçe harfleri (`ğ Ğ ı İ ş Ş`) ekler.

    Dönüş: `(yamalanmış_swf_baytları, bilgi_notları)`.
    """
    if len(swf_data) < 8 or swf_data[:3] not in (b"CWS", b"FWS"):
        return swf_data, ()
    sig = swf_data[:3]
    ver = swf_data[3]
    body = zlib.decompress(swf_data[8:]) if sig == b"CWS" else swf_data[8:]

    nbits = body[0] >> 3
    header_end = (5 + 4 * nbits + 7) // 8 + 4
    prefix = body[:header_end]

    # Önce tüm etiketleri ayır
    tags: list[tuple[int, bytes]] = []
    pos = header_end
    while pos + 2 <= len(body):
        tc = struct.unpack_from("<H", body, pos)[0]
        pos += 2
        tt = tc >> 6
        tl = tc & 0x3F
        if tl == 0x3F:
            tl = struct.unpack_from("<I", body, pos)[0]
            pos += 4
        payload = body[pos : pos + tl]
        pos += tl
        tags.append((tt, payload))
        if tt == 0:
            break

    # DefineFont3 etiketlerini yama ve her font_id için index_map + orig_count sakla
    font_maps: dict[int, tuple[int, list[tuple[int, int]]]] = {}
    notes: list[str] = []
    patched_any = False

    for i, (tt, payload) in enumerate(tags):
        if tt == 75:
            fid = struct.unpack_from("<H", payload, 0)[0]
            nlen = payload[4]
            orig_ng = struct.unpack_from("<H", payload, 5 + nlen)[0]
            new_payload, _fid, index_map, fname, added = _patch_define_font3(payload)
            if added:
                tags[i] = (tt, new_payload)
                font_maps[fid] = (orig_ng, index_map)
                notes.append(f"{fname} (fonts_en.swf): {added}")
                patched_any = True

    if not patched_any:
        return swf_data, ()

    # DefineFontAlignZones (Tag 73) kayıtlarını yeni glif indekslerine uyarla
    for i, (tt, payload) in enumerate(tags):
        if tt == 73 and len(payload) >= 3:
            fid = struct.unpack_from("<H", payload, 0)[0]
            if fid in font_maps:
                orig_ng, index_map = font_maps[fid]
                tags[i] = (tt, _patch_align_zones(payload, orig_ng, index_map))

    new_body = prefix + b"".join(_encode_swf_tag(tt, pl) for tt, pl in tags)
    total_uncomp_len = 8 + len(new_body)
    header_out = sig + bytes([ver]) + struct.pack("<I", total_uncomp_len)
    if sig == b"CWS":
        return header_out + zlib.compress(new_body, level=6), tuple(notes)
    return header_out + new_body, tuple(notes)


def read_swf_font_codes(swf_data: bytes) -> dict[str, set[int]]:
    """Doğrulama/test için SWF içindeki her DefineFont3 fontunun kod kümesini döndürür."""
    if len(swf_data) < 8 or swf_data[:3] not in (b"CWS", b"FWS"):
        return {}
    body = zlib.decompress(swf_data[8:]) if swf_data[:3] == b"CWS" else swf_data[8:]
    nbits = body[0] >> 3
    pos = (5 + 4 * nbits + 7) // 8 + 4
    result: dict[str, set[int]] = {}
    while pos + 2 <= len(body):
        tc = struct.unpack_from("<H", body, pos)[0]
        pos += 2
        tt = tc >> 6
        tl = tc & 0x3F
        if tl == 0x3F:
            tl = struct.unpack_from("<I", body, pos)[0]
            pos += 4
        tag = body[pos : pos + tl]
        pos += tl
        if tt == 0:
            break
        if tt == 75:
            fid = struct.unpack_from("<H", tag, 0)[0]
            flags = tag[2]
            nlen = tag[4]
            fname = tag[5 : 5 + nlen].decode("utf-8", errors="replace").rstrip("\x00")
            p = 5 + nlen
            ng = struct.unpack_from("<H", tag, p)[0]
            p += 2
            if ng == 0:
                continue
            wo = bool(flags & 0x08)
            wc = bool(flags & 0x04)
            ct_off = struct.unpack_from("<I" if wo else "<H", tag, p + ng * (4 if wo else 2))[0]
            ct_start = p + ct_off
            codes = struct.unpack_from(f"<{ng}H", tag, ct_start) if wc else list(tag[ct_start : ct_start + ng])
            key = f"{fname}#{fid}" if fname in result else fname
            result[key] = set(codes)
    return result


def patch_fontconfig(data: bytes) -> bytes:
    """`interface/fontconfig.txt` içindeki `validNameChars` satırına eksik Türkçe harfleri ekler."""
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines(keepends=True)
    changed = False
    out: list[str] = []
    for line in lines:
        new_line = line
        if line.startswith("validNameChars "):
            end_quote = line.rfind('"')
            if end_quote > 15:
                existing = line[:end_quote]
                missing = "".join(ch for ch in TARGET_LETTERS if ch not in existing)
                if missing:
                    new_line = existing + missing + line[end_quote:]
                    changed = True
        out.append(new_line)
    return "".join(out).encode("utf-8") if changed else data
