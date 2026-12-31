"""STEINS;GATE RE:BOOT ExeFS `main` İngilizce sistem dizgileri ve IPS32 yaması.

ExeFS `main` NSO içinde 12 adet kullanıcıya dönük kayıt/yükleme/silme/iptal İngilizce sistem
dizgisi bulunur. Bu dizgiler `config_info.psb.m>_EXEFS_MAIN` sanal üyesi olarak çeviri tablosuna
eklenir; dışa aktarmada `exefs_patches(code)` ile IPS32 yamasına (`<build_id>.ips`) dönüştürülür.
"""

from __future__ import annotations

import json
import struct
from collections.abc import Mapping

from nxceviri.core.formats.base import FormatError, TextEntry

EXEFS_MEMBER_NAME = "_EXEFS_MAIN"
_BLOB_MAGIC = b"SGREXEFS1\0"

#: ExeFS `main` içindeki 12 kullanıcıya dönük İngilizce sistem/kayıt/yükleme/silme dizgisi.
EXEFS_STRINGS: tuple[tuple[str, str, str], ...] = (
    ("exefs:save_completed", "Save Complated.", "Kayıt tamamlandı bildirimi"),
    ("exefs:load_completed", "Load Complated.", "Yükleme tamamlandı bildirimi"),
    ("exefs:delete_completed", "Delete Complated.", "Silme tamamlandı bildirimi"),
    ("exefs:save_failed", "Save Failed.", "Kayıt başarısız bildirimi"),
    ("exefs:load_failed", "Load Failed.", "Yükleme başarısız bildirimi"),
    ("exefs:delete_failed", "Delete Failed.", "Silme başarısız bildirimi"),
    ("exefs:cancel_menu", "Cancel this menu?", "Menü iptal onayı"),
    ("exefs:overwrite_file", "Overwrite a file?", "Dosya üzerine yazma onayı"),
    ("exefs:overwrite_broken", "Overwrite a broken file?", "Bozuk dosya üzerine yazma onayı"),
    ("exefs:delete_file", "Delete a file?", "Dosya silme onayı"),
    ("exefs:no_space", "No enough space on disk.", "Disk alanı yetersiz uyarısı"),
    ("exefs:load_critical", "Load this critical file?", "Kritik dosya yükleme onayı"),
)

#: Bilinen Base (v0) ve Update (v1.0.4) NSO modül yapı kimlikleri (kod SHA-256 -> IPS dosya adı).
KNOWN_BUILD_IDS: dict[str, str] = {}


def is_exefs_blob(head: bytes) -> bool:
    return head.startswith(_BLOB_MAGIC)


def build_virtual_blob(code: bytes | None = None) -> bytes:
    """ExeFS dizgilerini taşıyan sanal blob üretir (`code` verilmezse tüm 12 sabit dizgi eklenir)."""
    items: list[dict[str, object]] = []
    for key, src, ctx in EXEFS_STRINGS:
        raw = src.encode("utf-8")
        if code is not None and (raw + b"\x00") not in code:
            continue
        items.append({"key": key, "source": src, "max_bytes": len(raw), "context": ctx})
    return _BLOB_MAGIC + json.dumps(items, ensure_ascii=False).encode("utf-8")


def _parse_blob(data: bytes) -> list[dict[str, object]]:
    if not is_exefs_blob(data):
        raise FormatError("Geçersiz ExeFS sanal metin verisi.")
    try:
        items = json.loads(data[len(_BLOB_MAGIC) :].decode("utf-8"))
    except Exception as exc:
        raise FormatError(f"ExeFS sanal metin verisi çözülemedi: {exc}") from exc
    if not isinstance(items, list):
        raise FormatError("ExeFS sanal metin listesi geçersiz.")
    return items


