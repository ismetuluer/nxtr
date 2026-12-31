"""Persona 4 Golden Atlus FNT0 (`font0.fnt`) yazı tipi okuyucu ve Türkçe harf yamacısı.

Yapı (`init.bin > system/font/font0.fnt`):
- 32 bayt ana başlık: `hdr_size(u32=32)`, `file_size(u32)`, `bpp_flags(u16)`, `u1(u16)`,
  `u2(u16)`, `glyph_count(u16=3709)`, `glyph_w(u16=64)`, `glyph_h(u16=64)`, `u3(u32)`, `u4(u32)`.
- 64 bayt 4bpp gri-ton RGBA paleti (`0x20..0x60`).
- Genişlik/kesim tablosu (`0x60`): `u32 table_size`, ardından `glyph_count` × `(u8 left, u8 right)`.
- Ayrılmış sıfır blok, ardından sıkıştırma başlığı (`0x5758`, 32 bayt):
  `chdr_sz(32)`, `dict_sz`, `data_sz`, `total_bits`, `glyph_bytes(2048)`, `pos_cnt(3710)`,
  `pos_sz`, `uncomp_sz`.
- Huffman sözlüğü (`dict_sz / 6` adet `(u16 id, u16 left, u16 right)` düğümü; `left == 0` yaprak).
- Bit ofset tablosu (`pos_cnt × u32`).
- Sıkıştırılmış bit akışı (`data_sz` bayt, 4 bayt hizalı).

Eksik 6 Türkçe harf (`ı İ ş Ş ğ Ğ`), yazı tipinin kendi `i I s S ç Ç g G` gliflerinden türetilir
(`docs/rehber/font.md` ilkelerine uygun) ve kullanılmayan `0x9C` yuvalarına yazılır:
`ı=3697`, `İ=3698`, `ş=3699`, `Ş=3704`, `ğ=3702`, `Ğ=3703`.
"""

from __future__ import annotations

import struct

from nxceviri.core.formats.base import FormatError

from . import encoding

FONT_MEMBER_PATH = "init.bin/system/font/font0.fnt"
_MAIN_HDR = struct.Struct("<IIHHHHHHII")
_COMP_HDR = struct.Struct("<IIIIIIII")
_NODE = struct.Struct("<HHH")

# Kaynak glif indeksleri (ASCII: ord(c) - 0x20; 0x9C Latin: (0x9C - 0x80) * 128 + (b2 - 0x80))
_IDX_I_LOWER = ord("i") - 0x20
_IDX_I_UPPER = ord("I") - 0x20
_IDX_S_LOWER = ord("s") - 0x20
_IDX_S_UPPER = ord("S") - 0x20
_IDX_G_LOWER = ord("g") - 0x20
_IDX_G_UPPER = ord("G") - 0x20
_IDX_C_CED_LOWER = (0x9C - 0x80) * 128 + (0xE1 - 0x80)  # ç = 3681
_IDX_C_CED_UPPER = (0x9C - 0x80) * 128 + (0xC2 - 0x80)  # Ç = 3650


def _find_comp_header(fnt: bytes, wt_end: int) -> int:
    """Genişlik tablosundan sonraki sıfır bloğunu geçerek 32B sıkıştırma başlığını bulur."""
    n = len(fnt)
    pos = wt_end
    while pos < n and fnt[pos] == 0:
        pos += 1
    if pos + 32 > n:
        raise FormatError("font0.fnt sıkıştırma başlığı bulunamadı.")
    chdr_sz = struct.unpack_from("<I", fnt, pos)[0]
    if chdr_sz != 32:
        raise FormatError(f"font0.fnt sıkıştırma başlığı geçersiz (boyut={chdr_sz}).")
    return pos


def _build_encode_table(nodes: list[tuple[int, int, int]]) -> dict[int, tuple[int, int]]:
    """Huffman ağacından `bayt_değeri -> (bit_maskesi_lsb, bit_uzunluğu)` tablosu kurar."""
    root = nodes[0][0]
    table: dict[int, tuple[int, int]] = {}

    def walk(node_id: int, code: int, length: int) -> None:
        _nid, left, right = nodes[node_id]
        if left == 0:
            table[right] = (code, length)
            return
        walk(left, code, length + 1)
        walk(right, code | (1 << length), length + 1)

    walk(root, 0, 0)
    return table


