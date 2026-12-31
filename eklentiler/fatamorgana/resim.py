"""The House in Fata Morgana yazılı görsel çıkarıcı ve geri yazıcı."""

from __future__ import annotations

from collections.abc import Callable, Collection
from pathlib import Path

import UnityPy
from PIL import Image

from nxceviri.core.formats.derived import turkish_dir

_LYRICS_BUNDLE = "Data/StreamingAssets/AssetBundles/Switch/lyrics_en"
_UI_BUNDLE = "Data/StreamingAssets/AssetBundles/Switch/ui_images"
_BG_BUNDLE = "Data/StreamingAssets/AssetBundles/Switch/bgimage"

_EXACT_TEXT_UI_NAMES = {
    "FataLogoSample",
    "Config_title",
    "Config_option",
    "Config_option_Shine",
    "Config_select_01",
    "Config_select_01_Shine",
    "Config_select_02",
    "Config_select_02_Shine",
    "Load_title",
    "Save_title",
    "SaveLoad_NoData",
    "SaveLoad_NoData2",
    "SaveLoad_NoData_Shine",
    "SaveLoad_new",
    "Ex_VoiceCollection_title",
    "Ex_VoiceSave_title",
    "Ex_ConcertHall_ lyrics",
    "Ex_ConcertHall_note",
    "UI_Playback_play",
    "UI_Playback_play_Shine",
    "UI_Playback_skip",
    "UI_Playback_skip_Shine",
    "UI_push_A",
    "UI_push_A_Shine",
    "select_YN_01",
    "select_YN_02",
    "select_choice_01",
    "select_choice_02_",
    "select_choice_02_selected",
    "select_choice_03",
    "select_choice_03_Shine",
    "Backlog_01",
    "EndingList_title",
    "EndingList_01",
    "Extra_title",
    "Ex_01",
    "Ex_01_Shine",
    "Ex_02",
    "Ex_ArtGallery",
    "Ex_ArtGallery_title",
    "Ex_ArtGallery2_footer",
    "Ex_ConcertHall_title",
    "Password_title",
    "Ex_ShortStory_title",
    "Ex_ShortStory_01",
    "Ex_ShortStory_01_Shine",
}

_BG_TEXT_NAMES = {
    "注意書き",
    "導入",
    "滅びゆく物語に",
    "滅びゆく物語に2",
    "キャプション一章",
    "FDH_タイトル1",
    "FDH_タイトル2",
    "FDH_エンド",
    "FDH_エンド2",
    "FD_タイトル背景",
    "FD_タイトル背景2",
    "FD_タイトル背景3",
    "FDA_プロローグ1",
    "FDA_プロローグ2",
    "FDA_プロローグ3",
    "FDA_プロローグ4",
    "FDA_プロローグ5",
    "FDA_プロローグ6",
    "FDA_プロローグ7",
    "FD_エンディング1",
    "FD_エンディング2",
    "FD_エンディング3",
    "FD_エンディング4",
    "FD_エンディング5",
    "FD_エンディング5A",
    "FD_エンディング5B",
    "FD_エンディング5C",
    "FD_エンディング6",
    "FD_エンディング7",
    "FD_エンディング8",
    "FD_エンディングen",
    "fata1",
    "fata2",
    "fata3",
    "fata4",
    "vita_sb_09_a",
    "vita_sb_09_b",
    "vita_sb_09_c",
    "vita_sb_09_d",
    "vita_sb_09_e",
    "vita_sb_09_f",
    "vita_sb_09_g",
    "vita_sb_09_h",
    "vita_sb_09_i",
    "vita_sb_09_j",
    "vita_sb_09_k",
    "vita_sb_09_l",
    "1door",
    "1door_b",
    "2door",
    "2door_b",
    "3door",
    "3door_b",
    "4door",
    "4door_b",
    "4door_c",
    "4door_d",
    "4door_e",
    "5door",
    "6door",
    "6door_b",
    "7door",
    "7door_b",
    "8door",
    "8door_b",
    "8door_c",
    "8door_d",
    "8door_e",
    "hatenadoor",
    "hatenadoor_b",
    "7章_最初から",
    "7章_最初から2",
    "8章_世界に光を",
    "8章_世界に光を2",
    "FD_それから",
    "FD_それから2",
    "FD_エンド",
    "FD_前編終わり",
    "FD_前編終わり 1",
    "FD_四年前",
    "FD_広い世界",
    "FD_広い世界2",
    "FD_広い世界3",
    "sihen_1",
    "sihen_2",
    "sihen_3",
    "sihen_4",
    "sihen_5",
    "sihen_6",
    "sihen_7",
    "sihen_8",
    "sihen_9",
    "お兄さま",
    "ラスト_共に生きよう",
    "ラスト_共に生きよう2",
    "ラスト_共に生きよう3",
    "ラスト_共に生きよう4",
    "ラスト_共に生きよう5",
    "ラスト_待っているから",
    "ラスト_待っているから2",
    "ラスト_待っているから3",
    "ラスト_待っているから4",
    "ラスト_迎えにきた",
    "ラスト_迎えにきた2",
    "ラスト_迎えにきた3",
    "ラスト_迎えにきた4",
    "幸せよ",
    "幸せよ2",
    "聖なるかな",
    "聖なるかな2",
    "聖なるかな3",
    "聖なるかな4",
    "聖なるかな5",
    "聖なるかな6",
    "聖なるかな7",
}

