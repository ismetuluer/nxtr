"""GameMaker FORM (IFF, bytecode 17) okuyucu ve yeniden kurucu (`game.win`).

Yalnızca standart kütüphane ve Pillow kullanır; `nxceviri` çekirdeğinden yalnızca `FormatError` alır.
`FONT` ve `TXTR` chunk'larını güncellerken `game.win` içindeki tüm dosya ofseti işaretçilerini
(`GEN8`..`AUDO`) yapısal olarak eksiksiz yeniden konumlandırır.
"""

from __future__ import annotations

import io
import struct
from collections.abc import Mapping
from dataclasses import dataclass

from PIL import Image

from nxceviri.core.formats.base import FormatError

FORM_MAGIC = b"FORM"


@dataclass(frozen=True)
class TpagItem:
    ptr: int
    src_x: int
    src_y: int
    src_w: int
    src_h: int
    tgt_x: int
    tgt_y: int
    tgt_w: int
    tgt_h: int
    bnd_w: int
    bnd_h: int
    tex_id: int


@dataclass(frozen=True)
class TxtrEntry:
    index: int
    ptr: int
    scaled: int
    mips: int
    blob_size: int
    width: int
    height: int
    group_index: int
    blob_ptr: int


@dataclass(frozen=True)
class GlyphRecord:
    code: int
    x: int
    y: int
    w: int
    h: int
    shift: int
    offset: int
    kerning_count: int = 0
    extra: int = 0
    kerning_bytes: bytes = b""


@dataclass
class FontEntry:
    index: int
    ptr: int
    name: str
    display_name: str
    header_prefix: bytes  # ilk 56 bayt (name_ptr..line_height)
    tpag: TpagItem
    tex_id: int
    glyphs: list[GlyphRecord]


@dataclass(frozen=True)
class SpriteFrame:
    sprite_name: str
    frame_index: int
    sprite_w: int
    sprite_h: int
    tpag: TpagItem


@dataclass(frozen=True)
class ParsedGmWin:
    chunks_order: list[str]
    chunks: dict[str, tuple[int, int]]  # tag -> (body_offset, body_size)
    tpag_map: dict[int, TpagItem]
    textures: list[TxtrEntry]


def _u32(data: bytes | bytearray, off: int) -> int:
    return int(struct.unpack_from("<I", data, off)[0])


def _i32(data: bytes | bytearray, off: int) -> int:
    return int(struct.unpack_from("<i", data, off)[0])


def read_strg_string(data: bytes, ptr: int) -> str:
    """`STRG` içindeki null sonlandırmalı UTF-8 dizgeyi okur."""
    if ptr <= 0 or ptr >= len(data):
        return ""
    end = data.find(b"\x00", ptr)
    if end == -1:
        return ""
    return data[ptr:end].decode("utf-8", errors="replace")


def parse_game_win(data: bytes) -> ParsedGmWin:
    """`game.win` FORM IFF yapısını, `TPAG` ve `TXTR` tablolarını çözer."""
    if len(data) < 16 or data[:4] != FORM_MAGIC:
        raise FormatError("game.win geçerli bir GameMaker FORM dosyası değil.")
    total_len = _u32(data, 4)
    end = min(len(data), 8 + total_len)
    pos = 8
    chunks_order: list[str] = []
    chunks: dict[str, tuple[int, int]] = {}
    while pos + 8 <= end:
        tag = data[pos : pos + 4].decode("ascii", errors="replace")
        size = _u32(data, pos + 4)
        chunks_order.append(tag)
        chunks[tag] = (pos + 8, size)
        pos += 8 + size

    for req in ("GEN8", "FONT", "TPAG", "STRG", "TXTR"):
        if req not in chunks:
            raise FormatError(f"game.win içinde zorunlu {req} bölümü bulunamadı.")

    tpag_off, _ = chunks["TPAG"]
    tpag_cnt = _u32(data, tpag_off)
    tpag_map: dict[int, TpagItem] = {}
    for i in range(tpag_cnt):
        p = _u32(data, tpag_off + 4 + i * 4)
        vals = struct.unpack_from("<11H", data, p)
        tpag_map[p] = TpagItem(p, *vals)

    txtr_off, _ = chunks["TXTR"]
    txtr_cnt = _u32(data, txtr_off)
    textures: list[TxtrEntry] = []
    for i in range(txtr_cnt):
        p = _u32(data, txtr_off + 4 + i * 4)
        scaled, mips, bsize, w, h, grp_idx, bptr = struct.unpack_from("<7I", data, p)
        textures.append(TxtrEntry(i, p, scaled, mips, bsize, w, h, grp_idx, bptr))

    return ParsedGmWin(chunks_order, chunks, tpag_map, textures)


