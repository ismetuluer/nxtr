"""CLANNAD grafik arşivleri (PARTS, PARTS2, SYSCG, EVENTCG, OTHCG) çözücü ve geri yazıcı.

Desteklenen LucaSystem görüntü biçimleri:
- CZ0: sıkıştırılmamış ham RGBA / 8-bit paletli
- CZ1: 16-bit LE LZW (sözlük 257'den başlar), 8-bit paletli veya 32-bit RGBA
- CZ3: 16-bit LE LZW + `colorblock` şerit satır-farkı (line-diff), 32-bit RGBA
- PNG: ham PNG dosyaları

Tüm yazılı görseller tek bir `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne
`<PAK>__<AD_VEYA_ID>.png` adıyla çıkarılır; kullanıcı Türkçeleştirdiklerini aynı adla
`turkce/` klasörüne koyar ve dışa aktarma yalnızca değişenleri ilgili `.PAK` dosyasına geri yazar.
"""

from __future__ import annotations

import io
import json
import struct
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from nxceviri.core.formats.base import FormatError
from nxceviri.core.formats.derived import Derived, turkish_dir

_DIR = Path(__file__).resolve().parent
_CZ0_MAGIC = b"CZ0\x00"
_CZ1_MAGIC = b"CZ1\x00"
_CZ3_MAGIC = b"CZ3\x00"
_PNG_MAGIC = b"\x89PNG"
_MAX_DICT_16 = 0xFFFF
_SAFE_BLOCK_CODES_16 = 65_000  # Oyun 0x10000'lük sözlükte taşmaması için güvenli blok sınırı


@dataclass(frozen=True)
class GenericPakHeader:
    header_size: int
    count: int
    id_start: int
    block_size: int
    table_offset: int
    raw_header: bytes
    entries: tuple[tuple[int, int], ...]  # (byte_offset, size)


def parse_generic_pak_header(hdr: bytes) -> GenericPakHeader:
    """Tüm LucaSystem `.PAK` bayrak varyantlarını (`flag0 = 0, 1, 2, 3`) ayrıştırır."""
    if len(hdr) < 0x28:
        raise FormatError("PAK başlığı çok kısa.")
    header_size, count, id_start, block_size = struct.unpack_from("<4I", hdr, 0)
    if block_size == 0 or header_size < 0x28 or header_size > len(hdr):
        raise FormatError("Geçersiz PAK başlığı.")
    f0 = hdr[0x20]
    tbl_off = 0x28
    if f0 != 0:
        target_blk = header_size // block_size
        found = None
        for off in range(0x28, min(0x80, header_size - 4), 4):
            if struct.unpack_from("<I", hdr, off)[0] == target_blk:
                found = off
                break
        tbl_off = found if found is not None else (0x28 + f0 * 4)

    if tbl_off + count * 8 > header_size:
        raise FormatError("PAK girdi tablosu başlık boyutunu aşıyor.")
    entries = tuple(
        (off_blk * block_size, sz)
        for off_blk, sz in (struct.unpack_from("<2I", hdr, tbl_off + i * 8) for i in range(count))
    )
    return GenericPakHeader(
        header_size=header_size,
        count=count,
        id_start=id_start,
        block_size=block_size,
        table_offset=tbl_off,
        raw_header=hdr[:header_size],
        entries=entries,
    )


