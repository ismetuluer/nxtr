"""Ace Attorney Investigations Collection (AAI) grafik çıkarma ve geri yazma modülü.

- RomFS içindeki tüm İngilizce yazılı doku paketlerini (GK1 FHD/Classic/3D/Spine,
  GK2 FHD/Classic/CutObj/IDCom/IDLocal/LogicKeyword/MapBG/MapObj/MapChar/ModelItem/Opening/UpCut,
  GK_Common UI/Title/InGameUI SpriteAtlas + Localization Assets English) tarar.
- Tüm İngilizce dokuları tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarır,
  aynı klasörde `turkce/` oluşturur ve `OKU.md` envanter + boşluk/atlama raporunu yazar.
- Dışa aktarmada (`derived_files`) yalnızca `turkce/` klasöründe `orijinal/` ile bayt bayt farklı olan
  PNG'leri ilgili UnityFS paketlerindeki eşleşen tüm `Texture2D` kopyalarına özgün boyut ve doku biçiminde
  (LZ4 sıkıştırmayla) geri yazar.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any

from PIL import Image

from nxceviri.core.formats.derived import Derived, turkish_dir

FOLDER_NAME = "grafik_temizleme"
MANIFEST_NAME = ".aai_grafik_indeks.json"

#: İngilizce doku adını tanıyan kalıp (`_eng`, `-eng-`, `_eng_R` vb.; diğer dil son ekleri hariç).
_ENG_NAME_RE = re.compile(r"(?:^|[_\-/])eng(?:$|[_\-.0-9])", re.IGNORECASE)
_OTHER_LANG_RE = re.compile(r"(?:^|[_\-/])(?:fre|ger|jpn|kor|sim|tra)(?:$|[_\-.0-9])", re.IGNORECASE)

#: Yalnızca ses, betik veya diğer diller olan paketler (grafik taramasında atlanır).
_SKIP_BUNDLE_PARTS: tuple[str, ...] = (
    "_bgm_",
    "_se_",
    "_scriptmessage_",
    "localization-string-tables-",
    "localization-assets-chinese",
    "localization-assets-french",
    "localization-assets-german",
    "localization-assets-japanese",
    "localization-assets-korean",
    "localization-asset-tables-",
    "localization-locales-",
    "localization-assets-shared",
    "gk2_movie_",
)

#: Çevrilebilir İngilizce dokular barındıran paket önekleri.
_GRAPHIC_BUNDLE_HINTS: tuple[str, ...] = (
    "localization-assets-english",
    "gk_common_ingameui",
    "gk_common_title",
    "gk1_3d_",
    "gk1_ipnce_fhd",
    "gk1_ipnce_classic",
    "gk1_spine",
    "gk2_bustup",
    "gk2_cutobjlocal",
    "gk2_idcom",
    "gk2_idlocal",
    "gk2_logickeyword",
    "gk2_mapbg",
    "gk2_mapchar_spine",
    "gk2_mapobj",
    "gk2_modelitem",
    "gk2_openinglocal",
    "gk2_upcut",
)

_TEX_FMT_NAMES: dict[int, str] = {
    1: "Alpha8",
    3: "RGB24",
    4: "RGBA32",
    10: "DXT1/BC1",
    12: "DXT5/BC3",
    25: "BC7",
    50: "ASTC_6x6",
}


def _safe_png_name(tex_name: str) -> str:
    clean = re.sub(r'[<>:"/\\|?*]', "_", tex_name).strip()
    return f"{clean}.png"


def _is_target_bundle(path: str) -> bool:
    low = path.lower()
    if not low.endswith(".bundle"):
        return False
    if any(skip in low for skip in _SKIP_BUNDLE_PARTS):
        return False
    return any(hint in low for hint in _GRAPHIC_BUNDLE_HINTS)


def _is_target_texture(bundle_path: str, tex_name: str, w: int, h: int) -> bool:
    if w <= 0 or h <= 0:
        return False
    if "Font Texture" in tex_name or "SDF Atlas" in tex_name:
        return False
    if _OTHER_LANG_RE.search(tex_name):
        return False
    if "localization-assets-english" in bundle_path.lower():
        return True
    return _ENG_NAME_RE.search(tex_name) is not None


def _categorize(bundle_path: str, tex_name: str) -> str:
    bp = bundle_path.lower()
    nm = tex_name.lower()
    if "localization-assets-english" in bp or "gk_common_" in bp:
        return "Ortak Menü / Logo / Durum / UI"
    if "eft_mark" in nm or "efc_bigfont" in nm:
        return "Bağırış / Efekt (Objection vb.)"
    if "ed_credit" in nm or "upcut_ed" in nm:
        return "Kapanış / Jenerik"
    if "classic" in bp or "_cm_eng" in nm:
        return "Klasik Piksel Modu (GK1/GK2)"
    if "3d_" in bp or "modelitem" in bp:
        return "3B Kanıt Dokusu"
    if "idcom" in bp or "item" in nm or "itm" in nm:
        return "Kanıt / Profil İkonu (Bulmaca dikkat)"
    if "logic" in bp or "keyword" in nm:
        return "Mantık / Anahtar Kelime"
    if "mapbg" in bp or "mapobj" in bp or "map0" in nm or "map1" in nm or "map2" in nm:
        return "Harita / Sahne Tabelası"
    if "upcut" in bp or "cutobj" in bp or "opening" in bp:
        return "Ara Sahne / Yakın Çekim / Açılış"
    if "bustup" in bp or "spine" in bp or "mapchar" in bp:
        return "Karakter / Spine Dokusu"
    return "Diğer İngilizce Doku"


def _numbered_gap_report(names: list[str]) -> list[str]:
    """Numaralı görsel serilerinde boşluk/atlama kontrolü üretir."""
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for fn in names:
        m = re.match(r"^(.*?)(\d+)(_eng\.png|_cm_eng\.png|_eng_R\.png)$", fn, re.IGNORECASE)
        if m:
            groups[(m.group(1), m.group(3))].append(int(m.group(2)))
    lines: list[str] = []
    for (prefix, suf), nums_raw in sorted(groups.items()):
        nums = sorted(set(nums_raw))
        if len(nums) < 3:
            continue
        mn, mx = nums[0], nums[-1]
        missing = [x for x in range(mn, mx + 1) if x not in nums]
        if missing:
            lines.append(f"- **Atlama/boşluk:** `{prefix}[{mn}..{mx}]{suf}` ({len(nums)} adet, eksik numaralar: {missing})")
        else:
            lines.append(f"- **Kesintisiz:** `{prefix}[{mn}..{mx}]{suf}` ({len(nums)} adet)")
    return lines


def _sha1_rgba(img: Image.Image) -> str:
    return hashlib.sha1(img.convert("RGBA").tobytes()).hexdigest()


def export_originals(reader: Any, files: Collection[str], folder: Path) -> list[str]:
    """Tüm İngilizce dokuları tek düz `<folder>/orijinal/` klasörüne PNG çıkarır; adlarını döndürür."""
    import UnityPy

    orig_dir = folder / "orijinal"
    tr_dir = folder / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    target_bundles = sorted(p for p in files if _is_target_bundle(p))
    # filename -> metadata (tüm kopyaların bundle + path_id listesi dahil)
    manifest: dict[str, dict[str, Any]] = {}
    used_names: dict[str, str] = {}  # filename -> sha1 (aynı ad farklı içerik gelirse son ek ekle)
    exported: list[str] = []

    for bp in target_bundles:
        raw = reader.read(bp)
        env = UnityPy.load(raw)
        for obj in env.objects:
            if obj.type.name != "Texture2D":
                continue
            d = obj.read()
            nm = str(getattr(d, "m_Name", ""))
            w = int(getattr(d, "m_Width", 0))
            h = int(getattr(d, "m_Height", 0))
            fmt = int(getattr(d, "m_TextureFormat", 0))
            if not _is_target_texture(bp, nm, w, h):
                continue
            img = d.image.convert("RGBA")
            digest = _sha1_rgba(img)
            base_fn = _safe_png_name(nm)
            fn = base_fn
            # Aynı adda farklı boyut/içerikli doku varsa çakışmayı önle
            if fn in used_names and used_names[fn] != digest:
                stem = Path(base_fn).stem
                short_b = Path(bp).stem.split("_assets_")[0]
                fn = f"{stem}__{short_b}.png"
            if fn not in used_names:
                used_names[fn] = digest
                img.save(orig_dir / fn, format="PNG")
                exported.append(fn)
                manifest[fn] = {
                    "name": nm,
                    "width": w,
                    "height": h,
                    "format": fmt,
                    "format_name": _TEX_FMT_NAMES.get(fmt, str(fmt)),
                    "sha1": digest,
                    "category": _categorize(bp, nm),
                    "locations": [],
                }
            manifest[fn]["locations"].append({"bundle": bp, "path_id": int(obj.path_id)})

    (folder / MANIFEST_NAME).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # OKU.md envanter + boşluk raporu
    cat_counts: dict[str, int] = defaultdict(int)
    for meta in manifest.values():
        cat_counts[str(meta["category"])] += 1

    oku_lines = [
        "# Ace Attorney Investigations Collection — Grafik Envanteri",
        "",
        f"- Toplam benzersiz İngilizce görsel: **{len(exported)}** (`orijinal/` tek düz klasör)",
        "- Çevrilen PNG'leri **aynı dosya adı, aynı piksel boyutu ve saydamlık (RGBA)** ile `turkce/` klasörüne koyun.",
        "- Dışa aktarma yalnızca `turkce/` içinde `orijinal/` ile gerçekten farklı olan görselleri ilgili paketlere yazar.",
        "- **Dikkat (Bulmaca / Kanıt Görselleri):** Kanıt inceleme/çelişki bulmacalarına bağlı tarih, saat, ipucu ve kanıt yazıları çevrilirken hikâye metniyle tutarlılığı koruyun; bulmacayı bozacak görsellere dokunmayın.",
        "",
        "## Kategori Dağılımı",
        "",
        "| Kategori | Adet |",
        "|---|---:|",
    ]
    for cat, cnt in sorted(cat_counts.items(), key=lambda kv: -kv[1]):
        oku_lines.append(f"| {cat} | {cnt} |")

    oku_lines += ["", "## Numaralı Seri Boşluk / Atlama Kontrolü", ""]
    oku_lines.extend(_numbered_gap_report(sorted(exported)))

    oku_lines += ["", "## Dosya Listesi", "", "| Dosya | Boyut | Biçim | Kategori | Paket |", "|---|---|---|---|---|"]
    for fn in sorted(exported):
        m = manifest[fn]
        bnames = ", ".join(sorted({Path(loc["bundle"]).name.split("_assets_")[0] for loc in m["locations"]}))
        oku_lines.append(f"| `{fn}` | {m['width']}×{m['height']} | {m['format_name']} | {m['category']} | `{bnames}` |")

    (folder / "OKU.md").write_text("\n".join(oku_lines) + "\n", encoding="utf-8")
    return sorted(exported)


def collect_changed_pngs(game_dir: Path | None) -> dict[str, Path]:
    """`<game_dir>/grafik_temizleme/turkce/` içinde `orijinal/` ile gerçekten farklı olan PNG'leri döndürür."""
    if game_dir is None:
        return {}
    folder = game_dir / FOLDER_NAME
    tr = turkish_dir(folder)
    orig = folder / "orijinal"
    if not tr.is_dir():
        return {}
    changed: dict[str, Path] = {}
    for p in sorted(tr.iterdir()):
        if not p.is_file() or p.suffix.lower() != ".png":
            continue
        op = orig / p.name
        if op.is_file():
            # Bayt düzeyi RGBA kıyası (Pillow getbbox yalnızca alfa kanalına bakar)
            with Image.open(op) as oimg, Image.open(p) as timg:
                if oimg.convert("RGBA").tobytes() == timg.convert("RGBA").tobytes():
                    continue
        changed[p.name] = p
    return changed


