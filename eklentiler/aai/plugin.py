"""Ace Attorney Investigations Collection (010005501E68C000) NXTR biçim eklentisi.

Tek eklentide tüm katmanları birleştirir:
  1. GK1 senaryo metinleri (`gk1_scriptmessage_eng_*`, 294 TextAsset — UTF-32LE + 29 `0xFFFFFF` opkodu)
  2. GK2 senaryo metinleri (`gk2_scriptmessage_eng_*`, 443 TextAsset — `" TPS"` XOR `0x55AA` + 343 opkod)
  3. Unity Localization İngilizce dizge tabloları (`localization-string-tables-english(en)_*`,
     27 çevrilebilir tablo; `FontTable_en` dışlanır) + `Data/resources.assets` `English` sistem diyalogları
  4. CFF-CID Türkçe font yaması (`FOT-MODEMINALARGEPRO-R/M/B`, `FOT-UDMarugo_LargePro-DB` → +`ğ İ ş Ğ Ş`)
  5. Grafik çıkarma (`Dışa Aktar → Görseller`) ve geri yazma (`grafik_temizleme/turkce/`)
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path
from typing import Any

import UnityPy

from nxceviri.core.formats.base import Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import delta, font, gk1, gk2, loc, resim

_BUNDLE_MAGIC = b"UnityFS\x00"
_CATALOG_PATH = "Data/StreamingAssets/aa/catalog.json"

_GK1_PREFIX = "gk1_scriptmessage_eng_"
_GK2_PREFIX = "gk2_scriptmessage_eng_"
_LOC_EN_PREFIX = "localization-string-tables-english(en)_"
_LOC_SHARED_PREFIX = "localization-assets-shared_"
_RESOURCES_PATH = "data/resources.assets"


def _file_role(path: str) -> str | None:
    low = path.replace("\\", "/").lower()
    name = low.rsplit("/", 1)[-1]
    if low == _RESOURCES_PATH or low.endswith("/" + _RESOURCES_PATH):
        return "resources"
    if not name.endswith(".bundle"):
        return None
    if name.startswith(_GK1_PREFIX):
        return "gk1"
    if name.startswith(_GK2_PREFIX):
        return "gk2"
    if name.startswith(_LOC_EN_PREFIX):
        return "loc_en"
    if name.startswith(_LOC_SHARED_PREFIX):
        return "loc_shared"
    return None


def _load_unity(data: bytes) -> Any:
    try:
        return UnityPy.load(data)
    except Exception as exc:
        raise FormatError(f"Unity dosyası açılamadı ({type(exc).__name__}).") from None


def _save_unity(env: Any, is_bundle: bool) -> bytes:
    if is_bundle:
        return bytes(env.file.save(packer="lz4"))
    return bytes(env.file.save())


def _text_bytes(raw: Any) -> bytes:
    if isinstance(raw, (bytes, bytearray, memoryview)):
        return bytes(raw)
    if isinstance(raw, str):
        return raw.encode("utf-8", "surrogateescape")
    return bytes(raw)


def _bytes_to_text(raw: bytes) -> str:
    return raw.decode("utf-8", "surrogateescape")


def _extract_gk1_bundle(env: Any) -> list[TextEntry]:
    assets: list[tuple[str, int, bytes]] = []
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        assets.append((str(d.m_Name), int(obj.path_id), _text_bytes(d.m_Script)))
    assets.sort(key=lambda item: (item[0], item[1]))
    entries: list[TextEntry] = []
    for name, _pid, blob in assets:
        entries.extend(gk1.extract_gk1_asset(name, blob, start_index=len(entries)))
    return entries


def _inject_gk1_bundle(env: Any, translations: Mapping[str, str]) -> bool:
    if not translations:
        return False
    by_asset: dict[str, dict[str, str]] = {}
    for k, v in translations.items():
        parts = k.split("|")
        if len(parts) != 3 or parts[0] != "gk1":
            raise FormatError(f"Bilinmeyen GK1 anahtarı: “{k}”.", key=k)
        by_asset.setdefault(parts[1], {})[k] = v

    objs_by_name: dict[str, tuple[Any, Any]] = {}
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            d = obj.read()
            objs_by_name[str(d.m_Name)] = (obj, d)

    for aname in by_asset:
        if aname not in objs_by_name:
            first_key = next(iter(by_asset[aname]))
            raise FormatError(f"GK1 varlığı pakette bulunamadı: “{aname}”.", key=first_key)

    any_changed = False
    for aname, sub_tr in by_asset.items():
        _obj, d = objs_by_name[aname]
        orig = _text_bytes(d.m_Script)
        new_blob = gk1.inject_gk1_asset(aname, orig, sub_tr)
        if new_blob != orig:
            d.m_Script = _bytes_to_text(new_blob)
            d.save()
            any_changed = True
    return any_changed


def _extract_gk2_bundle(env: Any) -> list[TextEntry]:
    assets: list[tuple[str, int, bytes]] = []
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        assets.append((str(d.m_Name), int(obj.path_id), _text_bytes(d.m_Script)))
    assets.sort(key=lambda item: (item[0], item[1]))
    entries: list[TextEntry] = []
    for name, _pid, blob in assets:
        entries.extend(gk2.extract_gk2_asset(name, blob, start_index=len(entries)))
    return entries


def _inject_gk2_bundle(env: Any, translations: Mapping[str, str]) -> bool:
    if not translations:
        return False
    by_asset: dict[str, dict[str, str]] = {}
    for k, v in translations.items():
        parts = k.split("|")
        if len(parts) != 4 or parts[0] != "gk2":
            raise FormatError(f"Bilinmeyen GK2 anahtarı: “{k}”.", key=k)
        by_asset.setdefault(parts[1], {})[k] = v

    objs_by_name: dict[str, tuple[Any, Any]] = {}
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            d = obj.read()
            objs_by_name[str(d.m_Name)] = (obj, d)

    for aname in by_asset:
        if aname not in objs_by_name:
            first_key = next(iter(by_asset[aname]))
            raise FormatError(f"GK2 varlığı pakette bulunamadı: “{aname}”.", key=first_key)

    any_changed = False
    for aname, sub_tr in by_asset.items():
        _obj, d = objs_by_name[aname]
        orig = _text_bytes(d.m_Script)
        new_blob = gk2.inject_gk2_asset(aname, orig, sub_tr)
        if new_blob != orig:
            d.m_Script = _bytes_to_text(new_blob)
            d.save()
            any_changed = True
    return any_changed


def _detect_data_kind(env: Any) -> str:
    """`inject` veya bağlamsız `extract` için yüklü Unity verisinin türünü algılar."""
    has_string_table = False
    has_gk1 = False
    has_gk2 = False
    has_res_en = False
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            d = obj.read()
            nm = str(getattr(d, "m_Name", ""))
            b = _text_bytes(d.m_Script)
            if nm == "English" and b"SYS_DLG_" in b:
                has_res_en = True
                break
            if b.startswith(gk2.TPS_MAGIC):
                has_gk2 = True
                break
            if nm.startswith(("gk1_", "_unused_")) and len(b) >= 4 and len(b) % 4 == 0:
                has_gk1 = True
                break
        elif obj.type.name == "MonoBehaviour":
            if getattr(obj.assets_file, "_enable_type_tree", True):
                try:
                    tr = obj.read_typetree()
                    if isinstance(tr, dict) and "m_TableData" in tr and "m_LocaleId" in tr:
                        has_string_table = True
                except Exception:
                    pass
    if has_res_en:
        return "resources"
    if has_gk2:
        return "gk2"
    if has_gk1:
        return "gk1"
    if has_string_table:
        return "loc_en"
    return "other"


class Eklenti(FormatPluginBase):
    name = "aai"
    label = "Ace Attorney Investigations (GK1 + GK2 + Localization)"
    candidates_only = False
    path_suffixes = (".bundle", ".assets")
    unsupported_letters = ""
    font_support = (
        "İngilizce arayüz ve diyalog fontları (FOT-MODEMINALARGEPRO-R/M/B, FOT-UDMarugo_LargePro-DB) "
        "CFF-CID biçimindedir; eksik 5 Türkçe harf (ğ İ ş Ğ Ş) dışa aktarmada eklenti tarafından eklenir "
        "(ç ı ö ü Ç Ö Ü â î û Â Î Û yerleşiktir)."
    )
    graphics = GraphicsSupport(resim.FOLDER_NAME, resim.export_originals)

    def detect(self, path: str, head: bytes) -> bool:
        role = _file_role(path)
        if role is None:
            return False
        if role == "resources":
            return len(head) >= 20
        return head.startswith(_BUNDLE_MAGIC)

    def path_language(self, path: str) -> str | None:
        role = _file_role(path)
        if role in ("gk1", "gk2", "loc_en", "resources"):
            return "en"
        return None

    def language(self, data: bytes) -> str | None:
        return None

    def collect_context(self, data: bytes, path: str = "") -> dict[object, object]:
        if _file_role(path) != "loc_shared":
            return {}
        env = _load_unity(data)
        return loc.collect_shared_context(env)

    def movable_code(self, code: ControlCode) -> bool:
        return gk1.is_movable_gk1_code(code) or gk2.is_movable_gk2_code(code) or loc.is_movable_loc_code(code)

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        return loc.paired_loc_code(code)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        env = _load_unity(data)
        kind = _detect_data_kind(env)
        if kind == "gk1":
            return _extract_gk1_bundle(env)
        if kind == "gk2":
            return _extract_gk2_bundle(env)
        if kind == "loc_en":
            return loc.extract_string_tables(env, context)
        if kind == "resources":
            return loc.extract_resources_english(env)
        return []

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if not translations:
            return data
        is_bundle = data.startswith(_BUNDLE_MAGIC)
        env = _load_unity(data)
        kind = _detect_data_kind(env)
        if kind == "gk1":
            changed = _inject_gk1_bundle(env, translations)
        elif kind == "gk2":
            changed = _inject_gk2_bundle(env, translations)
        elif kind == "loc_en":
            changed = loc.inject_string_tables(env, translations)
        elif kind == "resources":
            changed = loc.inject_resources_english(env, translations)
        else:
            raise FormatError("Dosya AAI eklentisinin desteklediği bir metin paketinde değil.")
        if not changed:
            return data
        return _save_unity(env, is_bundle=is_bundle)

    def game_file_patches(self) -> dict[str, Callable[[bytes], bytes]]:
        """`Data/resources.assets` hem `English` metnini hem `FOT-UDMarugo_LargePro-DB` fontunu taşır;
        metin yazımından sonra yerinde font yaması uygulayarak metin çevirilerinin ezilmesini önler."""

        def _patch_resources_font(data: bytes) -> bytes:
            patched, _notes = font.patch_unity_font_container(data)
            return patched

        return {"Data/resources.assets": _patch_resources_font}

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        """Diğer 7 font kapsayıcısına CFF-CID Türkçe font yamasını ve `turkce/` grafiklerini uygular."""
        out = Derived()
        font_buffers: dict[str, bytes] = {}
        changed_sizes: set[int] = set()

        for fp in font.FONT_CONTAINER_PATHS:
            if fp == "Data/resources.assets" or fp not in files:
                continue
            orig = read(fp)
            patched, fnotes = font.patch_unity_font_container(orig)
            if fnotes:
                font_buffers[fp] = patched
                out.files[fp] = patched
                changed_sizes.add(len(orig))
                out.font_notes.extend(f"{n} ({Path(fp).name})" for n in fnotes)

        gfx_derived, gfx_sizes = resim.build_graphics_derived(read, files, game_dir, existing_buffers=font_buffers)
        out.merge(gfx_derived)
        changed_sizes.update(gfx_sizes)

        # Değiştirilen paketlerden herhangi biri Addressables CRC denetimine tabi ise catalog.json'u güncelle
        if changed_sizes and _CATALOG_PATH in files:
            cat_orig = read(_CATALOG_PATH)
            cat_new = resim.patch_catalog_crc_bytes(cat_orig, changed_sizes)
            if cat_new != cat_orig:
                out.files[_CATALOG_PATH] = cat_new
                out.notes.append("Addressables catalog.json: değiştirilen paketlerin CRC denetimi sıfırlandı.")

        return out


PLUGIN = Eklenti()