def _nearest_leaf_byte(val: int, available: set[int]) -> int:
    """Huffman ağacında bulunmayan nadir 4bpp piksel çiftini en yakın geçerli yaprağa yuvarlar."""
    if val in available:
        return val
    lo, hi = val & 0x0F, (val >> 4) & 0x0F
    best = val
    best_dist = 1000
    for cand in available:
        clo, chi = cand & 0x0F, (cand >> 4) & 0x0F
        d = abs(lo - clo) + abs(hi - chi)
        if d < best_dist:
            best_dist = d
            best = cand
    return best


def _decode_glyph_4bpp(
    bitstream: bytes,
    positions: tuple[int, ...],
    nodes: list[tuple[int, int, int]],
    idx: int,
    glyph_bytes: int,
) -> bytes:
    root = nodes[0][0]
    bit_pos = positions[idx]
    bit_end = positions[idx + 1]
    out = bytearray()
    node = root
    while bit_pos < bit_end and len(out) < glyph_bytes:
        b = bitstream[bit_pos >> 3]
        bit = (b >> (bit_pos & 7)) & 1
        bit_pos += 1
        _, left, right = nodes[node]
        nxt = right if bit else left
        _, nl, nr = nodes[nxt]
        if nl == 0:
            out.append(nr)
            node = root
        else:
            node = nxt
    if len(out) < glyph_bytes:
        out.extend(b"\x00" * (glyph_bytes - len(out)))
    return bytes(out)


def _unpack_grid(raw: bytes, w: int, h: int) -> list[list[int]]:
    grid = [[0] * w for _ in range(h)]
    row_bytes = w // 2
    for y in range(h):
        base = y * row_bytes
        row = grid[y]
        for x in range(0, w, 2):
            b = raw[base + (x >> 1)]
            row[x] = b & 0x0F
            row[x + 1] = (b >> 4) & 0x0F
    return grid


