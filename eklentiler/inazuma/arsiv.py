"""Inazuma Eleven: Victory Road metin CPK arşivi okuyucusu ve yeniden kurucusu.

- Metinler ``data/packs/ef8937b0b455c4978123aab7acccdf13.cpk`` içindedir.
- Bu arşiv ``CpkMode=2`` (`TOC` + `ITOC` (`CpkExtendId`: yalnızca `ID` ve `TocIndex`) + `ETOC`)
  ve ``Align=16`` kullanır; 4.413 üye aynı `(offset, size)` bloğunu paylaşır.
- Yeniden kurmada değişmeyen ortak bloklar paylaşımı korunur (değişiklik yoksa çıktı orijinalle
  bayt bayt aynıdır), değişen üyeler sıkıştırılmadan kendi bloklarına yazılır, `ITOC` ve `ETOC`
  korunur ve ``data/cpk_list.cfg.bin`` içindeki sıkıştırılmamış boyutlar yerinde güncellenir.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

from nxceviri.core.archives.cpk import MAGIC, CpkFile, UtfTable
from nxceviri.core.formats.base import FormatError, GameFiles, MemberArchive

from . import cpk_list, layla

TEXT_CPK_SUFFIX = "ef8937b0b455c4978123aab7acccdf13.cpk"
CPK_LIST_PATH = "data/cpk_list.cfg.bin"
_CHUNK = struct.Struct("<4sIQ")
_UTF_HEAD = struct.Struct(">IIIIHHI")
_TOC_OFFSET = 0x800

#: `resim.apply` tarafından tek pakete (`tr_grafik.cpk`) taşınan dosyaların `cpk_list.cfg.bin` yönlendirmeleri.
_pending_redirects: dict[str, tuple[str, int]] = {}


def set_pack_redirects(redirects: Mapping[str, tuple[str, int]]) -> None:
    """Sonraki `InazumaCpkFormat.rebuild` çağrısında `cpk_list.cfg.bin`'e uygulanacak yönlendirmeleri kaydeder."""
    _pending_redirects.clear()
    _pending_redirects.update(redirects)


def consume_pack_redirects() -> dict[str, tuple[str, int]]:
    """Bekleyen paket yönlendirmelerini alır ve temizler."""
    out = dict(_pending_redirects)
    _pending_redirects.clear()
    return out


def _build_utf_table(
    table_name: str,
    columns: list[tuple[str, int, int, object]],
    rows: list[tuple[object, ...]],
) -> bytes:
    """Maskelenmemiş `@UTF` tablosu kurar (`columns`: `(ad, depolama, tür, sabit_değer)`)."""
    str_pool = bytearray(b"<NULL>\x00")
    str_cache: dict[str, int] = {"<NULL>": 0}

    def intern(text: str) -> int:
        off = str_cache.get(text)
        if off is None:
            off = len(str_pool)
            str_pool.extend(text.encode("utf-8") + b"\x00")
            str_cache[text] = off
        return off

    name_off = intern(table_name)
    col_defs = bytearray()
    row_len = 0
    fmt_map = {0: ">B", 2: ">H", 4: ">I", 5: ">i", 6: ">Q"}
    for col_name, storage, kind, const_val in columns:
        col_defs.append(storage | kind)
        col_defs.extend(struct.pack(">I", intern(col_name)))
        if storage == 0x30:
            if kind == 0x0A:
                assert isinstance(const_val, str)
                col_defs.extend(struct.pack(">I", intern(const_val)))
            else:
                assert isinstance(const_val, int)
                col_defs.extend(struct.pack(fmt_map[kind], const_val))
        elif storage == 0x50:
            row_len += 4 if kind == 0x0A else struct.calcsize(fmt_map[kind])

    rows_buf = bytearray()
    for row in rows:
        for (_, storage, kind, _), val in zip(columns, row, strict=True):
            if storage != 0x50:
                continue
            if kind == 0x0A:
                assert isinstance(val, str)
                rows_buf.extend(struct.pack(">I", intern(val)))
            else:
                assert isinstance(val, int)
                rows_buf.extend(struct.pack(fmt_map[kind], val))

    rows_off = _UTF_HEAD.size + len(col_defs)
    str_off = rows_off + len(rows_buf)
    data_off = str_off + len(str_pool)
    body = (
        _UTF_HEAD.pack(rows_off, str_off, data_off, name_off, len(columns), row_len, len(rows))
        + bytes(col_defs)
        + bytes(rows_buf)
        + bytes(str_pool)
    )
    return b"@UTF" + struct.pack(">I", len(body)) + body


