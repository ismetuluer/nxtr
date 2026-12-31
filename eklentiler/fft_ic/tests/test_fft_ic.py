"""fft_ic eklentisi testleri. Gerçek oyun dosyası kullanılmaz; örnekler elle üretilir.

Çalıştırma (uygulama klasöründen): python -m pytest eklentiler/fft_ic/tests
"""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

import pytest

from nxceviri.core.formats.base import FormatError

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_fft_ic", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None
assert SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN


def build_pzdf(rows: list[tuple[int, str, str]]) -> bytes:
    """Elle üretilmiş küçük PZDF örneği: (id, metin, ses_yolu)."""
    count = len(rows)
    tbl_off = 0x30
    # 0x00..0x2f: 48 bayt başlık
    hdr = bytearray(tbl_off)
    hdr[0:4] = b"PZDF"
    struct.pack_into("<I", hdr, 4, 2)
    struct.pack_into("<II", hdr, 0x20, tbl_off, count)

    # Her kayıt 32 bayt; ardından küçük bir ikincil blok (16 bayt) + dizge havuzu
    entries = bytearray(count * 32)
    mid = bytearray(16)
    pool_base = tbl_off + len(entries) + len(mid)
    pool = bytearray()

    for i, (eid, text, voice) in enumerate(rows):
        eoff = tbl_off + i * 32
        t_pos = pool_base + len(pool)
        pool.extend(text.encode("utf-8") + b"\x00")
        v_pos = pool_base + len(pool)
        pool.extend(voice.encode("utf-8") + b"\x00")
        struct.pack_into("<IiIIiIII", entries, i * 32, eid, t_pos - eoff, 24, 0, v_pos - eoff, 0, 0, 0)

    return bytes(hdr + entries + mid + pool)


def build_nxdf_single(rows: list[tuple[int, int, str, str]]) -> bytes:
    """Elle üretilmiş tek-anahtarlı NXDF örneği: (id, tag_int, ad, aciklama)."""
    count = len(rows)
    tbl_off = 0x30
    hdr = bytearray(tbl_off)
    hdr[0:4] = b"NXDF"
    struct.pack_into("<IBBBB", hdr, 4, 1, 1, 2, 1, 0)
    struct.pack_into("<II", hdr, 0x20, tbl_off, count)

    idx_tbl = bytearray(count * 8)
    row_sz = 16  # [0:4]=tag_int, [4:8]=ad_rel(bd=4), [8:12]=aciklama_rel(bd=4), [12:16]=extra_int
    rows_buf = bytearray(count * row_sz)
    rows_base = tbl_off + len(idx_tbl)
    pool_base = rows_base + len(rows_buf)
    pool = bytearray(b"\x00")  # paylaşılan boş dizge pool_base konumunda

    def add_str(s: str) -> int:
        if not s:
            return pool_base
        pos = pool_base + len(pool)
        pool.extend(s.encode("utf-8") + b"\x00")
        return pos

    for i, (rid, tag_int, name, desc) in enumerate(rows):
        eoff = tbl_off + i * 8
        roff = rows_base + i * row_sz
        struct.pack_into("<Ii", idx_tbl, i * 8, rid, roff - eoff)
        t_name = add_str(name)
        t_desc = add_str(desc)
        bd = roff + 4
        struct.pack_into("<IiiI", rows_buf, i * row_sz, tag_int, t_name - bd, t_desc - bd, 99)

    return bytes(hdr + idx_tbl + rows_buf + pool)


