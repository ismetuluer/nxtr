"""Skyrim metin biçimleri: ikili `.strings` / `.dlstrings` / `.ilstrings` ve `Translate_*.txt`.

Kontrol kodları (`<font ...>`, `<b>`, `<Alias=...>`, `<Global=...>`, `<mag>`, `<dur>`, `<50>`,
`<br>`, `[pagebreak]`, `%s`, `%d`...) `⟦n⟧` yer tutucularına çevrilir; `movable_code` ve
`paired_code` kancalarıyla güvenli yeniden sıralama desteklenir.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import markup, placeholders

BOM_UTF32_LE = b"\xff\xfe\x00\x00"
BOM_UTF16_LE = b"\xff\xfe"

_LANG_MAP: dict[str, str] = {
    "english": "en",
    "french": "fr",
    "german": "de",
    "italian": "it",
    "spanish": "es",
    "polish": "pl",
    "russian": "ru",
    "japanese": "ja",
    "chinese": "zh",
    "traditional": "zh-hant",
}

_STRING_LANG_RE = re.compile(r"_([a-z]+)\.(?:strings|dlstrings|ilstrings)$", re.IGNORECASE)
_TRANSLATE_LANG_RE = re.compile(r"(?:^|[/>\\])translate_([a-z]+)\.txt$", re.IGNORECASE)

# Skyrim kontrol kodları: XML/HTML ve oyun değişken etiketleri, [pagebreak], printf (%s, %d, %.1f)
_TAG_RE = re.compile(
    r"</?(?:font|p|b|i|u|div|br|img|a)\b[^<>\r\n]*>"
    r"|<[A-Za-z][A-Za-z0-9_.-]*(?:=[^<>\r\n]*)?>"
    r"|<\d+(?:\.\d+)?>"
    r"|\[pagebreak\]"
    r"|%(?:\d+\$)?[-+0# ]*(?:\d+)?(?:\.\d+)?[sdifuxX]",
    re.IGNORECASE,
)

# Çift oluşturmayan tekil XML etiketleri
_SINGLE_TAGS = frozenset({"br", "img"})
_PAIRED_TAGS = frozenset({"font", "p", "b", "i", "u", "div", "a"})

# Adlandırılmış/sayısal değişkenler yer değiştirebilir (serbest kod)
_MOVABLE_RE = re.compile(r"^<(?:[A-Za-z][A-Za-z0-9_.-]*(?:=[^<>]*)?|\d+(?:\.\d+)?)>$")


def path_language(path: str) -> str | None:
    """Dosya yolundan Skyrim dil kodunu çıkarır; tanınmazsa None."""
    norm = path.replace("\\", "/")
    m = _STRING_LANG_RE.search(norm)
    if m:
        return _LANG_MAP.get(m.group(1).lower())
    m = _TRANSLATE_LANG_RE.search(norm)
    if m:
        return _LANG_MAP.get(m.group(1).lower())
    return None


def _code_label(raw_text: str) -> str:
    low = raw_text.lower()
    if low == "[pagebreak]":
        return "Sayfa sonu"
    if low.startswith("<br"):
        return "Satır sonu"
    if low.startswith("<img"):
        return "Resim"
    if low.startswith("<font") or low == "</font>":
        return "Yazı tipi"
    if low in ("<b>", "</b>", "<i>", "</i>", "<u>", "</u>"):
        return "Biçim"
    if low.startswith(("<p", "</p", "<div", "</div")):
        return "Paragraf"
    if low.startswith("<alias"):
        return "Karakter/Yer adı"
    if low.startswith("<global"):
        return "Değer"
    if low.startswith("%"):
        return "Değişken"
    return "Etiket"


def tokenize_text(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    """Skyrim metnindeki kontrol kodlarını `⟦n⟧` yer tutucularına çevirir."""
    if "<" not in text and "[" not in text and "%" not in text:
        return text, ()
    return markup.tokenize(text, _TAG_RE, _code_label)


def detokenize_text(source: str, translation: str, codes: tuple[ControlCode, ...], key: str) -> str:
    """Yer tutucuları doğrulayıp ham etiketleri geri yazar."""
    issues = placeholders.problems(source, translation)
    if issues:
        raise FormatError(f"“{key}” çevirisinde kontrol kodu hatası: {issues[0]}", key=key)
    if not codes:
        return translation
    parts: list[str] = []
    for piece in placeholders.split(translation):
        if isinstance(piece, int):
            if piece < 1 or piece > len(codes):
                raise FormatError(f"“{key}” çevirisinde geçersiz yer tutucu: ⟦{piece}⟧", key=key)
            parts.append(codes[piece - 1].raw.decode("utf-8"))
        else:
            parts.append(piece)
    return "".join(parts)


def is_movable_code(code: ControlCode) -> bool:
    """Adlandırılmış oyun değişkenleri (`<Alias=...>`, `<mag>`, `<dur>`, `<50>`...) serbesttir."""
    text = code.raw.decode("utf-8", errors="replace")
    if not _MOVABLE_RE.match(text):
        return False
    # HTML/biçim etiketleri serbest değildir (çift ya da satır sonu)
    name = text[1:-1].split("=", 1)[0].split(" ", 1)[0].lower()
    return not (name in _SINGLE_TAGS or name in _PAIRED_TAGS)


def code_pair_role(code: ControlCode) -> tuple[str, str] | None:
    """`<b>...</b>`, `<font ...>...</font>`, `<p>...</p>` gibi aç/kapa çiftleri."""
    pair = markup.tag_pair(code.raw, single=_SINGLE_TAGS)
    if pair is None:
        return None
    if pair[0] not in _PAIRED_TAGS:
        return None
    return pair


# ---------------------------------------------------------------------------
# Translate_*.txt (UTF-32LE BOM / UTF-16LE BOM)
# ---------------------------------------------------------------------------


def is_translate_txt_data(data: bytes) -> bool:
    """Verinin UTF-32LE veya UTF-16LE BOM'lu Skyrim Translate_*.txt olup olmadığını denetler."""
    if data.startswith(BOM_UTF32_LE) and len(data) >= 8 and len(data) % 4 == 0:
        return data[4:8] == b"$\x00\x00\x00"
    if data.startswith(BOM_UTF16_LE) and not data.startswith(BOM_UTF32_LE) and len(data) >= 4 and len(data) % 2 == 0:
        return data[2:4] == b"$\x00"
    return False


