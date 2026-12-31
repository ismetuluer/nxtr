"""The House in Fata Morgana için KiriKiri (.ks) ve CSV metin çıkarıcı/yazıcı."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Mapping

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

# Argümanında çevrilebilir metin taşıyan KiriKiri etiketleri: (etiket_adı, argüman_adı)
_TEXT_TAG_ARGS: dict[str, str] = {
    "SetSpeaker": "name",
    "draw_name": "name",
    "title": "name",
    "c": "text",
    "hisout": "txt",
    "center_pos": "text",
}

_CJK_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uff00-\uffef]")
_LATIN_RE = re.compile(r"[A-Za-zçğıİöşüÇĞÖŞÜâîûÂÎÛ]")


def _has_english(text: str) -> bool:
    """Metin boş veya salt Japonca değilse True döndürür (Türkçe harfler ve semboller dahil)."""
    if not text or not text.strip():
        return False
    if not _CJK_RE.search(text):
        return True
    return bool(_LATIN_RE.search(text))


def _scan_ks_tags(line: str) -> list[tuple[int, int, str]]:
    """Satırdaki tüm `[...]` KiriKiri etiketlerini (tırnak içi `[` / `]` bozmadan) döndürür."""
    spans: list[tuple[int, int, str]] = []
    n = len(line)
    i = 0
    while i < n:
        if line[i] == "[":
            start = i
            i += 1
            in_quote: str | None = None
            depth = 1
            while i < n and depth > 0:
                ch = line[i]
                if in_quote is not None:
                    if ch == in_quote:
                        in_quote = None
                else:
                    if ch in ('"', "'"):
                        in_quote = ch
                    elif ch == "[":
                        depth += 1
                    elif ch == "]":
                        depth -= 1
                i += 1
            if depth == 0:
                spans.append((start, i, line[start:i]))
        else:
            i += 1
    return spans


def _encode_inline_tags(text: str) -> tuple[str, list[ControlCode]]:
    """Metin içindeki `[...]` etiketlerini `⟦n⟧` yer tutucularına çevirir."""
    spans = _scan_ks_tags(text)
    if not spans:
        return text, []
    out: list[str] = []
    codes: list[ControlCode] = []
    pos = 0
    for s, e, raw_tag in spans:
        if s > pos:
            out.append(text[pos:s])
        codes.append(ControlCode(raw=raw_tag.encode("utf-8"), label=raw_tag))
        out.append(placeholders.token(len(codes)))
        pos = e
    if pos < len(text):
        out.append(text[pos:])
    return "".join(out), codes


def _decode_inline_tags(key: str, source: str, codes: tuple[ControlCode, ...], new_text: str) -> str:
    """`⟦n⟧` yer tutucularını doğrular ve özgün `[...]` baytlarına geri çevirir."""
    probs = placeholders.problems(source, new_text)
    if probs:
        raise FormatError(f"'{key}' çevirisinde kontrol kodu hatası: {', '.join(probs)}", key=key)
    result = new_text
    for idx, code in enumerate(codes, 1):
        tok = placeholders.token(idx)
        result = result.replace(tok, code.raw.decode("utf-8"))
    return result


def _parse_tag_arg_span(tag: str, arg_name: str) -> tuple[int, int, str] | None:
    """`[Tag arg="değer"]` içindeki değerin (tırnak hariç) (baş, son, metin) konumunu döndürür."""
    # Etiket adını kontrol et
    inner = tag[1:-1]
    m = re.match(r"\s*([A-Za-z0-9_]+)\b", inner)
    if not m:
        return None
    tag_name = m.group(1)
    if _TEXT_TAG_ARGS.get(tag_name) != arg_name:
        return None
    # arg_name = "..." ara
    pat = re.compile(rf'\b{re.escape(arg_name)}\s*=\s*"([^"]*)"')
    am = pat.search(inner, m.end())
    if not am:
        return None
    val_start = 1 + am.start(1)
    val_end = 1 + am.end(1)
    return val_start, val_end, am.group(1)


def _split_lines_keep_eol(text: str) -> list[tuple[str, str]]:
    """Metni (satır_gövdesi, satır_sonu) çiftlerine böler."""
    lines: list[tuple[str, str]] = []
    i = 0
    n = len(text)
    start = 0
    while i < n:
        if text[i] == "\r":
            body = text[start:i]
            if i + 1 < n and text[i + 1] == "\n":
                lines.append((body, "\r\n"))
                i += 2
            else:
                lines.append((body, "\r"))
                i += 1
            start = i
        elif text[i] == "\n":
            lines.append((text[start:i], "\n"))
            i += 1
            start = i
        else:
            i += 1
    if start < n or (n == 0):
        if start < n:
            lines.append((text[start:], ""))
    return lines


_OUTER_ONLY_TAGS = {"tab", "l", "r", "p", "cm", "resetfont", "er", "ct", "hr"}


def _tag_name(raw_tag: str) -> str:
    inner = raw_tag[1:-1].lstrip()
    m = re.match(r"([A-Za-z0-9_]+)\b", inner)
    return m.group(1) if m else ""


def _extract_line_parts(
    asset_key: str,
    line_no: int,
    line: str,
) -> list[tuple[str, int, int, str, tuple[ControlCode, ...], str]]:
    """Bir KiriKiri satırından çıkarılabilir parçaları döndürür.

    Dönüş: `[(entry_key, start_col, end_col, source, codes, context), ...]`
    """
    stripped = line.lstrip()
    if not stripped or stripped.startswith((";", "//", "*", "@")):
        return []

    spans = _scan_ks_tags(line)
    parts: list[tuple[str, int, int, str, tuple[ControlCode, ...], str]] = []

    # 1. Tag argümanlarındaki metinler
    tag_idx = 0
    for s, e, tag in spans:
        tname = _tag_name(tag)
        arg_name = _TEXT_TAG_ARGS.get(tname)
        if arg_name is None:
            continue
        parsed = _parse_tag_arg_span(tag, arg_name)
        if parsed is None:
            continue
        vs, ve, val = parsed
        if not _has_english(val):
            continue
        src, codes = _encode_inline_tags(val)
        tag_idx += 1
        ekey = f"{asset_key}#L{line_no}#T{tag_idx}"
        parts.append((ekey, s + vs, s + ve, src, tuple(codes), tname))

    # 2. Satırdaki oynanabilir düz metin
    # Önce gerçekten düz metin (etiket dışı karakter) var mı kontrol et
    non_tag_chars: list[int] = []
    pos = 0
    for s, e, _ in spans:
        for idx in range(pos, s):
            if not line[idx].isspace():
                non_tag_chars.append(idx)
        pos = e
    for idx in range(pos, len(line)):
        if not line[idx].isspace():
            non_tag_chars.append(idx)

    if non_tag_chars:
        text_start = len(line) - len(line.lstrip())
        text_end = len(line.rstrip())
        raw_slice = line[text_start:text_end]
        plain_only = re.sub(r"\[[^\]]*\]", "", raw_slice)
        if _has_english(plain_only):
            src, codes = _encode_inline_tags(raw_slice)
            ekey = f"{asset_key}#L{line_no}"
            parts.append((ekey, text_start, text_end, src, tuple(codes), "diyalog"))

    return parts


def extract_ks(asset_key: str, raw: bytes) -> list[TextEntry]:
    """KiriKiri `.ks` metninden çevrilecek satırları çıkarır."""
    text = raw.decode("utf-8", errors="replace")
    entries: list[TextEntry] = []
    for line_no, (line, _eol) in enumerate(_split_lines_keep_eol(text), 1):
        for ekey, _s, _e, src, codes, ctx in _extract_line_parts(asset_key, line_no, line):
            entries.append(
                TextEntry(
                    key=ekey,
                    index=len(entries),
                    source=src,
                    codes=codes,
                    context=ctx,
                )
            )
    return entries


def inject_ks(asset_key: str, raw: bytes, translations: Mapping[str, str]) -> bytes:
    """KiriKiri `.ks` metnine yalnızca değişen satırları bayt düzeyinde koruyarak yazar."""
    if not translations:
        return raw
    text = raw.decode("utf-8", errors="replace")
    lines = _split_lines_keep_eol(text)

    # Önce tüm geçerli anahtarları ve konumlarını topla
    by_line: dict[int, list[tuple[str, int, int, str, tuple[ControlCode, ...]]]] = {}
    valid_keys: set[str] = set()
    for line_no, (line, _eol) in enumerate(lines, 1):
        for ekey, s, e, src, codes, _ctx in _extract_line_parts(asset_key, line_no, line):
            valid_keys.add(ekey)
            if ekey in translations:
                by_line.setdefault(line_no, []).append((ekey, s, e, src, codes))

    for k in translations:
        if k not in valid_keys:
            raise FormatError(f"Bilinmeyen KiriKiri anahtarı: {k}", key=k)

    out_parts: list[str] = []
    for line_no, (line, eol) in enumerate(lines, 1):
        edits = by_line.get(line_no)
        if not edits:
            out_parts.append(line + eol)
            continue
        # Önce satır-düzeyi (#L) düzenlemeyi uygula, sonra tag-argümanı (#T) düzenlemelerini yeni satırda uygula
        line_edit = next((ed for ed in edits if "#T" not in ed[0]), None)
        tag_edits = [ed for ed in edits if "#T" in ed[0]]

        new_line = line
        if line_edit is not None:
            ekey, s, e, src, codes = line_edit
            new_val = _decode_inline_tags(ekey, src, codes, translations[ekey])
            new_line = new_line[:s] + new_val + new_line[e:]

        if tag_edits:
            # Yeni satırda tag argümanı konumlarını yeniden bul ve sağdan sola uygula
            tag_by_key = {ed[0]: ed for ed in tag_edits}
            re_parts = _extract_line_parts(asset_key, line_no, new_line)
            re_tag_edits = []
            for rkey, rs, re_pos, _rsrc, _rcodes, _rctx in re_parts:
                if rkey in tag_by_key:
                    ekey, _os, _oe, src, codes = tag_by_key[rkey]
                    re_tag_edits.append((ekey, rs, re_pos, src, codes))
            for ekey, rs, re_pos, src, codes in sorted(re_tag_edits, key=lambda x: x[1], reverse=True):
                new_val = _decode_inline_tags(ekey, src, codes, translations[ekey])
                if '"' in new_val:
                    raise FormatError(
                        f"'{ekey}' çevirisinde düz çift tırnak (\") var; KiriKiri etiket argümanında kullanılamaz (yerine “ ” kullanın).",
                        key=ekey,
                    )
                new_line = new_line[:rs] + new_val + new_line[re_pos:]

        out_parts.append(new_line + eol)

    return "".join(out_parts).encode("utf-8")


def _split_csv_records_raw(text: str) -> list[str]:
    """CSV metnini tırnak içi satır sonlarını koruyarak ham kayıt dilimlerine böler."""
    records: list[str] = []
    in_quote = False
    start = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            if in_quote and i + 1 < n and text[i + 1] == '"':
                i += 2
                continue
            in_quote = not in_quote
        elif not in_quote and ch in ("\r", "\n"):
            if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
                i += 2
            else:
                i += 1
            records.append(text[start:i])
            start = i
            continue
        i += 1
    if start < n:
        records.append(text[start:])
    return records


def _format_csv_cell(val: str) -> str:
    """Değeri CSV hücresi olarak biçimlendirir (gerekirse tırnaklar)."""
    if any(ch in val for ch in (",", '"', "\n", "\r")):
        return '"' + val.replace('"', '""') + '"'
    return val


def extract_csv(asset_key: str, raw: bytes, col_index: int | tuple[int, ...]) -> list[TextEntry]:
    """CSV tablosunun `col_index` kolonundan (veya kolonlarından) İngilizce metinleri çıkarır."""
    cols = (col_index,) if isinstance(col_index, int) else col_index
    text = raw.decode("utf-8", errors="replace")
    records = _split_csv_records_raw(text)
    entries: list[TextEntry] = []
    for row_idx, rec in enumerate(records):
        if row_idx == 0:
            continue  # başlık satırı
        stripped = rec.rstrip("\r\n")
        if not stripped:
            continue
        row = next(csv.reader(io.StringIO(stripped)))
        for ci_pos, ci in enumerate(cols):
            if ci >= len(row):
                continue
            val = row[ci]
            if not _has_english(val):
                continue
            key = f"{asset_key}#R{row_idx}" if ci_pos == 0 else f"{asset_key}#R{row_idx}#C{ci}"
            entries.append(
                TextEntry(
                    key=key,
                    index=len(entries),
                    source=val,
                    codes=(),
                    context=row[0] if row else "",
                )
            )
    return entries


def inject_csv(
    asset_key: str,
    raw: bytes,
    translations: Mapping[str, str],
    col_index: int | tuple[int, ...],
) -> bytes:
    """CSV tablosunun `col_index` kolonunu (veya kolonlarını) günceller, diğer satırları bayt düzeyinde korur."""
    if not translations:
        return raw
    cols = (col_index,) if isinstance(col_index, int) else col_index
    text = raw.decode("utf-8", errors="replace")
    records = _split_csv_records_raw(text)

    valid_keys: dict[str, tuple[int, int]] = {}
    row_map: dict[int, list[str]] = {}
    for row_idx, rec in enumerate(records):
        if row_idx == 0:
            continue
        stripped = rec.rstrip("\r\n")
        if not stripped:
            continue
        row = next(csv.reader(io.StringIO(stripped)))
        for ci_pos, ci in enumerate(cols):
            if ci < len(row) and _has_english(row[ci]):
                key = f"{asset_key}#R{row_idx}" if ci_pos == 0 else f"{asset_key}#R{row_idx}#C{ci}"
                valid_keys[key] = (row_idx, ci)
                row_map[row_idx] = row

    for k in translations:
        if k not in valid_keys:
            raise FormatError(f"Bilinmeyen CSV anahtarı: {k}", key=k)

    # Satır bazında hangi kolonlar değişiyor topla
    changes_by_row: dict[int, dict[int, str]] = {}
    for k, val in translations.items():
        r_idx, ci = valid_keys[k]
        if val != row_map[r_idx][ci]:
            changes_by_row.setdefault(r_idx, {})[ci] = val

    out: list[str] = []
    for row_idx, rec in enumerate(records):
        row_changes = changes_by_row.get(row_idx)
        if not row_changes:
            out.append(rec)
            continue
        eol = rec[len(rec.rstrip("\r\n")) :]
        row = list(row_map[row_idx])
        for ci, val in row_changes.items():
            row[ci] = val
        out.append(",".join(_format_csv_cell(c) for c in row) + eol)
    return "".join(out).encode("utf-8")
