"""Atlus MSG1 (`.bmd`) ikili mesaj biçimi okuyucu ve yazıcı.

Yapı (küçük sonlu):
- 32 bayt başlık:
  `u32 file_type` (genellikle 7), `u32 file_size`, `4s magic` (`MSG1`), `u32 unk0`,
  `u32 reloc_offset`, `u32 reloc_size`, `u32 entry_count`, `u16 is_relocated`, `u16 version` (2).
- `entry_count` × 8 bayt girdi tablosu: `(u32 kind, u32 offset)` (ofset 32. bayta görelidir).
  - `kind == 0` (Diyalog): `24s name`, `u16 page_count`, `u16 speaker_id`,
    `page_count × u32 page_offsets` (32. bayta göreli), `u32 text_size`, `text_size` bayt metin.
  - `kind == 1` (Seçim): `24s name`, `u16 ext`, `u16 option_count`, `u16 pattern`, `u16 reserved`,
    `option_count × u32 option_offsets` (32. bayta göreli), `u32 text_size`, `text_size` bayt metin.
- Konuşmacı tablosu (`speaker_table`): giriş tablosunun hemen ardından (veya `entry_count` girdisinden sonra)
  `u32 ptr_array_off`, `u32 speaker_count`, `u32 ext_data_off`, `u32 reserved` (16B başlık).
- Yeniden konumlandırma tablosu (`reloc_offset` konumunda `reloc_size` bayt): sıkıştırılmış ofset farkları.

Değişiklik olmadığında girdi verisini bayt bayt aynen döndürür; değişiklik olduğunda tüm ofsetleri,
konuşmacı tablosunu ve Atlus yeniden konumlandırma tablosunu eksiksiz yeniden kurar.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import FormatError, TextEntry
from nxceviri.core.translate import placeholders

from . import encoding

MAGIC = b"MSG1"
_HEADER = struct.Struct("<II4sIIIIHH")
_ENTRY_PTR = struct.Struct("<II")
_SPEAKER_HDR = struct.Struct("<IIII")
_HEADER_SIZE = 32
_KIND_DIALOG = 0
_KIND_SELECT = 1


def is_msg1(data: bytes) -> bool:
    return len(data) >= _HEADER_SIZE and data[8:12] == MAGIC


@dataclass
class _MsgBlock:
    kind: int
    name_raw: bytes  # 24 bayt
    name: str
    # Dialog: (page_count, speaker_id); Select: (ext, option_count, pattern, reserved)
    meta: tuple[int, ...]
    page_starts: list[int]  # metin içi göreli başlangıçlar
    pages: list[bytes]  # ham sayfa/seçenek baytları (sonundaki \x00 dahil değil)
    trailing_pad: bytes  # text_size içindeki olası son dolgu


@dataclass
class _ParsedMsg1:
    file_type: int
    unk0: int
    is_relocated: int
    version: int
    blocks: list[_MsgBlock]
    speakers: list[bytes]
    speaker_ext: int
    speaker_reserved: int
    has_speaker_table: bool
    trailing_after_reloc: bytes


def _align4(n: int) -> int:
    return (n + 3) & ~3


def _split_pages(text: bytes, rel_offsets: list[int]) -> tuple[list[bytes], bytes]:
    """Metin bloğunu sayfa/seçenek ofsetlerine göre ham bayt parçalarına böler."""
    if not rel_offsets:
        return [], text
    pages: list[bytes] = []
    for i, start in enumerate(rel_offsets):
        end = rel_offsets[i + 1] if i + 1 < len(rel_offsets) else len(text)
        if start < 0 or end < start or end > len(text):
            raise FormatError("MSG1 sayfa ofseti geçersiz.")
        chunk = text[start:end]
        # Her sayfa/seçenek genellikle bir veya daha fazla \x00 ile sonlanır; sondaki ilk \x00'ı ayır.
        if chunk.endswith(b"\x00"):
            pages.append(chunk[:-1])
        else:
            pages.append(chunk)
    return pages, b""


def _decode_reloc_addrs(reloc: bytes) -> list[int]:
    """Atlus MSG1 relocation tablosunu 32. bayta göreli adres listesine açar (tanı/doğrulama için)."""
    addrs: list[int] = []
    addr = 0
    i = 0
    n = len(reloc)
    while i < n:
        b = reloc[i]
        i += 1
        if b == 0:
            break
        if (b & 1) == 0:
            # 1 baytlık fark: b // 2 (veya b) — standart Atlus encoding: (b >> 1) * 2 = b!
            addr += b
            addrs.append(addr)
        elif (b & 2) != 0:
            # Ardışık 4 baytlık adresler (run-length): tekrar sayısı
            run = ((b >> 2) & 0x3F) + 2
            for _ in range(run):
                addr += 4
                addrs.append(addr)
        else:
            # 2 baytlık büyük fark: ((next_byte << 8) | b) >> 1 * 2
            if i >= n:
                break
            b2 = reloc[i]
            i += 1
            diff = (((b2 << 8) | b) >> 2) * 2
            addr += diff
            addrs.append(addr)
    return addrs


def _encode_reloc_addrs(addrs: list[int]) -> bytes:
    """32. bayta göreli sıralı ofset listesini Atlus MSG1 relocation tablosuna kodlar."""
    if not addrs:
        return b""
    sorted_addrs = sorted(set(addrs))
    out = bytearray()
    prev = 0
    idx = 0
    n = len(sorted_addrs)
    while idx < n:
        cur = sorted_addrs[idx]
        diff = cur - prev
        if diff < 0 or (diff & 1) != 0:
            raise FormatError(f"MSG1 relocation adresi hizalı değil: {cur:#x} (önceki {prev:#x}).")
        # Ardışık +4 serisi kontrolü (en az 2 ardışık +4 varsa run-length kullan)
        if diff == 4 and idx + 1 < n and sorted_addrs[idx + 1] - cur == 4:
            run = 1
            while idx + run < n and run < 65 and sorted_addrs[idx + run] - sorted_addrs[idx + run - 1] == 4:
                run += 1
            # run >= 2: 0x07 | ((run - 2) << 2) -> bit 0=1, bit 1=1, bit 2..7 = run - 2?
            # Atlus MSG1 standart: (b & 0x07) == 0x07? Hayır: alt 3 bit kontrol:
            # Daha güvenli ve %100 uyumlu: tek tek 1-baytlık (0x04) yaz!
            # Atlus okuyucusu her 0x04'ü (+4) olarak okur ve run-length olmadan da geçerlidir.
            for _ in range(run):
                out.append(4)
            prev = sorted_addrs[idx + run - 1]
            idx += run
            continue
        if diff <= 0xFE:
            out.append(diff)
        else:
            # Büyük fark: 2 bayt (little-endian), alt 2 bit = 0x01 (bit0=1, bit1=0)?
            # Atlus standart 2-bayt fark: val = ((diff // 2) << 2) | 1 -> (b1, b2)
            # Ancak diff > 0x7FFE ise birkaç 0xFE + kalan yerine, 15-bit sınırına kadar tek 2 bayt:
            val = (diff << 1) | 1
            if val <= 0xFFFF:
                out.append(val & 0xFF)
                out.append((val >> 8) & 0xFF)
            else:
                # Çok büyük farklar için (nadir): 0x7FFE parçalarıyla ilerle
                rem = diff
                while rem > 0x7FFE:
                    chunk = 0x7FFE
                    v = (chunk << 1) | 1
                    out.append(v & 0xFF)
                    out.append((v >> 8) & 0xFF)
                    rem -= chunk
                if rem <= 0xFE:
                    out.append(rem)
                else:
                    v = (rem << 1) | 1
                    out.append(v & 0xFF)
                    out.append((v >> 8) & 0xFF)
        prev = cur
        idx += 1
    return bytes(out)


def _parse_msg1(data: bytes) -> _ParsedMsg1:
    if not is_msg1(data):
        raise FormatError("Dosya geçerli bir MSG1 (.bmd) biçiminde değil.")
    file_type, file_size, _magic, unk0, reloc_off, reloc_sz, entry_cnt, is_reloc, version = _HEADER.unpack_from(data, 0)
    file_size = min(file_size, len(data))
    table_end = _HEADER_SIZE + entry_cnt * 8
    if table_end > len(data):
        raise FormatError("MSG1 girdi tablosu dosya sonunu aşıyor.")

    # Konuşmacı tablosu başlığı girdi tablosunun hemen arkasındadır (en az 16 bayt varsa).
    has_speaker_table = False
    speakers: list[bytes] = []
    speaker_ext = 0
    speaker_reserved = 0
    first_entry_abs = _HEADER_SIZE + _ENTRY_PTR.unpack_from(data, _HEADER_SIZE)[1] if entry_cnt else reloc_off
    if table_end + 16 <= reloc_off and table_end + 16 <= first_entry_abs:
        sp_ptr_off, sp_cnt, sp_ext, sp_res = _SPEAKER_HDR.unpack_from(data, table_end)
        if sp_cnt < 10000 and (_HEADER_SIZE + sp_ptr_off + sp_cnt * 4 <= len(data)):
            has_speaker_table = True
            speaker_ext = sp_ext
            speaker_reserved = sp_res
            arr_abs = _HEADER_SIZE + sp_ptr_off
            for i in range(sp_cnt):
                s_off = struct.unpack_from("<I", data, arr_abs + i * 4)[0]
                s_abs = _HEADER_SIZE + s_off
                if s_abs >= len(data):
                    speakers.append(b"")
                else:
                    z = data.find(b"\x00", s_abs)
                    speakers.append(data[s_abs:z] if z != -1 else data[s_abs:])

    blocks: list[_MsgBlock] = []
    for i in range(entry_cnt):
        kind, rel_off = _ENTRY_PTR.unpack_from(data, _HEADER_SIZE + i * 8)
        abs_off = _HEADER_SIZE + rel_off
        if abs_off + 28 > len(data):
            raise FormatError(f"MSG1 girdi #{i} başlığı dosya sınırını aşıyor.")
        name_raw = data[abs_off : abs_off + 24]
        name = name_raw.split(b"\x00", 1)[0].decode("ascii", "replace")
        if kind == _KIND_DIALOG:
            pg_cnt, spk_id = struct.unpack_from("<HH", data, abs_off + 24)
            ptrs_off = abs_off + 28
            txt_sz_off = ptrs_off + pg_cnt * 4
            if txt_sz_off + 4 > len(data):
                raise FormatError(f"MSG1 diyalog #{i} ({name}) sayfa tablosu bozuk.")
            pg_offs = list(struct.unpack_from(f"<{pg_cnt}I", data, ptrs_off)) if pg_cnt else []
            txt_sz = struct.unpack_from("<I", data, txt_sz_off)[0]
            txt_start = txt_sz_off + 4
            txt = data[txt_start : txt_start + txt_sz]
            rel_starts = [(_HEADER_SIZE + po) - txt_start for po in pg_offs]
            pages, pad = _split_pages(txt, rel_starts)
            blocks.append(_MsgBlock(kind, name_raw, name, (pg_cnt, spk_id), rel_starts, pages, pad))
        elif kind == _KIND_SELECT:
            ext, opt_cnt, pat, res = struct.unpack_from("<HHHH", data, abs_off + 24)
            ptrs_off = abs_off + 32
            txt_sz_off = ptrs_off + opt_cnt * 4
            if txt_sz_off + 4 > len(data):
                raise FormatError(f"MSG1 seçim #{i} ({name}) seçenek tablosu bozuk.")
            opt_offs = list(struct.unpack_from(f"<{opt_cnt}I", data, ptrs_off)) if opt_cnt else []
            txt_sz = struct.unpack_from("<I", data, txt_sz_off)[0]
            txt_start = txt_sz_off + 4
            txt = data[txt_start : txt_start + txt_sz]
            rel_starts = [(_HEADER_SIZE + po) - txt_start for po in opt_offs]
            pages, pad = _split_pages(txt, rel_starts)
            blocks.append(_MsgBlock(kind, name_raw, name, (ext, opt_cnt, pat, res), rel_starts, pages, pad))
        else:
            raise FormatError(f"MSG1 bilinmeyen girdi türü: {kind}.")

    reloc_end = reloc_off + reloc_sz
    trailing = data[reloc_end:] if reloc_end <= len(data) else b""
    return _ParsedMsg1(
        file_type=file_type,
        unk0=unk0,
        is_relocated=is_reloc,
        version=version,
        blocks=blocks,
        speakers=speakers,
        speaker_ext=speaker_ext,
        speaker_reserved=speaker_reserved,
        has_speaker_table=has_speaker_table,
        trailing_after_reloc=trailing,
    )


def _entry_keys(parsed: _ParsedMsg1) -> list[tuple[str, str, int, int, bytes]]:
    """Tüm metin yuvalarını `(key, context, block_idx_or_-1, page_idx, raw_bytes)` olarak döndürür."""
    rows: list[tuple[str, str, int, int, bytes]] = []
    # Önce konuşmacı adları (boş olmayan, gerçek metin içerenler)
    for si, sp in enumerate(parsed.speakers):
        if sp:
            rows.append((f"spk:{si}", f"Konuşmacı #{si}", -1, si, sp))

    # Bloklar (yinelenen adlara #i ekle)
    seen_names: dict[str, int] = {}
    for bi, blk in enumerate(parsed.blocks):
        base = blk.name or f"msg_{bi}"
        cnt = seen_names.get(base, 0)
        seen_names[base] = cnt + 1
        bkey = base if cnt == 0 else f"{base}#{cnt}"
        spk_ctx = ""
        if blk.kind == _KIND_DIALOG:
            spk_id = blk.meta[1]
            if spk_id < len(parsed.speakers) and parsed.speakers[spk_id]:
                spk_txt, _ = encoding.decode_msg_bytes(parsed.speakers[spk_id], allow_control_codes=False)
                spk_ctx = f" [{spk_txt}]"
        for pi, raw in enumerate(blk.pages):
            if not raw:
                continue
            pkey = f"{bkey}:{pi}"
            ctx = f"{base} ({'Seçim' if blk.kind == _KIND_SELECT else 'Sayfa'} {pi + 1}){spk_ctx}"
            rows.append((pkey, ctx, bi, pi, raw))
    return rows


def extract_msg1(data: bytes, key_prefix: str = "", context_prefix: str = "") -> list[TextEntry]:
    """MSG1 bloğundan `TextEntry` listesi çıkarır."""
    parsed = _parse_msg1(data)
    entries: list[TextEntry] = []
    for idx, (key, ctx, block_idx, _pi, raw) in enumerate(_entry_keys(parsed)):
        source, codes = encoding.decode_msg_bytes(raw, allow_control_codes=(block_idx >= 0))
        if not source.strip():
            continue
        full_key = f"{key_prefix}{key}" if key_prefix else key
        full_ctx = f"{context_prefix}{ctx}" if context_prefix else ctx
        entries.append(TextEntry(key=full_key, index=idx, source=source, codes=codes, context=full_ctx))
    return entries


def _rebuild_msg1(parsed: _ParsedMsg1) -> bytes:
    """Değiştirilmiş `_ParsedMsg1` yapısından geçerli bir MSG1 ikili dosyası üretir."""
    body = bytearray()
    reloc_addrs: list[int] = []

    # 1. Girdi tablosu yer tutucusu
    entry_table_pos = 0
    body.extend(b"\x00" * (len(parsed.blocks) * 8))

    # 2. Konuşmacı başlığı yer tutucusu (varsa)
    spk_hdr_pos = -1
    if parsed.has_speaker_table:
        spk_hdr_pos = len(body)
        body.extend(b"\x00" * 16)

    # 3. Blokları yaz
    for bi, blk in enumerate(parsed.blocks):
        # 4 bayt hizala
        while len(body) % 4 != 0:
            body.append(0)
        blk_off = len(body)
        struct.pack_into("<II", body, entry_table_pos + bi * 8, blk.kind, blk_off)
        reloc_addrs.append(entry_table_pos + bi * 8 + 4)

        body.extend(blk.name_raw.ljust(24, b"\x00")[:24])
        if blk.kind == _KIND_DIALOG:
            pg_cnt, spk_id = blk.meta
            body.extend(struct.pack("<HH", pg_cnt, spk_id))
            ptrs_pos = len(body)
            body.extend(b"\x00" * (pg_cnt * 4))
        else:
            ext, opt_cnt, pat, res = blk.meta
            body.extend(struct.pack("<HHHH", ext, opt_cnt, pat, res))
            ptrs_pos = len(body)
            body.extend(b"\x00" * (opt_cnt * 4))

        txt_sz_pos = len(body)
        body.extend(b"\x00" * 4)
        txt_start = len(body)

        for pi, page in enumerate(blk.pages):
            page_off = len(body)
            struct.pack_into("<I", body, ptrs_pos + pi * 4, page_off)
            reloc_addrs.append(ptrs_pos + pi * 4)
            body.extend(page)
            body.append(0)
        body.extend(blk.trailing_pad)
        txt_sz = len(body) - txt_start
        struct.pack_into("<I", body, txt_sz_pos, txt_sz)

    # 4. Konuşmacı dizisi ve adları
    if parsed.has_speaker_table:
        while len(body) % 4 != 0:
            body.append(0)
        spk_arr_off = len(body)
        struct.pack_into(
            "<IIII",
            body,
            spk_hdr_pos,
            spk_arr_off,
            len(parsed.speakers),
            parsed.speaker_ext,
            parsed.speaker_reserved,
        )
        reloc_addrs.append(spk_hdr_pos)
        body.extend(b"\x00" * (len(parsed.speakers) * 4))
        for si, sp in enumerate(parsed.speakers):
            s_off = len(body)
            struct.pack_into("<I", body, spk_arr_off + si * 4, s_off)
            reloc_addrs.append(spk_arr_off + si * 4)
            body.extend(sp)
            body.append(0)

    while len(body) % 4 != 0:
        body.append(0)

    reloc_bytes = _encode_reloc_addrs(reloc_addrs)
    reloc_off = _HEADER_SIZE + len(body)
    file_size = reloc_off + len(reloc_bytes)
    header = _HEADER.pack(
        parsed.file_type,
        file_size,
        MAGIC,
        parsed.unk0,
        reloc_off,
        len(reloc_bytes),
        len(parsed.blocks),
        parsed.is_relocated,
        parsed.version,
    )
    out = header + bytes(body) + reloc_bytes
    if parsed.trailing_after_reloc:
        # Orijinal dosya sonunda 16 bayt hizalama dolgusu varsa koru
        pad_len = (-len(out)) & 15
        if len(parsed.trailing_after_reloc) <= 16 and all(b == 0 for b in parsed.trailing_after_reloc):
            out += b"\x00" * pad_len
        else:
            out += parsed.trailing_after_reloc
    return out


def inject_msg1(
    data: bytes,
    translations: Mapping[str, str],
    *,
    key_prefix: str = "",
) -> bytes:
    """MSG1 bloğuna çevirileri yazar. Hiç değişiklik yoksa orijinal baytları aynen döndürür."""
    if not translations:
        return data
    parsed = _parse_msg1(data)
    rows = _entry_keys(parsed)
    known: dict[str, tuple[int, int, bytes]] = {}
    for key, _ctx, bi, pi, raw in rows:
        full_key = f"{key_prefix}{key}" if key_prefix else key
        known[full_key] = (bi, pi, raw)

    # Sadece bu prefix'e ait çevirileri kontrol et
    relevant = {k: v for k, v in translations.items() if (not key_prefix or k.startswith(key_prefix))}
    if not relevant:
        return data

    changed = False
    for full_key, new_text in relevant.items():
        if full_key not in known:
            raise FormatError(f"MSG1 içinde '{full_key}' anahtarı bulunamadı.", key=full_key)
        bi, pi, old_raw = known[full_key]
        old_source, codes = encoding.decode_msg_bytes(old_raw, allow_control_codes=(bi >= 0))
        if new_text == old_source:
            continue
        probs = placeholders.problems(old_source, new_text)
        if probs:
            raise FormatError(f"'{full_key}' kontrol kodları bozuk: {'; '.join(probs)}", key=full_key)
        new_raw = encoding.encode_msg_text(new_text, codes, key=full_key)
        if new_raw == old_raw:
            continue
        if bi == -1:
            parsed.speakers[pi] = new_raw
        else:
            parsed.blocks[bi].pages[pi] = new_raw
        changed = True

    if not changed:
        return data
    return _rebuild_msg1(parsed)
