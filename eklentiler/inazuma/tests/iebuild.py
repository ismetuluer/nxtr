"""inazuma eklentisi testleri için elle üretilmiş küçük örnek kurucular (gerçek oyun verisi yok)."""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence

from nxceviri.core.archives import cpk


def _crc32(name: str) -> int:
    return zlib.crc32(name.encode("ascii")) & 0xFFFFFFFF


def _align16(buf: bytearray, pad_byte: int = 0xFF) -> None:
    rem = (-len(buf)) % 16
    if rem:
        buf.extend(bytes([pad_byte]) * rem)


def _encode_t2b(
    entries: Sequence[tuple[str, Sequence[tuple[int, int | str | None]]]],
    *,
    share_strings: bool = True,
) -> bytes:
    """Genel Level-5 T2B ikili dosya kurucusu.

    Her girdi: ``(etiket_adi, [(tur, deger), ...])``.
    ``tur``: 0 = dizge (str | None), 1 = uint32, 2 = float (ham u32).
    """
    pool = bytearray()
    str_map: dict[str, int] = {}
    str_cnt = 0

    def add_str(s: str | None) -> int:
        nonlocal str_cnt
        if s is None:
            return 0xFFFFFFFF
        if share_strings and s in str_map:
            return str_map[s]
        off = len(pool)
        pool.extend(s.encode("utf-8") + b"\x00")
        str_cnt += 1
        if share_strings:
            str_map[s] = off
        return off

    tag_order: list[str] = []
    tag_seen: set[str] = set()
    body = bytearray()

    for tag, params in entries:
        if tag not in tag_seen:
            tag_seen.add(tag)
            tag_order.append(tag)
        crc = _crc32(tag)
        pcount = len(params)
        body.extend(struct.pack("<IB", crc, pcount))
        n_tb = (pcount + 3) // 4
        tb = bytearray(n_tb)
        for k, (ptype, _val) in enumerate(params):
            tb[k // 4] |= (ptype & 3) << (2 * (k % 4))
        body.extend(tb)
        pad = (4 - ((1 + n_tb) % 4)) % 4
        if pad:
            body.extend(b"\xff" * pad)
        for ptype, val in params:
            if ptype == 0:
                assert val is None or isinstance(val, str)
                body.extend(struct.pack("<I", add_str(val)))
            else:
                assert isinstance(val, int)
                body.extend(struct.pack("<I", val & 0xFFFFFFFF))

    _align16(body, 0xFF)
    str_off = 16 + len(body)
    str_len = len(pool)

    out = bytearray(struct.pack("<4I", len(entries), str_off, str_len, str_cnt))
    out.extend(body)
    out.extend(pool)
    _align16(out, 0xFF)

    # Altbilgi (etiket sözlüğü + \x01t2b\xfe imzası)
    kstr = bytearray()
    krows = bytearray()
    for tag in tag_order:
        koff = len(kstr)
        kstr.extend(tag.encode("ascii") + b"\x00")
        krows.extend(struct.pack("<2I", _crc32(tag), koff))
    _align16(krows, 0xFF)
    f_str_off = 16 + len(krows)
    f_str_len = len(kstr)
    f_body = bytearray(struct.pack("<4I", f_str_off + f_str_len, len(tag_order), f_str_off, f_str_len))
    f_body.extend(krows)
    f_body.extend(kstr)
    _align16(f_body, 0xFF)
    out.extend(f_body)
    out.extend(b"\x01t2b\xfe\x01\x01\x00\x01\x00\xff\xff\xff\xff\xff\xff")
    return bytes(out)


def build_t2b_text(
    text_rows: Sequence[tuple[int, int, str | None] | tuple[int, int, str | None, int]] = (),
    noun_rows: Sequence[tuple[int, int, str | None]] = (),
    *,
    share_strings: bool = True,
) -> bytes:
    """TEXT_INFO ve isteğe bağlı NOUN_INFO içeren sentetik T2B metin dosyası."""
    entries: list[tuple[str, list[tuple[int, int | str | None]]]] = []
    entries.append(("TEXT_INFO_BEGIN", [(1, len(text_rows))]))
    for row in text_rows:
        if len(row) == 3:
            crc_id, sub, text = row
            entries.append(("TEXT_INFO", [(1, crc_id), (1, sub), (0, text)]))
        else:
            crc_id, sub, text, variant = row
            entries.append(("TEXT_INFO", [(1, crc_id), (1, sub), (0, text), (1, variant)]))
    entries.append(("TEXT_INFO_END", []))
    if noun_rows:
        entries.append(("NOUN_INFO_BEGIN", [(1, len(noun_rows))]))
        for crc_id, sub, text in noun_rows:
            entries.append(
                (
                    "NOUN_INFO",
                    [
                        (1, crc_id),
                        (1, sub),
                        (0, None),
                        (0, None),
                        (0, None),
                        (0, text),
                        (0, None),
                        (0, None),
                        (0, None),
                        (0, None),
                        (1, 0),
                        (1, 0),
                        (1, 0),
                        (1, 0),
                        (1, 0),
                    ],
                )
            )
        entries.append(("NOUN_INFO_END", []))
    return _encode_t2b(entries, share_strings=share_strings)


def build_cpk_list(items: Sequence[tuple[str, str, str, str, int]]) -> bytes:
    """Sentetik `data/cpk_list.cfg.bin` kurucusu.

    Her öğe: ``(dir_path, file_name, pack_dir, pack_name, extract_size)``.
    """
    entries: list[tuple[str, list[tuple[int, int | str | None]]]] = [
        ("CPK_ITEM_BEGIN", [(1, len(items))]),
    ]
    for d, f, pd, pn, sz in items:
        entries.append(("CPK_ITEM", [(0, d), (0, f), (0, pd), (0, pn), (1, sz)]))
    return _encode_t2b(entries, share_strings=True)


def _build_utf(
    name: str,
    columns: list[tuple[str, str]],
    rows: list[dict[str, object]],
    *,
    masked: bool = True,
) -> bytes:
    type_code = {"u8": 0, "u16": 2, "u32": 4, "s32": 5, "u64": 6, "str": 0x0A}
    fmt_map = {"u8": ">B", "u16": ">H", "u32": ">I", "s32": ">i", "u64": ">Q", "str": ">I"}
    strings = bytearray(b"<NULL>\x00")
    str_offs: dict[str, int] = {"<NULL>": 0}

    def intern(s: str) -> int:
        if s not in str_offs:
            str_offs[s] = len(strings)
            strings.extend(s.encode("utf-8") + b"\x00")
        return str_offs[s]

    name_off = intern(name)
    defs = bytearray()
    row_len = 0
    per_row: list[tuple[str, str]] = []
    for col, typ in columns:
        col_off = intern(col)
        all_none = all(r.get(col) is None for r in rows)
        if all_none:
            defs.append(0x10 | type_code[typ])
            defs.extend(struct.pack(">I", col_off))
        else:
            defs.append(0x50 | type_code[typ])
            defs.extend(struct.pack(">I", col_off))
            per_row.append((col, typ))
            row_len += struct.calcsize(fmt_map[typ])

    row_bytes = bytearray()
    for row in rows:
        for col, typ in per_row:
            val = row[col]
            if typ == "str":
                assert isinstance(val, str)
                row_bytes.extend(struct.pack(">I", intern(val)))
            else:
                assert isinstance(val, int)
                row_bytes.extend(struct.pack(fmt_map[typ], val))

    rows_off = 24 + len(defs)
    str_off = rows_off + len(row_bytes)
    data_off = str_off + len(strings)
    body = struct.pack(">IIIIHHI", rows_off, str_off, data_off, name_off, len(columns), row_len, len(rows))
    body += bytes(defs) + bytes(row_bytes) + bytes(strings)
    table = b"@UTF" + struct.pack(">I", len(body)) + body
    return cpk._mask(table) if masked else table


def _chunk(magic: bytes, table: bytes) -> bytes:
    return struct.pack("<4sIQ", magic, 0xFF, len(table)) + table


def _pad(buf: bytearray, align: int) -> None:
    rem = (-len(buf)) % align
    if rem:
        buf.extend(bytes(rem))


def build_cpk(
    files: dict[str, bytes],
    *,
    dedup: bool = True,
    with_itoc: bool = True,
    align: int = 16,
    masked: bool = True,
) -> bytes:
    """Inazuma Eleven düzeninde (`TOC` + `ITOC` + `Align=16` + yinelenen ofsetler + `ETOC`) küçük CPK."""
    toc_offset = 0x800
    names = list(files)
    toc_cols = [
        ("DirName", "str"),
        ("FileName", "str"),
        ("FileSize", "u32"),
        ("ExtractSize", "u32"),
        ("FileOffset", "u64"),
        ("ID", "u32"),
    ]

    def toc_rows(offsets: dict[str, int]) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for i, m in enumerate(names):
            folder, _, fname = m.rpartition("/")
            raw = files[m]
            rows.append(
                {
                    "DirName": folder,
                    "FileName": fname,
                    "FileSize": len(raw),
                    "ExtractSize": len(raw),
                    "FileOffset": offsets[m],
                    "ID": i,
                }
            )
        return rows

    toc_dummy = _chunk(b"TOC ", _build_utf("CpkTocInfo", toc_cols, toc_rows(dict.fromkeys(names, 0)), masked=masked))
    itoc_offset: int | None = None
    itoc_chunk = b""
    if with_itoc:
        itoc_offset = toc_offset + len(toc_dummy)
        itoc_offset += (-itoc_offset) % align
        itoc_rows: list[dict[str, object]] = [{"ID": i, "TocIndex": i} for i in range(len(names))]
        itoc_chunk = _chunk(
            b"ITOC",
            _build_utf("CpkExtendId", [("ID", "s32"), ("TocIndex", "s32")], itoc_rows, masked=masked),
        )
        content_offset = itoc_offset + len(itoc_chunk)
    else:
        content_offset = toc_offset + len(toc_dummy)
    content_offset += (-content_offset) % align

    content = bytearray()
    offsets: dict[str, int] = {}
    seen_blobs: dict[bytes, int] = {}
    for m in names:
        raw = files[m]
        if dedup and raw in seen_blobs:
            offsets[m] = seen_blobs[raw]
            continue
        pos = content_offset + len(content)
        rem = (-pos) % align
        if rem:
            content.extend(bytes(rem))
            pos += rem
        rel = pos - toc_offset
        offsets[m] = rel
        if dedup:
            seen_blobs[raw] = rel
        content.extend(raw)

    etoc_offset = content_offset + len(content)
    etoc_offset += (-etoc_offset) % align

    hdr_cols = [
        ("TocOffset", "u64"),
        ("TocSize", "u64"),
        ("ContentOffset", "u64"),
        ("ContentSize", "u64"),
        ("EtocOffset", "u64"),
        ("ItocOffset", "u64"),
        ("ItocSize", "u64"),
        ("EnabledPackedSize", "u64"),
        ("EnabledDataSize", "u64"),
        ("Files", "u32"),
        ("Align", "u16"),
        ("CpkMode", "u32"),
    ]
    hdr_row: dict[str, object] = {
        "TocOffset": toc_offset,
        "TocSize": len(toc_dummy) - 16,
        "ContentOffset": content_offset,
        "ContentSize": etoc_offset - content_offset,
        "EtocOffset": etoc_offset,
        "ItocOffset": itoc_offset,
        "ItocSize": (len(itoc_chunk) - 16) if with_itoc else None,
        "EnabledPackedSize": sum(len(files[m]) for m in names),
        "EnabledDataSize": sum(len(files[m]) for m in names),
        "Files": len(names),
        "Align": align,
        "CpkMode": 2 if with_itoc else 1,
    }

    out = bytearray(_chunk(b"CPK ", _build_utf("CpkHeader", hdr_cols, [hdr_row], masked=masked)))
    _pad(out, toc_offset)
    assert len(out) == toc_offset
    out.extend(_chunk(b"TOC ", _build_utf("CpkTocInfo", toc_cols, toc_rows(offsets), masked=masked)))
    if with_itoc:
        assert itoc_offset is not None
        _pad(out, align)
        assert len(out) == itoc_offset
        out.extend(itoc_chunk)
    _pad(out, align)
    assert len(out) == content_offset
    out.extend(content)
    _pad(out, align)
    assert len(out) == etoc_offset
    etoc_rows: list[dict[str, object]] = [{"LocalDir": m.rpartition("/")[0]} for m in names]
    out.extend(_chunk(b"ETOC", _build_utf("CpkEtocInfo", [("LocalDir", "str")], etoc_rows, masked=masked)))
    return bytes(out)
