"""American Fugitive I2 Localization (`I2Languages`) ham bayt okuyucu ve yazıcı.

Oyundaki `Data/resources.assets` içindeki `I2Languages` MonoBehaviour nesnesi tip ağacı
olmadan (stripped) derlenmiştir ve `TermData` alan sırası şöyledir:
    Term (str), TermType (i32), Description (str), Languages (str[]), Flags (byte[]), Languages_Touch (str[])

`mLanguages` dizisinde ise dil kodu boş olan sütunlar (ör. `[0] Description`, `[11] 简体中文`)
bulunabilir. Bu modül yapıyı baştan sona doğrulayarak çözer ve geri yazmada değişmeyen
terimleri bayt düzeyinde korur.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, replace

#: MonoBehaviour ortak başlığı: m_GameObject (12), m_Enabled (4), m_Script (12).
_BASE_FIELDS = 28
_SEARCH_WINDOW = 0x400
_LANGUAGES_WINDOW = 0x100
_MAX_LANGUAGES = 100
_MAX_TERMS = 1_000_000
_CODE_RE = re.compile(r"[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,4})?")
_NAME_RE = re.compile(r"[^\x00-\x1f]+")

#: eTermType.Text — yalnızca metin terimleri çevrilir.
TERM_TEXT = 0


class _Bad(Exception):
    """Ham veri beklenen I2 yapısına uymuyor."""


def _align(n: int) -> int:
    return (n + 3) & ~3


class _Reader:
    def __init__(self, data: bytes, pos: int) -> None:
        self.data = data
        self.pos = pos

    def i32(self) -> int:
        if self.pos + 4 > len(self.data):
            raise _Bad
        (v,) = struct.unpack_from("<i", self.data, self.pos)
        self.pos += 4
        return int(v)

    def raw(self) -> bytes:
        n = self.i32()
        if n < 0 or self.pos + n > len(self.data):
            raise _Bad
        v = self.data[self.pos : self.pos + n]
        self.pos = _align(self.pos + n)
        return v

    def string(self) -> str:
        try:
            return self.raw().decode("utf-8")
        except UnicodeDecodeError:
            raise _Bad from None

    def strings(self) -> list[str]:
        n = self.i32()
        if not 0 <= n <= _MAX_LANGUAGES:
            raise _Bad
        return [self.string() for _ in range(n)]


def _w_raw(v: bytes) -> bytes:
    return struct.pack("<i", len(v)) + v + b"\0" * (_align(len(v)) - len(v))


def _w_string(v: str) -> bytes:
    return _w_raw(v.encode("utf-8"))


def _w_strings(v: tuple[str, ...]) -> bytes:
    return struct.pack("<i", len(v)) + b"".join(_w_string(s) for s in v)


@dataclass(frozen=True)
class Term:
    name: str
    term_type: int
    description: str
    languages: tuple[str, ...]
    flags: bytes
    touch: tuple[str, ...]
    raw: bytes


@dataclass(frozen=True)
class Language:
    name: str
    code: str


@dataclass(frozen=True)
class Source:
    prefix: bytes
    terms: tuple[Term, ...]
    suffix: bytes
    languages: tuple[Language, ...]


def _read_term(r: _Reader) -> Term:
    start = r.pos
    name = r.string()
    if not _NAME_RE.fullmatch(name):
        raise _Bad
    term_type = r.i32()
    description = r.string()
    languages = r.strings()
    flags = r.raw()
    touch = r.strings()
    return Term(name, term_type, description, tuple(languages), flags, tuple(touch), r.data[start : r.pos])


def _write_term(t: Term) -> bytes:
    return (
        _w_string(t.name)
        + struct.pack("<i", t.term_type)
        + _w_string(t.description)
        + _w_strings(t.languages)
        + _w_raw(t.flags)
        + _w_strings(t.touch)
    )


def _read_languages(data: bytes, pos: int, count: int) -> tuple[Language, ...]:
    r = _Reader(data, pos)
    if r.i32() != count:
        raise _Bad
    out: list[Language] = []
    valid_codes = 0
    for _ in range(count):
        name = r.string()
        code = r.string()
        if r.pos + 1 > len(data) or not _NAME_RE.fullmatch(name):
            raise _Bad
        if code:
            if not _CODE_RE.fullmatch(code):
                raise _Bad
            valid_codes += 1
        r.pos = _align(r.pos + 1)  # Flags (u8 + 4 bayta hizalama)
        out.append(Language(name, code))
    if valid_codes == 0:
        raise _Bad
    return tuple(out)


def _try_parse(data: bytes, pos: int) -> Source:
    r = _Reader(data, pos)
    count = r.i32()
    if not 0 < count <= _MAX_TERMS:
        raise _Bad
    first = _read_term(r)
    width = len(first.languages)
    if not 0 < width <= _MAX_LANGUAGES:
        raise _Bad
    terms = [first]
    for _ in range(count - 1):
        term = _read_term(r)
        if len(term.languages) != width:
            raise _Bad
        terms.append(term)
    end = r.pos
    for gap in range(0, min(_LANGUAGES_WINDOW, len(data) - end - 4) + 1, 4):
        try:
            languages = _read_languages(data, end + gap, width)
        except _Bad:
            continue
        return Source(data[:pos], tuple(terms), data[end:], languages)
    raise _Bad


def parse_source(data: bytes) -> Source | None:
    """MonoBehaviour ham verisi bir American Fugitive I2 kaynağıysa çözer; değilse None."""
    try:
        r = _Reader(data, _BASE_FIELDS)
        r.raw()  # m_Name
        start = r.pos
    except _Bad:
        return None
    stop = min(start + _SEARCH_WINDOW, len(data) - 4)
    for pos in range(start, stop + 1, 4):
        count, name_len = struct.unpack_from("<ii", data, pos) if pos + 8 <= len(data) else (0, 0)
        if not (0 < count <= _MAX_TERMS and 0 < name_len <= 1024):
            continue
        try:
            return _try_parse(data, pos)
        except _Bad:
            continue
    return None


def serialize(source: Source) -> bytes:
    """Kaynağı ham bayta geri yazar; değişmeyen terimler özgün baytlarıyla korunur."""
    out = bytearray(source.prefix)
    out += struct.pack("<i", len(source.terms))
    for t in source.terms:
        out += t.raw if t.raw else _write_term(t)
    out += source.suffix
    return bytes(out)


def with_text(term: Term, column: int, text: str) -> Term:
    """Belirtilen dil sütununun metnini günceller."""
    langs = list(term.languages)
    langs[column] = text
    return replace(term, languages=tuple(langs), raw=b"")


def language_codes(source: Source) -> tuple[str, ...]:
    """Boş olmayan dil kodlarını sırayla ve yinelemesiz döndürür."""
    seen: set[str] = set()
    codes: list[str] = []
    for lang in source.languages:
        code = lang.code.strip()
        if code and code.lower() not in seen:
            seen.add(code.lower())
            codes.append(code)
    return tuple(codes)


def column_for(source: Source, lang: str | None) -> int | None:
    """İstenen dil koduna (varsayılan `en`) karşılık gelen sütun dizinini döndürür."""
    target = (lang or "en").strip().lower()
    for i, item in enumerate(source.languages):
        if item.code.lower() == target:
            return i
    prefix = target.split("-", 1)[0].split("_", 1)[0]
    for i, item in enumerate(source.languages):
        code = item.code.lower()
        if code and (code == prefix or code.startswith((prefix + "-", prefix + "_"))):
            return i
    return None


def description_column(source: Source) -> int | None:
    """Dil kodu boş ve adı `Description` olan not sütunu varsa dizinini döndürür."""
    for i, item in enumerate(source.languages):
        if not item.code and item.name.strip().lower() == "description":
            return i
    return None
