"""FINAL FANTASY RESONANCE (UE5 Oodle PAK/IoStore) NXTR biçim eklentisi.

- `archive_formats()`: Oodle Kraken (`0x06`) sıkıştırmalı `FFRS-Switch.pak` arşivini okur,
  değişen `.locres` ve yamalanmış `.ufont` dosyalarını sıkıştırmasız küçük bir
  `FFRS-Switch_NXCeviri_P.pak` yama pak'ına yazar (2.8 GB `.pak` kopyalanmaz).
- `.locres` okuma/yazma: `Game.locres` (26.730 satır), `DebugMenu.locres` (742 satır),
  `Engine.locres` (54.314 satır) ve `OnlineSubsystem*.locres` dosyalarını bayt korumalı işler.
- `derived_files()`: `FFRS/Content/UI/Font/FontFace/SE/*.ufont` (10 Latin font) içindeki eksik
  Türkçe harfleri (`ğ Ğ ı İ ş Ş`) TrueType glif yamasıyla ekler ve yama pak'ına dahil eder.
- `graphics`: `FFRS/Content/L10N/en/UI/Textures/` (52 yerelleştirilmiş doku) + `T_Splash001..005`
  dokularını `grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarır.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.formats.base import ArchiveFormat, Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport, turkish_dir
from nxceviri.core.plugins import FormatPluginBase

from . import font as ffrs_font
from . import grafik as ffrs_grafik
from . import locres as ffrs_locres
from .pak_oodle import FfrsPakArchive

_PAK_PATH = "FFRS/Content/Paks/FFRS-Switch.pak"
_LANG_IN_PATH = re.compile(r"/Localization/[^/]+/([A-Za-z]{2}(?:-[A-Za-z]+)?)/[^/]+\.locres$", re.IGNORECASE)

_SE_FONTS: tuple[str, ...] = (
    "FFRS/Content/UI/Font/FontFace/SE/SE-ALPSB.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-ALPSCB.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-ALPSI.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-ALPSN.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-GARRITHR.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-MLSDS.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-MLSDT.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-VOGEB___.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-VOGEI___.ufont",
    "FFRS/Content/UI/Font/FontFace/SE/SE-VOGEN.ufont",
)


class Eklenti(FormatPluginBase):
    name = "ffrs"
    label = "FINAL FANTASY RESONANCE (.locres / Oodle PAK)"
    candidates_only = False
    path_suffixes = (".locres",)
    unsupported_letters = ""
    font_support = (
        "FFRS-Switch.pak içindeki 10 Square Enix Latin (.ufont) fontuna eksik Türkçe harfleri "
        "(ğ Ğ ı İ ş Ş) dışa aktarmada ekler ve FFRS-Switch_NXCeviri_P.pak yama pak'ına yazar."
    )
    graphics = GraphicsSupport("grafik_temizleme", ffrs_grafik.export_graphics)

    def archive_formats(self) -> tuple[ArchiveFormat, ...]:
        return (FfrsPakArchive(),)

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/").lower()
        # Yalnızca oyunun kendi Game yerelleştirmesi alınır; UE5 Engine/, Plugins/ ve DebugMenu/ dışarıda kalır.
        if "/localization/game/" not in norm or not norm.endswith(".locres"):
            return False
        return head.startswith(ffrs_locres.LOCRES_MAGIC) or len(head) >= 4

    def path_language(self, path: str) -> str | None:
        m = _LANG_IN_PATH.search(path.replace("\\", "/"))
        if not m:
            return None
        code = m.group(1).lower()
        return code.split("-", 1)[0] if code not in ("zh-hans", "zh-hant") else code

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        return ffrs_locres.extract_locres(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        return ffrs_locres.inject_locres(data, translations)

    def movable_code(self, code: ControlCode) -> bool:
        return ffrs_locres.movable_code(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return ffrs_locres.paired_code(code)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        derived = Derived()
        if _PAK_PATH not in files:
            return derived
        for ufont_rel in _SE_FONTS:
            member_path = f"{_PAK_PATH}>{ufont_rel}"
            try:
                raw = read(member_path)
            except (FormatError, OSError, ValueError):
                continue
            try:
                patched, added = ffrs_font.patch_ufont(raw)
            except ValueError as exc:
                derived.warnings.append(f"{ufont_rel.rsplit('/', 1)[-1]} yamalanamadı: {exc}")
                continue
            if added:
                derived.members[member_path] = patched
                derived.font_notes.append(f"{ufont_rel.rsplit('/', 1)[-1]}: +{added}")

        if game_dir is not None:
            tr_dir = turkish_dir(game_dir / self.graphics.folder_name)
            romfs = _romfs_from_read(read)
            if romfs is not None and tr_dir.is_dir():
                g_files, g_notes, g_warnings = ffrs_grafik.build_turkish_iostore(romfs, files, tr_dir)
                derived.files.update(g_files)
                derived.notes.extend(g_notes)
                derived.warnings.extend(g_warnings)
            # İsteğe bağlı Türkçe altyazılı açılış videosu (grafik_temizleme/turkce/MV_Opening_vp9.usm)
            opening_usm = tr_dir / "MV_Opening_vp9.usm"
            if opening_usm.is_file():
                usm_member = f"{_PAK_PATH}>FFRS/Content/Streams/Movies/Event/C01/MV_Opening_vp9.usm"
                derived.members[usm_member] = opening_usm.read_bytes()
                derived.notes.append("Türkçe altyazılı açılış videosu (MV_Opening_vp9.usm) yama pak'ına eklendi.")
        return derived


def _romfs_from_read(read: Callable[[str], bytes]) -> object | None:
    """`derived_files`'a verilen `read` çağrılabilirinden rastgele erişimli `romfs` görünümünü alır."""
    self_obj = getattr(read, "__self__", None)
    if self_obj is not None and hasattr(self_obj, "romfs"):
        return getattr(self_obj, "romfs")
    for default in getattr(read, "__defaults__", ()) or ():
        if hasattr(default, "romfs"):
            return getattr(default, "romfs")
        if hasattr(default, "view"):
            return getattr(default, "view")
    return None


PLUGIN = Eklenti()
