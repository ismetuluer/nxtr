"""KINGDOM HEARTS HD 1.5+2.5 ReMIX grafik çıkarma ve geri yerleştirme modülü.

`Mare.hed` ve `SettingMenu.hed` içindeki İngilizce (`uk/tim2/...`) başlık, menü ve arayüz
TIM2 / PNG dokularını tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG olarak
çıkarır; kullanıcının `grafik_temizleme/turkce/` klasörüne koyduğu değişmiş PNG'leri aynı
biçimde ve boyutta geri yazar.
"""

from __future__ import annotations

import hashlib
import struct
from collections.abc import Callable, Iterable
from io import BytesIO
from pathlib import Path

from PIL import Image

from nxceviri.core.formats.base import FormatError

from . import font as kh_font

FOLDER_NAME = "grafik_temizleme"
L2D_MAGIC = b"L2D@"
IMGD_MAGIC = b"IMGD"
IMGZ_MAGIC = b"IMGZ"
DDS_MAGIC = b"DDS "
_MIN_L2D_DIM = 32


def find_imgz_slices(imgz_data: bytes) -> list[tuple[int, int]]:
    """`IMGZ` kapsayıcısındaki her `IMGD` diliminin `(ofset, boyut)` listesini döndürür."""
    if len(imgz_data) < 16 or not imgz_data.startswith(IMGZ_MAGIC):
        return []
    _ver, off0, cnt = struct.unpack_from("<III", imgz_data, 4)
    if cnt == 0 or cnt > 256 or off0 + cnt * 8 > len(imgz_data):
        return []
    slices: list[tuple[int, int]] = []
    for i in range(cnt):
        off, sz = struct.unpack_from("<II", imgz_data, off0 + i * 8)
        if sz >= 64 and off + sz <= len(imgz_data) and imgz_data[off : off + 4] == IMGD_MAGIC:
            slices.append((off, sz))
    return slices


def parse_imgd_to_rgba(raw: bytes) -> Image.Image:
    """Re:CoM 32-bit `IMGD` (fmt=0x13) görüntüsünü RGBA Pillow görseline çevirir."""
    if len(raw) < 64 or not raw.startswith(IMGD_MAGIC):
        raise FormatError("Geçersiz IMGD başlığı.")
    poff, psz, _coff, csz = struct.unpack_from("<IIII", raw, 8)
    w, h = struct.unpack_from("<HH", raw, 0x1C)
    fmt, = struct.unpack_from("<H", raw, 0x32)
    if fmt != 0x13 or csz != 0 or psz != w * h * 4 or poff + psz > len(raw):
        raise FormatError(f"Desteklenmeyen IMGD biçimi: {w}x{h} fmt={fmt:#x} csz={csz}")
    px = raw[poff : poff + psz]
    img = Image.frombytes("RGBA", (w, h), px)
    max_a = max(px[3::4]) if px else 0
    if 0 < max_a <= 128:
        r, g, b, a = img.split()
        a = a.point(lambda v: 255 if v >= 128 else v * 2)
        img = Image.merge("RGBA", (r, g, b, a))
    return img


