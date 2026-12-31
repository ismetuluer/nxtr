"""Inazuma Eleven: Victory Road Switch `G4TX` + `NXTCH000` (Tegra X1 Block-Linear BC7/BC3) grafik desteği.

- İngilizce yerelleştirilmiş dokular (`data/nx/.../*.g4tx`, `/en/`, `_en.` veya `_en_` içerenler) 71 CPK paketine
  dağılmıştır ve `data/cpk_list.cfg.bin` ile eşlenir.
- Her `G4TX` dosyası bir veya daha fazla `NXTCH000` (256 bayt başlık + Tegra X1 Block-Linear swizzled veri)
  alt-dokusu taşır:
  - `0x4D` (77): BC7 (`DXGI_FORMAT_BC7_UNORM`)
  - `0x44` (68): BC3 / DXT5 (`DXGI_FORMAT_BC3_UNORM`)
  - `NXTCH+0x74`: `log2(block_height)` (Tegra GOB blok yüksekliği, 1..16 GOB)
- Klasör düzeni (`grafik_temizleme/`):
  - `orijinal/<göreli yol>.png` (tek alt-doku) veya `orijinal/<göreli yol>__00.png` (çoklu alt-doku)
  - `turkce/` aynı göreli yol ve adla Türkçeleştirilmiş PNG'ler
"""

from __future__ import annotations

import os
import re
import struct
from collections import defaultdict
from collections.abc import Callable, Collection
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from nxceviri.core.archives.cpk import CpkFile, decompress_layla
from nxceviri.core.formats.base import FormatError
from nxceviri.core.formats.derived import Derived, legacy_ignored, legacy_ignored_warning, turkish_dir

from . import arsiv, cpk_list

try:  # UnityPy ile gelir; uygulamada ve pakette vardır.
    import etcpak

    _MISSING_CODEC = ""
except ImportError as _exc:  # pragma: no cover
    _MISSING_CODEC = str(_exc)

FOLDER = "grafik_temizleme"
MEMBER_PREFIX = "data/nx/"
PATCH_CPK_NAME = "tr_grafik.cpk"
PATCH_CPK_PATH = f"data/packs/{PATCH_CPK_NAME}"
_G4TX_MAGIC = b"G4TX"
_NXTCH_MAGIC = b"NXTCH000"
_NXTCH_HDR_SIZE = 0x100
_BLOCK_BYTES = 16
_UBER_LEVEL = 2
_OPAQUE_MODES = 0b1111
_ALL_MODES = 0xFFFFFFFF
_OPAQUE_ROW = bytes([255] * 4)
_ALPHA_MODES = ("RGBA", "LA", "PA")
_MULTI_RE = re.compile(r"^(.*)__(\d{2})$")

#: Desteklenen NVN biçim kodları -> (kodek adı, Pillow bcn kodu; RGBA8 için 0)
_FORMATS: dict[int, tuple[str, int]] = {
    0x4D: ("BC7", 7),
    0x44: ("BC3", 3),
    0x25: ("RGBA8", 0),
}

_OKUBENI = """INAZUMA ELEVEN: Victory Road — Grafik Çeviri Klasörü

- orijinal/ : Oyundan çıkarılan özgün İngilizce dokular (PNG). DEĞİŞTİRMEYİN.
- turkce/   : Türkçeleştirilmiş dokuları AYNI alt klasör ve AYNI dosya adıyla buraya koyun.

Notlar:
- Birden fazla alt doku içeren G4TX dosyaları __00, __01... sonekiyle ayrılır.
- Yalnızca orijinal/ ile piksel olarak farklı olan dosyalar dışa aktarmada moda yazılır.
- Boyut ve saydamlık (RGBA) korunmalıdır; aksi hâlde dışa aktarma otomatik ölçekler/alfa korur.
"""


