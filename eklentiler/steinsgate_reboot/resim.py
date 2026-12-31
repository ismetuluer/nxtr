"""STEINS;GATE RE:BOOT grafik arşivleri (`image_hd_body.bin`, `motion_body.bin`, `overlay*.png`).

Özellikler:
- PSB v4 ExtraChunk (`0x22`–`0x25`) destekli hafif PSB okuyucu
- `ASTC_8BPP` (lineer ASTC 4x4), `L8` (8-bit gri), `A8` (8-bit alfa) doku çözme ve geri kodlama
- Tüm yazılı görselleri tek düz `grafik_temizleme/orijinal/` klasörüne PNG çıkarma
- `grafik_temizleme/turkce/` klasöründeki çevrilmiş PNG'leri PSB v4 chunk'larına geri yerleştirme
"""

from __future__ import annotations

import re
import struct
from collections import defaultdict
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any

from PIL import Image

from nxceviri.core.archives import psb
from nxceviri.core.formats.base import FormatError

from . import arsiv

try:
    import texture2ddecoder as _t2d
except ImportError:  # pragma: no cover
    _t2d = None

try:
    import astc_encoder as _astc_enc
except ImportError:  # pragma: no cover
    _astc_enc = None

#: `image_hd_info.psb.m` içindeki yazılı görseller (İngilizce kopyalı + uyarı/özet ekranları).
IMAGE_HD_TEXT_MEMBERS: tuple[str, ...] = (
    "attention",
    "ibg_006a_en",
    "ibg_006b_en",
    "ibg_006c_en",
    "ibg_009a_en",
    "ibg_009b_en",
    "ibg_009c_en",
    "ibg_009d_en",
    "ibg_009e_en",
    "ibg_009f_en",
    "ibg_009g_en",
    "ibg_009h_en",
    "rule事件概要",
)

#: `motion_info.psb.m` içindeki arayüz / menü / kılavuz / telefon / diyalog yazılı dokuları.
MOTION_UI_MEMBERS: tuple[str, ...] = (
    "backlog",
    "button",
    "cellphone",
    "cellphone_faris",
    "cellphone_mayuri",
    "cellphone_moeka",
    "cellphone_okabe",
    "cgmode",
    "cgview",
    "charaselect",
    "clearlist",
    "command",
    "config",
    "dialog",
    "envselect",
    "gamemode",
    "get_tips",
    "help",
    "loading",
    "logo",
    "main",
    "menu",
    "observer",
    "old_config",
    "quicksave_info",
    "saveload",
    "select",
    "subwindow",
    "textviewer",
    "tips",
    "title",
)

#: Kök RomFS gevşek PNG görselleri.
LOOSE_PNG_FILES: tuple[str, ...] = ("overlay.png", "overlaysd.png")


class PsbV4(psb.Psb):
    """PSB v4 ek parça başvurularını (`0x22`–`0x25`) destekleyen genişletilmiş okuyucu."""

    def _value(self, pos: int, depth: int) -> Any:
        t = self.data[pos]
        if 0x22 <= t <= 0x25:
            w = t - 0x22 + 1
            idx = int.from_bytes(self.data[pos + 1 : pos + 1 + w], "little")
            return ("ExtraChunk", idx)
        return super()._value(pos, depth)


def decode_texture_to_rgba(raw: bytes, tex_type: str, width: int, height: int) -> Image.Image:
    """`ASTC_8BPP`, `L8` veya `A8` doku ham baytlarını RGBA `PIL.Image`'a çözer."""
    t = tex_type.upper()
    if t == "ASTC_8BPP":
        if _t2d is None:
            raise FormatError("ASTC_8BPP dokusunu çözmek için 'texture2ddecoder' paketi gerekli.")
        bgra = _t2d.decode_astc(raw, width, height, 4, 4)
        return Image.frombytes("RGBA", (width, height), bgra, "raw", "BGRA")
    if t == "L8":
        return Image.frombytes("L", (width, height), raw[: width * height]).convert("RGBA")
    if t == "A8":
        alpha = Image.frombytes("L", (width, height), raw[: width * height])
        white = Image.new("L", (width, height), 255)
        return Image.merge("RGBA", (white, white, white, alpha))
    if t in ("RGBA8", "8888_RGBA"):
        return Image.frombytes("RGBA", (width, height), raw[: width * height * 4])
    raise FormatError(f"Desteklenmeyen PSB doku türü: {tex_type}")


