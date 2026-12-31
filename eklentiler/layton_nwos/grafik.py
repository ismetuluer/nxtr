"""Professor Layton and the New World of Steam — UE5 IoStore Texture2D grafik çıkarıcı ve yerleştirici.

Switch'teki yazılı UI dokuları linear (`PF_DXT5`, `PF_BC7`, `PF_B8G8R8A8`, `PF_DXT1`) biçimindedir.
Bazı UI dokuları Switch'te PC sürümünün yarı çözünürlüğünde paketlenmiştir; bu nedenle Türkçe PNG
her zaman Switch'in kendi orijinal `.uasset` boyutuna ve piksel biçimine yeniden kodlanarak yalnızca
piksel verisi bölgesine yazılır (tüm UE5 üstbilgileri bayt bayt korunur).
"""

from __future__ import annotations

import re
import struct
from collections.abc import Callable, Collection
from pathlib import Path

import etcpak
from PIL import Image

from nxceviri.core.formats.derived import turkish_dir

from .iostore import IoStoreReader

QUIZ1920_STAGE_PATH = "L5LT_UE/Content/LT_Content/Quiz/QuizMain/Stage/n1920/BP_Quiz1920Stage.uasset"

#: PC TR yamasında çevrilmiş 33 temel arayüz/telop/etkinlik görseli.
CORE_UI_TEXTURES: tuple[str, ...] = (
    "L5LT_UE/Content/svn_data/resources_svn/Demo/nazo_result/BG_Widget/Texture/Telop/DeductionProg_Telop_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/Demo/nazo_result/BG_Widget/Texture/Telop/DeductionProg_Telop_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/Demo/nazo_result/BG_Widget/Texture/Telop/nazo_result_Telop_Correct_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/Demo/nazo_result/BG_Widget/Texture/Telop/nazo_result_Telop_Correct_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/Demo/nazo_result/BG_Widget/Texture/Telop/nazo_result_Telop_Incorrect_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/Demo/nazo_result/BG_Widget/Texture/Telop/nazo_result_Telop_Incorrect_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/LangSelect/UI_LangSelect_Text_Reading_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/LangSelect/UI_LangSelect_Text_Reading_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/LangSelect/UI_LangSelect_Text_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/LangSelect/UI_LangSelect_Text_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/Menu/MiniGameSelect/UI_MiniGameSelect_Progress_Clear_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/Menu/Quest/UI_Quest_Img_ClearStamp_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/Menu/Quest/UI_Quest_Img_ClearStamp_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/QuizCorrect/Nazo_ResultFrame_CORRECT_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/QuizCorrect/Nazo_ResultFrame_CORRECT_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/QuizCorrect/Nazo_ResultFrame_INCORRECT_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/QuizCorrect/Nazo_ResultFrame_INCORRECT_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/QuizOpening/UI_NazoStart_TextPUZZLE_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/QuizOpening/UI_NazoStart_TextPUZZLE_en_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/TitleScreen/UI_Title_PressAnyButton_en.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/TitleScreen/UI_Title_PressAnyButton_gb.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en/UI_EV_29_003000_en_4k_01.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en/UI_EV_29_003000_en_4k_02.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en/UI_EV_29_003000_en_fhd_01.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en/UI_EV_29_003000_en_fhd_02.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en/UI_EV_29_003000_en_uhd_high_01.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en/UI_EV_29_003000_en_uhd_high_02.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en_GB/UI_EV_29_003000_en_gb_4k_01.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en_GB/UI_EV_29_003000_en_gb_4k_02.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en_GB/UI_EV_29_003000_en_gb_fhd_01.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en_GB/UI_EV_29_003000_en_gb_fhd_02.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en_GB/UI_EV_29_003000_en_gb_uhd_high_01.uasset",
    "L5LT_UE/Content/svn_data/resources_svn/UI/Textures/event/EV_29_003000/en_GB/UI_EV_29_003000_en_gb_uhd_high_02.uasset",
)

_SUPPORTED_FORMATS: tuple[bytes, ...] = (
    b"PF_B8G8R8A8\x00",
    b"PF_BC7\x00",
    b"PF_DXT5\x00",
    b"PF_DXT1\x00",
)

