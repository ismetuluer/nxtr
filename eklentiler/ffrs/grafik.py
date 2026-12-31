"""FINAL FANTASY RESONANCE yazılı grafik çıkarıcısı (UE5 IoStore Texture2D → PNG).

`FFRS/Content/L10N/en/UI/Textures/` altındaki 52 yerelleştirilmiş İngilizce doku
(`T_Btl_Logo_Break`, `T_Btl_Logo_FullBreak`, `T_404031_message_01`, 49 `T_Tutorial_*`)
ve `FFRS/Content/UI/Textures/Title/T_Splash001..005` dokuları tek düz
`grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarılır.
"""

from __future__ import annotations

import struct
from collections.abc import Collection
from pathlib import Path
from typing import Any

from PIL import Image

from .iostore import IoStoreReader, build_patch_iostore

UTOC_PATH = "FFRS/Content/Paks/FFRS-Switch.utoc"
UCAS_PATH = "FFRS/Content/Paks/FFRS-Switch.ucas"
PATCH_UTOC_PATH = "FFRS/Content/Paks/FFRS-Switch_NXCeviri_P.utoc"
PATCH_UCAS_PATH = "FFRS/Content/Paks/FFRS-Switch_NXCeviri_P.ucas"

L10N_TEX_PREFIX = "FFRS/Content/L10N/en/UI/Textures/"
SPLASH_PREFIX = "FFRS/Content/UI/Textures/Title/T_Splash"
TITLE_EXTRA_TEXTURES: frozenset[str] = frozenset(
    {
        "FFRS/Content/UI/Textures/Title/T_TitleLogoText.uasset",
    }
)

_SUPPORTED_FORMATS: tuple[bytes, ...] = (
    b"PF_B8G8R8A8\x00",
    b"PF_BC7\x00",
    b"PF_DXT5\x00",
    b"PF_DXT1\x00",
)


