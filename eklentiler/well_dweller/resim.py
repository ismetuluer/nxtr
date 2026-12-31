"""Well Dweller yazılı sprite görselleri: çıkarma (`orijinal/`) ve geri yerleştirme (`turkce/`).

Tüm yazılı görseller `game.win` içindeki `TXTR` (PNG) atlaslarında bulunur.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from PIL import Image

from nxceviri.core.formats.derived import legacy_ignored, legacy_ignored_warning, turkish_dir

from . import gmwin

#: (çıktı PNG dosya adı, sprite adı, kare indeksi, kısa Türkçe açıklama)
TEXT_SPRITE_TARGETS: tuple[tuple[str, str, int, str], ...] = (
    ("s_lang0.png", "s_lang0", 0, "Dil seçim ekranı düğmesi: ENGLISH -> TÜRKÇE"),
    ("s_book_covers_0.png", "s_book_covers", 0, "Hikâye kitabı kapağı 1: THE WELL DWELLER"),
    ("s_book_covers_1.png", "s_book_covers", 1, "Hikâye kitabı kapağı 2: THE WITCH'S BARGAIN"),
    ("s_book_covers_2.png", "s_book_covers", 2, "Hikâye kitabı kapağı 3: THE DOLLMAKER"),
    ("s_book_covers_3.png", "s_book_covers", 3, "Hikâye kitabı kapağı 4: THE LOOKOUT TOWER"),
    ("s_not_blank_ui_0.png", "s_not_blank_ui", 0, "Küçük kitap simgesi 1: THE WELL DWELLER"),
    ("s_not_blank_ui_12.png", "s_not_blank_ui", 12, "Küçük kitap simgesi 2: THE WITCH'S BARGAIN"),
    ("s_not_blank_ui_22.png", "s_not_blank_ui", 22, "Küçük kitap simgesi 3: THE DOLLMAKER"),
    ("s_not_blank_ui_31.png", "s_not_blank_ui", 31, "Küçük kitap simgesi 4: THE LOOKOUT TOWER"),
    ("s_banner_sq1.png", "s_banner_sq1", 0, "Oyun içi pankart: HAPPY BIRTHDAY SQUINTON!"),
    ("s_wanted1.png", "s_wanted1", 0, "Aranıyor posteri 1: WANTED"),
    ("s_wanted2.png", "s_wanted2", 0, "Aranıyor posteri 2: WANTED"),
    ("s_logo.png", "s_logo", 0, "Ana başlık logosu (isteğe bağlı): Well Dweller"),
)


def _find_game_win_path(files: Iterable[str]) -> str | None:
    for f in files:
        if f.replace("\\", "/").rsplit("/", 1)[-1].lower() == "game.win":
            return f
    return None


def export_originals(
    read: Callable[[str], bytes],
    files: Iterable[str],
    dest_dir: Path,
) -> list[str]:
    """`game.win` içindeki yazılı sprite görsellerini tek düz `orijinal/` klasörüne PNG çıkarır."""
    gm_path = _find_game_win_path(files)
    if gm_path is None:
        return []
    gm_data = read(gm_path)
    parsed = gmwin.parse_game_win(gm_data)

    wanted_names = {spr for _, spr, _, _ in TEXT_SPRITE_TARGETS}
    frames = gmwin.find_sprite_frames(gm_data, parsed, wanted_names)

    orig_dir = dest_dir / "orijinal"
    tr_dir = dest_dir / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    tex_cache: dict[int, Image.Image] = {}
    exported: list[str] = []
    oku_lines = [
        "# Well Dweller — Yazılı Görseller (grafik_temizleme)",
        "",
        "- `orijinal/` klasöründeki PNG dosyalarına DOKUNMAYIN.",
        "- Türkçeleştirdiğiniz görselleri AYNI ADLA `turkce/` klasörüne koyun.",
        "- Dışa aktarma yalnızca özgünden farklı PNG dosyalarını `game.win` içine otomatik yazar.",
        "",
        "| Dosya | Boyut | TXTR | Açıklama |",
        "|---|---|---|---|",
    ]

    for png_name, spr_name, fi, desc in TEXT_SPRITE_TARGETS:
        sf = frames.get((spr_name, fi))
        if sf is None:
            continue
        tp = sf.tpag
        if tp.tex_id not in tex_cache:
            tex_cache[tp.tex_id] = gmwin.read_texture_image(gm_data, parsed, tp.tex_id)
        crop = tex_cache[tp.tex_id].crop((tp.src_x, tp.src_y, tp.src_x + tp.src_w, tp.src_y + tp.src_h))
        crop.save(orig_dir / png_name)
        exported.append(png_name)
        oku_lines.append(f"| `{png_name}` | {tp.src_w}×{tp.src_h} | TXTR[{tp.tex_id}] | {desc} |")

    (dest_dir / "OKU.md").write_text("\n".join(oku_lines) + "\n", encoding="utf-8")
    return exported


def apply_turkish_graphics(
    gm_data: bytes,
    parsed: gmwin.ParsedGmWin,
    tex_cache: dict[int, Image.Image],
    game_dir: Path | None,
) -> tuple[list[str], list[str]]:
    """`grafik_temizleme/turkce/` içindeki değişmiş PNG'leri ilgili `TXTR` atlaslarına basar."""
    if game_dir is None:
        return [], []
    gfx_root = game_dir / "grafik_temizleme"
    warnings: list[str] = []
    if legacy_ignored(gfx_root):
        warnings.append(legacy_ignored_warning())
    tr_dir = turkish_dir(gfx_root)
    if not tr_dir.is_dir():
        return [], warnings

    wanted_names = {spr for _, spr, _, _ in TEXT_SPRITE_TARGETS}
    frames = gmwin.find_sprite_frames(gm_data, parsed, wanted_names)
    applied: list[str] = []

    for png_name, spr_name, fi, _ in TEXT_SPRITE_TARGETS:
        tr_path = tr_dir / png_name
        if not tr_path.is_file():
            continue
        sf = frames.get((spr_name, fi))
        if sf is None:
            continue
        tp = sf.tpag
        if tp.tex_id not in tex_cache:
            tex_cache[tp.tex_id] = gmwin.read_texture_image(gm_data, parsed, tp.tex_id)
        atlas = tex_cache[tp.tex_id]
        orig_crop = atlas.crop((tp.src_x, tp.src_y, tp.src_x + tp.src_w, tp.src_y + tp.src_h))
        new_img = Image.open(tr_path).convert("RGBA")
        if new_img.size != (tp.src_w, tp.src_h):
            new_img = new_img.resize((tp.src_w, tp.src_h), Image.Resampling.LANCZOS)
        # Bayt düzeyinde kıyas: değişmemiş görselleri atla
        if new_img.tobytes() == orig_crop.tobytes():
            continue
        atlas.paste(new_img, (tp.src_x, tp.src_y))
        applied.append(png_name)

    return applied, warnings
