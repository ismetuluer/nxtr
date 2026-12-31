"""CLANNAD FONT.PAK Türkçe font yaması.

Oyunun FONT.PAK arşivindeki fontlarda ç Ç ö Ö ü Ü â Â î Î û Û yerleşik olarak vardır;
yalnızca 6 Türkçe harf eksiktir: ğ Ğ ı İ ş Ş.

Bu modül, her `info<boyut>` dosyasındaki 6 kullanılmayan glif yuvasını (ilk 400 glifte, yani
doğrudan CZ2 Block 0 içinde) bu 6 harfe atar; her CZ2 font atlasının Block 0'ında mevcut
g, G, i, I, s, S, ç, Ç gliflerinden piksel düzeyinde türeterek çizer ve FONT.PAK'ı yeniden kurar.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass

from nxceviri.core.formats.base import FormatError

from . import cz2, pak

MISSING_TURKISH = ("ğ", "Ğ", "ı", "İ", "ş", "Ş")
_BASE_CHAR: dict[str, str] = {
    "ğ": "g",
    "Ğ": "G",
    "ı": "i",
    "İ": "I",
    "ş": "s",
    "Ş": "S",
}
_SIZE_RE = re.compile(r"(\d+)$")


@dataclass(frozen=True)
class _InfoPlan:
    cw: int
    ch: int
    cols: int
    num_glyphs: int
    base_gids: dict[str, int]  # 'g','G','i','I','s','S','ç','Ç' -> gid
    target_gids: dict[str, int]  # 'ğ','Ğ','ı','İ','ş','Ş' -> unused gid
    patched_info: bytes
    cap_shift: int  # Ğ/İ gövdesinin hücrede aşağı kaydırılma miktarı (y_off bu kadar yukarı alınır)


def _signed(b: int) -> int:
    return b - 256 if b > 127 else b


def _plan_info(info_bytes: bytes) -> _InfoPlan:
    if len(info_bytes) < 8:
        raise FormatError("FONT.PAK info dosyası çok kısa.")
    cw, ch, cols, ng = struct.unpack_from("<4H", info_bytes, 0)
    t1_off = 8
    t2_off = t1_off + ng * 3
    t3_off = t2_off + 65536 * 2
    if len(info_bytes) != t3_off + 65536 * 2:
        raise FormatError(f"Beklenmeyen info boyutu: {len(info_bytes)}")

    buf = bytearray(info_bytes)
    used_gids = set(struct.unpack_from("<65536H", info_bytes, t2_off))

    # Gerekli kaynak glif kimlikleri
    base_gids: dict[str, int] = {}
    for ch_s in ("g", "G", "i", "I", "s", "S", "ç", "Ç"):
        gid = struct.unpack_from("<H", info_bytes, t2_off + ord(ch_s) * 2)[0]
        if gid == 0:
            raise FormatError(f"Font info tablosunda kaynak “{ch_s}” glifi bulunamadı.")
        base_gids[ch_s] = gid

    # İlk 400 glif içindeki (Block 0) kullanılmayan yuvalardan 6 tane seç
    unused = [g for g in range(1, ng) if g not in used_gids]
    if len(unused) < len(MISSING_TURKISH):
        raise FormatError(f"Font info tablosunda yeterli boş glif yuvası yok ({len(unused)} < 6).")

    target_gids: dict[str, int] = {}
    for letter, dst_gid in zip(MISSING_TURKISH, unused[: len(MISSING_TURKISH)], strict=False):
        src_ch = _BASE_CHAR[letter]
        src_gid = base_gids[src_ch]
        target_gids[letter] = dst_gid

        # t1[dst_gid] = t1[src_gid] (x_off, width, y_off)
        buf[t1_off + dst_gid * 3 : t1_off + dst_gid * 3 + 3] = buf[t1_off + src_gid * 3 : t1_off + src_gid * 3 + 3]
        # t2[ord(letter)] = dst_gid
        struct.pack_into("<H", buf, t2_off + ord(letter) * 2, dst_gid)
        # t3[ord(letter)] = t3[ord(src_ch)]
        buf[t3_off + ord(letter) * 2 : t3_off + ord(letter) * 2 + 2] = buf[
            t3_off + ord(src_ch) * 2 : t3_off + ord(src_ch) * 2 + 2
        ]

    # Oyunun kendi Ü/Ö gliflerinde olduğu gibi: büyük harf hücrede aşağı kaydırılır, aksan üste
    # konur ve y_off (işaretli bayt) aynı miktarda yukarı alınır; böylece taban çizgisi bozulmaz.
    def _yoff(c: str) -> int:
        gid = struct.unpack_from("<H", info_bytes, t2_off + ord(c) * 2)[0]
        return _signed(info_bytes[t1_off + gid * 3 + 2])

    cap_shift = max(0, _yoff("U") - _yoff("Ü") - 1)
    for letter in ("İ", "Ğ"):
        pos = t1_off + target_gids[letter] * 3 + 2
        buf[pos] = (_signed(buf[pos]) - cap_shift) & 0xFF

    return _InfoPlan(
        cw=cw,
        ch=ch,
        cols=cols,
        num_glyphs=ng,
        base_gids=base_gids,
        target_gids=target_gids,
        patched_info=bytes(buf),
        cap_shift=cap_shift,
    )


def _read_cell(pixels: bytearray, img_w: int, cols: int, ch: int, gid: int) -> list[bytearray]:
    gx = (gid % cols) * ch
    gy = (gid // cols) * ch
    return [bytearray(pixels[(gy + y) * img_w + gx : (gy + y) * img_w + gx + ch]) for y in range(ch)]


def _write_cell(pixels: bytearray, img_w: int, cols: int, ch: int, gid: int, *, cell: list[bytearray]) -> None:
    gx = (gid % cols) * ch
    gy = (gid // cols) * ch
    for y in range(ch):
        row_off = (gy + y) * img_w + gx
        pixels[row_off : row_off + ch] = cell[y]


def _bbox(cell: list[bytearray], thresh: int = 24) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) kapsayıcı kutu; boşsa (0, 0, 0, 0)."""
    h = len(cell)
    w = len(cell[0]) if h else 0
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        row = cell[y]
        for x in range(w):
            if row[x] >= thresh:
                x0 = min(x0, x)
                x1 = max(x1, x)
                y0 = min(y0, y)
                y1 = max(y1, y)
    if x1 < x0:
        return (0, 0, 0, 0)
    return (x0, y0, x1 + 1, y1 + 1)


