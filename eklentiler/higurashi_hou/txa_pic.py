"""Entergram TXA4 ve PIC4 görsel biçimleri okuyucu/yazıcı ve PNG dönüştürücü.

Her iki biçim de LSB-first 4+12 LZSS sıkıştırması kullanır:
  - bit == 0: 1 bayt literal
  - bit == 1: 2 bayt (b0, b1):
      length = (b0 >> 4) + 3            (3..18)
      dist   = (((b0 & 0x0F) << 8) | b1) + 1  (1..4096)

TXA4:
  0x00: b"TXA4", u32 version(=2), u32 file_size, u32 atlas_count, u32 entry_count, u32 uncomp_max
  0x18: u32 table_size (ilk girişe kadarki boyut)
  Giriş 0 (0x1C): u32 unk0(=0), u32 hdr_len(=0x18), u16 w, u16 h, u32 off, u32 comp_len, u32 uncomp_len, name
  Giriş i (i>=1): u16 entry_len, u16 idx, u16 w, u16 h, u32 off, u32 comp_len, u32 uncomp_len, name
  Veri: LZSS açılınca 1024 bayt BGRA palet (256×4) + w×h adet 8-bit indeks.

PIC4:
  0x00: b"PIC4", u32 version(=2), u32 file_size, u16 cw, u16 ch, u16 full_w, u16 full_h,
        u32 block_count, u32 table_size, u32 hash
  0x20..: Tile dizini (each entry: u32 flags/x, u32 off, u32 size) — flags!=0 veya coord'lar
  Tile başlığı (32 bayt):
    u32 flags (=3: paletli 8bpp), u32 fmt, u16 x_off, u16 y_off,
    u16 bw, u16 bh (1-px border'lı), u32 comp_len, u32 unk, u16 tw, u16 th, u32 zero
  Tile verisi (flags==3): LZSS açılınca 1024 bayt BGRA palet + align4(bw)×bh adet 8-bit indeks.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from PIL import Image

from nxceviri.core.formats.base import FormatError

TXA4_MAGIC = b"TXA4"
PIC4_MAGIC = b"PIC4"


def lzss_decompress_4_12(payload: bytes, expected_size: int | None = None) -> bytes:
    """TXA4 / PIC4 4+12 LSB-first LZSS açıcı."""
    out = bytearray()
    i = 0
    n = len(payload)
    while i < n:
        fl = payload[i]
        i += 1
        for bit in range(8):
            if i >= n:
                break
            if expected_size is not None and len(out) >= expected_size:
                return bytes(out)
            if fl & (1 << bit):
                if i + 1 >= n:
                    raise FormatError("TXA4/PIC4 LZSS akışı kesik.")
                b0, b1 = payload[i], payload[i + 1]
                i += 2
                ln = (b0 >> 4) + 3
                dist = (((b0 & 0x0F) << 8) | b1) + 1
                if dist > len(out):
                    raise FormatError("TXA4/PIC4 LZSS geri başvurusu arabellek dışına çıktı.")
                for _ in range(ln):
                    out.append(out[-dist])
            else:
                out.append(payload[i])
                i += 1
    return bytes(out)


def lzss_compress_4_12(data: bytes) -> bytes:
    """TXA4 / PIC4 4+12 LSB-first LZSS sıkıştırıcı (birebir geri açılabilir)."""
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
            win_start = max(0, pos - 4096)
            if pos + 3 <= n:
                limit = min(18, n - pos)
                if pos > 0 and data[pos - 1] == data[pos]:
                    run_len = 1
                    while run_len < limit and data[pos + run_len] == data[pos - 1]:
                        run_len += 1
                    if run_len >= 3:
                        best_len = run_len
                        best_dist = 1
                if best_len < 18:
                    prefix = data[pos : pos + 3]
                    sp = data.rfind(prefix, win_start, pos)
                    tries = 0
                    while sp != -1 and tries < 20:
                        ln = 3
                        while ln < limit and data[sp + ln] == data[pos + ln]:
                            ln += 1
                        if ln > best_len:
                            best_len = ln
                            best_dist = pos - sp
                            if best_len == 18:
                                break
                        sp = data.rfind(prefix, win_start, sp)
                        tries += 1
            if best_len >= 3:
                d_enc = best_dist - 1
                b0 = ((best_len - 3) << 4) | (d_enc >> 8)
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


@dataclass(frozen=True)
class TxaEntry:
    index: int
    name: str
    width: int
    height: int
    offset: int
    comp_len: int
    uncomp_len: int


def parse_txa4_entries(data: bytes) -> list[TxaEntry]:
    """TXA4 içindeki tüm sprite girişlerini döndürür."""
    if len(data) < 0x20 or data[:4] != TXA4_MAGIC:
        raise FormatError("Dosya geçerli bir TXA4 arşivi değil.")
    ecnt = struct.unpack_from("<I", data, 0x10)[0]
    entries: list[TxaEntry] = []
    pos = 0x1C
    for i in range(ecnt):
        if i == 0:
            if pos + 0x18 > len(data):
                break
            # data[0x20] = ilk girişin boyutu (ör. adv.txa: 0x18, config.txa: 0x1C)
            first_len = struct.unpack_from("<I", data, 0x20)[0]
            elen = 4 + first_len if 0x14 <= first_len <= 0x80 else 0x1C
            w, h, doff, dlen, ulen = struct.unpack_from("<HHIII", data, pos + 8)
            end = min(len(data), pos + elen)
            name = data[pos + 0x18 : end].split(b"\x00", 1)[0].decode("ascii", errors="replace")
            pos = end
        else:
            if pos + 0x14 > len(data):
                break
            elen, _idx, w, h, doff, dlen, ulen = struct.unpack_from("<HHHHIII", data, pos)
            if elen < 20 or pos + elen > len(data):
                break
            name = data[pos + 20 : pos + elen].split(b"\x00", 1)[0].decode("ascii", errors="replace")
            pos += elen
        entries.append(TxaEntry(index=i, name=name, width=w, height=h, offset=doff, comp_len=dlen, uncomp_len=ulen))
    return entries


def _bgra_indexed_to_rgba(pal: bytes, px: bytes, width: int, height: int, stride: int | None = None) -> Image.Image:
    st = stride if stride is not None else width
    rgba = bytearray(width * height * 4)
    for y in range(height):
        row_off = y * st
        out_off = y * width * 4
        for x in range(width):
            cidx = px[row_off + x] * 4
            b, g, r, a = pal[cidx], pal[cidx + 1], pal[cidx + 2], pal[cidx + 3]
            di = out_off + x * 4
            rgba[di] = r
            rgba[di + 1] = g
            rgba[di + 2] = b
            rgba[di + 3] = a
    return Image.frombytes("RGBA", (width, height), bytes(rgba))


def decode_txa4_sprite(data: bytes, entry: TxaEntry) -> Image.Image:
    """TXA4 içindeki tek bir sprite'ı RGBA Pillow `Image` olarak döndürür."""
    dec = lzss_decompress_4_12(data[entry.offset : entry.offset + entry.comp_len], entry.uncomp_len)
    if len(dec) < 1024 + entry.width * entry.height:
        raise FormatError(f"TXA4 sprite '{entry.name}' boyutu beklenenden küçük: {len(dec)}")
    return _bgra_indexed_to_rgba(dec[:1024], dec[1024:], entry.width, entry.height)