def encode_rgba_to_texture(img: Image.Image, tex_type: str, width: int, height: int) -> bytes:
    """RGBA `PIL.Image`'ı özgün PSB doku biçimine (`ASTC_8BPP`, `L8`, `A8`) kodlar."""
    rgba = img.convert("RGBA")
    if rgba.size != (width, height):
        rgba = rgba.resize((width, height), Image.Resampling.LANCZOS)
    t = tex_type.upper()
    if t == "L8":
        return rgba.convert("L").tobytes()
    if t == "A8":
        return rgba.getchannel("A").tobytes()
    if t in ("RGBA8", "8888_RGBA"):
        return rgba.tobytes()
    if t == "ASTC_8BPP":
        if _astc_enc is None:
            raise FormatError("ASTC_8BPP dokusunu kodlamak için 'astc_encoder' paketi gerekli.")
        cfg = _astc_enc.ASTCConfig(_astc_enc.ASTCProfile.LDR_SRGB, 4, 4, quality=60.0)
        ctx = _astc_enc.ASTCContext(cfg)
        astc_img = _astc_enc.ASTCImage(_astc_enc.ASTCType.U8, width, height, 1, rgba.tobytes())
        swizzle = _astc_enc.ASTCSwizzle.from_str("RGBA")
        return bytes(ctx.compress(astc_img, swizzle))
    raise FormatError(f"Desteklenmeyen PSB doku türü: {tex_type}")


def decode_image_hd_psb(psb_bytes: bytes) -> Image.Image:
    """`image_hd` PSB v4 dosyasındaki karoları birleştirip tek bir RGBA `PIL.Image` döndürür."""
    p = PsbV4(psb_bytes)
    root = p.root()
    if not isinstance(root, dict) or not root.get("imageList"):
        raise FormatError("Geçersiz image_hd PSB yapısı.")
    entry = root["imageList"][0]
    canvas_w = int(entry.get("width", 1280))
    canvas_h = int(entry.get("height", 720))
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    for tile in entry.get("texture") or []:
        im = tile.get("image") or {}
        pix = im.get("pixel")
        if not isinstance(pix, psb.Chunk):
            continue
        w = int(im["width"])
        h = int(im["height"])
        tw = int(im.get("truncated_width", w))
        th = int(im.get("truncated_height", h))
        timg = decode_texture_to_rgba(p.chunk(pix.index), str(im["type"]), w, h)
        if (tw, th) != (w, h):
            timg = timg.crop((0, 0, tw, th))
        canvas.paste(timg, (int(tile.get("left", 0)), int(tile.get("top", 0))))
    return canvas


def decode_motion_textures(psb_bytes: bytes) -> dict[str, tuple[Image.Image, str, int, int, int]]:
    """`motion` PSB v4 dosyasındaki dokuları `{kaynak_adi: (Image, tex_type, w, h, chunk_idx)}` olarak çıkarır."""
    p = PsbV4(psb_bytes)
    root = p.root()
    out: dict[str, tuple[Image.Image, str, int, int, int]] = {}
    if not isinstance(root, dict):
        return out
    src = root.get("source")
    if not isinstance(src, dict):
        return out
    for sk, sv in src.items():
        if not isinstance(sv, dict):
            continue
        tx = sv.get("texture")
        if not isinstance(tx, dict):
            continue
        pix = tx.get("pixel")
        if not isinstance(pix, psb.Chunk):
            continue
        tex_type = str(tx.get("type", ""))
        if tex_type.upper() not in ("ASTC_8BPP", "L8", "A8", "RGBA8", "8888_RGBA"):
            continue
        w, h = int(tx["width"]), int(tx["height"])
        img = decode_texture_to_rgba(p.chunk(pix.index), tex_type, w, h)
        out[str(sk)] = (img, tex_type, w, h, pix.index)
    return out


def replace_psb_chunk_inplace(psb_bytes: bytes, chunk_index: int, new_chunk: bytes) -> bytes:
    """PSB v4 dosyasındaki `chunk_index` parçasını aynı uzunlukta yerinde değiştirir."""
    p = PsbV4(psb_bytes)
    if chunk_index < 0 or chunk_index >= len(p.chunk_offsets):
        raise FormatError(f"Geçersiz PSB parça dizini: {chunk_index}")
    orig_len = p.chunk_lengths[chunk_index]
    if len(new_chunk) != orig_len:
        raise FormatError(f"PSB parça boyutu uyuşmuyor ({len(new_chunk)} != {orig_len}).")
    # chunk_data başlangıcı başlıkta 0x20 ofsetinde (u32 LE)
    c_data_off = struct.unpack_from("<I", psb_bytes, 0x20)[0]
    start = c_data_off + p.chunk_offsets[chunk_index]
    out = bytearray(psb_bytes)
    out[start : start + orig_len] = new_chunk
    return bytes(out)


def patch_image_hd_psb(psb_bytes: bytes, new_img: Image.Image) -> bytes:
    """`image_hd` PSB v4 dosyasındaki tüm karoları `new_img` (RGBA) ile yeniden kodlar."""
    p = PsbV4(psb_bytes)
    root = p.root()
    if not isinstance(root, dict) or not root.get("imageList"):
        raise FormatError("Geçersiz image_hd PSB yapısı.")
    entry = root["imageList"][0]
    canvas_w = int(entry.get("width", 1280))
    canvas_h = int(entry.get("height", 720))
    rgba = new_img.convert("RGBA")
    if rgba.size != (canvas_w, canvas_h):
        rgba = rgba.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)

    out = psb_bytes
    for tile in entry.get("texture") or []:
        im = tile.get("image") or {}
        pix = im.get("pixel")
        if not isinstance(pix, psb.Chunk):
            continue
        w = int(im["width"])
        h = int(im["height"])
        tw = int(im.get("truncated_width", w))
        th = int(im.get("truncated_height", h))
        left = int(tile.get("left", 0))
        top = int(tile.get("top", 0))
        crop = rgba.crop((left, top, left + tw, top + th))
        if (tw, th) != (w, h):
            padded = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            padded.paste(crop, (0, 0))
            crop = padded
        encoded = encode_rgba_to_texture(crop, str(im["type"]), w, h)
        out = replace_psb_chunk_inplace(out, pix.index, encoded)
    return out