def _pack_grid(grid: list[list[int]], w: int, h: int) -> bytes:
    out = bytearray((w * h) // 2)
    row_bytes = w // 2
    for y in range(h):
        base = y * row_bytes
        row = grid[y]
        for x in range(0, w, 2):
            out[base + (x >> 1)] = (row[x] & 0x0F) | ((row[x + 1] & 0x0F) << 4)
    return bytes(out)


def _bbox(grid: list[list[int]], threshold: int = 2) -> tuple[int, int, int, int] | None:
    """Glifin (x0, y0, x1, y1) kapsayan kutusunu (dahil) döndürür."""
    h = len(grid)
    w = len(grid[0]) if h else 0
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        row = grid[y]
        for x in range(w):
            if row[x] >= threshold:
                x0 = min(x0, x)
                x1 = max(x1, x)
                y0 = min(y0, y)
                y1 = max(y1, y)
    if x1 < 0:
        return None
    return x0, y0, x1, y1


def _copy_grid(grid: list[list[int]]) -> list[list[int]]:
    return [row[:] for row in grid]


def _blend_region(
    dst: list[list[int]],
    src: list[list[int]],
    box: tuple[int, int, int, int],
    *,
    dy: int,
    dx: int,
) -> None:
    sx0, sy0, sx1, sy1 = box
    h = len(dst)
    w = len(dst[0])
    for sy in range(sy0, sy1 + 1):
        ty = sy + dy
        if not (0 <= ty < h):
            continue
        srow = src[sy]
        drow = dst[ty]
        for sx in range(sx0, sx1 + 1):
            tx = sx + dx
            if 0 <= tx < w and srow[sx] > drow[tx]:
                drow[tx] = srow[sx]


def _split_dot_from_i(i_grid: list[list[int]]) -> tuple[list[list[int]], tuple[int, int, int, int] | None]:
    """`i` glifinin üst noktasını ayırır: (noktasız `ı`, nokta kutusu)."""
    h = len(i_grid)
    w = len(i_grid[0])
    bb = _bbox(i_grid)
    if bb is None:
        return _copy_grid(i_grid), None
    _x0, y0, _x1, y1 = bb
    # Yukarıdan aşağıya ilk boş satır (nokta ile gövde arasındaki boşluk)
    split_y = -1
    seen_ink = False
    for y in range(y0, y1 + 1):
        has_ink = any(px >= 3 for px in i_grid[y])
        if has_ink:
            seen_ink = True
        elif seen_ink:
            split_y = y
            break
    if split_y == -1:
        split_y = y0 + max(1, (y1 - y0) // 4)

    dotless = _copy_grid(i_grid)
    dot_x0, dot_y0, dot_x1, dot_y1 = w, h, -1, -1
    for y in range(y0, split_y):
        for x in range(w):
            if dotless[y][x] >= 2:
                dot_x0 = min(dot_x0, x)
                dot_x1 = max(dot_x1, x)
                dot_y0 = min(dot_y0, y)
                dot_y1 = max(dot_y1, y)
            dotless[y][x] = 0
    dot_box = (dot_x0, dot_y0, dot_x1, dot_y1) if dot_x1 >= 0 else None
    return dotless, dot_box


def _extract_cedilla_box(c_ced: list[list[int]], ref_y1: int) -> tuple[int, int, int, int] | None:
    """`ç`/`Ç` glifinin taban çizgisi altındaki çengel kutusunu döndürür."""
    h = len(c_ced)
    w = len(c_ced[0])
    y_start = max(0, ref_y1 - 1)
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(y_start, h):
        for x in range(w):
            if c_ced[y][x] >= 2:
                x0 = min(x0, x)
                x1 = max(x1, x)
                y0 = min(y0, y)
                y1 = max(y1, y)
    return (x0, y0, x1, y1) if x1 >= 0 else None


def _draw_breve(dst: list[list[int]], cx: float, bottom_y: int, half_w: float, height: float) -> None:
    """Yumuşak (anti-aliased) 4bpp kavis (˘) çizer."""
    h = len(dst)
    w = len(dst[0])
    thickness = max(1.6, height * 0.34)
    y_min = max(0, int(bottom_y - height - 2))
    y_max = min(h - 1, int(bottom_y + 2))
    x_min = max(0, int(cx - half_w - 2))
    x_max = min(w - 1, int(cx + half_w + 2))
    for y in range(y_min, y_max + 1):
        for x in range(x_min, x_max + 1):
            nx = (x - cx) / max(1.0, half_w)
            if abs(nx) > 1.15:
                continue
            # Parabolik yay: ortada en altta (bottom_y), uçlarda yukarıda (bottom_y - height)
            curve_y = bottom_y - height * (nx * nx)
            dist = abs(y - curve_y)
            if abs(nx) > 1.0:
                dist += (abs(nx) - 1.0) * half_w
            if dist < thickness:
                alpha = max(0.0, min(1.0, (thickness - dist) / (thickness * 0.65)))
                val = round(alpha * 15)
                dst[y][x] = max(dst[y][x], val)


def _synthesize_turkish_glyphs(
    grids: dict[int, list[list[int]]],
    widths: list[tuple[int, int]],
    w: int,
    h: int,
) -> dict[int, tuple[list[list[int]], tuple[int, int]]]:
    """`i I s S ç Ç g G` gliflerinden 6 Türkçe glifi (`ı İ ş Ş ğ Ğ`) üretir."""
    out: dict[int, tuple[list[list[int]], tuple[int, int]]] = {}

    # 1. ı ve İ
    dotless_i, dot_box = _split_dot_from_i(grids[_IDX_I_LOWER])
    out[encoding.TURKISH_GLYPH_SLOTS["ı"]] = (dotless_i, widths[_IDX_I_LOWER])

    cap_i = _copy_grid(grids[_IDX_I_UPPER])
    cap_i_bb = _bbox(cap_i)
    if cap_i_bb is not None and dot_box is not None:
        ix0, iy0, ix1, _iy1 = cap_i_bb
        dx0, dy0, dx1, dy1 = dot_box
        dot_h = dy1 - dy0 + 1
        target_y0 = max(0, iy0 - dot_h - 2)
        cx_src = (dx0 + dx1) // 2
        cx_dst = (ix0 + ix1) // 2
        _blend_region(cap_i, grids[_IDX_I_LOWER], dot_box, dy=target_y0 - dy0, dx=cx_dst - cx_src)
    out[encoding.TURKISH_GLYPH_SLOTS["İ"]] = (cap_i, widths[_IDX_I_UPPER])

    # 2. ş ve Ş (ç ve Ç çengeli)
    s_lo = _copy_grid(grids[_IDX_S_LOWER])
    s_lo_bb = _bbox(s_lo)
    if s_lo_bb is not None:
        sx0, _sy0, sx1, sy1 = s_lo_bb
        ced_box = _extract_cedilla_box(grids[_IDX_C_CED_LOWER], sy1)
        if ced_box is not None:
            cx0, _cy0, cx1, _cy1 = ced_box
            _blend_region(
                s_lo,
                grids[_IDX_C_CED_LOWER],
                ced_box,
                dy=0,
                dx=((sx0 + sx1) // 2) - ((cx0 + cx1) // 2),
            )
    out[encoding.TURKISH_GLYPH_SLOTS["ş"]] = (s_lo, widths[_IDX_S_LOWER])

    s_hi = _copy_grid(grids[_IDX_S_UPPER])
    s_hi_bb = _bbox(s_hi)
    if s_hi_bb is not None:
        sx0, _sy0, sx1, sy1 = s_hi_bb
        ced_box = _extract_cedilla_box(grids[_IDX_C_CED_UPPER], sy1)
        if ced_box is None:
            ced_box = _extract_cedilla_box(grids[_IDX_C_CED_LOWER], sy1)
            ced_src = grids[_IDX_C_CED_LOWER]
        else:
            ced_src = grids[_IDX_C_CED_UPPER]
        if ced_box is not None:
            cx0, _cy0, cx1, _cy1 = ced_box
            _blend_region(
                s_hi,
                ced_src,
                ced_box,
                dy=0,
                dx=((sx0 + sx1) // 2) - ((cx0 + cx1) // 2),
            )
    out[encoding.TURKISH_GLYPH_SLOTS["Ş"]] = (s_hi, widths[_IDX_S_UPPER])

    # 3. ğ ve Ğ (üstte kavis)
    g_lo = _copy_grid(grids[_IDX_G_LOWER])
    g_lo_bb = _bbox(g_lo)
    if g_lo_bb is not None:
        gx0, gy0, gx1, _gy1 = g_lo_bb
        _draw_breve(g_lo, (gx0 + gx1) / 2.0, max(4, gy0 - 3), max(5.0, (gx1 - gx0) * 0.30), max(4.0, h * 0.08))
    out[encoding.TURKISH_GLYPH_SLOTS["ğ"]] = (g_lo, widths[_IDX_G_LOWER])

    g_hi = _copy_grid(grids[_IDX_G_UPPER])
    g_hi_bb = _bbox(g_hi)
    if g_hi_bb is not None:
        gx0, gy0, gx1, _gy1 = g_hi_bb
        _draw_breve(g_hi, (gx0 + gx1) / 2.0, max(4, gy0 - 2), max(6.0, (gx1 - gx0) * 0.28), max(4.0, h * 0.075))
    out[encoding.TURKISH_GLYPH_SLOTS["Ğ"]] = (g_hi, widths[_IDX_G_UPPER])

    return out


def _append_bits_from_bytes(
    dst_bits: bytearray,
    bit_len: int,
    src: bytes,
    src_start: int,
    src_end: int,
) -> int:
    """`src` bit akışının `[src_start, src_end)` aralığını `dst_bits`'in `bit_len` konumuna ekler."""
    count = src_end - src_start
    if count <= 0:
        return bit_len
    # Hedef byte dizisini yeterli boyuta büyüt
    new_len = bit_len + count
    needed_bytes = (new_len + 7) >> 3
    if len(dst_bits) < needed_bytes:
        dst_bits.extend(b"\x00" * (needed_bytes - len(dst_bits)))

    # Hızlı yol: hem kaynak hem hedef bayt hizalıysa doğrudan kopyala
    if (bit_len & 7) == 0 and (src_start & 7) == 0:
        full_bytes = count >> 3
        s_byte = src_start >> 3
        d_byte = bit_len >> 3
        if full_bytes:
            dst_bits[d_byte : d_byte + full_bytes] = src[s_byte : s_byte + full_bytes]
        rem = count & 7
        if rem:
            mask = (1 << rem) - 1
            dst_bits[d_byte + full_bytes] |= src[s_byte + full_bytes] & mask
        return new_len

    # Genel yol: bayt parçalarıyla kaydırarak kopyala (Python bit döngüsünden ~8× hızlı)
    s_pos = src_start
    d_pos = bit_len
    while s_pos < src_end:
        s_byte_idx = s_pos >> 3
        s_bit = s_pos & 7
        d_byte_idx = d_pos >> 3
        d_bit = d_pos & 7
        take = min(src_end - s_pos, 8 - s_bit, 8 - d_bit)
        chunk = (src[s_byte_idx] >> s_bit) & ((1 << take) - 1)
        dst_bits[d_byte_idx] |= chunk << d_bit
        s_pos += take
        d_pos += take
    return new_len


def _encode_glyph_bits(
    dst_bits: bytearray,
    bit_len: int,
    raw: bytes,
    enc_table: dict[int, tuple[int, int]],
    avail: set[int],
) -> int:
    """Bir glifin 2048 ham baytını Huffman koduyla `dst_bits`'e ekler."""
    # En kötü durumda bayt başına 16 bit
    for b in raw:
        mapped = b if b in avail else _nearest_leaf_byte(b, avail)
        code, length = enc_table[mapped]
        needed_bytes = (bit_len + length + 7) >> 3
        if len(dst_bits) < needed_bytes:
            dst_bits.extend(b"\x00" * (needed_bytes - len(dst_bits)))
        rem_bits = length
        c = code
        while rem_bits > 0:
            d_byte = bit_len >> 3
            d_bit = bit_len & 7
            take = min(rem_bits, 8 - d_bit)
            dst_bits[d_byte] |= (c & ((1 << take) - 1)) << d_bit
            c >>= take
            bit_len += take
            rem_bits -= take
    return bit_len


def patch_font0(fnt: bytes) -> bytes:
    """`font0.fnt` içine eksik 6 Türkçe harfi (`ı İ ş Ş ğ Ğ`) ekler ve sonucu yeniden okuyup doğrular."""
    if len(fnt) < 128:
        raise FormatError("font0.fnt dosyası çok kısa.")
    hdr_sz, old_file_sz, bpp_u, u1, u2, glyph_cnt, gw, gh, u3, u4 = _MAIN_HDR.unpack_from(fnt, 0)
    if hdr_sz != 32 or glyph_cnt <= max(encoding.TURKISH_GLYPH_SLOTS.values()):
        raise FormatError(f"font0.fnt başlığı beklenenden farklı (glif={glyph_cnt}).")

    wt_off = hdr_sz + 64
    wt_sz = struct.unpack_from("<I", fnt, wt_off)[0]
    wt_end = wt_off + 4 + glyph_cnt * 2
    widths = [(fnt[wt_off + 4 + i * 2], fnt[wt_off + 4 + i * 2 + 1]) for i in range(glyph_cnt)]

    comp_off = _find_comp_header(fnt, max(wt_end, wt_off + wt_sz))
    chdr_sz, dict_sz, data_sz, _old_bits, glyph_bytes, pos_cnt, pos_sz, uncomp_sz = _COMP_HDR.unpack_from(fnt, comp_off)
    if pos_cnt != glyph_cnt + 1 or glyph_bytes != (gw * gh) // 2:
        raise FormatError("font0.fnt sıkıştırma başlığı tutarsız.")

    dict_off = comp_off + chdr_sz
    pos_off = dict_off + dict_sz
    data_off = pos_off + pos_sz
    nodes = [_NODE.unpack_from(fnt, dict_off + i * 6) for i in range(dict_sz // 6)]
    positions = struct.unpack_from(f"<{pos_cnt}I", fnt, pos_off)
    bitstream = fnt[data_off : data_off + data_sz]

    # Kaynak glifleri çöz ve 6 Türkçe glifi türet
    src_indices = (
        _IDX_I_LOWER,
        _IDX_I_UPPER,
        _IDX_S_LOWER,
        _IDX_S_UPPER,
        _IDX_G_LOWER,
        _IDX_G_UPPER,
        _IDX_C_CED_LOWER,
        _IDX_C_CED_UPPER,
    )
    src_grids = {
        idx: _unpack_grid(_decode_glyph_4bpp(bitstream, positions, nodes, idx, glyph_bytes), gw, gh)
        for idx in src_indices
    }
    synthesized = _synthesize_turkish_glyphs(src_grids, widths, gw, gh)

    # Huffman kodlama tablosu
    enc_table = _build_encode_table(nodes)
    avail = set(enc_table.keys())

    # Yeni bit akışı ve ofset tablosu: değişmeyen 3.703 glif ham bit-dilimi olarak kopyalanır
    new_bits = bytearray()
    bit_len = 0
    new_positions: list[int] = [0]
    new_widths = list(widths)
    packed_targets = {idx: _pack_grid(grid, gw, gh) for idx, (grid, _w) in synthesized.items()}
    for idx, (_grid, w_pair) in synthesized.items():
        new_widths[idx] = w_pair

    for idx in range(glyph_cnt):
        if idx in packed_targets:
            bit_len = _encode_glyph_bits(new_bits, bit_len, packed_targets[idx], enc_table, avail)
        else:
            bit_len = _append_bits_from_bytes(new_bits, bit_len, bitstream, positions[idx], positions[idx + 1])
        new_positions.append(bit_len)

    # Bit akışını 4 bayt hizala
    while len(new_bits) % 4 != 0:
        new_bits.append(0)

    # Dosyayı yeniden birleştir
    out = bytearray(fnt[:data_off])
    out.extend(new_bits)

    # Genişlik tablosunu güncelle
    for idx, (wl, wr) in enumerate(new_widths):
        out[wt_off + 4 + idx * 2] = wl
        out[wt_off + 4 + idx * 2 + 1] = wr

    # Sıkıştırma başlığı ve bit ofset tablosunu güncelle
    _COMP_HDR.pack_into(
        out,
        comp_off,
        chdr_sz,
        dict_sz,
        len(new_bits),
        bit_len,
        glyph_bytes,
        pos_cnt,
        pos_sz,
        uncomp_sz,
    )
    struct.pack_into(f"<{pos_cnt}I", out, pos_off, *new_positions)

    # Ana başlıktaki file_size farkını koru
    size_delta = len(fnt) - old_file_sz
    new_file_sz = len(out) - size_delta
    _MAIN_HDR.pack_into(out, 0, hdr_sz, new_file_sz, bpp_u, u1, u2, glyph_cnt, gw, gh, u3, u4)

    result = bytes(out)
    verify_font0_turkish(result)
    return result


def verify_font0_turkish(fnt: bytes) -> None:
    """Yazılan `font0.fnt` içindeki 6 yamalanmış Türkçe glifin okunabilir ve dolu olduğunu doğrular."""
    hdr_sz, _fsz, _b, _u1, _u2, glyph_cnt, _gw, _gh, _u3, _u4 = _MAIN_HDR.unpack_from(fnt, 0)
    wt_off = hdr_sz + 64
    wt_sz = struct.unpack_from("<I", fnt, wt_off)[0]
    comp_off = _find_comp_header(fnt, max(wt_off + 4 + glyph_cnt * 2, wt_off + wt_sz))
    chdr_sz, dict_sz, data_sz, _tbits, glyph_bytes, pos_cnt, pos_sz, _usz = _COMP_HDR.unpack_from(fnt, comp_off)
    dict_off = comp_off + chdr_sz
    pos_off = dict_off + dict_sz
    data_off = pos_off + pos_sz
    nodes = [_NODE.unpack_from(fnt, dict_off + i * 6) for i in range(dict_sz // 6)]
    positions = struct.unpack_from(f"<{pos_cnt}I", fnt, pos_off)
    bitstream = fnt[data_off : data_off + data_sz]

    for ch, idx in encoding.TURKISH_GLYPH_SLOTS.items():
        raw = _decode_glyph_4bpp(bitstream, positions, nodes, idx, glyph_bytes)
        if not any(raw):
            raise FormatError(f"font0.fnt doğrulaması başarısız: '{ch}' (glif #{idx}) boş çıktı.")
