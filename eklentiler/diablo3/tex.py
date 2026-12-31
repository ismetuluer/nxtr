"""Diablo III SNO v66 doku (.tex) çıkarıcı ve geri yazıcı (grafik_temizleme/)."""

from __future__ import annotations

import struct
from collections.abc import Callable, Iterable
from pathlib import Path

from PIL import Image

from . import xtx

SNO_MAGIC = 0xDEADBEEF
TEX_VERSION = 66

# Oyunda metin/logo/oyuncu göstergesi içeren yazılı .tex hedefleri (öncelikli CPK sırasıyla)
TEXT_TEX_TARGETS: tuple[tuple[str, str], ...] = (
    # Yükleme ve başlık logoları (en güncel kopya Patch2_6_8 veya ClientCommon)
    ("Update/CPKs/Patch2_6_8.cpk", "Textures\\2DUI_Bnet_LoadingScreen_Logo_enUS_x1_3.tex"),
    ("Update/CPKs/Patch2_6_8.cpk", "Textures\\2DUI_Bnet_LoadingScreen_Logo_enUS_x1.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUI_Bnet_LoadingScreen_Logo_enUS.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUIConsoleLogo_x1_1.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUIConsoleLogo_x1_2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUIConsoleLogos.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUI_Bnet_Logos.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUI_Bnet_Logos2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUI_Bnet_LogosLocalized.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUI_Bnet_LogosLocalized2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUIConsoleExtendedExperiences.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\2DUI_Bnet_ExtendedExperiences.tex"),
    # 1P-4P oyuncu göstergeleri (diğer dillerde yerelleştirilmiş)
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P1.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P1_2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P2_2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P3.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P3_2.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P4.tex"),
    ("CPKs/ClientCommon.cpk", "Textures\\Console_playerIndicator_P4_2.tex"),
)


def is_tex(data: bytes) -> bool:
    if len(data) < 0x50:
        return False
    magic, ver = struct.unpack_from("<II", data, 0)
    return magic == SNO_MAGIC and ver == TEX_VERSION


def tex_to_png_image(data: bytes) -> Image.Image:
    """Diablo III SNO v66 .tex dosyasını Pillow RGBA görüntüsüne çözer."""
    if not is_tex(data):
        raise ValueError("Geçerli Diablo III SNO v66 .tex dosyası değil.")
    xtx_rel, xtx_sz = struct.unpack_from("<II", data, 0x40)
    xtx_off = 0x10 + xtx_rel
    xtx_blob = data[xtx_off : xtx_off + xtx_sz]
    return xtx.decode_xtx_image(xtx_blob).convert("RGBA")


def patch_tex_with_image(orig_tex: bytes, new_img: Image.Image) -> bytes:
    """Mevcut .tex dosyasının DFvN doku verisini yeni RGBA görüntüyle değiştirir."""
    if not is_tex(orig_tex):
        raise ValueError("Geçerli Diablo III SNO v66 .tex dosyası değil.")
    xtx_rel, xtx_sz = struct.unpack_from("<II", orig_tex, 0x40)
    xtx_off = 0x10 + xtx_rel
    xtx_blob = orig_tex[xtx_off : xtx_off + xtx_sz]
    new_xtx = xtx.replace_xtx_rgba(xtx_blob, new_img)
    out = bytearray(orig_tex)
    out[xtx_off : xtx_off + xtx_sz] = new_xtx
    return bytes(out)


def png_filename_for_tex(member_name: str) -> str:
    """Textures\\Foo.tex -> Foo.png (tek düz orijinal/ klasörü için)."""
    base = member_name.replace("\\", "/").rsplit("/", 1)[-1]
    if base.lower().endswith(".tex"):
        base = base[:-4]
    return f"{base}.png"


def export_originals(
    read: Callable[[str], bytes],
    files: Iterable[str],
    dest_dir: Path,
) -> list[str]:
    """Yazılı .tex dosyalarını grafik_temizleme/orijinal/ klasörüne tek düz PNG olarak çıkarır."""
    orig_dir = dest_dir / "orijinal"
    tr_dir = dest_dir / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    available = set(files)
    exported: list[str] = []
    for cpk_path, member in TEXT_TEX_TARGETS:
        full_key = f"{cpk_path}>{member}"
        if full_key not in available:
            # Sadece CPK yolu verilmişse doğrudan okumayı dene
            if cpk_path not in available:
                continue
        try:
            raw = read(full_key)
        except Exception:
            continue
        if not is_tex(raw):
            continue
        img = tex_to_png_image(raw)
        png_name = png_filename_for_tex(member)
        img.save(orig_dir / png_name)
        exported.append(png_name)
    return exported
