"""Persona 4 Golden (Switch) NXTR biçim eklentisi.

Kapsam:
- Arşiv: `data_e.cpk` (İngilizce üst katman CPK; `init.bin` iç üyeleri ayrı sunulur).
- Metin biçimleri: `MSG1` (`.bmd`), `FLW0` (`.bf`), `PMD1` (`.pm1`), `BVP` (`.bvp`),
  özyinelemeli `PAK` (`v1_252` / `v2_32`: `.bin`, `.arc`, `.pac`, `.pack`, `.pak`),
  `MSG.TBL`, `AICALC.TBL`, `init/itemtbl.bin`, sabit genişlikli `.ctd` / `.ftd` / `.dat` tabloları.
- Yazı tipi: `init.bin/system/font/font0.fnt` (`FNT0`) içine eksik 6 Türkçe harfi (`ı İ ş Ş ğ Ğ`)
  yazı tipinin kendi gliflerinden türeterek dışa aktarmada ekler; `ç Ç ö Ö ü Ü â Â î Î û Û` yerleşiktir.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from nxceviri.core.archives import nested
from nxceviri.core.formats.base import (
    SOURCE_PATH,
    ArchiveFormat,
    Context,
    ControlCode,
    FormatError,
    TextEntry,
)
from nxceviri.core.formats.derived import Derived, GraphicsSupport
from nxceviri.core.plugins import FormatPluginBase

from . import arsiv, containers, encoding, font, msg1, resim, tables

#: Yalnızca sprite/harita/efekt içeren büyük PAK'lar (tarama hızı için atlanır).
_SKIP_NON_TEXT_PREFIXES = (
    "field/lmap_spr/",
    "skill/",
    "battle/panel/",
)
_SKIP_NON_TEXT_FILES = frozenset(
    {
        "title/channelMain.arc",
        "title/quiz.pack",
        "title/title.bin",
        "battle/btleff.bin",
        "camp/party/party.bin",
    }
)

_MAX_PAK_DEPTH = 3


def _looks_like_pak_head(head: bytes) -> bool:
    """İlk 64 bayttan Atlus PAK (v2_32 veya v1_252) olasılığını hızlıca denetler."""
    if len(head) < 16:
        return False
    cnt = struct.unpack_from("<I", head, 0)[0]
    if 0 < cnt < 5000:
        rn = head[4:36]
        if len(rn) >= 8 and rn[0] != 0:
            z = rn.split(b"\x00", 1)[0]
            if z and all(32 <= b < 127 for b in z):
                return True
    if head[0] != 0:
        z = head.split(b"\x00", 1)[0]
        if len(z) >= 4 and all(32 <= b < 127 for b in z) and (b"." in z or b"/" in z):
            return True
    return False


def _extract_any(
    data: bytes,
    name: str,
    *,
    key_prefix: str = "",
    context_prefix: str = "",
    depth: int = 0,
) -> list[TextEntry]:
    low = name.lower()
    if msg1.is_msg1(data):
        return msg1.extract_msg1(data, key_prefix=key_prefix, context_prefix=context_prefix)
    if containers.is_flw0(data):
        return containers.extract_flw0(data, key_prefix=key_prefix, context_prefix=context_prefix)
    if containers.is_pmd1(data):
        return containers.extract_pmd1(data, key_prefix=key_prefix, context_prefix=context_prefix)
    if containers.is_bvp(name, data):
        return containers.extract_bvp(data, key_prefix=key_prefix, context_prefix=context_prefix)
    if low.endswith("msg.tbl"):
        return tables.extract_msg_tbl(data, key_prefix=key_prefix, context_prefix=context_prefix)
    if low.endswith("aicalc.tbl"):
        return tables.extract_aicalc_tbl(data, key_prefix=key_prefix, context_prefix=context_prefix)
    if tables.is_itemtbl(name, data):
        return tables.extract_itemtbl(data, key_prefix=key_prefix, context_prefix=context_prefix)

    if depth < _MAX_PAK_DEPTH:
        pak = containers.parse_pak(data)
        if pak is not None:
            out: list[TextEntry] = []
            for e in pak.entries:
                sub = _extract_any(
                    e.data,
                    e.name,
                    key_prefix=f"{key_prefix}{e.name}::",
                    context_prefix=f"{context_prefix}{e.name} / ",
                    depth=depth + 1,
                )
                for item in sub:
                    out.append(
                        TextEntry(
                            key=item.key,
                            index=len(out),
                            source=item.source,
                            codes=item.codes,
                            max_length=item.max_length,
                            context=item.context,
                        )
                    )
            return out

    if low.endswith((".ctd", ".ftd")):
        return tables.extract_fixed_table(data, 16, key_prefix=key_prefix, context_prefix=context_prefix)
    if low.endswith(".dat"):
        return tables.extract_fixed_table(data, 8, key_prefix=key_prefix, context_prefix=context_prefix)
    return []


def _inject_any(
    data: bytes,
    name: str,
    translations: Mapping[str, str],
    *,
    key_prefix: str = "",
    depth: int = 0,
) -> bytes:
    if not translations:
        return data
    low = name.lower()
    if msg1.is_msg1(data):
        return msg1.inject_msg1(data, translations, key_prefix=key_prefix)
    if containers.is_flw0(data):
        return containers.inject_flw0(data, translations, key_prefix=key_prefix)
    if containers.is_pmd1(data):
        return containers.inject_pmd1(data, translations, key_prefix=key_prefix)
    if containers.is_bvp(name, data):
        return containers.inject_bvp(data, translations, key_prefix=key_prefix)
    if low.endswith("msg.tbl"):
        return tables.inject_msg_tbl(data, translations, key_prefix=key_prefix)
    if low.endswith("aicalc.tbl"):
        return tables.inject_aicalc_tbl(data, translations, key_prefix=key_prefix)
    if tables.is_itemtbl(name, data):
        return tables.inject_itemtbl(data, translations, key_prefix=key_prefix)

    if depth < _MAX_PAK_DEPTH:
        pak = containers.parse_pak(data)
        if pak is not None:
            updates: dict[str, bytes] = {}
            matched_keys: set[str] = set()
            for e in pak.entries:
                sub_pref = f"{key_prefix}{e.name}::"
                sub_trans = {k: v for k, v in translations.items() if k.startswith(sub_pref)}
                if not sub_trans:
                    continue
                matched_keys.update(sub_trans.keys())
                patched = _inject_any(e.data, e.name, sub_trans, key_prefix=sub_pref, depth=depth + 1)
                if patched != e.data:
                    updates[e.name] = patched
            # Bilinmeyen anahtar kontrolü
            for k in translations:
                if (not key_prefix or k.startswith(key_prefix)) and k not in matched_keys:
                    raise FormatError(f"PAK arşivi içinde '{k}' anahtarı bulunamadı.", key=k)
            if not updates:
                return data
            return containers.rebuild_pak(pak, updates)

    if low.endswith((".ctd", ".ftd")):
        return tables.inject_fixed_table(data, 16, translations, key_prefix=key_prefix)
    if low.endswith(".dat"):
        return tables.inject_fixed_table(data, 8, translations, key_prefix=key_prefix)
    return data


def _inner_path(path: str) -> str:
    if nested.SEPARATOR in path:
        return nested.split(path)[-1]
    return path


class P4GPlugin(FormatPluginBase):
    name = "p4g"
    label = "Persona 4 Golden (MSG1/BF/PM1/BVP/PAK/TBL)"
    candidates_only = False
    path_suffixes: tuple[str, ...] = (
        ".bmd",
        ".bf",
        ".pm1",
        ".bvp",
        ".bin",
        ".arc",
        ".pac",
        ".pack",
        ".pak",
        ".tbl",
        ".ctd",
        ".ftd",
        ".dat",
    )
    unsupported_letters = ""
    font_support = (
        "Oyunun font0.fnt (init.bin) yazı tipine eksik 6 Türkçe harfi (ı İ ş Ş ğ Ğ) "
        "dışa aktarmada kendi gliflerinden türeterek ekler; ç Ç ö Ö ü Ü â Â î Î û Û yerleşiktir."
    )
    graphics = GraphicsSupport(resim.FOLDER_NAME, resim.export_originals)

    def archive_formats(self) -> tuple[ArchiveFormat, ...]:
        return (arsiv.P4GCpkArchive(),)  # type: ignore[return-value]

    def path_language(self, path: str) -> str | None:
        top = nested.split(path)[0].rsplit("/", 1)[-1].lower()
        if top == arsiv.ENGLISH_CPK:
            return "en"
        return None

    def movable_code(self, code: ControlCode) -> bool:
        return encoding.is_movable_code(code)

    def normalize_text(self, text: str) -> str:
        return encoding.normalize_text(text)

    def detect(self, path: str, head: bytes) -> bool:
        if nested.SEPARATOR in path:
            top = nested.split(path)[0].rsplit("/", 1)[-1].lower()
            if top.endswith(".cpk") and top != arsiv.ENGLISH_CPK:
                return False
        inner = _inner_path(path)
        low = inner.lower()
        if inner in _SKIP_NON_TEXT_FILES or any(low.startswith(p) for p in _SKIP_NON_TEXT_PREFIXES):
            return False
        if msg1.is_msg1(head) or containers.is_flw0(head) or containers.is_pmd1(head):
            return True
        if low.endswith(".bvp") and len(head) >= 12:
            first_off = struct.unpack_from("<I", head, 4)[0]
            return first_off >= 12
        if low.endswith((".bin", ".arc", ".pac", ".pack", ".pak")):
            return _looks_like_pak_head(head)
        if low.endswith(("msg.tbl", "aicalc.tbl", "itemtbl.bin", ".ctd", ".ftd", ".dat")):
            return len(head) >= 16
        return False

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        path = str(context.get(SOURCE_PATH, "")) if context else ""
        inner = _inner_path(path)
        if not inner and containers.is_bvp("x.bvp", data):
            inner = "x.bvp"
        return _extract_any(data, inner)

    def inject(self, data: bytes, translations: Mapping[str, str]) -> bytes:
        if not translations:
            return data
        # Biçimi veriden tanı; BVP/TBL/CTD/FTD/DAT için başlık yapısına bak
        if msg1.is_msg1(data):
            return msg1.inject_msg1(data, translations)
        if containers.is_flw0(data):
            return containers.inject_flw0(data, translations)
        if containers.is_pmd1(data):
            return containers.inject_pmd1(data, translations)
        if containers.is_bvp("x.bvp", data):
            return containers.inject_bvp(data, translations)
        if containers.parse_pak(data) is not None:
            return _inject_any(data, "archive.pak", translations)
        if tables.is_itemtbl("itemtbl.bin", data):
            return tables.inject_itemtbl(data, translations)
        secs = tables._split_tbl_sections(data)
        if len(secs) >= 5 and msg1.is_msg1(secs[4][2]):
            return tables.inject_msg_tbl(data, translations)
        if any(containers.is_flw0(s[2]) for s in secs):
            return tables.inject_aicalc_tbl(data, translations)
        if tables._detect_fixed_table(data, 16) is not None:
            return tables.inject_fixed_table(data, 16, translations)
        if tables._detect_fixed_table(data, 8) is not None:
            return tables.inject_fixed_table(data, 8, translations)
        raise FormatError("Desteklenmeyen veya bozuk Persona 4 Golden metin dosyası.")

    def derived_files(
        self,
        read: Callable[[str], bytes],
        files: Collection[str],
        game_dir: Path | None,
    ) -> Derived:
        out = Derived()
        if arsiv.ENGLISH_CPK not in set(files):
            return out
        font_member = f"{arsiv.ENGLISH_CPK}{nested.SEPARATOR}{font.FONT_MEMBER_PATH}"
        try:
            raw_fnt = read(font_member)
        except Exception as exc:
            out.warnings.append(f"font0.fnt okunamadı: {exc}")
            return out
        patched = font.patch_font0(raw_fnt)
        out.members[font_member] = patched
        out.font_notes.append(
            "font0.fnt (init.bin): ı İ ş Ş ğ Ğ eklendi (ç Ç ö Ö ü Ü â Â î Î û Û yerleşik)"
        )
        out.merge(resim.patch_graphics(read, files, game_dir))
        return out


PLUGIN = P4GPlugin()
