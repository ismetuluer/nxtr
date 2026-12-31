"""LucaSystem (CLANNAD) betik bayt-kod okuyucu, yazıcı ve atlama ofseti güncelleyici."""

from __future__ import annotations

import re
import struct
from collections.abc import Mapping
from dataclasses import dataclass

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

# LucaSystem betik metinlerindeki kontrol kodları:
# - ` ve @ : konuşmacı adı ayracı (`Konuşmacı@Diyalog)
# - $C[hex] : renk kodu
# - $S<num> / $S : yazı boyutu/stili
# - $K<num> : Dangopedia anahtar kelime bağlantısı
# - $d : satır sonu / seçenek ayracı
# - $w, $b vb. : bekleme, kalın ve diğer $ etiketleri
_CODE_RE = re.compile(r"`|@|\$C\[[^\]]*\]|\$[SK]\d+(?:,\d+)*|\$[A-Za-z]")

_CODE_LABELS: dict[str, str] = {
    "`": "Konuşmacı başı",
    "@": "Konuşmacı sonu",
    "$d": "Satır/seçenek ayracı",
    "$w": "Duraklama",
    "$b": "Kalın",
    "$S": "Boyut sıfırla",
}

# Japonca karakter kontrolü (_VARSTR dil ayrımı için)
_JA_RE = re.compile(r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]")

# Bilinen metin ve atlama opcode'ları
OP_GOTO = 0x0F
OP_SWITCH = 0x10
OP_IF = 0x13
OP_JUMP = 0x15
OP_CALL = 0x16
OP_VARSTR = 0x1A
OP_MESSAGE = 0x21
OP_SELECT = 0x24
OP_KEYWORD = 0x65
KEYWORD_SUBOP = 0x001B


@dataclass(frozen=True)
class Command:
    offset: int
    length: int
    opcode: int
    flags: int
    body: bytes

    def encode(self) -> bytes:
        length = 4 + len(self.body)
        raw = struct.pack("<HBB", length, self.opcode, self.flags) + self.body
        if length & 1:
            raw += b"\x00"
        return raw


def _code_label(raw_str: str) -> str:
    if raw_str in _CODE_LABELS:
        return _CODE_LABELS[raw_str]
    if raw_str.startswith("$C["):
        return "Renk"
    if raw_str.startswith("$S"):
        return "Yazı boyutu"
    if raw_str.startswith("$K"):
        return "Sözlük bağlantısı"
    return "Kontrol kodu"


