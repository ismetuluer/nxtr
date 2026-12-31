"""Higurashi no Naku Koro ni Hou (v262144) ExeFS `main` IPS32 yama üretici.

Türkçe karakterlerin Shift-JIS kodlamalı `main.snr` içinden `FNT4` (UCS-2) fontuna
doğrudan ulaşması için `exefs/main` `.rodata` bölümündeki Shift-JIS → UCS-2 tablosunun
(VA 0x1538E4) kullanılmayan 0x8540..0x8551 (18 ardışık yuva; orijinalde 0x30FB '・')
girişlerini Türkçe Unicode kod noktalarına yönlendirir.
"""

from __future__ import annotations

import struct

from nxceviri.core.formats.base import FormatError

TARGET_BUILD_ID_PREFIX = "255F1313E400E1315AF9B4B4DDC73F4E"  # v262144
SJIS_TABLE_VA = 0x1538E4
NSO_HEADER_SIZE = 0x100

# 18 Türkçe harf → kullanılmayan ardışık Shift-JIS çift-bayt yuvaları (0x8540..0x8551)
TURKISH_SJIS_MAP: dict[str, bytes] = {
    "ç": b"\x85\x40",
    "Ç": b"\x85\x41",
    "ğ": b"\x85\x42",
    "Ğ": b"\x85\x43",
    "ı": b"\x85\x44",
    "İ": b"\x85\x45",
    "ö": b"\x85\x46",
    "Ö": b"\x85\x47",
    "ş": b"\x85\x48",
    "Ş": b"\x85\x49",
    "ü": b"\x85\x4a",
    "Ü": b"\x85\x4b",
    "â": b"\x85\x4c",
    "Â": b"\x85\x4d",
    "î": b"\x85\x4e",
    "Î": b"\x85\x4f",
    "û": b"\x85\x50",
    "Û": b"\x85\x51",
}

SJIS_TURKISH_REVERSE: dict[bytes, str] = {v: k for k, v in TURKISH_SJIS_MAP.items()}


def _sjis_table_index(b1: int, b2: int) -> int:
    if 0x81 <= b1 <= 0x9F:
        lead = b1 - 0x81
    elif 0xE0 <= b1 <= 0xFC:
        lead = (b1 - 0xE0) + (0x9F - 0x81 + 1)
    else:
        raise FormatError(f"Geçersiz Shift-JIS ilk bayt: 0x{b1:02X}")
    if 0x40 <= b2 <= 0x7E:
        trail = b2 - 0x40
    elif 0x80 <= b2 <= 0xFC:
        trail = b2 - 0x40 - 1
    else:
        raise FormatError(f"Geçersiz Shift-JIS ikinci bayt: 0x{b2:02X}")
    return lead * 188 + trail


def build_ips32(records: list[tuple[int, bytes]]) -> bytes:
    """(file_offset, payload) çiftlerinden IPS32 yaması üretir."""
    out = bytearray(b"IPS32")
    for off, payload in records:
        if len(payload) == 0 or len(payload) > 0xFFFF:
            raise FormatError("IPS32 kayıt boyutu 1..65535 bayt arasında olmalıdır.")
        out.extend(struct.pack(">IH", off, len(payload)))
        out.extend(payload)
    out.extend(b"EEOF")
    return bytes(out)


def turkish_sjis_table_ips_record() -> tuple[int, bytes]:
    """0x8540..0x8551 Shift-JIS → UCS-2 Türkçe eşleme IPS32 kaydını döndürür."""
    base_idx = _sjis_table_index(0x85, 0x40)
    va = SJIS_TABLE_VA + base_idx * 2
    file_off = va + NSO_HEADER_SIZE
    payload = b"".join(struct.pack("<H", ord(ch)) for ch in TURKISH_SJIS_MAP)
    return file_off, payload


