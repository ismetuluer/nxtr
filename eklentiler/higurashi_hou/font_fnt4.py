"""Entergram FNT4 font okuyucu, LZSS sıkıştırıcı ve 18 Türkçe harf yamacı (`newrodin.fnt`).

Başlık:
  0x00..0x04: b"FNT4"
  0x04..0x08: u32 version (= 1)
  0x08..0x0C: u32 file_size
  0x0C..0x0E: u16 cell_height (80)
  0x0E..0x10: u16 line_gap (20)
  0x10..0x40010: 65536 × u32 dosya ofseti (UCS-2 / UTF-16 BMP kod noktası → glif ofseti)

Glif kaydı (10 bayt başlık + LZSS gövde + 2 bayt hizalama):
  0: i8  x_off
  1: u8  y_off  (çizim kutusunun üstten/baseline dikey konumu)
  2: u8  width
  3: u8  height
  4: u8  advance_x (orantılı genişlik)
  5: u8  reserved (0)
  6: u8  tex_w (2'nin kuvveti: 32, 64, 128)
  7: u8  tex_h (2'nin kuvveti: 32, 64, 128)
  8..10: u16 compressed_len

Piksel verisi:
  4 mipmap seviyesi art arda dizilir:
    mip 0: tex_w × tex_h
    mip 1: (tex_w//2) × (tex_h//2)
    mip 2: (tex_w//4) × (tex_h//4)
    mip 3: (tex_w//8) × (tex_h//8)
  Her piksel 1 bayt ve 0x11'in katıdır (4-bit alfa, 16 gri ton).

LZSS sıkıştırması:
  LSB-first bayrak baytı:
    bit == 0 → 1 bayt literal
    bit == 1 → 2 bayt geri başvuru (b0, b1):
      length = (b0 >> 2) + 3          (3..66)
      dist   = (((b0 & 3) << 8) | b1) + 1  (1..1024)
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from nxceviri.core.formats.base import FormatError

FNT4_MAGIC = b"FNT4"
TABLE_OFFSET = 0x10
CODEPOINT_COUNT = 65536
HEADER_END = TABLE_OFFSET + CODEPOINT_COUNT * 4  # 0x40010
EMPTY_GLYPH_OFFSET = HEADER_END

TURKISH_CHARS = "çÇğĞıİöÖşŞüÜâîûÂÎÛ"


@dataclass
class Fnt4Glyph:
    x_off: int
    y_off: int
    width: int
    height: int
    advance_x: int
    reserved: int
    tex_w: int
    tex_h: int
    pixels: bytes  # mip 0 (tex_w × tex_h)


def mipmap_total_size(tex_w: int, tex_h: int) -> int:
    total = 0
    w, h = tex_w, tex_h
    for _ in range(4):
        total += w * h
        w = max(1, w >> 1)
        h = max(1, h >> 1)
    return total


def lzss_decompress(payload: bytes, expected_size: int | None = None) -> bytes:
    """FNT4 LSB-first LZSS açıcı."""
    out = bytearray()
    i = 0
    n = len(payload)
    while i < n:
        flags = payload[i]
        i += 1
        for bit in range(8):
            if i >= n:
                break
            if expected_size is not None and len(out) >= expected_size:
                return bytes(out)
            if flags & (1 << bit):
                if i + 1 >= n:
                    raise FormatError("FNT4 LZSS akışı kesik.")
                b0, b1 = payload[i], payload[i + 1]
                i += 2
                ln = (b0 >> 2) + 3
                dist = (((b0 & 3) << 8) | b1) + 1
                if dist > len(out):
                    raise FormatError("FNT4 LZSS geri başvurusu arabellek dışına çıktı.")
                for _ in range(ln):
                    out.append(out[-dist])
            else:
                out.append(payload[i])
                i += 1
    return bytes(out)


def lzss_compress(data: bytes) -> bytes:
    """FNT4 LSB-first LZSS sıkıştırıcı (birebir geri açılabilir)."""
    out = bytearray()
    pos = 0
    n = len(data)
    while pos < n:
        flag_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(8):
            if pos >= n:
                break
            best_len = 0
            best_dist = 0
            win_start = max(0, pos - 1024)
            # Hızlı arama: en fazla 66 baytlık eşleşme (3..66)
            if pos + 3 <= n:
                prefix = data[pos : pos + 3]
                # En yakın eşleşmelerden geriye doğru ara (özellikle 0x00 run'ları için RLE hızlı yolu)
                if pos > 0 and data[pos - 1] == data[pos]:
                    run_len = 1
                    limit = min(66, n - pos)
                    while run_len < limit and data[pos + run_len] == data[pos - 1]:
                        run_len += 1
                    if run_len >= 3:
                        best_len = run_len
                        best_dist = 1
                if best_len < 66:
                    search_pos = data.rfind(prefix, win_start, pos)
                    tries = 0
                    while search_pos != -1 and tries < 24:
                        limit = min(66, n - pos)
                        ln = 3
                        while ln < limit and data[search_pos + ln] == data[pos + ln]:
                            ln += 1
                        if ln > best_len:
                            best_len = ln
                            best_dist = pos - search_pos
                            if best_len == 66:
                                break
                        search_pos = data.rfind(prefix, win_start, search_pos)
                        tries += 1
            if best_len >= 3:
                d_enc = best_dist - 1
                b0 = ((best_len - 3) << 2) | (d_enc >> 8)
                b1 = d_enc & 0xFF
                out.append(b0)
                out.append(b1)
                flags |= 1 << bit
                pos += best_len
            else:
                out.append(data[pos])
                pos += 1
        out[flag_pos] = flags
    return bytes(out)


def _quantize_4bit(gray: bytes) -> bytes:
    """0..255 gri değerleri en yakın 0x11 katına yuvarlar."""
    return bytes(((b + 8) // 17) * 17 for b in gray)


def _build_mipmaps(mip0: bytes, tex_w: int, tex_h: int) -> bytes:
    """4 mipmap seviyesini oluşturur (mip0 dahil)."""
    out = bytearray(_quantize_4bit(mip0))
    img = Image.frombytes("L", (tex_w, tex_h), bytes(out))
    w, h = tex_w, tex_h
    for _ in range(3):
        w = max(1, w >> 1)
        h = max(1, h >> 1)
        img = img.resize((w, h), Image.Resampling.LANCZOS)
        out.extend(_quantize_4bit(img.tobytes()))
    return bytes(out)


def decode_glyph(data: bytes, codepoint: int) -> Fnt4Glyph | None:
    """FNT4 dosyasından tek bir kod noktasının glifini (mip0 dahil) okur."""
    if len(data) < HEADER_END or data[:4] != FNT4_MAGIC:
        raise FormatError("Dosya geçerli bir FNT4 yazı tipi değil.")
    off = struct.unpack_from("<I", data, TABLE_OFFSET + codepoint * 4)[0]
    if off == EMPTY_GLYPH_OFFSET and codepoint != 0:
        return None
    if off + 10 > len(data):
        raise FormatError(f"FNT4 glif ofseti geçersiz: U+{codepoint:04X} -> 0x{off:X}")
    x_off = struct.unpack_from("<b", data, off)[0]
    y_off, width, height, advance_x, reserved, tex_w, tex_h = struct.unpack_from("<BBBBBBB", data, off + 1)
    dlen = struct.unpack_from("<H", data, off + 8)[0]
    payload = data[off + 10 : off + 10 + dlen]
    total = mipmap_total_size(tex_w, tex_h)
    raw = lzss_decompress(payload, total)
    mip0 = raw[: tex_w * tex_h]
    return Fnt4Glyph(
        x_off=x_off,
        y_off=y_off,
        width=width,
        height=height,
        advance_x=advance_x,
        reserved=reserved,
        tex_w=tex_w,
        tex_h=tex_h,
        pixels=mip0,
    )


def encode_glyph(glyph: Fnt4Glyph) -> bytes:
    """Fnt4Glyph nesnesini 2-bayt hizalı ikili FNT4 glif kaydına kodlar."""
    mips = _build_mipmaps(glyph.pixels, glyph.tex_w, glyph.tex_h)
    packed = lzss_compress(mips)
    if len(packed) > 0xFFFF:
        raise FormatError("Sıkıştırılmış FNT4 glif boyutu 65535 baytı aşıyor.")
    hdr = struct.pack(
        "<bBBBBBBBH",
        glyph.x_off,
        glyph.y_off,
        glyph.width,
        glyph.height,
        glyph.advance_x,
        glyph.reserved,
        glyph.tex_w,
        glyph.tex_h,
        len(packed),
    )
    record = hdr + packed
    if len(record) % 2:
        record += b"\x00"
    return record


def _bbox(img: Image.Image) -> tuple[int, int, int, int] | None:
    return img.getbbox()


def _compose_mark(base: Fnt4Glyph, mark: str) -> Fnt4Glyph:
    """Taban Latin glifine temiz, yüksek çözünürlüklü Türkçe diyakritik işareti ekler."""
    w, h = base.tex_w, base.tex_h
    canvas = Image.new("L", (w, h), 0)
    base_img = Image.frombytes("L", (w, h), base.pixels)

    # Üst/alt işaretler için yeterli dikey boşluk olduğundan emin ol (y_off'u koruyup tuvali aşağı/yukarı genişlet)
    pad_top = 0
    pad_bot = 0
    if mark in ("breve", "diaeresis", "circumflex", "dotabove"):
        pad_top = 24
    if mark == "cedilla":
        pad_bot = 24

    new_h = h
    new_y_off = base.y_off
    new_height = base.height
    shift_y = 0

    if pad_top > 0:
        # Mevcut mürekkebin üstündeki boşluğu kontrol et
        bb = _bbox(base_img)
        top_space = bb[1] if bb else h
        need = max(0, pad_top - top_space)
        if need > 0:
            shift_y = need
            new_y_off = min(255, base.y_off + need)
            new_height = min(h, base.height + need)
            # Taşıma aşağı doğru sığmıyorsa canvas yüksekliğini değil pozisyonu kısıtla
            if bb and bb[3] + shift_y >= h:
                shift_y = max(0, h - 1 - bb[3])
    canvas.paste(base_img, (0, shift_y))
    draw = ImageDraw.Draw(canvas)

    bb = _bbox(canvas)
    if bb is None:
        return base
    x0, y0, x1, y1 = bb
    cx = (x0 + x1) // 2
    stroke = max(6, min(10, (x1 - x0) // 8 + 4))

    if mark == "dotless":
        # 'i' glifinin üstündeki noktayı kaldır (üstteki ilk boşluktan önceki parçayı sil)
        col_has_ink = [any(canvas.getpixel((x, y)) > 32 for x in range(w)) for y in range(h)]
        # İlk mürekkep bloğunu (nokta) bul ve ilk boşlukta dur
        in_dot = False
        dot_end = 0
        for y in range(h):
            if col_has_ink[y]:
                in_dot = True
            elif in_dot:
                dot_end = y
                break
        if 0 < dot_end < h // 2:
            draw.rectangle([0, 0, w, dot_end], fill=0)
            new_bb = _bbox(canvas)
            if new_bb:
                drop = new_bb[1] - y0
                new_y_off = max(0, base.y_off - drop)
                new_height = max(1, new_bb[3] - new_bb[1] + 1)
                # Geri yukarı yasla
                shifted = Image.new("L", (w, h), 0)
                shifted.paste(canvas, (0, -drop))
                canvas = shifted
    elif mark == "dotabove":
        r = max(5, stroke - 1)
        dot_y = max(r + 1, y0 - r - 6)
        draw.ellipse([cx - r, dot_y - r, cx + r, dot_y + r], fill=255)
    elif mark == "diaeresis":
        r = max(4, stroke - 2)
        gap = max(8, (x1 - x0) // 4)
        dy = max(r + 1, y0 - r - 6)
        draw.ellipse([cx - gap - r, dy - r, cx - gap + r, dy + r], fill=255)
        draw.ellipse([cx + gap - r, dy - r, cx + gap + r, dy + r], fill=255)
    elif mark == "circumflex":
        top_y = max(2, y0 - 20)
        bot_y = max(top_y + 8, y0 - 5)
        half_w = max(8, min(20, (x1 - x0) // 3, (w - 4) // 2))
        draw.line([(cx - half_w, bot_y), (cx, top_y), (cx + half_w, bot_y)], fill=255, width=max(5, stroke - 1), joint="curve")
    elif mark == "breve":
        bw = max(12, min(20, (x1 - x0) // 3))
        bh = 12
        by = max(2, y0 - bh - 7)
        draw.arc([cx - bw, by - bh // 2, cx + bw, by + bh], start=10, end=170, fill=255, width=max(5, stroke - 1))
    elif mark == "cedilla":
        cy = min(h - 14, y1 + 1)
        # Gövdenin altından başlayan zarif kıvrımlı çengel
        pts = [
            (cx, cy),
            (cx - 2, cy + 5),
            (cx + 4, cy + 9),
            (cx + 1, cy + 14),
            (cx - 6, cy + 13),
        ]
        # Düzgün anti-aliased kalınlık için 2x çizip küçültmeye gerek kalmadan kalın çizgi
        draw.line(pts, fill=255, width=max(4, stroke - 2), joint="curve")
        # Hızlı görsel kontrol için yüksekliği güncelle
        new_height = min(h, base.height + 16)

    new_bb = _bbox(canvas)
    if new_bb:
        new_height = min(h, max(base.height, new_bb[3] - new_bb[1] + 2))
    return Fnt4Glyph(
        x_off=base.x_off,
        y_off=new_y_off,
        width=base.width,
        height=new_height,
        advance_x=base.advance_x,
        reserved=base.reserved,
        tex_w=w,
        tex_h=new_h,
        pixels=_quantize_4bit(canvas.tobytes()),
    )


TURKISH_RECIPES: dict[str, tuple[str, str]] = {
    "ç": ("c", "cedilla"),
    "Ç": ("C", "cedilla"),
    "ğ": ("g", "breve"),
    "Ğ": ("G", "breve"),
    "ı": ("i", "dotless"),
    "İ": ("I", "dotabove"),
    "ö": ("o", "diaeresis"),
    "Ö": ("O", "diaeresis"),
    "ş": ("s", "cedilla"),
    "Ş": ("S", "cedilla"),
    "ü": ("u", "diaeresis"),
    "Ü": ("U", "diaeresis"),
    "â": ("a", "circumflex"),
    "Â": ("A", "circumflex"),
    "î": ("i", "circumflex"),
    "Î": ("I", "circumflex"),
    "û": ("u", "circumflex"),
    "Û": ("U", "circumflex"),
}


def missing_turkish(data: bytes) -> str:
    """FNT4 içinde eksik olan Türkçe harfleri döndürür."""
    if len(data) < HEADER_END or data[:4] != FNT4_MAGIC:
        raise FormatError("Dosya geçerli bir FNT4 yazı tipi değil.")
    missing: list[str] = []
    for ch in TURKISH_CHARS:
        off = struct.unpack_from("<I", data, TABLE_OFFSET + ord(ch) * 4)[0]
        if off == EMPTY_GLYPH_OFFSET:
            missing.append(ch)
    return "".join(missing)


def patch_fnt4_turkish(data: bytes) -> tuple[bytes, str]:
    """Eksik Türkçe harfleri FNT4'ün sonuna ekler ve ofset tablosunu günceller.

    Dönüş: (yamalanmış_fnt4_baytları, eklenen_harfler)
    """
    if len(data) < HEADER_END or data[:4] != FNT4_MAGIC:
        raise FormatError("Dosya geçerli bir FNT4 yazı tipi değil.")
    missing = missing_turkish(data)
    if not missing:
        return data, ""

    out = bytearray(data)
    if len(out) % 2:
        out.append(0)

    added: list[str] = []
    for ch in missing:
        base_ch, mark = TURKISH_RECIPES[ch]
        base_glyph = decode_glyph(data, ord(base_ch))
        if base_glyph is None:
            continue
        if mark == "circumflex" and base_ch == "i":
            # î için önce noktasız ı üretip üstüne şapka koy
            base_glyph = _compose_mark(base_glyph, "dotless")
        patched_glyph = _compose_mark(base_glyph, mark)
        rec = encode_glyph(patched_glyph)
        new_off = len(out)
        out.extend(rec)
        struct.pack_into("<I", out, TABLE_OFFSET + ord(ch) * 4, new_off)
        added.append(ch)

    # Dosya boyutu alanını güncelle (0x08)
    struct.pack_into("<I", out, 0x08, len(out))
    return bytes(out), "".join(added)


def render_preview(fnt_data: bytes, lines: Sequence[str], out_path: Path, scale: float = 0.5) -> Path:
    """FNT4 glifleriyle verilen satırların yerel piksel önizlemesini PNG olarak kaydeder."""
    line_h = int(115 * scale)
    pad = int(20 * scale)
    max_w = 1200
    img = Image.new("RGB", (max_w, pad * 2 + line_h * max(1, len(lines))), (24, 24, 30))
    baseline_offset = int(96 * scale)

    for row, line in enumerate(lines):
        x = float(pad)
        baseline_y = pad + row * line_h + baseline_offset
        for ch in line:
            g = decode_glyph(fnt_data, ord(ch))
            if g is None:
                x += 40 * scale
                continue
            gimg = Image.frombytes("L", (g.tex_w, g.tex_h), g.pixels)
            nw = max(1, int(g.tex_w * scale))
            nh = max(1, int(g.tex_h * scale))
            gimg = gimg.resize((nw, nh), Image.Resampling.LANCZOS)
            dx = int(x + g.x_off * scale)
            dy = int(baseline_y - g.y_off * scale)
            white = Image.new("RGB", (nw, nh), (242, 242, 246))
            img.paste(white, (dx, dy), gimg)
            x += g.advance_x * scale

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path