def decode_pic4(data: bytes) -> Image.Image:
    """PIC4 dosyasını tam çözünürlüklü RGBA Pillow `Image` olarak döndürür."""
    if len(data) < 0x20 or data[:4] != PIC4_MAGIC:
        raise FormatError("Dosya geçerli bir PIC4 resmi değil.")
    _ver, _fsz, _cw, _ch, full_w, full_h, _bcnt, _tbl_sz, _hsh = struct.unpack_from("<IIHHHHIII", data, 4)
    if full_w == 0 or full_h == 0 or full_w > 16384 or full_h > 65536:
        raise FormatError(f"Geçersiz PIC4 boyutları: {full_w}x{full_h}")

    canvas = Image.new("RGBA", (full_w, full_h), (0, 0, 0, 0))
    # Tile tablosu 0x20'den başlar: (coord_u32, offset_u32, size_u32)
    # coord: x_lo = b0, x_hi = b1? Hayır: tile başlığındaki `x_off, y_off` veya tablo `offset` doğrudan tile'a gider!
    # Tablo sonu = ilk tile ofseti (entry[0].offset).
    first_tile_off = struct.unpack_from("<I", data, 0x24)[0]
    if first_tile_off < 0x2C or first_tile_off > len(data):
        raise FormatError(f"PIC4 ilk tile ofseti geçersiz: 0x{first_tile_off:X}")

    # Her 12 baytlık girdide: (coord_u32, offset_u32, size_u32)
    #   coord alt 16 bit = x (piksel, 0x0000, 0x00FF, 0x01FF, ...), üst 16 bit = y (piksel, 0x0000, 0x007F, 0x00FF, ...)
    n_entries = (first_tile_off - 0x20) // 12
    for i in range(n_entries):
        coord, toff, tsz = struct.unpack_from("<III", data, 0x20 + i * 12)
        if toff + 32 > len(data) or tsz < 32 or toff + tsz > len(data):
            continue
        tx = coord & 0xFFFF
        ty = (coord >> 16) & 0xFFFF
        flags_u16 = struct.unpack_from("<H", data, toff)[0]
        if (flags_u16 & 0xFF) == 2:
            # Sparse-rect (mask-strip) tile: 20 bayt başlık + rect tablosu + LZSS(palet + indeks + alfa)
            _tp, _na, _nb, _fhi, _x0, _y0, bw, bh, data_len = struct.unpack_from("<HHHHHHHH I", data, toff)
            if bw == 0 or bh == 0 or data_len == 0 or data_len > tsz:
                continue
            data_off = toff + tsz - data_len
            payload = data[data_off : data_off + data_len]
            stride = (bw + 3) & ~3
            half = stride * bh
            expected = 1024 + half * 2
            try:
                dec = lzss_decompress_4_12(payload, expected)
            except FormatError:
                continue
            if len(dec) < expected:
                continue
            pal = dec[:1024]
            p0 = dec[1024 : 1024 + half]
            p1 = dec[1024 + half : 1024 + half * 2]
            rgba = bytearray(bw * bh * 4)
            for y in range(bh):
                ro = y * stride
                oo = y * bw * 4
                for x in range(bw):
                    cidx = p0[ro + x] * 4
                    di = oo + x * 4
                    rgba[di] = pal[cidx + 2]
                    rgba[di + 1] = pal[cidx + 1]
                    rgba[di + 2] = pal[cidx]
                    rgba[di + 3] = p1[ro + x]
            tile_img = Image.frombytes("RGBA", (bw, bh), bytes(rgba))
            if tx < full_w and ty < full_h:
                canvas.alpha_composite(tile_img, (max(0, tx - 1), max(0, ty - 1)))
            continue

        flags, fmt, _x0, _y0, bw, bh, comp_len, _unk, tw, th, _zero = struct.unpack_from("<IIHHHHIIHHI", data, toff)
        if tw == 0 or th == 0 or bw < tw or bh < th:
            continue
        payload = data[toff + 32 : toff + 32 + comp_len]
        if (flags & 0xFF) == 3:
            stride = (bw + 3) & ~3
            expected = 1024 + stride * bh
            try:
                dec = lzss_decompress_4_12(payload, expected)
            except FormatError:
                dec = payload if len(payload) >= expected else b""
            if len(dec) >= expected:
                pal = dec[:1024]
                px = dec[1024:]
                ox = 1 if bw > tw else 0
                oy = 1 if bh > th else 0
                rgba = bytearray(tw * th * 4)
                for y in range(th):
                    ro = (y + oy) * stride + ox
                    oo = y * tw * 4
                    for x in range(tw):
                        cidx = px[ro + x] * 4
                        di = oo + x * 4
                        rgba[di] = pal[cidx + 2]
                        rgba[di + 1] = pal[cidx + 1]
                        rgba[di + 2] = pal[cidx]
                        rgba[di + 3] = pal[cidx + 3]
                tile_img = Image.frombytes("RGBA", (tw, th), bytes(rgba))
            else:
                continue
        elif (flags & 0xFF) == 4 or (fmt & 0xFFFF) == 4:
            expected = bw * bh * 4
            try:
                dec = lzss_decompress_4_12(payload, expected)
            except FormatError:
                dec = payload if len(payload) >= expected else b""
            if len(dec) >= expected:
                ox = 1 if bw > tw else 0
                oy = 1 if bh > th else 0
                full_t = Image.frombytes("RGBA", (bw, bh), dec[:expected])
                r, g, b, a = full_t.split()
                full_t = Image.merge("RGBA", (b, g, r, a))
                tile_img = full_t.crop((ox, oy, ox + tw, oy + th))
            else:
                continue
        else:
            continue

        if tx < full_w and ty < full_h:
            canvas.paste(tile_img, (tx, ty))

    return canvas