_LOC_TEX_RE = re.compile(r"([_/]en([_/]gb)?|[_/]gb)(\.|/|$)", re.I)


def list_target_textures(reader: IoStoreReader) -> list[str]:
    """Temel 33 görsel + Switch'teki diğer İngilizce UI/eğitim dokularını döndürür."""
    seen: set[str] = set()
    result: list[str] = []
    for p in CORE_UI_TEXTURES:
        if p in reader.files and p not in seen:
            seen.add(p)
            result.append(p)
    for p in sorted(reader.files):
        if p in seen or not p.startswith("L5LT_UE/Content/") or not p.endswith(".uasset"):
            continue
        if not _LOC_TEX_RE.search(p):
            continue
        if any(
            k in p
            for k in (
                "/UI/Images/Tutorial_Image/",
                "/Guides/Textures/Tutorials/",
                "/Scene/ENDCard/",
                "/UI/Textures/OpeningTitle/",
                "/UI/Textures/Menu/MiniGameSelect/",
                "/UI/Pictures/QuizTutorial/",
            )
        ):
            if "/Temporary/" in p:
                continue
            seen.add(p)
            result.append(p)
    return result


def flat_png_name(uasset_path: str) -> str:
    """Bir `.uasset` yolundan düz PNG dosya adı üretir."""
    name = uasset_path.rsplit("/", 1)[-1]
    if name.lower().endswith(".uasset"):
        name = name[:-7]
    return f"{name}.png"


def _locate_inline_mip(data: bytes) -> tuple[str, int, int, int, int] | None:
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
    """UE5 ZenPackage inline Texture2D `.uasset` verisini `PIL.Image` olarak çözer."""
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
    width, height = image.size
    rgba = image.convert("RGBA")
    raw = rgba.tobytes()
    params = etcpak.BC7CompressBlockParams()
    params.m_uber_level = 2
    params.m_mode_mask = 0xFFFFFFFF
    return bytes(etcpak.compress_bc7(raw, width, height, params))


def _encode_dxt5(image: Image.Image) -> bytes:
    width, height = image.size
    raw = image.convert("RGBA").tobytes()
    return bytes(etcpak.compress_bc3(raw, width, height))


def _encode_dxt1(image: Image.Image) -> bytes:
    width, height = image.size
    raw = image.convert("RGBA").tobytes()
    return bytes(etcpak.compress_bc1(raw, width, height))


def encode_uasset_texture(original_uasset: bytes, new_image: Image.Image) -> bytes:
    """Yeni görüntüyü orijinal `.uasset`'in kendi boyut ve biçimine yeniden kodlayıp yerleştirir."""
    loc = _locate_inline_mip(original_uasset)
    if loc is None:
        raise ValueError("Texture2D inline mip bölgesi bulunamadı.")
    pf, width, height, start, pixel_bytes = loc
    rgba = new_image.convert("RGBA")
    if rgba.size != (width, height):
        rgba = rgba.resize((width, height), Image.Resampling.LANCZOS)

    if pf == "PF_B8G8R8A8":
        encoded = rgba.tobytes("raw", "BGRA")
    elif pf == "PF_BC7":
        encoded = _encode_bc7(rgba)
    elif pf == "PF_DXT5":
        encoded = _encode_dxt5(rgba)
    elif pf == "PF_DXT1":
        encoded = _encode_dxt1(rgba)
    else:
        raise ValueError(f"Desteklenmeyen piksel biçimi: {pf}")

    if len(encoded) != pixel_bytes:
        raise ValueError(f"Kodlanan doku boyutu uyuşmuyor: {len(encoded)} != {pixel_bytes}")
    return original_uasset[:start] + encoded + original_uasset[start + pixel_bytes :]


def patch_quiz1920_stage(data: bytes) -> bytes:
    """Klavyeli bulmaca `BP_Quiz1920Stage.uasset` harf kutusu sayısını 5 -> 6 olarak yamar."""
    if len(data) != 2226:
        return data
    if data[0x07CF] == 0x05 and data[0x07DB] == 0x05:
        out = bytearray(data)
        out[0x07CF] = 0x06
        out[0x07DB] = 0x06
        return bytes(out)
    return data