def _decode_translate_txt(data: bytes) -> tuple[str, str, bytes]:
    if data.startswith(BOM_UTF32_LE) and len(data) % 4 == 0:
        return data[4:].decode("utf-32-le"), "utf-32-le", BOM_UTF32_LE
    if data.startswith(BOM_UTF16_LE) and len(data) % 2 == 0:
        return data[2:].decode("utf-16-le"), "utf-16-le", BOM_UTF16_LE
    raise FormatError("Translate_*.txt dosyası UTF-32LE veya UTF-16LE BOM ile başlamıyor.")


def extract_translate_txt(data: bytes) -> list[TextEntry]:
    text, _enc, _bom = _decode_translate_txt(data)
    entries: list[TextEntry] = []
    seen: dict[str, int] = {}
    for line in text.splitlines():
        if "\t" not in line:
            continue
        raw_key, val = line.split("\t", 1)
        count = seen.get(raw_key, 0) + 1
        seen[raw_key] = count
        key = raw_key if count == 1 else f"{raw_key}#{count}"
        if not val:
            continue
        src, codes = tokenize_text(val)
        entries.append(TextEntry(key=key, index=len(entries), source=src, codes=codes, context=raw_key))
    return entries


def inject_translate_txt(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    text, enc, bom = _decode_translate_txt(data)
    # Satır sonlarını birebir korumak için keepends=True
    lines = text.splitlines(keepends=True)
    seen: dict[str, int] = {}
    known_keys: set[str] = set()
    changed = False
    out_lines: list[str] = []

    for line in lines:
        if line.endswith("\r\n"):
            body, eol = line[:-2], "\r\n"
        elif line.endswith("\n"):
            body, eol = line[:-1], "\n"
        elif line.endswith("\r"):
            body, eol = line[:-1], "\r"
        else:
            body, eol = line, ""

        if "\t" not in body:
            out_lines.append(line)
            continue

        raw_key, val = body.split("\t", 1)
        count = seen.get(raw_key, 0) + 1
        seen[raw_key] = count
        key = raw_key if count == 1 else f"{raw_key}#{count}"
        if val:
            known_keys.add(key)

        if key in translations and val:
            tr = translations[key]
            if "\n" in tr or "\r" in tr:
                raise FormatError(f"“{key}” çevirisi satır sonu içeriyor; Translate_*.txt tek satırlıdır.", key=key)
            src, codes = tokenize_text(val)
            restored = detokenize_text(src, tr, codes, key)
            if restored != val:
                changed = True
            out_lines.append(f"{raw_key}\t{restored}{eol}")
        else:
            out_lines.append(line)

    unknown = [k for k in translations if k not in known_keys]
    if unknown:
        raise FormatError(f"Dosyada bulunmayan çeviri anahtarı: {unknown[0]}", key=unknown[0])

    if not changed:
        return data
    return bom + "".join(out_lines).encode(enc)


# ---------------------------------------------------------------------------
# İkili .strings / .dlstrings / .ilstrings
# ---------------------------------------------------------------------------


def _detect_length_prefixed(data: bytes, count: int, data_size: int) -> bool:
    """İkili string dosyasının uzunluk önekli (.dlstrings/.ilstrings) olup olmadığını saptar."""
    if count == 0:
        return False
    base = 8 + count * 8
    pool = memoryview(data)[base : base + data_size]
    # Tüm girdiler uzunluk önekli şemaya uyuyor mu denetle
    lp_ok = True
    sample_limit = min(count, 64)
    for i in range(sample_limit):
        _sid, off = struct.unpack_from("<II", data, 8 + i * 8)
        if off + 4 > data_size:
            lp_ok = False
            break
        slen = struct.unpack_from("<I", pool, off)[0]
        if slen == 0 or off + 4 + slen > data_size or pool[off + 4 + slen - 1] != 0:
            lp_ok = False
            break
    return lp_ok


def _validate_binary_header(data: bytes) -> tuple[int, int]:
    if len(data) < 8:
        raise FormatError("Skyrim string dosyası 8 bayttan kısa.")
    count, data_size = struct.unpack_from("<II", data, 0)
    expected = 8 + count * 8 + data_size
    if expected != len(data):
        raise FormatError(
            f"Skyrim string dosya boyutu uyuşmuyor: başlık {expected} bayt bildiriyor, dosya {len(data)} bayt."
        )
    return count, data_size


def _parse_binary_strings(
    data: bytes, length_prefixed: bool | None = None
) -> tuple[bool, list[tuple[int, int, bytes]]]:
    count, data_size = _validate_binary_header(data)
    if length_prefixed is None:
        length_prefixed = _detect_length_prefixed(data, count, data_size)
    base = 8 + count * 8
    records: list[tuple[int, int, bytes]] = []
    for i in range(count):
        sid, off = struct.unpack_from("<II", data, 8 + i * 8)
        p = base + off
        if length_prefixed:
            if off + 4 > data_size:
                raise FormatError(f"StringID {sid:08x} ofseti taşmış.")
            slen = struct.unpack_from("<I", data, p)[0]
            if slen == 0 or off + 4 + slen > data_size:
                raise FormatError(f"StringID {sid:08x} uzunluğu geçersiz ({slen}).")
            raw = data[p + 4 : p + 4 + slen]
            if raw.endswith(b"\x00"):
                raw = raw[:-1]
        else:
            if off >= data_size:
                raise FormatError(f"StringID {sid:08x} ofseti taşmış.")
            end = data.find(b"\x00", p, base + data_size)
            if end < 0:
                raise FormatError(f"StringID {sid:08x} NUL sonlandırıcısı eksik.")
            raw = data[p:end]
        records.append((sid, off, raw))
    return length_prefixed, records


def extract_binary_strings(data: bytes, *, length_prefixed: bool | None = None) -> list[TextEntry]:
    _lp, records = _parse_binary_strings(data, length_prefixed)
    entries: list[TextEntry] = []
    for sid, _off, raw in records:
        if not raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise FormatError(f"StringID {sid:08x} UTF-8 olarak çözülemedi: {exc}") from exc
        src, codes = tokenize_text(text)
        entries.append(TextEntry(key=f"{sid:08x}", index=len(entries), source=src, codes=codes))
    return entries


def inject_binary_strings(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    length_prefixed, records = _parse_binary_strings(data, None)
    known_keys = {f"{sid:08x}" for sid, _off, raw in records if raw}
    unknown = [k for k in translations if k not in known_keys]
    if unknown:
        raise FormatError(f"Dosyada bulunmayan StringID: {unknown[0]}", key=unknown[0])

    new_raws: list[tuple[int, bytes]] = []
    changed = False
    for sid, _off, raw in records:
        key = f"{sid:08x}"
        if raw and key in translations:
            orig_text = raw.decode("utf-8")
            src, codes = tokenize_text(orig_text)
            restored = detokenize_text(src, translations[key], codes, key)
            encoded = restored.encode("utf-8")
            if encoded != raw:
                changed = True
            new_raws.append((sid, encoded))
        else:
            new_raws.append((sid, raw))

    if not changed:
        return data

    directory = bytearray()
    pool = bytearray()
    for sid, raw in new_raws:
        directory += struct.pack("<II", sid, len(pool))
        with_nul = raw + b"\x00"
        if length_prefixed:
            pool += struct.pack("<I", len(with_nul)) + with_nul
        else:
            pool += with_nul
    header = struct.pack("<II", len(new_raws), len(pool))
    return bytes(header + directory + pool)