def _find_dot_split(i_cell: list[bytearray]) -> int:
    """'i' glifinde üst nokta ile gövde arasındaki boş satır y'sini bulur."""
    _x0, y0, _x1, y1 = _bbox(i_cell)
    if y1 <= y0:
        return 0
    seen_dot = False
    for y in range(y0, y1):
        row_max = max(i_cell[y])
        if row_max >= 24:
            seen_dot = True
        elif seen_dot:
            return y
    return y0 + max(1, (y1 - y0) // 4)


def _blend_cell(dst: list[bytearray], src: list[bytearray], dx: int, dy: int, y_start: int = 0) -> None:
    h = len(dst)
    w = len(dst[0])
    for sy in range(y_start, len(src)):
        ty = sy + dy
        if not (0 <= ty < h):
            continue
        srow = src[sy]
        drow = dst[ty]
        for sx in range(len(srow)):
            tx = sx + dx
            if 0 <= tx < w and srow[sx] > drow[tx]:
                drow[tx] = srow[sx]


def _draw_breve(cell: list[bytearray], cx: float, bottom_y: int, span: int, thickness: int) -> None:
    """Belirtilen merkeze yumuşak anti-aliased breve (˘) yayı çizer."""
    h = len(cell)
    w = len(cell[0])
    half = max(2.5, span / 2.0)
    arc_h = max(2.0, thickness * 1.4)
    top_y = bottom_y - arc_h
    r_half = max(0.75, thickness / 2.0)

    y_min = max(0, int(top_y - r_half - 1))
    y_max = min(h, int(bottom_y + r_half + 2))
    x_min = max(0, int(cx - half - r_half - 1))
    x_max = min(w, int(cx + half + r_half + 2))

    for y in range(y_min, y_max):
        for x in range(x_min, x_max):
            # Parabol: u in [-1, 1], curve_y = bottom_y - arc_h * u^2 (uçlar yukarıda, orta aşağıda)
            u = (x - cx) / half
            if abs(u) > 1.15:
                continue
            u_clamped = max(-1.0, min(1.0, u))
            cy = bottom_y - arc_h * (u_clamped * u_clamped)
            # Eğriye yaklaşık uzaklık
            dx_end = max(0.0, abs(x - cx) - half)
            dist = (dx_end * dx_end + (y - cy) ** 2) ** 0.5
            cov = max(0.0, min(1.0, r_half + 0.6 - dist))
            if cov > 0.0:
                val = int(cov * 255)
                cell[y][x] = max(cell[y][x], val)


def _synthesize_turkish_glyphs(pixels: bytearray, img_w: int, _img_h: int, plan: _InfoPlan) -> None:
    ch = plan.ch
    cols = plan.cols
    cells = {k: _read_cell(pixels, img_w, cols, ch, gid) for k, gid in plan.base_gids.items()}

    # 1. ı : 'i' noktasını sil
    dotless_i = [bytearray(row) for row in cells["i"]]
    split_y = _find_dot_split(cells["i"])
    for y in range(split_y):
        for x in range(ch):
            dotless_i[y][x] = 0
    _write_cell(pixels, img_w, cols, ch, plan.target_gids["ı"], cell=dotless_i)

    # 2. İ : 'I' + üstüne 'i' noktası (sığmazsa I'yı hafif aşağı kaydır)
    i_x0, i_y0, i_x1, _ = _bbox(cells["i"])
    cap_x0, cap_y0, cap_x1, cap_y1 = _bbox(cells["I"])
    dot_gap = max(1, ch // 40)
    # Gövde tam boyda kalır; y_off (plan) yüzünden aşağı kaydırma görüntüde telafi edilir.
    cap_shift = min(plan.cap_shift, max(0, ch - cap_y1))
    dotted_cap = [bytearray(ch) for _ in range(ch)]
    _blend_cell(dotted_cap, cells["I"], 0, cap_shift)
    dot_only = [bytearray(cells["i"][y]) if y < split_y else bytearray(ch) for y in range(ch)]
    i_cx = (i_x0 + i_x1) // 2
    cap_cx = (cap_x0 + cap_x1) // 2
    dot_dy = max(-i_y0, (cap_y0 + cap_shift - dot_gap - split_y))
    _blend_cell(dotted_cap, dot_only, cap_cx - i_cx, dot_dy)
    _write_cell(pixels, img_w, cols, ch, plan.target_gids["İ"], cell=dotted_cap)

    # 3. ş / Ş : s/S + ç/Ç alt çengeli (cedilla)
    for dst_letter, base_ch, ced_ch in (("ş", "s", "ç"), ("Ş", "S", "Ç")):
        base_cell = [bytearray(row) for row in cells[base_ch]]
        ced_cell = cells[ced_ch]
        bx0, _by0, bx1, by1 = _bbox(base_cell)
        cx0, _cy0, cx1, cy1 = _bbox(ced_cell)
        # Çengel, taban harfin alt kenarından (by1 - 1) aşağıya uzanan kısımdır
        ced_start = max(0, by1 - 1)
        if ced_start < cy1:
            dx = ((bx0 + bx1) // 2) - ((cx0 + cx1) // 2)
            _blend_cell(base_cell, ced_cell, dx, 0, y_start=ced_start)
        _write_cell(pixels, img_w, cols, ch, plan.target_gids[dst_letter], cell=base_cell)

    # 4. ğ / Ğ : g/G + üstüne yumuşak yay (breve)
    thickness = max(2, ch // 14)
    for dst_letter, base_ch in (("ğ", "g"), ("Ğ", "G")):
        src_cell = cells[base_ch]
        bx0, by0, bx1, by1 = _bbox(src_cell)
        gap = max(1, ch // 20)
        arc_h = max(2, int(thickness * 1.5))
        # küçük harfte hücre üstünde yay için yer var, y_off değişmez
        shift = min(plan.cap_shift, max(0, ch - by1)) if dst_letter == "Ğ" else 0
        out_cell = [bytearray(ch) for _ in range(ch)]
        _blend_cell(out_cell, src_cell, 0, shift)
        cx = (bx0 + bx1 - 1) / 2.0
        span = max(6, int((bx1 - bx0) * 0.62))
        bottom_y = max(arc_h, by0 + shift - gap)
        _draw_breve(out_cell, cx, bottom_y, span, thickness)
        _write_cell(pixels, img_w, cols, ch, plan.target_gids[dst_letter], cell=out_cell)


def patch_font_pak(font_pak_bytes: bytes) -> tuple[bytes, list[str]]:
    """FONT.PAK içindeki tüm info ve CZ2 font atlaslarına 6 eksik Türkçe harfi ekler."""
    if len(font_pak_bytes) < 0x28:
        raise FormatError("FONT.PAK çok kısa.")
    header_size = struct.unpack_from("<I", font_pak_bytes, 0)[0]
    hdr = pak.parse_pak_header(font_pak_bytes[:header_size])

    blobs = [font_pak_bytes[off : off + sz] for off, sz in hdr.entries]
    plans_by_size: dict[int, _InfoPlan] = {}

    # 1. Önce tüm info<boyut> üyelerini yamala
    info_count = 0
    for i, name in enumerate(hdr.names):
        base_name = name.split("#", 1)[0]
        if base_name.startswith("info"):
            m = _SIZE_RE.search(base_name)
            if not m:
                continue
            size_px = int(m.group(1))
            plan = plans_by_size.get(size_px)
            if plan is None:
                plan = _plan_info(blobs[i])
                plans_by_size[size_px] = plan
            blobs[i] = plan.patched_info
            info_count += 1

    if not plans_by_size:
        raise FormatError("FONT.PAK içinde info* glif tablosu bulunamadı.")

    # 2. Tüm CZ2 font atlaslarının yalnızca Block 0'ını yamala
    cz2_count = 0
    for i, name in enumerate(hdr.names):
        blob = blobs[i]
        if not blob.startswith(cz2.CZ2_MAGIC):
            continue
        base_name = name.split("#", 1)[0]
        m = _SIZE_RE.search(base_name)
        if not m:
            continue
        size_px = int(m.group(1))
        plan = plans_by_size.get(size_px)
        if plan is None:
            continue

        def _apply(b0: bytearray, w: int, h: int, p: _InfoPlan = plan) -> None:
            _synthesize_turkish_glyphs(b0, w, h, p)

        blobs[i] = cz2.patch_cz2_block0(blob, _apply)
        cz2_count += 1

    rebuilt = pak.build_pak(hdr, blobs)
    notes = [
        f"FONT.PAK ({info_count} tablo, {cz2_count} CZ2 atlas): ğ Ğ ı İ ş Ş eklendi "
        "(ç Ç ö Ö ü Ü â Â î Î û Û yerleşiktir)."
    ]
    return rebuilt, notes
