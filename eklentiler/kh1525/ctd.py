"""KINGDOM HEARTS `@CTD` metin tablosu okuyucu ve bayt düzeyinde geri yazıcı.

Desteklenen sürümler:
- **v503 (`0x1F7`)** — Mare, SettingMenu, Theater:
  - 32 bayt başlık: `@CTD`, ver(u32=503), base_id(u32), n_lay(u16), n_msg(u16),
    o_msg(u32=0x20), o_lay(u32), o_str(u32), reserved(u32=0).
  - Mesaj tablosu (`o_msg`): `n_msg` × 8 bayt `(msg_id: u32, packed: u32)`.
    `str_off = packed & 0xFFFFF`, `layout_idx = packed >> 20`.
  - Yerleşim tablosu (`o_lay`): `n_lay` × 20 bayt (aynen korunur).
  - Dizgi havuzu (`o_str`): UTF-16LE `\\x00\\x00` sonlandırmalı dizgiler, dosya sonu 16 bayt hizalı.

Kontrol kodları:
- `[BGTRANS:...]`, `[VOICE:...]`, `[WAIT:...]`
- Özel Kullanım Alanı (PUA `U+E000..U+F8FF`) düğme simgeleri (`\ue129` vb.)
"""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

MAGIC = b"@CTD"
VER_BBS = 1
VER_UTF16 = 503

# Kontrol kodu kalıbı: bilinen köşeli etiketler + PUA düğme simgeleri
_CODE_RE = re.compile(r"\[(?:BGTRANS|VOICE|WAIT):[^\]]+\]|[\uE000-\uF8FF]")
_BBS_CTRL_RE = re.compile(rb"\{[^}]{1,24}\}")


@dataclass(frozen=True)
class CtdV1Entry:
    index: int
    msg_id: int
    str_offset: int
    flags: int
    raw_bytes: bytes


@dataclass(frozen=True)
class CtdV1:
    header_raw: bytes
    n_lay: int
    n_msg: int
    o_msg: int
    o_lay: int
    o_str: int
    mid_pad: bytes
    layouts: bytes
    entries: list[CtdV1Entry]


@dataclass(frozen=True)
class CtdV503Entry:
    index: int
    msg_id: int
    layout_idx: int
    str_offset: int
    raw_text: str


@dataclass(frozen=True)
class CtdV503:
    header_raw: bytes
    version: int
    base_id: int
    n_lay: int
    n_msg: int
    o_msg: int
    o_lay: int
    o_str: int
    reserved: int
    mid_pad: bytes  # o_msg + n_msg*8 .. o_lay
    layouts: bytes  # o_lay .. o_str
    entries: list[CtdV503Entry]


def is_ctd(head: bytes) -> bool:
    if len(head) < 8 or head[:4] != MAGIC:
        return False
    ver = struct.unpack_from("<I", head, 4)[0]
    return ver in (VER_UTF16, VER_BBS)


def _code_label(raw_str: str) -> str:
    if raw_str.startswith("[BGTRANS:"):
        return "Arka plan geçişi"
    if raw_str.startswith("[VOICE:"):
        return "Ses"
    if raw_str.startswith("[WAIT:"):
        return "Bekleme"
    if len(raw_str) == 1 and 0xE000 <= ord(raw_str) <= 0xF8FF:
        return f"Simge U+{ord(raw_str):04X}"
    return "Kod"


