"""FINAL FANTASY TACTICS - The Ivalice Chronicles (fft_ic) biçim eklentisi.

Enhanced sürümünün PZDF (631 .en.pzd) ve NXDF (53 .en.nxd) metin dosyalarını bayt düzeyinde
koruyarak çıkarır ve geri yazar; grafik_temizleme/orijinal ve turkce/ akışıyla Enhanced UI
(.en.tex, BC7/Tegra) görsellerini destekler.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.formats.base import Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import nxd, pzd, tags, tex

_LANG_CODES = frozenset({"en", "ja", "fr", "de", "cs", "ct", "ko"})


class Eklenti(FormatPluginBase):
    name = "fft_ic"
    label = "FINAL FANTASY TACTICS: The Ivalice Chronicles (PZDF/NXDF)"
    candidates_only = False
    path_suffixes = (".pzd", ".nxd")
    unsupported_letters = ""
    font_support = (
        "Oyunun 5 ana Latin SDF fontunun tamamında (FFTO_BunyanPro-Regular, Jupiter Pro Bold, "
        "FFTO_Zilvertype Pro Bold, Jura-SemiBold_FFTO_Custom, FFTO_BouwsmaText-Master) 18 Türkçe "
        "harfin tamamı (ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â î û Â Î Û) yerleşik olarak mevcuttur; ek font "
        "yaması gerekmez."
    )
    graphics = GraphicsSupport("grafik_temizleme", tex.export_graphics)

    def path_language(self, path: str) -> str | None:
        parts = Path(path).name.lower().split(".")
        if len(parts) >= 3 and parts[-2] in _LANG_CODES:
            return parts[-2]
        return None

    def detect(self, path: str, head: bytes) -> bool:
        if len(head) < 4:
            return False
        if self.path_language(path) is None:
            return False
        low = path.lower()
        if low.endswith(".pzd"):
            return head[:4] == pzd.MAGIC
        if low.endswith(".nxd"):
            return head[:4] == nxd.MAGIC
        return False

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if len(data) < 4:
            raise FormatError("Dosya çok kısa; PZDF veya NXDF başlığı okunamadı.")
        magic = data[:4]
        if magic == pzd.MAGIC:
            return pzd.extract(data)
        if magic == nxd.MAGIC:
            return nxd.extract(data)
        raise FormatError(f"Tanınmayan dosya başlığı: {magic!r} (PZDF veya NXDF bekleniyordu).")

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if len(data) < 4:
            raise FormatError("Dosya çok kısa; PZDF veya NXDF başlığı okunamadı.")
        magic = data[:4]
        if magic == pzd.MAGIC:
            return pzd.inject(data, translations)
        if magic == nxd.MAGIC:
            return nxd.inject(data, translations)
        raise FormatError(f"Tanınmayan dosya başlığı: {magic!r} (PZDF veya NXDF bekleniyordu).")

    def movable_code(self, code: ControlCode) -> bool:
        return tags.kod_serbest_mi(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return tags.kod_cifti(code)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None = None,
    ) -> Derived:
        return tex.patch_graphics(read, files, game_dir)


PLUGIN = Eklenti()