def encode_imgd_from_rgba(orig_imgd: bytes, img: Image.Image) -> bytes:
    """Özgün 64 baytlık `IMGD` başlığını ve PS2 alfa aralığını koruyarak RGBA görseli geri yazar."""
    if len(orig_imgd) < 64 or not orig_imgd.startswith(IMGD_MAGIC):
        raise FormatError("Geçersiz IMGD başlığı.")
    poff, psz, _coff, csz = struct.unpack_from("<IIII", orig_imgd, 8)
    w, h = struct.unpack_from("<HH", orig_imgd, 0x1C)
    fmt, = struct.unpack_from("<H", orig_imgd, 0x32)
    if fmt != 0x13 or csz != 0 or psz != w * h * 4 or poff + psz > len(orig_imgd):
        raise FormatError(f"Geri yazım için desteklenmeyen IMGD biçimi: fmt={fmt:#x}")
    rgba = img.convert("RGBA")
    if rgba.size != (w, h):
        rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)
    orig_px = orig_imgd[poff : poff + psz]
    max_a = max(orig_px[3::4]) if orig_px else 0
    if 0 < max_a <= 128:
        r, g, b, a = rgba.split()
        a = a.point(lambda v: 128 if v >= 255 else (v * 128) // 255)
        rgba = Image.merge("RGBA", (r, g, b, a))
    buf = bytearray(orig_imgd)
    buf[poff : poff + psz] = rgba.tobytes()
    return bytes(buf)


def parse_dds_to_rgba(raw: bytes) -> Image.Image:
    """DDS dosyasını RGBA Pillow görseline çevirir (32-bit BGRA/RGBA hızlı yol + Pillow DXT yedek)."""
    if len(raw) < 128 or not raw.startswith(DDS_MAGIC):
        raise FormatError("Geçersiz DDS başlığı.")
    h, w = struct.unpack_from("<II", raw, 12)
    pf_flags, fourcc, bpp, r_m, g_m, b_m, a_m = struct.unpack_from("<7I", raw, 80)
    if fourcc == 0 and bpp == 32 and len(raw) >= 128 + w * h * 4:
        px = raw[128 : 128 + w * h * 4]
        if r_m == 0x00FF0000 and g_m == 0x0000FF00 and b_m == 0x000000FF:
            return Image.frombytes("RGBA", (w, h), px, "raw", "BGRA")
        return Image.frombytes("RGBA", (w, h), px, "raw", "RGBA")
    return Image.open(BytesIO(raw)).convert("RGBA")


def encode_dds_from_rgba(orig_dds: bytes, img: Image.Image) -> bytes:
    """Özgün sıkıştırılmamış 32-bit DDS başlığını koruyarak RGBA görüntüyü DDS'ye geri kodlar."""
    if len(orig_dds) < 128 or not orig_dds.startswith(DDS_MAGIC):
        raise FormatError("Geçersiz DDS başlığı.")
    h, w = struct.unpack_from("<II", orig_dds, 12)
    _pf_flags, fourcc, bpp, r_m, g_m, b_m, _a_m = struct.unpack_from("<7I", orig_dds, 80)
    if fourcc != 0 or bpp != 32:
        raise FormatError(f"Geri yazım için yalnızca sıkıştırılmamış 32-bit DDS desteklenir (4cc={fourcc:#x}, bpp={bpp}).")
    rgba = img.convert("RGBA")
    if rgba.size != (w, h):
        rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)
    if r_m == 0x00FF0000 and g_m == 0x0000FF00 and b_m == 0x000000FF:
        r, g, b, a = rgba.split()
        raw_px = Image.merge("RGBA", (b, g, r, a)).tobytes()
    else:
        raw_px = rgba.tobytes()
    # Özgün Switch 128 baytlık başlığı koru (gerekirse 0x1007 tek-mip hizalaması)
    hdr = bytearray(orig_dds[:128])
    return bytes(hdr) + raw_px + orig_dds[128 + w * h * 4 :]


def find_l2d_tim2_slices(l2d_data: bytes) -> list[tuple[int, int]]:
    """`L2D@` arayüz dosyasındaki gömülü `TIM2` bloklarının `(ofset, boyut)` listesini döndürür."""
    if not l2d_data.startswith(L2D_MAGIC):
        return []
    slices: list[tuple[int, int]] = []
    pos = 4
    n = len(l2d_data)
    while True:
        off = l2d_data.find(kh_font.TIM2_MAGIC, pos)
        if off < 0 or off + 64 > n:
            break
        if l2d_data[off + 4] == 4 and l2d_data[off + 5] in (0, 1):
            cnt, = struct.unpack_from("<H", l2d_data, off + 6)
            if 1 <= cnt <= 16:
                hdr_len = 128 if l2d_data[off + 5] == 1 else 16
                if off + hdr_len + 48 <= n:
                    tot_sz, = struct.unpack_from("<I", l2d_data, off + hdr_len)
                    full_sz = hdr_len + tot_sz
                    if tot_sz >= 48 and off + full_sz <= n:
                        slices.append((off, full_sz))
                        pos = off + full_sz
                        continue
        pos = off + 4
    return slices