def tokenize_text(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    """Metindeki kontrol kodlarını `⟦n⟧` yer tutucularına çevirir."""
    codes: list[ControlCode] = []
    parts: list[str] = []
    last = 0
    for m in _CODE_RE.finditer(text):
        parts.append(text[last : m.start()])
        raw_str = m.group(0)
        codes.append(ControlCode(raw=raw_str.encode("utf-16-le"), label=_code_label(raw_str)))
        parts.append(placeholders.token(len(codes)))
        last = m.end()
    parts.append(text[last:])
    return "".join(parts), tuple(codes)


def detokenize_text(text: str, codes: tuple[ControlCode, ...], key: str) -> str:
    """`⟦n⟧` yer tutucularını özgün kontrol kodlarıyla geri yerleştirir."""
    if not codes:
        return text
    out = text
    for idx, code in enumerate(codes, start=1):
        tok = placeholders.token(idx)
        out = out.replace(tok, code.raw.decode("utf-16-le"))
    return out


def parse_ctd_v503(data: bytes) -> CtdV503:
    if len(data) < 32 or data[:4] != MAGIC:
        raise FormatError("Dosya geçerli bir @CTD dosyası değil.")
    ver, base_id, n_lay, n_msg, o_msg, o_lay, o_str, reserved = struct.unpack_from("<IIHHIIII", data, 4)
    if ver != VER_UTF16:
        raise FormatError(f"Desteklenmeyen @CTD sürümü: {ver} (beklenen {VER_UTF16}).")
    msg_end = o_msg + n_msg * 8
    if o_msg < 32 or msg_end > o_lay or o_lay > o_str or o_str > len(data):
        raise FormatError("@CTD başlık ofsetleri tutarsız veya dosya kesik.")
    entries: list[CtdV503Entry] = []
    for idx in range(n_msg):
        msg_id, packed = struct.unpack_from("<II", data, o_msg + idx * 8)
        soff = packed & 0xFFFFF
        lidx = packed >> 20
        if not (o_str <= soff < len(data)):
            raise FormatError(f"@CTD girdi #{idx} ofseti ({soff:#x}) dizgi havuzu dışında.")
        end = soff
        while end + 2 <= len(data) and data[end : end + 2] != b"\x00\x00":
            end += 2
        try:
            raw_text = data[soff:end].decode("utf-16-le")
        except UnicodeDecodeError as exc:
            raise FormatError(f"@CTD girdi #{idx} UTF-16LE çözülemedi: {exc}") from exc
        entries.append(CtdV503Entry(index=idx, msg_id=msg_id, layout_idx=lidx, str_offset=soff, raw_text=raw_text))
    return CtdV503(
        header_raw=data[:32],
        version=ver,
        base_id=base_id,
        n_lay=n_lay,
        n_msg=n_msg,
        o_msg=o_msg,
        o_lay=o_lay,
        o_str=o_str,
        reserved=reserved,
        mid_pad=data[msg_end:o_lay],
        layouts=data[o_lay:o_str],
        entries=entries,
    )


def _entry_key(e: CtdV503Entry, counts: dict[int, int]) -> str:
    base = f"{e.msg_id:08X}"
    n = counts.get(e.msg_id, 0)
    counts[e.msg_id] = n + 1
    return base if n == 0 else f"{base}#{n}"


def parse_ctd_v1(data: bytes) -> CtdV1:
    """BBS `@CTD` v1 ikili tablosunu ayrıştırır (`n_msg × 12B`, null sonlandırmalı bayt dizgileri)."""
    if len(data) < 32 or data[:4] != MAGIC:
        raise FormatError("Dosya geçerli bir @CTD v1 dosyası değil.")
    ver, _base_id, n_lay, n_msg, o_msg, o_lay, o_str, _res = struct.unpack_from("<IIHHIIII", data, 4)
    if ver != VER_BBS:
        raise FormatError(f"Beklenen @CTD sürümü {VER_BBS}, gelen {ver}.")
    msg_end = o_msg + n_msg * 12
    if o_msg < 32 or msg_end > o_lay or o_lay > o_str or o_str > len(data):
        raise FormatError("@CTD v1 başlık ofsetleri tutarsız veya dosya kesik.")
    entries: list[CtdV1Entry] = []
    for idx in range(n_msg):
        msg_id, soff, flags = struct.unpack_from("<III", data, o_msg + idx * 12)
        if not (o_str <= soff < len(data)):
            raise FormatError(f"@CTD v1 girdi #{idx} ofseti ({soff:#x}) dizgi havuzu dışında.")
        end = data.find(b"\x00", soff)
        if end < 0:
            end = len(data)
        entries.append(CtdV1Entry(index=idx, msg_id=msg_id, str_offset=soff, flags=flags, raw_bytes=data[soff:end]))
    return CtdV1(
        header_raw=data[:32],
        n_lay=n_lay,
        n_msg=n_msg,
        o_msg=o_msg,
        o_lay=o_lay,
        o_str=o_str,
        mid_pad=data[msg_end:o_lay],
        layouts=data[o_lay:o_str],
        entries=entries,
    )


def _decode_v1_bytes(raw: bytes) -> tuple[str, tuple[ControlCode, ...]]:
    """@CTD v1 ham baytlarını okunabilir metne + kontrol kodu yer tutucularına çevirir."""
    codes: list[ControlCode] = []
    parts: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b == 0x7B:  # '{...}' BBS kontrol kodu
            m = _BBS_CTRL_RE.match(raw, i)
            if m:
                codes.append(ControlCode(raw=m.group(0), label="BBS kodu"))
                parts.append(placeholders.token(len(codes)))
                i = m.end()
                continue
        if b in (0x0A, 0x0D) or 0x20 <= b < 0x7F:
            parts.append(chr(b))
            i += 1
        elif b >= 0x80 and i + 1 < n and raw[i + 1] >= 0x40:
            # 2 bayt BBS özel karakter/glif kodu (ör. Shift-JIS / Türkçe glif)
            seq = raw[i : i + 2]
            codes.append(ControlCode(raw=seq, label=f"Glif {seq.hex().upper()}"))
            parts.append(placeholders.token(len(codes)))
            i += 2
        else:
            seq = bytes((b,))
            codes.append(ControlCode(raw=seq, label=f"Bayt {b:02X}"))
            parts.append(placeholders.token(len(codes)))
            i += 1
    return "".join(parts), tuple(codes)


def _encode_v1_text(text: str, codes: tuple[ControlCode, ...], key: str) -> bytes:
    """Yer tutuculu `@CTD` v1 metnini özgün bayt kodlamasına geri çevirir."""
    out = bytearray()
    tok_map = {placeholders.token(i + 1): c.raw for i, c in enumerate(codes)}
    pos = 0
    while pos < len(text):
        if text[pos] == "⟦":
            end = text.find("⟧", pos)
            if end > pos:
                tok = text[pos : end + 1]
                if tok in tok_map:
                    out.extend(tok_map[tok])
                    pos = end + 1
                    continue
        ch = text[pos]
        code_pt = ord(ch)
        if code_pt < 0x80:
            out.append(code_pt)
        else:
            out.extend(ch.encode("utf-8"))
        pos += 1
    return bytes(out)


def extract_ctd_v1(data: bytes) -> list[TextEntry]:
    doc = parse_ctd_v1(data)
    counts: dict[int, int] = {}
    out: list[TextEntry] = []
    for e in doc.entries:
        base = f"{e.msg_id:08X}"
        n = counts.get(e.msg_id, 0)
        counts[e.msg_id] = n + 1
        key = base if n == 0 else f"{base}#{n}"
        if not e.raw_bytes:
            continue
        source, codes = _decode_v1_bytes(e.raw_bytes)
        out.append(TextEntry(key=key, index=e.index, source=source, codes=codes))
    return out


def inject_ctd_v1(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    doc = parse_ctd_v1(data)
    counts: dict[int, int] = {}
    entry_keys: list[str] = []
    key_set: set[str] = set()
    for e in doc.entries:
        base = f"{e.msg_id:08X}"
        n = counts.get(e.msg_id, 0)
        counts[e.msg_id] = n + 1
        k = base if n == 0 else f"{base}#{n}"
        entry_keys.append(k)
        key_set.add(k)
    for k in translations:
        if k not in key_set:
            raise FormatError(f"Bilinmeyen @CTD v1 anahtarı: '{k}'", key=k)

    new_blobs: list[bytes] = []
    changed = False
    for e, k in zip(doc.entries, entry_keys, strict=True):
        if k not in translations:
            new_blobs.append(e.raw_bytes)
            continue
        src_tok, codes = _decode_v1_bytes(e.raw_bytes)
        tr_tok = translations[k]
        probs = placeholders.problems(src_tok, tr_tok)
        if probs:
            raise FormatError(f"'{k}' çevirisinde kontrol kodu hatası: {probs[0]}", key=k)
        enc = _encode_v1_text(tr_tok, codes, k)
        if enc != e.raw_bytes:
            changed = True
        new_blobs.append(enc)

    if not changed:
        return data

    pool = bytearray()
    msg_table = bytearray(doc.n_msg * 12)
    for idx, (e, blob) in enumerate(zip(doc.entries, new_blobs, strict=True)):
        soff = doc.o_str + len(pool)
        pool.extend(blob + b"\x00")
        struct.pack_into("<III", msg_table, idx * 12, e.msg_id, soff, e.flags)
    total = doc.o_str + len(pool)
    if total % 16 != 0:
        pool.extend(b"\x00" * (16 - (total % 16)))
    return doc.header_raw + bytes(msg_table) + doc.mid_pad + doc.layouts + bytes(pool)


def extract_ctd(data: bytes) -> list[TextEntry]:
    if len(data) >= 8 and data[:4] == MAGIC and struct.unpack_from("<I", data, 4)[0] == VER_BBS:
        return extract_ctd_v1(data)
    doc = parse_ctd_v503(data)
    counts: dict[int, int] = {}
    out: list[TextEntry] = []
    for e in doc.entries:
        key = _entry_key(e, counts)
        if not e.raw_text:
            continue
        source, codes = tokenize_text(e.raw_text)
        out.append(TextEntry(key=key, index=e.index, source=source, codes=codes))
    return out


def inject_ctd(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    if len(data) >= 8 and data[:4] == MAGIC and struct.unpack_from("<I", data, 4)[0] == VER_BBS:
        return inject_ctd_v1(data, translations)
    doc = parse_ctd_v503(data)
    counts: dict[int, int] = {}
    key_to_entry: dict[str, CtdV503Entry] = {}
    entry_keys: list[str] = []
    for e in doc.entries:
        k = _entry_key(e, counts)
        entry_keys.append(k)
        key_to_entry[k] = e

    # Bilinmeyen anahtar denetimi
    for k in translations:
        if k not in key_to_entry:
            raise FormatError(f"Bilinmeyen @CTD anahtarı: '{k}'", key=k)

    # Çevirileri doğrula ve ham metinlere çevir; değişiklik yoksa bayt bayt orijinali döndür
    new_texts: list[str] = []
    changed = False
    for e, k in zip(doc.entries, entry_keys, strict=True):
        if k not in translations:
            new_texts.append(e.raw_text)
            continue
        src_tok, codes = tokenize_text(e.raw_text)
        tr_tok = translations[k]
        probs = placeholders.problems(src_tok, tr_tok)
        if probs:
            raise FormatError(f"'{k}' çevirisinde kontrol kodu hatası: {probs[0]}", key=k)
        restored = detokenize_text(tr_tok, codes, k)
        if restored != e.raw_text:
            changed = True
        new_texts.append(restored)

    if not changed:
        return data

    # Dizgi havuzunu yeniden oluştur (paylaşımlı ofsetler korunur: aynı ofseti paylaşan değişmemiş girdiler)
    pool = bytearray()
    msg_table = bytearray(doc.n_msg * 8)
    for idx, (e, text) in enumerate(zip(doc.entries, new_texts, strict=True)):
        soff = doc.o_str + len(pool)
        if soff > 0xFFFFF:
            raise FormatError(
                f"@CTD dizgi havuzu 1 MB (0xFFFFF) sınırını aştı: girdi #{idx}.",
                key=entry_keys[idx],
            )
        try:
            encoded = text.encode("utf-16-le") + b"\x00\x00"
        except UnicodeEncodeError as exc:
            raise FormatError(f"'{entry_keys[idx]}' UTF-16LE kodlanamadı: {exc}", key=entry_keys[idx]) from exc
        pool.extend(encoded)
        packed = (e.layout_idx << 20) | soff
        struct.pack_into("<II", msg_table, idx * 8, e.msg_id, packed)

    # 16 bayt son hizalama
    total = doc.o_str + len(pool)
    if total % 16 != 0:
        pool.extend(b"\x00" * (16 - (total % 16)))

    return doc.header_raw + bytes(msg_table) + doc.mid_pad + doc.layouts + bytes(pool)


def detect_ctd_language(data: bytes) -> str | None:
    """Dosya içeriğinden dili kaba olarak tahmin eder (yol bilinmiyorsa yedek)."""
    try:
        entries = extract_ctd(data)
    except FormatError:
        return None
    sample = " ".join(e.source for e in entries[:40])
    if any(0x3040 <= ord(c) <= 0x30FF or 0x4E00 <= ord(c) <= 0x9FFF for c in sample):
        return "ja"
    low = " " + sample.lower() + " "
    scores = {
        "en": sum(low.count(w) for w in (" the ", " and ", " to ", " of ", " you ", " is ", " this ", " save ", " languages")),
        "fr": sum(low.count(w) for w in (" les ", " des ", " une ", " dans ", " pour ", " vous ", " sauvegard", " langues")),
        "de": sum(low.count(w) for w in (" die ", " der ", " das ", " und ", " ist ", " ein ", " nicht ", " speicher")),
        "es": sum(low.count(w) for w in (" los ", " las ", " una ", " para ", " con ", " del ", " guardar", " idiomas")),
        "it": sum(low.count(w) for w in (" gli ", " della ", " per ", " con ", " una ", " che ", " salvatag", " lingue")),
    }
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] >= 2 else None
