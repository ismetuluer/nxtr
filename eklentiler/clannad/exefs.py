"""CLANNAD ExeFS `main` sistem/ayar metinleri ve IPS32 yaması üreticisi.

217 sistem/ayar metni (Ayarlar menüsü, aylar, ipuçları, açılış uyarısı) `SCRIPT.PAK>_SYSTEM_MENU`
sanal üyesi üzerinden NXTR çeviri tablosuna aktarılır; dışa aktarmada `exefs_patches(code)` kancası
bu çevirilerden `CF38595316BAA425E792CE5CD122DFC6.ips` (IPS32) dosyasını üretir.
"""

from __future__ import annotations

import json
import re
import struct
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from nxceviri.core.formats.base import ControlCode, FormatError, TextEntry
from nxceviri.core.translate import placeholders

BUILD_ID = "CF38595316BAA425E792CE5CD122DFC6"
SYSTEM_MENU_MEMBER = "_SYSTEM_MENU"
SYSTEM_MENU_MAGIC = b"NXSM\x00\x01"
RO_DELTA = 0x110
# 0x212640..0x232640 arası oyunun `uint16_t sjis_to_utf16[65536]` tablosudur;
# açılıştaki `0x003090` döngüsü bu aralıktaki her sıfır olmayan 2-bayt hizalı
# `u16` değerini ters tabloya (`reverse_table[u16] = i`) yazar.
# 0x213000..0x21F000 (48 KB) Shift-JIS'te kullanılmayan tamamen sıfır bölgedir;
# her UTF-8 dizgisi bitirici `\x00` baytı ÇİFT adrese gelecek şekilde hizalanır
# (tek bayt uzunluklu dizgiler tek adresten başlar). Böylece hiçbir hizalı u16
# `(ascii, 0x00)` = `0x00XX` olmaz ve ASCII/Latin/Türkçe ters tablo girişleri
# (örn. shader dosya adları `fill.vsbin`, `texture2d.vsbin`) asla bozulmaz.
CAVE_START_VADDR = 0x213000
CAVE_END_VADDR = 0x21F000

_FMT_RE = re.compile(r"%(?:\d*\.?\d*[dsufxX]|%)")
_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class MainStringSpec:
    key: str
    orig_va: int
    enc: str  # "utf-8" | "utf-16-le"
    adrp: tuple[tuple[int, int, int], ...]  # (pc, rd1, rd2)
    rela: tuple[int, ...]  # rela_vaddr


def load_specs() -> list[MainStringSpec]:
    raw = json.loads((_DIR / "exefs_specs.json").read_text(encoding="utf-8"))
    return [
        MainStringSpec(
            key=str(item["key"]),
            orig_va=int(item["orig_va"]),
            enc=str(item["enc"]),
            adrp=tuple((int(a[0]), int(a[1]), int(a[2])) for a in item["adrp"]),
            rela=tuple(int(r) for r in item["rela"]),
        )
        for item in raw
    ]


def load_default_en_texts() -> dict[str, str]:
    path = _DIR / "system_menu_en.json"
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {str(k): str(v) for k, v in raw.items()}


