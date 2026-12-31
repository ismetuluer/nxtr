"""Koei Tecmo TSS (`tss_data` / `tss_info`) kayan haber şeridi okuyucu ve bayt-bayt yazıcı.

`05/system/tss/HAC_P_ASABA_1.tss` ve `_2.tss` dosyalarındaki `tss_info` bölümünde
1 başlık kaydı + 164 adet 7'li dil grubu ([meta1, meta2, JPN, ENG, CHN, SCHN, KOR]) bulunur.
`i % 7 == 4` yuvaları İngilizce kayan duyurulardır (164 kayıt, 24 benzersiz metin).
Yinelenen İngilizce metinler tek benzersiz satır olarak sunulur; `inject` çeviriyi aynı
orijinal metne sahip tüm yuvalara uygular.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

TSS_MAGIC = b"tss_data"
TSS_INFO_MAGIC = b"tss_info"

_TSS_CODE_RE = re.compile(
    r"(?P<date>日付[１２])|(?P<caret>\^[0-9A-Za-z_]+(?:~[^~]*~)?)|(?P<pct>%[0-9.\-+]*[sdifuxX])"
)


def _align16(n: int) -> int:
    return (n + 15) & ~15


def detect_tss(path: str, head: bytes) -> bool:
    if len(head) < 16 or head[:8] != TSS_MAGIC:
        return False
    norm = path.replace("\\", "/").lower()
    # Yalnızca en güncel katman olan 05/system/tss/*.tss alınır (00/02/04 eski kopyalardır)
    return norm.endswith(".tss") and ("/05/system/tss/" in f"/{norm}")


def _describe_tss_code(code_str: str) -> str:
    if code_str.startswith("日付"):
        return f"Tarih ({code_str})"
    if code_str.startswith("^00~"):
        return f"Simge ({code_str[4:-1]})"
    if code_str == "^01~DEFAULT~":
        return "Renk sonu"
    if code_str.startswith("^01~"):
        return f"Renk ({code_str[4:-1]})"
    if code_str.startswith("^02~"):
        return "Renk (RGBA)"
    return f"Değişken ({code_str})"


def is_movable_tss_code(code: ControlCode) -> bool:
    raw = code.raw.decode("utf-8", errors="ignore")
    return raw.startswith(("^00~", "日付"))


def _tokenize_tss(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    codes: list[ControlCode] = []

    def repl(match: re.Match[str]) -> str:
        s = match.group(0)
        codes.append(ControlCode(raw=s.encode("utf-8"), label=_describe_tss_code(s)))
        return placeholders.token(len(codes))

    return _TSS_CODE_RE.sub(repl, text), tuple(codes)


def _detokenize_tss(text: str, codes: tuple[ControlCode, ...]) -> str:
    def repl(match: re.Match[str]) -> str:
        idx = int(match.group(1)) - 1
        return codes[idx].raw.decode("utf-8")

    return re.sub(r"⟦(\d+)⟧", repl, text)


def _parse_tss_sections(data: bytes) -> tuple[int, list[int], bytes]:
    if len(data) < 0x50 or data[:8] != TSS_MAGIC:
        raise FormatError("Geçerli bir TSS (tss_data) dosyası değil.")
    hdr_sz, _total_sz, n1, _n2 = struct.unpack_from("<4I", data, 0x0C)
    if n1 < 1 or hdr_sz + n1 * 4 > len(data):
        raise FormatError("TSS başlık ofset tablosu geçersiz.")
    offs = list(struct.unpack_from(f"<{n1}I", data, hdr_sz))
    sec0_end = offs[1] if len(offs) > 1 else len(data)
    sec0 = data[offs[0] : sec0_end]
    if len(sec0) < 0x30 or sec0[:8] != TSS_INFO_MAGIC:
        raise FormatError("TSS içinde tss_info bölümü bulunamadı.")
    return hdr_sz, offs, sec0


def _parse_tss_info(sec0: bytes) -> tuple[int, list[bytes]]:
    hdr_sz, _sec_sz, cnt1, _cnt2 = struct.unpack_from("<4I", sec0, 0x0C)
    if hdr_sz + cnt1 * 4 > len(sec0):
        raise FormatError("tss_info girdi tablosu dosya sınırını aşıyor.")
    eoffs = struct.unpack_from(f"<{cnt1}I", sec0, hdr_sz)
    records: list[bytes] = []
    for i, eo in enumerate(eoffs):
        ee = eoffs[i + 1] if i + 1 < cnt1 else len(sec0)
        if eo > ee or ee > len(sec0):
            raise FormatError(f"tss_info kayıt {i} aralığı geçersiz.")
        records.append(sec0[eo:ee])
    return hdr_sz, records


def _decode_eng_slot(raw: bytes) -> str:
    if len(raw) % 4 != 0:
        raise FormatError(f"tss_info UTF-32LE hizalı değil ({len(raw)} bayt).")
    return raw.decode("utf-32-le").rstrip("\x00")


def extract_tss(data: bytes) -> list[TextEntry]:
    _hdr_sz, _offs, sec0 = _parse_tss_sections(data)
    _ihdr, records = _parse_tss_info(sec0)

    seen_texts: dict[str, int] = {}
    entries: list[TextEntry] = []
    for i, rec in enumerate(records):
        if i % 7 != 4:
            continue
        text = _decode_eng_slot(rec)
        if not text or text in seen_texts:
            continue
        seen_texts[text] = i
        source, codes = _tokenize_tss(text)
        entries.append(
            TextEntry(
                key=f"tss_{i:04d}",
                index=len(entries),
                source=source,
                codes=codes,
                context="Kayan duyuru şeridi",
            )
        )
    return entries


def inject_tss(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    hdr_sz, offs, sec0 = _parse_tss_sections(data)
    ihdr_sz, records = _parse_tss_info(sec0)

    entries = {e.key: e for e in extract_tss(data)}
    unknown = [k for k in translations if k not in entries]
    if unknown:
        raise FormatError(f"Bilinmeyen TSS anahtarı: {unknown[0]}", key=unknown[0])

    # Benzersiz orijinal İngilizce metin → yeni UTF-32LE bayt eşlemesi kur
    repl_by_orig: dict[str, bytes] = {}
    changed = False
    for key, new_src in translations.items():
        entry = entries[key]
        probs = placeholders.problems(entry.source, new_src)
        if probs:
            raise FormatError(f"'{key}' satırında kontrol kodu hatası: {probs[0]}", key=key)
        orig_text = _detokenize_tss(entry.source, entry.codes)
        new_text = _detokenize_tss(new_src, entry.codes)
        if new_text != orig_text:
            changed = True
        raw_enc = (new_text + "\x00").encode("utf-32-le")
        padded = raw_enc + b"\x00" * (_align16(len(raw_enc)) - len(raw_enc))
        repl_by_orig[orig_text] = padded

    if not changed:
        return data

    new_records: list[bytes] = []
    for i, rec in enumerate(records):
        if i % 7 == 4:
            orig_text = _decode_eng_slot(rec)
            if orig_text in repl_by_orig:
                new_records.append(repl_by_orig[orig_text])
                continue
        new_records.append(rec)

    # tss_info bölümünü yeniden kur
    cnt1 = len(new_records)
    body_start = _align16(ihdr_sz + cnt1 * 4)
    new_eoffs: list[int] = []
    body = bytearray()
    cur = body_start
    for rec in new_records:
        new_eoffs.append(cur)
        body.extend(rec)
        cur += len(rec)

    new_sec0 = bytearray(body_start)
    new_sec0[:ihdr_sz] = sec0[:ihdr_sz]
    struct.pack_into("<I", new_sec0, 0x10, cur)
    struct.pack_into(f"<{cnt1}I", new_sec0, ihdr_sz, *new_eoffs)
    new_sec0.extend(body)

    # Üst tss_data başlık ofsetlerini ve toplam boyutu güncelle
    delta = len(new_sec0) - len(sec0)
    new_offs = list(offs)
    for k in range(1, len(new_offs)):
        new_offs[k] += delta
    new_total = len(data) + delta

    out = bytearray(data[: offs[0]])
    struct.pack_into("<I", out, 0x10, new_total)
    struct.pack_into(f"<{len(new_offs)}I", out, hdr_sz, *new_offs)
    out.extend(new_sec0)
    if len(offs) > 1:
        out.extend(data[offs[1] :])
    return bytes(out)
