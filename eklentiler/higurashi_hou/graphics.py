"""Higurashi Hou grafik çıkarma (`orijinal/`) ve Türkçe geri paketleme (`turkce/`).

Tüm çıktılar **tek bir düz klasöre** (`<hedef>/orijinal/`) yazılır; adlandırma:
- `TXA4` sprite'ları: `txa__<dosya>__<sprite>.png` (ör. `txa__adv__sysmenu.png`, `txa__manual__page01.png`)
- `PIC4` resimleri: `pic__<yol_alt_cizgili>.png` (ör. `pic__picture_t_ad001.png`, `pic__picture_c_end04_hir.png`)

`turkce/` klasörüne aynı adla konan PNG'ler dışa aktarmada otomatik olarak `patch.rom` içine
orijinal biçim ve boyutta geri paketlenir.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from PIL import Image

from nxceviri.core.formats.base import FormatError

from . import rom2, txa_pic

ROOT_TXA_NAMES: tuple[str, ...] = (
    "adv.txa",
    "bgmmode.txa",
    "cgmode.txa",
    "charsel.txa",
    "chart.txa",
    "config.txa",
    "effects.txa",
    "kakera.txa",
    "kakeraget.txa",
    "logview.txa",
    "manual.txa",
    "moviemode.txa",
    "msgtex.txa",
    "otsuget.txa",
    "quiz.txa",
    "saveload.txa",
    "snrsel.txa",
    "splash.txa",
    "systex.txa",
    "tipsget.txa",
    "tipsmode.txa",
    "title.txa",
)


def _pic_flat_name(member: str) -> str:
    stem = member.replace("\\", "/")
    if stem.lower().endswith(".pic"):
        stem = stem[:-4]
    return "pic__" + stem.replace("/", "_") + ".png"


def _txa_flat_name(txa_member: str, sprite_name: str) -> str:
    stem = txa_member.replace("\\", "/")
    if stem.lower().endswith(".txa"):
        stem = stem[:-4]
    safe_spr = sprite_name.replace("/", "_").replace("\\", "_")
    return f"txa__{stem.replace('/', '_')}__{safe_spr}.png"


def export_graphics(
    read: Callable[[str], bytes],
    files: Mapping[str, Any],
    folder: Path,
    *,
    include_pic_prefixes: tuple[str, ...] = ("picture/t/", "picture/c/", "picture/q/", "picture/x/"),
    include_all_root_txa: bool = True,
) -> list[str]:
    """Orijinal Japonca `TXA4` ve `PIC4` görsellerini `<folder>/orijinal/` altına düz PNG çıkarır."""
    out_dir = folder / "orijinal"
    out_dir.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []

    # Güncelleme (patch.rom) önce, yoksa base (data.rom)
    def read_rom_member(member: str) -> bytes | None:
        for arch in ("patch.rom", "data.rom"):
            if arch in files:
                try:
                    raw = read(f"{arch}>{member}")
                    if raw:
                        return raw
                except (KeyError, OSError, FormatError):
                    continue
        return None

    # 1) Kök TXA4 dosyaları (manual.txa, config.txa, title.txa, ...)
    if include_all_root_txa:
        for txa_name in ROOT_TXA_NAMES:
            raw = read_rom_member(txa_name)
            if raw is None or not raw.startswith(txa_pic.TXA4_MAGIC):
                continue
            for entry in txa_pic.parse_txa4_entries(raw):
                try:
                    img = txa_pic.decode_txa4_sprite(raw, entry)
                except FormatError:
                    continue
                fname = _txa_flat_name(txa_name, entry.name)
                img.save(out_dir / fname)
                exported.append(fname)

    # 2) PIC4 dosyaları (tüm `picture/t/` ve `picture/c/` dahil)
    # Üye listesini `files` yerine `read_rom_member` değil, `list_rom2_entries` üzerinden almak için
    # doğrudan `export_from_game_view` yardımcısı aşağıdadır.
    return exported


def export_from_rom2_readers(
    patch_reader: rom2.Rom2Reader | None,
    data_reader: rom2.Rom2Reader,
    out_dir: Path,
    *,
    include_pic_prefixes: tuple[str, ...] = ("picture/t/", "picture/c/", "picture/q/", "picture/x/"),
    include_all_root_txa: bool = True,
) -> tuple[list[str], list[str]]:
    """`Rom2Reader` nesnelerinden tüm seçili `TXA4` + `PIC4` görsellerini düz `out_dir`'e çıkarır.

    Dönüş: (`exported_filenames`, `skipped_errors`)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    errors: list[str] = []

    patch_members = set(patch_reader.members()) if patch_reader is not None else set()
    data_members = set(data_reader.members())
    all_members = sorted(patch_members | data_members)

    def read_member(m: str) -> bytes:
        if patch_reader is not None and m in patch_members:
            return patch_reader.read(m)
        return data_reader.read(m)

    if include_all_root_txa:
        for m in all_members:
            if "/" not in m and m.lower().endswith(".txa"):
                raw = read_member(m)
                if not raw.startswith(txa_pic.TXA4_MAGIC):
                    continue
                for entry in txa_pic.parse_txa4_entries(raw):
                    try:
                        img = txa_pic.decode_txa4_sprite(raw, entry)
                    except (FormatError, ValueError, IndexError) as exc:
                        errors.append(f"{m}:{entry.name}: {exc}")
                        continue
                    fname = _txa_flat_name(m, entry.name)
                    img.save(out_dir / fname)
                    exported.append(fname)

    for m in all_members:
        if m.lower().endswith(".pic") and any(m.startswith(p) for p in include_pic_prefixes):
            raw = read_member(m)
            if not raw.startswith(txa_pic.PIC4_MAGIC):
                continue
            try:
                img = txa_pic.decode_pic4(raw)
            except (FormatError, ValueError, IndexError) as exc:
                errors.append(f"{m}: {exc}")
                continue
            fname = _pic_flat_name(m)
            img.save(out_dir / fname)
            exported.append(fname)

    return exported, errors


