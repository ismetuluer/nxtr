"""SWF DefineFont3 + DefineFontAlignZones Türkçe karakter yamacısı testleri (elle üretilmiş SWF)."""

from __future__ import annotations

import importlib.util
import struct
import sys
import zlib
from pathlib import Path

KLASOR = Path(__file__).resolve().parents[1]


def _load_font_mod():
    if "eklenti_skyrim" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "eklenti_skyrim", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
        )
        assert spec is not None
        assert spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
    return sys.modules["eklenti_skyrim"].font


def _rect_shape(font_mod, x0: int, y0: int, x1: int, y1: int):
    return font_mod._Subpath(
        1,
        0,
        x0,
        y0,
        [("L", x1, y0), ("L", x1, y1), ("L", x0, y1), ("L", x0, y0)],
    )


def build_sample_swf(font_mod, *, compressed: bool = True) -> bytes:
    """i, I, s, S, g, G, ç, ö, ü, Ç, Ö, Ü gliflerini içeren küçük bir DefineFont3 SWF üretir."""
    glyphs: list[tuple[int, bytes, int, tuple[int, int, int, int]]] = []
    # i = gövde + üstte nokta (iki alt yol)
    i_subs = [_rect_shape(font_mod, 1000, -10000, 2000, 0), _rect_shape(font_mod, 1000, -14000, 2000, -12000)]
    glyphs.append((ord("i"), font_mod._encode_shape(i_subs), 3000, (1000, 2000, -14000, 0)))

    for ch in ("I", "s", "S", "g", "G", "ö", "ü", "Ç", "Ö", "Ü"):
        subs = [_rect_shape(font_mod, 500, -12000, 4500, 0)]
        glyphs.append((ord(ch), font_mod._encode_shape(subs), 5000, (500, 4500, -12000, 0)))

    # ç = gövde + altta çengel
    c_subs = [_rect_shape(font_mod, 500, -10000, 4500, 0), _rect_shape(font_mod, 2000, 500, 3000, 2500)]
    glyphs.append((ord("ç"), font_mod._encode_shape(c_subs), 5000, (500, 4500, -10000, 2500)))

    glyphs.sort(key=lambda g: g[0])
    ng = len(glyphs)
    fname = b"TestFont\x00"
    flags = 0x84  # HasLayout | WideCodes
    cur_off = (ng + 1) * 2
    offsets = []
    for _, sh, _, _ in glyphs:
        offsets.append(cur_off)
        cur_off += len(sh)
    ct_off = cur_off

    df3 = bytearray()
    df3 += struct.pack("<HBBB", 1, flags, 1, len(fname))
    df3 += fname
    df3 += struct.pack("<H", ng)
    for o in offsets:
        df3 += struct.pack("<H", o)
    df3 += struct.pack("<H", ct_off)
    for _, sh, _, _ in glyphs:
        df3 += sh
    df3 += struct.pack(f"<{ng}H", *(g[0] for g in glyphs))
    df3 += struct.pack("<hhh", 16000, 4000, 2000)
    df3 += struct.pack(f"<{ng}h", *(g[2] for g in glyphs))
    bw = font_mod._BitWriter()
    for _, _, _, box in glyphs:
        font_mod._write_rect(bw, box)
    df3 += bw.to_bytes()
    df3 += struct.pack("<H", 0)  # KerningCount = 0

    # DefineFontAlignZones (Tag 73): FontID(2) + hint(1) + ng * 10
    az = struct.pack("<HB", 1, 0) + b"".join(bytes([i]) * 10 for i in range(ng))

    # SWF header body: RECT(0..100, 0..100) + frameRate + frameCount
    hw = font_mod._BitWriter()
    font_mod._write_rect(hw, (0, 2000, 0, 2000))
    prefix = hw.to_bytes() + struct.pack("<HH", 0x1800, 1)

    body = (
        prefix
        + font_mod._encode_swf_tag(75, bytes(df3))
        + font_mod._encode_swf_tag(73, az)
        + font_mod._encode_swf_tag(0, b"")
    )
    sig = b"CWS" if compressed else b"FWS"
    head = sig + bytes([10]) + struct.pack("<I", 8 + len(body))
    return head + (zlib.compress(body) if compressed else body)


def test_swf_font_patch_adds_all_missing_turkish_letters() -> None:
    font_mod = _load_font_mod()
    raw = build_sample_swf(font_mod, compressed=True)
    before = font_mod.read_swf_font_codes(raw)["TestFont"]
    assert ord("ğ") not in before
    assert ord("ı") not in before

    patched, notes = font_mod.patch_swf_fonts(raw)
    assert len(notes) == 1
    assert "TestFont" in notes[0]

    after = font_mod.read_swf_font_codes(patched)["TestFont"]
    for ch in "çğıİöşüÇĞÖŞÜ":
        assert ord(ch) in after, f"Eksik harf: {ch}"

    # İkinci kez çalıştırılınca değişiklik yapmamalı (idempotent)
    patched2, notes2 = font_mod.patch_swf_fonts(patched)
    assert notes2 == ()
    assert patched2 == patched


def test_fontconfig_adds_turkish_valid_name_chars() -> None:
    font_mod = _load_font_mod()
    raw = b'fontlib "Interface\\fonts_en.swf"\r\nvalidNameChars "abcABC\xc3\xa7\xc3\xb6\xc3\xbc"\r\n'
    out = font_mod.patch_fontconfig(raw).decode("utf-8")
    for ch in "çğıİöşüÇĞÖŞÜ":
        assert ch in out