def read_texture_image(data: bytes, parsed: ParsedGmWin, tex_id: int) -> Image.Image:
    """Belirtilen `TXTR` sayfasını RGBA `Image` olarak çözer."""
    tx = parsed.textures[tex_id]
    blob = data[tx.blob_ptr : tx.blob_ptr + tx.blob_size]
    if not blob.startswith(b"\x89PNG\r\n\x1a\n"):
        raise FormatError(f"TXTR[{tex_id}] PNG biçiminde değil.")
    return Image.open(io.BytesIO(blob)).convert("RGBA")


def read_fonts(data: bytes, parsed: ParsedGmWin) -> list[FontEntry]:
    """`FONT` bölümündeki tüm yazı tiplerini ve glif kayıtlarını okur."""
    font_off, _ = parsed.chunks["FONT"]
    font_cnt = _u32(data, font_off)
    out: list[FontEntry] = []
    for i in range(font_cnt):
        p = _u32(data, font_off + 4 + i * 4)
        name_ptr = _u32(data, p)
        disp_ptr = _u32(data, p + 4)
        tpag_ptr = _u32(data, p + 28)
        tpag = parsed.tpag_map.get(tpag_ptr)
        if tpag is None:
            raise FormatError(f"FONT[{i}] geçersiz TPAG işaretçisi: 0x{tpag_ptr:X}")
        # GM 2023/2024: glyph_count ofseti 56'dadır (44:asc_off, 48:asc, 52:sdf_spread, 56? hayır:
        # 36:sx, 40:sy, 44:asc_off, 48:asc, 52:line_height? veya 44:asc, 48:sdf, 52:lh -> gc@56)
        gc_off = _find_glyph_count_offset(data, p)
        gc = _u32(data, p + gc_off)
        glyphs: list[GlyphRecord] = []
        for gi in range(gc):
            gp = _u32(data, p + gc_off + 4 + gi * 4)
            code, gx, gy, gw, gh, shift, goff, kcnt, extra = struct.unpack_from("<HHHHHhhHH", data, gp)
            kbytes = data[gp + 18 : gp + 18 + kcnt * 4] if kcnt > 0 else b""
            glyphs.append(GlyphRecord(code, gx, gy, gw, gh, shift, goff, kcnt, extra, kbytes))
        out.append(
            FontEntry(
                index=i,
                ptr=p,
                name=read_strg_string(data, name_ptr),
                display_name=read_strg_string(data, disp_ptr),
                header_prefix=data[p : p + gc_off],
                tpag=tpag,
                tex_id=tpag.tex_id,
                glyphs=glyphs,
            )
        )
    return out


def _find_glyph_count_offset(data: bytes, font_ptr: int) -> int:
    for cand in (56, 52, 60, 48, 44):
        gc = _u32(data, font_ptr + cand)
        if 1 <= gc <= 65536 and _u32(data, font_ptr + cand + 4) == font_ptr + cand + 4 + gc * 4:
            return cand
    return 56


def find_sprite_frames(data: bytes, parsed: ParsedGmWin, wanted: set[str]) -> dict[tuple[str, int], SpriteFrame]:
    """İstenen sprite adlarının TPAG karelerini döndürür."""
    if "SPRT" not in parsed.chunks:
        return {}
    sprt_off, _ = parsed.chunks["SPRT"]
    cnt = _u32(data, sprt_off)
    found: dict[tuple[str, int], SpriteFrame] = {}
    for i in range(cnt):
        p = _u32(data, sprt_off + 4 + i * 4)
        if p == 0:
            continue
        name = read_strg_string(data, _u32(data, p))
        if name not in wanted:
            continue
        w, h = struct.unpack_from("<II", data, p + 4)
        if _i32(data, p + 56) != -1:
            continue
        _, s_type = struct.unpack_from("<II", data, p + 60)
        if s_type != 0:
            continue
        tc = _u32(data, p + 84)
        for fi in range(tc):
            tp_ptr = _u32(data, p + 88 + fi * 4)
            tp = parsed.tpag_map.get(tp_ptr)
            if tp is not None:
                found[(name, fi)] = SpriteFrame(name, fi, w, h, tp)
    return found


