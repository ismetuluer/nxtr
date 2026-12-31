"""Sahne içi sabit TextMeshProUGUI (offset=196) UI etiketleri için Türkçe yamacı."""

from __future__ import annotations

import struct

import UnityPy

# Dar buton/sekme alanlarına sığacak kısa Türkçe karşılıklar
UI_TEXT_MAP: dict[str, str] = {
    "Sound\n": "Ses\n",
    "Sound": "Ses",
    "Voice": "Konuşma",
    "Text": "Metin",
    "System": "Sistem",
    "Help": "Yardım",
    "On": "Açık",
    "Off": "Kapalı",
    "on": "açık",
    "off": "kapalı",
    "Art Gallery": "Sanat Galerisi",
    "Concert Hall": "Konser Salonu",
    "Voice Collection": "Ses Koleksiyonu",
    "Illustrations": "İllüstrasyonlar",
    "Reincarnation": "Reenkarnasyon",
    "-Reincarnation-": "-Reenkarnasyon-",
    "A Requiem for\nInnocence": "Masumiyet İçin\nAğıt",
    "-A Requiem for Innocence-": "-Masumiyet İçin Ağıt-",
    "- A Requiem for Innocence-\n": "-Masumiyet İçin Ağıt-\n",
    "The House in Fata Morgana": "Fata Morgana'nın Konağı",
    "The house in fata morgana": "Fata Morgana'nın Konağı",
    "NO\u3000DATA": "VERİ YOK",
    "Q.Save": "H.Kayıt",
    "Q.Load": "H.Yükle",
    "Save": "Kayıt",
    "Pause\n": "Duraklat\n",
    "Playback": "Oynat",
    "Other": "Diğer",
}

UI_LEVEL_PATHS = (
    "Data/level2",
    "Data/level3",
    "Data/level5",
    "Data/level7",
    "Data/level8",
    "Data/level9",
    "Data/level12",
    "Data/level13",
)

GLOBAL_METADATA_PATH = "Data/Managed/Metadata/global-metadata.dat"

# global-metadata.dat (IL2CPP v24) ButtonCaption ve UI string literalleri:
# Kısa karşılıklar yerinde güncellenir; orijinalden uzun karşılıklar için
# stringLiteralData bölümü dosya sonuna kopyalanıp genişletilir (diğer bölüm ofsetleri değişmez).
METADATA_LITERAL_PATCHES: dict[int, tuple[bytes, str]] = {
    250: (b"Another", "Diğer"),
    251: (b"Scroll", "Gezin"),
    252: (b"Hide", "Gizle"),
    253: (b"Prev", "Önceki"),
    254: (b"Next", "Sonraki"),
    255: (b"Back", "Geri"),
    445: (b"Choose", "Seç"),
    446: (b"Voice Save", "Ses Kaydet"),
    447: (b"Playback", "Oynat"),
    12907: (b"NO DATA", "VERİ YOK"),
}


def patch_global_metadata(data: bytes) -> tuple[bytes, int]:
    """`global-metadata.dat` içindeki ButtonCaption ve UI literallerini Türkçeleştirir."""
    if len(data) < 24 or struct.unpack_from("<I", data, 0)[0] != 0xFAB11BAF:
        return data, 0
    lit_off, lit_sz = struct.unpack_from("<II", data, 8)
    data_off, data_sz = struct.unpack_from("<II", data, 16)
    out = bytearray(data)
    changed = 0
    overflows: list[tuple[int, bytes]] = []
    for idx, (expected_orig, tr_text) in METADATA_LITERAL_PATCHES.items():
        entry_pos = lit_off + idx * 8
        if entry_pos + 8 > lit_off + lit_sz:
            continue
        old_len, rel_off = struct.unpack_from("<II", out, entry_pos)
        abs_off = data_off + rel_off
        if old_len != len(expected_orig) or abs_off + old_len > data_off + data_sz:
            continue
        if bytes(out[abs_off : abs_off + old_len]) != expected_orig:
            continue
        new_bytes = tr_text.encode("utf-8")
        if len(new_bytes) <= old_len:
            out[abs_off : abs_off + len(new_bytes)] = new_bytes
            if len(new_bytes) < old_len:
                out[abs_off + len(new_bytes) : abs_off + old_len] = b"\x00" * (old_len - len(new_bytes))
            struct.pack_into("<I", out, entry_pos, len(new_bytes))
        else:
            overflows.append((entry_pos, new_bytes))
        changed += 1
    if changed == 0:
        return data, 0
    if overflows:
        if len(out) % 4:
            out.extend(b"\x00" * (4 - (len(out) % 4)))
        new_data_off = len(out)
        out.extend(out[data_off : data_off + data_sz])
        for entry_pos, new_bytes in overflows:
            new_rel_off = len(out) - new_data_off
            out.extend(new_bytes)
            struct.pack_into("<II", out, entry_pos, len(new_bytes), new_rel_off)
        if len(out) % 4:
            out.extend(b"\x00" * (4 - (len(out) % 4)))
        new_data_sz = len(out) - new_data_off
        struct.pack_into("<II", out, 16, new_data_off, new_data_sz)
    return bytes(out), changed


def patch_tmpro_monobehaviour(raw: bytes, mapping: dict[str, str] | None = None) -> bytes | None:
    """TextMeshProUGUI ham baytındaki `m_text` (offset=196, 4-bayt hizalı) alanını Türkçeleştirir."""
    table = mapping if mapping is not None else UI_TEXT_MAP
    if len(raw) < 204 or b"CullStateChangedEvent" not in raw[:196]:
        return None
    slen = struct.unpack_from("<I", raw, 196)[0]
    old_padded = (slen + 3) & ~3
    if slen == 0 or 200 + old_padded > len(raw):
        return None
    try:
        src = raw[200 : 200 + slen].decode("utf-8")
    except UnicodeDecodeError:
        return None
    dst = table.get(src)
    if dst is None or dst == src:
        return None
    dst_bytes = dst.encode("utf-8")
    new_padded = (len(dst_bytes) + 3) & ~3
    pad = b"\x00" * (new_padded - len(dst_bytes))
    return raw[:196] + struct.pack("<I", len(dst_bytes)) + dst_bytes + pad + raw[200 + old_padded :]


def patch_assets_ui_texts(data: bytes) -> tuple[bytes, int]:
    """Bir `.assets` veya `level*` dosyasındaki sabit `TextMeshProUGUI` etiketlerini Türkçeleştirir."""
    env = UnityPy.load(data)
    changed = 0
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        raw = obj.get_raw_data()
        patched = patch_tmpro_monobehaviour(raw)
        if patched is not None:
            obj.set_raw_data(patched)
            changed += 1
    if changed == 0:
        return data, 0
    return env.file.save(), changed
