"""STEINS;GATE RE:BOOT (Nintendo Switch / M2 mzs+PSB) NXTR biçim eklentisi.

Bütün kod tek eklenti klasöründedir (`eklentiler/steinsgate_reboot/`):
- `arsiv.py`: M2 `mzs\\0` (Zstd + 131-bayt MT19937 XOR) ve `*_info.psb.m` / `*_body.bin` arşiv biçimi
- `metin.py`: PSB v3 senaryo (`.ks`) ve yapılandırma (`text`, `flowdata`, `maildata`, `maildoc`, `mailex`,
  `phone_master`, `tips`) metin çıkarıcı/yazıcı
- `exefs.py`: ExeFS `main` 12 İngilizce sistem/kayıt/yükleme/silme dizgisi ve IPS32 yaması
- `font.py`: `hiragino_pro_w6.otf` (+ğ Ğ İ) ve `sourcehansansjp-medium.otf` (+ğ Ğ ı İ ş Ş) CFF-CID yaması
- `resim.py`: `image_hd` ve `motion` PSB v4 `ASTC_8BPP`/`L8`/`A8` grafik çıkarma/yerleştirme
- `delta.py`: Büyük arşivler için `AADL` v1 aralık-tabanlı delta üreticisi ve SHA-256 doğrulayıcısı
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.archives import psb
from nxceviri.core.formats.base import (
    SOURCE_PATH,
    Context,
    ControlCode,
    FormatError,
    TextEntry,
)
from nxceviri.core.formats.derived import Derived, GraphicsSupport, turkish_dir
from nxceviri.core.plugins import FormatPluginBase

from . import arsiv, exefs, font, metin, resim


class SteinsGateRebootPlugin(FormatPluginBase):
    name = "steinsgate_reboot"
    label = "STEINS;GATE RE:BOOT (M2 mzs/PSB)"
    candidates_only = False
    path_suffixes = ()
    unsupported_letters = ""
    font_support = (
        "Oyunun font_body.bin arşivindeki hiragino_pro_w6.otf (+ğ Ğ İ) ve "
        "sourcehansansjp-medium.otf (+ğ Ğ ı İ ş Ş) CFF-CID fontlarına eksik Türkçe harfleri "
        "dışa aktarmada ekler; Sarasa fontlarında 18 Türkçe harf yerleşiktir."
    )
    graphics = GraphicsSupport("grafik_temizleme", resim.export_originals)

    def __init__(self) -> None:
        self._exefs_translations: dict[str, str] = {}

    def archive_formats(self) -> tuple[arsiv.MzsArchiveFormat, ...]:
        return (arsiv.MzsArchiveFormat(),)

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/")
        if ">" in norm:
            arc_path, member = norm.split(">", 1)
            arc_base = arc_path.rsplit("/", 1)[-1].lower()
            if arc_base not in arsiv.TEXT_ARCHIVE_INDICES:
                return False
            if member == exefs.EXEFS_MEMBER_NAME:
                return exefs.is_exefs_blob(head)
            low_m = member.lower()
            if arc_base == "config_info.psb.m" and low_m not in metin.CONFIG_TEXT_MEMBERS:
                return False
            if arc_base == "scenario_info.psb.m" and not low_m.endswith(".ks"):
                return False
            return psb.is_psb(head)
        # scanner.py arşiv üyelerini öneksiz ("text", "tips", "resg01_01.ks"...) geçirir
        if exefs.is_exefs_blob(head):
            return True
        base = norm.rsplit("/", 1)[-1].lower()
        if psb.is_psb(head):
            return base.endswith(".ks") or base in metin.CONFIG_TEXT_MEMBERS
        return False

    def languages(self, data: bytes) -> list[str]:
        return ["en"]

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if exefs.is_exefs_blob(data):
            return exefs.extract_exefs(data)
        hint = ""
        if context is not None:
            raw_path = context.get(SOURCE_PATH)
            if isinstance(raw_path, str):
                hint = raw_path
        return metin.extract_psb_entries(data, member_hint=hint)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if exefs.is_exefs_blob(data):
            new_blob, changed = exefs.inject_exefs(data, translations)
            if changed:
                self._exefs_translations = dict(changed)
            return new_blob
        return metin.inject_psb_translations(data, translations)

    def exefs_patches(self, code: bytes) -> dict[str, bytes]:
        if not self._exefs_translations:
            return {}
        return exefs.build_ips32_patches(code, self._exefs_translations)

    def movable_code(self, code: ControlCode) -> bool:
        raw = code.raw.decode("utf-8", "ignore")
        return raw.startswith("${") and raw.endswith("}")

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        raw = code.raw.decode("utf-8", "ignore")
        if raw.startswith("<tips,") and raw.endswith(","):
            return ("tips", "open")
        if raw == ">":
            return ("tips", "close")
        return None

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        out = Derived()
        file_set = set(files)

        # 1. Font yaması (font_info.psb.m + font_body.bin)
        if "font_info.psb.m" in file_set and "font_body.bin" in file_set:
            try:
                idx_blob = read("font_info.psb.m")
                _, root = arsiv.open_mzs_index("font_info.psb.m", idx_blob)
                finfo = root.get("file_info") or {}
                sufs = list(root.get("expire_suffix_list") or [])
                body_bytes = read("font_body.bin")
                font_changes: dict[str, bytes] = {}
                for target in font.TARGET_FONT_MEMBERS:
                    if target not in finfo:
                        continue
                    off, sz = finfo[target]
                    raw_otf, _ = arsiv.decode_member_blob(body_bytes[off : off + sz], target, sufs)
                    patched_otf, added = font.patch_otf_font(raw_otf)
                    if added:
                        font_changes[target] = patched_otf
                        out.font_notes.append(f"{target}: eklenen harfler: {added}")
                if font_changes:
                    new_idx, new_body = arsiv.rebuild_archive(
                        "font_info.psb.m", idx_blob, body_bytes, font_changes
                    )
                    out.files["font_info.psb.m"] = new_idx
                    out.files["font_body.bin"] = new_body
            except FormatError as exc:
                out.font_notes.append(f"Font yaması uygulanamadı: {exc}")

        # 2. Çevrilmiş Türkçe görseller (grafik_temizleme/turkce/)
        if game_dir is not None:
            tr_dir = turkish_dir(game_dir / "grafik_temizleme")
            if tr_dir is not None and tr_dir.is_dir():
                from PIL import Image

                # 2a. Gevşek PNG'ler
                for png_name in resim.LOOSE_PNG_FILES:
                    cand = tr_dir / f"loose__{png_name}"
                    if cand.is_file():
                        out.files[png_name] = cand.read_bytes()

                # 2b. image_hd_body.bin görselleri
                if "image_hd_info.psb.m" in file_set and "image_hd_body.bin" in file_set:
                    ihd_pngs = {
                        p.stem[len("image_hd__") :]: p
                        for p in tr_dir.glob("image_hd__*.png")
                    }
                    if ihd_pngs:
                        idx_blob = read("image_hd_info.psb.m")
                        _, iroot = arsiv.open_mzs_index("image_hd_info.psb.m", idx_blob)
                        ifinfo = iroot.get("file_info") or {}
                        isufs = list(iroot.get("expire_suffix_list") or [])
                        ibody = read("image_hd_body.bin")
                        ihd_changes: dict[str, bytes] = {}
                        for mname, png_path in sorted(ihd_pngs.items()):
                            if mname not in ifinfo:
                                continue
                            off, sz = ifinfo[mname]
                            dec, _ = arsiv.decode_member_blob(ibody[off : off + sz], mname, isufs)
                            with Image.open(png_path) as im:
                                ihd_changes[mname] = resim.patch_image_hd_psb(dec, im)
                        if ihd_changes:
                            new_idx, new_body = arsiv.rebuild_archive(
                                "image_hd_info.psb.m", idx_blob, ibody, ihd_changes
                            )
                            out.files["image_hd_info.psb.m"] = new_idx
                            out.files["image_hd_body.bin"] = new_body

                # 2c. motion_body.bin UI dokuları
                if "motion_info.psb.m" in file_set and "motion_body.bin" in file_set:
                    mot_by_member: dict[str, dict[str, Path]] = {}
                    for p in tr_dir.glob("motion__*.png"):
                        rest = p.stem[len("motion__") :]
                        if "__" not in rest:
                            continue
                        mname, sk = rest.split("__", 1)
                        mot_by_member.setdefault(mname, {})[sk] = p
                    if mot_by_member:
                        idx_blob = read("motion_info.psb.m")
                        _, mroot = arsiv.open_mzs_index("motion_info.psb.m", idx_blob)
                        mfinfo = mroot.get("file_info") or {}
                        msufs = list(mroot.get("expire_suffix_list") or [])
                        mbody = read("motion_body.bin")
                        mot_changes: dict[str, bytes] = {}
                        for mname, sk_map in sorted(mot_by_member.items()):
                            if mname not in mfinfo:
                                continue
                            off, sz = mfinfo[mname]
                            dec, _ = arsiv.decode_member_blob(mbody[off : off + sz], mname, msufs)
                            imgs = {sk: Image.open(pp).convert("RGBA") for sk, pp in sk_map.items()}
                            try:
                                mot_changes[mname] = resim.patch_motion_psb(dec, imgs)
                            finally:
                                for im in imgs.values():
                                    im.close()
                        if mot_changes:
                            new_idx, new_body = arsiv.rebuild_archive(
                                "motion_info.psb.m", idx_blob, mbody, mot_changes
                            )
                            out.files["motion_info.psb.m"] = new_idx
                            out.files["motion_body.bin"] = new_body

        return out


# NXTR eklenti yükleyicisinin aradığı standart dışa aktarım
PLUGIN = SteinsGateRebootPlugin()
