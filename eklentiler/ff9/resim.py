"""FINAL FANTASY IX (Switch) yazılı görsel çıkarıcı ve yerleştirici.

`Data/resources.assets` (+ `.resS`) içindeki yazılı arayüz, başlık ve kart oyunu
dokularını `grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarır; `turkce/`
klasörüne konulan aynı adlı Türkçe PNG'leri dışa aktarmada geri yerleştirir.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import UnityPy
from PIL import Image

# Yazı içeren doku önekleri / tam yolları (`Data/resources.assets` ResourceManager)
TEXT_TEXTURE_PREFIXES = (
    "embeddedasset/ui/sprites/us/",
    "embeddedasset/ui/atlas/",
    "embeddedasset/quadmist/atlas/quadmist_text_us",
    "embeddedasset/endgame/card_text_us",
    "embeddedasset/endgame/prefabs/endgame atlas",
)
TEXT_TEXTURE_EXACT = frozenset(
    {
        "embeddedasset/ui/sprites/gameover",
        "embeddedasset/ui/sprites/splash_title",
        "embeddedasset/ui/materials/title_logo",
    }
)
# Yazı içermeyen atlaslar (ikon, yüz portresi, pencere çerçevesi)
SKIP_ATLAS_NAMES = frozenset(
    {
        "face atlas",
        "gray atlas",
        "blue atlas",
        "tutorial jp atlas",
        "ending text fr it es atlas",
    }
)


def is_text_texture_path(rm_path: str) -> bool:
    low = rm_path.lower()
    if low in TEXT_TEXTURE_EXACT:
        return True
    if low.startswith("embeddedasset/ui/atlas/"):
        name = low.rsplit("/", 1)[-1]
        return name not in SKIP_ATLAS_NAMES
    return any(low.startswith(p) for p in TEXT_TEXTURE_PREFIXES)


def safe_png_name(rm_path: str) -> str:
    """ResourceManager yolundan düz, çakışmasız PNG dosya adı üretir."""
    rel = rm_path.lower().removeprefix("embeddedasset/")
    return rel.replace("/", "__").replace(" ", "_") + ".png"


def _load_rm_textures(ggm_bytes: bytes) -> dict[int, str]:
    env = UnityPy.load(ggm_bytes)
    out: dict[int, str] = {}
    for obj in env.objects:
        if obj.type.name == "ResourceManager":
            for k, pptr in obj.read().m_Container:
                if pptr.file_id == 3 and is_text_texture_path(k):
                    out[pptr.path_id] = k
    return out


def export_originals(
    read: Callable[[str], bytes],
    files: list[str],
    out_dir: Path,
) -> list[str]:
    """Yazılı dokuları `out_dir` (`grafik_temizleme/orijinal/`) içine düz PNG olarak çıkarır."""
    if "Data/globalgamemanagers" not in files or "Data/resources.assets" not in files:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    rm_tex = _load_rm_textures(read("Data/globalgamemanagers"))

    env = UnityPy.Environment()
    env.load_file(read("Data/resources.assets"), name="resources.assets")
    if "Data/resources.assets.resS" in files:
        env.load_file(read("Data/resources.assets.resS"), name="resources.assets.resS")
    exported: list[str] = []
    for obj in sorted(env.objects, key=lambda o: o.path_id):
        if obj.type.name != "Texture2D" or obj.path_id not in rm_tex:
            continue
        rm_path = rm_tex[obj.path_id]
        fname = safe_png_name(rm_path)
        try:
            img = obj.read().image
        except (ValueError, RuntimeError, OSError):
            continue
        img.save(out_dir / fname, format="PNG")
        exported.append(fname)
    return exported


def apply_turkish_textures(
    env: UnityPy.Environment,
    rm_tex: dict[int, str],
    turkish_dir: Path,
) -> list[str]:
    """`turkish_dir` içindeki eşleşen PNG'leri `resources.assets` içine yazar."""
    if not turkish_dir.is_dir():
        return []
    available = {p.name.lower(): p for p in turkish_dir.iterdir() if p.suffix.lower() == ".png"}
    if not available:
        return []

    applied: list[str] = []
    for obj in env.objects:
        if obj.type.name != "Texture2D" or obj.path_id not in rm_tex:
            continue
        rm_path = rm_tex[obj.path_id]
        fname = safe_png_name(rm_path)
        png_path = available.get(fname.lower())
        if png_path is None:
            continue
        d = obj.read()
        with Image.open(png_path) as im:
            rgba = im.convert("RGBA")
            if rgba.size != (d.m_Width, d.m_Height):
                rgba = rgba.resize((d.m_Width, d.m_Height), Image.Resampling.LANCZOS)
            d.image = rgba
            d.save()
            applied.append(fname)
    return applied
