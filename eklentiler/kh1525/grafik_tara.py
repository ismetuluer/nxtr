"""KINGDOM HEARTS HD 1.5+2.5 ReMIX — 6 programın tamamından metin içeren grafikleri ayıklama.

Tüm 6 programdaki (`Mare`/`SettingMenu`, `KH1`, `Re:CoM`, `KH2`, `BBS`, `Theater`) İngilizce/UI
dokularını (`TIM2`, `PNG`, `DDS`, `L2D@` gömülü `TIM2`, `IMGZ`/`IMGD`) benzersizleştirip Windows
yerleşik WinRT OCR (`en-US`, hem koyu hem açık zemin kompozitiyle) ile tarar ve yalnızca metin
içeren henüz çevrilmemiş görselleri tek bir `metinli_grafikler/orijinal/` klasörüne çıkarır.

`harita.json` her çıkarılan PNG'nin tüm 6 programdaki kaynak adreslerini saklar; böylece
kullanıcının `metinli_grafikler/turkce/` içine koyduğu çevrilmiş PNG'ler eksiksiz geri yazılır.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image

from . import arsiv, font as kh_font, resim

_PROG_TAGS: dict[int, str] = {
    0: "P0_Menu",
    1: "P1_KH1",
    2: "P2_ReCoM",
    3: "P3_KH2",
    4: "P4_BBS",
    5: "P5_Theater",
}

_FONT_HINTS = ("font", "kanji", "icon.tm2")
_WORD_RE = re.compile(r"[A-Za-z]{2,}")

# Tek harf/anlamsız OCR gürültüsünü elemek için en küçük boyut ve metin eşiği
_MIN_DIM = 32


@dataclass
class TextureSource:
    program: int
    archive: str
    md5: str
    kind: str  # "main_tm2" | "main_png" | "l2d_tm2" | "rem_png" | "rem_dds" | "rem_imgd" | "rem_imgz"
    member_name: str = ""
    sub_index: int = 0


@dataclass
class CandidateImage:
    sha1: str
    flat_name: str
    program: int
    width: int
    height: int
    img: Image.Image
    sources: list[TextureSource] = field(default_factory=list)


def _is_font_name(name: str) -> bool:
    low = name.lower()
    return any(h in low for h in _FONT_HINTS)


def _safe_stem(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_")


def _make_ocr_composites(img: Image.Image, tmp_dir: Path, key: str) -> tuple[Path, Path]:
    """Şeffaf UI dokularını hem koyu (#101010) hem açık (#F4F4F4) arka plana bindirir (beyaz ve siyah yazılar için)."""
    w, h = img.size
    work = img
    # Çok küçük UI etiketlerini OCR doğruluğu için 2x büyüt; çok büyükleri makul sınırda tut
    if max(w, h) < 256:
        work = img.resize((w * 2, h * 2), Image.Resampling.LANCZOS)
    elif max(w, h) > 2048:
        scale = 2048 / max(w, h)
        work = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    dark_bg = Image.new("RGBA", work.size, (16, 16, 16, 255))
    dark_comp = Image.alpha_composite(dark_bg, work).convert("RGB")
    p_dark = tmp_dir / f"{key}__D.png"
    dark_comp.save(p_dark, "PNG", compress_level=1)

    light_bg = Image.new("RGBA", work.size, (244, 244, 244, 255))
    light_comp = Image.alpha_composite(light_bg, work).convert("RGB")
    p_light = tmp_dir / f"{key}__L.png"
    light_comp.save(p_light, "PNG", compress_level=1)
    return p_dark, p_light


def run_winrt_ocr_batch(img_dir: Path, out_json: Path) -> dict[str, str]:
    """Klasördeki tüm PNG'leri tek bir PowerShell Windows WinRT OCR (`en-US`) sürecinde tarar."""
    ps_script = img_dir / "_run_ocr.ps1"
    ps_script.write_text(
        r"""param([string]$ImgDir, [string]$OutJson)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}

$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]

$lang = [Windows.Globalization.Language]::new('en-US')
$ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if ($null -eq $ocr) { $ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }

$results = @{}
$files = Get-ChildItem -LiteralPath $ImgDir -Filter '*.png'
foreach ($f in $files) {
    try {
        $sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
        $stream = Await ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $res = Await ($ocr.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        $txt = ($res.Text -replace '\s+', ' ').Trim()
        if ($txt.Length -gt 0) {
            $results[$f.Name] = $txt
        }
        $bmp.Dispose()
        $stream.Dispose()
    } catch {
        # bozuk/çok küçük görsel atlanır
    }
}
$results | ConvertTo-Json -Depth 2 | Set-Content -LiteralPath $OutJson -Encoding UTF8
""",
        encoding="utf-8",
    )
    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ps_script),
            "-ImgDir",
            str(img_dir),
            "-OutJson",
            str(out_json),
        ],
        check=True,
    )
    if not out_json.is_file():
        return {}
    raw_txt = out_json.read_text("utf-8-sig").strip()
    if not raw_txt:
        return {}
    data = json.loads(raw_txt)
    return data if isinstance(data, dict) else {}


