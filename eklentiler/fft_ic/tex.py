"""Switch NVN (Tegra X1) TEX doku çözücü/kodlayıcı ve grafik_temizleme entegrasyonu."""

from __future__ import annotations

import struct
from collections.abc import Callable, Collection
from pathlib import Path

from PIL import Image

from nxceviri.core.formats.derived import Derived, turkish_dir

TEX_MAGIC = b"TEX "
FMT_R8 = 0x0B
FMT_BC7 = 0x14
EN_UI_PREFIX = "resources_nx/release/master/ui/ffto/"


def _auto_block_height_log2(height_blocks: int) -> int:
    """Tegra X1 GOB yükseklik üssünü (0..4) blok yüksekliğinden kestirir."""
    gobs = (height_blocks + 7) // 8
    if gobs <= 1:
        return 0
    if gobs <= 2:
        return 1
    if gobs <= 4:
        return 2
    if gobs <= 8:
        return 3
    return 4


def deswizzle_tegra(
    data: bytes,
    width: int,
    height: int,
    bpp: int,
    block_height_log2: int | None = None,
) -> bytearray:
    """Tegra X1 block-linear (64x8 bayt GOB) yüzeyi doğrusal bayt dizisine çözer."""
    bh_log2 = _auto_block_height_log2(height) if block_height_log2 is None else block_height_log2
    bh = 1 << bh_log2
    gob_w = 64
    gob_h = 8
    pitch_gobs = (width * bpp + gob_w - 1) // gob_w
    out = bytearray(width * height * bpp)

    for y in range(height):
        by = y // (gob_h * bh)
        gy = (y // gob_h) % bh
        iy = y % gob_h
        row_out = y * width * bpp
        iy_part = ((iy >> 1) << 6) | ((iy & 1) << 4)
        for bx in range(pitch_gobs):
            gob_base = ((by * pitch_gobs + bx) * bh + gy) * 512
            x0 = bx * gob_w
            x1 = min(width * bpp, x0 + gob_w)
            for xb in range(x0, x1):
                ix = xb & 63
                off = gob_base + (((ix >> 5) << 8) | iy_part | (((ix >> 4) & 1) << 5) | (ix & 15))
                if off < len(data):
                    out[row_out + xb] = data[off]
    return out


def swizzle_tegra(
    linear: bytes,
    width: int,
    height: int,
    bpp: int,
    *,
    block_height_log2: int | None = None,
    total_size: int | None = None,
) -> bytearray:
    """Doğrusal bayt dizisini Tegra X1 block-linear biçimine swizzle eder."""
    bh_log2 = _auto_block_height_log2(height) if block_height_log2 is None else block_height_log2
    bh = 1 << bh_log2
    gob_w = 64
    gob_h = 8
    pitch_gobs = (width * bpp + gob_w - 1) // gob_w
    block_rows = (height + gob_h * bh - 1) // (gob_h * bh)
    needed = block_rows * pitch_gobs * bh * 512
    out = bytearray(max(needed, total_size or 0))

    for y in range(height):
        by = y // (gob_h * bh)
        gy = (y // gob_h) % bh
        iy = y % gob_h
        row_in = y * width * bpp
        iy_part = ((iy >> 1) << 6) | ((iy & 1) << 4)
        for bx in range(pitch_gobs):
            gob_base = ((by * pitch_gobs + bx) * bh + gy) * 512
            x0 = bx * gob_w
            x1 = min(width * bpp, x0 + gob_w)
            for xb in range(x0, x1):
                ix = xb & 63
                off = gob_base + (((ix >> 5) << 8) | iy_part | (((ix >> 4) & 1) << 5) | (ix & 15))
                if off < len(out):
                    out[off] = linear[row_in + xb]
    return out[:total_size] if total_size is not None else out


def _encode_bc7_mode6_block(pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Tek 4x4 RGBA bloğunu saf Python BC7 Mode 6 (16 bayt) olarak kodlar."""
    # En koyu ve en parlak iki uç nokta seç
    scored = sorted(pixels, key=lambda p: p[0] + p[1] + p[2] + p[3])
    c0 = scored[0]
    c1 = scored[-1]
    e0 = [v >> 1 for v in c0]
    e1 = [v >> 1 for v in c1]
    p0 = c0[0] & 1
    p1 = c1[0] & 1
    ep0 = [(e0[k] << 1) | p0 for k in range(4)]
    ep1 = [(e1[k] << 1) | p1 for k in range(4)]

    # 16 piksel için 4-bit (0..15) en yakın ağırlık indeksi
    weights = (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)
    idxs: list[int] = []
    for px in pixels:
        best_i = 0
        best_d = 1 << 30
        for wi, w in enumerate(weights):
            d = 0
            for ch in range(4):
                est = ((64 - w) * ep0[ch] + w * ep1[ch] + 32) >> 6
                diff = px[ch] - est
                d += diff * diff
            if d < best_d:
                best_d = d
                best_i = wi
        idxs.append(best_i)

    # Anchor (piksel 0) MSB'si 0 olmalı; gerekirse uç noktaları çevir
    if idxs[0] & 8:
        e0, e1 = e1, e0
        p0, p1 = p1, p0
        idxs = [15 - x for x in idxs]

    # Mode 6 bit yerleşimi (128 bit):
    # [0..6]: 0b1000000 (mode 6 = bit 6 set)
    # 4 kanal x (7-bit e0 + 7-bit e1) = 56 bit
    # p0 (1 bit), p1 (1 bit)
    # piksel 0 indeksi (3 bit), piksel 1..15 indeksleri (15 x 4 = 60 bit)
    bits = 1 << 6
    pos = 7
    for ch in range(4):
        bits |= (e0[ch] & 0x7F) << pos
        pos += 7
        bits |= (e1[ch] & 0x7F) << pos
        pos += 7
    bits |= (p0 & 1) << pos
    pos += 1
    bits |= (p1 & 1) << pos
    pos += 1
    bits |= (idxs[0] & 7) << pos
    pos += 3
    for i in range(1, 16):
        bits |= (idxs[i] & 0xF) << pos
        pos += 4
    return bits.to_bytes(16, "little")


def _encode_bc7(image: Image.Image) -> bytes:
    """RGBA görüntüyü BC7 (4x4 bloklar, 16 bayt/blok) olarak kodlar."""
    rgba = image.convert("RGBA")
    w, h = rgba.size
    try:
        import etcpak  # noqa: PLC0415  # type: ignore[import-not-found]

        params = etcpak.BC7CompressBlockParams()
        params.m_uber_level = 2
        return bytes(etcpak.compress_bc7(rgba.tobytes(), w, h, params))
    except ImportError:
        pass

    px = list(rgba.getdata())
    out = bytearray((w // 4) * (h // 4) * 16)
    pos = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            blk = [px[(by + r) * w + (bx + c)] for r in range(4) for c in range(4)]
            out[pos : pos + 16] = _encode_bc7_mode6_block(blk)
            pos += 16
    return bytes(out)


def decode_tex(data: bytes) -> Image.Image:
    """Switch TEX dosyasını Pillow Image nesnesine çözer (BC7 ve R8)."""
    if len(data) < 0x48 or data[:4] != TEX_MAGIC:
        raise ValueError("Geçersiz TEX başlığı.")
    fmt = data[6]
    w, h = struct.unpack_from("<HH", data, 0x32)
    data_off, data_sz = struct.unpack_from("<II", data, 0x38)
    raw = data[data_off : data_off + data_sz]

    if fmt == FMT_R8:
        lin = deswizzle_tegra(raw, w, h, 1)
        return Image.frombytes("L", (w, h), bytes(lin))
    if fmt == FMT_BC7:
        bw = (w + 3) // 4
        bh = (h + 3) // 4
        lin = deswizzle_tegra(raw, bw, bh, 16)
        img = Image.frombytes("RGBA", (bw * 4, bh * 4), bytes(lin), "bcn", 7)
        if img.size != (w, h):
            img = img.crop((0, 0, w, h))
        return img
    raise ValueError(f"Desteklenmeyen TEX biçimi: 0x{fmt:02x}")


def encode_tex(orig_data: bytes, image: Image.Image) -> bytes:
    """Türkçe PNG görüntüyü özgün TEX başlığını koruyarak BC7 + Tegra swizzle ile paketler."""
    if len(orig_data) < 0x48 or orig_data[:4] != TEX_MAGIC:
        raise ValueError("Geçersiz özgün TEX başlığı.")
    fmt = orig_data[6]
    w, h = struct.unpack_from("<HH", orig_data, 0x32)
    data_off, data_sz = struct.unpack_from("<II", orig_data, 0x38)

    if fmt != FMT_BC7:
        raise ValueError(f"Yalnızca BC7 (0x14) arayüz dokuları geri yazılabilir; gelen: 0x{fmt:02x}")

    rgba = image.convert("RGBA")
    if rgba.size != (w, h):
        rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)

    bw = (w + 3) // 4
    bh = (h + 3) // 4
    pad_w, pad_h = bw * 4, bh * 4
    if (pad_w, pad_h) != (w, h):
        canvas = Image.new("RGBA", (pad_w, pad_h), (0, 0, 0, 0))
        canvas.paste(rgba, (0, 0))
        rgba = canvas

    bc7_bytes = _encode_bc7(rgba)
    swizzled = swizzle_tegra(bc7_bytes, bw, bh, 16, total_size=data_sz)
    return orig_data[:data_off] + bytes(swizzled) + orig_data[data_off + data_sz :]


def flat_png_name(romfs_path: str) -> str:
    """RomFS UI .en.tex yolunu tek düz dosya adına dönüştürür."""
    rel = romfs_path[len(EN_UI_PREFIX) :] if romfs_path.startswith(EN_UI_PREFIX) else romfs_path
    rel = rel.replace("/texture/", "/")
    stem = rel[:-4] if rel.lower().endswith(".tex") else rel
    return stem.replace("/", "__") + ".png"


def list_en_ui_textures(files: Collection[str]) -> list[str]:
    return sorted(
        p for p in files if p.startswith(EN_UI_PREFIX) and p.lower().endswith(".en.tex")
    )


def export_graphics(
    read: Callable[[str], bytes],
    files: Collection[str],
    out_dir: Path,
) -> list[str]:
    """Enhanced UI İngilizce .en.tex dokularını tek düz grafik_temizleme/orijinal/ klasörüne PNG çıkarır."""
    orig_dir = out_dir / "orijinal"
    tr_dir = out_dir / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    exported: list[str] = []
    for romfs_path in list_en_ui_textures(files):
        raw = read(romfs_path)
        if len(raw) < 0x48 or raw[:4] != TEX_MAGIC or raw[6] != FMT_BC7:
            continue
        img = decode_tex(raw)
        name = flat_png_name(romfs_path)
        img.save(orig_dir / name)
        exported.append(name)
    return exported


def patch_graphics(
    read: Callable[[str], bytes],
    files: Collection[str],
    game_dir: Path | None,
) -> Derived:
    """grafik_temizleme/turkce/ klasöründe bulunan Türkçe PNG'leri özgün .en.tex biçimine kodlayıp moda ekler."""
    if game_dir is None:
        return Derived()
    tr_dir = turkish_dir(game_dir / "grafik_temizleme")
    if tr_dir is None:
        return Derived()

    patched_files: dict[str, bytes] = {}
    for romfs_path in list_en_ui_textures(files):
        png_path = tr_dir / flat_png_name(romfs_path)
        if not png_path.is_file():
            continue
        orig = read(romfs_path)
        with Image.open(png_path) as img:
            patched_files[romfs_path] = encode_tex(orig, img)
    return Derived(files=patched_files)