def _encode_text(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    """Metindeki kontrol kodlarını ⟦n⟧ yer tutucularına çevirir."""
    codes: list[ControlCode] = []
    parts: list[str] = []
    last = 0
    for m in _CODE_RE.finditer(text):
        parts.append(text[last : m.start()])
        tok = m.group(0)
        codes.append(ControlCode(raw=tok.encode("utf-16-le"), label=_code_label(tok)))
        parts.append(placeholders.token(len(codes)))
        last = m.end()
    parts.append(text[last:])
    return "".join(parts), tuple(codes)


def _decode_text(key: str, source: str, translated: str, codes: tuple[ControlCode, ...]) -> str:
    """Çevirideki ⟦n⟧ yer tutucularını doğrular ve özgün kontrol kodlarına geri çevirir."""
    errs = placeholders.problems(source, translated)
    if errs:
        raise FormatError(
            f"“{key}” çevirisinde kontrol kodu hatası: {errs[0]}",
            "⟦1⟧, ⟦2⟧ yer tutucularını sırası ve sayısı bozulmadan koruyun.",
            key=key,
        )
    if not codes:
        return translated
    out = translated
    for i, code in enumerate(codes, start=1):
        out = out.replace(placeholders.token(i), code.raw.decode("utf-16-le"))
    return out


def _read_u16_str(buf: bytes, pos: int) -> tuple[str, int] | None:
    if pos + 2 > len(buf):
        return None
    ch_len = struct.unpack_from("<H", buf, pos)[0]
    end = pos + 2 + ch_len * 2 + 2
    if end > len(buf) or buf[end - 2 : end] != b"\x00\x00":
        return None
    try:
        text = buf[pos + 2 : end - 2].decode("utf-16-le")
    except UnicodeDecodeError:
        return None
    return text, end


def _write_u16_str(text: str, *, key: str) -> bytes:
    try:
        encoded = text.encode("utf-16-le")
    except UnicodeEncodeError as exc:
        raise FormatError(f"“{key}” metni UTF-16LE olarak kodlanamadı: {exc}", key=key) from exc
    char_count = len(encoded) // 2
    if char_count > 0xFFFF:
        raise FormatError(f"“{key}” metni 65535 karakter sınırını aşıyor.", key=key)
    return struct.pack("<H", char_count) + encoded + b"\x00\x00"


def detect_script_head(head: bytes) -> bool:
    """İlk 64 bayta bakarak verinin LucaSystem betik akışı olup olmadığını denetler."""
    if len(head) < 4:
        return False
    # LZW0 veya başka ikili imzaları ele
    if head.startswith((b"LZW\x00", b"CZ0\x00", b"CZ1\x00", b"CZ2\x00", b"CZ3\x00", b"CZ4\x00", b"task::")):
        return False
    pos = 0
    checked = 0
    while pos + 4 <= len(head) and checked < 4:
        length = struct.unpack_from("<H", head, pos)[0]
        if length < 4 or length > 8192:
            return False
        step = length + (length & 1)
        pos += step
        checked += 1
        if pos > len(head):
            return True
    return checked > 0


def parse_commands(data: bytes) -> list[Command]:
    """LucaSystem betik akışını komut listesine ayrıştırır."""
    if not data:
        raise FormatError("Boş betik dosyası.")
    cmds: list[Command] = []
    pos = 0
    n = len(data)
    while pos + 2 <= n:
        length = struct.unpack_from("<H", data, pos)[0]
        if length < 3 or pos + length > n:
            raise FormatError(f"Geçersiz betik komutu (ofset 0x{pos:x}, uzunluk {length}).")
        opcode = data[pos + 2]
        flags = data[pos + 3] if length >= 4 else 0
        body = data[pos + 4 : pos + length]
        cmds.append(Command(offset=pos, length=length, opcode=opcode, flags=flags, body=body))
        pos += length + (length & 1)
    if pos != n:
        raise FormatError(f"Betik akışı dosya sonuna ulaşmadı (0x{pos:x} / 0x{n:x}).")
    return cmds


def is_valid_script(data: bytes) -> bool:
    try:
        cmds = parse_commands(data)
    except FormatError:
        return False
    return len(cmds) > 0


def _is_japanese(text: str) -> bool:
    return bool(_JA_RE.search(text))


def _parse_text_slots(
    cmds: list[Command],
) -> list[tuple[int, str, str, str, str]]:
    """Tüm metin yuvalarını döndürür: (cmd_index, key, lang, raw_text, context)."""
    slots: list[tuple[int, str, str, str, str]] = []
    seen_var_ids: dict[int, int] = {}

    for idx, cmd in enumerate(cmds):
        op = cmd.opcode
        body = cmd.body

        if op == OP_MESSAGE and cmd.flags == 3 and len(body) >= 10:
            r1 = _read_u16_str(body, 6)
            if r1 is None:
                continue
            jp, p1 = r1
            r2 = _read_u16_str(body, p1)
            if r2 is None or len(body) - r2[1] != 1:
                continue
            en, _p2 = r2
            line_id = struct.unpack_from("<H", body, 0)[0]
            ctx = f"msg#{line_id}"
            if en:
                slots.append((idx, f"msg:{idx}:en", "en", en, ctx))
            if jp:
                slots.append((idx, f"msg:{idx}:ja", "ja", jp, ctx))

        elif op == OP_SELECT and len(body) >= 16:
            r1 = _read_u16_str(body, 10)
            if r1 is None:
                continue
            jp, p1 = r1
            r2 = _read_u16_str(body, p1)
            if r2 is None or len(body) - r2[1] != 6:
                continue
            en, _p2 = r2
            ctx = f"select#{idx}"
            if en:
                slots.append((idx, f"sel:{idx}:en", "en", en, ctx))
            if jp:
                slots.append((idx, f"sel:{idx}:ja", "ja", jp, ctx))

        elif op == OP_VARSTR and len(body) >= 8:
            r1 = _read_u16_str(body, 4)
            if r1 is None or r1[1] != len(body):
                continue
            text = r1[0]
            if not text:
                continue
            var_id = struct.unpack_from("<H", body, 2)[0]
            count = seen_var_ids.get(var_id, 0)
            seen_var_ids[var_id] = count + 1
            key = f"var:{var_id}" if count == 0 else f"var:{var_id}#{idx}"
            lang = "ja" if _is_japanese(text) else "en"
            slots.append((idx, key, lang, text, f"varstr#{var_id}"))

        elif op == OP_KEYWORD and len(body) >= 14:
            sub_op = struct.unpack_from("<H", body, 2)[0]
            if sub_op != KEYWORD_SUBOP:
                continue
            r1 = _read_u16_str(body, 6)
            if r1 is None:
                continue
            r2 = _read_u16_str(body, r1[1])
            if r2 is None:
                continue
            r3 = _read_u16_str(body, r2[1])
            if r3 is None:
                continue
            r4 = _read_u16_str(body, r3[1])
            if r4 is None or r4[1] != len(body):
                continue
            kw_id = struct.unpack_from("<H", body, 4)[0]
            for part_name, text in (("key", r1[0]), ("title", r2[0]), ("desc1", r3[0]), ("desc2", r4[0])):
                if text:
                    slots.append((idx, f"kw:{kw_id}:{part_name}", "en", text, f"keyword#{kw_id}/{part_name}"))

    return slots


def detect_languages(data: bytes) -> list[str]:
    try:
        cmds = parse_commands(data)
    except FormatError:
        return []
    langs = {lang for _i, _k, lang, _t, _c in _parse_text_slots(cmds)}
    return [lang for lang in ("en", "ja") if lang in langs]


def extract_entries(data: bytes, language: str = "en") -> list[TextEntry]:
    cmds = parse_commands(data)
    slots = _parse_text_slots(cmds)
    entries: list[TextEntry] = []
    out_idx = 0
    for _cmd_idx, key, lang, raw_text, ctx in slots:
        if lang != language:
            continue
        source, codes = _encode_text(raw_text)
        entries.append(TextEntry(key=key, index=out_idx, source=source, codes=codes, context=ctx))
        out_idx += 1
    return entries


def _update_intrafile_jumps(cmds: list[Command], offset_map: dict[int, int]) -> list[Command]:
    """Aynı dosya içindeki 0x0F (GOTO) ve 0x13 (IF) atlama ofsetlerini günceller."""
    updated: list[Command] = []
    for cmd in cmds:
        op = cmd.opcode
        body = cmd.body
        if op == OP_GOTO:
            if cmd.flags == 0 and len(body) == 4:
                old_tgt = struct.unpack_from("<I", body, 0)[0]
                if old_tgt in offset_map:
                    body = struct.pack("<I", offset_map[old_tgt])
            elif len(body) == 6:
                old_tgt = struct.unpack_from("<I", body, 2)[0]
                if old_tgt in offset_map:
                    body = body[:2] + struct.pack("<I", offset_map[old_tgt])
        elif op == OP_IF and len(body) >= 7:
            nul = body.find(b"\x00", 2)
            if nul >= 0 and nul + 5 == len(body):
                old_tgt = struct.unpack_from("<I", body, nul + 1)[0]
                if old_tgt in offset_map:
                    body = body[: nul + 1] + struct.pack("<I", offset_map[old_tgt])
        updated.append(Command(cmd.offset, cmd.length, op, cmd.flags, body))
    return updated


def remap_cross_file_jumps(data: bytes, target_maps: Mapping[str, Mapping[int, int]]) -> bytes:
    """0x10 (SWITCH), 0x15 (JUMP) ve 0x16 (CALL) komutlarındaki hedef ofsetleri günceller."""
    if not target_maps:
        return data
    cmds = parse_commands(data)
    changed = False
    new_cmds: list[Command] = []
    for cmd in cmds:
        op = cmd.opcode
        body = cmd.body
        if op == OP_JUMP and len(body) >= 7:
            nul = body.find(b"\x00", 2)
            if nul >= 0 and nul + 5 == len(body):
                fname = body[2:nul].decode("ascii", "replace").lower()
                tmap = target_maps.get(fname)
                if tmap is not None:
                    old_tgt = struct.unpack_from("<I", body, nul + 1)[0]
                    new_tgt = tmap.get(old_tgt)
                    if new_tgt is not None and new_tgt != old_tgt:
                        body = body[: nul + 1] + struct.pack("<I", new_tgt)
                        changed = True
        elif op == OP_CALL and len(body) >= 9:
            nul = body.find(b"\x00", 4)
            if nul >= 0 and nul + 5 == len(body):
                fname = body[4:nul].decode("ascii", "replace").lower()
                tmap = target_maps.get(fname)
                if tmap is not None:
                    old_tgt = struct.unpack_from("<I", body, nul + 1)[0]
                    new_tgt = tmap.get(old_tgt)
                    if new_tgt is not None and new_tgt != old_tgt:
                        body = body[: nul + 1] + struct.pack("<I", new_tgt)
                        changed = True
        elif op == OP_SWITCH:
            p = body.find(b"\x00")
            if p >= 0:
                p += 1
                buf = bytearray(body)
                local_changed = False
                while p < len(buf):
                    q = buf.find(b"\x00", p)
                    if q < 0 or q + 5 > len(buf):
                        break
                    fname = bytes(buf[p:q]).decode("ascii", "replace").lower()
                    tmap = target_maps.get(fname)
                    if tmap is not None:
                        old_tgt = struct.unpack_from("<I", buf, q + 1)[0]
                        new_tgt = tmap.get(old_tgt)
                        if new_tgt is not None and new_tgt != old_tgt:
                            struct.pack_into("<I", buf, q + 1, new_tgt)
                            local_changed = True
                    p = q + 5
                if local_changed:
                    body = bytes(buf)
                    changed = True
        new_cmds.append(Command(cmd.offset, cmd.length, op, cmd.flags, body))
    if not changed:
        return data
    return b"".join(c.encode() for c in new_cmds)


def build_offset_map(orig_data: bytes, new_data: bytes) -> dict[int, int]:
    """Aynı komut sırasına sahip eski ve yeni betik arasında eski_ofset -> yeni_ofset haritası kurar."""
    orig_cmds = parse_commands(orig_data)
    new_cmds = parse_commands(new_data)
    if len(orig_cmds) != len(new_cmds):
        raise FormatError("Betik komut sayısı değiştiği için atlama haritası kurulamadı.")
    return {oc.offset: nc.offset for oc, nc in zip(orig_cmds, new_cmds, strict=False)}


def inject_translations(data: bytes, translations: Mapping[str, str]) -> bytes:
    """Çevirileri betik akışına yazar ve aynı dosya içi atlama ofsetlerini günceller."""
    if not translations:
        return data
    cmds = parse_commands(data)
    slots = _parse_text_slots(cmds)
    slot_by_key = {key: (cmd_idx, lang, raw_text) for cmd_idx, key, lang, raw_text, _ctx in slots}

    # Bilinmeyen anahtar denetimi
    for key in translations:
        if key not in slot_by_key:
            raise FormatError(f"Bilinmeyen metin anahtarı: “{key}”.", key=key)

    # Komut başına güncellenecek dizgileri hazırla
    by_cmd: dict[int, dict[str, str]] = {}
    any_change = False
    for key, new_val in translations.items():
        cmd_idx, _lang, raw_text = slot_by_key[key]
        src, codes = _encode_text(raw_text)
        decoded = _decode_text(key, src, new_val, codes)
        if decoded != raw_text:
            any_change = True
        by_cmd.setdefault(cmd_idx, {})[key] = decoded

    if not any_change:
        return data

    # Komut gövdelerini yeniden kur
    rebuilt: list[Command] = []
    for idx, cmd in enumerate(cmds):
        updates = by_cmd.get(idx)
        if not updates:
            rebuilt.append(cmd)
            continue

        op = cmd.opcode
        body = cmd.body
        if op == OP_MESSAGE:
            r1 = _read_u16_str(body, 6)
            assert r1 is not None
            r2 = _read_u16_str(body, r1[1])
            assert r2 is not None
            jp_key = f"msg:{idx}:ja"
            en_key = f"msg:{idx}:en"
            jp_txt = updates.get(jp_key, r1[0])
            en_txt = updates.get(en_key, r2[0])
            new_body = (
                body[:6] + _write_u16_str(jp_txt, key=jp_key) + _write_u16_str(en_txt, key=en_key) + body[r2[1] :]
            )
            rebuilt.append(Command(cmd.offset, 4 + len(new_body), op, cmd.flags, new_body))
        elif op == OP_SELECT:
            r1 = _read_u16_str(body, 10)
            assert r1 is not None
            r2 = _read_u16_str(body, r1[1])
            assert r2 is not None
            jp_key = f"sel:{idx}:ja"
            en_key = f"sel:{idx}:en"
            jp_txt = updates.get(jp_key, r1[0])
            en_txt = updates.get(en_key, r2[0])
            new_body = (
                body[:10] + _write_u16_str(jp_txt, key=jp_key) + _write_u16_str(en_txt, key=en_key) + body[r2[1] :]
            )
            rebuilt.append(Command(cmd.offset, 4 + len(new_body), op, cmd.flags, new_body))
        elif op == OP_VARSTR:
            k = next(iter(updates))
            new_body = body[:4] + _write_u16_str(updates[k], key=k)
            rebuilt.append(Command(cmd.offset, 4 + len(new_body), op, cmd.flags, new_body))
        elif op == OP_KEYWORD:
            r1 = _read_u16_str(body, 6)
            assert r1 is not None
            r2 = _read_u16_str(body, r1[1])
            assert r2 is not None
            r3 = _read_u16_str(body, r2[1])
            assert r3 is not None
            r4 = _read_u16_str(body, r3[1])
            assert r4 is not None
            kw_id = struct.unpack_from("<H", body, 4)[0]
            k1, k2, k3, k4 = (
                f"kw:{kw_id}:key",
                f"kw:{kw_id}:title",
                f"kw:{kw_id}:desc1",
                f"kw:{kw_id}:desc2",
            )
            new_body = (
                body[:6]
                + _write_u16_str(updates.get(k1, r1[0]), key=k1)
                + _write_u16_str(updates.get(k2, r2[0]), key=k2)
                + _write_u16_str(updates.get(k3, r3[0]), key=k3)
                + _write_u16_str(updates.get(k4, r4[0]), key=k4)
            )
            rebuilt.append(Command(cmd.offset, 4 + len(new_body), op, cmd.flags, new_body))
        else:
            rebuilt.append(cmd)

    # Yeni ofset haritasını hesapla
    offset_map: dict[int, int] = {}
    new_pos = 0
    for old_cmd, new_cmd in zip(cmds, rebuilt, strict=False):
        offset_map[old_cmd.offset] = new_pos
        new_pos += len(new_cmd.encode())

    # Aynı dosya içi atlamaları güncelle
    final_cmds = _update_intrafile_jumps(rebuilt, offset_map)
    return b"".join(c.encode() for c in final_cmds)