def _has_meaningful_text(ocr_text: str) -> bool:
    """OCR sonucunda gerçekten anlamlı İngilizce/Latin yazı olup olmadığını denetler."""
    if not ocr_text:
        return False
    words = _WORD_RE.findall(ocr_text)
    if not words:
        return False
    # En az bir 3+ harfli kelime VEYA en az iki 2+ harfli kelime (HP, MP, LV, OK, NO, ON, UP vb. dahil)
    if any(len(w) >= 3 for w in words):
        return True
    known_short = {"HP", "MP", "AP", "CP", "DP", "LV", "XP", "SP", "OK", "NO", "ON", "UP", "GO", "VS", "EX", "EP"}
    if any(w.upper() in known_short for w in words):
        return True
    return len(words) >= 2


def _already_translated_p0_keys(existing_tr_dir: Path | None) -> set[str]:
    """Kullanıcının `grafik_temizleme/turkce/` içinde zaten çevirdiği Program 0 dosya adlarını döndürür."""
    if existing_tr_dir is None or not existing_tr_dir.is_dir():
        return set()
    return {p.name.lower() for p in existing_tr_dir.glob("*.png")}


def extract_all_text_graphics(
    *,
    program_romfs_opener: Callable[[int], Any],
    out_dir: Path,
    existing_tr_dir: Path | None = None,
    programs: tuple[int, ...] = (0, 1, 2, 3, 4, 5),
    log_fn: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Tüm 6 programı tarar, OCR ile metin içeren çevrilmemiş grafikleri `out_dir/orijinal/` klasörüne çıkarır."""
    orig_dir = out_dir / "orijinal"
    tr_dir = out_dir / "turkce"
    orig_dir.mkdir(parents=True, exist_ok=True)
    tr_dir.mkdir(parents=True, exist_ok=True)

    done_p0 = _already_translated_p0_keys(existing_tr_dir)
    candidates: dict[str, CandidateImage] = {}  # sha1 -> CandidateImage
    used_names: set[str] = set()

    def _register(
        prog: int,
        base_label: str,
        img: Image.Image,
        src: TextureSource,
    ) -> None:
        w, h = img.size
        if w < _MIN_DIM or h < _MIN_DIM:
            return
        rgba = img.convert("RGBA")
        # Tamamen saydam veya tek renk boş dokuları ele
        extrema = rgba.getextrema()
        if extrema[3][1] == 0:
            return
        if all(lo == hi for lo, hi in extrema[:3]) and extrema[3][0] == extrema[3][1]:
            return
        digest = hashlib.sha1(rgba.tobytes()).hexdigest()
        if digest in candidates:
            candidates[digest].sources.append(src)
            return
        tag = _PROG_TAGS[prog]
        cand_name = f"{tag}__{_safe_stem(base_label)}.png"
        if cand_name.lower() in used_names:
            cand_name = f"{tag}__{_safe_stem(base_label)}_{digest[:6]}.png"
        used_names.add(cand_name.lower())
        candidates[digest] = CandidateImage(
            sha1=digest,
            flat_name=cand_name,
            program=prog,
            width=w,
            height=h,
            img=rgba,
            sources=[src],
        )

    for idx in programs:
        rfs = program_romfs_opener(idx)
        heds = sorted(f for f in rfs.files if f.endswith(".hed"))
        before_cnt = len(candidates)
        log_fn(f"[Program {idx} — {_PROG_TAGS[idx]}] taranıyor ({len(heds)} arşiv)...")

        for hname in heds:
            pname = hname[:-4]
            hed_entries = arsiv.parse_hed(rfs.open(hname).read_all())
            pst = rfs.open(f"{pname}.pkg")

            if idx in (0, 5):
                # Program 0 (Mare, SettingMenu) & Program 5 (Theater): bağımsız TIM2/PNG + uk/l2d/*.l2d
                for he in hed_entries:
                    kn = arsiv.KNOWN_PATHS.get(he.md5, "")
                    low_kn = kn.lower()
                    if any(low_kn.startswith(f"{lang}/") for lang in ("fr", "gr", "it", "sp", "jp")):
                        continue
                    if _is_font_name(low_kn):
                        continue
                    raw = pst.read(he.offset, he.data_length)
                    try:
                        m, _, _, _ = arsiv.unpack_pkg_record(raw)
                    except Exception:
                        continue
                    head4 = m[:4]
                    md5hex = he.md5.hex()
                    if head4 == kh_font.TIM2_MAGIC:
                        p0_flat = f"{hname}__{(kn or md5hex + '.tm2').replace('/', '_')}".lower()
                        if p0_flat.endswith(".tm2"):
                            p0_flat = p0_flat[:-4] + ".png"
                        if idx == 0 and p0_flat in done_p0:
                            continue
                        try:
                            img = kh_font.parse_tim2(m).to_rgba()
                        except Exception:
                            continue
                        label = f"{pname}__{kn[:-4] if kn else md5hex}"
                        _register(idx, label, img, TextureSource(idx, pname, md5hex, "main_tm2", kn))
                    elif head4 == b"\x89PNG":
                        p0_flat = f"{hname}__{(kn or md5hex + '.png').replace('/', '_')}".lower()
                        if idx == 0 and p0_flat in done_p0:
                            continue
                        try:
                            img = Image.open(BytesIO(m)).convert("RGBA")
                        except Exception:
                            continue
                        label = f"{pname}__{kn[:-4] if kn else md5hex}"
                        _register(idx, label, img, TextureSource(idx, pname, md5hex, "main_png", kn))
                    elif head4 == resim.L2D_MAGIC:
                        if idx == 0 and not low_kn.startswith("uk/"):
                            continue
                        slices = resim.find_l2d_tim2_slices(m)
                        base_k = kn[:-4] if kn.endswith(".l2d") else md5hex
                        for si, (off, sz) in enumerate(slices):
                            p0_flat = f"{hname}__{base_k.replace('/', '_')}__tex{si:02d}.png".lower()
                            if idx == 0 and p0_flat in done_p0:
                                continue
                            try:
                                img = kh_font.parse_tim2(m[off : off + sz]).to_rgba()
                            except Exception:
                                continue
                            label = f"{pname}__{base_k}__tex{si:02d}"
                            _register(idx, label, img, TextureSource(idx, pname, md5hex, "l2d_tm2", kn, si))

            elif idx == 2:
                # Program 2 (Re:CoM): UK_/US_ .imz (IMGZ) ve .imd (IMGD)
                for he in hed_entries:
                    h16 = pst.read(he.offset, 16)
                    _dsz, rcnt, _csz, _ = struct.unpack("<IIII", h16)
                    if rcnt == 0:
                        continue
                    tbl = pst.read(he.offset + 16, rcnt * 48)
                    want = False
                    for j in range(rcnt):
                        rn = tbl[j * 48 : j * 48 + 32].split(b"\x00", 1)[0].decode("latin1", "replace")
                        if rn.startswith(("UK_", "US_")) and rn.lower().endswith((".imz", ".imd")) and not _is_font_name(rn):
                            want = True
                            break
                    if not want:
                        continue
                    raw = pst.read(he.offset, he.data_length)
                    md5hex = he.md5.hex()
                    for rn, _ro, rd in arsiv.unpack_remastered_assets(raw):
                        low_rn = rn.lower()
                        if not (rn.startswith(("UK_", "US_")) and low_rn.endswith((".imz", ".imd"))):
                            continue
                        if _is_font_name(low_rn):
                            continue
                        if rd.startswith(resim.IMGZ_MAGIC):
                            for si, (off, sz) in enumerate(resim.find_imgz_slices(rd)):
                                try:
                                    img = resim.parse_imgd_to_rgba(rd[off : off + sz])
                                except Exception:
                                    continue
                                label = f"{rn[:-4]}__sub{si:02d}"
                                _register(idx, label, img, TextureSource(idx, pname, md5hex, "rem_imgz", rn, si))
                        elif rd.startswith(resim.IMGD_MAGIC):
                            try:
                                img = resim.parse_imgd_to_rgba(rd)
                            except Exception:
                                continue
                            _register(idx, rn[:-4], img, TextureSource(idx, pname, md5hex, "rem_imgd", rn, 0))

            else:
                # Program 1 (KH1), Program 3 (KH2), Program 4 (BBS): UK_/US_ (ve KH1 FM_ghelp) .png/.dds
                for he in hed_entries:
                    h16 = pst.read(he.offset, 16)
                    _dsz, rcnt, _csz, _ = struct.unpack("<IIII", h16)
                    if rcnt == 0:
                        continue
                    tbl = pst.read(he.offset + 16, rcnt * 48)
                    want = False
                    for j in range(rcnt):
                        rn = tbl[j * 48 : j * 48 + 32].split(b"\x00", 1)[0].decode("latin1", "replace")
                        low_rn = rn.lower()
                        if (rn.startswith(("UK_", "US_")) or (idx == 1 and rn.startswith("FM_ghelp"))) and low_rn.endswith(
                            (".png", ".dds")
                        ):
                            if not _is_font_name(low_rn):
                                want = True
                                break
                    if not want:
                        continue
                    raw = pst.read(he.offset, he.data_length)
                    md5hex = he.md5.hex()
                    for rn, _ro, rd in arsiv.unpack_remastered_assets(raw):
                        low_rn = rn.lower()
                        if not (rn.startswith(("UK_", "US_")) or (idx == 1 and rn.startswith("FM_ghelp"))):
                            continue
                        if not low_rn.endswith((".png", ".dds")) or _is_font_name(low_rn):
                            continue
                        try:
                            if rd.startswith(b"\x89PNG"):
                                img = Image.open(BytesIO(rd)).convert("RGBA")
                                kind = "rem_png"
                            elif rd.startswith(resim.DDS_MAGIC):
                                img = resim.parse_dds_to_rgba(rd)
                                kind = "rem_dds"
                            else:
                                continue
                        except Exception:
                            continue
                        _register(idx, rn[:-4], img, TextureSource(idx, pname, md5hex, kind, rn, 0))

        log_fn(f"  -> {len(candidates) - before_cnt} yeni benzersiz aday doku (toplam {len(candidates)}).")

    # Tüm benzersiz adayları tek toplu Windows WinRT OCR taramasından geçir
    log_fn(f"\nToplam {len(candidates)} benzersiz aday görsel Windows WinRT OCR ile taranıyor (koyu + açık zemin)...")
    cand_list = list(candidates.values())
    with tempfile.TemporaryDirectory(prefix="kh1525_ocr_") as td:
        tmp_dir = Path(td)
        key_to_cand: dict[str, CandidateImage] = {}
        for i, c in enumerate(cand_list):
            key = f"img_{i:05d}"
            key_to_cand[key] = c
            _make_ocr_composites(c.img, tmp_dir, key)
        ocr_map = run_winrt_ocr_batch(tmp_dir, tmp_dir / "ocr_out.json")

    # Eski orijinal/ dosyalarını temizle (temiz tek liste)
    for old_f in orig_dir.glob("*.png"):
        old_f.unlink()

    kept: list[tuple[CandidateImage, str]] = []
    by_prog_counts: dict[int, int] = {p: 0 for p in programs}
    harita: dict[str, Any] = {}
    for i, c in enumerate(cand_list):
        key = f"img_{i:05d}"
        txt_d = ocr_map.get(f"{key}__D.png", "")
        txt_l = ocr_map.get(f"{key}__L.png", "")
        # Daha çok harf yakalayan sonucu seç
        best_txt = txt_d if len(_WORD_RE.findall(txt_d)) >= len(_WORD_RE.findall(txt_l)) else txt_l
        if not _has_meaningful_text(best_txt):
            continue
        c.img.save(orig_dir / c.flat_name, "PNG")
        kept.append((c, best_txt))
        by_prog_counts[c.program] = by_prog_counts.get(c.program, 0) + 1
        harita[c.flat_name] = {
            "program": c.program,
            "sha1": c.sha1,
            "size": [c.width, c.height],
            "ocr_text": best_txt,
            "sources": [
                {
                    "program": s.program,
                    "archive": s.archive,
                    "md5": s.md5,
                    "kind": s.kind,
                    "member_name": s.member_name,
                    "sub_index": s.sub_index,
                }
                for s in c.sources
            ],
        }

    (out_dir / "harita.json").write_text(json.dumps(harita, ensure_ascii=False, indent=2), encoding="utf-8")

    ozet_lines = [
        f"KINGDOM HEARTS HD 1.5+2.5 ReMIX — Metin İçeren Çevrilmemiş Grafikler ({len(kept)} benzersiz görsel)",
        f"Toplam taranan benzersiz aday: {len(cand_list)} | Zaten çevrilmiş (atlanan P0): {len(done_p0)}",
        "",
    ]
    for p in programs:
        ozet_lines.append(f"- {_PROG_TAGS[p]}: {by_prog_counts.get(p, 0)} görsel")
    ozet_lines.append("")
    for c, txt in sorted(kept, key=lambda x: x[0].flat_name):
        ozet_lines.append(f"{c.flat_name}  ({c.width}x{c.height}, {len(c.sources)}x)  |  OCR: {txt[:120]}")
    (out_dir / "ozet.txt").write_text("\n".join(ozet_lines), encoding="utf-8")

    return {
        "total_candidates": len(cand_list),
        "kept_count": len(kept),
        "skipped_already_translated_p0": len(done_p0),
        "by_program": by_prog_counts,
        "out_dir": str(out_dir),
    }


def load_translated_graphics_map(
    text_graphics_dir: Path,
) -> dict[tuple[int, str], dict[bytes, list[dict[str, Any]]]]:
    """`metinli_grafikler/turkce/` + `harita.json` eşlemesinden değişmiş görselleri yükler.

    Dönüş: `{(program_idx, archive_name): {md5_bytes: [{"kind", "member_name", "sub_index", "png_path"}, ...]}}`
    """
    harita_path = text_graphics_dir / "harita.json"
    tr_dir = text_graphics_dir / "turkce"
    orig_dir = text_graphics_dir / "orijinal"
    if not harita_path.is_file() or not tr_dir.is_dir():
        return {}
    harita = json.loads(harita_path.read_text("utf-8"))
    out: dict[tuple[int, str], dict[bytes, list[dict[str, Any]]]] = {}
    for png_path in sorted(tr_dir.glob("*.png")):
        info = harita.get(png_path.name)
        if not info:
            continue
        orig_path = orig_dir / png_path.name
        if orig_path.is_file():
            im_tr = Image.open(png_path).convert("RGBA")
            im_or = Image.open(orig_path).convert("RGBA")
            if im_tr.size == im_or.size and im_tr.tobytes() == im_or.tobytes():
                continue
        for src in info.get("sources", []):
            key = (int(src["program"]), str(src["archive"]))
            md5_b = bytes.fromhex(str(src["md5"]))
            out.setdefault(key, {}).setdefault(md5_b, []).append(
                {
                    "kind": str(src["kind"]),
                    "member_name": str(src.get("member_name", "")),
                    "sub_index": int(src.get("sub_index", 0)),
                    "png_path": png_path,
                }
            )
    return out


def apply_graphics_to_record(
    base_pkg_record: bytes,
    items: list[dict[str, Any]],
) -> tuple[bytes | None, dict[str, bytes]]:
    """Tek bir Switch PKG kaydına (`base_pkg_record`) Türkçeleştirilmiş görsel dilimlerini uygular.

    Dönüş: `(new_main_data_or_None, remastered_overrides)` — `repack_remastered_record` ile uyumludur.
    """
    orig_main, _, _, _ = arsiv.unpack_pkg_record(base_pkg_record)
    sw_rem = {n: d for n, _, d in arsiv.unpack_remastered_assets(base_pkg_record)}

    cur_main: bytes | None = None
    rem_overrides: dict[str, bytes] = {}

    for item in items:
        kind = item["kind"]
        mname = item["member_name"]
        sub_idx = item["sub_index"]
        png_path: Path = item["png_path"]

        if kind == "main_tm2":
            base_m = cur_main if cur_main is not None else orig_main
            cur_main = resim.encode_tim2_from_rgba(base_m, Image.open(png_path))
        elif kind == "main_png":
            cur_main = png_path.read_bytes()
        elif kind == "l2d_tm2":
            base_m = cur_main if cur_main is not None else orig_main
            slices = resim.find_l2d_tim2_slices(base_m)
            off, sz = slices[sub_idx]
            new_tm2 = resim.encode_tim2_from_rgba(base_m[off : off + sz], Image.open(png_path))
            buf = bytearray(base_m)
            buf[off : off + sz] = new_tm2
            cur_main = bytes(buf)
        elif kind == "rem_png":
            rem_overrides[mname] = png_path.read_bytes()
        elif kind == "rem_dds":
            orig_dds = rem_overrides.get(mname, sw_rem[mname])
            rem_overrides[mname] = resim.encode_dds_from_rgba(orig_dds, Image.open(png_path))
        elif kind == "rem_imgd":
            orig_imgd = rem_overrides.get(mname, sw_rem[mname])
            rem_overrides[mname] = resim.encode_imgd_from_rgba(orig_imgd, Image.open(png_path))
        elif kind == "rem_imgz":
            cur_imgz = rem_overrides.get(mname, sw_rem[mname])
            slices = resim.find_imgz_slices(cur_imgz)
            off, sz = slices[sub_idx]
            new_imgd = resim.encode_imgd_from_rgba(cur_imgz[off : off + sz], Image.open(png_path))
            buf = bytearray(cur_imgz)
            buf[off : off + sz] = new_imgd
            rem_overrides[mname] = bytes(buf)

    return cur_main, rem_overrides