def _collect_font_shift_offsets(data: bytes, parsed: ParsedGmWin) -> list[int]:
    """`FONT` büyüdüğünde `font_delta` eklenecek TÜM dosya ofseti işaretçilerini döndürür.

    `FONT` öncesi chunk'larda yalnızca `TPAG`/`STRG` işaretçileri; `FONT` sonrası (`TMLN`..`STRG`)
    chunk'larda ise hem kendi iç işaretçileri hem `TPAG`/`STRG` işaretçileri toplanır.
    `FONT`, `TXTR` ve `AUDO` kendi özel yeniden kurucularıyla güncellenir.
    """
    chunks = parsed.chunks
    font_off, font_sz = chunks["FONT"]
    font_end = font_off + font_sz

    strg_off, _ = chunks["STRG"]
    strg_cnt = _u32(data, strg_off)
    valid_strg = {_u32(data, strg_off + 4 + i * 4) + 4 for i in range(strg_cnt)}

    tpag_off, _ = chunks["TPAG"]
    tpag_cnt = _u32(data, tpag_off)
    valid_tpag = {_u32(data, tpag_off + 4 + i * 4) for i in range(tpag_cnt)}

    offsets: list[int] = []

    def add(off: int) -> None:
        v = _u32(data, off)
        if v >= font_end:
            offsets.append(off)

    # GEN8
    o, _ = chunks["GEN8"]
    for rel in (4, 8, 40, 100):
        if _u32(data, o + rel) in valid_strg:
            add(o + rel)

    # OPTN
    if "OPTN" in chunks:
        o, sz = chunks["OPTN"]
        if sz >= 64:
            ccnt = _u32(data, o + 60)
            for i in range(ccnt):
                if o + 68 + i * 8 + 4 <= o + sz:
                    add(o + 64 + i * 8)
                    add(o + 68 + i * 8)

    # SOND
    if "SOND" in chunks:
        o, _ = chunks["SOND"]
        for i in range(_u32(data, o)):
            p = _u32(data, o + 4 + i * 4)
            if p:
                add(p + 0)
                add(p + 8)
                add(p + 12)

    # AGRP
    if "AGRP" in chunks:
        o, sz = chunks["AGRP"]
        for i in range(_u32(data, o)):
            p = _u32(data, o + 4 + i * 4)
            if p:
                add(p + 0)
                if p + 8 <= o + sz and _u32(data, p + 4) in valid_strg:
                    add(p + 4)

    # SPRT (bitmap + Spine + Sequence)
    if "SPRT" in chunks:
        o, sz = chunks["SPRT"]
        cnt = _u32(data, o)
        ptrs = [_u32(data, o + 4 + i * 4) for i in range(cnt)]
        nz = sorted(p for p in ptrs if p != 0)
        next_map = {nz[k]: (nz[k + 1] if k + 1 < len(nz) else o + sz) for k in range(len(nz))}
        for p in ptrs:
            if p == 0:
                continue
            p_next = next_map[p]
            add(p + 0)
            if _i32(data, p + 56) == -1:
                _, s_type = struct.unpack_from("<II", data, p + 60)
                if s_type in (0, 2):
                    seq_off = _u32(data, p + 76)
                    if s_type == 0 and seq_off != 0 and o <= seq_off < p_next:
                        # Gömülü sekans içindeki STRG işaretçileri (isim + track adları)
                        for scan in range(seq_off, p_next - 3, 4):
                            if _u32(data, scan) in valid_strg:
                                add(scan)
                    tc = _u32(data, p + 84)
                    for k in range(tc):
                        if p + 88 + k * 4 + 4 <= p_next and _u32(data, p + 88 + k * 4) in valid_tpag:
                            add(p + 88 + k * 4)

    # BGND
    if "BGND" in chunks:
        o, _ = chunks["BGND"]
        for i in range(_u32(data, o)):
            p = _u32(data, o + 4 + i * 4)
            if p:
                add(p + 0)
                add(p + 16)

    # PATH
    if "PATH" in chunks:
        o, _ = chunks["PATH"]
        for i in range(_u32(data, o)):
            p = _u32(data, o + 4 + i * 4)
            if p:
                add(p + 0)

    # SCPT
    if "SCPT" in chunks:
        o, _ = chunks["SCPT"]
        for i in range(_u32(data, o)):
            p = _u32(data, o + 4 + i * 4)
            if p:
                add(p + 0)

    # SHDR
    if "SHDR" in chunks:
        o, sz = chunks["SHDR"]
        cnt = _u32(data, o)
        for i in range(cnt):
            p = _u32(data, o + 4 + i * 4)
            p_next = _u32(data, o + 4 + (i + 1) * 4) if i + 1 < cnt else o + sz
            for rel in (0, 8, 12, 16, 20, 24, 28, 32, 36):
                if p + rel + 4 <= p_next and _u32(data, p + rel) in valid_strg:
                    add(p + rel)
            acnt = _u32(data, p + 40)
            for k in range(acnt):
                add(p + 44 + k * 4)
            for scan in range(p + 44 + acnt * 4, p_next - 3, 4):
                if _u32(data, scan) in valid_strg:
                    add(scan)

    # OBJT
    if "OBJT" in chunks:
        o, _ = chunks["OBJT"]
        for i in range(_u32(data, o)):
            add(o + 4 + i * 4)
            p = _u32(data, o + 4 + i * 4)
            add(p + 0)
            vtx_cnt = _u32(data, p + 68)
            ev_list_off = p + 84 + vtx_cnt * 8
            for et in range(_u32(data, ev_list_off)):
                add(ev_list_off + 4 + et * 4)
                ev_sub = _u32(data, ev_list_off + 4 + et * 4)
                for ei in range(_u32(data, ev_sub)):
                    add(ev_sub + 4 + ei * 4)
                    ep = _u32(data, ev_sub + 4 + ei * 4)
                    for ai in range(_u32(data, ep + 4)):
                        add(ep + 8 + ai * 4)
                        ap = _u32(data, ep + 8 + ai * 4)
                        if _u32(data, ap + 28) != 0:
                            add(ap + 28)

    # FEDS
    if "FEDS" in chunks:
        o, sz = chunks["FEDS"]
        if sz >= 8:
            for i in range(_u32(data, o + 4)):
                add(o + 8 + i * 4)
                p = _u32(data, o + 8 + i * 4)
                add(p + 0)
                add(p + 4)

    # ACRV
    if "ACRV" in chunks:
        o, sz = chunks["ACRV"]
        if sz >= 8:
            for i in range(_u32(data, o + 4)):
                add(o + 8 + i * 4)
                p = _u32(data, o + 8 + i * 4)
                add(p + 0)
                cur = p + 12
                for _ in range(_u32(data, p + 8)):
                    add(cur)
                    cur += 16 + _u32(data, cur + 12) * 8

    # TAGS
    if "TAGS" in chunks:
        o, sz = chunks["TAGS"]
        if sz >= 12:
            pos = o + 4
            tcnt = _u32(data, pos)
            pos += 4
            for _ in range(tcnt):
                add(pos)
                pos += 4
            acnt = _u32(data, pos)
            pos += 4
            for i in range(acnt):
                add(pos + i * 4)
                ap = _u32(data, pos + i * 4)
                for k in range(_u32(data, ap + 4)):
                    add(ap + 8 + k * 4)

    # ROOM
    if "ROOM" in chunks:
        o, sz = chunks["ROOM"]
        for i in range(_u32(data, o)):
            add(o + 4 + i * 4)
            p = _u32(data, o + 4 + i * 4)
            add(p + 0)
            add(p + 4)
            for rel in (40, 44, 48, 52, 56, 92, 96):
                v = _u32(data, p + rel)
                if o <= v < o + sz:
                    add(p + rel)
            for list_rel in (40, 44, 48, 52, 96):
                lp = _u32(data, p + list_rel)
                if o <= lp < o + sz:
                    for k in range(_u32(data, lp)):
                        add(lp + 4 + k * 4)
            ly_p = _u32(data, p + 92)
            if o <= ly_p < o + sz:
                for k in range(_u32(data, ly_p)):
                    add(ly_p + 4 + k * 4)
                    lp = _u32(data, ly_p + 4 + k * 4)
                    add(lp + 0)
                    ltype = _u32(data, lp + 8)
                    if _u32(data, lp + 40) != 0:
                        add(lp + 40)
                    ep_cnt = _u32(data, lp + 44)
                    cur = lp + 48
                    for _ in range(ep_cnt):
                        add(cur + 4)
                        add(cur + 8)
                        cur += 12
                    if ltype == 3:  # Assets katmanı (5 alt liste işaretçisi)
                        for sub_i in range(5):
                            sv = _u32(data, cur + sub_i * 4)
                            if o <= sv < o + sz:
                                add(cur + sub_i * 4)
                                for si in range(_u32(data, sv)):
                                    add(sv + 4 + si * 4)
                                    sp = _u32(data, sv + 4 + si * 4)
                                    if _u32(data, sp) in valid_strg:
                                        add(sp)

    # EMBI
    if "EMBI" in chunks:
        o, sz = chunks["EMBI"]
        if sz >= 8:
            for i in range(_u32(data, o + 4)):
                add(o + 8 + i * 8)
                add(o + 12 + i * 8)

    # TPAG
    for i in range(tpag_cnt):
        add(tpag_off + 4 + i * 4)

    # TGIN
    if "TGIN" in chunks:
        o, sz = chunks["TGIN"]
        if sz >= 8:
            for i in range(_u32(data, o + 4)):
                add(o + 8 + i * 4)
                p = _u32(data, o + 8 + i * 4)
                add(p + 0)
                if _u32(data, p + 4) in valid_strg:
                    add(p + 4)
                if _u32(data, p + 8) in valid_strg:
                    add(p + 8)
                for rel in (16, 20, 24, 28):
                    v = _u32(data, p + rel)
                    if o <= v < o + sz:
                        add(p + rel)

    # FEAT
    if "FEAT" in chunks:
        o, _ = chunks["FEAT"]
        for i in range(_u32(data, o)):
            add(o + 4 + i * 4)

    # STRG
    for i in range(strg_cnt):
        add(strg_off + 4 + i * 4)

    return offsets