def build_simple_cpk(members: Mapping[str, bytes], *, align: int = 16) -> bytes:
    """Verilen üyelerden oyunun yerel `CpkMode=2` (`CPK ` + `TOC ` + `ITOC` + `ETOC`, `Align=16`) CPK arşivini kurar."""
    if not members:
        raise FormatError("Boş CPK arşivi oluşturulamaz.")
    if align <= 0:
        raise FormatError(f"Geçersiz CPK hizalama değeri: {align}")

    # (DirName, FileName) sırasına göre sırala (Sorted=1)
    ordered: list[tuple[str, str, bytes]] = []
    for vpath, blob in members.items():
        if "/" in vpath:
            dname, fname = vpath.rsplit("/", 1)
        else:
            dname, fname = "", vpath
        ordered.append((dname, fname, blob))
    ordered.sort(key=lambda item: (item[0], item[1]))

    toc_cols: list[tuple[str, int, int, object]] = [
        ("DirName", 0x50, 0x0A, None),
        ("FileName", 0x50, 0x0A, None),
        ("FileSize", 0x50, 0x04, None),
        ("ExtractSize", 0x50, 0x04, None),
        ("FileOffset", 0x50, 0x06, None),
        ("ID", 0x50, 0x04, None),
        ("UserString", 0x30, 0x0A, "<NULL>"),
    ]
    itoc_cols: list[tuple[str, int, int, object]] = [
        ("ID", 0x50, 0x05, None),
        ("TocIndex", 0x50, 0x05, None),
    ]
    etoc_cols: list[tuple[str, int, int, object]] = [
        ("UpdateDateTime", 0x30, 0x06, 0),
        ("LocalDir", 0x50, 0x0A, None),
    ]

    # İlk geçişte TOC boyutunu hesaplamak için geçici ofsetlerle kur
    dummy_rows: list[tuple[object, ...]] = [
        (dname, fname, len(blob), len(blob), 0, idx, None) for idx, (dname, fname, blob) in enumerate(ordered)
    ]
    toc_utf_dummy = _build_utf_table("CpkTocInfo", toc_cols, dummy_rows)
    toc_len = len(toc_utf_dummy)
    toc_chunk_end = _TOC_OFFSET + _CHUNK.size + toc_len
    itoc_offset = toc_chunk_end + ((-toc_chunk_end) % align)

    itoc_rows: list[tuple[object, ...]] = [(idx, idx) for idx in range(len(ordered))]
    itoc_utf = _build_utf_table("CpkExtendId", itoc_cols, itoc_rows)
    itoc_chunk = _CHUNK.pack(b"ITOC", 0xFF, len(itoc_utf)) + itoc_utf
    itoc_chunk_end = itoc_offset + len(itoc_chunk)
    content_offset = itoc_chunk_end + ((-itoc_chunk_end) % align)

    # Gerçek üye ofsetlerini (TOC başlangıcı 0x800'e göre) hesapla
    cur = content_offset
    toc_rows: list[tuple[object, ...]] = []
    content_buf = bytearray()
    total_size = 0
    for idx, (dname, fname, blob) in enumerate(ordered):
        pad = (-cur) % align
        if pad:
            content_buf.extend(bytes(pad))
            cur += pad
        rel_off = cur - _TOC_OFFSET
        toc_rows.append((dname, fname, len(blob), len(blob), rel_off, idx, None))
        content_buf.extend(blob)
        cur += len(blob)
        total_size += len(blob)

    toc_utf = _build_utf_table("CpkTocInfo", toc_cols, toc_rows)
    assert len(toc_utf) == toc_len

    pad_after_content = (-cur) % align
    if pad_after_content:
        content_buf.extend(bytes(pad_after_content))
        cur += pad_after_content
    content_size = len(content_buf)
    etoc_offset = cur

    etoc_rows: list[tuple[object, ...]] = [(None, dname) for dname, _fname, _blob in ordered]
    etoc_rows.append((None, ""))
    etoc_utf = _build_utf_table("CpkEtocInfo", etoc_cols, etoc_rows)
    etoc_chunk = _CHUNK.pack(b"ETOC", 0xFF, len(etoc_utf)) + etoc_utf

    hdr_cols: list[tuple[str, int, int, object]] = [
        ("UpdateDateTime", 0x50, 0x06, None),
        ("ContentOffset", 0x50, 0x06, None),
        ("ContentSize", 0x50, 0x06, None),
        ("TocOffset", 0x50, 0x06, None),
        ("TocSize", 0x50, 0x06, None),
        ("EtocOffset", 0x50, 0x06, None),
        ("EtocSize", 0x50, 0x06, None),
        ("ItocOffset", 0x50, 0x06, None),
        ("ItocSize", 0x50, 0x06, None),
        ("EnabledPackedSize", 0x50, 0x06, None),
        ("EnabledDataSize", 0x50, 0x06, None),
        ("Files", 0x50, 0x04, None),
        ("Groups", 0x50, 0x04, None),
        ("Attrs", 0x50, 0x04, None),
        ("Version", 0x50, 0x02, None),
        ("Revision", 0x50, 0x02, None),
        ("Align", 0x50, 0x02, None),
        ("Sorted", 0x50, 0x02, None),
        ("EnableFileName", 0x50, 0x02, None),
        ("EID", 0x50, 0x02, None),
        ("CpkMode", 0x50, 0x04, None),
        ("Tvers", 0x50, 0x0A, None),
        ("Codec", 0x50, 0x04, None),
        ("DpkItoc", 0x50, 0x04, None),
        ("EnableTocCrc", 0x50, 0x02, None),
        ("EnableFileCrc", 0x50, 0x02, None),
        ("CrcMode", 0x50, 0x04, None),
        ("AlignHighBit", 0x50, 0x02, None),
    ]
    hdr_row: tuple[object, ...] = (
        0,
        content_offset,
        content_size,
        _TOC_OFFSET,
        toc_len,
        etoc_offset,
        len(etoc_utf),
        itoc_offset,
        len(itoc_utf),
        total_size,
        total_size,
        len(ordered),
        0,
        0,
        7,
        15,
        align,
        1,
        1,
        1,
        2,
        "CPKMC2.51.00, DLL0.00.00",
        0,
        0,
        0,
        0,
        0,
        0,
    )
    hdr_utf = _build_utf_table("CpkHeader", hdr_cols, [hdr_row])
    hdr_chunk = _CHUNK.pack(MAGIC, 0xFF, len(hdr_utf)) + hdr_utf
    if len(hdr_chunk) > _TOC_OFFSET:
        raise FormatError("CPK başlığı 0x800 sınırını aştı.")

    out = bytearray(hdr_chunk)
    out.extend(bytes(_TOC_OFFSET - len(out)))
    out.extend(_CHUNK.pack(b"TOC ", 0xFF, len(toc_utf)))
    out.extend(toc_utf)
    out.extend(bytes(itoc_offset - len(out)))
    out.extend(itoc_chunk)
    out.extend(bytes(content_offset - len(out)))
    out.extend(content_buf)
    out.extend(etoc_chunk)
    return bytes(out)