_TEXT_UI_PREFIXES = (
    "BG_mainmenu_",
    "Config_Voice_",
)

_ASSETS_WITH_UI = (
    "Data/resources.assets",
    "Data/sharedassets0.assets",
    "Data/sharedassets1.assets",
    "Data/sharedassets2.assets",
    "Data/sharedassets6.assets",
    "Data/sharedassets7.assets",
    "Data/sharedassets8.assets",
    "Data/sharedassets9.assets",
    "Data/sharedassets11.assets",
    "Data/sharedassets12.assets",
)

# Metin yamasıyla aynı dosyada bulunan .assets yolları (bunlar game_file_patches üzerinden işlenir)
TEXT_ASSET_PATHS = frozenset({
    "Data/resources.assets",
    "Data/sharedassets9.assets",
    "Data/sharedassets10.assets",
})


def _is_text_ui_name(name: str) -> bool:
    return name in _EXACT_TEXT_UI_NAMES or name.startswith(_TEXT_UI_PREFIXES)


def _load_env_with_ress(read: Callable[[str], bytes], files: Collection[str], path: str) -> UnityPy.Environment:
    env = UnityPy.load(read(path))
    ress = f"{path}.resS"
    if ress in files:
        env.load_file(read(ress), name=Path(ress).name)
    return env


def export_originals(
    read: Callable[[str], bytes],
    files: Collection[str],
    out_dir: Path,
) -> list[str]:
    """Tüm yazılı görselleri tek düz `orijinal/` klasörüne PNG olarak çıkarır."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir.parent / "turkce").mkdir(parents=True, exist_ok=True)

    exported: list[str] = []
    seen_names: set[str] = set()

    # 1. lyrics_en (30 şarkı sözü görseli)
    if _LYRICS_BUNDLE in files:
        env = UnityPy.load(read(_LYRICS_BUNDLE))
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                d = obj.read()
                name = getattr(d, "m_Name", "")
                if not name or name in seen_names:
                    continue
                fname = f"{name}.png"
                d.image.save(out_dir / fname)
                seen_names.add(name)
                exported.append(fname)

    # 2. resources.assets + sharedassets*.assets yazılı arayüz dokuları
    for apath in _ASSETS_WITH_UI:
        if apath not in files:
            continue
        env = _load_env_with_ress(read, files, apath)
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                d = obj.read()
                name = getattr(d, "m_Name", "")
                if not name or not _is_text_ui_name(name) or name in seen_names:
                    continue
                fname = f"{name}.png"
                d.image.save(out_dir / fname)
                seen_names.add(name)
                exported.append(fname)

    # 3. ui_images içindeki yazılı dokular (FataLogoSample vb.)
    if _UI_BUNDLE in files:
        env = UnityPy.load(read(_UI_BUNDLE))
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                d = obj.read()
                name = getattr(d, "m_Name", "")
                if not name or not _is_text_ui_name(name) or name in seen_names:
                    continue
                fname = f"{name}.png"
                d.image.save(out_dir / fname)
                seen_names.add(name)
                exported.append(fname)

    # 4. bgimage içindeki yazılı başlık/uyarı/kapı kartları
    if _BG_BUNDLE in files:
        env = UnityPy.load(read(_BG_BUNDLE))
        for obj in env.objects:
            if obj.type.name == "Texture2D":
                d = obj.read()
                name = getattr(d, "m_Name", "")
                if not name or name not in _BG_TEXT_NAMES or name in seen_names:
                    continue
                fname = f"{name}.png"
                d.image.save(out_dir / fname)
                seen_names.add(name)
                exported.append(fname)

    return sorted(exported)


def load_changed_images(game_dir: Path | None) -> dict[str, Image.Image]:
    """`grafik_temizleme/turkce/` içinde `orijinal/` ile farklı olan PNG'leri yükler."""
    if game_dir is None:
        return {}
    gdir = game_dir / "grafik_temizleme"
    tdir = turkish_dir(gdir)
    odir = gdir / "orijinal"
    if tdir is None or not tdir.is_dir():
        return {}

    changed_imgs: dict[str, Image.Image] = {}
    for png in tdir.glob("*.png"):
        orig = odir / png.name
        if orig.is_file() and orig.read_bytes() == png.read_bytes():
            continue
        changed_imgs[png.stem] = Image.open(png).convert("RGBA")
    return changed_imgs


