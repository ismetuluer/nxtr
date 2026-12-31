"""Unicorn Overlord için yeni üye ekleme destekli CPK arşiv biçimi.

Yerleşik `nxceviri.core.archives.cpk.CpkFile` yalnızca arşivde zaten bulunan üyeleri
günceller. Unicorn Overlord'da `Unicorn_US.CPK` üst katman (override) arşivi olarak
çalışır: içine yeni `Font_4K/*.ftx`, `GUI/*.ftx` veya `Help/*.ftx` üyeleri eklendiğinde
oyun bunları 2,9 GB'lık `Unicorn.CPK`'ya dokunmadan yükler.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.archives.cpk import (
    LAYLA_MAGIC,
    MAGIC,
    MAX_REBUILD,
    SUFFIX,
    UTF_MAGIC,
    CpkFile,
    UtfTable,
    is_cpk,
)
from nxceviri.core.formats.base import FormatError

_CHUNK = struct.Struct("<4sIQ")
_UTF_HEAD = struct.Struct(">IIIIHHI")
_STORAGE_MASK = 0xF0
_TYPE_MASK = 0x0F
_ZERO, _CONSTANT, _PER_ROW = 0x10, 0x30, 0x50
_FORMATS = {0: ">B", 1: ">b", 2: ">H", 3: ">h", 4: ">I", 5: ">i", 6: ">Q", 7: ">q", 8: ">f", 9: ">d"}
_TYPE_STRING, _TYPE_DATA = 0x0A, 0x0B


def _mask(data: bytes) -> bytes:
    out = bytearray(data)
    m = 0x655F
    for i in range(len(out)):
        out[i] ^= m & 0xFF
        m = (m * 0x4115) & 0xFFFFFFFF
    return bytes(out)


def _rebuild_utf_table(template: UtfTable, rows: list[dict[str, object]]) -> bytes:
    """Orijinal @UTF sütun şemasını koruyarak yeni satırlarla @UTF tablosu üretir."""
    str_pool = bytearray(b"<NULL>\0")
    str_cache: dict[str, int] = {"": 0}
    data_pool = bytearray()

    def add_str(val: object) -> int:
        s = "" if val is None else str(val)
        if s in str_cache:
            return str_cache[s]
        off = len(str_pool)
        str_pool.extend(s.encode("utf-8") + b"\0")
        str_cache[s] = off
        return off

    def add_data(val: object) -> tuple[int, int]:
        raw = val if isinstance(val, (bytes, bytearray)) else b""
        off = len(data_pool)
        data_pool.extend(raw)
        return off, len(raw)

    name_off = add_str(template.name)
    col_defs = bytearray()
    row_len = 0
    for col in template.columns:
        col_defs += struct.pack(">BI", col.storage | col.type, add_str(col.name))
        if col.storage == _CONSTANT:
            if col.type in _FORMATS:
                col_defs += struct.pack(_FORMATS[col.type], col.constant)
            elif col.type == _TYPE_STRING:
                col_defs += struct.pack(">I", add_str(col.constant))
            elif col.type == _TYPE_DATA:
                off, length = add_data(col.constant)
                col_defs += struct.pack(">II", off, length)
        elif col.storage == _PER_ROW:
            if col.type in _FORMATS:
                row_len += struct.calcsize(_FORMATS[col.type])
            elif col.type == _TYPE_STRING:
                row_len += 4
            elif col.type == _TYPE_DATA:
                row_len += 8

    row_bytes = bytearray()
    for row in rows:
        for col in template.columns:
            if col.storage != _PER_ROW:
                continue
            val = row.get(col.name)
            if col.type in _FORMATS:
                row_bytes += struct.pack(_FORMATS[col.type], 0 if val is None else val)
            elif col.type == _TYPE_STRING:
                row_bytes += struct.pack(">I", add_str(val))
            elif col.type == _TYPE_DATA:
                off, length = add_data(val)
                row_bytes += struct.pack(">II", off, length)

    rows_off = _UTF_HEAD.size + len(col_defs)
    str_off = rows_off + len(row_bytes)
    data_off = str_off + len(str_pool)
    head = _UTF_HEAD.pack(rows_off, str_off, data_off, name_off, len(template.columns), row_len, len(rows))
    body = head + bytes(col_defs) + bytes(row_bytes) + bytes(str_pool) + bytes(data_pool)
    table = UTF_MAGIC + struct.pack(">I", len(body)) + body
    return _mask(table) if template.masked else table


def rebuild_cpk_with_additions(cpk: CpkFile, changes: Mapping[str, bytes]) -> bytes:
    """Mevcut üyeleri günceller, arşivde olmayan yeni üyeleri TOC'a ekleyerek CPK'yı yeniden kurar."""
    new_members = [m for m in changes if m not in cpk.entries]
    if not new_members:
        return cpk.rebuild(dict(changes))

    if cpk.storage.size > MAX_REBUILD:
        raise FormatError(f"{cpk.name} çok büyük ({cpk.storage.size / 1024**3:.1f} GB); yeniden yazılamaz.")

    h = cpk.header
    align = h.get(0, "Align")
    align = align if isinstance(align, int) and align > 0 else 2048

    # Mevcut ve yeni üyeleri birleştirip ASCII (büyük/küçük harf duyarlı) alfabetik sırala:
    # Oyun CPK TOC'unda ikili arama (binary search) yaptığından sıralama bozulursa yeni
    # üyeler (Font_4K/*.ftx) ve sonlardaki üyeler (MsgSheet/UcSysMsg.fms) bulunamaz.
    combined: list[tuple[str, dict[str, object], bytes, int]] = []
    for entry in cpk.entries.values():
        row_dict: dict[str, object] = {col.name: cpk.toc.get(entry.row, col.name) for col in cpk.toc.columns}
        if entry.name in changes:
            blob = changes[entry.name]
            extract = len(blob)
        else:
            blob = cpk.storage.read(entry.offset, entry.size)
            extract = entry.extract_size
        combined.append((entry.name, row_dict, blob, extract))

    for member in new_members:
        blob = changes[member]
        folder, _, fname = member.rpartition("/")
        row_dict = {col.name: (col.constant if col.storage == _CONSTANT else 0) for col in cpk.toc.columns}
        row_dict["DirName"] = folder
        row_dict["FileName"] = fname
        row_dict["FileSize"] = len(blob)
        row_dict["ExtractSize"] = len(blob)
        row_dict["FileOffset"] = 0
        combined.append((member, row_dict, blob, len(blob)))

    combined.sort(key=lambda item: (str(item[1].get("DirName") or ""), str(item[1].get("FileName") or "")))

    rows: list[dict[str, object]] = []
    blobs: list[tuple[bytes, int]] = []  # (disk_bytes, extract_size)
    for new_id, (_name, row_dict, blob, extract) in enumerate(combined):
        if "ID" in row_dict:
            row_dict["ID"] = new_id
        rows.append(row_dict)
        blobs.append((blob, extract))

    # Önce TOC boyutunu hesaplamak için taslak TOC üret
    toc_offset = max(cpk.toc_offset, align)
    draft_toc_utf = _rebuild_utf_table(cpk.toc, rows)
    toc_chunk_len = _CHUNK.size + len(draft_toc_utf)

    # İçerik başlangıcı: TOC sonrasındaki ilk align sınırı
    content_offset = toc_offset + toc_chunk_len
    if content_offset % align:
        content_offset += align - (content_offset % align)
    base_off = min(toc_offset, content_offset)

    # İçerikleri yerleştir ve ofsetleri doldur
    content = bytearray()
    packed = 0
    data_size = 0
    for row_dict, (blob, extract) in zip(rows, blobs, strict=True):
        pad = (-len(content)) % align
        content += bytes(pad)
        row_dict["FileOffset"] = (content_offset + len(content)) - base_off
        row_dict["FileSize"] = len(blob)
        row_dict["ExtractSize"] = extract
        content += blob
        packed += extract
        data_size += len(blob)

    final_toc_utf = _rebuild_utf_table(cpk.toc, rows)
    if len(final_toc_utf) != len(draft_toc_utf):
        raise FormatError(f"{cpk.name}: TOC boyutu beklenmedik biçimde değişti.")
    toc_chunk = _CHUNK.pack(b"TOC ", 0, len(final_toc_utf)) + final_toc_utf

    # ETOC (varsa orijinal sütun şemasıyla yeni satır sayısına uyarla veya sıfırla)
    etoc_off = h.get(0, "EtocOffset")
    etoc_chunk = b""
    new_etoc_offset = 0
    if isinstance(etoc_off, int) and etoc_off > 0 and etoc_off + _CHUNK.size <= cpk.storage.size:
        # ETOC'u yeni dosya sayısına uygun boş tarihlerle yeniden kurmak yerine,
        # oyun ETOC'u opsiyonel saydığı için EtocOffset=0 ve EtocSize=0 bırakmak
        # (CryPakTools/YACpkTool standardı) en güvenlisidir.
        new_etoc_offset = 0

    header_row = {col.name: h.get(0, col.name) for col in h.columns}
    header_row["TocOffset"] = toc_offset
    header_row["TocSize"] = len(toc_chunk)
    header_row["ContentOffset"] = content_offset
    header_row["ContentSize"] = len(content)
    if "Files" in header_row:
        header_row["Files"] = len(rows)
    if "EnabledPackedSize" in header_row:
        header_row["EnabledPackedSize"] = packed
    if "EnabledDataSize" in header_row:
        header_row["EnabledDataSize"] = data_size
    if "EtocOffset" in header_row:
        header_row["EtocOffset"] = new_etoc_offset
    if "EtocSize" in header_row:
        header_row["EtocSize"] = len(etoc_chunk)

    final_hdr_utf = _rebuild_utf_table(h, [header_row])
    hdr_chunk = _CHUNK.pack(MAGIC, 0, len(final_hdr_utf)) + final_hdr_utf
    if len(hdr_chunk) > toc_offset:
        raise FormatError(f"{cpk.name}: CPK başlığı TOC ofsetini aşıyor.")

    out = bytearray(content_offset)
    out[0 : len(hdr_chunk)] = hdr_chunk
    out[toc_offset : toc_offset + len(toc_chunk)] = toc_chunk
    out += content
    return bytes(out)


class _CpkReader:
    def __init__(self, cpk: CpkFile) -> None:
        self._cpk = cpk

    def members(self) -> dict[str, int]:
        return {name: entry.extract_size for name, entry in self._cpk.entries.items()}

    def read(self, member: str) -> bytes:
        return self._cpk.read(member)


class UnicornCpkArchive:
    """Unicorn Overlord CPK arşiv biçimi (yeni üye ekleme destekli)."""

    name = "unicorn_cpk"
    label = "Unicorn Overlord CPK arşivi (.cpk)"
    suffixes = (SUFFIX,)

    def detect(self, path: str, head: bytes) -> bool:
        return is_cpk(path, head)

    def open(self, game: object, path: str) -> _CpkReader:
        storage = game.open(path)  # type: ignore[attr-defined]
        return _CpkReader(CpkFile(storage, path))

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: object) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for archive_path, member_changes in changes.items():
            if not member_changes:
                continue
            storage = game.open(archive_path)  # type: ignore[attr-defined]
            cpk = CpkFile(storage, archive_path)
            out[archive_path] = rebuild_cpk_with_additions(cpk, member_changes)
        return out
