"""higurashi_hou biçim eklentisi — Higurashi no Naku Koro ni Hou (Switch).

- Arşiv: Entergram `ROM2` (`data.rom`, `patch.rom`, `append.rom`)
- Metin: `main.snr` (Shift-JIS CP932 + 18 Türkçe harf için `0x8540..0x8551` eşlemesi)
- Font: `newrodin.fnt` (`FNT4`, 18 eksik Türkçe harf `ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â î û Â Î Û` yamalanır)
- ExeFS: `main` (`v262144`) Shift-JIS → UCS-2 Türkçe eşleme `IPS32` yaması
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from nxceviri.core.formats.base import Context, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import exefs_patch, font_fnt4, graphics, rom2, snr


def _export_graphics_hook(read: Callable[[str], bytes], files: Mapping[str, Any], folder: Path) -> list[str]:
    return graphics.export_graphics(read, files, folder)


class HigurashiHouPlugin(FormatPluginBase):
    name = "higurashi_hou"
    label = "Higurashi Hou (Entergram SNR)"
    candidates_only = False
    path_suffixes = (".snr",)
    unsupported_letters = ""
    graphics = GraphicsSupport("grafik_temizleme", _export_graphics_hook)
    font_support = (
        "data.rom/newrodin.fnt (FNT4) yazı tipindeki eksik 18 Türkçe harf "
        "(ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â î û Â Î Û) kendi gliflerinden türetilerek "
        "dışa aktarmada eklenir; Shift-JIS→UCS-2 tablosu IPS32 ile eşlenir."
    )

    def archive_formats(self) -> tuple[rom2.Rom2ArchiveFormat, ...]:
        return (rom2.Rom2ArchiveFormat(),)

    def detect(self, path: str, head: bytes) -> bool:
        return head.startswith(snr.SNR_MAGIC)

    def language(self, data: bytes) -> str | None:
        return "ja"

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if not data.startswith(snr.SNR_MAGIC):
            raise FormatError("Bu dosya geçerli bir Higurashi Hou SNR dosyası değil.")
        return snr.extract_snr(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if not data.startswith(snr.SNR_MAGIC):
            raise FormatError("Bu dosya geçerli bir Higurashi Hou SNR dosyası değil.")
        return snr.inject_snr(data, translations)

    def exefs_patches(self, code: bytes) -> dict[str, bytes]:
        return exefs_patch.build_turkish_exefs_ips(code)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Mapping[str, Any],
        game_dir: Path | None = None,
    ) -> Derived:
        """`data.rom/newrodin.fnt` yazı tipini yamayıp `patch.rom` üyesi olarak ekler."""
        members: dict[str, dict[str, bytes]] = {}
        font_notes: list[str] = []

        if "data.rom" in files and "patch.rom" in files:
            try:
                fnt_raw = read("data.rom>newrodin.fnt")
            except (KeyError, OSError, FormatError):
                fnt_raw = b""
            if fnt_raw.startswith(font_fnt4.FNT4_MAGIC):
                patched_fnt, added = font_fnt4.patch_fnt4_turkish(fnt_raw)
                if added:
                    members.setdefault("patch.rom", {})["newrodin.fnt"] = patched_fnt
                    font_notes.append(f"newrodin.fnt (FNT4): +{added}")

        if game_dir is not None:
            tr_dir = game_dir / "grafik_temizleme" / "turkce"
            if tr_dir.is_dir():
                gfx_members = graphics.collect_turkish_graphics(read, files, tr_dir)
                if gfx_members:
                    members.setdefault("patch.rom", {}).update(gfx_members)

        return Derived(members=members, font_notes=font_notes)


PLUGIN = HigurashiHouPlugin()