def build_system_menu_blob(texts: Mapping[str, str]) -> bytes:
    payload = json.dumps(dict(texts), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return SYSTEM_MENU_MAGIC + payload


def default_system_menu_blob() -> bytes:
    return build_system_menu_blob(load_default_en_texts())


def is_system_menu_blob(data: bytes) -> bool:
    return data.startswith(SYSTEM_MENU_MAGIC)


def _encode_fmt(text: str) -> tuple[str, tuple[ControlCode, ...]]:
    codes: list[ControlCode] = []
    parts: list[str] = []
    last = 0
    for m in _FMT_RE.finditer(text):
        parts.append(text[last : m.start()])
        tok = m.group(0)
        codes.append(ControlCode(raw=tok.encode("utf-8"), label="Biçim belirteci"))
        parts.append(placeholders.token(len(codes)))
        last = m.end()
    parts.append(text[last:])
    return "".join(parts), tuple(codes)


def _decode_fmt(key: str, source: str, translated: str, codes: tuple[ControlCode, ...]) -> str:
    errs = placeholders.problems(source, translated)
    if errs:
        raise FormatError(
            f"“{key}” sistem metninde biçim kodu hatası: {errs[0]}",
            "⟦1⟧, ⟦2⟧ yer tutucularını koruyun.",
            key=key,
        )
    out = translated
    for i, code in enumerate(codes, start=1):
        out = out.replace(placeholders.token(i), code.raw.decode("utf-8"))
    return out


def parse_system_menu_blob(data: bytes) -> dict[str, str]:
    if not is_system_menu_blob(data):
        raise FormatError("Geçersiz sistem menüsü verisi.")
    try:
        raw = json.loads(data[len(SYSTEM_MENU_MAGIC) :].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FormatError(f"Sistem menüsü verisi bozuk: {exc}") from exc
    if not isinstance(raw, dict):
        raise FormatError("Sistem menüsü verisi sözlük değil.")
    return {str(k): str(v) for k, v in raw.items()}


def extract_system_menu(data: bytes) -> list[TextEntry]:
    texts = parse_system_menu_blob(data)
    entries: list[TextEntry] = []
    for idx, (key, raw_text) in enumerate(texts.items()):
        src, codes = _encode_fmt(raw_text)
        entries.append(TextEntry(key=key, index=idx, source=src, codes=codes, context=f"exefs/{key}"))
    return entries


def inject_system_menu(data: bytes, translations: Mapping[str, str]) -> tuple[bytes, dict[str, str]]:
    """Sistem metinlerini günceller; (yeni_blob, değişen_çeviriler) döndürür."""
    texts = parse_system_menu_blob(data)
    if not translations:
        return data, {}

    updated = dict(texts)
    changed: dict[str, str] = {}
    for key, new_val in translations.items():
        if key not in texts:
            raise FormatError(f"Bilinmeyen sistem metni anahtarı: “{key}”.", key=key)
        src, codes = _encode_fmt(texts[key])
        decoded = _decode_fmt(key, src, new_val, codes)
        if decoded != texts[key]:
            updated[key] = decoded
            changed[key] = decoded

    if not changed:
        return data, {}
    return build_system_menu_blob(updated), changed


def encode_adrp_add(pc: int, target_vaddr: int, rd1: int, rd2: int) -> bytes:
    """AArch64 `ADRP X{rd1}, #page` + `ADD X{rd2}, X{rd1}, #pageoff` 8 baytını kodlar."""
    page_delta = (target_vaddr >> 12) - (pc >> 12)
    if not (-(1 << 20) <= page_delta < (1 << 20)):
        raise FormatError(f"ADRP menzili aşıldı: pc=0x{pc:x}, hedef=0x{target_vaddr:x}")
    imm21 = page_delta & 0x1FFFFF
    immlo = imm21 & 0x3
    immhi = (imm21 >> 2) & 0x7FFFF
    adrp = 0x90000000 | (immlo << 29) | (immhi << 5) | (rd1 & 0x1F)
    imm12 = target_vaddr & 0xFFF
    add = 0x91000000 | (imm12 << 10) | ((rd1 & 0x1F) << 5) | (rd2 & 0x1F)
    return struct.pack("<2I", adrp, add)


def decode_adrp_add(ins1: int, ins2: int, pc: int) -> int | None:
    if (ins1 & 0x9F000000) != 0x90000000 or (ins2 & 0xFFC00000) != 0x91000000:
        return None
    rd1 = ins1 & 0x1F
    rn2 = (ins2 >> 5) & 0x1F
    if rn2 != rd1:
        return None
    immlo = (ins1 >> 29) & 0x3
    immhi = (ins1 >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    page = (pc & ~0xFFF) + (imm << 12)
    return page + ((ins2 >> 10) & 0xFFF)


def encode_ips32(records: list[tuple[int, bytes]]) -> bytes:
    """(vaddr, baytlar) listesini IPS32 biçimine kodlar (IPS ofseti = vaddr + 0x100)."""
    out = bytearray(b"IPS32")
    for vaddr, payload in sorted(records, key=lambda r: r[0]):
        pos = 0
        while pos < len(payload):
            chunk = payload[pos : pos + 0xFFFF]
            ips_off = vaddr + 0x100 + pos
            out.extend(struct.pack(">IH", ips_off, len(chunk)))
            out.extend(chunk)
            pos += len(chunk)
    out.extend(b"EEOF")
    return bytes(out)


def verify_main_version(code: bytes, specs: list[MainStringSpec]) -> bool:
    """`code` baytlarının Update 1.0.7 (`CF38595316BAA425E792CE5CD122DFC6`) ile uyuştuğunu doğrular."""
    if len(code) < CAVE_END_VADDR - RO_DELTA:
        return False
    checked = 0
    for spec in specs:
        if not spec.adrp:
            continue
        pc, _rd1, _rd2 = spec.adrp[0]
        if pc + 8 > len(code):
            return False
        ins1, ins2 = struct.unpack_from("<2I", code, pc)
        if decode_adrp_add(ins1, ins2, pc) != spec.orig_va:
            return False
        checked += 1
        if checked >= 5:
            break
    return checked > 0


def _orig_ro_string_len(code: bytes, orig_va: int, enc: str) -> int:
    """`.ro` içindeki özgün dizginin sonlandırıcı dahil bayt uzunluğunu ölçer."""
    off = orig_va - RO_DELTA
    if off < 0 or off >= len(code):
        return 0
    if enc == "utf-16-le":
        n = 0
        while off + n + 1 < len(code) and (code[off + n] != 0 or code[off + n + 1] != 0):
            n += 2
        return n + 2 if off + n + 1 < len(code) else 0
    nul = code.find(b"\x00", off)
    return (nul - off + 1) if nul != -1 else 0


def build_ips_patch(
    code: bytes, translations: Mapping[str, str], specs: list[MainStringSpec] | None = None
) -> dict[str, bytes]:
    """Çevrilen sistem metinlerinden IPS32 program yaması üretir."""
    if not translations:
        return {}
    spec_list = load_specs() if specs is None else specs
    if not verify_main_version(code, spec_list):
        raise FormatError(
            "ExeFS `main` sürümü beklenen CLANNAD 1.0.7 sürümüyle uyuşmuyor; IPS yaması üretilmedi.",
            "CLANNAD Update 1.0.7 (v458752) dosyasını eklediğinizden emin olun.",
        )

    records: list[tuple[int, bytes]] = []
    cursor = CAVE_START_VADDR

    for spec in spec_list:
        text = translations.get(spec.key)
        if text is None:
            continue

        if spec.enc == "utf-16-le":
            encoded = text.encode("utf-16-le") + b"\x00\x00"
            orig_len = _orig_ro_string_len(code, spec.orig_va, spec.enc)
            if len(encoded) > orig_len:
                raise FormatError(
                    f"UTF-16LE sistem metni özgün alanına sığmıyor ({len(encoded)} > {orig_len} bayt).",
                    "Açılış uyarısı metnini biraz kısaltın.",
                    key=spec.key,
                )
            # UTF-16LE metni .ro'daki özgün yerine yaz (0x212640 tablosuna hiç dokunmaz)
            records.append((spec.orig_va, encoded))
            continue

        raw = text.encode("utf-8")
        encoded = raw + b"\x00"

        # 16-bayt hizalı yuva; tek uzunluklu dizgiyi +1 kaydırarak `\x00` baytını ÇİFT adrese koy
        aligned = (cursor + 15) & ~15
        if len(raw) % 2 == 1:
            aligned += 1
        if aligned + len(encoded) > CAVE_END_VADDR:
            raise FormatError(
                "ExeFS sistem metinleri için ayrılan güvenli boş alan doldu.",
                "Bazı uzun sistem açıklamalarını kısaltın.",
                key=spec.key,
            )
        cursor = aligned + len(encoded)
        records.append((aligned, encoded))

        for pc, rd1, rd2 in spec.adrp:
            records.append((pc, encode_adrp_add(pc, aligned, rd1, rd2)))
        for rela_va in spec.rela:
            records.append((rela_va, struct.pack("<Q", aligned)))

    if not records:
        return {}
    return {BUILD_ID: encode_ips32(records)}