def _serialize_font_chunk(fonts: list[FontEntry], font_body_off: int, font_delta: int) -> bytes:
    """`FONT` bölümünü (16 bayt hizalı) yeniden kurar."""
    count = len(fonts)
    entries: list[bytes] = []
    ptrs: list[int] = []
    cur = font_body_off + 4 + count * 4
    for fnt in fonts:
        ptrs.append(cur)
        hdr = bytearray(fnt.header_prefix)
        # name_ptr(+0), disp_ptr(+4), tpag_ptr(+28) FONT sonrası chunk'larda olduğundan +font_delta kayar
        for rel in (0, 4, 28):
            v = _u32(hdr, rel)
            if v != 0:
                struct.pack_into("<I", hdr, rel, v + font_delta)
        glyphs = sorted(fnt.glyphs, key=lambda g: g.code)
        # range_end(+24) yeni eklenen harfleri de kapsamalı
        if glyphs:
            max_code = glyphs[-1].code
            cur_end = _u32(hdr, 24)
            if max_code > cur_end:
                struct.pack_into("<I", hdr, 24, max_code)
        gc = len(glyphs)
        g_ptrs: list[int] = []
        g_blobs = bytearray()
        g_base = cur + len(hdr) + 4 + gc * 4
        for g in glyphs:
            g_ptrs.append(g_base + len(g_blobs))
            g_blobs += struct.pack(
                "<HHHHHhhHH",
                g.code,
                g.x,
                g.y,
                g.w,
                g.h,
                g.shift,
                g.offset,
                g.kerning_count,
                g.extra,
            )
            if g.kerning_bytes:
                g_blobs += g.kerning_bytes
        entry = bytes(hdr) + struct.pack("<I", gc) + struct.pack(f"<{gc}I", *g_ptrs) + bytes(g_blobs)
        if len(entry) % 4:
            entry += b"\x00" * (4 - len(entry) % 4)
        entries.append(entry)
        cur += len(entry)

    body = struct.pack("<I", count) + struct.pack(f"<{count}I", *ptrs) + b"".join(entries)
    pad = (-len(body)) % 16
    return body + b"\x00" * pad


