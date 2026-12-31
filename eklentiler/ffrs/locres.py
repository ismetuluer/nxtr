"""Unreal Engine `.locres` (sürüm 0–3) okuma, kontrol kodu ayrıştırma ve bayt korumalı geri yazma.

Ana çekirdek modüllerinden yalnızca izinli olanlar (`base`, `placeholders`, `markup`) kullanılır.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping
from dataclasses import dataclass, field

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import markup, placeholders

LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")

_TAG_RE = re.compile(r"</?[A-Za-z0-9_.\-]*(?:\s[^<>\n]{0,200})?/?>")
_MOVABLE_BRACE = re.compile(r"\{[A-Za-z0-9_]")
_IMG = re.compile(r"<img[\s/]", re.IGNORECASE)
_PLURAL_VALUE = r"[^\s,()=\"'{}<>|`\\]+"
_PLURAL = re.compile(rf"(\{{[A-Za-z0-9_]+\}})\|plural\(([A-Za-z]+={_PLURAL_VALUE}(?:,[A-Za-z]+={_PLURAL_VALUE})*)\)")
_PLURAL_HEAD = re.compile(r"\{[A-Za-z0-9_]+\}\|plural\([A-Za-z]+=")
_PLURAL_SEPARATOR = re.compile(r",[A-Za-z]+=")
_MODIFIER = re.compile(r"\{[A-Za-z0-9_]+\}\|[A-Za-z]+\(")
_RICH_OPEN = re.compile(r"<[A-Za-z0-9_.\-]+(?:\s[^<>\n]*)?>")


def _tag_label(tag: str) -> str:
    if tag.startswith("{"):
        return f"Değişken {tag}" if len(tag) <= 40 else "Değişken / biçim ifadesi"
    if tag == "</>":
        return "Biçim sonu"
    m = re.match(r"<(/?)([A-Za-z0-9_.\-]*)", tag)
    name = m.group(2) if m else ""
    if name.lower() == "img":
        return "Simge (img)"
    return f"Biçim etiketi <{name}>" if name else "Biçim etiketi"


class _Reader:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise FormatError(".locres dosyası bozuk: veri beklenenden önce bitti.")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def u8(self) -> int:
        return self.take(1)[0]

    def u32(self) -> int:
        return int(struct.unpack("<I", self.take(4))[0])

    def i32(self) -> int:
        return int(struct.unpack("<i", self.take(4))[0])

    def i64(self) -> int:
        return int(struct.unpack("<q", self.take(8))[0])

    def fstring(self) -> tuple[str, bytes]:
        start = self.pos
        length = self.i32()
        if length == 0:
            return "", self.data[start : self.pos]
        if length > 0:
            raw = self.take(length)
            if raw[-1:] != b"\0":
                raise FormatError(".locres dosyası bozuk: metin sonlandırıcısı yok.")
            text = raw[:-1].decode("latin-1")
        else:
            if -length > 0x1000000:
                raise FormatError(".locres dosyası bozuk: metin uzunluğu mantıksız.")
            raw = self.take(-length * 2)
            if raw[-2:] != b"\0\0":
                raise FormatError(".locres dosyası bozuk: metin sonlandırıcısı yok.")
            try:
                text = raw[:-2].decode("utf-16-le")
            except UnicodeDecodeError:
                raise FormatError(".locres dosyası bozuk: geçersiz UTF-16 metin.") from None
        return text, self.data[start : self.pos]


def encode_fstring(text: str) -> bytes:
    if not text:
        return struct.pack("<i", 0)
    if all(ord(c) < 0x80 for c in text):
        raw = text.encode("ascii") + b"\0"
        return struct.pack("<i", len(raw)) + raw
    raw = text.encode("utf-16-le") + b"\0\0"
    return struct.pack("<i", -(len(raw) // 2)) + raw


@dataclass
class _KeyRecord:
    key_hash: int | None
    key_name: str
    key_raw: bytes
    source_hash: int
    string_index: int
    inline_text: str = ""
    inline_raw: bytes = b""


@dataclass
class _Namespace:
    ns_hash: int | None
    name: str
    name_raw: bytes
    records: list[_KeyRecord] = field(default_factory=list)


@dataclass
class _ParsedLocres:
    version: int
    total_entries: int
    namespaces: list[_Namespace]
    strings: list[tuple[str, bytes]]
    ref_counts: list[int]


def _parse_locres(data: bytes) -> _ParsedLocres:
    if len(data) < 4:
        raise FormatError(".locres dosyası çok kısa.")
    r = _Reader(data)
    if data[:16] == LOCRES_MAGIC:
        r.take(16)
        version = r.u8()
        if version not in (1, 2, 3):
            raise FormatError(f"Desteklenmeyen .locres sürümü: {version}")
        string_offset = r.i64()
        if string_offset < 0 or string_offset >= len(data):
            raise FormatError(".locres metin dizisi ofseti geçersiz.")
        total_entries = r.u32() if version >= 2 else 0
        ns_count = r.u32()
        namespaces: list[_Namespace] = []
        for _ in range(ns_count):
            ns_hash = r.u32() if version >= 2 else None
            ns_name, ns_raw = r.fstring()
            key_count = r.u32()
            records: list[_KeyRecord] = []
            for _ in range(key_count):
                k_hash = r.u32() if version >= 2 else None
                k_name, k_raw = r.fstring()
                s_hash = r.u32()
                s_idx = r.i32()
                records.append(_KeyRecord(k_hash, k_name, k_raw, s_hash, s_idx))
            namespaces.append(_Namespace(ns_hash, ns_name, ns_raw, records))

        sr = _Reader(data, string_offset)
        str_count = sr.u32()
        strings: list[tuple[str, bytes]] = []
        ref_counts: list[int] = []
        for _ in range(str_count):
            text, raw = sr.fstring()
            strings.append((text, raw))
            if version >= 2:
                ref_counts.append(sr.i32())
        for ns in namespaces:
            for rec in ns.records:
                if not (0 <= rec.string_index < len(strings)):
                    raise FormatError(f".locres metin indeksi sınır dışı: {rec.string_index}")
        return _ParsedLocres(version, total_entries, namespaces, strings, ref_counts)

    ns_count = r.u32()
    if ns_count > 100_000:
        raise FormatError("Bu dosya geçerli bir .locres dosyası değil.")
    namespaces = []
    for _ in range(ns_count):
        ns_name, ns_raw = r.fstring()
        key_count = r.u32()
        if key_count > 1_000_000:
            raise FormatError(".locres anahtar sayısı mantıksız.")
        records = []
        for _ in range(key_count):
            k_name, k_raw = r.fstring()
            s_hash = r.u32()
            text, t_raw = r.fstring()
            records.append(_KeyRecord(None, k_name, k_raw, s_hash, -1, text, t_raw))
        namespaces.append(_Namespace(None, ns_name, ns_raw, records))
    if r.pos != len(data):
        raise FormatError(".locres dosyası bozuk: beklenmeyen artan veri.")
    return _ParsedLocres(0, 0, namespaces, [], [])


def _extract_codes(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    out: list[str] = []
    codes: list[ControlCode] = []
    pos = 0
    n = len(text)
    while pos < n:
        ch = text[pos]
        if ch == "{":
            m_pl = _PLURAL.match(text, pos)
            if m_pl:
                var_part = m_pl.group(1)
                opts = m_pl.group(2).split(",")
                for idx, item in enumerate(opts):
                    k, v = item.split("=", 1)
                    if idx == 0:
                        raw = f"{var_part}|plural({k}="
                        codes.append(ControlCode(raw.encode("utf-8"), f"Çoğul başı {var_part}"))
                        out.append(placeholders.token(len(codes)))
                    else:
                        raw = f",{k}="
                        codes.append(ControlCode(raw.encode("utf-8"), f"Çoğul seçeneği {k}"))
                        out.append(placeholders.token(len(codes)))
                    out.append(v)
                codes.append(ControlCode(b")", "Çoğul sonu"))
                out.append(placeholders.token(len(codes)))
                pos = m_pl.end()
                continue
            m_mod = _MODIFIER.match(text, pos)
            if m_mod:
                tok = m_mod.group(0)
                codes.append(ControlCode(tok.encode("utf-8"), f"Değişken ve biçim eki {tok}"))
                out.append(placeholders.token(len(codes)))
                pos = m_mod.end()
                continue
            depth = 0
            end = pos
            while end < n:
                if text[end] == "{":
                    depth += 1
                elif text[end] == "}":
                    depth -= 1
                    if depth == 0:
                        end += 1
                        break
                end += 1
            if depth == 0 and end > pos + 2:
                tok = text[pos:end]
                codes.append(ControlCode(tok.encode("utf-8"), _tag_label(tok)))
                out.append(placeholders.token(len(codes)))
                pos = end
                continue
        if ch == "<":
            m_tag = _TAG_RE.match(text, pos)
            if m_tag:
                tok = m_tag.group(0)
                codes.append(ControlCode(tok.encode("utf-8"), _tag_label(tok)))
                out.append(placeholders.token(len(codes)))
                pos = m_tag.end()
                continue
        out.append(ch)
        pos += 1
    return "".join(out), tuple(codes)


def _restore_codes(source: str, translated: str, codes: tuple[ControlCode, ...], key: str) -> str:
    probs = placeholders.problems(source, translated)
    if probs:
        raise FormatError(f"'{key}' çevirisinde kontrol kodu hatası: {probs[0]}", key=key)
    if not codes:
        return translated

    def _repl(m: re.Match[str]) -> str:
        idx = int(m.group(1)) - 1
        return codes[idx].raw.decode("utf-8")

    restored = re.sub(r"⟦(\d+)⟧", _repl, translated)
    # Yalın çoğul biçimi bozulduysa reddet
    if any(_PLURAL_HEAD.fullmatch(c.raw.decode("utf-8")) for c in codes):
        check_src, check_codes = _extract_codes(restored)
        if len(check_codes) != len(codes) or [c.raw for c in check_codes] != [c.raw for c in codes]:
            raise FormatError(f"'{key}' çevirisindeki çoğul seçeneği geçersiz karakter içeriyor.", key=key)
        _ = check_src
    return restored


def _entry_key(ns: str, key: str, seen: dict[str, int]) -> str:
    base = f"{ns}/{key}" if ns else key
    count = seen.get(base, 0)
    seen[base] = count + 1
    return base if count == 0 else f"{base}#{count}"


def movable_code(code: ControlCode) -> bool:
    raw = code.raw.decode("utf-8", errors="ignore")
    if _IMG.match(raw):
        return True
    if _PLURAL_HEAD.fullmatch(raw) or _MODIFIER.fullmatch(raw) or _PLURAL_SEPARATOR.fullmatch(raw) or raw == ")":
        return False
    return bool(_MOVABLE_BRACE.match(raw))


def paired_code(code: ControlCode) -> tuple[str, str] | None:
    raw = code.raw.decode("utf-8", errors="ignore")
    if _PLURAL_HEAD.fullmatch(raw):
        return ("plural", "open")
    if _PLURAL_SEPARATOR.fullmatch(raw):
        return ("plural", "separator")
    if raw == ")":
        return ("plural", "close")
    if raw == "</>":
        return ("rich", "close")
    if _IMG.match(raw):
        return None
    if _RICH_OPEN.fullmatch(raw) and not raw.endswith("/>"):
        return ("rich", "open")
    return markup.tag_pair(code.raw)


def extract_locres(data: bytes) -> list[TextEntry]:
    parsed = _parse_locres(data)
    entries: list[TextEntry] = []
    seen: dict[str, int] = {}
    idx = 0
    for ns in parsed.namespaces:
        for rec in ns.records:
            raw_text = rec.inline_text if parsed.version == 0 else parsed.strings[rec.string_index][0]
            key = _entry_key(ns.name, rec.key_name, seen)
            src, codes = _extract_codes(raw_text)
            entries.append(TextEntry(key=key, index=idx, source=src, codes=codes, context=key))
            idx += 1
    return entries


def inject_locres(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    parsed = _parse_locres(data)
    seen: dict[str, int] = {}
    key_map: dict[str, tuple[_KeyRecord, str, tuple[ControlCode, ...]]] = {}
    for ns in parsed.namespaces:
        for rec in ns.records:
            raw_text = rec.inline_text if parsed.version == 0 else parsed.strings[rec.string_index][0]
            key = _entry_key(ns.name, rec.key_name, seen)
            src, codes = _extract_codes(raw_text)
            key_map[key] = (rec, src, codes)

    unknown = [k for k in translations if k not in key_map]
    if unknown:
        raise FormatError(f"Bilinmeyen .locres anahtarı: {unknown[0]}", key=unknown[0])

    changed_records: dict[int, str] = {}
    for key, new_text in translations.items():
        rec, src, codes = key_map[key]
        restored = _restore_codes(src, new_text, codes, key)
        orig_text = rec.inline_text if parsed.version == 0 else parsed.strings[rec.string_index][0]
        if restored != orig_text:
            changed_records[id(rec)] = restored

    if not changed_records:
        return data

    if parsed.version == 0:
        out = bytearray()
        out.extend(struct.pack("<I", len(parsed.namespaces)))
        for ns in parsed.namespaces:
            out.extend(ns.name_raw)
            out.extend(struct.pack("<I", len(ns.records)))
            for rec in ns.records:
                out.extend(rec.key_raw)
                out.extend(struct.pack("<I", rec.source_hash))
                if id(rec) in changed_records:
                    out.extend(encode_fstring(changed_records[id(rec)]))
                else:
                    out.extend(rec.inline_raw)
        return bytes(out)

    strings_raw = [raw for _, raw in parsed.strings]
    ref_counts = list(parsed.ref_counts) if parsed.version >= 2 else []
    new_indices: dict[int, int] = {}
    for ns in parsed.namespaces:
        for rec in ns.records:
            if id(rec) in changed_records:
                old_idx = rec.string_index
                if parsed.version >= 2:
                    ref_counts[old_idx] = max(0, ref_counts[old_idx] - 1)
                new_idx = len(strings_raw)
                strings_raw.append(encode_fstring(changed_records[id(rec)]))
                if parsed.version >= 2:
                    ref_counts.append(1)
                new_indices[id(rec)] = new_idx

    body = bytearray()
    if parsed.version >= 2:
        body.extend(struct.pack("<I", parsed.total_entries))
    body.extend(struct.pack("<I", len(parsed.namespaces)))
    for ns in parsed.namespaces:
        if parsed.version >= 2:
            assert ns.ns_hash is not None
            body.extend(struct.pack("<I", ns.ns_hash))
        body.extend(ns.name_raw)
        body.extend(struct.pack("<I", len(ns.records)))
        for rec in ns.records:
            if parsed.version >= 2:
                assert rec.key_hash is not None
                body.extend(struct.pack("<I", rec.key_hash))
            body.extend(rec.key_raw)
            body.extend(struct.pack("<I", rec.source_hash))
            s_idx = new_indices.get(id(rec), rec.string_index)
            body.extend(struct.pack("<i", s_idx))

    header_len = 16 + 1 + 8
    string_offset = header_len + len(body)
    out = bytearray()
    out.extend(LOCRES_MAGIC)
    out.append(parsed.version)
    out.extend(struct.pack("<q", string_offset))
    out.extend(body)
    out.extend(struct.pack("<I", len(strings_raw)))
    for i, raw in enumerate(strings_raw):
        out.extend(raw)
        if parsed.version >= 2:
            out.extend(struct.pack("<i", ref_counts[i]))
    return bytes(out)