def export_originals_from_reader(reader: IoStoreReader, folder: Path) -> list[str]:
    """Hedef yazılı dokuları tek düz `orijinal/` klasörüne PNG çıkarır."""
    orig_dir = folder / "orijinal"
    orig_dir.mkdir(parents=True, exist_ok=True)
    (folder / "turkce").mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    for uasset_path in list_target_textures(reader):
        raw = reader.read_file(uasset_path)
        dec = decode_uasset_texture(raw)
        if dec is None:
            continue
        img, _pf, _w, _h = dec
        png_name = flat_png_name(uasset_path)
        img.save(orig_dir / png_name)
        exported.append(png_name)
    return exported


def collect_turkish_texture_patches(reader: IoStoreReader, game_dir: Path | None) -> dict[str, bytes]:
    """`grafik_temizleme/turkce/` içinde değişmiş PNG'leri Switch `.uasset` olarak yeniden kodlar."""
    if game_dir is None:
        return {}
    tr_dir = turkish_dir(game_dir / "grafik_temizleme")
    if tr_dir is None or not tr_dir.is_dir():
        return {}
    orig_dir = game_dir / "grafik_temizleme" / "orijinal"

    patches: dict[str, bytes] = {}
    for uasset_path in list_target_textures(reader):
        png_name = flat_png_name(uasset_path)
        tr_png = tr_dir / png_name
        if not tr_png.is_file():
            continue
        tr_img = Image.open(tr_png).convert("RGBA")
        orig_png = orig_dir / png_name
        if orig_png.is_file():
            orig_img = Image.open(orig_png).convert("RGBA")
            if orig_img.size == tr_img.size and orig_img.tobytes() == tr_img.tobytes():
                continue
        raw = reader.read_file(uasset_path)
        patches[uasset_path] = encode_uasset_texture(raw, tr_img)
    return patches


def list_target_textures_from_utoc(utoc_bytes: bytes) -> list[str]:
    """Yalnızca `.utoc` dizininden hedef yazılı dokuların yollarını döndürür (`.ucas` okumaz)."""

    class _Dummy:
        size = 0

        def read(self, offset: int, size: int) -> bytes:
            return b""

    return list_target_textures(IoStoreReader(utoc_bytes, _Dummy()))


def png_differs(orig_png: Path, tr_png: Path) -> bool:
    """`tr_png` dosyasının `orig_png` ile gerçekten farklı olup olmadığını bayt düzeyinde denetler."""
    if not orig_png.is_file():
        return True
    orig_img = Image.open(orig_png).convert("RGBA")
    tr_img = Image.open(tr_png).convert("RGBA")
    return orig_img.size != tr_img.size or orig_img.tobytes() != tr_img.tobytes()


def encode_uasset_from_png(original_uasset: bytes, png_path: Path) -> bytes:
    """Verilen PNG dosyasını Switch `.uasset` boyut/biçimine yeniden kodlayıp yerleştirir."""
    return encode_uasset_texture(original_uasset, Image.open(png_path).convert("RGBA"))


def make_graphics_exporter(
    utoc_path: str,
    ucas_path: str,
) -> Callable[[Callable[[str], bytes], Collection[str], Path], list[str]]:
    """`GraphicsSupport.export` geri çağırımını üretir (`.ucas`'ı belleğe almadan `read(utoc>member)` ile okur)."""

    def _export(read: Callable[[str], bytes], files: Collection[str], folder: Path) -> list[str]:
        if utoc_path not in files:
            return []
        utoc_bytes = read(utoc_path)
        targets = list_target_textures_from_utoc(utoc_bytes)
        orig_dir = folder / "orijinal"
        orig_dir.mkdir(parents=True, exist_ok=True)
        (folder / "turkce").mkdir(parents=True, exist_ok=True)
        exported: list[str] = []
        for uasset_path in targets:
            try:
                raw = read(f"{utoc_path}>{uasset_path}")
            except Exception:
                continue
            dec = decode_uasset_texture(raw)
            if dec is None:
                continue
            img, _pf, _w, _h = dec
            png_name = flat_png_name(uasset_path)
            img.save(orig_dir / png_name)
            exported.append(png_name)
        return exported

    return _export
