"""KINGDOM HEARTS - HD 1.5+2.5 ReMIX - (Switch) biçim eklentisi.

- Arşiv biçimi: `.hed` + `.pkg` (`arsiv.KhHedPkgArchive`)
- Metin biçimi: `@CTD` v503 UTF-16LE (`ctd.py`)
- Yazı tipi yaması: `uk/font/eventfont` ve `uk/font/menufont` (`font.py`)
- Grafik desteği: `grafik_temizleme/orijinal` + `turkce` (`resim.py`)
- Program kodu yaması: ExeFS `main` kayıt/sistem uyarıları IPS32 (`exefs.py`)
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from nxceviri.core.formats import derived
from nxceviri.core.formats.base import Context, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import arsiv, ctd, exefs, font, kh2_msg, resim

_LANG_PREFIXES: Mapping[str, str] = {
    "uk/": "en",
    "en/": "en",
    "fr/": "fr",
    "gr/": "de",
    "it/": "it",
    "sp/": "es",
    "jp/": "ja",
}

_FONT_FAMILIES = ("uk/font/eventfont", "uk/font/menufont")


class Eklenti(FormatPluginBase):
    name = "kh1525"
    label = "KINGDOM HEARTS 1.5+2.5 (@CTD / BAR)"
    candidates_only = False
    path_suffixes = (".ctd", ".bar")
    unsupported_letters = ""
    font_support = (
        "Mare.pkg, SettingMenu.pkg ve Theater.pkg içindeki İngilizce yazı tiplerine "
        "(eventfont, menufont) eksik 6 Türkçe harfi (ı İ ş Ş ğ Ğ) dışa aktarmada kendi "
        "gliflerinden türeterek ekler; ç Ç ö Ö ü Ü â î û Â Î Û yerleşiktir."
    )
    graphics = GraphicsSupport(resim.FOLDER_NAME, resim.export_originals)

    def archive_formats(self) -> tuple[arsiv.KhHedPkgArchive, ...]:
        return (arsiv.KhHedPkgArchive(),)

    def detect(self, path: str, head: bytes) -> bool:
        return ctd.is_ctd(head) or kh2_msg.is_kh2_bar_msg(head)

    def path_language(self, path: str) -> str | None:
        inner = path.rsplit(">", 1)[-1].lower()
        for prefix, lang in _LANG_PREFIXES.items():
            if inner.startswith(prefix):
                return lang
        return None

    def language(self, data: bytes) -> str | None:
        if kh2_msg.is_kh2_bar_msg(data):
            return None
        return ctd.detect_ctd_language(data)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if kh2_msg.is_kh2_bar_msg(data):
            return kh2_msg.extract_kh2_bar(data)
        return ctd.extract_ctd(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if kh2_msg.is_kh2_bar_msg(data):
            return kh2_msg.inject_kh2_bar(data, translations)
        return ctd.inject_ctd(data, translations)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Iterable[str],
        game_dir: Path | None,
    ) -> Derived:
        file_set = set(files)
        members: dict[str, bytes] = {}
        notes: list[str] = []

        # 1. Font yaması: her .hed arşivindeki uk/font/{eventfont,menufont}.{inf,cod,tm2}
        hed_archives = sorted({f.split(">", 1)[0] for f in file_set if ">" in f and f.split(">", 1)[0].endswith(".hed")})
        for hed in hed_archives:
            for fam in _FONT_FAMILIES:
                p_inf = f"{hed}>{fam}.inf"
                p_cod = f"{hed}>{fam}.cod"
                p_tm2 = f"{hed}>{fam}.tm2"
                if p_inf in file_set and p_cod in file_set and p_tm2 in file_set:
                    new_inf, new_cod, new_tm2, added = font.patch_kh_font(read(p_inf), read(p_cod), read(p_tm2))
                    if added:
                        members[p_inf] = new_inf
                        members[p_cod] = new_cod
                        members[p_tm2] = new_tm2
                        notes.append(f"{hed} ({fam.rsplit('/', 1)[-1]}): {' '.join(added)}")

        # 2. Türkçe grafikler (grafik_temizleme/turkce/)
        if game_dir is not None:
            tr_dir = derived.turkish_dir(game_dir / resim.FOLDER_NAME)
            if tr_dir is not None:
                gfx = resim.collect_turkish_patches(read, file_set, tr_dir)
                members.update(gfx)

        return Derived(members=members, font_notes=tuple(notes))

    def exefs_patches(self, code: bytes | None) -> dict[str, bytes]:
        return exefs.make_exefs_patches(code)


PLUGIN = Eklenti()
