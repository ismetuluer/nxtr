"""Koei Tecmo KSLT (TLSK3100) doku çıkarıcı, BC3/RGBA8 kodlayıcı ve grafik yamacısı."""

from __future__ import annotations

import io
import struct
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from nxceviri.core.formats.base import FormatError
from nxceviri.core.formats.derived import turkish_dir

KSLT_MAGIC = b"TLSK3100"
GRAPHICS_FOLDER = "grafik_temizleme"

# Yazılı İngilizce/UI görselleri barındıran ikincil (COMMON) UI klasörleri
COMMON_TEXT_UI_PREFIXES: tuple[str, ...] = (
    "ui/01_01_launch_screen/",
    "ui/texture/launch_texture/",
    "ui/01_01_title/",
    "ui/02_04_stage_select/",
    "ui/02_04_stage_select_base/",
    "ui/02_04_stage_select_morning/",
    "ui/02_04_stage_select_daytime/",
    "ui/02_04_stage_select_evening/",
    "ui/02_04_stage_select_nighttime/",
    "ui/04_activity_paused/",
    "ui/04_activity_result/",
    "ui/05_black_jack/",
    "ui/05_poker/",
    "ui/07_02_gravure/",
    "ui/07_02_gravure_time_icon/",
    "ui/70_thank_you/",
    "ui/90_cmn_texture/",
    "ui/99_cmn_category_icon/",
    "ui/99_cmn_chara_icon/",
    "ui/99_movtex_act_content/",
    "ui/99_movtex_act_ready_go/",
    "ui/99_movtex_act_load/",
    "ui/99_movtex_act_save/",
    "ui/99_movtex_act_win/",
    "ui/99_movtex_act_lose/",
    "ui/99_movtex_win/",
    "ui/99_movtex_lose/",
)


@dataclass(frozen=True)
class KsltTexture:
    index: int
    name: str
    fmt: int  # 3 = BC3/DXT5, 0 = RGBA8
    width: int
    height: int
    header_off: int
    data_off: int
    data_size: int
    image: Image.Image


def _make_dxt5_dds(w: int, h: int, data: bytes) -> bytes:
    return (
        struct.pack(
            "<4s7I44s8I5I",
            b"DDS ",
            124,
            0x1 | 0x2 | 0x4 | 0x1000 | 0x80000,
            h,
            w,
            len(data),
            0,
            1,
            b"\x00" * 44,
            32,
            0x4,
            int.from_bytes(b"DXT5", "little"),
            0,
            0,
            0,
            0,
            0,
            0x1000,
            0,
            0,
            0,
            0,
        )
        + data
    )


def _decode_kslt_texture(fmt: int, w: int, h: int, raw: bytes) -> Image.Image:
    if fmt == 3:
        dds = _make_dxt5_dds(w, h, raw)
        return Image.open(io.BytesIO(dds)).convert("RGBA")
    if fmt == 0:
        if len(raw) == w * h * 4:
            return Image.frombytes("RGBA", (w, h), raw)
        # 4x4 dammy (16 byte)
        return Image.new("RGBA", (w, h), (0, 0, 0, 0))
    raise FormatError(f"Desteklenmeyen KSLT doku biçimi: {fmt}")


def _rgb888_to_565(r: int, g: int, b: int) -> int:
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def _565_to_rgb888(c: int) -> tuple[int, int, int]:
    r = ((c >> 11) & 0x1F) * 255 // 31
    g = ((c >> 5) & 0x3F) * 255 // 63
    b = (c & 0x1F) * 255 // 31
    return r, g, b


