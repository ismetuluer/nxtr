"""Unicorn Overlord yazılı grafik ayıklama ve geri yazma (FTEX BC7).

Kullanıcı isteğine uygun olarak tüm hedef grafikler tek bir düz `orijinal/` klasörüne
PNG olarak çıkarılır ve hangi PNG'nin hangi CPK arşivindeki hangi FTEX dosyasının hangi
sayfasına ait olduğu `GRAFIK_NOTASYONU.md` dosyasına kaydedilir.

Adlandırma notasyonu:
- Tek sayfalı FTEX (`Help/Help_St_BraveSkill1.ftx`) -> `Help__Help_St_BraveSkill1.png`
- Çok sayfalı FTEX (`GUI/Interface.ftx`, sayfa 0..25) -> `GUI__Interface__p00.png` .. `GUI__Interface__p25.png`

Türkçeleştirilen resimler aynı adla `turkce/` klasörüne konur; dışa aktarmada yalnızca
`orijinal/`den farklı olan resimler BC7 olarak yeniden kodlanıp `Unicorn_US.CPK` içine
üst katman (override) üyesi olarak yazılır.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any

from PIL import Image

from nxceviri.core.archives import nested
from nxceviri.core.formats import derived

from . import ftex

FOLDER_NAME = "grafik_temizleme"
OVERRIDE_CPK = "Unicorn_US.CPK"

#: 14 İngilizce yardım görseli (Unicorn_US.CPK) + 21 ana arayüz/başlık/açılış görseli (GUI/*.ftx).
TARGET_FTX: tuple[str, ...] = (
    # Unicorn_US.CPK içindeki 14 dil-özel yardım ekranı
    "Help/Help_Fl_FriendShipLevel2.ftx",
    "Help/Help_Fl_FriendShipTalk2.ftx",
    "Help/Help_St_BraveSkill1.ftx",
    "Help/Help_St_Break1.ftx",
    "Help/Help_St_EncountMenu1.ftx",
    "Help/Help_St_FirstStrike1.ftx",
    "Help/Help_St_Item1.ftx",
    "Help/Help_St_Liberate1.ftx",
    "Help/Help_St_Sortie2.ftx",
    "Help/Help_St_Station3.ftx",
    "Help/Help_St_Withdrawal1.ftx",
    "Help/Help_Sys_Tactics1_2.ftx",
    "Help/Help_Sys_Tactics2_1.ftx",
    "Help/Help_Sys_Tactics2_2.ftx",
    # GUI arayüz, başlık, logo, jenerik, açılış
    "GUI/Interface.ftx",
    "GUI/Interface_Archive.ftx",
    "GUI/Interface_Arena.ftx",
    "GUI/Interface_Battle_00.ftx",
    "GUI/Interface_DLC.ftx",
    "GUI/Interface_Field.ftx",
    "GUI/Interface_Ritual.ftx",
    "GUI/Interface_Save.ftx",
    "GUI/Interface_Shop.ftx",
    "GUI/Interface_Unit_base.ftx",
    "GUI/Interface_button.ftx",
    "GUI/Logo.ftx",
    "GUI/Staffroll.ftx",
    "GUI/fin.ftx",
    "GUI/Graph.ftx",
    "GUI/Edit_CoatOfArms.ftx",
    "GUI/Opening00.ftx",
    "GUI/Opening010.ftx",
    "GUI/Opening070.ftx",
    "GUI/Opening090.ftx",
    "GUI/Opening100.ftx",
)

CPK_PRIORITY: tuple[str, ...] = ("Unicorn_US.CPK", "UnicornPatch.CPK", "Unicorn.CPK")


def png_name_for(ftx_path: str, page_index: int, page_count: int) -> str:
    """Düz `orijinal/` klasörü için benzersiz ve tersine çevrilebilir PNG dosya adı."""
    stem = ftx_path[:-4] if ftx_path.lower().endswith(".ftx") else ftx_path
    flat = stem.replace("/", "__")
    if page_count <= 1:
        return f"{flat}.png"
    return f"{flat}__p{page_index:02d}.png"


def _read_ftx_with_priority(read: Callable[[str], bytes], files: Collection[str], ftx_path: str) -> tuple[str, bytes] | None:
    """US > Patch > Main önceliğiyle FTX dosyasını okur."""
    file_set = set(files)
    for cpk in CPK_PRIORITY:
        if cpk not in file_set:
            continue
        member_path = f"{cpk}{nested.SEPARATOR}{ftx_path}"
        try:
            return cpk, read(member_path)
        except Exception:
            continue
    return None


def export_originals(read: Any, files: Collection[str], folder: Path) -> list[str]:
    """Tüm hedef grafikleri tek bir düz `orijinal/` klasörüne PNG çıkarır ve notasyonu yazar."""
    orig_dir = folder / "orijinal"
    tr_dir = derived.turkish_dir(folder)
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    exported: list[str] = []
    rows: list[str] = [
        "# Unicorn Overlord — Grafik Notasyonu ve Konum Haritası",
        "",
        "Tüm grafikler tek bir düz `orijinal/` klasörüne çıkarılmıştır.",
        "Türkçeleştirdiğiniz resimleri **aynı ad ve boyutta (PNG)** `turkce/` klasörüne koyun.",
        "Dışa aktarma sırasında yalnızca değişen resimler BC7 olarak yeniden kodlanıp `Unicorn_US.CPK` içine yazılır.",
        "",
        "## Adlandırma Kuralı",
        "- Tek sayfalı FTX (`Help/Help_St_BraveSkill1.ftx`) → `Help__Help_St_BraveSkill1.png`",
        "- Çok sayfalı FTX (`GUI/Interface.ftx`, sayfa `N`) → `GUI__Interface__pNN.png`",
        "",
        "## Grafik Haritası",
        "",
        "| PNG Dosya Adı | Kaynak CPK | CPK İçi Yol | Sayfa | NVT İç Adı | Boyut | Biçim |",
        "|---|---|---|---:|---|---|---|",
    ]

    for ftx_path in TARGET_FTX:
        found = _read_ftx_with_priority(read, files, ftx_path)
        if found is None:
            continue
        src_cpk, raw = found
        parsed = ftex.parse_ftex(raw)
        page_count = len(parsed.pages)
        for page in parsed.pages:
            name = png_name_for(ftx_path, page.index, page_count)
            img = ftex.decode_page(page)
            img.save(orig_dir / name)
            exported.append(name)
            fmt_label = "BC7" if page.fmt == ftex.FMT_BC7 else ("BC4" if page.fmt == ftex.FMT_BC4 else hex(page.fmt))
            rows.append(
                f"| `{name}` | `{src_cpk}` | `{ftx_path}` | {page.index}/{page_count - 1} | `{page.name}` | {page.width}×{page.height} | {fmt_label} |"
            )

    (folder / "GRAFIK_NOTASYONU.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return exported


def patch_graphics(
    read: Callable[[str], bytes],
    files: Collection[str],
    game_dir: Path | None,
) -> derived.Derived:
    """`grafik_temizleme/turkce/` içindeki değişen PNG'leri FTEX'e kodlayıp `Unicorn_US.CPK` üyeleri olarak döndürür."""
    out = derived.Derived()
    if game_dir is None:
        return out
    folder = game_dir / FOLDER_NAME
    if derived.legacy_ignored(folder):
        out.warnings.append(derived.legacy_ignored_warning())
    tr_dir = derived.turkish_dir(folder)
    orig_dir = folder / "orijinal"
    if not tr_dir.is_dir():
        return out

    available_tr = {p.name: p for p in tr_dir.iterdir() if p.is_file() and p.suffix.lower() == ".png"}
    if not available_tr:
        return out

    changed_pages = 0
    changed_files = 0
    for ftx_path in TARGET_FTX:
        # Hızlı ön kontrol: bu FTX'e ait herhangi bir PNG turkce/ içinde var mı?
        stem = ftx_path[:-4].replace("/", "__")
        if not any(n == f"{stem}.png" or n.startswith(f"{stem}__p") for n in available_tr):
            continue
        found = _read_ftx_with_priority(read, files, ftx_path)
        if found is None:
            continue
        _src_cpk, raw = found
        parsed = ftex.parse_ftex(raw)
        page_count = len(parsed.pages)
        replaced: dict[int, bytes] = {}

        for page in parsed.pages:
            name = png_name_for(ftx_path, page.index, page_count)
            tr_path = available_tr.get(name)
            if tr_path is None:
                continue
            tr_img = Image.open(tr_path).convert("RGBA")
            if tr_img.size != (page.width, page.height):
                tr_img = tr_img.resize((page.width, page.height), Image.Resampling.LANCZOS)

            orig_img = ftex.decode_page(page)
            # Bayt kıyası: değişmemişse atla
            if orig_dir.is_dir() and (orig_dir / name).is_file():
                ref_img = Image.open(orig_dir / name).convert("RGBA")
                if ref_img.size == tr_img.size and ref_img.tobytes() == tr_img.tobytes():
                    continue
            if orig_img.tobytes() == tr_img.tobytes():
                continue

            if page.fmt == ftex.FMT_BC7:
                replaced[page.index] = ftex.encode_bc7_swizzled(
                    tr_img,
                    base_swizzled=page.raw_pixels,
                    orig_img=orig_img,
                    target_size=len(page.raw_pixels),
                )
            elif page.fmt == ftex.FMT_BC4:
                replaced[page.index] = ftex.encode_bc4_swizzled(tr_img, target_size=len(page.raw_pixels))
            changed_pages += 1

        if replaced:
            new_ftx = ftex.build_ftex(parsed, replaced)
            out.members[f"{OVERRIDE_CPK}{nested.SEPARATOR}{ftx_path}"] = new_ftx
            changed_files += 1

    if changed_pages:
        out.notes.append(f"Grafik yaması: {changed_files} FTEX dosyasında {changed_pages} sayfa Türkçeleştirildi.")
    return out
