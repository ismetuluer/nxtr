"""The House in Fata Morgana: Dreams of the Revenants Edition biçim eklentisi."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping
from pathlib import Path

import UnityPy

from nxceviri.core.formats.base import Context, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import font, kirikiri, resim, ui_text

_CSV_TARGETS: dict[str, tuple[int, ...]] = {
    "SystemMessageData": (2,),
    "ChapterMenuData": (6, 8),
    "ConcertHallData": (3,),
    "ConcertHallData_FD": (3,),
    "ConcertHallData_honpen": (3,),
}

# Teknik/yapılandırma TextAsset'leri (çevrilecek metin içermez)
_SKIP_TEXTASSETS = {
    "mess_win_data",
    "bgimage_size_info",
    "fgimage_size_info",
    "yoffset_data",
    "LineBreaking Leading Characters",
    "LineBreaking Following Characters",
    "ArtGalleryData",
    "macros_sprites",
}

_LATIN_RE = re.compile(r"[A-Za-zçğıİöşüÇĞÖŞÜâîûÂÎÛ]")
_CJK_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def _is_english_ks(raw: bytes) -> bool:
    """Aynı isimli (ks_en / ks_jp) iki TextAsset arasından İngilizce olanı seçer."""
    txt = raw.decode("utf-8", errors="replace")
    # [SetSpeaker name="..."] veya [draw_name name="..."] içinde Latin harf varsa kesin EN
    for m in re.finditer(r'\[(?:SetSpeaker|draw_name|title)\s+name="([^"]+)"', txt):
        if _LATIN_RE.search(m.group(1)):
            return True
    # Değilse yorum/etiket dışı gövdede Latin > CJK olmalı
    body = "\n".join(l for l in txt.splitlines() if not l.lstrip().startswith((";", "*", "//")))
    body_plain = re.sub(r"\[[^\]]*\]", "", body)
    lat = len(_LATIN_RE.findall(body_plain))
    cjk = len(_CJK_RE.findall(body_plain))
    return lat > cjk and lat > 20


def _raw_of_textasset(obj_read: object) -> bytes:
    sc = getattr(obj_read, "m_Script", b"")
    if isinstance(sc, str):
        return sc.encode("utf-8", errors="replace")
    return bytes(sc)


def _iter_target_textassets(
    env: UnityPy.Environment,
) -> list[tuple[int, str, object, bytes, tuple[int, ...] | None]]:
    """Dönüş: `[(path_id, asset_key, obj_read, raw_bytes, csv_cols_or_None), ...]`."""
    targets: list[tuple[int, str, object, bytes, tuple[int, ...] | None]] = []
    # Deterministik sıra için path_id'ye göre sırala
    objs = sorted((o for o in env.objects if o.type.name == "TextAsset"), key=lambda o: o.path_id)
    for obj in objs:
        d = obj.read()
        name = getattr(d, "m_Name", "")
        if not name or name in _SKIP_TEXTASSETS:
            continue
        raw = _raw_of_textasset(d)
        if name in _CSV_TARGETS:
            targets.append((obj.path_id, f"{name}#{obj.path_id}", d, raw, _CSV_TARGETS[name]))
        else:
            if _is_english_ks(raw):
                targets.append((obj.path_id, f"{name}#{obj.path_id}", d, raw, None))
    return targets


class Eklenti(FormatPluginBase):
    name = "fatamorgana"
    label = "Fata Morgana (Unity TextAsset / KiriKiri)"
    candidates_only = False
    path_suffixes = (".assets",)
    unsupported_letters = ""
    font_support = (
        "sharedassets0.assets (NotoSerif SDF) ve resources.assets "
        "(LibreBaskerville, MotoyaMinchoPro, MotoyaReisyoStd, OvertheRainbow, font_1_ant-kaku SDF) "
        "fontlarına eksik 6 Türkçe harf (ğ Ğ ı İ ş Ş) dışa aktarmada eklenir."
    )
    graphics = GraphicsSupport("fatamorgana", resim.export_originals)

    def __init__(self) -> None:
        self._game_dir: Path | None = None
        self._ress_cache: dict[str, bytes] = {}
        self._text_font_notes: list[str] = []

    def detect(self, path: str, head: bytes) -> bool:
        low = path.replace("\\", "/").lower()
        return low.endswith(("resources.assets", "sharedassets9.assets", "sharedassets10.assets"))

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        try:
            env = UnityPy.load(data)
        except Exception as exc:
            raise FormatError(f"Unity .assets dosyası okunamadı: {exc}") from exc
        if not env.objects:
            raise FormatError("Geçerli bir Unity .assets dosyası değil.")

        entries: list[TextEntry] = []
        for _pid, akey, _d, raw, csv_col in _iter_target_textassets(env):
            if csv_col is not None:
                part = kirikiri.extract_csv(akey, raw, col_index=csv_col)
            else:
                part = kirikiri.extract_ks(akey, raw)
            for item in part:
                entries.append(
                    TextEntry(
                        key=item.key,
                        index=len(entries),
                        source=item.source,
                        codes=item.codes,
                        max_length=item.max_length,
                        context=item.context,
                    )
                )
        return entries

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if not translations:
            return data
        try:
            env = UnityPy.load(data)
        except Exception as exc:
            raise FormatError(f"Unity .assets dosyası okunamadı: {exc}") from exc
        if not env.objects:
            raise FormatError("Geçerli bir Unity .assets dosyası değil.")

        targets = _iter_target_textassets(env)
        by_akey: dict[str, dict[str, str]] = {}
        valid_akeys = {akey for _pid, akey, _d, _raw, _col in targets}
        for full_key, val in translations.items():
            akey = full_key.split("#", 2)[0] + "#" + full_key.split("#", 2)[1] if full_key.count("#") >= 2 else ""
            if akey not in valid_akeys:
                raise FormatError(f"Bilinmeyen dosya anahtarı: {full_key}", key=full_key)
            by_akey.setdefault(akey, {})[full_key] = val

        changed_any = False
        for _pid, akey, d, raw, csv_col in targets:
            sub = by_akey.get(akey)
            if not sub:
                continue
            if csv_col is not None:
                new_raw = kirikiri.inject_csv(akey, raw, sub, col_index=csv_col)
            else:
                new_raw = kirikiri.inject_ks(akey, raw, sub)
            if new_raw != raw:
                d.m_Script = new_raw.decode("utf-8", errors="replace")
                d.save()
                changed_any = True

        if not changed_any:
            return data
        return env.file.save()

    def game_file_patches(self) -> dict[str, Callable[[bytes], bytes]]:
        """Metin yamalı dosyaların (.assets) üzerine font ve Türkçe görsel yaması uygular (metni ezmez)."""

        def _patch_resources(data: bytes) -> bytes:
            ress_bytes = self._ress_cache.get("Data/resources.assets.resS")
            patched, _notes = font.patch_assets_fonts(
                data,
                ress_data=ress_bytes,
                ress_name="resources.assets.resS" if ress_bytes is not None else "",
            )
            changed_imgs = resim.load_changed_images(self._game_dir)
            patched, _dirty = resim.patch_single_bundle_or_asset(
                patched,
                changed_imgs,
                ress_bytes=ress_bytes,
                ress_name="resources.assets.resS" if ress_bytes is not None else "",
            )
            patched, _ui_cnt = ui_text.patch_assets_ui_texts(patched)
            return patched

        def _patch_shared9(data: bytes) -> bytes:
            ress_bytes = self._ress_cache.get("Data/sharedassets9.assets.resS")
            changed_imgs = resim.load_changed_images(self._game_dir)
            patched, _dirty = resim.patch_single_bundle_or_asset(
                data,
                changed_imgs,
                ress_bytes=ress_bytes,
                ress_name="sharedassets9.assets.resS" if ress_bytes is not None else "",
            )
            return patched

        return {
            "Data/resources.assets": _patch_resources,
            "Data/sharedassets9.assets": _patch_shared9,
        }

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        # Metin yamalı dosyaların .resS verilerini game_file_patches için önbelleğe al
        self._game_dir = game_dir
        self._ress_cache.clear()
        for ress_path in ("Data/resources.assets.resS", "Data/sharedassets9.assets.resS"):
            if ress_path in files:
                self._ress_cache[ress_path] = read(ress_path)

        out_files: dict[str, bytes] = {}
        font_notes: list[str] = []

        # Yalnızca metin içermeyen sharedassets0.assets font yaması derived_files ile üretilir
        if "Data/sharedassets0.assets" in files:
            ress = "Data/sharedassets0.assets.resS"
            ress_bytes = read(ress) if ress in files else None
            patched_bytes, notes = font.patch_assets_fonts(
                read("Data/sharedassets0.assets"),
                ress_data=ress_bytes,
                ress_name="sharedassets0.assets.resS" if ress_bytes is not None else "",
            )
            if notes:
                out_files["Data/sharedassets0.assets"] = patched_bytes
                font_notes.extend(notes)

        gfx_files = resim.patch_non_text_graphics(read, files, game_dir, out_files)
        out_files.update(gfx_files)
        for lvl in ui_text.UI_LEVEL_PATHS:
            if lvl in files:
                patched_lvl, cnt = ui_text.patch_assets_ui_texts(read(lvl))
                if cnt > 0:
                    out_files[lvl] = patched_lvl
        if ui_text.GLOBAL_METADATA_PATH in files:
            patched_gm, gm_cnt = ui_text.patch_global_metadata(read(ui_text.GLOBAL_METADATA_PATH))
            if gm_cnt > 0:
                out_files[ui_text.GLOBAL_METADATA_PATH] = patched_gm
        video_files = resim.load_patched_videos(game_dir)
        out_files.update(video_files)
        return Derived(files=out_files, font_notes=font_notes)


PLUGIN = Eklenti()
