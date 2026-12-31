"""KINGDOM HEARTS HD 1.5+2.5 ReMIX ExeFS `main` IPS32 yaması.

Ham `NSO0` dosyasının `.rodata` ve `.data` bölümlerini LZ4 ile açıp **gerçek sanal bellek
adreslerini** (`r_loc + ofset`, `d_loc + ofset`) hesaplar ve dinamik Build ID ile IPS32 yaması
üretir (`IPS ofseti = sanal_adres + 0x100`). Yalnızca özgün bayt uzunluğuna sığan yerinde
değişiklikler yazılır; `.dynstr` / çalışma anı belleğine taşma yapılmaz.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping

import lz4.block

IPS32_HEADER = b"IPS32"
IPS32_EOF = b"EEOF"
NSO_HEADER_OFFSET = 0x100

# Program `main` NSO içinde bulunan İngilizce kayıt/sistem uyarı dizgileri (UTF-8 / ASCII)
SYSTEM_STRINGS: tuple[tuple[str, str], ...] = (
    (
        "Save data is corrupt and will be deleted.Creating new save data.",
        "Kayit verisi bozuk, silinecek. Yeni kayit verisi olusturuluyor.",
    ),
    (
        "Save data is corrupt. Failed to load game data.",
        "Kayit verisi bozuk. Oyun verisi yuklenemedi.",
    ),
    (
        "Failed to save game data.",
        "Oyun kaydedilemedi.",
    ),
    (
        "Failed to delete game data.",
        "Oyun verisi silinemedi.",
    ),
)


def extract_build_id(nso_raw: bytes) -> str | None:
    """NSO0 başlığından Build ID'yi (sondaki sıfır baytlar kırpılmış) okur."""
    if len(nso_raw) >= 0x60 and nso_raw[:4] == b"NSO0":
        bid = nso_raw[0x40:0x60].rstrip(b"\x00")
        return bid.hex().upper() if bid else None
    return None


def _read_nso_sections(nso_raw: bytes) -> list[tuple[int, bytes]]:
    """NSO0 başlığından `(sanal_adres, çözülmüş_bölüm)` listesini (`.rodata`, `.data`) okur."""
    if len(nso_raw) < 0x100 or nso_raw[:4] != b"NSO0":
        return []
    flags, = struct.unpack_from("<I", nso_raw, 0x0C)
    r_off, r_loc, r_sz = struct.unpack_from("<III", nso_raw, 0x20)
    d_off, d_loc, d_sz = struct.unpack_from("<III", nso_raw, 0x30)
    _t_csz, r_csz, d_csz = struct.unpack_from("<III", nso_raw, 0x60)

    sections: list[tuple[int, bytes]] = []
    for off, loc, sz, csz, comp_flag in (
        (r_off, r_loc, r_sz, r_csz, bool(flags & 2)),
        (d_off, d_loc, d_sz, d_csz, bool(flags & 4)),
    ):
        if sz == 0:
            continue
        blob = nso_raw[off : off + (csz if comp_flag else sz)]
        data = lz4.block.decompress(blob, uncompressed_size=sz) if comp_flag else blob
        sections.append((loc, data))
    return sections


def build_ips32(records: list[tuple[int, bytes]]) -> bytes:
    """`(offset, payload)` kayıtlarından IPS32 ikili dosyası üretir."""
    out = bytearray(IPS32_HEADER)
    for offset, payload in sorted(records, key=lambda r: r[0]):
        if not payload or len(payload) > 0xFFFF:
            continue
        out.extend(struct.pack(">IH", offset, len(payload)))
        out.extend(payload)
    out.extend(IPS32_EOF)
    return bytes(out)


def make_exefs_patches(
    nso_raw: bytes | None,
    *,
    build_id: str | None = None,
    replacements: Mapping[str, str] | None = None,
) -> dict[str, bytes]:
    """Ham `NSO0` dosyasından gerçek sanal adreslerle `{BuildID: ips32_bytes}` haritası üretir."""
    if not nso_raw or len(nso_raw) < 0x100 or nso_raw[:4] != b"NSO0":
        return {}
    bid = build_id or extract_build_id(nso_raw)
    if not bid:
        return {}
    sections = _read_nso_sections(nso_raw)
    if not sections:
        return {}

    pairs = list(replacements.items()) if replacements is not None else list(SYSTEM_STRINGS)
    records: list[tuple[int, bytes]] = []
    for src, dst in pairs:
        src_b = src.encode("utf-8") + b"\x00"
        dst_b = dst.encode("utf-8") + b"\x00"
        if len(dst_b) > len(src_b):
            continue
        padded = dst_b + b"\x00" * (len(src_b) - len(dst_b))
        for sec_va, sec_data in sections:
            pos = 0
            while True:
                idx = sec_data.find(src_b, pos)
                if idx < 0:
                    break
                records.append((sec_va + idx + NSO_HEADER_OFFSET, padded))
                pos = idx + len(src_b)
    if not records:
        return {}
    return {bid: build_ips32(records)}
