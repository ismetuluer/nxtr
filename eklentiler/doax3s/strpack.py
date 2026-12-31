"""Koei Tecmo STRPACK (UTF-32LE) metin tablosu okuyucu ve bayt-bayt round-trip yazıcı."""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

MAGIC = b"STRPACK\x00"

# Kontrol kodu kalıpları:
#   ^00~ICON~             (tuş / simge ikonu — serbest yer değiştirebilir)
#   ^01~COLOR~            (renk açılışı veya ^01~DEFAULT~ kapanışı)
#   ^02~R G B A~          (RGBA renk açılışı)
#   %d, %02d, %3d, %s...  (konumsal C biçim belirteçleri — katı)
_CODE_RE = re.compile(
    r"(?P<caret>\^[0-9A-Za-z_]+(?:~[^~]*~)?)|(?P<pct>%[0-9.\-+]*[sdifuxX])"
)


def _align16(n: int) -> int:
    return (n + 15) & ~15


def detect_strpack(path: str, head: bytes) -> bool:
    if len(head) < 16 or head[:8] != MAGIC:
        return False
    return path.lower().endswith(".bin")


def _describe_code(code_str: str) -> str:
    if code_str.startswith("^00~"):
        return f"Simge ({code_str[4:-1]})"
    if code_str == "^01~DEFAULT~":
        return "Renk sonu"
    if code_str.startswith("^01~"):
        return f"Renk ({code_str[4:-1]})"
    if code_str.startswith("^02~"):
        return "Renk (RGBA)"
    if code_str.startswith("^"):
        return f"Biçim ({code_str})"
    return f"Değişken ({code_str})"


def is_movable_code(code: ControlCode) -> bool:
    """^00~...~ simge kodları serbesttir; renk ve konumsal % kodları katıdır."""
    raw = code.raw.decode("utf-8", errors="ignore")
    return raw.startswith("^00~")


def paired_code_info(code: ControlCode) -> tuple[str, str] | None:
    """^01~RENK~ / ^02~RGBA~ ile ^01~DEFAULT~ renk çiftlerini bildirir."""
    raw = code.raw.decode("utf-8", errors="ignore")
    if raw == "^01~DEFAULT~":
        return ("color", "close")
    if raw.startswith(("^01~", "^02~")) and raw.endswith("~"):
        return ("color", "open")
    return None


def _tokenize(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    codes: list[ControlCode] = []

    def repl(match: re.Match[str]) -> str:
        s = match.group(0)
        codes.append(ControlCode(raw=s.encode("utf-8"), label=_describe_code(s)))
        return placeholders.token(len(codes))

    out = _CODE_RE.sub(repl, text)
    return out, tuple(codes)


def _detokenize(text: str, codes: tuple[ControlCode, ...]) -> str:
    def repl(match: re.Match[str]) -> str:
        idx = int(match.group(1)) - 1
        return codes[idx].raw.decode("utf-8")

    return re.sub(r"⟦(\d+)⟧", repl, text)


def _parse_raw(data: bytes) -> tuple[bytes, int, list[tuple[int, int, bytes]]]:
    """Başlığı (0x60) ve ham girdi listesini [(offset, length, raw_bytes), ...] döndürür."""
    if len(data) < 0x60 or data[:8] != MAGIC:
        raise FormatError("Geçerli bir STRPACK dosyası değil.")
    _ver, hdr_sz, _total_sz, cnt1, _cnt2, _zero, offs_off, lens_off = struct.unpack_from("<8I", data, 8)
    if hdr_sz < 0x30 or offs_off + cnt1 * 4 > len(data) or lens_off + cnt1 * 4 > len(data):
        raise FormatError("STRPACK başlık ofsetleri dosya sınırını aşıyor.")
    offs = struct.unpack_from(f"<{cnt1}I", data, offs_off)
    lens = struct.unpack_from(f"<{cnt1}I", data, lens_off)
    items: list[tuple[int, int, bytes]] = []
    for o, length in zip(offs, lens, strict=True):
        if o + length > len(data):
            raise FormatError(f"STRPACK dizgi aralığı geçersiz (ofset=0x{o:x}, uzunluk={length}).")
        items.append((o, length, data[o : o + length]))
    return data[:offs_off], cnt1, items


def extract_strpack(data: bytes) -> list[TextEntry]:
    _hdr, _cnt, items = _parse_raw(data)
    entries: list[TextEntry] = []
    for i, (_o, length, raw) in enumerate(items):
        if length <= 2 and raw == b"\x00" * length:
            continue
        if length % 4 != 0:
            raise FormatError(f"STRPACK satır {i} UTF-32LE hizalı değil (uzunluk={length}).")
        text = raw.decode("utf-32-le")
        if text.endswith("\x00"):
            text = text[:-1]
        if not text:
            continue
        source, codes = _tokenize(text)
        entries.append(
            TextEntry(
                key=f"{i:04d}",
                index=i,
                source=source,
                codes=codes,
            )
        )
    return entries


def inject_strpack(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    hdr_prefix, cnt, items = _parse_raw(data)
    entries = {e.key: e for e in extract_strpack(data)}

    unknown = [k for k in translations if k not in entries]
    if unknown:
        raise FormatError(f"Bilinmeyen STRPACK anahtarı: {unknown[0]}", key=unknown[0])

    # Değişiklik olup olmadığını kontrol et; yoksa bayt-bayt aynısını döndür
    changed = False
    new_raws: list[bytes] = []
    for i, (_o, _length, raw) in enumerate(items):
        key = f"{i:04d}"
        if key in translations:
            entry = entries[key]
            new_src = translations[key]
            probs = placeholders.problems(entry.source, new_src)
            if probs:
                raise FormatError(
                    f"'{key}' satırında kontrol kodu hatası: {probs[0]}",
                    key=key,
                )
            restored = _detokenize(new_src, entry.codes)
            enc = (restored + "\x00").encode("utf-32-le")
            if enc != raw:
                changed = True
            new_raws.append(enc)
        else:
            new_raws.append(raw)

    if not changed:
        return data

    offs_off = len(hdr_prefix)
    lens_off = offs_off + _align16(cnt * 4)
    data_start = lens_off + _align16(cnt * 4)

    offsets: list[int] = []
    lengths: list[int] = []
    body = bytearray()
    cur = data_start
    for raw in new_raws:
        offsets.append(cur)
        lengths.append(len(raw))
        padded_len = _align16(len(raw)) if raw else 16
        body.extend(raw)
        body.extend(b"\x00" * (padded_len - len(raw)))
        cur += padded_len

    hdr = bytearray(hdr_prefix)
    struct.pack_into("<I", hdr, 0x10, cur)  # total_file_size
    struct.pack_into("<II", hdr, 0x20, offs_off, lens_off)

    off_tbl = bytearray(_align16(cnt * 4))
    for i, o in enumerate(offsets):
        struct.pack_into("<I", off_tbl, i * 4, o)
    len_tbl = bytearray(_align16(cnt * 4))
    for i, length in enumerate(lengths):
        struct.pack_into("<I", len_tbl, i * 4, length)

    return bytes(hdr) + bytes(off_tbl) + bytes(len_tbl) + bytes(body)