def collect_turkish_graphics(
    read: Callable[[str], bytes],
    files: Mapping[str, Any],
    turkish_dir: Path,
) -> dict[str, bytes]:
    """`grafik_temizleme/turkce/` içindeki PNG'leri `patch.rom` üyeleri olarak geri paketler."""
    if not turkish_dir.is_dir():
        return {}

    def read_rom_member(member: str) -> bytes | None:
        for arch in ("patch.rom", "data.rom"):
            if arch in files:
                try:
                    raw = read(f"{arch}>{member}")
                    if raw:
                        return raw
                except (KeyError, OSError, FormatError):
                    continue
        return None

    txa_replacements: dict[str, dict[str, Image.Image]] = {}
    out_members: dict[str, bytes] = {}

    for png in sorted(turkish_dir.glob("*.png")):
        stem = png.stem
        if stem.startswith("txa__"):
            parts = stem.split("__", 2)
            if len(parts) == 3:
                txa_member = parts[1].replace("_", "/") + ".txa"
                # Kök TXA'larda alt çizgiyi koru
                if read_rom_member(parts[1] + ".txa") is not None:
                    txa_member = parts[1] + ".txa"
                sprite = parts[2]
                txa_replacements.setdefault(txa_member, {})[sprite] = Image.open(png).convert("RGBA")
        elif stem.startswith("pic__"):
            raw_name = stem[5:]
            # `picture_t_ad001` -> `picture/t/ad001.pic`
            candidates = [
                raw_name.replace("picture_", "picture/", 1).replace("_", "/", 1) + ".pic",
                raw_name.replace("_", "/") + ".pic",
            ]
            for cand in candidates:
                orig = read_rom_member(cand)
                if orig is not None and orig.startswith(txa_pic.PIC4_MAGIC):
                    out_members[cand] = txa_pic.rebuild_pic4_from_image(orig, Image.open(png).convert("RGBA"))
                    break

    for txa_member, rep_map in txa_replacements.items():
        orig = read_rom_member(txa_member)
        if orig is not None and orig.startswith(txa_pic.TXA4_MAGIC):
            out_members[txa_member] = txa_pic.rebuild_txa4(orig, rep_map)

    return out_members
