"""The Elder Scrolls V: Skyrim (Switch) biçim eklentisi.

BSA v105 arşivleri, ikili `.strings`/`.dlstrings`/`.ilstrings` tabloları ve UTF-32LE/UTF-16LE
`Translate_*.txt` dosyalarını okur ve bayt düzeyinde koruyarak geri yazar.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.formats.base import (
    SOURCE_PATH,
    ArchiveFormat,
    Context,
    ControlCode,
    FormatError,
    TextEntry,
)
from nxceviri.core.formats.derived import Derived
from nxceviri.core.plugins import FormatPluginBase

from . import bsa, font, strings

_STRING_SUFFIXES = (".strings", ".dlstrings", ".ilstrings")
_INTERFACE_BSA = "Data/Skyrim - Interface.bsa"
_FONTS_SWF_MEMBER = "interface/fonts_en.swf"
_FONTCONFIG_MEMBER = "interface/fontconfig.txt"


class Eklenti(FormatPluginBase):
    name = "skyrim"
    label = "Skyrim (Bethesda Strings / Translate)"
    candidates_only = False
    path_suffixes = (".strings", ".dlstrings", ".ilstrings", ".txt")
    unsupported_letters = ""
    font_support = (
        "Data/Skyrim - Interface.bsa içindeki fonts_en.swf (5 ana Latin DefineFont3 fontu) ve "
        "fontconfig.txt dosyasına eksik Türkçe harfleri (ğ Ğ ı İ ş Ş) dışa aktarmada ekler."
    )

    def archive_formats(self) -> tuple[ArchiveFormat, ...]:
        return (bsa.BsaArchiveFormat(),)

    def path_language(self, path: str) -> str | None:
        return strings.path_language(path)

    def detect(self, path: str, head: bytes) -> bool:
        low = path.replace("\\", "/").lower()
        if low.endswith(_STRING_SUFFIXES):
            if len(head) < 8:
                return False
            count, data_size = struct.unpack_from("<II", head, 0)
            # Boş veya mantıklı başlık (count < 2_000_000)
            return count < 2_000_000 and (count > 0 or data_size == 0)
        if low.endswith(".txt") and "translate_" in low:
            return strings.is_translate_txt_data(head)
        return False

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        path = ""
        if context is not None:
            raw_path = context.get(SOURCE_PATH, "") or context.get("source_path", "")
            path = str(raw_path).replace("\\", "/").lower()
        if strings.is_translate_txt_data(data) or (path.endswith(".txt") and "translate_" in path):
            return strings.extract_translate_txt(data)
        lp: bool | None = None
        if path.endswith(".strings"):
            lp = False
        elif path.endswith((".dlstrings", ".ilstrings")):
            lp = True
        return strings.extract_binary_strings(data, length_prefixed=lp)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if strings.is_translate_txt_data(data):
            return strings.inject_translate_txt(data, translations)
        if len(data) < 8:
            raise FormatError("Skyrim metin dosyası tanınmadı veya çok kısa.")
        return strings.inject_binary_strings(data, translations)

    def movable_code(self, code: ControlCode) -> bool:
        return strings.is_movable_code(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return strings.code_pair_role(code)

    def forbids_newline(self, key: str) -> bool:
        return key.startswith("$")

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        _ = game_dir
        if _INTERFACE_BSA not in files:
            return Derived()
        result = Derived()
        swf_key = f"{_INTERFACE_BSA}>{_FONTS_SWF_MEMBER}"
        try:
            swf_raw = read(swf_key)
        except Exception:
            swf_raw = b""
        if swf_raw:
            patched_swf, notes = font.patch_swf_fonts(swf_raw)
            if notes:
                result.members[swf_key] = patched_swf
                result.font_notes.extend(notes)

        fc_key = f"{_INTERFACE_BSA}>{_FONTCONFIG_MEMBER}"
        try:
            fc_raw = read(fc_key)
        except Exception:
            fc_raw = b""
        if fc_raw:
            patched_fc = font.patch_fontconfig(fc_raw)
            if patched_fc != fc_raw:
                result.members[fc_key] = patched_fc
        return result


PLUGIN = Eklenti()