def extract_exefs(data: bytes) -> list[TextEntry]:
    items = _parse_blob(data)
    entries: list[TextEntry] = []
    for idx, it in enumerate(items):
        key = str(it["key"])
        src = str(it["source"])
        max_b = int(it["max_bytes"])  # type: ignore[arg-type]
        ctx = str(it.get("context", ""))
        entries.append(TextEntry(key=key, index=idx, source=src, codes=[], max_length=max_b, context=ctx))
    return entries


def inject_exefs(data: bytes, translations: Mapping[str, str]) -> tuple[bytes, dict[str, str]]:
    """Çevirileri sanal blob'a uygular; değişen {key: çeviri} sözlüğünü de döndürür."""
    if not translations:
        return data, {}
    items = _parse_blob(data)
    by_key = {str(it["key"]): it for it in items}
    changed: dict[str, str] = {}
    for k, tr in translations.items():
        if k not in by_key:
            raise FormatError(f"Bilinmeyen ExeFS anahtarı: '{k}'", key=k)
        it = by_key[k]
        max_b = int(it["max_bytes"])  # type: ignore[arg-type]
        enc = tr.encode("utf-8")
        if len(enc) > max_b:
            raise FormatError(
                f"'{k}' çevirisi çok uzun ({len(enc)} bayt > en fazla {max_b} bayt).",
                key=k,
            )
        if tr != str(it["source"]):
            it["source"] = tr
            changed[k] = tr
    if not changed:
        return data, {}
    return _BLOB_MAGIC + json.dumps(items, ensure_ascii=False).encode("utf-8"), changed


def _encode_ips32(records: list[tuple[int, bytes]]) -> bytes:
    """(dosya_ofseti, baytlar) listesini IPS32 biçimine kodlar."""
    out = bytearray(b"IPS32")
    for off, payload in sorted(records):
        if off < 0 or off > 0xFFFFFFFF or len(payload) > 0xFFFF:
            raise FormatError(f"IPS32 kaydı sınır dışında: ofset={off:#x}, boy={len(payload)}")
        out.extend(struct.pack(">IH", off, len(payload)))
        out.extend(payload)
    out.extend(b"EEOF")
    return bytes(out)


def _extract_build_id(code: bytes) -> str | None:
    """Açılmış NSO kodundan ELF GNU build-id notunu arar (varsa)."""
    marker = b"GNU\x00"
    pos = code.find(marker)
    while pos != -1:
        if pos >= 12:
            namesz, descsz, ntype = struct.unpack_from("<III", code, pos - 12)
            if namesz == 4 and ntype == 3 and 16 <= descsz <= 32:
                bid = code[pos + 4 : pos + 4 + descsz].rstrip(b"\x00")
                if len(bid) >= 16:
                    return bid.hex().upper()
        pos = code.find(marker, pos + 4)
    return None


def build_ips32_patches(
    code: bytes,
    translations: Mapping[str, str],
    build_id: str | None = None,
) -> dict[str, bytes]:
    """`code` içindeki orijinal ExeFS dizgilerinin ofsetlerini bulup IPS32 yaması üretir."""
    if not translations:
        return {}
    by_key = {k: src for k, src, _ in EXEFS_STRINGS}
    records: list[tuple[int, bytes]] = []
    for k, tr in translations.items():
        orig = by_key.get(k)
        if orig is None or tr == orig:
            continue
        orig_bytes = orig.encode("utf-8") + b"\x00"
        new_bytes = tr.encode("utf-8")
        if len(new_bytes) > len(orig.encode("utf-8")):
            raise FormatError(f"'{k}' çevirisi ExeFS alanına sığmıyor.", key=k)
        padded = new_bytes + b"\x00" * (len(orig_bytes) - len(new_bytes))
        pos = code.find(orig_bytes)
        if pos == -1:
            continue
        # IPS32 ofseti = bellek adresi + 0x100 (NSO başlık ofseti)
        records.append((pos + 0x100, padded))

    if not records:
        return {}
    bid = build_id or _extract_build_id(code)
    if not bid:
        return {}
    return {bid: _encode_ips32(records)}
