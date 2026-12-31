"""Professor Layton and the New World of Steam — `DA_TextMaster.uasset` (UE5 ZenPackage) okuyucu/yazıcı.

Biçim:
- `0x0000..header_size` (`0x138`): UE5 ZenPackage başlığı (`0xD0` ofsetinde `<Q cooked_serial_size`).
- `header_size`: `00 03` (unversioned header) + `<I` kayıt sayısı (`12.647`).
- Her kayıt: `00 17` + `<Q` TextID + 10× FString (`ja_JP`, `en_US`, `en_GB`, `fr_FR`, `it_IT`,
  `de_DE`, `es_ES`, `zh_TW`, `zh_CN`, `ko_KR`).
- Son 8 bayt: `00 00 00 00` + `0x9E2A83C1` (`PACKAGE_FILE_TAG`).

Dışa aktarmada çevrilen her satır hem `en_US` hem `en_GB` sütununa yazılır; değişmeyen satırların
ham baytları aynen korunur (değişikliksiz `extract -> inject` bayt bayt aynıdır).
"""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

PACKAGE_TAG = 0x9E2A83C1
LANG_COUNT = 10
IDX_JA = 0
IDX_EN_US = 1
IDX_EN_GB = 2

_CODE_RE = re.compile(
    r"</>"
    r"|<[A-Za-z][A-Za-z0-9_]*(?:\s+[^<>]*)?/>"
    r"|<[A-Za-z][A-Za-z0-9_]*>"
    r"|\{[A-Za-z0-9_]+\}"
)


@dataclass(frozen=True)
class RawFString:
    raw: bytes
    text: str


@dataclass(frozen=True)
class TextRecord:
    text_id: int
    fields: tuple[RawFString, ...]


@dataclass(frozen=True)
class ParsedTextMaster:
    header: bytes
    header_size: int
    prefix_bytes: bytes
    records: tuple[TextRecord, ...]
    trailer: bytes


def _read_raw_fstr(data: bytes, pos: int) -> tuple[RawFString, int]:
    if pos + 4 > len(data):
        raise FormatError("DA_TextMaster FString uzunluğu okunamadı (dosya eksik).")
    (n,) = struct.unpack_from("<i", data, pos)
    start = pos
    pos += 4
    if n == 0:
        return RawFString(data[start:pos], ""), pos
    if n > 0:
        end = pos + n
        if end > len(data):
            raise FormatError("DA_TextMaster UTF-8 FString taşması.")
        raw_str = data[pos:end]
        if raw_str.endswith(b"\x00"):
            raw_str = raw_str[:-1]
        return RawFString(data[start:end], raw_str.decode("utf-8", errors="replace")), end
    cnt = -n
    end = pos + cnt * 2
    if end > len(data):
        raise FormatError("DA_TextMaster UTF-16LE FString taşması.")
    raw_str = data[pos:end]
    if raw_str.endswith(b"\x00\x00"):
        raw_str = raw_str[:-2]
    return RawFString(data[start:end], raw_str.decode("utf-16-le", errors="replace")), end