def patch_bundle_textures(bundle_data: bytes, replacements: dict[int, Path]) -> tuple[bytes, int]:
    """Bir UnityFS paketindeki belirtilen `path_id -> PNG` dokularını özgün boyut/biçimde geri yazar."""
    from concurrent.futures import ThreadPoolExecutor

    import UnityPy
    from UnityPy.export import Texture2DConverter

    env = UnityPy.load(bundle_data)
    jobs: list[tuple[Any, Path, int, int, int, Any, Any]] = []
    for obj in env.objects:
        if obj.type.name != "Texture2D" or int(obj.path_id) not in replacements:
            continue
        d = obj.read()
        platform = d.object_reader.platform if d.object_reader is not None else 0
        jobs.append(
            (
                d,
                replacements[int(obj.path_id)],
                int(d.m_Width),
                int(d.m_Height),
                int(d.m_TextureFormat),
                platform,
                getattr(d, "m_PlatformBlob", None),
            )
        )
    if not jobs:
        return bundle_data, 0

    def _encode(job: tuple[Any, Path, int, int, int, Any, Any]) -> tuple[Any, int, int, bytes, int]:
        d, png_path, target_w, target_h, fmt, platform, pblob = job
        with Image.open(png_path) as src_img:
            rgba = src_img.convert("RGBA")
            if rgba.size != (target_w, target_h):
                rgba = rgba.resize((target_w, target_h), Image.Resampling.LANCZOS)
        img_data, tex_format = Texture2DConverter.image_to_texture2d(rgba, fmt, platform, pblob)
        return d, rgba.width, rgba.height, img_data, tex_format

    workers = min(6, len(jobs))
    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            encoded = list(pool.map(_encode, jobs))
    else:
        encoded = [_encode(jobs[0])]

    for d, w, h, img_data, tex_format in encoded:
        d.m_Width = w
        d.m_Height = h
        if getattr(d, "m_MipMap", None) is not None:
            d.m_MipMap = False
        if getattr(d, "m_MipCount", None) is not None:
            d.m_MipCount = 1
        d.image_data = img_data
        d.m_CompleteImageSize = len(img_data)
        d.m_TextureFormat = tex_format
        if getattr(d, "m_StreamData", None) is not None:
            d.m_StreamData.path = ""
            d.m_StreamData.offset = 0
            d.m_StreamData.size = 0
        d.save()

    return bytes(env.file.save(packer="lz4")), len(encoded)


