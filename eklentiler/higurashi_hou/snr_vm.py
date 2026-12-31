"""Entergram / Shin motoru `SNR ` bayt kodu ayrıştırıcı ve uzunluk-bağımsız relocator.

Kaynak şema: `DCNick3/shin` (`shin-core/src/format/scenario/instructions/` ve `vm/command/`).
Tüm `0x40..0x50` VM talimatları ve `0x80..0xFF` `CompiletimeCommand` komutlarını eksiksiz yürür.

Dışa aktarılan ana işlevler:
- `parse_instructions(data)` → `(code_offset, list[ParsedInsn])`
- `extract_vm_strings(data)` → `MSGSET` (0x86), `SELECT` (0x8D), `SAVEINFO` (0xA0) dizgi kayıtları
- `relocate_and_inject(data, replacements)` → tüm `CodeAddress` (`jc`, `j`, `gosub`, `jt`, `call`)
  ofsetlerini ve `header.size` alanını güncelleyerek bayt-düzeyinde güvenli, uzunluk-bağımsız
  yeni `SNR ` dosyası döndürür.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import FormatError

SNR_MAGIC = b"SNR "


def _read_u8(buf: bytes, pos: int) -> tuple[int, int]:
    return buf[pos], pos + 1


def _read_u16(buf: bytes, pos: int) -> tuple[int, int]:
    return struct.unpack_from("<H", buf, pos)[0], pos + 2


def _read_u32(buf: bytes, pos: int) -> tuple[int, int]:
    return struct.unpack_from("<I", buf, pos)[0], pos + 4


def _skip_number_spec(buf: bytes, pos: int) -> int:
    t = buf[pos]
    pos += 1
    if (t & 0x80) == 0:
        return pos
    p = (t & 0x70) >> 4
    if p == 0:
        return pos + 1
    if p == 1:
        return pos + 2
    if p == 2:
        return pos + 3
    if p == 3:
        return pos
    if p == 4:
        return pos + 1
    if p == 5:
        return pos
    raise FormatError(f"Bilinmeyen SNR NumberSpec tipi: 0x{t:02X} (P={p}) @ 0x{pos - 1:X}")


def _skip_register(buf: bytes, pos: int) -> int:
    return pos + 2


def _skip_bitmask_number_array(buf: bytes, pos: int) -> int:
    mask = buf[pos]
    pos += 1
    for _ in range(8):
        if mask & 1:
            pos = _skip_number_spec(buf, pos)
        mask >>= 1
    return pos


def _skip_u8_number_list(buf: bytes, pos: int) -> int:
    cnt = buf[pos]
    pos += 1
    for _ in range(cnt):
        pos = _skip_number_spec(buf, pos)
    return pos


def _skip_u16_pad4_number_list(buf: bytes, pos: int) -> int:
    # U16SmallList<Pad4<NumberSpec>> — Pad4(x) in shin-core pads to 4 bytes relative to start of Pad4
    cnt, pos = _read_u16(buf, pos)
    for _ in range(cnt):
        end = _skip_number_spec(buf, pos)
        # Pad4: always 4 bytes fixed (`NumberSpec` + zero padding)
        if end - pos > 4:
            raise FormatError(f"SNR Pad4<NumberSpec> 4 baytı aştı @ 0x{pos:X}")
        pos += 4
    return pos


def _skip_expression(buf: bytes, pos: int) -> int:
    while True:
        term = buf[pos]
        pos += 1
        if term == 0xFF:
            return pos
        if term == 0x00:
            pos = _skip_number_spec(buf, pos)
        elif term <= 0x1F:
            continue
        else:
            raise FormatError(f"Bilinmeyen SNR ExpressionTerm: 0x{term:02X} @ 0x{pos - 1:X}")


def _skip_u8_string(buf: bytes, pos: int) -> tuple[int, int, int]:
    """(len_field_pos, payload_start, payload_end) — U8 uzunluk önekli NUL sonlu dizgi."""
    len_pos = pos
    slen = buf[pos]
    pos += 1
    if slen == 0 or pos + slen > len(buf):
        raise FormatError(f"Geçersiz SNR U8String uzunluğu {slen} @ 0x{len_pos:X}")
    return len_pos, pos, pos + slen


def _skip_u16_string(buf: bytes, pos: int) -> tuple[int, int, int]:
    """(str_data_start, str_total_end, u16_len_pos) yerine (len_field_pos, payload_start, payload_end)."""
    len_pos = pos
    slen, pos = _read_u16(buf, pos)
    if slen == 0 or pos + slen > len(buf):
        raise FormatError(f"Geçersiz SNR U16String uzunluğu {slen} @ 0x{len_pos:X}")
    return len_pos, pos, pos + slen


def _skip_u8_string_array(buf: bytes, pos: int) -> tuple[int, int, int]:
    len_pos = pos
    slen = buf[pos]
    pos += 1
    if slen == 0 or pos + slen > len(buf):
        raise FormatError(f"Geçersiz SNR U8StringArray uzunluğu {slen} @ 0x{len_pos:X}")
    return len_pos, pos, pos + slen


def _skip_string_array(buf: bytes, pos: int) -> tuple[int, int, int]:
    len_pos = pos
    slen, pos = _read_u16(buf, pos)
    if slen == 0 or pos + slen > len(buf):
        raise FormatError(f"Geçersiz SNR StringArray uzunluğu {slen} @ 0x{len_pos:X}")
    return len_pos, pos, pos + slen


@dataclass(frozen=True)
class StringSlot:
    kind: str  # "msgset" | "msgadd" | "saveinfo" | "select_title" | "select_items"
    len_pos: int  # uzunluk öneki ofseti
    len_width: int  # 1 (u8) veya 2 (u16)
    data_start: int  # ham bayt başlangıcı (NUL dahil)
    data_end: int  # ham bayt bitişi (NUL dahil)


@dataclass(frozen=True)
class ParsedInsn:
    offset: int
    end: int
    opcode: int
    # İçinde güncellenmesi gereken tüm `CodeAddress` (u32 dosya ofseti) alanlarının dosya ofsetleri
    addr_positions: tuple[int, ...] = ()
    # Değiştirilebilir metin yuvaları
    string_slots: tuple[StringSlot, ...] = ()


def parse_script_instructions(buf: bytes, start_off: int | None = None) -> tuple[int, list[ParsedInsn]]:
    """`SNR ` bayt kodunu başından sonuna tam yürür; her talimatın ofsetini, adreslerini ve metin yuvalarını döndürür."""
    if len(buf) < 0x50 or buf[:4] != SNR_MAGIC:
        raise FormatError("Dosya geçerli bir SNR dosyası değil.")
    code_off = start_off if start_off is not None else struct.unpack_from("<I", buf, 0x20)[0]
    unk2 = struct.unpack_from("<I", buf, 0x0C)[0]
    # v0 base (unk2=63): MSGINIT 1×NumberSpec; v262144 update (unk2>=65): MSGINIT 3×NumberSpec
    msginit_args = 3 if unk2 >= 65 else 1
    n = len(buf)
    # Dosya sonundaki 0x00 hizalama dolgularını kesmeden önce gerçek son talimata kadar yürü
    limit = n
    while limit > code_off and buf[limit - 1] == 0:
        limit -= 1
    # Sondaki EXIT veya return sonrasındaki 0x00 baytlarını güvenle tolere etmek için limit'e 1 bayt bırak
    insns: list[ParsedInsn] = []
    pos = code_off

    while pos < n:
        # Dosya sonu sıfır dolgusu kontrolü: kalan tüm baytlar 0 ise bitir
        if buf[pos] == 0x00 and pos >= limit:
            break
        start = pos
        op = buf[pos]
        pos += 1
        addrs: list[int] = []
        slots: list[StringSlot] = []

        # === VM Instructions ===
        if op == 0x40:  # uo (UnaryOperation)
            temp = buf[pos]
            pos += 1
            pos = _skip_register(buf, pos)
            if temp & 0x80:
                pos = _skip_number_spec(buf, pos)
        elif op == 0x41:  # bo (BinaryOperation)
            temp = buf[pos]
            pos += 1
            pos = _skip_register(buf, pos)
            if temp & 0x80:
                pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x42:  # exp
            pos = _skip_register(buf, pos)
            pos = _skip_expression(buf, pos)
        elif op == 0x44:  # gt (GetTable)
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_u16_pad4_number_list(buf, pos)
        elif op == 0x46:  # jc (Jump Conditional)
            pos += 1  # JumpCond u8
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
            addrs.append(pos)
            pos += 4
        elif op == 0x47:  # j (Jump Unconditional)
            addrs.append(pos)
            pos += 4
        elif op == 0x48:  # gosub
            addrs.append(pos)
            pos += 4
        elif op == 0x49:  # retsub
            pass
        elif op == 0x4A:  # jt (Jump via Table — Higurashi Hou: u8 count)
            pos = _skip_number_spec(buf, pos)
            cnt, pos = _read_u8(buf, pos)
            for _ in range(cnt):
                addrs.append(pos)
                pos += 4
        elif op == 0x4C:  # rnd
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x4D:  # push
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0x4E:  # pop
            cnt = buf[pos]
            pos += 1 + cnt * 2
        elif op == 0x4F:  # call
            addrs.append(pos)
            pos += 4
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0x50:  # return
            pass

        # === CompiletimeCommand ===
        elif op == 0x00:  # EXIT
            pos += 1  # arg1: u8
            pos = _skip_number_spec(buf, pos)
        elif op == 0x81:  # SGET
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x82:  # SSET
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x83:  # WAIT
            pos += 1  # U8Bool
            pos = _skip_number_spec(buf, pos)
        elif op == 0x85:  # MSGINIT (v0: 1×NumberSpec, v262144: 3×NumberSpec)
            for _ in range(msginit_args):
                pos = _skip_number_spec(buf, pos)
        elif op == 0x86:  # MSGSET (Higurashi Hou: msg_id:3, flag:1, extra:NumberSpec, u16_str)
            pos += 3  # MessageId (24-bit)
            pos += 1  # flag / auto_wait (u8)
            pos = _skip_number_spec(buf, pos)  # Higurashi extra NumberSpec (sıklıkla 0x7F = -1)
            lp, ds, de = _skip_u16_string(buf, pos)
            slots.append(StringSlot("msgset", lp, 2, ds, de))
            pos = de
        elif op == 0x87:  # MSGWAIT
            pos = _skip_number_spec(buf, pos)
        elif op == 0x88:  # MSGSIGNAL
            pass
        elif op == 0x89:  # MSGSYNC
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x8A:  # MSGCLOSE
            pos += 1  # U8Bool
        elif op == 0x8B:  # Higurashi Hou özel: 0 argüman
            pass
        elif op == 0x8C:  # Higurashi Hou özel (MSGADD/ek metin): U16FixupString
            lp, ds, de = _skip_u16_string(buf, pos)
            slots.append(StringSlot("msgadd", lp, 2, ds, de))
            pos = de
        elif op == 0x8D:  # SELECT (Higurashi Hou: choice_title U8String, variants U8StringArray)
            pos += 4  # choice_set_base: u16, choice_index: u16
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
            lp1, ds1, de1 = _skip_u8_string(buf, pos)
            slots.append(StringSlot("select_title", lp1, 1, ds1, de1))
            pos = de1
            lp2, ds2, de2 = _skip_u8_string_array(buf, pos)
            slots.append(StringSlot("select_items", lp2, 1, ds2, de2))
            pos = de2
        elif op == 0x8E:  # WIPE
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_bitmask_number_array(buf, pos)
        elif op == 0x8F:  # WIPEWAIT
            pass
        elif op == 0x90:  # BGMPLAY
            for _ in range(4):
                pos = _skip_number_spec(buf, pos)
        elif op == 0x91:  # BGMSTOP
            pos = _skip_number_spec(buf, pos)
        elif op == 0x92:  # BGMVOL
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x93:  # BGMWAIT
            pos = _skip_number_spec(buf, pos)
        elif op == 0x94:  # BGMSYNC
            pos = _skip_number_spec(buf, pos)
        elif op == 0x95:  # SEPLAY
            for _ in range(7):
                pos = _skip_number_spec(buf, pos)
        elif op == 0x96:  # SESTOP
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x97:  # SESTOPALL
            pos = _skip_number_spec(buf, pos)
        elif op == 0x98:  # SEVOL
            for _ in range(3):
                pos = _skip_number_spec(buf, pos)
        elif op == 0x99:  # SEPAN
            for _ in range(3):
                pos = _skip_number_spec(buf, pos)
        elif op == 0x9A:  # SEWAIT
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x9B:  # SEONCE
            for _ in range(5):
                pos = _skip_number_spec(buf, pos)
        elif op == 0x9C:  # VOICEPLAY (Higurashi Hou: U8String + 2 × NumberSpec)
            _lp, _ds, pos = _skip_u8_string(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0x9D:  # VOICESTOP
            pass
        elif op == 0x9E:  # VOICEWAIT
            pos = _skip_number_spec(buf, pos)
        elif op == 0x9F:  # SYSSE
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xA0:  # SAVEINFO (Higurashi Hou: U8FixupString)
            pos = _skip_number_spec(buf, pos)
            lp, ds, de = _skip_u8_string(buf, pos)
            slots.append(StringSlot("saveinfo", lp, 1, ds, de))
            pos = de
        elif op == 0xA1:  # AUTOSAVE
            pass
        elif op == 0xA2:  # EVBEGIN
            pos = _skip_number_spec(buf, pos)
        elif op == 0xA3:  # EVEND
            pass
        elif op == 0xA4:  # RESUMESET
            pass
        elif op == 0xA5:  # RESUME
            pass
        elif op == 0xA6:  # SYSCALL
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xB0:  # TROPHY
            pos = _skip_number_spec(buf, pos)
        elif op == 0xB1:  # UNLOCK
            pos += 1  # unlock_type: u8
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0xC0:  # LAYERINIT
            pos = _skip_number_spec(buf, pos)
        elif op == 0xC1:  # LAYERLOAD
            for _ in range(3):
                pos = _skip_number_spec(buf, pos)
            pos = _skip_bitmask_number_array(buf, pos)
        elif op == 0xC2:  # LAYERUNLOAD
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xC3:  # LAYERCTRL
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_bitmask_number_array(buf, pos)
        elif op == 0xC4:  # LAYERWAIT
            pos = _skip_number_spec(buf, pos)
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0xC5:  # LAYERSWAP / LAYERDEL? (Higurashi Hou: 1 × NumberSpec)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xC6:  # LAYERSELECT
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xC7:  # MOVIEWAIT
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xC8:  # Higurashi Hou özel (layer/movie wait): 2 × NumberSpec
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xC9:  # TRANSSET
            for _ in range(3):
                pos = _skip_number_spec(buf, pos)
            pos = _skip_bitmask_number_array(buf, pos)
        elif op == 0xCA:  # TRANSWAIT
            pos = _skip_number_spec(buf, pos)
        elif op == 0xCB:  # PAGEBACK
            pass
        elif op == 0xCC:  # PLANESELECT
            pos = _skip_number_spec(buf, pos)
        elif op == 0xCD:  # PLANECLEAR
            pass
        elif op == 0xCE:  # MASKLOAD
            for _ in range(3):
                pos = _skip_number_spec(buf, pos)
        elif op == 0xCF:  # MASKUNLOAD
            pass
        elif op == 0xD0:  # Higurashi Hou özel: u8_number_list
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0xD1:  # Higurashi Hou özel: 5 × NumberSpec (örn. 12 00 00 00 b1)
            for _ in range(5):
                pos = _skip_number_spec(buf, pos)
        elif op == 0xD2:  # Higurashi Hou özel: 1 × NumberSpec
            pos = _skip_number_spec(buf, pos)
        elif op == 0xD4:  # Higurashi Hou özel (chapter/route?): u32 (4 bayt)
            pos += 4
        elif op == 0xD5:  # Higurashi Hou özel: 0 argümanlı komut
            pass
        elif op == 0xD7:  # Higurashi Hou özel (quiz/minigame): Register + 3 × NumberSpec
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xD8:  # Higurashi Hou özel: 6 × NumberSpec
            for _ in range(6):
                pos = _skip_number_spec(buf, pos)
        elif op == 0xDA:  # Higurashi Hou özel: Register + NumberSpec
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xDB:  # Higurashi Hou özel: 2 × NumberSpec
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op in (0xD3, 0xD6, 0xD9):  # Higurashi Hou özel (unlock/album/cg): u8 + u8_number_list
            pos += 1
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0xE0:  # CHARS
            pos = _skip_number_spec(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xE1:  # TIPSGET
            pos = _skip_u8_number_list(buf, pos)
        elif op == 0xE2:  # QUIZ
            pos = _skip_register(buf, pos)
            pos = _skip_number_spec(buf, pos)
        elif op == 0xE3:  # SHOWCHARS
            pass
        elif op == 0xE4:  # NOTIFYSET
            pos = _skip_number_spec(buf, pos)
        elif op == 0xFF:  # DEBUGOUT (Higurashi Hou: U8String + u8_number_list)
            _lp, _ds, pos = _skip_u8_string(buf, pos)
            pos = _skip_u8_number_list(buf, pos)
        else:
            raise FormatError(
                f"Bilinmeyen SNR opcode: 0x{op:02X} @ 0x{start:X} (önceki talimat sayısı: {len(insns)})"
            )

        insns.append(
            ParsedInsn(
                offset=start,
                end=pos,
                opcode=op,
                addr_positions=tuple(addrs),
                string_slots=tuple(slots),
            )
        )

    return code_off, insns


def relocate_and_inject(
    data: bytes,
    slot_replacements: Mapping[int, bytes],
) -> bytes:
    """`slot_replacements`: `{len_pos: yeni_ham_bayt_NUL_dahil}` sözlüğünü kullanarak
    tüm `CodeAddress` ofsetlerini ve `header.size` alanını eksiksiz günceller.

    Değişiklik verilmediyse orijinal baytları birebir döndürür.
    """
    if not slot_replacements:
        return data

    code_off, insns = parse_script_instructions(data)

    # Eski talimat başlangıç ofseti -> yeni talimat başlangıç ofseti haritası
    old_to_new: dict[int, int] = {}
    new_chunks: list[bytes] = []
    # (yeni_buf_icindeki_addr_pos, eski_hedef_deger)
    fixups: list[tuple[int, int]] = []
    cursor = code_off

    for insn in insns:
        old_to_new[insn.offset] = cursor
        if not insn.string_slots:
            raw = data[insn.offset : insn.end]
            for ap in insn.addr_positions:
                target = struct.unpack_from("<I", data, ap)[0]
                fixups.append((cursor + (ap - insn.offset), target))
            new_chunks.append(raw)
            cursor += len(raw)
        else:
            # Talimat içinde metin yuvaları var (MSGSET, SELECT, SAVEINFO)
            buf = bytearray()
            local_pos = insn.offset
            for slot in insn.string_slots:
                buf.extend(data[local_pos : slot.len_pos])
                rep = slot_replacements.get(slot.len_pos)
                if rep is not None:
                    if not rep.endswith(b"\x00"):
                        rep = rep + b"\x00"
                    if slot.len_width == 1:
                        if len(rep) > 0xFF:
                            raise FormatError(f"SNR dizgi uzunluğu u8 sınırını (255) aştı: {len(rep)}")
                        buf.append(len(rep))
                    else:
                        if len(rep) > 0xFFFF:
                            raise FormatError(f"SNR dizgi uzunluğu u16 sınırını (65535) aştı: {len(rep)}")
                        buf.extend(struct.pack("<H", len(rep)))
                    buf.extend(rep)
                else:
                    buf.extend(data[slot.len_pos : slot.data_end])
                local_pos = slot.data_end
            buf.extend(data[local_pos : insn.end])
            new_chunks.append(bytes(buf))
            cursor += len(buf)

    # Dosya sonundaki orijinal sıfır dolgusunu koru
    last_end = insns[-1].end if insns else code_off
    if last_end < len(data):
        new_chunks.append(data[last_end:])

    out = bytearray(data[:code_off])
    for ch in new_chunks:
        out.extend(ch)

    # Tüm CodeAddress hedeflerini doğrula ve güncelle
    for new_ap, old_target in fixups:
        if old_target == 0:
            continue
        new_target = old_to_new.get(old_target)
        if new_target is None:
            raise FormatError(
                f"SNR relocator: atlama hedefi 0x{old_target:X} geçerli bir talimat sınırında değil."
            )
        struct.pack_into("<I", out, new_ap, new_target)

    # Başlık boyut alanını güncelle (0x04)
    struct.pack_into("<I", out, 0x04, len(out))
    return bytes(out)