def _encode_bc3_block(rgba_block: list[tuple[int, int, int, int]]) -> bytes:
    """16 piksellik 4x4 RGBA bloğunu 16 baytlık BC3/DXT5 bloğuna kodlar."""
    # 1. Alfa bloğu (8 bayt)
    alphas = [p[3] for p in rgba_block]
    a0 = max(alphas)
    a1 = min(alphas)
    if a0 == a1:
        a_bits = 0
    else:
        palette_a = [
            a0,
            a1,
            (6 * a0 + 1 * a1) // 7,
            (5 * a0 + 2 * a1) // 7,
            (4 * a0 + 3 * a1) // 7,
            (3 * a0 + 4 * a1) // 7,
            (2 * a0 + 5 * a1) // 7,
            (1 * a0 + 6 * a1) // 7,
        ]
        a_bits = 0
        for i, a in enumerate(alphas):
            best_j = 0
            best_d = 9999
            for j, pa in enumerate(palette_a):
                d = abs(a - pa)
                if d < best_d:
                    best_d = d
                    best_j = j
            a_bits |= best_j << (3 * i)
    alpha_bytes = struct.pack("<BB", a0, a1) + a_bits.to_bytes(6, "little")

    # 2. Renk bloğu (8 bayt, DXT1 4-renk modu)
    opaque = [p for p in rgba_block if p[3] > 0] or rgba_block
    min_r = min(p[0] for p in opaque)
    min_g = min(p[1] for p in opaque)
    min_b = min(p[2] for p in opaque)
    max_r = max(p[0] for p in opaque)
    max_g = max(p[1] for p in opaque)
    max_b = max(p[2] for p in opaque)
    c0 = _rgb888_to_565(max_r, max_g, max_b)
    c1 = _rgb888_to_565(min_r, min_g, min_b)
    if c0 < c1:
        c0, c1 = c1, c0
    r0, g0, b0 = _565_to_rgb888(c0)
    r1, g1, b1 = _565_to_rgb888(c1)
    if c0 == c1:
        c_bits = 0
    else:
        pal_c = (
            (r0, g0, b0),
            (r1, g1, b1),
            ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3),
            ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3),
        )
        c_bits = 0
        for i, (r, g, b, _a) in enumerate(rgba_block):
            best_j = 0
            best_d = 1 << 30
            for j, (pr, pg, pb) in enumerate(pal_c):
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if d < best_d:
                    best_d = d
                    best_j = j
            c_bits |= best_j << (2 * i)
    color_bytes = struct.pack("<HHI", c0, c1, c_bits)
    return alpha_bytes + color_bytes


_TRANSPARENT_BC3 = b"\x00" * 16