def patch_single_bundle_or_asset(
    raw_bytes: bytes,
    changed_imgs: dict[str, Image.Image],
    *,
    ress_bytes: bytes | None = None,
    ress_name: str = "",
) -> tuple[bytes, bool]:
    """Tek bir `.assets` veya `AssetBundle` içindeki değişen Türkçe görselleri uygular."""
    if not changed_imgs:
        return raw_bytes, False
    env = UnityPy.load(raw_bytes)
    if ress_bytes is not None and ress_name:
        env.load_file(ress_bytes, name=ress_name)
    dirty = False
    for obj in env.objects:
        if obj.type.name == "Texture2D":
            d = obj.read()
            name = getattr(d, "m_Name", "")
            if name in changed_imgs:
                img = changed_imgs[name]
                if img.size != (d.m_Width, d.m_Height):
                    img = img.resize((d.m_Width, d.m_Height), Image.Resampling.LANCZOS)
                d.image = img
                if hasattr(d, "m_StreamData"):
                    d.m_StreamData.size = 0
                    d.m_StreamData.offset = 0
                    d.m_StreamData.path = ""
                d.save()
                dirty = True
    if not dirty:
        return raw_bytes, False
    # UnityFS paketlerini LZ4 ile sıkıştırarak kaydet (25 MB -> 70 MB şişmesini önler)
    if raw_bytes.startswith(b"UnityFS\x00"):
        return env.file.save(packer="lz4"), True
    return env.file.save(), True


def load_patched_videos(game_dir: Path | None) -> dict[str, bytes]:
    """`grafik_temizleme/video/` altındaki altyazılı `.mp4` dosyalarını RomFS yollarıyla döndürür."""
    if game_dir is None:
        return {}
    vdir = game_dir / "grafik_temizleme" / "video"
    if not vdir.is_dir():
        return {}
    out: dict[str, bytes] = {}
    for mp4 in vdir.glob("*.mp4"):
        out[f"Data/StreamingAssets/movie_fullHD/{mp4.name}"] = mp4.read_bytes()
    return out


def patch_non_text_graphics(
    read: Callable[[str], bytes],
    files: Collection[str],
    game_dir: Path | None,
    already_modified: dict[str, bytes],
) -> dict[str, bytes]:
    """Metin içermeyen dosya ve paketlerdeki değişen görselleri günceller."""
    changed_imgs = load_changed_images(game_dir)
    if not changed_imgs:
        return {}

    out: dict[str, bytes] = {}
    targets = [
        _LYRICS_BUNDLE,
        *(p for p in _ASSETS_WITH_UI if p not in TEXT_ASSET_PATHS),
        _UI_BUNDLE,
        _BG_BUNDLE,
    ]
    for path in targets:
        if path not in files:
            continue
        raw_bytes = already_modified.get(path) or read(path)
        ress = f"{path}.resS"
        ress_bytes = read(ress) if (ress in files and path not in already_modified) else None
        patched, dirty = patch_single_bundle_or_asset(
            raw_bytes,
            changed_imgs,
            ress_bytes=ress_bytes,
            ress_name=Path(ress).name if ress_bytes is not None else "",
        )
        if dirty:
            out[path] = patched
    return out