def _serialize_txtr_chunk(
    data: bytes,
    parsed: ParsedGmWin,
    new_txtr_body_off: int,
    replaced_pngs: Mapping[int, bytes],
) -> bytes:
    """`TXTR` bölümünü (128 bayt hizalı PNG'lerle, 16 bayt son hizalı) yeniden kurar."""
    textures = parsed.textures
    cnt = len(textures)
    hdr_ptrs: list[int] = []
    cur_hdr = new_txtr_body_off + 4 + cnt * 4
    for _ in range(cnt):
        hdr_ptrs.append(cur_hdr)
        cur_hdr += 28
    # İlk blob ofseti 128 bayt hizalı
    pad0 = (-cur_hdr) % 128
    cur_blob = cur_hdr + pad0
    hdr_blobs = bytearray()
    img_blobs = bytearray(b"\x00" * pad0)
    for tx in textures:
        blob = replaced_pngs.get(tx.index)
        if blob is None:
            blob = data[tx.blob_ptr : tx.blob_ptr + tx.blob_size]
        bptr = cur_blob
        hdr_blobs += struct.pack(
            "<7I",
            tx.scaled,
            tx.mips,
            len(blob),
            tx.width,
            tx.height,
            tx.group_index,
            bptr,
        )
        img_blobs += blob
        cur_blob += len(blob)
        if tx.index + 1 < cnt:
            align = (-cur_blob) % 128
            if align:
                img_blobs += b"\x00" * align
                cur_blob += align

    body = struct.pack("<I", cnt) + struct.pack(f"<{cnt}I", *hdr_ptrs) + bytes(hdr_blobs) + bytes(img_blobs)
    pad_end = (-len(body)) % 16
    return body + b"\x00" * pad_end


