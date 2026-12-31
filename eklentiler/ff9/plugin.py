"""FINAL FANTASY IX (Switch) biçim, font ve grafik eklentisi."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from pathlib import Path

import UnityPy

from nxceviri.core.formats.base import Context, ControlCode, FormatError, TextEntry
from nxceviri.core.formats.derived import Derived, GraphicsSupport, turkish_dir
from nxceviri.core.plugins import FormatPluginBase

from . import font, mes, resim

_CTX_RM_US = "ff9_rm_us"
_CTX_RM_UK = "ff9_rm_uk"
_CTX_RM_LOC = "ff9_rm_loc"
_CTX_RM_SFA = "ff9_rm_sfa"
_CTX_RM_TEX = "ff9_rm_tex"


def _raw_textasset(obj_read: object) -> bytes:
    sc = getattr(obj_read, "m_Script", b"")
    if isinstance(sc, str):
        return sc.encode("utf-8", errors="surrogateescape")
    return bytes(sc)


def _set_textasset_bytes(obj_read: object, new_bytes: bytes) -> None:
    sc = getattr(obj_read, "m_Script", b"")
    if isinstance(sc, str):
        obj_read.m_Script = new_bytes.decode("utf-8", errors="surrogateescape")
    else:
        obj_read.m_Script = new_bytes
    obj_read.save()  # type: ignore[attr-defined]


def _parse_resource_manager(ggm_bytes: bytes) -> dict[object, object]:
    env = UnityPy.load(ggm_bytes)
    rm_us: dict[int, str] = {}
    rm_uk: dict[str, int] = {}
    rm_tex: dict[int, str] = {}
    rm_loc: int | None = None
    rm_sfa: int | None = None

    for obj in env.objects:
        if obj.type.name != "ResourceManager":
            continue
        for k, pptr in obj.read().m_Container:
            if pptr.file_id != 3:
                continue
            low = k.lower()
            if low.startswith("embeddedasset/text/us/") and not low.endswith("file.list"):
                rm_us[pptr.path_id] = low.removeprefix("embeddedasset/text/us/")
            elif low.startswith("embeddedasset/text/uk/") and not low.endswith("file.list"):
                rm_uk[low.removeprefix("embeddedasset/text/uk/")] = pptr.path_id
            elif low == "embeddedasset/manifest/text/localization.txt":
                rm_loc = pptr.path_id
            elif low == "embeddedasset/fa/s_fa.mpc":
                rm_sfa = pptr.path_id
            elif resim.is_text_texture_path(low):
                rm_tex[pptr.path_id] = low

    return {
        _CTX_RM_US: rm_us,
        _CTX_RM_UK: rm_uk,
        _CTX_RM_LOC: rm_loc,
        _CTX_RM_SFA: rm_sfa,
        _CTX_RM_TEX: rm_tex,
    }


def _extract_one(rel_path: str, raw: bytes) -> list[TextEntry]:
    if rel_path == "location/loc_name.mes":
        return mes.extract_loc_name(rel_path, raw)
    if rel_path == "title/warning":
        return mes.extract_warning(rel_path, raw)
    return mes.extract_mes(rel_path, raw)


def _inject_one(rel_path: str, raw: bytes, translations: Mapping[str, str]) -> bytes:
    if rel_path == "location/loc_name.mes":
        return mes.inject_loc_name(rel_path, raw, translations)
    if rel_path == "title/warning":
        return mes.inject_warning(rel_path, raw, translations)
    return mes.inject_mes(rel_path, raw, translations)


class Eklenti(FormatPluginBase):
    name = "ff9"
    label = "FINAL FANTASY IX (Unity resources.assets)"
    candidates_only = False
    path_suffixes = ()
    unsupported_letters = ""
    font_support = (
        "Data/resources.assets içindeki şifreli s_fa.mpc (TBUDGoStd-Bold) TrueType fontuna "
        "eksik 5 Türkçe harf (ğ Ğ İ ş Ş) kendi gliflerinden türetilerek dışa aktarmada eklenir; "
        "ç Ç ı ö Ö ü Ü â Â î Î û Û yerleşiktir."
    )
    graphics = GraphicsSupport("ff9", resim.export_originals)

    def __init__(self) -> None:
        self._rm_cache: dict[object, object] = {}

    def detect(self, path: str, head: bytes) -> bool:
        low = path.replace("\\", "/").lower()
        return low in ("data/resources.assets", "data/globalgamemanagers")

    def collect_context(self, data: bytes, path: str = "") -> dict[object, object]:
        low = path.replace("\\", "/").lower()
        if low == "data/globalgamemanagers":
            ctx = _parse_resource_manager(data)
            self._rm_cache = dict(ctx)
            return ctx
        return {}

    def language(self, data: bytes) -> str | None:
        return "en"

    def movable_code(self, code: ControlCode) -> bool:
        return mes.is_movable_code(code)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        if not data or len(data) < 32:
            raise FormatError("Geçersiz veya çok kısa Unity dosyası.")
        try:
            env = UnityPy.load(data)
        except Exception as exc:
            raise FormatError(f"Unity dosyası okunamadı: {exc}") from exc
        if not env.objects:
            raise FormatError("Geçerli bir Unity serileştirilmiş dosyası değil.")

        # Data/globalgamemanagers yalnızca ResourceManager haritası taşır; metin satırı yoktur.
        if any(o.type.name == "ResourceManager" for o in env.objects):
            ctx = _parse_resource_manager(data)
            self._rm_cache = dict(ctx)
            return []

        rm_us: dict[int, str] = {}
        rm_loc: int | None = None
        if context and _CTX_RM_US in context:
            rm_us = context[_CTX_RM_US]  # type: ignore[assignment]
            rm_loc = context.get(_CTX_RM_LOC)  # type: ignore[assignment]
        elif _CTX_RM_US in self._rm_cache:
            rm_us = self._rm_cache[_CTX_RM_US]  # type: ignore[assignment]
            rm_loc = self._rm_cache.get(_CTX_RM_LOC)  # type: ignore[assignment]

        objs = {o.path_id: o for o in env.objects if o.type.name == "TextAsset"}
        entries: list[TextEntry] = []

        if rm_us:
            for pid, rel_path in sorted(rm_us.items(), key=lambda kv: kv[1]):
                obj = objs.get(pid)
                if obj is None:
                    continue
                raw = _raw_textasset(obj.read())
                entries.extend(_extract_one(rel_path, raw))
            if rm_loc is not None and rm_loc in objs:
                raw_loc = _raw_textasset(objs[rm_loc].read())
                entries.extend(mes.extract_localization(raw_loc))
        else:
            # Bağlamsız test/tek dosya yedek yolu
            for _pid, obj in sorted(objs.items()):
                d = obj.read()
                nm = getattr(d, "m_Name", "")
                raw = _raw_textasset(d)
                if nm == "Localization.txt":
                    entries.extend(mes.extract_localization(raw))
                elif nm.endswith(".mes"):
                    entries.extend(_extract_one(nm, raw))

        return entries

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if not translations:
            return data
        try:
            env = UnityPy.load(data)
        except Exception as exc:
            raise FormatError(f"Unity dosyası okunamadı: {exc}") from exc
        if not env.objects:
            raise FormatError("Geçerli bir Unity serileştirilmiş dosyası değil.")
        if any(o.type.name == "ResourceManager" for o in env.objects):
            return data

        rm_us: dict[int, str] = self._rm_cache.get(_CTX_RM_US, {})  # type: ignore[assignment]
        rm_uk: dict[str, int] = self._rm_cache.get(_CTX_RM_UK, {})  # type: ignore[assignment]
        rm_loc: int | None = self._rm_cache.get(_CTX_RM_LOC)  # type: ignore[assignment]

        objs = {o.path_id: o for o in env.objects if o.type.name == "TextAsset"}
        changed = False
        known_prefixes: set[str] = set()

        if rm_us:
            for pid, rel_path in sorted(rm_us.items(), key=lambda kv: kv[1]):
                known_prefixes.add(f"{rel_path}#")
                obj = objs.get(pid)
                if obj is None:
                    continue
                d = obj.read()
                raw = _raw_textasset(d)
                new_raw = _inject_one(rel_path, raw, translations)
                if new_raw != raw:
                    _set_textasset_bytes(d, new_raw)
                    changed = True
                    # Switch UK dilinde de Türkçe görünmesi için UK kopyasına yansıt
                    uk_pid = rm_uk.get(rel_path)
                    if uk_pid is not None and uk_pid in objs:
                        uk_d = objs[uk_pid].read()
                        _set_textasset_bytes(uk_d, new_raw)
            if rm_loc is not None and rm_loc in objs:
                known_prefixes.add("localization.txt#")
                loc_d = objs[rm_loc].read()
                raw_loc = _raw_textasset(loc_d)
                new_loc = mes.inject_localization(raw_loc, translations)
                if new_loc != raw_loc:
                    _set_textasset_bytes(loc_d, new_loc)
                    changed = True
        else:
            for _pid, obj in sorted(objs.items()):
                d = obj.read()
                nm = getattr(d, "m_Name", "")
                raw = _raw_textasset(d)
                if nm == "Localization.txt":
                    known_prefixes.add("localization.txt#")
                    new_loc = mes.inject_localization(raw, translations)
                    if new_loc != raw:
                        _set_textasset_bytes(d, new_loc)
                        changed = True
                elif nm.endswith(".mes"):
                    known_prefixes.add(f"{nm}#")
                    new_raw = _inject_one(nm, raw, translations)
                    if new_raw != raw:
                        _set_textasset_bytes(d, new_raw)
                        changed = True

        # Bilinmeyen anahtar kontrolü
        for k in translations:
            if not any(k.startswith(p) for p in known_prefixes):
                raise FormatError(f"Bilinmeyen anahtar: {k}", key=k)

        if not changed:
            return data
        return env.file.save()

    def game_file_patches(self) -> dict[str, Callable[[bytes], bytes]]:
        """Dışa aktarmada `Data/resources.assets` içindeki `s_fa.mpc` fontunu yamalar."""

        def _patch_resources(res_bytes: bytes) -> bytes:
            env = UnityPy.load(res_bytes)
            sfa_pid = self._rm_cache.get(_CTX_RM_SFA)
            changed = False
            for obj in env.objects:
                if obj.type.name != "TextAsset":
                    continue
                if sfa_pid is not None and obj.path_id != sfa_pid:
                    continue
                d = obj.read()
                if getattr(d, "m_Name", "") != "s_fa.mpc":
                    continue
                raw = _raw_textasset(d)
                new_mpc, added, _ttf = font.patch_s_fa_mpc(raw)
                if added and new_mpc != raw:
                    _set_textasset_bytes(d, new_mpc)
                    changed = True
                break
            return env.file.save() if changed else res_bytes

        return {"Data/resources.assets": _patch_resources}

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None = None,
    ) -> Derived:
        """Türkçe görsel varsa (`grafik_temizleme/turkce/`) raporlar; font notunu bildirir."""
        notes = ["TBUDGoStd-Bold (s_fa.mpc): +ğ Ğ İ ş Ş"]
        if game_dir is not None and "Data/globalgamemanagers" in files and "Data/resources.assets" in files:
            tdir = turkish_dir(game_dir)
            if tdir is not None and any(tdir.glob("*.png")):
                # Görseller varsa burada uygulanabilir (ileride ayrı .resS desteğiyle)
                pass
        return Derived(font_notes=tuple(notes))


PLUGIN = Eklenti()