def encode_bc3(
    img: Image.Image,
    orig_img: Image.Image | None = None,
    orig_bc3: bytes | None = None,
) -> bytes:
    """RGBA Pillow görüntüsünü doğrusal BC3/DXT5 baytlarına kodlar.

    orig_img ve orig_bc3 verilirse, değişmeyen 4×4 bloklar orijinal BC3 baytlarından
    kayıpsız kopyalanır (hem daha yüksek kalite hem ~10× daha hızlı).
    """
    im = img.convert("RGBA")
    w, h = im.size
    raw = im.tobytes()
    orig_raw = orig_img.convert("RGBA").tobytes() if (orig_img is not None and orig_img.size == (w, h)) else None
    use_orig = orig_raw is not None and orig_bc3 is not None and len(orig_bc3) == ((w + 3) // 4) * ((h + 3) // 4) * 16

    row_stride = w * 4
    out = bytearray(((w + 3) // 4) * ((h + 3) // 4) * 16)
    pos = 0
    for by in range(0, h, 4):
        y0 = by * row_stride
        y1 = min(by + 1, h - 1) * row_stride
        y2 = min(by + 2, h - 1) * row_stride
        y3 = min(by + 3, h - 1) * row_stride
        for bx in range(0, w, 4):
            xoff = bx * 4
            if bx + 4 <= w:
                r0 = raw[y0 + xoff : y0 + xoff + 16]
                r1 = raw[y1 + xoff : y1 + xoff + 16]
                r2 = raw[y2 + xoff : y2 + xoff + 16]
                r3 = raw[y3 + xoff : y3 + xoff + 16]
                if (
                    use_orig
                    and orig_raw is not None
                    and orig_bc3 is not None
                    and r0 == orig_raw[y0 + xoff : y0 + xoff + 16]
                    and r1 == orig_raw[y1 + xoff : y1 + xoff + 16]
                    and r2 == orig_raw[y2 + xoff : y2 + xoff + 16]
                    and r3 == orig_raw[y3 + xoff : y3 + xoff + 16]
                ):
                    out[pos : pos + 16] = orig_bc3[pos : pos + 16]
                    pos += 16
                    continue
                b64 = r0 + r1 + r2 + r3
                # Tamamen saydam blok hızlı yolu
                if not any(b64[3::4]):
                    out[pos : pos + 16] = _TRANSPARENT_BC3
                    pos += 16
                    continue
                # Tek renkli blok hızlı yolu
                p0 = b64[:4]
                if b64 == p0 * 16:
                    c565 = _rgb888_to_565(p0[0], p0[1], p0[2])
                    out[pos : pos + 16] = struct.pack("<BB6sHHI", p0[3], p0[3], b"\x00" * 6, c565, c565, 0)
                    pos += 16
                    continue
                block = [
                    (b64[i], b64[i + 1], b64[i + 2], b64[i + 3])
                    for i in range(0, 64, 4)
                ]
            else:
                block = []
                for dy in range(4):
                    yy = min(by + dy, h - 1)
                    ro = yy * row_stride
                    for dx in range(4):
                        xx = min(bx + dx, w - 1)
                        p = ro + xx * 4
                        block.append((raw[p], raw[p + 1], raw[p + 2], raw[p + 3]))
            out[pos : pos + 16] = _encode_bc3_block(block)
            pos += 16
    return bytes(out)


def _parse_kslt_entries(data: bytes) -> list[tuple[int, str, int, int, int, int, int, int]]:
    if len(data) < 0x40 or data[:8] != KSLT_MAGIC:
        raise FormatError("Geçerli bir KSLT (TLSK3100) dosyası değil.")
    cnt = struct.unpack_from("<I", data, 8)[0]
    if cnt == 0:
        return []
    tex_offs_base = 0x40 + cnt * 0x38
    names_base = tex_offs_base + cnt * 0x14
    pos = names_base
    names: list[str] = []
    for _ in range(cnt):
        end = data.index(b"\x00", pos)
        names.append(data[pos:end].decode("ascii", errors="replace"))
        pos = end + 1
    out = []
    for i in range(cnt):
        toff = struct.unpack_from("<I", data, tex_offs_base + i * 0x14)[0]
        fmt, w, h = struct.unpack_from("<IHH", data, toff)
        dsz = struct.unpack_from("<I", data, toff + 0x1C)[0]
        doff = toff + 0x48
        out.append((i, names[i], fmt, w, h, toff, doff, dsz))
    return out


def extract_kslt(data: bytes) -> list[KsltTexture]:
    """KSLT içindeki tüm dokuları RGBA Image olarak döndürür."""
    out: list[KsltTexture] = []
    for idx, name, fmt, w, h, toff, doff, dsz in _parse_kslt_entries(data):
        raw = data[doff : doff + dsz]
        im = _decode_kslt_texture(fmt, w, h, raw)
        out.append(KsltTexture(idx, name, fmt, w, h, toff, doff, dsz, im))
    return out


def inject_kslt(data: bytes, replacements: Mapping[str, Image.Image]) -> bytes:
    """Belirtilen doku adlarını aynı boyut ve biçimde (BC3/RGBA8) KSLT içine geri yazar."""
    if not replacements:
        return data
    buf = bytearray(data)
    changed = False
    for _idx, name, fmt, w, h, _toff, doff, dsz in _parse_kslt_entries(data):
        if name not in replacements:
            continue
        im = replacements[name].convert("RGBA")
        if im.size != (w, h):
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        if fmt == 0:
            encoded = im.tobytes()
        elif fmt == 3:
            orig_slice = data[doff : doff + dsz]
            orig_im = _decode_kslt_texture(fmt, w, h, orig_slice)
            encoded = encode_bc3(im, orig_img=orig_im, orig_bc3=orig_slice)
        else:
            raise FormatError(f"KSLT geri yazımı desteklenmeyen biçim: {fmt}")
        if len(encoded) != dsz:
            raise FormatError(f"KSLT doku boyutu uyuşmadı ({name}: {len(encoded)} != {dsz}).")
        buf[doff : doff + dsz] = encoded
        changed = True
    return bytes(buf) if changed else data


def is_exportable_kslt(rel_path: str) -> bool:
    """İngilizce (_ENG_) ve yazılı ikincil COMMON UI KSLT dosyalarını seçer."""
    low = rel_path.lower()
    if not low.endswith(".kslt"):
        return False
    up = rel_path.upper()
    if "_ENG_" in up or "_ENG." in up:
        return True
    return low.startswith(COMMON_TEXT_UI_PREFIXES)


def flat_png_name(kslt_rel: str, tex_name: str) -> str:
    stem = Path(kslt_rel).stem
    return f"{stem}__{tex_name}.png"


def export_graphics(
    read: Callable[[str], bytes],
    files: Iterable[str],
    folder: Path,
) -> list[str]:
    """Yazılı KSLT dokularını tek düz grafik_temizleme/orijinal/ klasörüne PNG çıkarır."""
    orig_dir = folder / "orijinal"
    tr_dir = folder / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    for full_path in sorted(files):
        rel = full_path.split(">", 1)[1] if ">" in full_path else full_path
        if not is_exportable_kslt(rel):
            continue
        data = read(full_path)
        for tex in extract_kslt(data):
            if tex.width <= 4 and tex.height <= 4 and tex.name.lower() == "dammy":
                continue
            png_name = flat_png_name(rel, tex.name)
            tex.image.save(orig_dir / png_name)
            exported.append(png_name)
    return exported


def resolve_graphics_root(game_dir: Path | None) -> Path | None:
    if game_dir is None:
        return None
    cand = game_dir / GRAPHICS_FOLDER
    if cand.is_dir():
        return cand
    parent_cand = game_dir.parent / GRAPHICS_FOLDER
    if parent_cand.is_dir():
        return parent_cand
    return None


def patch_graphics_members(
    read: Callable[[str], bytes],
    kslt_rel_paths: Iterable[str],
    game_dir: Path | None,
    archive_path: str = "00/data_00.lnk",
) -> dict[str, bytes]:
    """grafik_temizleme/turkce/ içindeki değişen PNG'leri ilgili KSLT dosyalarına uygular.

    Dönüş: `{ '00/data_00.lnk>ui/.../foo.kslt': new_bytes }` (Derived.members biçimi).
    """
    gfx_root = resolve_graphics_root(game_dir)
    if gfx_root is None:
        return {}
    tr_dir = turkish_dir(gfx_root)
    if tr_dir is None or not tr_dir.is_dir():
        return {}
    orig_dir = gfx_root / "orijinal"
    png_map = {p.name: p for p in tr_dir.glob("*.png")}
    if not png_map:
        return {}

    # Hızlı ön süzme: yalnızca turkce/ içinde karşılığı olan KSLT stem'lerini aç
    wanted_stems = {name.split("__", 1)[0] for name in png_map if "__" in name}

    patched_members: dict[str, bytes] = {}
    for rel in sorted(kslt_rel_paths):
        if not is_exportable_kslt(rel):
            continue
        if Path(rel).stem not in wanted_stems:
            continue
        full_key = f"{archive_path}>{rel}"
        data = read(full_key)
        entries = _parse_kslt_entries(data)
        repls: dict[str, Image.Image] = {}
        for _idx, name, _fmt, _w, _h, _toff, _doff, _dsz in entries:
            png_name = flat_png_name(rel, name)
            if png_name not in png_map:
                continue
            tr_im = Image.open(png_map[png_name]).convert("RGBA")
            orig_png = orig_dir / png_name
            if orig_png.is_file():
                orig_im = Image.open(orig_png).convert("RGBA")
                if orig_im.tobytes() == tr_im.tobytes():
                    continue
            repls[name] = tr_im
        if repls:
            patched_members[full_key] = inject_kslt(data, repls)
    return patched_members