def rebuild_game_win(
    data: bytes,
    parsed: ParsedGmWin,
    updated_fonts: list[FontEntry] | None = None,
    replaced_pngs: Mapping[int, bytes] | None = None,
) -> bytes:
    """`FONT` ve/veya `TXTR` değişiklikleriyle yeni, geçerli bir `game.win` üretir."""
    replaced_pngs = replaced_pngs or {}
    if updated_fonts is None and not replaced_pngs:
        return data

    font_off, orig_font_sz = parsed.chunks["FONT"]
    txtr_off, orig_txtr_sz = parsed.chunks["TXTR"]

    # 1. Yeni FONT boyutunu ve font_delta'yı hesapla
    if updated_fonts is not None:
        probe_font = _serialize_font_chunk(updated_fonts, font_off, 0)
        font_delta = len(probe_font) - orig_font_sz
        new_font_body = _serialize_font_chunk(updated_fonts, font_off, font_delta)
    else:
        font_delta = 0
        new_font_body = data[font_off : font_off + orig_font_sz]

    # 2. FONT öncesi ve FONT..TXTR arası bölümleri kopyalayıp font_delta kadar kaydır
    reloc_offsets = _collect_font_shift_offsets(data, parsed)
    pre_font = bytearray(data[: font_off - 8])
    mid_start = font_off + orig_font_sz
    mid_end = txtr_off - 8
    mid_region = bytearray(data[mid_start:mid_end])

    if font_delta != 0:
        for off in reloc_offsets:
            if off < font_off - 8:
                struct.pack_into("<I", pre_font, off, _u32(pre_font, off) + font_delta)
            elif mid_start <= off < mid_end:
                rel = off - mid_start
                struct.pack_into("<I", mid_region, rel, _u32(mid_region, rel) + font_delta)

    # 3. TXTR bölümünü yeni ofsetinde yeniden kur
    new_txtr_body_off = txtr_off + font_delta
    if replaced_pngs or font_delta != 0:
        new_txtr_body = _serialize_txtr_chunk(data, parsed, new_txtr_body_off, replaced_pngs)
    else:
        new_txtr_body = data[txtr_off : txtr_off + orig_txtr_sz]
    txtr_delta = len(new_txtr_body) - orig_txtr_sz
    tail_delta = font_delta + txtr_delta

    # 4. TXTR sonrası (AUDO) bölümü kopyala ve AUDO işaretçilerini tail_delta kadar kaydır
    tail_start = txtr_off + orig_txtr_sz
    tail_region = bytearray(data[tail_start:])
    if tail_delta != 0 and "AUDO" in parsed.chunks:
        audo_off, _ = parsed.chunks["AUDO"]
        if audo_off >= tail_start:
            rel_audo = audo_off - tail_start
            acnt = _u32(tail_region, rel_audo)
            for i in range(acnt):
                pos = rel_audo + 4 + i * 4
                struct.pack_into("<I", tail_region, pos, _u32(tail_region, pos) + tail_delta)

    # 5. Tüm parçaları birleştir ve FORM toplam uzunluğunu güncelle
    out = bytearray()
    out += pre_font
    out += b"FONT" + struct.pack("<I", len(new_font_body)) + new_font_body
    out += mid_region
    out += b"TXTR" + struct.pack("<I", len(new_txtr_body)) + new_txtr_body
    out += tail_region
    struct.pack_into("<I", out, 4, len(out) - 8)
    return bytes(out)
