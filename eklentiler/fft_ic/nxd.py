"""NXDF (veritabanı ve arayüz metin tabloları — SingleKey ve DoubleKey) okuyucu ve yazıcı."""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import FormatError, TextEntry

from . import tags

MAGIC = b"NXDF"


def _parse_layout(data: bytes) -> tuple[list[tuple[str, int]], int, int]:
    """(rows=[(row_key, row_off)], pool_start, min_row_size) döndürür."""
    if len(data) < 0x30 or data[:4] != MAGIC:
        raise FormatError("Geçersiz NXDF başlığı.")
    _ver, b8, b9, _b10, _b11 = struct.unpack_from("<IBBBB", data, 4)
    tbl_off, count = struct.unpack_from("<II", data, 0x20)

    if count == 0:
        return [], len(data), 0

    rows: list[tuple[str, int]] = []
    if b8 == 1 and b9 == 2:
        if tbl_off + count * 8 > len(data):
            raise FormatError("NXDF SingleKey dizin tablosu dosya boyutunu aşıyor.")
        seen: dict[str, int] = {}
        for i in range(count):
            eoff = tbl_off + i * 8
            rid, rel = struct.unpack_from("<Ii", data, eoff)
            k = str(rid)
            if k in seen:
                seen[k] += 1
                k = f"{k}#{seen[k]}"
            else:
                seen[k] = 0
            rows.append((k, eoff + rel))
        soffs = sorted({r[1] for r in rows})
        diffs = [soffs[i + 1] - soffs[i] for i in range(len(soffs) - 1)]
        min_sz = min(diffs) if diffs else max(0, len(data) - soffs[0])
        pool_start = soffs[-1] + min_sz
        return rows, pool_start, min_sz

    if b8 == 2 and b9 == 4:
        g_off = 0x20 + tbl_off
        if g_off + count * 12 > len(data):
            raise FormatError("NXDF DoubleKey grup tablosu dosya boyutunu aşıyor.")
        s2_off, total_sub = struct.unpack_from("<II", data, 0x2C)
        seen = {}
        for i in range(count):
            goff = g_off + i * 12
            _k1, rel, scnt = struct.unpack_from("<III", data, goff)
            sbase = goff + rel
            for j in range(scnt):
                seoff = sbase + j * 12
                sk1, sk2, rrel = struct.unpack_from("<IIi", data, seoff)
                k = f"{sk1}.{sk2}"
                if k in seen:
                    seen[k] += 1
                    k = f"{k}#{seen[k]}"
                else:
                    seen[k] = 0
                rows.append((k, seoff + rrel))
        pool_start = s2_off + total_sub * 12
        soffs = sorted({r[1] for r in rows})
        small_diffs = [soffs[i + 1] - soffs[i] for i in range(len(soffs) - 1) if 0 < soffs[i + 1] - soffs[i] < 256]
        min_sz = min(small_diffs) if small_diffs else max(0, s2_off - soffs[-1])
        return rows, pool_start, min_sz

    raise FormatError(f"Desteklenmeyen NXDF kip baytları: ({b8}, {b9}).")


def _detect_string_columns(
    data: bytes,
    rows: list[tuple[str, int]],
    pool_start: int,
    min_sz: int,
) -> tuple[int, list[int]]:
    """Tek ortak taban ofseti (base_delta) ile tüm geçerli dizge sütunlarını bulur."""
    if not rows or pool_start >= len(data) or min_sz < 4:
        return 0, []

    pool_starts: set[int] = set()
    pos = pool_start
    n = len(data)
    while pos < n:
        end = data.find(b"\x00", pos)
        if end == -1:
            break
        if end > pos:
            pool_starts.add(pos)
        pos = end + 1

    if not pool_starts:
        return 0, []

    best_bd = 0
    best_cols: list[int] = []
    best_hits = -1

    for bd in range(0, min_sz, 4):
        cols: list[int] = []
        hits: set[int] = set()
        for col in range(bd, min_sz, 4):
            ok = True
            non_empty = 0
            col_hits: set[int] = set()
            for _, roff in rows:
                v = struct.unpack_from("<i", data, roff + col)[0]
                t = roff + bd + v
                if t in pool_starts:
                    col_hits.add(t)
                    non_empty += 1
                elif pool_start <= t < n and data[t] == 0:
                    pass
                else:
                    ok = False
                    break
            if ok and non_empty > 0:
                cols.append(col)
                hits |= col_hits
        if cols and cols[0] == bd and len(hits) > best_hits:
            best_bd = bd
            best_cols = cols
            best_hits = len(hits)

    return best_bd, best_cols


def _iter_cells(data: bytes) -> list[tuple[str, int, int, str]]:
    """(key, field_abs_pos, base_abs_pos, raw_text) listesi döndürür."""
    rows, pool_start, min_sz = _parse_layout(data)
    bd, cols = _detect_string_columns(data, rows, pool_start, min_sz)
    if not cols:
        return []

    multi = len(cols) > 1
    cells: list[tuple[str, int, int, str]] = []
    for row_key, roff in rows:
        base_abs = roff + bd
        for col_idx, col in enumerate(cols):
            field_pos = roff + col
            rel = struct.unpack_from("<i", data, field_pos)[0]
            target = base_abs + rel
            end = data.find(b"\x00", target)
            if end in (-1, target):
                continue
            try:
                raw_text = data[target:end].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise FormatError(f"NXDF UTF-8 çözme hatası (ofset 0x{target:x}): {exc}") from exc
            key = f"{row_key}:{col_idx}" if multi else row_key
            cells.append((key, field_pos, base_abs, raw_text))
    return cells


def extract(data: bytes) -> list[TextEntry]:
    entries: list[TextEntry] = []
    for idx, (key, _fpos, _bpos, raw_text) in enumerate(_iter_cells(data)):
        source, codes = tags.metni_coz(raw_text)
        entries.append(TextEntry(key=key, index=idx, source=source, codes=codes))
    return entries


def inject(data: bytes, translations: Mapping[str, str]) -> bytes:
    if not translations:
        return data
    cells = _iter_cells(data)
    by_key: dict[str, tuple[int, int, str, str, tuple]] = {}
    for key, field_pos, base_abs, raw_text in cells:
        source, codes = tags.metni_coz(raw_text)
        by_key[key] = (field_pos, base_abs, raw_text, source, codes)

    unknown = [k for k in translations if k not in by_key]
    if unknown:
        raise FormatError(f"NXDF içinde bilinmeyen anahtar: '{unknown[0]}'", key=unknown[0])

    changes: list[tuple[int, int, bytes]] = []
    for key, new_val in translations.items():
        field_pos, base_abs, raw_text, source, codes = by_key[key]
        if new_val == source:
            continue
        rebuilt = tags.metni_geri_yaz(key, source, new_val, codes)
        if rebuilt == raw_text:
            continue
        changes.append((field_pos, base_abs, rebuilt.encode("utf-8") + b"\x00"))

    if not changes:
        return data

    # Orijinal havuz ve dahili dizgeler korunur; değişen metinler sona eklenir
    out = bytearray(data)
    if out and out[-1] != 0:
        out.append(0)
    dedup: dict[bytes, int] = {}
    for field_pos, base_abs, encoded in changes:
        pos = dedup.get(encoded)
        if pos is None:
            pos = len(out)
            out.extend(encoded)
            dedup[encoded] = pos
        struct.pack_into("<i", out, field_pos, pos - base_abs)
    return bytes(out)
