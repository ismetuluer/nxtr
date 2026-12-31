"""CLANNAD (Nintendo Switch / Prototype LucaSystem) biçim eklentisi.

Bütün kod bu eklenti klasöründedir (`eklentiler/clannad/`):
- `pak.py`: SCRIPT.PAK arşivi okuma/yeniden kurma (dosyalar arası atlama ofseti + `_SYSTEM_MENU`)
- `script.py`: LucaSystem bayt-kod betikleri (`0x21`, `0x24`, `0x1A`, `0x65`)
- `exefs.py`: ExeFS `main` 217 sistem/ayar metni + IPS32 yaması (`CF38595316BAA425E792CE5CD122DFC6.ips`)
- `cz2.py`: LucaSystem CZ2 15/18-bit LZW görüntü açıcı/sıkıştırıcı
- `font.py`: FONT.PAK Türkçe font yaması (`ğ Ğ ı İ ş Ş`)
- `resim.py`: Grafik arşivleri (PARTS/PARTS2/SYSCG/EVENTCG/OTHCG) CZ0/CZ1/CZ3/PNG çıkarma ve geri yazma
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.formats.base import (
    SOURCE_LANGUAGE,
    Context,
    ControlCode,
    FormatError,
    TextEntry,
)
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import exefs, font, pak, resim, script


class ClannadPlugin(FormatPluginBase):
    name = "clannad"
    label = "CLANNAD (LucaSystem betiği)"
    candidates_only = False
    path_suffixes = ()
    unsupported_letters = ""
    font_support = (
        "Oyunun FONT.PAK arşivindeki tüm yazı tiplerine (5 aile, 11 boyut) eksik 6 Türkçe harfi "
        "(ğ Ğ ı İ ş Ş) dışa aktarmada kendi gliflerinden türeterek ekler; "
        "ç Ç ö Ö ü Ü â Â î Î û Û yerleşiktir."
    )
    graphics = GraphicsSupport("grafik_temizleme", resim.export_originals)

    def __init__(self) -> None:
        self._system_translations: dict[str, str] = {}

    def archive_formats(self) -> tuple[pak.ScriptPakArchiveFormat, ...]:
        return (pak.ScriptPakArchiveFormat(),)

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/").upper()
        if ">" in norm:
            arc_path, member = norm.split(">", 1)
            if not (arc_path == "SCRIPT.PAK" or arc_path.endswith("/SCRIPT.PAK")):
                return False
        else:
            member = norm.rsplit("/", 1)[-1]
            # Üst düzey RomFS dosyalarını (.PAK, .WEBM vb.) ele; SCRIPT.PAK betik üyelerinin uzantısı yoktur
            if "." in member:
                return False
        if member == exefs.SYSTEM_MENU_MEMBER:
            return exefs.is_system_menu_blob(head)
        if member.startswith("_") and member not in ("_VARSTR", "_KEYWORD"):
            return False
        return script.detect_script_head(head)

    def languages(self, data: bytes) -> list[str]:
        if exefs.is_system_menu_blob(data):
            return ["en"]
        return script.detect_languages(data)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if exefs.is_system_menu_blob(data):
            return exefs.extract_system_menu(data)
        lang = "en"
        if context is not None:
            raw_lang = context.get(SOURCE_LANGUAGE)
            if isinstance(raw_lang, str) and raw_lang:
                lang = raw_lang
        return script.extract_entries(data, language=lang)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if exefs.is_system_menu_blob(data):
            new_blob, changed = exefs.inject_system_menu(data, translations)
            if changed:
                self._system_translations = dict(changed)
            return new_blob
        return script.inject_translations(data, translations)

    def exefs_patches(self, code: bytes) -> dict[str, bytes]:
        if not self._system_translations:
            return {}
        return exefs.build_ips_patch(code, self._system_translations)

    def movable_code(self, code: ControlCode) -> bool:
        if len(code.raw) >= 2 and code.raw.startswith(b"%"):
            return False
        raw = code.raw.decode("utf-16-le", "ignore")
        # Sözlük bağlantısı ($K<num>) ve duraklama ($w) tek başına anlamlı kodlardır
        return raw.startswith("$K") or raw == "$w"

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        raw = code.raw.decode("utf-16-le", "ignore")
        if raw == "`":
            return ("speaker", "open")
        if raw == "@":
            return ("speaker", "close")
        return None

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        out = Derived()
        font_path = next((f for f in files if f.replace("\\", "/").upper() == "FONT.PAK"), None)
        if font_path is not None:
            try:
                patched_pak, notes = font.patch_font_pak(read(font_path))
            except FormatError as exc:
                out.warnings.append(f"FONT.PAK yamalanamadı: {exc}")
            else:
                out.files[font_path] = patched_pak
                out.font_notes.extend(notes)

        out.merge(resim.patch_graphics(read, files, game_dir))
        return out


PLUGIN = ClannadPlugin()