class _BytesStorage:
    """`CpkFile` için bellekte bayt deposu."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    @property
    def size(self) -> int:
        return len(self._data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


@dataclass(frozen=True)
class NxtchSlot:
    """Bir `G4TX` dosyasındaki tek bir `NXTCH000` alt-dokusu."""

    index: int
    header_offset: int
    data_offset: int
    data_size: int
    width: int
    height: int
    mips: int
    fmt_code: int
    codec: str  # "BC7" veya "BC3"
    bcn: int  # 7 veya 3
    log2_bh: int


def is_english_graphic(vpath: str) -> bool:
    """Sanal yol Switch İngilizce yerelleştirilmiş `.g4tx` grafik dosyası mı?"""
    low = vpath.lower()
    if not low.startswith(MEMBER_PREFIX) or not low.endswith(".g4tx"):
        return False
    return "/en/" in low or "_en." in low or "_en_" in low


def _div_up(n: int, d: int) -> int:
    return (n + d - 1) // d


def deswizzle_block_linear(data: bytes, bw: int, bh: int, bpp: int, log2_bh: int) -> bytes:
    """Tegra X1 Block-Linear -> doğrusal blok dizilimi (`bw x bh` blok, blok başına `bpp` bayt)."""
    width_bytes = bw * bpp
    gobs_x = _div_up(width_bytes, 64)
    block_height = 1 << max(0, min(log2_bh, 4))
    block_rows = block_height * 8
    out = bytearray(width_bytes * bh)
    block_size = 512 * block_height
    row_stride = gobs_x * block_size

    for y in range(bh):
        by = y // block_rows
        y_in_blk = y % block_rows
        gob_y = y_in_blk // 8
        ly = y_in_blk % 8
        dst_row = y * width_bytes
        blk_row_base = by * row_stride + gob_y * 512
        y_part = ((ly & 0x06) << 5) | ((ly & 0x01) << 4)
        for gx in range(gobs_x):
            src_gob = blk_row_base + gx * block_size
            dst_x0 = gx * 64
            rem = min(64, width_bytes - dst_x0)
            for cx in range(0, rem, 16):
                gob_off = ((cx & 0x20) << 3) | y_part | ((cx & 0x10) << 1)
                s = src_gob + gob_off
                n = min(16, rem - cx)
                out[dst_row + dst_x0 + cx : dst_row + dst_x0 + cx + n] = data[s : s + n]
    return bytes(out)


def swizzle_block_linear(linear: bytes, bw: int, bh: int, bpp: int, log2_bh: int, *, total_size: int) -> bytes:
    """Doğrusal blok dizilimi -> Tegra X1 Block-Linear (`total_size` bayt)."""
    width_bytes = bw * bpp
    gobs_x = _div_up(width_bytes, 64)
    block_height = 1 << max(0, min(log2_bh, 4))
    block_rows = block_height * 8
    out = bytearray(total_size)
    block_size = 512 * block_height
    row_stride = gobs_x * block_size

    for y in range(bh):
        by = y // block_rows
        y_in_blk = y % block_rows
        gob_y = y_in_blk // 8
        ly = y_in_blk % 8
        src_row = y * width_bytes
        blk_row_base = by * row_stride + gob_y * 512
        y_part = ((ly & 0x06) << 5) | ((ly & 0x01) << 4)
        for gx in range(gobs_x):
            dst_gob = blk_row_base + gx * block_size
            src_x0 = gx * 64
            rem = min(64, width_bytes - src_x0)
            for cx in range(0, rem, 16):
                gob_off = ((cx & 0x20) << 3) | y_part | ((cx & 0x10) << 1)
                d = dst_gob + gob_off
                n = min(16, rem - cx)
                out[d : d + n] = linear[src_row + src_x0 + cx : src_row + src_x0 + cx + n]
    return bytes(out)


def parse_g4tx(data: bytes) -> list[NxtchSlot]:
    """`G4TX` içindeki tüm `NXTCH000` alt-dokularını ayrıştırır."""
    if len(data) < 0x40 or data[:4] != _G4TX_MAGIC:
        raise FormatError("G4TX imzası bulunamadı.")
    slots: list[NxtchSlot] = []
    pos = 0
    idx = 0
    while True:
        at = data.find(_NXTCH_MAGIC, pos)
        if at < 0:
            break
        if at + _NXTCH_HDR_SIZE > len(data):
            raise FormatError("NXTCH000 başlığı kesik.")
        tex_sz, _unk, width, height, _depth, mips, fmt_code, _arr, _mip0 = struct.unpack_from(
            "<QIIIIIIII", data, at + 8
        )
        log2_bh = struct.unpack_from("<I", data, at + 0x74)[0]
        fmt_info = _FORMATS.get(fmt_code)
        if fmt_info is None:
            raise FormatError(f"Desteklenmeyen NXTCH000 biçim kodu: {fmt_code:#x}")
        data_offset = at + _NXTCH_HDR_SIZE
        if data_offset + tex_sz > len(data):
            raise FormatError(f"NXTCH000 alt-doku {idx} ({width}×{height}) dosya sınırını aşıyor.")
        codec, bcn = fmt_info
        slots.append(
            NxtchSlot(
                index=idx,
                header_offset=at,
                data_offset=data_offset,
                data_size=tex_sz,
                width=width,
                height=height,
                mips=max(1, mips),
                fmt_code=fmt_code,
                codec=codec,
                bcn=bcn,
                log2_bh=log2_bh,
            )
        )
        pos = data_offset + tex_sz
        idx += 1
    if not slots:
        raise FormatError("G4TX içinde NXTCH000 alt-dokusu bulunamadı.")
    return slots


def _slot_grid(slot: NxtchSlot) -> tuple[int, int, int]:
    """`(bw, bh, bpp)` değerlerini döndürür (BCn için 4×4 blok, RGBA8 için 1×1 piksel)."""
    if slot.codec == "RGBA8":
        return slot.width, slot.height, 4
    return _div_up(slot.width, 4), _div_up(slot.height, 4), _BLOCK_BYTES


def _decode_linear(linear: bytes, slot: NxtchSlot, bw: int, bh: int) -> Image.Image:
    if slot.codec == "RGBA8":
        return Image.frombytes("RGBA", (bw, bh), linear)
    img = Image.frombytes("RGBA", (bw * 4, bh * 4), linear, "bcn", slot.bcn)
    if img.size != (slot.width, slot.height):
        img = img.crop((0, 0, slot.width, slot.height))
    return img


def decode_slot(data: bytes, slot: NxtchSlot) -> Image.Image:
    """`NXTCH000` alt-dokusunun 0. mip seviyesini RGBA `Image` olarak çözer."""
    bw, bh, bpp = _slot_grid(slot)
    raw = data[slot.data_offset : slot.data_offset + slot.data_size]
    linear = deswizzle_block_linear(raw, bw, bh, bpp, slot.log2_bh)
    return _decode_linear(linear, slot, bw, bh)


def _pad4(img: Image.Image) -> tuple[Image.Image, int, int]:
    w, h = img.size
    pw = max(4, _div_up(w, 4) * 4)
    ph = max(4, _div_up(h, 4) * 4)
    if (pw, ph) == (w, h):
        return img, pw, ph
    canvas = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    canvas.paste(img, (0, 0))
    if pw > w:
        right = img.crop((w - 1, 0, w, h))
        for x in range(w, pw):
            canvas.paste(right, (x, 0))
    if ph > h:
        bottom = canvas.crop((0, h - 1, pw, h))
        for y in range(h, ph):
            canvas.paste(bottom, (0, y))
    return canvas, pw, ph


def _encode_bc7(img: Image.Image) -> bytes:
    if _MISSING_CODEC:
        raise FormatError(f"BC7 kodlayıcı (etcpak) yüklenemedi: {_MISSING_CODEC}")
    padded, pw, ph = _pad4(img.convert("RGBA"))
    raw = padded.tobytes()

    def _run(modes: int) -> bytes:
        params = etcpak.BC7CompressBlockParams()
        params.m_uber_level = _UBER_LEVEL
        params.m_mode_mask = modes
        return bytes(etcpak.compress_bc7(raw, pw, ph, params))

    mixed = _run(_ALL_MODES)
    opaque = _run(_OPAQUE_MODES)
    alpha = padded.getchannel("A").tobytes()
    out = bytearray(mixed)
    bpr = pw // 4
    for by in range(ph // 4):
        for bx in range(bpr):
            start = by * 4 * pw + bx * 4
            if all(alpha[start + r * pw : start + r * pw + 4] == _OPAQUE_ROW for r in range(4)):
                at = (by * bpr + bx) * _BLOCK_BYTES
                out[at : at + _BLOCK_BYTES] = opaque[at : at + _BLOCK_BYTES]
    return bytes(out)


def _encode_bc3(img: Image.Image) -> bytes:
    if _MISSING_CODEC:
        raise FormatError(f"BC3 kodlayıcı (etcpak) yüklenemedi: {_MISSING_CODEC}")
    padded, pw, ph = _pad4(img.convert("RGBA"))
    return bytes(etcpak.compress_bc3(padded.tobytes(), pw, ph))


def _encode_level(img: Image.Image, codec: str) -> bytes:
    if codec == "RGBA8":
        return img.convert("RGBA").tobytes()
    return _encode_bc7(img) if codec == "BC7" else _encode_bc3(img)


def _has_alpha(img: Image.Image) -> bool:
    return img.mode in _ALPHA_MODES or "transparency" in img.info


def _prepare_image(tr_img: Image.Image, orig: Image.Image) -> Image.Image:
    has_a = _has_alpha(tr_img)
    rgba = tr_img.convert("RGBA")
    if rgba.size != orig.size:
        rgba = rgba.resize(orig.size, Image.Resampling.LANCZOS)
    if not has_a:
        rgba.putalpha(orig.getchannel("A"))
    return rgba


def _merge_changed_blocks(orig_lin: bytes, new_lin: bytes, orig_img: Image.Image, new_img: Image.Image) -> bytes:
    w, h = orig_img.size
    bpr = _div_up(w, 4)
    o_raw = orig_img.tobytes()
    n_raw = new_img.tobytes()
    out = bytearray(orig_lin)
    for by in range(_div_up(h, 4)):
        y0 = by * 4
        y1 = min(y0 + 4, h)
        for bx in range(bpr):
            x0 = bx * 4
            x1 = min(x0 + 4, w)
            changed = False
            for y in range(y0, y1):
                s = (y * w + x0) * 4
                e = (y * w + x1) * 4
                if o_raw[s:e] != n_raw[s:e]:
                    changed = True
                    break
            if changed:
                at = (by * bpr + bx) * _BLOCK_BYTES
                out[at : at + _BLOCK_BYTES] = new_lin[at : at + _BLOCK_BYTES]
    return bytes(out)


def patch_g4tx(data: bytes, replacements: dict[int, Image.Image]) -> tuple[bytes, bool]:
    """`G4TX` içindeki belirtilen alt-dokuları günceller; `(yeni_bayt, değişti_mi)`."""
    slots = parse_g4tx(data)
    out = bytearray(data)
    any_changed = False
    for idx, tr_img in sorted(replacements.items()):
        if idx < 0 or idx >= len(slots):
            continue
        slot = slots[idx]
        bw, bh, bpp = _slot_grid(slot)
        orig_raw = data[slot.data_offset : slot.data_offset + slot.data_size]
        orig_lin = deswizzle_block_linear(orig_raw, bw, bh, bpp, slot.log2_bh)
        orig_img = _decode_linear(orig_lin, slot, bw, bh)

        prepared = _prepare_image(tr_img, orig_img)
        if prepared.tobytes() == orig_img.tobytes():
            continue

        new_lin = _encode_level(prepared, slot.codec)
        merged_lin = new_lin if slot.codec == "RGBA8" else _merge_changed_blocks(orig_lin, new_lin, orig_img, prepared)
        swizzled = swizzle_block_linear(merged_lin, bw, bh, bpp, slot.log2_bh, total_size=slot.data_size)
        out[slot.data_offset : slot.data_offset + slot.data_size] = swizzled
        any_changed = True
    return (bytes(out), True) if any_changed else (data, False)


def rel_png_names(vpath: str, count: int) -> list[str]:
    """`data/nx/menu/.../x.g4tx` → göreli PNG adları."""
    rel = vpath[len(MEMBER_PREFIX) :] if vpath.lower().startswith(MEMBER_PREFIX) else vpath
    stem = rel[:-5] if rel.lower().endswith(".g4tx") else rel
    if count == 1:
        return [f"{stem}.png"]
    return [f"{stem}__{i:02d}.png" for i in range(count)]


def _decode_and_save_worker(task: tuple[str, bytes, bool, str]) -> list[str]:
    """Tek bir ham (gerekirse CRILAYLA sıkıştırılmış) `.g4tx` üyesini PNG olarak diske yazar."""
    vpath, raw_blob, is_compressed, orig_dir_str = task
    data = decompress_layla(raw_blob) if is_compressed else raw_blob
    try:
        slots = parse_g4tx(data)
    except FormatError:
        return []
    names = rel_png_names(vpath, len(slots))
    orig_dir = Path(orig_dir_str)
    written: list[str] = []
    for slot, rel in zip(slots, names, strict=True):
        target = orig_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        decode_slot(data, slot).save(target)
        written.append(rel)
    return written


def export(reader: Any, files: Collection[str], folder: Path) -> list[str]:
    """Oyundaki tüm İngilizce `.g4tx` dokularını `folder/orijinal/` altına PNG olarak çıkarır."""
    if arsiv.CPK_LIST_PATH not in files:
        raise FormatError(f"Oyunda '{arsiv.CPK_LIST_PATH}' bulunamadı.")
    orig_dir = folder / "orijinal"
    orig_dir.mkdir(parents=True, exist_ok=True)
    (folder / "turkce").mkdir(parents=True, exist_ok=True)
    readme = folder / "OKUBENI.txt"
    if not readme.exists():
        readme.write_text(_OKUBENI, encoding="utf-8")

    cfg = reader.read(arsiv.CPK_LIST_PATH) if hasattr(reader, "read") else reader(arsiv.CPK_LIST_PATH)
    pack_map = cpk_list.parse_pack_map(cfg)
    by_pack: dict[str, list[str]] = defaultdict(list)
    for vpath, pack in sorted(pack_map.items()):
        if is_english_graphic(vpath) and pack in files:
            by_pack[pack].append(vpath)

    written: list[str] = []
    max_workers = max(1, min(os.cpu_count() or 4, 8))
    use_procs = __name__.startswith("eklentiler.")
    pool_cls = ProcessPoolExecutor if use_procs else ThreadPoolExecutor

    with pool_cls(max_workers=max_workers) as pool:
        for pack, vpaths in sorted(by_pack.items()):
            cf = reader.cpk(pack)
            tasks: list[tuple[str, bytes, bool, str]] = []
            for vpath in vpaths:
                entry = cf.entries.get(vpath)
                if entry is None:
                    continue
                raw = cf.storage.read(entry.offset, entry.size)
                is_comp = entry.size != entry.extract_size or raw.startswith(b"CRILAYLA")
                tasks.append((vpath, raw, is_comp, str(orig_dir)))
            for rels in pool.map(_decode_and_save_worker, tasks, chunksize=4 if use_procs else 1):
                written.extend(rels)
    return sorted(written)


def _normalize_ok_rel(rel: str) -> tuple[str, bool]:
    """Herhangi bir `.../ok/<dosya>.png` yolunu `.../<dosya>.png` hedefine eşler (`(hedef, ok_mu)`)."""
    parts = rel.split("/")
    if len(parts) >= 2 and parts[-2] == "ok":
        return "/".join([*parts[:-2], parts[-1]]), True
    return rel, False


def _collect_turkish_pngs(tr_dir: Path) -> dict[str, dict[int, Path]]:
    """`turkce/` altındaki PNG'leri ``sanal_g4tx_yolu -> {alt_doku_indeksi: png_yolu}`` olarak toplar.

    Herhangi bir `.../ok/<ad>.png` alt klasöründeki tamamlanmış görseller üst klasördeki
    `.../<ad>.g4tx` yoluna eşlenir ve kök klasördeki kopyadan önceliklidir. `_` ile başlayan
    çalışma/QA alt klasörleri atlanır.
    """
    grouped: dict[str, dict[int, Path]] = {}
    if not tr_dir.is_dir():
        return grouped
    normal: list[tuple[str, Path]] = []
    priority: list[tuple[str, Path]] = []
    for png in sorted(tr_dir.rglob("*.png")):
        rel = png.relative_to(tr_dir).as_posix()
        if any(part.startswith("_") for part in rel.split("/")[:-1]):
            continue
        target_rel, is_ok = _normalize_ok_rel(rel)
        if is_ok:
            priority.append((target_rel, png))
        else:
            normal.append((target_rel, png))
    for rel, png in normal + priority:
        stem = rel[:-4]
        match = _MULTI_RE.match(stem)
        if match:
            base, sub_idx = match.group(1), int(match.group(2))
        else:
            base, sub_idx = stem, 0
        vpath = f"{MEMBER_PREFIX}{base}.g4tx"
        grouped.setdefault(vpath, {})[sub_idx] = png
    return grouped


def apply(read: Callable[[str], bytes], files: Collection[str], game_dir: Path | None) -> Derived:
    """`grafik_temizleme/turkce/` içindeki değişen PNG'leri ilgili orijinal CPK paketlerine geri yazar."""
    out = Derived()
    arsiv.set_pack_redirects({})
    if game_dir is None or arsiv.CPK_LIST_PATH not in files:
        return out
    folder = game_dir / FOLDER
    if not folder.is_dir():
        return out
    if legacy_ignored(folder):
        out.warnings.append(legacy_ignored_warning())
    tr_dir = turkish_dir(folder)
    wanted = _collect_turkish_pngs(tr_dir)
    if not wanted:
        return out

    # Özgün PNG klasörü varsa, orijinaliyle piksel olarak birebir aynı kalanları CPK açmadan ele
    orig_dir = folder / "orijinal"
    if orig_dir.is_dir():
        filtered: dict[str, dict[int, Path]] = {}
        for vpath, sub_map in wanted.items():
            kept: dict[int, Path] = {}
            for sub_idx, png_path in sub_map.items():
                rel_p, _ = _normalize_ok_rel(png_path.relative_to(tr_dir).as_posix())
                orig_png = orig_dir / rel_p
                if orig_png.is_file():
                    if orig_png.read_bytes() == png_path.read_bytes():
                        continue
                    with Image.open(orig_png) as oim, Image.open(png_path) as tim:
                        if oim.size == tim.size and oim.convert("RGBA").tobytes() == tim.convert("RGBA").tobytes():
                            continue
                kept[sub_idx] = png_path
            if kept:
                filtered[vpath] = kept
        wanted = filtered
        if not wanted:
            return out

    pack_map = cpk_list.parse_pack_map(read(arsiv.CPK_LIST_PATH))
    by_pack: dict[str, list[tuple[str, dict[int, Path]]]] = defaultdict(list)
    for vpath, sub_map in sorted(wanted.items()):
        pack = pack_map.get(vpath)
        if pack is None or pack not in files:
            out.warnings.append(f"Grafik eşleşmedi (oyunda yok): {vpath}")
            continue
        by_pack[pack].append((vpath, sub_map))

    total_patched = 0
    for pack, items in sorted(by_pack.items()):
        cf = CpkFile(_BytesStorage(read(pack)), pack)  # type: ignore[arg-type]
        pack_changes: dict[str, bytes] = {}
        for vpath, sub_map in items:
            if vpath not in cf.entries:
                out.warnings.append(f"Grafik CPK içinde bulunamadı: {pack}>{vpath}")
                continue
            orig_g4tx = cf.read(vpath)
            imgs: dict[int, Image.Image] = {}
            for sub_idx, png_path in sub_map.items():
                with Image.open(png_path) as im:
                    imgs[sub_idx] = im.copy()
            patched, changed = patch_g4tx(orig_g4tx, imgs)
            if changed:
                pack_changes[vpath] = patched
                total_patched += 1
        if pack_changes:
            out.files[pack] = arsiv.rebuild_cpk_preserving_dedup(cf, pack_changes, compress=True)

    if total_patched:
        out.notes.append(
            f"Grafik yaması: {total_patched} İngilizce G4TX dokusu ({len(out.files)} orijinal CPK paketi) güncellendi."
        )
    return out
