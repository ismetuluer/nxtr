"""Diablo III: Eternal Collection (Switch) biçim eklentisi.

- Arşiv: Blizzard Console CPK v7 (.cpk) okuyucu ve yama-tabanlı küçük yazıcı (Update/CPKs/Patch2_7_7.cpk)
- Metin: SNO v50 StringList (.stl|enUS) — 5.558 dosya, 127.932 satır (yalnızca İngilizce)
- Font: SNO v76 bitmap atlas fontları (ExocetLight, SansSerif, Serif, Script) — eksik İ Ğ Ş harflerini
  fontun kendi gliflerinden (I+i, G+ğ, S+ş) türetip tüm 52 boyuta ekler
- Grafik: SNO v66 DFvN (XTX) yazılı/logo/gösterge dokuları (grafik_temizleme/orijinal/ <-> turkce/)
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from PIL import Image

from nxceviri.core.formats.base import Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport, turkish_dir
from nxceviri.core.plugins import FormatPluginBase

from . import cpk, fnt, sbt, stl, tex

FONT_SOURCE_CPK = "Update/CPKs/Patch2_7_6.cpk"


class Eklenti(FormatPluginBase):
    name = "diablo3"
    label = "Diablo III StringList (.stl|enUS) ve Sinematik Altyazı (.sbt)"
    candidates_only = False
    # Yalnızca İngilizce StringList ve sinematik altyazı dosyaları taranır (diğer 12 dil atlanır)
    path_suffixes = (".stl|enus", ".sbt")
    unsupported_letters = ""
    font_support = (
        "Oyunun 4 ana Latin fontundaki (ExocetLight, SansSerif, Serif, Script — 52 boyut) "
        "eksik 3 büyük Türkçe harfi (İ Ğ Ş) fontların kendi gliflerinden türeterek dışa aktarmada "
        "Update/CPKs/Patch2_7_7.cpk içine ekler; ç ğ ı ö ş ü Ç Ö Ü â î û Â Î Û yerleşiktir."
    )
    graphics = GraphicsSupport(folder_name="grafik_temizleme", export=tex.export_originals)

    def archive_formats(self) -> tuple[cpk.BlizzardCpkFormat, ...]:
        return (cpk.BlizzardCpkFormat(),)

    def path_language(self, path: str) -> str | None:
        low = path.lower()
        if low.endswith(".stl|enus"):
            return "en"
        if low.endswith(".sbt") and ("\\enus\\" in low or "/enus/" in low):
            return "en"
        return None

    def detect(self, path: str, head: bytes) -> bool:
        low = path.lower()
        if low.endswith(".stl|enus"):
            return len(head) >= 8 and head[:8] == b"\xef\xbe\xad\xde\x32\x00\x00\x00"
        if low.endswith(".sbt") and ("\\enus\\" in low or "/enus/" in low):
            return sbt.is_sbt(path, head)
        return False

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if len(data) >= 8 and data[:8] == b"\xef\xbe\xad\xde\x32\x00\x00\x00":
            return stl.extract_stl(data)
        return sbt.extract_sbt(data)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if len(data) >= 8 and data[:8] == b"\xef\xbe\xad\xde\x32\x00\x00\x00":
            return stl.inject_stl(data, translations)
        return sbt.inject_sbt(data, translations)

    def movable_code(self, code: ControlCode) -> bool:
        raw = code.raw.decode("utf-8", errors="ignore")
        # Adlandırılmış değişkenler ({s1}, {Needed}) ve simgeler ({icon:...}) serbest taşınabilir
        if raw.startswith("{icon:") or (raw.startswith("{") and not raw.startswith("{c:") and not raw.startswith("{c_") and not raw.startswith("{/")):
            return True
        return False

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        raw = code.raw.decode("utf-8", errors="ignore")
        if raw.startswith("{c:") or raw.startswith("{c_"):
            return ("color", "open")
        if raw == "{/c}":
            return ("color", "close")
        return None

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Iterable[str],
        game_dir: Path | None,
    ) -> Derived:
        """4 ana .fnt fontunu Türkçe harflerle (İ Ğ Ş) yamar ve varsa grafik_temizleme/turkce/ dokularını ekler."""
        available = set(files)
        members: dict[str, bytes] = {}
        font_notes: list[str] = []
        notes: list[str] = []

        # 1) Font yaması (4 ana Latin font -> Patch2_7_6.cpk kaynağından okunur, Patch2_7_7.cpk'ya yazılır)
        if FONT_SOURCE_CPK in available or any(f.startswith(f"{FONT_SOURCE_CPK}>") for f in available):
            for fnt_member in fnt.TARGET_FONTS:
                full_key = f"{FONT_SOURCE_CPK}>{fnt_member}"
                try:
                    orig_fnt = read(full_key)
                except Exception:
                    continue
                patched_fnt, added = fnt.patch_fnt(orig_fnt)
                if added:
                    members[full_key] = patched_fnt
                    short_name = fnt_member.split("\\")[-1]
                    font_notes.append(f"{short_name}: {' '.join(added)} eklendi (kendi gliflerinden türetildi)")

        # 2) Grafik yaması (grafik_temizleme/turkce/ içinde kullanıcı tarafından değiştirilen PNG'ler)
        if game_dir is not None:
            gfx_root = game_dir / "grafik_temizleme"
            if not gfx_root.is_dir() and (game_dir.parent / "grafik_temizleme").is_dir():
                gfx_root = game_dir.parent / "grafik_temizleme"
            tr_folder = turkish_dir(gfx_root)
            orig_folder = gfx_root / "orijinal"
            if tr_folder.is_dir():
                for cpk_path, tex_member in tex.TEXT_TEX_TARGETS:
                    png_name = tex.png_filename_for_tex(tex_member)
                    tr_png = tr_folder / png_name
                    if not tr_png.is_file():
                        continue
                    orig_png = orig_folder / png_name
                    if orig_png.is_file():
                        with Image.open(tr_png) as img_tr, Image.open(orig_png) as img_or:
                            if img_tr.convert("RGBA").tobytes() == img_or.convert("RGBA").tobytes():
                                continue
                    full_key = f"{cpk_path}>{tex_member}"
                    try:
                        orig_tex = read(full_key)
                    except Exception:
                        continue
                    if not tex.is_tex(orig_tex):
                        continue
                    with Image.open(tr_png) as img_tr:
                        patched_tex = tex.patch_tex_with_image(orig_tex, img_tr)
                    members[full_key] = patched_tex
                    notes.append(f"Grafik eklendi: {png_name}")

        return Derived(members=members, font_notes=font_notes, notes=notes)


PLUGIN = Eklenti()