def is_en_text_member(name: str) -> bool:
    """Yalnızca İngilizce `.cfg.bin` metin üyeleri tarama ve doğrulamada listelenir."""
    low = name.lower()
    return low.startswith("data/common/text/en/") and low.endswith(".cfg.bin")


class InazumaCpkArchive:
    """Açılmış Inazuma Eleven metin CPK arşivi (`MemberArchive`)."""

    def __init__(self, cpk_file: CpkFile) -> None:
        self._cpk = cpk_file

    def members(self) -> Mapping[str, int]:
        return {name: entry.extract_size for name, entry in self._cpk.entries.items() if is_en_text_member(name)}

    def read(self, member: str) -> bytes:
        try:
            return self._cpk.read(member)
        except Exception as exc:
            raise FormatError(f"CPK içindeki '{member}' okunamadı: {exc}") from None


def rebuild_cpk_preserving_dedup(
    cf: CpkFile,
    changes: Mapping[str, bytes],
    *,
    compress: bool = False,
) -> bytes:
    """CPK arşivini değişmeyen yinelenen blokları ve `ITOC`/`ETOC` yapısını koruyarak yeniden kurar.

    ``compress=True`` verildiğinde değişen üyeler `CRILAYLA` ile sıkıştırılır (daha küçükse).
    """
    if not changes:
        return cf.storage.read_all()

    unknown = [m for m in changes if m not in cf.entries]
    if unknown:
        raise FormatError(f"CPK içinde olmayan üyeler yazılmak istendi: {', '.join(unknown[:3])}")

    h = cf.header
    align_val = h.get(0, "Align")
    align = align_val if isinstance(align_val, int) and align_val > 0 else 1
    etoc = h.get(0, "EtocOffset")

    # Tüm üyeleri orijinal ofset, ardından TOC satır sırasına göre sırala
    order = sorted(cf.entries.values(), key=lambda e: (e.offset, e.row))
    old_end = max((e.offset + e.size for e in order), default=cf.content_offset)

    out = bytearray(cf.storage.read(0, cf.content_offset))
    toc = UtfTable(cf.toc.to_bytes(), cf.name)
    header = UtfTable(cf.header.to_bytes(), cf.name)

    # Değişmeyen paylaşılan bloklar: (eski_ofset, eski_boyut) -> yeni göreli ofset (cf._base'e göre)
    reused_block: dict[tuple[int, int], int] = {}
    packed = 0
    data_size = 0

    for entry in order:
        blob = changes.get(entry.name)
        if blob is None:
            key = (entry.offset, entry.size)
            rel_off = reused_block.get(key)
            if rel_off is None:
                pad = (-len(out)) % align
                if pad:
                    out.extend(bytes(pad))
                rel_off = len(out) - cf._base
                reused_block[key] = rel_off
                out.extend(cf.storage.read(entry.offset, entry.size))
            toc.set(entry.row, "FileOffset", rel_off)
            toc.set(entry.row, "FileSize", entry.size)
            toc.set(entry.row, "ExtractSize", entry.extract_size)
            packed += entry.extract_size
            data_size += entry.size
        else:
            pad = (-len(out)) % align
            if pad:
                out.extend(bytes(pad))
            rel_off = len(out) - cf._base
            stored = layla.compress_layla(blob) if compress else blob
            out.extend(stored)
            toc.set(entry.row, "FileOffset", rel_off)
            toc.set(entry.row, "FileSize", len(stored))
            toc.set(entry.row, "ExtractSize", len(blob))
            packed += len(blob)
            data_size += len(stored)

    new_end = len(out)
    tail_start = old_end
    if isinstance(etoc, int) and etoc:
        gap = etoc - (old_end + (-old_end) % align)
        pad_etoc = (-len(out)) % align + max(gap, 0)
        if pad_etoc:
            out.extend(bytes(pad_etoc))
        header.set(0, "EtocOffset", len(out))
        header.set(0, "ContentSize", len(out) - cf.content_offset)
        tail_start = etoc
    elif h.get(0, "ContentSize") is not None:
        header.set(0, "ContentSize", new_end - cf.content_offset)

    if h.get(0, "EnabledPackedSize") is not None:
        header.set(0, "EnabledPackedSize", packed)
    if h.get(0, "EnabledDataSize") is not None:
        header.set(0, "EnabledDataSize", data_size)

    if tail_start < cf.storage.size:
        out.extend(cf.storage.read(tail_start, cf.storage.size - tail_start))

    header_bytes = header.to_bytes()
    toc_bytes = toc.to_bytes()
    out[_CHUNK.size : _CHUNK.size + len(header_bytes)] = header_bytes
    toc_start = cf.toc_offset + _CHUNK.size
    out[toc_start : toc_start + len(toc_bytes)] = toc_bytes
    return bytes(out)