def patch_motion_psb(psb_bytes: bytes, tex_replacements: dict[str, Image.Image]) -> bytes:
    """`motion` PSB v4 dosyasındaki eşleşen kaynak dokularını yeniden kodlar."""
    p = PsbV4(psb_bytes)
    root = p.root()
    if not isinstance(root, dict):
        return psb_bytes
    src = root.get("source")
    if not isinstance(src, dict):
        return psb_bytes
    out = psb_bytes
    for sk, sv in src.items():
        if not isinstance(sv, dict):
            continue
        safe_sk = re.sub(r'[<>:"/\\|?*#]', "_", str(sk))
        new_img = tex_replacements.get(safe_sk) or tex_replacements.get(str(sk))
        if new_img is None:
            continue
        tx = sv.get("texture")
        if not isinstance(tx, dict):
            continue
        pix = tx.get("pixel")
        if not isinstance(pix, psb.Chunk):
            continue
        tex_type = str(tx.get("type", ""))
        w, h = int(tx["width"]), int(tx["height"])
        encoded = encode_rgba_to_texture(new_img, tex_type, w, h)
        out = replace_psb_chunk_inplace(out, pix.index, encoded)
    return out


def numbered_series_gap_report(names: list[str]) -> list[str]:
    """Numaralı görsel serilerinde boşluk/atlama kontrolü üretir."""
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for n in names:
        m = re.match(r"^(.*?)(\d+)(_[a-z]{2})?$", n, re.IGNORECASE)
        if m:
            groups[(m.group(1), m.group(3) or "")].append(int(m.group(2)))
    lines: list[str] = []
    for (pref, suf), nums_raw in sorted(groups.items()):
        nums = sorted(set(nums_raw))
        if len(nums) < 3:
            continue
        mn, mx = nums[0], nums[-1]
        missing = [x for x in range(mn, mx + 1) if x not in nums]
        if missing:
            lines.append(f"- Boşluk: `{pref}[{mn}..{mx}]{suf}` ({len(nums)} adet, eksik: {missing})")
        else:
            lines.append(f"- Kesintisiz: `{pref}[{mn}..{mx}]{suf}` ({len(nums)} adet)")
    return lines


def export_originals(
    read: Callable[[str], bytes],
    files: Collection[str],
    out_dir: Path,
) -> list[str]:
    """Tüm yazılı görselleri (`image_hd`, `motion`, `overlay*.png`) tek düz `out_dir` klasörüne PNG çıkarır."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    file_set = set(files)

    # 1. Gevşek PNG'ler
    for png_name in LOOSE_PNG_FILES:
        if png_name in file_set:
            dest = out_dir / f"loose__{png_name}"
            dest.write_bytes(read(png_name))
            written.append(dest.name)

    # 2. image_hd_info.psb.m + image_hd_body.bin
    if "image_hd_info.psb.m" in file_set and "image_hd_body.bin" in file_set:
        _, root = arsiv.open_mzs_index("image_hd_info.psb.m", read("image_hd_info.psb.m"))
        finfo = root.get("file_info") or {}
        sufs = list(root.get("expire_suffix_list") or [])
        body = read("image_hd_body.bin")
        for mname in IMAGE_HD_TEXT_MEMBERS:
            if mname not in finfo:
                continue
            off, sz = finfo[mname]
            dec, _ = arsiv.decode_member_blob(body[off : off + sz], mname, sufs)
            img = decode_image_hd_psb(dec)
            safe = re.sub(r'[<>:"/\\|?*]', "_", mname)
            dest = out_dir / f"image_hd__{safe}.png"
            img.save(dest)
            written.append(dest.name)

    # 3. motion_info.psb.m + motion_body.bin
    if "motion_info.psb.m" in file_set and "motion_body.bin" in file_set:
        _, root = arsiv.open_mzs_index("motion_info.psb.m", read("motion_info.psb.m"))
        finfo = root.get("file_info") or {}
        sufs = list(root.get("expire_suffix_list") or [])
        body = read("motion_body.bin")
        for mname in MOTION_UI_MEMBERS:
            if mname not in finfo:
                continue
            off, sz = finfo[mname]
            dec, _ = arsiv.decode_member_blob(body[off : off + sz], mname, sufs)
            textures = decode_motion_textures(dec)
            for sk, (img, _tt, _w, _h, _cidx) in sorted(textures.items()):
                safe_sk = re.sub(r'[<>:"/\\|?*#]', "_", sk)
                dest = out_dir / f"motion__{mname}__{safe_sk}.png"
                img.save(dest)
                written.append(dest.name)

    return written