def build_nxdf_double(groups: list[tuple[int, list[tuple[int, str, str]]]]) -> bytes:
    """Elle üretilmiş çift-anahtarlı NXDF örneği: [(k1, [(k2, baslik, metin), ...]), ...]."""
    g_count = len(groups)
    total_sub = sum(len(sub) for _, sub in groups)
    g_off = 0x3C
    hdr = bytearray(g_off)
    hdr[0:4] = b"NXDF"
    struct.pack_into("<IBBBB", hdr, 4, 1, 2, 4, 0, 0)
    struct.pack_into("<II", hdr, 0x20, 0x1C, g_count)

    g_tbl = bytearray(g_count * 12)
    row_sz = 12  # [0:4]=flag, [4:8]=baslik_rel(bd=4), [8:12]=metin_rel(bd=4)
    body = bytearray()
    row_locs: list[tuple[int, int, int, str, str]] = []  # (k1, k2, abs_roff, s1, s2)

    body_base = g_off + len(g_tbl)
    for gi, (k1, subs) in enumerate(groups):
        sub_base = body_base + len(body)
        struct.pack_into("<III", g_tbl, gi * 12, k1, sub_base - (g_off + gi * 12), len(subs))
        sub_idx_start = len(body)
        body.extend(b"\x00" * (len(subs) * 12))
        for si, (k2, s1, s2) in enumerate(subs):
            abs_seoff = body_base + sub_idx_start + si * 12
            abs_roff = body_base + len(body)
            struct.pack_into("<IIi", body, sub_idx_start + si * 12, k1, k2, abs_roff - abs_seoff)
            body.extend(b"\x00" * row_sz)
            row_locs.append((k1, k2, abs_roff, s1, s2))

    s2_off = body_base + len(body)
    struct.pack_into("<II", hdr, 0x2C, s2_off, total_sub)
    s2_tbl = bytearray(total_sub * 12)
    for i, (k1, k2, abs_roff, _, _) in enumerate(row_locs):
        s2_entry_abs = s2_off + i * 12
        struct.pack_into("<IIi", s2_tbl, i * 12, k1, k2, abs_roff - s2_entry_abs)

    pool_base = s2_off + len(s2_tbl)
    pool = bytearray(b"\x00")

    def add_str(s: str) -> int:
        if not s:
            return pool_base
        pos = pool_base + len(pool)
        pool.extend(s.encode("utf-8") + b"\x00")
        return pos

    for _, _, abs_roff, s1, s2 in row_locs:
        t1 = add_str(s1)
        t2 = add_str(s2)
        bd = abs_roff + 4
        rel_in_body = abs_roff - body_base
        struct.pack_into("<Iii", body, rel_in_body, 1, t1 - bd, t2 - bd)

    return bytes(hdr + g_tbl + body + s2_tbl + pool)


SAMPLE_PZDF = build_pzdf(
    [
        (1001, "Hello <center>Ivalice</center>!", "sound/vo_01.sab"),
        (1002, "<color=151>HP</color> restored by <num=lnum0>.", "sound/vo_02.sab"),
        (1003, "", "sound/vo_03.sab"),
        (1004, "Press <icon=104> to continue.<crwait>", "sound/vo_04.sab"),
    ]
)

SAMPLE_NXDF_SINGLE = build_nxdf_single(
    [
        (0, 0, "", ""),
        (1, 10, "Cure", "Restores <color=151>HP</color> to allies."),
        (2, 20, "Potion", "Heals <num=lnum0> HP."),
    ]
)

SAMPLE_NXDF_DOUBLE = build_nxdf_double(
    [
        (1, [(0, "Movement", "Select <icon=104> Move."), (1, "Attack", "Strike an enemy.")]),
        (2, [(0, "Magic", "Cast <i>spells</i>.")]),
    ]
)


def test_detect_and_path_language() -> None:
    assert PLUGIN.detect("resources/release/master/nxd/text/a.en.pzd", SAMPLE_PZDF[:64])
    assert PLUGIN.detect("resources/release/master/nxd/ability.en.nxd", SAMPLE_NXDF_SINGLE[:64])
    assert PLUGIN.detect("resources/release/master/nxd/guidepage.en.nxd", SAMPLE_NXDF_DOUBLE[:64])
    # Dil etiketsiz .nxd (ör. uicreditrow.nxd) reddedilmeli
    assert not PLUGIN.detect("resources/release/master/nxd/uicreditrow.nxd", SAMPLE_NXDF_SINGLE[:64])
    assert not PLUGIN.detect("resources/release/master/nxd/a.en.pzd", b"BASKA")
    assert PLUGIN.path_language("resources/release/master/nxd/ability.en.nxd") == "en"
    assert PLUGIN.path_language("resources/release/master/nxd/text/ev01.ja.pzd") == "ja"
    assert PLUGIN.path_language("resources/release/master/nxd/uicreditrow.nxd") is None