# Başlık/menü yazılı görsel adayları (Mare.hed içinde bilinen İngilizce dokular)
KNOWN_UI_GRAPHICS = (
    "uk/tim2/title/title_khfm.tm2",
    "uk/tim2/title/title_recom.tm2",
    "uk/tim2/title/title_days.tm2",
    "uk/tim2/title/title_kh2.tm2",
    "uk/tim2/title/title_bbs.tm2",
    "uk/tim2/title/title_recoded.tm2",
)


def encode_tim2_from_rgba(orig_tm2: bytes, img: Image.Image) -> bytes:
    """Özgün TIM2 başlığını ve piksel biçimini koruyarak RGBA görüntüyü TIM2'ye kodlar."""
    t = kh_font.parse_tim2(orig_tm2)
    rgba = img.convert("RGBA")
    if rgba.size != (t.width, t.height):
        rgba = rgba.resize((t.width, t.height), Image.Resampling.LANCZOS)
    raw = rgba.tobytes()
    if t.itype == 3:
        # PS2 0..128 alfa aralığını koru (özgün doku 0..128 ise, Pillow C-hızında)
        max_a = max(t.pixels[3::4]) if t.pixels else 0
        if 0 < max_a <= 128:
            r, g, b, a = rgba.split()
            a = a.point(lambda v: 128 if v >= 255 else (v * 128) // 255)
            t.pixels = bytearray(Image.merge("RGBA", (r, g, b, a)).tobytes())
        else:
            t.pixels = bytearray(raw)
        return t.to_bytes()
    if t.itype == 2:
        t.pixels = bytearray(rgba.convert("RGB").tobytes())
        return t.to_bytes()
    raise FormatError(f"Geri yazım için desteklenmeyen TIM2 biçimi: itype={t.itype}")


def export_originals(
    read: Callable[[str], bytes],
    files: Iterable[str],
    folder: Path,
) -> list[str]:
    """İngilizce/ortak UI TIM2, PNG ve L2D@ içindeki gömülü TIM2 dokularını `orijinal/` klasörüne çıkarır."""
    orig_dir = folder / "orijinal"
    tr_dir = folder / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    exported: list[str] = []
    seen_hash: set[str] = set()
    for path in sorted(files):
        low = path.lower()
        if not (low.endswith(".tm2") or low.endswith(".png") or low.endswith(".l2d")):
            continue
        # Font atlaslarını ve İngilizce dışındaki dil klasörlerini atla
        if "/font/" in low:
            continue
        if any(f">{lang}/" in low or low.startswith(f"{lang}/") for lang in ("fr", "gr", "it", "sp", "jp")):
            continue
        # Bilinmeyen dilsiz .l2d dosyalarını (SettingMenu'de fr/gr/it/sp/jp kopyaları) atla, yalnızca uk/l2d çıkar
        if low.endswith(".l2d") and ">uk/" not in low and not low.startswith("uk/"):
            continue
        try:
            raw = read(path)
        except Exception:
            continue

        if raw[:4] == L2D_MAGIC:
            base_flat = path.replace(">", "__").replace("/", "_")
            if base_flat.lower().endswith(".l2d"):
                base_flat = base_flat[:-4]
            for idx, (off, sz) in enumerate(find_l2d_tim2_slices(raw)):
                try:
                    t = kh_font.parse_tim2(raw[off : off + sz])
                    if t.width < _MIN_L2D_DIM or t.height < _MIN_L2D_DIM:
                        continue
                    img = t.to_rgba()
                except Exception:
                    continue
                digest = hashlib.sha1(img.tobytes()).hexdigest()
                if digest in seen_hash:
                    continue
                seen_hash.add(digest)
                flat = f"{base_flat}__tex{idx:02d}.png"
                img.save(orig_dir / flat, "PNG")
                exported.append(flat)
            continue

        try:
            if raw[:4] == kh_font.TIM2_MAGIC:
                img = kh_font.parse_tim2(raw).to_rgba()
            elif raw[:8] == b"\x89PNG\r\n\x1a\n":
                img = Image.open(BytesIO(raw)).convert("RGBA")
            else:
                continue
        except Exception:
            continue

        digest = hashlib.sha1(img.tobytes()).hexdigest()
        if digest in seen_hash:
            continue
        seen_hash.add(digest)

        # Tek düz dosya adı: arşiv__üye.png
        flat = path.replace(">", "__").replace("/", "_")
        if flat.lower().endswith(".tm2"):
            flat = flat[:-4] + ".png"
        elif not flat.lower().endswith(".png"):
            flat += ".png"
        img.save(orig_dir / flat, "PNG")
        exported.append(flat)
    return exported


def collect_turkish_patches(
    read: Callable[[str], bytes],
    files: Iterable[str],
    tr_dir: Path,
) -> dict[str, bytes]:
    """`grafik_temizleme/turkce/` klasöründeki değişmiş PNG'leri özgün TIM2/PNG/L2D@ biçiminde geri kodlar."""
    if not tr_dir.is_dir():
        return {}
    orig_dir = tr_dir.parent / "orijinal"
    patches: dict[str, bytes] = {}
    for path in sorted(files):
        low = path.lower()
        if not (low.endswith(".tm2") or low.endswith(".png") or low.endswith(".l2d")) or "/font/" in low:
            continue
        if low.endswith(".l2d"):
            base_flat = path.replace(">", "__").replace("/", "_")[:-4]
            candidates = sorted(tr_dir.glob(f"{base_flat}__tex*.png"))
            if not candidates:
                continue
            raw = read(path)
            if not raw.startswith(L2D_MAGIC):
                continue
            slices = find_l2d_tim2_slices(raw)
            buf = bytearray(raw)
            changed = False
            for idx, (off, sz) in enumerate(slices):
                flat = f"{base_flat}__tex{idx:02d}.png"
                tr_file = tr_dir / flat
                if not tr_file.is_file():
                    continue
                tr_img = Image.open(tr_file).convert("RGBA")
                orig_file = orig_dir / flat
                if orig_file.is_file():
                    orig_img = Image.open(orig_file).convert("RGBA")
                    if tr_img.size == orig_img.size and tr_img.tobytes() == orig_img.tobytes():
                        continue
                new_tm2 = encode_tim2_from_rgba(raw[off : off + sz], tr_img)
                if len(new_tm2) != sz:
                    raise FormatError(f"L2D gömülü TIM2 boyutu değişti: {flat} ({len(new_tm2)} != {sz})")
                buf[off : off + sz] = new_tm2
                changed = True
            if changed:
                patches[path] = bytes(buf)
            continue

        flat = path.replace(">", "__").replace("/", "_")
        if flat.lower().endswith(".tm2"):
            flat = flat[:-4] + ".png"
        tr_file = tr_dir / flat
        if not tr_file.is_file():
            continue
        tr_img = Image.open(tr_file).convert("RGBA")
        orig_file = orig_dir / flat
        if orig_file.is_file():
            orig_img = Image.open(orig_file).convert("RGBA")
            if tr_img.size == orig_img.size and tr_img.tobytes() == orig_img.tobytes():
                continue
        raw = read(path)
        if raw[:4] == kh_font.TIM2_MAGIC:
            patches[path] = encode_tim2_from_rgba(raw, tr_img)
        elif raw[:8] == b"\x89PNG\r\n\x1a\n":
            patches[path] = tr_file.read_bytes()
    return patches
