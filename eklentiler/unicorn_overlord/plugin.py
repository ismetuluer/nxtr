"""Unicorn Overlord eklentisi (FMSB metinleri + 10 Latin FTEX font yaması + CPK + FTEX grafikleri).

Yalnızca Unicorn Overlord (TitleID 010069401ADB8000 / 010069401ADB8800) için etkindir.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.archives import nested
from nxceviri.core.formats.base import Context, ControlCode, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import cpk_ext, fmsb, font, ftex, resim  # noqa: F401


class Eklenti(FormatPluginBase):
    name = "fmsb"
    label = "Unicorn Overlord FMSB MsgSheet (.fms)"
    candidates_only = True
    path_suffixes: tuple[str, ...] = (".fms",)
    unsupported_letters = ""
    font_support = (
        "Oyunun 10 Latin FTEX yazı tipine (AlbertusNovaFont, AlbertusNovaFont_L, CongenialFont, "
        "AiramFont, ManofaFont ve kalın sürümleri) eksik 6 Türkçe harfi (İ ı Ğ ğ Ş ş) dışa aktarmada "
        "Unicorn_US.CPK üst katmanına ekler; ç Ç ö Ö ü Ü â Â î Î û Û yerleşiktir."
    )
    graphics = GraphicsSupport(resim.FOLDER_NAME, resim.export_originals)

    def archive_formats(self) -> tuple[object, ...]:
        return (cpk_ext.UnicornCpkArchive(),)

    def detect(self, path: str, head: bytes) -> bool:
        return head.startswith(fmsb.MAGIC)

    def collect_context(self, data: bytes, path: str = "") -> dict[object, object]:
        return {}

    def movable_code(self, code: ControlCode) -> bool:
        return fmsb.movable_code(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return fmsb.paired_code(code)

    def language(self, data: bytes) -> str | None:
        return fmsb.detect_language(data)

    def normalize_text(self, text: str) -> str:
        return font.normalize_turkish(text)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        return fmsb.extract_entries(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        return fmsb.inject_entries(data, translations)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        out = Derived()
        file_set = set(files)
        if resim.OVERRIDE_CPK in file_set:
            patched_count = 0
            for font_path in font.PATCHED_FONTS:
                src_raw: bytes | None = None
                for cpk_name in ("UnicornPatch.CPK", "Unicorn.CPK"):
                    if cpk_name not in file_set:
                        continue
                    try:
                        src_raw = read(f"{cpk_name}{nested.SEPARATOR}{font_path}")
                        break
                    except Exception:
                        continue
                if src_raw is None:
                    continue
                patched = font.patch_font_ftex(src_raw, font_path)
                out.members[f"{resim.OVERRIDE_CPK}{nested.SEPARATOR}{font_path}"] = patched
                patched_count += 1
            if patched_count:
                out.font_notes.append(
                    f"Font_4K ({patched_count}/10 Latin FTEX): İ ı Ğ ğ Ş ş eklendi (ç Ç ö Ö ü Ü â Â î Î û Û yerleşik)"
                )

        # Kullanıcı turkce/ klasörüne grafik koyduysa onları da Unicorn_US.CPK'ya ekle
        out.merge(resim.patch_graphics(read, files, game_dir))
        return out


PLUGIN = Eklenti()
