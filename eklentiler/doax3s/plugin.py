"""DEAD OR ALIVE Xtreme 3 Scarlet (Switch) NXTR eklentisi.

- Arşiv: Koei Tecmo 00..06 katmanlı pkgi/lnk okuyucu; dışa aktarmada 4.1 GB'lık 00/data_00.lnk'ye
  dokunmadan yalnızca değişen dosyaları 06/data_06.lnk + 06/package_data.bin katmanına yazar (~15-30 MB).
- Metin: STRPACK (UTF-32LE), yalnızca İngilizce (message/usa/*.bin, 19 dosya).
- Font: G1N (_N1G0000) 4-bit bitmap fontları (FOT_SEURATPRO_B/EB/JP) — eksik 5 Türkçe harf
  (ğ Ğ İ ş Ş) fontun kendi gliflerinden türetilerek dışa aktarmada eklenir; ç ı ö ü Ç Ö Ü â î û Â Î Û yerleşiktir.
- Grafik: KSLT (TLSK3100) BC3/DXT5 ve RGBA8 dokular — grafik_temizleme/orijinal/ ve turkce/.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from nxceviri.core.formats.base import Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import arsiv, font, resim, strpack, tss


class Doax3sPlugin(FormatPluginBase):
    name = "doax3s"
    label = "DOAX3 Scarlet metni (STRPACK / TSS)"
    candidates_only = False
    path_suffixes = (".bin", ".tss")
    unsupported_letters = ""
    font_support = (
        "Oyunun G1N (FOT_SEURATPRO_B, FOT_SEURATPRO_EB, FOT_SEURATPRO_JP) fontlarına eksik 5 Türkçe harfi "
        "(ğ Ğ İ ş Ş) dışa aktarmada kendi gliflerinden türeterek 06/ katmanına ekler; "
        "ç ı ö ü Ç Ö Ü â î û Â Î Û yerleşiktir."
    )
    graphics = GraphicsSupport(resim.GRAPHICS_FOLDER, resim.export_graphics)

    def archive_formats(self) -> tuple[arsiv.Doax3sArchiveFormat, ...]:
        return (arsiv.Doax3sArchiveFormat(),)

    def path_language(self, path: str) -> str | None:
        low = path.replace("\\", "/").lower()
        if "/usa/" in low or low.startswith("message/usa/"):
            return "en"
        if low.endswith(".tss") and "/05/system/tss/" in f"/{low}":
            return "en"
        if "/jpn/" in low or low.startswith("message/jpn/"):
            return "ja"
        if "/chn/" in low or low.startswith("message/chn/"):
            return "zh-TW"
        if "/schn/" in low or low.startswith("message/schn/"):
            return "zh-CN"
        if "/kor/" in low or low.startswith("message/kor/"):
            return "ko"
        return None

    def detect(self, path: str, head: bytes) -> bool:
        return strpack.detect_strpack(path, head) or tss.detect_tss(path, head)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if data[:8] == tss.TSS_MAGIC:
            return tss.extract_tss(data)
        return strpack.extract_strpack(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if data[:8] == tss.TSS_MAGIC:
            return tss.inject_tss(data, translations)
        return strpack.inject_strpack(data, translations)

    def movable_code(self, code: ControlCode) -> bool:
        return strpack.is_movable_code(code) or tss.is_movable_tss_code(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return strpack.paired_code_info(code)

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Iterable[str],
        game_dir: Path | None = None,
    ) -> Derived:
        available = set(files)
        members: dict[str, bytes] = {}
        font_notes: list[str] = []

        if arsiv.PRIMARY_LNK not in available and not any(
            f.startswith(f"{arsiv.PRIMARY_LNK}>") for f in available
        ):
            return Derived()

        warnings: list[str] = []

        # 1. G1N Font yamaları (doğrudan 00/data_00.lnk>ui/font/... üzerinden okunur, 06/'ya yazılır)
        for rel in font.FONT_MEMBERS:
            full_key = f"{arsiv.PRIMARY_LNK}>{rel}"
            try:
                raw = read(full_key)
            except FormatError as exc:
                warnings.append(f"{rel} okunamadı: {exc.message}")
                continue
            patched, added = font.patch_g1n_font(raw)
            if added:
                members[full_key] = patched
                font_notes.append(f"{Path(rel).name}: eklenen harfler {''.join(added)}")

        # 2. Türkçe grafikler (grafik_temizleme/turkce/)
        kslt_rels: set[str] = set()
        for layer in arsiv.LAYERS:
            pkg_path = f"{layer}/package_data.bin"
            if pkg_path in available:
                for entry in arsiv.parse_btif(read(pkg_path), layer):
                    if not entry.is_loose and entry.rel_path.lower().endswith(".kslt"):
                        kslt_rels.add(entry.rel_path)

        gfx_members = resim.patch_graphics_members(read, kslt_rels, game_dir, arsiv.PRIMARY_LNK)
        members.update(gfx_members)

        return Derived(members=members, font_notes=font_notes, warnings=warnings)


PLUGIN = Doax3sPlugin()