def _locate_inline_mip(data: bytes) -> tuple[str, int, int, int, int] | None:
    """`.uasset` içindeki inline mip verisini bulur: `(pf, width, height, offset, size)`."""
    for pf_bytes in _SUPPORTED_FORMATS:
        idx = data.find(pf_bytes)
        if idx < 20:
            continue
        fstr_len = int(struct.unpack_from("<i", data, idx - 4)[0])
        if fstr_len != len(pf_bytes):
            continue
        width, height = struct.unpack_from("<ii", data, idx - 16)
        if not (4 <= width <= 8192 and 4 <= height <= 8192):
            continue
        pf = pf_bytes[:-1].decode("ascii")

        if pf == "PF_B8G8R8A8":
            pixel_bytes = width * height * 4
        elif pf in ("PF_BC7", "PF_DXT5"):
            if width % 4 or height % 4:
                continue
            pixel_bytes = (width // 4) * (height // 4) * 16
        elif pf == "PF_DXT1":
            if width % 4 or height % 4:
                continue
            pixel_bytes = (width // 4) * (height // 4) * 8
        else:
            continue

        mip_tail = struct.pack("<iii", width, height, 1)
        tail_pos = data.rfind(mip_tail)
        if tail_pos >= pixel_bytes:
            start = tail_pos - pixel_bytes
        else:
            start = len(data) - pixel_bytes - 16
            if start < idx + len(pf_bytes):
                continue
        return pf, width, height, start, pixel_bytes
    return None


def decode_uasset_texture(data: bytes) -> tuple[Image.Image, str, int, int] | None:
    """UE5 ZenPackage inline Texture2D `.uasset` verisini `PIL.Image` olarak çözer.

    Döndürür: `(image, pixel_format, width, height)` veya çözülemezse `None`.
    """
    loc = _locate_inline_mip(data)
    if loc is None:
        return None
    pf, width, height, start, pixel_bytes = loc
    raw = data[start : start + pixel_bytes]
    if pf == "PF_B8G8R8A8":
        img = Image.frombytes("RGBA", (width, height), raw, "raw", "BGRA")
    elif pf == "PF_BC7":
        img = Image.frombytes("RGBA", (width, height), raw, "bcn", 7)
    elif pf == "PF_DXT5":
        img = Image.frombytes("RGBA", (width, height), raw, "bcn", 3)
    elif pf == "PF_DXT1":
        img = Image.frombytes("RGBA", (width, height), raw, "bcn", 1)
    else:
        return None
    return img, pf, width, height


def _encode_bc7(image: Image.Image) -> bytes:
    """RGBA görüntüyü `etcpak` (bc7enc) ile BC7'ye kodlar; opak bloklarda alfa 255 korunur."""
    import etcpak

    width, height = image.size
    rgba = image.convert("RGBA")
    raw = rgba.tobytes()

    params_all = etcpak.BC7CompressBlockParams()
    params_all.m_uber_level = 2
    params_all.m_mode_mask = 0xFFFFFFFF
    mixed = bytes(etcpak.compress_bc7(raw, width, height, params_all))

    params_opaque = etcpak.BC7CompressBlockParams()
    params_opaque.m_uber_level = 2
    params_opaque.m_mode_mask = 0b1111
    opaque = bytes(etcpak.compress_bc7(raw, width, height, params_opaque))

    alpha = rgba.getchannel("A").tobytes()
    opaque_row = b"\xff\xff\xff\xff"
    out = bytearray(mixed)
    bpr = width // 4
    for by in range(height // 4):
        for bx in range(bpr):
            s = by * 4 * width + bx * 4
            if all(alpha[s + r * width : s + r * width + 4] == opaque_row for r in range(4)):
                at = (by * bpr + bx) * 16
                out[at : at + 16] = opaque[at : at + 16]
    return bytes(out)


def reencode_uasset_texture(orig_uasset: bytes, new_image: Image.Image) -> bytes:
    """Türkçe PNG görüntüyü özgün `.uasset` inline mip alanına aynı boyut ve biçimde geri yazar."""
    loc = _locate_inline_mip(orig_uasset)
    if loc is None:
        raise ValueError("Özgün .uasset içinde desteklenen doku verisi bulunamadı.")
    pf, width, height, start, pixel_bytes = loc
    rgba = new_image.convert("RGBA")
    if rgba.size != (width, height):
        rgba = rgba.resize((width, height), Image.Resampling.LANCZOS)

    if pf == "PF_B8G8R8A8":
        encoded = rgba.tobytes("raw", "BGRA")
    elif pf == "PF_BC7":
        encoded = _encode_bc7(rgba)
    else:
        raise ValueError(f"Geri kodlama bu doku biçimini desteklemiyor: {pf}")

    if len(encoded) != pixel_bytes:
        raise ValueError(f"Kodlanan doku boyutu uyuşmadı: {len(encoded)} != {pixel_bytes}")
    out = bytearray(orig_uasset)
    out[start : start + pixel_bytes] = encoded
    return bytes(out)


def build_turkish_iostore(
    romfs: Any,
    files: Collection[str],
    turkish_folder: Path,
) -> tuple[dict[str, bytes], list[str], list[str]]:
    """`grafik_temizleme/turkce/` içindeki Türkçe PNG'leri yama IoStore (`.utoc` + `.ucas`) olarak üretir.

    Döndürür: `(mod_dosyalari, notlar, uyarilar)`.
    """
    if not turkish_folder.is_dir() or UTOC_PATH not in files or UCAS_PATH not in files:
        return {}, [], []
    pngs = {p.name.lower(): p for p in sorted(turkish_folder.glob("*.png"))}
    if not pngs:
        return {}, [], []

    utoc_bytes = romfs.open(UTOC_PATH).read_all()
    ucas_storage = romfs.open(UCAS_PATH)
    iostore = IoStoreReader(utoc_bytes, ucas_storage)

    changes: dict[str, bytes] = {}
    warnings: list[str] = []
    for path in list_target_textures(iostore):
        png_name = flat_png_name(path)
        png_path = pngs.get(png_name.lower())
        if png_path is None:
            continue
        try:
            orig_uasset = iostore.read_file(path)
            with Image.open(png_path) as im:
                patched_uasset = reencode_uasset_texture(orig_uasset, im)
            changes[path] = patched_uasset
        except (OSError, ValueError) as exc:
            warnings.append(f"Görsel kodlanamadı ({png_name}): {exc}")

    if not changes:
        return {}, [], warnings

    patch_utoc, patch_ucas = build_patch_iostore(iostore, changes)
    # Kendi okuyucumuzla yeniden açıp doğrula
    class _BytesAccess:
        def __init__(self, b: bytes) -> None:
            self._b = b

        @property
        def size(self) -> int:
            return len(self._b)

        def read(self, offset: int, size: int) -> bytes:
            return self._b[offset : offset + size]

    check = IoStoreReader(patch_utoc, _BytesAccess(patch_ucas))
    for path, expected in changes.items():
        if check.read_file(path) != expected:
            raise ValueError(f"IoStore yama doğrulaması başarısız: {path}")

    out_files = {
        PATCH_UTOC_PATH: patch_utoc,
        PATCH_UCAS_PATH: patch_ucas,
    }
    notes = [
        f"Türkçe görseller: {len(changes)} doku {PATCH_UTOC_PATH.rsplit('/', 1)[-1]} + .ucas yama arşivine yazıldı."
    ]
    return out_files, notes, warnings


def list_target_textures(iostore: IoStoreReader) -> list[str]:
    """Çıkarılacak yazılı dokuların sıralı listesini döndürür."""
    targets: list[str] = []
    for path in sorted(iostore.files):
        if not path.endswith(".uasset"):
            continue
        if path.startswith(L10N_TEX_PREFIX) or path.startswith(SPLASH_PREFIX) or path in TITLE_EXTRA_TEXTURES:
            targets.append(path)
    return targets


def flat_png_name(uasset_path: str) -> str:
    """Düz `grafik_temizleme/orijinal/` klasörü için benzersiz PNG dosya adı."""
    stem = uasset_path.rsplit("/", 1)[-1]
    if stem.endswith(".uasset"):
        stem = stem[: -len(".uasset")]
    return f"{stem}.png"


def export_graphics(reader: Any, files: Collection[str], folder: Path) -> list[str]:
    """`GraphicsSupport.export` kancası: yazılı dokuları `folder/orijinal/` içine PNG olarak çıkarır."""
    if UTOC_PATH not in files or UCAS_PATH not in files:
        return []
    romfs = getattr(reader, "romfs", None)
    if romfs is None:
        return []
    utoc_bytes = romfs.open(UTOC_PATH).read_all()
    ucas_storage = romfs.open(UCAS_PATH)
    iostore = IoStoreReader(utoc_bytes, ucas_storage)

    orig_dir = folder / "orijinal"
    turkce_dir = folder / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    turkce_dir.mkdir(parents=True, exist_ok=True)

    exported: list[str] = []
    for path in list_target_textures(iostore):
        data = iostore.read_file(path)
        decoded = decode_uasset_texture(data)
        if decoded is None:
            continue
        img, _pf, _w, _h = decoded
        png_name = flat_png_name(path)
        img.save(orig_dir / png_name)
        exported.append(png_name)
    return exported