def test_pzdf_round_trip_and_inject() -> None:
    entries = PLUGIN.extract(SAMPLE_PZDF)
    assert len(entries) == 3  # boş satır atlanır
    assert PLUGIN.inject(SAMPLE_PZDF, {}) == SAMPLE_PZDF
    assert PLUGIN.inject(SAMPLE_PZDF, {e.key: e.source for e in entries}) == SAMPLE_PZDF

    tr_map = {
        entries[0].key: "Merhaba ⟦1⟧Ivalice⟦2⟧! çÇğĞıİöÖşŞüÜâîû",
        entries[1].key: "⟦1⟧CP⟦2⟧ yenilendi: ⟦3⟧.",
    }
    patched = PLUGIN.inject(SAMPLE_PZDF, tr_map)
    re_entries = PLUGIN.extract(patched)
    assert re_entries[0].source == tr_map[entries[0].key]
    assert re_entries[1].source == tr_map[entries[1].key]
    assert re_entries[2].source == entries[2].source
    # Ses yolları korunmuş olmalı
    assert b"sound/vo_01.sab\x00" in patched
    assert b"sound/vo_04.sab\x00" in patched


def test_nxdf_single_round_trip_and_inject() -> None:
    entries = PLUGIN.extract(SAMPLE_NXDF_SINGLE)
    assert len(entries) == 4
    assert PLUGIN.inject(SAMPLE_NXDF_SINGLE, {}) == SAMPLE_NXDF_SINGLE
    assert PLUGIN.inject(SAMPLE_NXDF_SINGLE, {e.key: e.source for e in entries}) == SAMPLE_NXDF_SINGLE

    patched = PLUGIN.inject(
        SAMPLE_NXDF_SINGLE,
        {
            entries[0].key: "Şifa",
            entries[1].key: "Müttefiklerin ⟦1⟧CP⟦2⟧ değerini yeniler.",
        },
    )
    re_entries = PLUGIN.extract(patched)
    assert re_entries[0].source == "Şifa"
    assert re_entries[1].source == "Müttefiklerin ⟦1⟧CP⟦2⟧ değerini yeniler."
    assert re_entries[2].source == entries[2].source
    assert re_entries[3].source == entries[3].source


def test_nxdf_double_round_trip_and_inject() -> None:
    entries = PLUGIN.extract(SAMPLE_NXDF_DOUBLE)
    assert len(entries) == 6
    assert PLUGIN.inject(SAMPLE_NXDF_DOUBLE, {}) == SAMPLE_NXDF_DOUBLE
    assert PLUGIN.inject(SAMPLE_NXDF_DOUBLE, {e.key: e.source for e in entries}) == SAMPLE_NXDF_DOUBLE

    patched = PLUGIN.inject(SAMPLE_NXDF_DOUBLE, {entries[1].key: "⟦1⟧ Hareket seçin."})
    re_entries = PLUGIN.extract(patched)
    assert re_entries[1].source == "⟦1⟧ Hareket seçin."
    assert re_entries[0].source == entries[0].source
    assert re_entries[5].source == entries[5].source


def test_control_code_validation_and_hooks() -> None:
    entries = PLUGIN.extract(SAMPLE_PZDF)
    # Kodu silince FormatError
    with pytest.raises(FormatError):
        PLUGIN.inject(SAMPLE_PZDF, {entries[0].key: "Kodsuz metin"})
    # Bilinmeyen anahtar -> FormatError
    with pytest.raises(FormatError):
        PLUGIN.inject(SAMPLE_PZDF, {"yok_boyle_anahtar": "Deneme"})
    # paired_code ve movable_code
    c_open, c_close = entries[0].codes
    assert PLUGIN.paired_code(c_open) == ("center", "open")
    assert PLUGIN.paired_code(c_close) == ("center", "close")
    c_icon = entries[2].codes[0]
    assert PLUGIN.movable_code(c_icon) is True


def test_invalid_data_raises_format_error() -> None:
    with pytest.raises(FormatError):
        PLUGIN.extract(b"")
    with pytest.raises(FormatError):
        PLUGIN.extract(b"NOPE1234567890")


def test_tegra_swizzle_round_trip() -> None:
    tex_mod = importlib.import_module("eklenti_fft_ic.tex")

    w, h, bpp = 64, 32, 4
    src = bytes((i * 37 + 11) & 0xFF for i in range(w * h * bpp))
    swizzled = tex_mod.swizzle_tegra(src, w, h, bpp, block_height_log2=2)
    restored = tex_mod.deswizzle_tegra(swizzled, w, h, bpp, block_height_log2=2)
    assert bytes(restored) == src