def _encode_fstr(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    if all(ord(c) < 128 for c in text):
        raw = text.encode("ascii") + b"\x00"
        return struct.pack("<i", len(raw)) + raw
    raw = text.encode("utf-16-le") + b"\x00\x00"
    return struct.pack("<i", -(len(raw) // 2)) + raw


def is_textmaster_head(path: str, head: bytes) -> bool:
    if not path.lower().endswith("da_textmaster.uasset"):
        return False
    if len(head) < 16:
        return False
    hdr_sz = struct.unpack_from("<I", head, 4)[0]
    return 0x100 <= hdr_sz <= 0x400


def parse_textmaster(data: bytes) -> ParsedTextMaster:
    if len(data) < 0x148:
        raise FormatError("DA_TextMaster.uasset çok kısa veya geçersiz.")
    hdr_sz = int(struct.unpack_from("<I", data, 4)[0])
    if hdr_sz < 0x100 or hdr_sz + 14 > len(data):
        raise FormatError("DA_TextMaster.uasset başlık boyutu geçersiz.")
    if struct.unpack_from("<I", data, len(data) - 4)[0] != PACKAGE_TAG:
        raise FormatError("DA_TextMaster.uasset son imzası (PACKAGE_FILE_TAG) uyuşmuyor.")

    pos = hdr_sz
    prefix = data[pos : pos + 2]
    pos += 2
    (count,) = struct.unpack_from("<I", data, pos)
    pos += 4

    records: list[TextRecord] = []
    for i in range(count):
        if pos + 10 > len(data):
            raise FormatError(f"DA_TextMaster kayıt #{i} okunamadı (dosya eksik).")
        rec_hdr = data[pos : pos + 2]
        if rec_hdr != b"\x00\x17":
            raise FormatError(f"DA_TextMaster kayıt #{i} beklenmeyen başlık: {rec_hdr.hex()}")
        pos += 2
        (tid,) = struct.unpack_from("<Q", data, pos)
        pos += 8
        fields: list[RawFString] = []
        for _ in range(LANG_COUNT):
            fs, pos = _read_raw_fstr(data, pos)
            fields.append(fs)
        records.append(TextRecord(text_id=int(tid), fields=tuple(fields)))

    trailer = data[pos:]
    if len(trailer) != 8 or trailer[:4] != b"\x00\x00\x00\x00":
        raise FormatError(f"DA_TextMaster beklenmeyen son ek ({len(trailer)} bayt).")

    return ParsedTextMaster(
        header=data[:hdr_sz],
        header_size=hdr_sz,
        prefix_bytes=prefix,
        records=tuple(records),
        trailer=trailer,
    )


def _code_label(raw_text: str) -> str:
    if raw_text == "</>":
        return "Stil sonu"
    if raw_text.startswith(("<img ", "<keyicon ")):
        return "Simge"
    if raw_text.startswith("<"):
        return f"Stil ({raw_text[1:-1]})"
    return f"Değişken ({raw_text})"


def tokenize_codes(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    """Metindeki kontrol etiketlerini ve değişkenleri `⟦n⟧` yer tutucularına çevirir."""
    codes: list[ControlCode] = []

    def repl(match: re.Match[str]) -> str:
        raw_s = match.group(0)
        codes.append(ControlCode(raw=raw_s.encode("utf-8"), label=_code_label(raw_s)))
        return placeholders.token(len(codes))

    tokenized = _CODE_RE.sub(repl, text)
    return tokenized, tuple(codes)


def detokenize_codes(translated: str, source: str, codes: tuple[ControlCode, ...], key: str) -> str:
    """`⟦n⟧` yer tutucularını doğrular ve orijinal kontrol kodlarını geri yazar."""
    probs = placeholders.problems(source, translated)
    if probs:
        raise FormatError(f"'{key}' satırında kontrol kodu hatası: {probs[0]}", key=key)
    out = translated
    for i, code in enumerate(codes, start=1):
        out = out.replace(placeholders.token(i), code.raw.decode("utf-8"))
    return out


def is_movable_code(code: ControlCode) -> bool:
    s = code.raw.decode("utf-8", errors="replace")
    if s.startswith("{") and s.endswith("}"):
        return True
    return s.startswith(("<img ", "<keyicon ")) and s.endswith("/>")


def paired_code_info(code: ControlCode) -> tuple[str, str] | None:
    s = code.raw.decode("utf-8", errors="replace")
    if s == "</>":
        return ("rich", "close")
    if s.startswith("<") and s.endswith(">") and not s.endswith("/>"):
        return ("rich", "open")
    return None


def extract_textmaster(data: bytes) -> list[TextEntry]:
    parsed = parse_textmaster(data)
    entries: list[TextEntry] = []
    idx = 0
    for rec in parsed.records:
        en_us = rec.fields[IDX_EN_US].text
        if not en_us:
            continue
        source, codes = tokenize_codes(en_us)
        ja = rec.fields[IDX_JA].text
        entries.append(
            TextEntry(
                key=str(rec.text_id),
                index=idx,
                source=source,
                codes=codes,
                context=ja[:80] if ja else "",
            )
        )
        idx += 1
    return entries


def inject_textmaster(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    parsed = parse_textmaster(data)

    # Bilinen anahtarları doğrula
    valid_keys = {str(rec.text_id) for rec in parsed.records if rec.fields[IDX_EN_US].text}
    for key in translations:
        if key not in valid_keys:
            raise FormatError(f"DA_TextMaster içinde bilinmeyen anahtar: {key}", key=key)

    any_changed = False
    body = bytearray()
    body.extend(parsed.prefix_bytes)
    body.extend(struct.pack("<I", len(parsed.records)))

    for rec in parsed.records:
        key = str(rec.text_id)
        body.extend(b"\x00\x17")
        body.extend(struct.pack("<Q", rec.text_id))

        new_raw_us: bytes | None = None
        new_raw_gb: bytes | None = None
        if key in translations and rec.fields[IDX_EN_US].text:
            source, codes = tokenize_codes(rec.fields[IDX_EN_US].text)
            tr = translations[key]
            if tr != source:
                restored = detokenize_codes(tr, source, codes, key)
                encoded = _encode_fstr(restored)
                new_raw_us = encoded
                new_raw_gb = encoded
                any_changed = True
            else:
                # Kaynakla aynıysa yer tutucuları yine de doğrula (zaten aynı), ham baytı koru
                pass

        for lang_i, fs in enumerate(rec.fields):
            if lang_i == IDX_EN_US and new_raw_us is not None:
                body.extend(new_raw_us)
            elif lang_i == IDX_EN_GB and new_raw_gb is not None:
                body.extend(new_raw_gb)
            else:
                body.extend(fs.raw)

    if not any_changed:
        return data

    body.extend(parsed.trailer[:4])
    cooked_size = len(body)
    hdr = bytearray(parsed.header)
    struct.pack_into("<Q", hdr, 0xD0, cooked_size)
    return bytes(hdr) + bytes(body) + parsed.trailer[4:]