def patch_catalog_crc_bytes(catalog_bytes: bytes, sizes: set[int]) -> bytes:
    """Değiştirilen Addressables bundle boyutlarının `m_Crc` değerini eşit uzunlukta 0 yapar."""
    if not sizes:
        return catalog_bytes
    m = re.search(rb'("m_ExtraDataString"\s*:\s*")([A-Za-z0-9+/=]*)"', catalog_bytes)
    if m is None:
        return catalog_bytes
    try:
        blob = bytearray(base64.b64decode(m.group(2), validate=True))
    except (binascii.Error, ValueError):
        return catalog_bytes

    pos = 0
    changed = False
    while pos < len(blob):
        tag = blob[pos]
        pos += 1
        if tag == 7:
            alen = blob[pos]
            pos += 1 + alen
            clen = blob[pos]
            cname = bytes(blob[pos + 1 : pos + 1 + clen])
            pos += 1 + clen
            jlen = int.from_bytes(blob[pos : pos + 4], "little")
            pos += 4
            jraw = bytes(blob[pos : pos + jlen])
            if cname.endswith(b"AssetBundleRequestOptions"):
                try:
                    text = jraw.decode("utf-16-le")
                    rec = json.loads(text)
                    bsz = rec.get("m_BundleSize")
                    crc = rec.get("m_Crc")
                    if isinstance(bsz, int) and isinstance(crc, int) and crc and bsz in sizes:
                        patched_txt = re.sub(
                            r'("m_Crc"\s*:\s*)(\d+)',
                            lambda mm: mm.group(1) + "0" + " " * (len(mm.group(2)) - 1),
                            text,
                            count=1,
                        )
                        new_raw = patched_txt.encode("utf-16-le")
                        if len(new_raw) == jlen:
                            blob[pos : pos + jlen] = new_raw
                            changed = True
                except Exception:
                    pass
            pos += jlen
        elif tag in (0, 1):
            l = int.from_bytes(blob[pos : pos + 4], "little")
            pos += 4 + l
        elif tag == 2:
            pos += 2
        elif tag in (3, 4):
            pos += 4
        elif tag in (5, 6):
            l = blob[pos]
            pos += 1 + l
        else:
            break

    if not changed:
        return catalog_bytes
    return catalog_bytes[: m.start(2)] + base64.b64encode(bytes(blob)) + catalog_bytes[m.end(2) :]