def _rgba_to_bgra_indexed(img: Image.Image) -> tuple[bytes, bytes]:
    """RGBA resmi 256-renkli BGRA palet (1024 bayt) + 8-bit piksel dizisine çevirir."""
    rgba = img.convert("RGBA")
    # Renk nicemleme (alfa dahil FASTOCTREE)
    q = rgba.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal_rgb = q.getpalette() or []
    # Her palet indeksinin ortalama alfasını hesapla
    raw_px = q.tobytes()
    raw_a = rgba.getchannel("A").tobytes()
    alpha_sum = [0] * 256
    alpha_cnt = [0] * 256
    for idx, a in zip(raw_px, raw_a):
        alpha_sum[idx] += a
        alpha_cnt[idx] += 1
    pal = bytearray(1024)
    for i in range(256):
        r = pal_rgb[i * 3] if i * 3 + 2 < len(pal_rgb) else 0
        g = pal_rgb[i * 3 + 1] if i * 3 + 2 < len(pal_rgb) else 0
        b = pal_rgb[i * 3 + 2] if i * 3 + 2 < len(pal_rgb) else 0
        a = (alpha_sum[i] // alpha_cnt[i]) if alpha_cnt[i] else 0
        pal[i * 4 : i * 4 + 4] = bytes((b, g, r, a))
    return bytes(pal), raw_px


def rebuild_txa4(orig_data: bytes, replacements: dict[str, Image.Image]) -> bytes:
    """TXA4 içindeki yalnızca `replacements`'ta verilen sprite'ları yenileyip yeniden kurar."""
    if not replacements:
        return orig_data
    entries = parse_txa4_entries(orig_data)
    if not entries:
        return orig_data

    # Başlık + giriş tablosu boyutunu koru (ilk sprite'ın başladığı ofset = entries[0].offset)
    hdr_end = entries[0].offset
    header_buf = bytearray(orig_data[:hdr_end])
    body = bytearray()

    pos = 0x1C
    max_ulen = 0
    for i, e in enumerate(entries):
        rep = replacements.get(e.name)
        if rep is not None:
            if rep.size != (e.width, e.height):
                rep = rep.resize((e.width, e.height), Image.Resampling.LANCZOS)
            pal, px = _rgba_to_bgra_indexed(rep)
            uncomp = pal + px
            packed = lzss_compress_4_12(uncomp)
            ulen = len(uncomp)
        else:
            packed = orig_data[e.offset : e.offset + e.comp_len]
            ulen = e.uncomp_len
        new_off = hdr_end + len(body)
        new_len = len(packed)
        body.extend(packed)
        if ulen > max_ulen:
            max_ulen = ulen
        if i == 0:
            first_len = struct.unpack_from("<I", header_buf, 0x20)[0]
            elen = 4 + first_len if 0x14 <= first_len <= 0x80 else 0x1C
            struct.pack_into("<III", header_buf, pos + 12, new_off, new_len, ulen)
            pos += elen
        else:
            elen = struct.unpack_from("<H", header_buf, pos)[0]
            struct.pack_into("<III", header_buf, pos + 8, new_off, new_len, ulen)
            pos += elen

    out = bytes(header_buf) + bytes(body)
    out = out[:0x08] + struct.pack("<I", len(out)) + out[0x0C:0x14] + struct.pack("<I", max_ulen) + out[0x18:]
    return out


def rebuild_pic4_from_image(orig_data: bytes, img: Image.Image) -> bytes:
    """PIC4 dosyasını aynı tile ızgarasını ve boyutunu koruyarak yeni RGBA resimle yeniden kurar."""
    if len(orig_data) < 0x20 or orig_data[:4] != PIC4_MAGIC:
        raise FormatError("Dosya geçerli bir PIC4 resmi değil.")
    ver, _fsz, cw, ch, full_w, full_h, bcnt, tbl_sz, hsh = struct.unpack_from("<IIHHHHIII", orig_data, 4)
    if img.size != (full_w, full_h):
        img = img.convert("RGBA").resize((full_w, full_h), Image.Resampling.LANCZOS)
    else:
        img = img.convert("RGBA")

    first_tile_off = struct.unpack_from("<I", orig_data, 0x24)[0]
    n_entries = (first_tile_off - 0x20) // 12
    table = bytearray(orig_data[0x20:first_tile_off])
    tiles_out = bytearray()

    for i in range(n_entries):
        coord, toff, tsz = struct.unpack_from("<III", orig_data, 0x20 + i * 12)
        tx = coord & 0xFFFF
        ty = (coord >> 16) & 0xFFFF
        flags, fmt, x0, y0, bw, bh, _comp_len, unk, tw, th, zero = struct.unpack_from("<IIHHHHIIHHI", orig_data, toff)
        ox = 1 if bw > tw else 0
        oy = 1 if bh > th else 0
        # 1-px border'lı kırpım (kenarları clamp et)
        crop_box = (max(0, tx - ox), max(0, ty - oy), min(full_w, tx + tw + ox), min(full_h, ty + th + oy))
        part = img.crop(crop_box)
        padded = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        paste_x = ox if tx >= ox else 0
        paste_y = oy if ty >= oy else 0
        padded.paste(part, (paste_x, paste_y))

        pal, px = _rgba_to_bgra_indexed(padded)
        stride = (bw + 3) & ~3
        if stride > bw:
            strided = bytearray(stride * bh)
            for y in range(bh):
                strided[y * stride : y * stride + bw] = px[y * bw : (y + 1) * bw]
            px_bytes = bytes(strided)
        else:
            px_bytes = px
        packed = lzss_compress_4_12(pal + px_bytes)
        new_toff = first_tile_off + len(tiles_out)
        thdr = struct.pack("<IIHHHHIIHHI", 3, fmt, x0, y0, bw, bh, len(packed), unk, tw, th, zero)
        tiles_out.extend(thdr)
        tiles_out.extend(packed)
        struct.pack_into("<II", table, i * 12 + 4, new_toff, len(thdr) + len(packed))

    total_sz = 0x20 + len(table) + len(tiles_out)
    hdr = struct.pack("<4sIIHHHHIII", PIC4_MAGIC, ver, total_sz, cw, ch, full_w, full_h, bcnt, tbl_sz, hsh)
    return hdr + bytes(table) + bytes(tiles_out)