# v262144 `.rodata` içindeki gömülü sistem/onay/uyarı/bölüm UI dizgilerinin (VA, max_utf8_bytes) listesi.
# Güvenli yerinde UTF-8 IPS32 yaması: her dizgi kendi NUL sonlu alanına sığdırılır.
UI_STRING_SLOTS_V262144: dict[str, tuple[int, int]] = {
    "ui:dlc_missing_save": (0x13C830, 140),
    "ui:no_error_start": (0x13D2F4, 60),
    "ui:scene_jump_confirm": (0x13DC11, 68),
    "ui:update_required_save": (0x13E029, 260),
    "ui:auto_sleep_notice": (0x13EA5B, 153),
    "ui:cursor_current_pos": (0x13F255, 43),
    "ui:heroine_select": (0x13F281, 18),
    "ui:start_normal": (0x1407D7, 15),
    "ui:save_updating": (0x141947, 134),
    "ui:view_tips": (0x141BCE, 13),
    "ui:shortcut_confirm": (0x14238C, 77),
    "ui:reset_settings": (0x14298F, 60),
    "ui:no_data": (0x142E0E, 27),
    "ui:prev_chapter_confirm": (0x143040, 65),
    "ui:fragments_menu_confirm": (0x143082, 74),
    "ui:save_satoko_lose_mem": (0x1436DF, 45),
    "ui:next_chapter_confirm": (0x144B33, 89),
    "ui:yes": (0x144B8D, 6),
    "ui:stop_fragments_confirm": (0x144C73, 95),
    "ui:current_pos": (0x144CD3, 24),
    "ui:corrupt_save_notice": (0x144FD2, 119),
    "ui:no": (0x14527B, 9),
    "ui:tips_menu_confirm": (0x145871, 60),
    "ui:cursor_pos": (0x145939, 18),
    "ui:save_confirm": (0x145C6F, 51),
    "ui:load_confirm": (0x146FBF, 45),
    "ui:delete_confirm": (0x146FED, 69),
    "ui:return_title_confirm": (0x14726A, 89),
    "ui:overwrite_confirm": (0x1476DE, 89),
    "ui:top": (0x147952, 6),
    "ui:demo_save_found": (0x147D84, 83),
    "ui:leave_satoko_keep_mem": (0x148062, 45),
    "ui:char_rena": (0x13C42D, 6),
    "ui:char_mion": (0x13FAC2, 6),
    "ui:char_satoko": (0x13DC07, 9),
    "ui:char_natsumi": (0x144CF3, 6),
    "ui:kakera_link": (0x13D0E5, 15),
    "ui:kakera_flick": (0x1401CD, 15),
    "ui:kakera_play": (0x1466D3, 15),
    "ui:kakera_spin": (0x147A34, 15),
}


def build_ui_ips_records(translations: dict[str, str]) -> list[tuple[int, bytes]]:
    """`UI_STRING_SLOTS_V262144` anahtarları için güvenli UTF-8 IPS32 kayıtları üretir."""
    records: list[tuple[int, bytes]] = []
    for key, text in translations.items():
        slot = UI_STRING_SLOTS_V262144.get(key)
        if slot is None:
            continue
        va, max_bytes = slot
        raw = text.encode("utf-8")
        if len(raw) > max_bytes:
            raise FormatError(f"ExeFS UI dizgisi '{key}' sınırı aşıyor ({len(raw)} > {max_bytes} bayt).")
        padded = raw + b"\x00" * (max_bytes - len(raw))
        records.append((va + NSO_HEADER_SIZE, padded))
    return records


def build_turkish_exefs_ips(code: bytes, ui_translations: dict[str, str] | None = None) -> dict[str, bytes]:
    """`exefs_patches(code)` kancası için {build_id: ips32_bytes} sözlüğü üretir."""
    # Yalnızca doğrulanan v262144 imajına yama üret; bilinmeyen sürümde boş dön.
    # (İmza kontrolü: SJIS tablosu başlangıcı 0x8140..0x8144 = 3000,3001,3002,FF0C,FF0E)
    expected = struct.pack("<5H", 0x3000, 0x3001, 0x3002, 0xFF0C, 0xFF0E)
    if expected not in code:
        return {}
    records = [turkish_sjis_table_ips_record()]
    if ui_translations:
        records.extend(build_ui_ips_records(ui_translations))
    return {TARGET_BUILD_ID_PREFIX + "C7AFCE62": build_ips32(records)}