def build_graphics_derived(
    read: Callable[[str], bytes],
    files: Collection[str],
    game_dir: Path | None,
    existing_buffers: dict[str, bytes] | None = None,
) -> tuple[Derived, set[int]]:
    """Değiştirilmiş `turkce/` PNG'lerini bundle'lara yazar; `(Derived, original_sizes)` döndürür."""
    out = Derived()
    changed_sizes: set[int] = set()
    changed_pngs = collect_changed_pngs(game_dir)
    if not changed_pngs or game_dir is None:
        return out, changed_sizes

    manifest_path = game_dir / FOLDER_NAME / MANIFEST_NAME
    if not manifest_path.is_file():
        out.warnings.append(
            "grafik_temizleme/turkce/ içinde görseller var ancak indeks dosyası yok; önce Dışa Aktar → Görseller çalıştırın."
        )
        return out, changed_sizes

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_bundle: dict[str, dict[int, Path]] = defaultdict(dict)
    for fn, png_path in changed_pngs.items():
        meta = manifest.get(fn)
        if not meta:
            continue
        for loc in meta.get("locations", []):
            bp = str(loc["bundle"])
            if bp in files:
                by_bundle[bp][int(loc["path_id"])] = png_path

    total_replaced = 0
    for bp, rep_map in sorted(by_bundle.items()):
        orig_raw = read(bp)
        base_raw = existing_buffers[bp] if existing_buffers and bp in existing_buffers else orig_raw
        patched, cnt = patch_bundle_textures(base_raw, rep_map)
        if cnt:
            out.files[bp] = patched
            changed_sizes.add(len(orig_raw))
            total_replaced += cnt

    if total_replaced:
        out.notes.append(f"Grafik: {len(changed_pngs)} Türkçe PNG ({total_replaced} doku kopyası, {len(by_bundle)} paket) moda eklendi.")
    return out, changed_sizes