def rebuild_generic_pak(pak_bytes: bytes, replacements: dict[int, bytes]) -> bytes:
    """Mevcut PAK başlığını bayt düzeyinde koruyarak yalnızca değişen indeksleri yeniden paketler."""
    if not replacements:
        return pak_bytes
    header_size = struct.unpack_from("<I", pak_bytes, 0)[0]
    hdr = parse_generic_pak_header(pak_bytes[:header_size])
    blk = hdr.block_size

    out = bytearray(hdr.raw_header)
    cur_off = hdr.header_size
    for i, (orig_off, orig_sz) in enumerate(hdr.entries):
        blob = replacements.get(i)
        if blob is None:
            blob = pak_bytes[orig_off : orig_off + orig_sz] if orig_sz > 0 else b""
        if len(blob) == 0:
            struct.pack_into("<2I", out, hdr.table_offset + i * 8, 0, 0)
            continue
        struct.pack_into("<2I", out, hdr.table_offset + i * 8, cur_off // blk, len(blob))
        out.extend(blob)
        rem = len(blob) % blk
        if rem:
            out.extend(b"\x00" * (blk - rem))
        cur_off = len(out)
    return bytes(out)


def lzw16_decompress(data: bytes) -> bytes:
    """LucaSystem CZ1/CZ3 16-bit LE LZW açıcı (sözlük 257'den başlar)."""
    n = len(data) // 2
    if n == 0:
        return b""
    codes = struct.unpack_from(f"<{n}H", data, 0)
    prev_arr = [-1] * 257
    byte_arr = [*list(range(256)), 0]
    out = bytearray()
    prev_code = codes[0]
    if prev_code > 255:
        raise FormatError(f"CZ1/CZ3 ilk LZW kodu geçersiz: {prev_code}")
    out.append(prev_code)
    first_byte = prev_code
    for code in codes[1:]:
        tlen = len(byte_arr)
        stack = bytearray()
        if code < tlen:
            c = code
            while c >= 256:
                stack.append(byte_arr[c])
                c = prev_arr[c]
            stack.append(c)
            first_byte = c
        elif code == tlen:
            stack.append(first_byte)
            c = prev_code
            while c >= 256:
                stack.append(byte_arr[c])
                c = prev_arr[c]
            stack.append(c)
            first_byte = c
        else:
            raise FormatError(f"CZ1/CZ3 geçersiz LZW kodu: {code} >= {tlen}")
        stack.reverse()
        out.extend(stack)
        if tlen <= _MAX_DICT_16:
            prev_arr.append(prev_code)
            byte_arr.append(first_byte)
        prev_code = code
    return bytes(out)


def lzw16_compress_blocks(data: bytes, *, max_codes: int = _SAFE_BLOCK_CODES_16) -> list[tuple[bytes, int]]:
    """Veriyi her blokta en fazla `max_codes` (<= 65000) u16 kod olacak şekilde LZW bloklarına böler.

    Oyun motorunun 16-bit LZW açıcısı blok başına 0x10000 elemanlık sabit sözlük kullanır;
    sözlük dolmadan bloğu kapatıp yeni blok açmak bellek taşmasını önler.
    """
    if not data:
        return []
    blocks: list[tuple[bytes, int]] = []
    pos = 0
    n = len(data)
    while pos < n:
        block_start = pos
        codes: list[int] = []
        table: dict[int, int] = {}
        next_code = 257
        prev_code = data[pos]
        pos += 1
        while pos < n:
            b = data[pos]
            pair = (prev_code << 8) | b
            hit = table.get(pair)
            if hit is not None:
                prev_code = hit
                pos += 1
            else:
                codes.append(prev_code)
                if len(codes) >= max_codes:
                    prev_code = -1
                    break
                if next_code <= _MAX_DICT_16:
                    table[pair] = next_code
                    next_code += 1
                prev_code = b
                pos += 1
        if prev_code != -1:
            codes.append(prev_code)
        blocks.append((struct.pack(f"<{len(codes)}H", *codes), pos - block_start))
    return blocks


def _undo_line_diff(raw: bytes, width: int, height: int, bpp: int, colorblock: int) -> bytes:
    stride = width * (bpp // 8)
    block_h = (height + colorblock - 1) // colorblock if colorblock > 0 else height
    out = bytearray(raw)
    for y in range(height):
        if y % block_h == 0:
            continue
        cur = y * stride
        prev = (y - 1) * stride
        for x in range(stride):
            out[cur + x] = (out[cur + x] + out[prev + x]) & 0xFF
    return bytes(out)


def _apply_line_diff(raw: bytes, width: int, height: int, bpp: int, colorblock: int) -> bytes:
    stride = width * (bpp // 8)
    block_h = (height + colorblock - 1) // colorblock if colorblock > 0 else height
    out = bytearray(raw)
    for y in range(height - 1, -1, -1):
        if y % block_h == 0:
            continue
        cur = y * stride
        prev = (y - 1) * stride
        for x in range(stride):
            out[cur + x] = (raw[cur + x] - raw[prev + x]) & 0xFF
    return bytes(out)


def _indexed_to_rgba(indices: bytes, palette_rgba: bytes, width: int, height: int) -> Image.Image:
    pal = [palette_rgba[i * 4 : i * 4 + 4] for i in range(256)]
    rgba = bytearray(width * height * 4)
    for idx, p in enumerate(indices):
        rgba[idx * 4 : idx * 4 + 4] = pal[p]
    return Image.frombytes("RGBA", (width, height), bytes(rgba))


def _rgba_to_indexed(img: Image.Image, palette_rgba: bytes) -> bytes:
    # Palet eşleme (RGB + Alfa en yakın komşu, önbellekli)
    pal = [
        (palette_rgba[i * 4], palette_rgba[i * 4 + 1], palette_rgba[i * 4 + 2], palette_rgba[i * 4 + 3])
        for i in range(256)
    ]
    cache: dict[tuple[int, int, int, int], int] = {}
    out = bytearray()
    raw_rgba = img.convert("RGBA").tobytes()
    for off in range(0, len(raw_rgba), 4):
        px = (raw_rgba[off], raw_rgba[off + 1], raw_rgba[off + 2], raw_rgba[off + 3])
        hit = cache.get(px)
        if hit is None:
            r, g, b, a = px
            best_i = 0
            best_d = 1 << 30
            for i, (pr, pg, pb, pa) in enumerate(pal):
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2 + (a - pa) ** 2 * 2
                if d < best_d:
                    best_d = d
                    best_i = i
                    if d == 0:
                        break
            cache[px] = best_i
            hit = best_i
        out.append(hit)
    return bytes(out)


def decode_image(blob: bytes) -> Image.Image:
    """CZ0, CZ1, CZ3 veya PNG verisini RGBA Pillow görüntüsüne çözer."""
    if blob.startswith(_PNG_MAGIC):
        return Image.open(io.BytesIO(blob)).convert("RGBA")
    if len(blob) < 16 or blob[:4] not in (_CZ0_MAGIC, _CZ1_MAGIC, _CZ3_MAGIC):
        raise FormatError(f"Desteklenmeyen görüntü biçimi: {blob[:4]!r}")

    magic = blob[:4]
    hlen, w, h, bpp, colorblock = struct.unpack_from("<IHHHH", blob, 4)
    if magic == _CZ0_MAGIC:
        if bpp == 32:
            raw = blob[hlen : hlen + w * h * 4]
            return Image.frombytes("RGBA", (w, h), raw)
        if bpp == 8:
            pal = blob[hlen : hlen + 1024]
            raw = blob[hlen + 1024 : hlen + 1024 + w * h]
            return _indexed_to_rgba(raw, pal, w, h)
        raise FormatError(f"Desteklenmeyen CZ0 bpp: {bpp}")

    pal = blob[hlen : hlen + 1024] if bpp == 8 else b""
    pos = hlen + (1024 if bpp == 8 else 0)
    bc = struct.unpack_from("<I", blob, pos)[0]
    pos += 4
    specs = [struct.unpack_from("<2I", blob, pos + j * 8) for j in range(bc)]
    pos += bc * 8
    raw_buf = bytearray()
    for csz_u16, _rsz in specs:
        raw_buf.extend(lzw16_decompress(blob[pos : pos + csz_u16 * 2]))
        pos += csz_u16 * 2
    raw = bytes(raw_buf)
    if magic == _CZ3_MAGIC:
        raw = _undo_line_diff(raw, w, h, bpp, colorblock)
    if bpp == 32:
        return Image.frombytes("RGBA", (w, h), raw)
    if bpp == 8:
        return _indexed_to_rgba(raw, pal, w, h)
    raise FormatError(f"Desteklenmeyen CZ1/CZ3 bpp: {bpp}")


def encode_image(orig_blob: bytes, img: Image.Image) -> bytes:
    """Düzenlenmiş PNG görüntüsünü özgün CZ0/CZ1/CZ3/PNG biçimine geri kodlar."""
    if orig_blob.startswith(_PNG_MAGIC):
        buf = io.BytesIO()
        img.convert("RGBA").save(buf, format="PNG")
        return buf.getvalue()

    magic = orig_blob[:4]
    hlen, w, h, bpp, colorblock = struct.unpack_from("<IHHHH", orig_blob, 4)
    rgba = img.convert("RGBA")
    if rgba.size != (w, h):
        rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)

    header = orig_blob[:hlen]
    if bpp == 8:
        pal = orig_blob[hlen : hlen + 1024]
        raw = _rgba_to_indexed(rgba, pal)
    elif bpp == 32:
        pal = b""
        raw = rgba.tobytes()
    else:
        raise FormatError(f"Desteklenmeyen bpp: {bpp}")

    if magic == _CZ0_MAGIC:
        return header + pal + raw

    if magic == _CZ3_MAGIC:
        raw = _apply_line_diff(raw, w, h, bpp, colorblock)

    # 16-bit LZW blokları: her blokta en fazla 65000 u16 kod (oyun sözlüğü 65536'da taşmaz)
    blocks = lzw16_compress_blocks(raw)

    table = bytearray(struct.pack("<I", len(blocks)))
    for comp, rsz in blocks:
        table.extend(struct.pack("<2I", len(comp) // 2, rsz))
    return header + pal + bytes(table) + b"".join(comp for comp, _ in blocks)


def load_graphic_targets() -> dict[str, list[dict[str, Any]]]:
    path = _DIR / "graphic_targets.json"
    if not path.is_file():
        return {}
    raw: dict[str, list[dict[str, Any]]] = json.loads(path.read_text(encoding="utf-8"))
    return raw


def target_filename(pak_name: str, label: str) -> str:
    stem = Path(pak_name).stem.upper()
    return f"{stem}__{label}.png"


def _write_readme(folder: Path, count: int) -> None:
    text = (
        "CLANNAD Türkçe Grafik Klasörü\n"
        "==============================\n\n"
        f"- orijinal/: Oyundan çıkarılmış {count} özgün yazılı görsel (DEĞİŞTİRMEYİN).\n"
        "- turkce/:   Türkçeleştirdiğiniz görselleri AYNI ADLA buraya koyun.\n\n"
        "Dışa Aktar çalıştırıldığında yalnızca turkce/ içinde orijinalinden farklı olan\n"
        "PNG'ler otomatik olarak ilgili PAK dosyasına (PARTS/PARTS2/SYSCG/EVENTCG/OTHCG)\n"
        "özgün biçimiyle geri yazılır.\n"
    )
    (folder / "OKUBENI.txt").write_text(text, encoding="utf-8")


def export_originals(reader: Any, files: Collection[str], folder: Path) -> list[str]:
    """Tüm yazılı görselleri tek bir `<folder>/orijinal/` klasörüne PNG olarak çıkarır."""
    orig_dir = folder / "orijinal"
    orig_dir.mkdir(parents=True, exist_ok=True)
    (folder / "turkce").mkdir(parents=True, exist_ok=True)

    targets = load_graphic_targets()
    available = {f.replace("\\", "/").upper(): f for f in files}
    exported: list[str] = []

    for pak_name, items in targets.items():
        real_path = available.get(pak_name.upper())
        if real_path is None:
            continue
        pak_bytes = reader.read(real_path) if hasattr(reader, "read") else reader(real_path)
        hsz = struct.unpack_from("<I", pak_bytes, 0)[0]
        hdr = parse_generic_pak_header(pak_bytes[:hsz])
        for item in items:
            idx = int(item["index"])
            label = str(item["label"])
            if idx >= hdr.count:
                continue
            off, sz = hdr.entries[idx]
            if sz == 0:
                continue
            blob = pak_bytes[off : off + sz]
            img = decode_image(blob)
            fname = target_filename(pak_name, label)
            img.save(orig_dir / fname, format="PNG")
            exported.append(fname)

    _write_readme(folder, len(exported))
    return exported


def patch_graphics(
    read: Callable[[str], bytes],
    files: Collection[str],
    game_dir: Path | None,
) -> Derived:
    """`grafik_temizleme/turkce/` içindeki değişen PNG'leri ilgili PAK arşivlerine geri yazar."""
    out = Derived()
    if game_dir is None:
        return out
    folder = game_dir / "grafik_temizleme"
    tr_dir = turkish_dir(folder)
    if not tr_dir.is_dir():
        return out

    tr_pngs = {p.name: p for p in tr_dir.iterdir() if p.suffix.lower() == ".png"}
    if not tr_pngs:
        return out

    targets = load_graphic_targets()
    available = {f.replace("\\", "/").upper(): f for f in files}
    orig_dir = folder / "orijinal"
    total_replaced = 0

    for pak_name, items in targets.items():
        matched: list[tuple[int, Path, Path]] = []
        for item in items:
            fname = target_filename(pak_name, str(item["label"]))
            if fname in tr_pngs:
                matched.append((int(item["index"]), tr_pngs[fname], orig_dir / fname))
        if not matched:
            continue
        real_path = available.get(pak_name.upper())
        if real_path is None:
            continue

        pak_bytes = read(real_path)
        hsz = struct.unpack_from("<I", pak_bytes, 0)[0]
        hdr = parse_generic_pak_header(pak_bytes[:hsz])
        replacements: dict[int, bytes] = {}
        for idx, tr_path, orig_path in matched:
            off, sz = hdr.entries[idx]
            if sz == 0:
                continue
            orig_blob = pak_bytes[off : off + sz]
            tr_img = Image.open(tr_path).convert("RGBA")
            if orig_path.is_file():
                orig_img = Image.open(orig_path).convert("RGBA")
                if orig_img.size == tr_img.size and orig_img.tobytes() == tr_img.tobytes():
                    continue
            replacements[idx] = encode_image(orig_blob, tr_img)

        if replacements:
            out.files[real_path] = rebuild_generic_pak(pak_bytes, replacements)
            total_replaced += len(replacements)
            out.notes.append(f"{real_path}: {len(replacements)} Türkçe görsel yerleştirildi.")

    if total_replaced:
        out.notes.append(f"Toplam {total_replaced} görsel moda eklendi.")
    return out