class InazumaCpkFormat:
    """Inazuma Eleven: Victory Road metin CPK arşivi (`ArchiveFormat`)."""

    name = "inazuma_cpk"
    label = "Inazuma Eleven CPK metin arşivi"
    suffixes: tuple[str, ...] = (".cpk",)

    def detect(self, path: str, head: bytes) -> bool:
        return path.lower().endswith(TEXT_CPK_SUFFIX) and head.startswith(MAGIC)

    def open(self, game: GameFiles, path: str) -> MemberArchive:
        try:
            cf = CpkFile(game.open(path), path)  # type: ignore[arg-type]
        except Exception as exc:
            raise FormatError(f"'{path}' CPK arşivi açılamadı: {exc}") from None
        return InazumaCpkArchive(cf)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: GameFiles) -> Mapping[str, bytes]:
        if not changes:
            return {}
        built: dict[str, bytes] = {}
        new_sizes: dict[str, int] = {}
        for archive_path, member_changes in sorted(changes.items()):
            if not member_changes:
                continue
            try:
                cf = CpkFile(game.open(archive_path), archive_path)  # type: ignore[arg-type]
            except Exception as exc:
                raise FormatError(f"'{archive_path}' yeniden kurmak için açılamadı: {exc}") from None
            built[archive_path] = rebuild_cpk_preserving_dedup(cf, member_changes)
            for member, blob in member_changes.items():
                new_sizes[member] = len(blob)

        if not built:
            return {}

        if CPK_LIST_PATH not in game.files:
            raise FormatError(
                f"Oyunda '{CPK_LIST_PATH}' bulunamadı.",
                "cpk_list.cfg.bin güncellenmeden mod oyun tarafından yüklenemez.",
            )
        raw_list = game.open(CPK_LIST_PATH).read_all()
        redirects = consume_pack_redirects()
        built[CPK_LIST_PATH] = cpk_list.patch_entries(raw_list, sizes=new_sizes, redirects=redirects or None)
        return built
