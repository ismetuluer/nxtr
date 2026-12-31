"""American Fugitive biçim eklentisi (Unity I2 Localization — Data/resources.assets).

Oyundaki tüm yerelleştirme metinleri `Data/resources.assets` içindeki `I2Languages`
MonoBehaviour nesnesinde tutulur. Yerleşik Unity I2 okuyucusundan farklı olarak bu oyunda
`TermData` içinde `Flags` alanı `Languages_Touch`'tan önce gelir ve `mLanguages` listesinde
dil kodu boş sütunlar (`Description`, `简体中文`) bulunur.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping
from typing import Any

import UnityPy

from nxceviri.core.formats.base import SOURCE_LANGUAGE, Context, ControlCode, FormatError, TextEntry
from nxceviri.core.plugins import FormatPluginBase
from nxceviri.core.translate import markup, placeholders

from . import i2

#: UnityFS / Web / Raw paket imzaları (resources.assets düz SerializedFile'dır).
_BUNDLE_MAGICS = (b"UnityFS\0", b"UnityWeb\0", b"UnityRaw\0")

#: TextMeshPro / Unity zengin metin etiketleri (`<b>`, `<color=…>`, `<#RRGGBB>`, `<br>`, `<sprite=…>`).
_TAG_RE = re.compile(r"<(?:/?[A-Za-z][A-Za-z0-9_.\-]*(?:[\s=][^<>]*)?|#[0-9A-Fa-f]{6,8})>")
_HEX_COLOR_RE = re.compile(r"<#[0-9A-Fa-f]{6,8}>\Z")
_SINGLE_TAGS = frozenset({"br", "sprite"})


def _code_label(raw: str) -> str:
    low = raw.lower()
    if low == "<br>":
        return "Satır sonu"
    if low.startswith("<sprite"):
        return "Simge"
    if low.startswith(("<color", "<#", "</color")):
        return "Renk"
    if low.startswith(
        ("<b", "</b", "<i", "</i", "<u", "</u", "<size", "</size", "<align", "</align", "<indent", "<smallcaps")
    ):
        return "Biçim"
    if raw.startswith("{") and raw.endswith("}"):
        return "Değişken"
    return "Etiket"


def _load_i2(data: bytes) -> tuple[Any, Any, i2.Source]:
    """Unity SerializedFile içindeki I2Languages MonoBehaviour nesnesini ve çözülmüş kaynağını döndürür."""
    try:
        env = UnityPy.load(data)
    except Exception as exc:
        raise FormatError("Unity assets dosyası açılamadı.", str(exc)) from exc
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except (ValueError, OSError, struct.error, AttributeError):
            continue
        if len(raw) < 64:
            continue
        source = i2.parse_source(raw)
        if source is not None:
            return env, obj, source
    raise FormatError(
        "Dosyada American Fugitive I2Languages metin tablosu bulunamadı.",
        "Beklenen I2 Localization MonoBehaviour nesnesi yok veya yapısı farklı.",
    )


def _assign_keys(source: i2.Source) -> list[str]:
    """Her terime dosya içinde benzersiz ve kalıcı anahtar üretir."""
    counts: dict[str, int] = {}
    for term in source.terms:
        counts[term.name] = counts.get(term.name, 0) + 1
    seen: dict[str, int] = {}
    keys: list[str] = []
    for term in source.terms:
        if counts[term.name] == 1:
            keys.append(term.name)
        else:
            idx = seen.get(term.name, 0) + 1
            seen[term.name] = idx
            keys.append(f"{term.name}#{idx}")
    return keys


def _extract_from_source(source: i2.Source, lang: str | None) -> tuple[int, list[tuple[int, TextEntry, str]]]:
    col = i2.column_for(source, lang)
    if col is None:
        return -1, []
    desc_col = i2.description_column(source)
    keys = _assign_keys(source)
    rows: list[tuple[int, TextEntry, str]] = []
    for term_idx, (term, key) in enumerate(zip(source.terms, keys, strict=True)):
        if term.term_type != i2.TERM_TEXT:
            continue
        raw_text = term.languages[col]
        if not raw_text:
            continue
        display, codes = markup.tokenize(raw_text, _TAG_RE, _code_label)
        ctx = term.description
        if not ctx and desc_col is not None:
            ctx = term.languages[desc_col]
        entry = TextEntry(key=key, index=len(rows), source=display, codes=codes, context=ctx)
        rows.append((term_idx, entry, raw_text))
    return col, rows


class Eklenti(FormatPluginBase):
    name = "american_fugitive"
    label = "American Fugitive (I2 Localization)"
    candidates_only = False
    path_suffixes = (".assets",)
    unsupported_letters = ""

    def detect(self, path: str, head: bytes) -> bool:
        norm = path.replace("\\", "/").lower()
        if not norm.endswith("resources.assets"):
            return False
        if len(head) < 20 or head.startswith(_BUNDLE_MAGICS):
            return False
        (version,) = struct.unpack_from(">I", head, 8)
        return 9 <= version <= 30

    def languages(self, data: bytes) -> tuple[str, ...]:
        try:
            _env, _obj, source = _load_i2(data)
        except FormatError:
            return ()
        return i2.language_codes(source)

    def extract(self, data: bytes, context: Context | None = None) -> list[TextEntry]:
        _env, _obj, source = _load_i2(data)
        raw_lang = context.get(SOURCE_LANGUAGE) if context else None
        lang = raw_lang if isinstance(raw_lang, str) else "en"
        _col, rows = _extract_from_source(source, lang)
        return [entry for _term_idx, entry, _raw in rows]

    def inject(
        self,
        data: bytes,
        translations: Mapping[str, str],
        context: Context | None = None,
    ) -> bytes:
        if not translations:
            return data
        env, obj, source = _load_i2(data)
        raw_lang = context.get(SOURCE_LANGUAGE) if context else None
        lang = raw_lang if isinstance(raw_lang, str) else "en"
        col, rows = _extract_from_source(source, lang)
        if col < 0:
            raise FormatError(f"Hedef dil sütunu bulunamadı: {lang!r}")

        by_key = {entry.key: (term_idx, entry, raw_text) for term_idx, entry, raw_text in rows}
        unknown = [k for k in translations if k not in by_key]
        if unknown:
            raise FormatError(f"Dosyada bulunmayan anahtar için çeviri verildi: {unknown[0]!r}", key=unknown[0])

        terms = list(source.terms)
        changed = False
        for key, new_display in translations.items():
            term_idx, entry, orig_raw = by_key[key]
            issues = placeholders.problems(entry.source, new_display)
            if issues:
                raise FormatError(f"“{key}” çevirisi yazılamadı: {issues[0]}", key=key)
            rendered = markup.detokenize(new_display, entry.codes)
            if rendered != orig_raw:
                terms[term_idx] = i2.with_text(terms[term_idx], col, rendered)
                changed = True

        if not changed:
            return data

        updated = i2.Source(source.prefix, tuple(terms), source.suffix, source.languages)
        obj.set_raw_data(i2.serialize(updated))
        return bytes(env.file.save())

    def movable_code(self, code: ControlCode) -> bool:
        raw = code.raw
        if raw.startswith(b"{") and raw.endswith(b"}"):
            return True
        return raw.lower().startswith(b"<sprite")

    def paired_code(self, code: ControlCode) -> tuple[str, str] | None:
        text = code.raw.decode("utf-8", errors="replace")
        if _HEX_COLOR_RE.match(text):
            return ("color", "open")
        return markup.tag_pair(code.raw, single=_SINGLE_TAGS)


PLUGIN = Eklenti()
