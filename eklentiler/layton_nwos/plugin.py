"""Professor Layton and the New World of Steam — NXTR metin, font ve grafik eklentisi."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.formats.base import ArchiveFormat, Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport, turkish_dir
from nxceviri.core.plugins import FormatPluginBase

from . import font, grafik, iostore, pak_v12, textmaster


class LaytonNwosPlugin(FormatPluginBase):
    """Professor Layton and the New World of Steam (Switch / UE5) eklentisi."""

    name = "layton_nwos"
    label = "Professor Layton (DA_TextMaster)"
    candidates_only = False
    path_suffixes = (".uasset",)
    unsupported_letters = ""
    font_support = (
        "L5LT_UE-Switch.pak içindeki 8 CFF/OTF oyun fontuna (BO-GSanSrfStd, BO-HarucraftStd, "
        "BO-KakuminPro, BO-TBUDMinStd) eksik 5 Türkçe harfi (ğ İ ş Ğ Ş) dışa aktarmada ekler "
        "ve L5LT_UE-Switch_NXCeviri_P.pak içine yazar; ç ı ö ü Ç Ö Ü â î û Â Î Û yerleşiktir."
    )
    graphics = GraphicsSupport(
        folder_name="grafik_temizleme",
        export=grafik.make_graphics_exporter(iostore.MAIN_UTOC_PATH, iostore.MAIN_UCAS_PATH),
    )

    def archive_formats(self) -> tuple[ArchiveFormat, ...]:
        return (iostore.LaytonIoStoreArchive(), pak_v12.LaytonPakArchive())

    def detect(self, path: str, head: bytes) -> bool:
        return textmaster.is_textmaster_head(path, head)

    def language(self, data: bytes) -> str | None:
        return "en"

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        return textmaster.extract_textmaster(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        return textmaster.inject_textmaster(data, translations)

    def movable_code(self, code: ControlCode) -> bool:
        return textmaster.is_movable_code(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return textmaster.paired_code_info(code)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None = None,
    ) -> Derived:
        derived = Derived()

        # 1. Switch'in kendi 8 CFF/OTF oyun fontunu yamala -> L5LT_UE-Switch_NXCeviri_P.pak (belleğe almadan)
        if pak_v12.MAIN_PAK_PATH in files:
            for fp in font.TARGET_UFONT_PATHS:
                member_path = f"{pak_v12.MAIN_PAK_PATH}>{fp}"
                try:
                    raw_ufont = read(member_path)
                except (FormatError, OSError, ValueError):
                    continue
                try:
                    patched, added = font.patch_ufont_bytes(raw_ufont)
                except ValueError as exc:
                    derived.warnings.append(f"{fp.rsplit('/', 1)[-1]} yamalanamadı: {exc}")
                    continue
                if added:
                    derived.members[member_path] = patched
                    derived.font_notes.append(f"{fp.rsplit('/', 1)[-1]}: +{added}")

        # 2. IoStore klavyeli bulmaca yaması + grafik yamaları -> L5LT_UE-Switch_NXCeviri_P.utoc/.ucas
        if iostore.MAIN_UTOC_PATH in files:
            quiz_member = f"{iostore.MAIN_UTOC_PATH}>{grafik.QUIZ1920_STAGE_PATH}"
            try:
                orig_q = read(quiz_member)
                patched_q = grafik.patch_quiz1920_stage(orig_q)
                if patched_q != orig_q:
                    derived.members[quiz_member] = patched_q
                    derived.notes.append("Klavyeli bulmaca (BP_Quiz1920Stage) 6 harfli Türkçe cevap için yamalandı.")
            except (FormatError, OSError, ValueError):
                pass

            if game_dir is not None:
                tr_dir = turkish_dir(game_dir / self.graphics.folder_name)
                if tr_dir is not None and tr_dir.is_dir():
                    orig_dir = game_dir / self.graphics.folder_name / "orijinal"
                    # Önce .utoc dizininden tüm hedef dokuları al (yalnızca 12 MB .utoc okunur)
                    utoc_bytes = read(iostore.MAIN_UTOC_PATH)
                    target_paths = grafik.list_target_textures_from_utoc(utoc_bytes)
                    patched_tex_count = 0
                    for uasset_path in target_paths:
                        png_name = grafik.flat_png_name(uasset_path)
                        tr_png = tr_dir / png_name
                        if not tr_png.is_file():
                            continue
                        orig_png = orig_dir / png_name
                        if not grafik.png_differs(orig_png, tr_png):
                            continue
                        member_path = f"{iostore.MAIN_UTOC_PATH}>{uasset_path}"
                        try:
                            raw_uasset = read(member_path)
                            derived.members[member_path] = grafik.encode_uasset_from_png(raw_uasset, tr_png)
                            patched_tex_count += 1
                        except (FormatError, OSError, ValueError) as exc:
                            derived.warnings.append(f"Grafik yazılamadı ({png_name}): {exc}")
                    if patched_tex_count:
                        derived.notes.append(
                            f"{patched_tex_count} Türkçe arayüz görseli Switch biçimine yeniden kodlandı."
                        )

        return derived


PLUGIN = LaytonNwosPlugin()
