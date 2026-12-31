"""Diablo III eklentisi kapsamlı birim ve round-trip testleri (elle üretilmiş örneklerle)."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

EKLENTI_DIR = Path(__file__).resolve().parent.parent


def _load_plugin_pkg():
    pkg_name = "_test_diablo3_pkg"
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        EKLENTI_DIR / "__init__.py" if (EKLENTI_DIR / "__init__.py").exists() else EKLENTI_DIR / "plugin.py",
        submodule_search_locations=[str(EKLENTI_DIR)],
    )
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = mod
    return mod


def _load_submodule(name: str):
    _load_plugin_pkg()
    full = f"_test_diablo3_pkg.{name}"
    if full in sys.modules:
        return sys.modules[full]
    spec = importlib.util.spec_from_file_location(full, EKLENTI_DIR / f"{name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[full] = mod
    spec.loader.exec_module(mod)
    return mod


def build_stl(entries: list[tuple[int, str]], sno_id: int = 0x12345) -> bytes:
    """Elle üretilmiş küçük Diablo III SNO v50 .stl (StringList) örneği."""
    hdr = bytearray(0x38)
    struct.pack_into("<II", hdr, 0x00, 0xDEADBEEF, 50)
    struct.pack_into("<I", hdr, 0x10, sno_id)
    eoff = 0x28
    esz = len(entries) * 24
    struct.pack_into("<II", hdr, 0x28, eoff, esz)

    pool = bytearray()
    table = bytearray()
    pool_rel_base = eoff + esz
    for name_hash, text in entries:
        encoded = text.encode("utf-8") + b"\x00"
        str_off = pool_rel_base + len(pool)
        str_len = len(encoded)
        pool.extend(encoded)
        pad = (-len(pool)) & 7
        pool.extend(b"\x00" * pad)
        table.extend(struct.pack("<QIIII", 0, str_off, str_len, name_hash, 0))
    return bytes(hdr + table + pool)


def build_mini_xtx(img: Image.Image, fmt: int) -> bytes:
    """Elle üretilmiş küçük DFvN (XTX) bloğu."""
    xtx_mod = _load_submodule("xtx")
    w, h = img.size
    if fmt == xtx_mod.FMT_R8:
        linear = img.convert("L").tobytes()
    elif fmt == xtx_mod.FMT_RGBA8:
        linear = img.convert("RGBA").tobytes()
    elif fmt == xtx_mod.FMT_BC3:
        linear = xtx_mod.encode_rgba_to_bc3(img.convert("RGBA").tobytes(), w, h)
    else:
        raise ValueError(fmt)
    swiz = xtx_mod.swizzle_surface(linear, w, h, fmt, 4)

    hdr = bytearray(0x200)
    hdr[0:4] = b"DFvN"
    struct.pack_into("<III", hdr, 4, 0x10, 1, 1)
    hdr[0x10:0x14] = b"HBvN"
    struct.pack_into("<IQ", hdr, 0x14, 0x24, 0x78)
    struct.pack_into("<Q", hdr, 0x20, 0x24)
    struct.pack_into("<Q", hdr, 0x28, 2)
    struct.pack_into("<QIIIIIIII", hdr, 0x34, len(swiz), 0x200, w, h, 1, 1, fmt, 1, len(swiz))
    struct.pack_into("<I", hdr, 0xA0, 4)
    # 2. HBvN bloğu (0xAC)
    bh2 = 0xAC
    hdr[bh2 : bh2 + 4] = b"HBvN"
    struct.pack_into("<IQQ", hdr, bh2 + 4, 0x24, len(swiz), 0x200 - bh2)
    return bytes(hdr) + swiz


def build_mini_fnt() -> bytes:
    """I, i, G, ğ, S, ş harflerini içeren ama İ, Ğ, Ş içermeyen küçük SNO v76 .fnt örneği."""
    xtx_mod = _load_submodule("xtx")
    atlas = Image.new("L", (64, 64), 0)
    # 6 glif kutusu çiz (8x12): I, i, G, ğ, S, ş
    chars = [ord("I"), ord("i"), ord("G"), ord("ğ"), ord("S"), ord("ş")]
    rects = []
    for idx, cp in enumerate(chars):
        x0 = 2 + idx * 10
        y0 = 2
        for y in range(y0, y0 + 12):
            for x in range(x0, x0 + 8):
                # Üst işaret ayrımı için y0+3 satırını boş bırak (i, ğ için)
                if cp in (ord("i"), ord("ğ")) and y == y0 + 3:
                    continue
                atlas.putpixel((x, y), 255)
        rects.append((x0 / 64.0, y0 / 64.0, (x0 + 8) / 64.0, (y0 + 12) / 64.0))

    xtx_blob = build_mini_xtx(atlas, xtx_mod.FMT_R8)

    out = bytearray(0xE0)
    struct.pack_into("<II", out, 0x00, 0xDEADBEEF, 76)
    struct.pack_into("<II", out, 0xC8, 1, 1)  # 1 page, 1 size

    # Size table (1 * 88B)
    st_off = len(out) - 0x10
    size_entry = bytearray(88)
    struct.pack_into("<f", size_entry, 0x54, 16.0)
    out.extend(size_entry)
    struct.pack_into("<II", out, 0xD0, st_off, 88)

    # Glyph table (6 * 24B, codepoint sıralı)
    goff = len(out) - 0x10
    glyph_list = []
    for ri, cp in enumerate(chars):
        glyph_list.append((cp, ri))
    glyph_list.sort()
    for cp, ri in glyph_list:
        out.extend(struct.pack("<hhHHhhhhHHHH", -1, -1, ri, 0, 0, 10, 12, 9, 0, cp, 0, 0))
    struct.pack_into("<I", out, 0x10 + st_off + 0x24, len(glyph_list))
    struct.pack_into("<II", out, 0x10 + st_off + 0x28, goff, len(glyph_list) * 24)

    # XTX + rects
    xtx_off = len(out) - 0x10
    out.extend(xtx_blob)
    r_off = len(out) - 0x10
    for r in rects:
        out.extend(struct.pack("<4f", *r))

    # Page table (1 * 40B)
    pt_off = len(out) - 0x10
    out.extend(struct.pack("<10I", 0x20, 0x17, 64, 64, xtx_off, len(xtx_blob), 0xFFFFFFFF, len(rects), r_off, len(rects) * 16))
    struct.pack_into("<II", out, 0xB8, pt_off, 40)
    return bytes(out)


def test_stl_roundtrip_and_inject():
    stl_mod = _load_submodule("stl")
    raw = build_stl(
        [
            (0x002D889D, "Next/Previous"),
            (0x2B397561, "{c_gold}Legendary{/c} {icon:button3,2.0}\nItem: {s1}"),
            (0x11223344, ""),
            (0x55667788, "Türkçe test: çğıİöşüÇĞÖŞÜ"),
        ]
    )
    assert stl_mod.is_stl(raw)
    entries = stl_mod.extract_stl(raw)
    assert len(entries) == 3
    assert entries[0].key == "002d889d"
    assert entries[0].source == "Next/Previous"
    assert "⟦1⟧" in entries[1].source and "⟦2⟧" in entries[1].source and "⟦3⟧" in entries[1].source

    assert stl_mod.inject_stl(raw, {}) == raw
    assert stl_mod.inject_stl(raw, {e.key: e.source for e in entries}) == raw

    tr = {
        entries[0].key: "Sonraki/Önceki",
        entries[1].key: entries[1].source.replace("Legendary", "Efsanevi").replace("Item", "Eşya"),
    }
    patched = stl_mod.inject_stl(raw, tr)
    assert patched != raw
    re_entries = stl_mod.extract_stl(patched)
    assert re_entries[0].source == "Sonraki/Önceki"
    assert "Efsanevi" in re_entries[1].source and "Eşya" in re_entries[1].source
    assert re_entries[2].source == "Türkçe test: çğıİöşüÇĞÖŞÜ"


def test_stl_rejects_broken_placeholder():
    stl_mod = _load_submodule("stl")
    from nxceviri.core.formats.base import FormatError

    raw = build_stl([(0xAABBCCDD, "{c_gold}Gold{/c}")])
    entries = stl_mod.extract_stl(raw)
    with pytest.raises(FormatError):
        stl_mod.inject_stl(raw, {entries[0].key: "Altın"})


def test_stl_turkish_percent_not_captured_as_printf():
    stl_mod = _load_submodule("stl")
    raw = build_stl(
        [
            (0x1001, "Skills deal [{VALUE}*100]% more Fire damage."),
            (0x1002, "All skill damage increased by X%."),
            (0x1003, "Found %d items (%.0f%%)."),
        ]
    )
    entries = stl_mod.extract_stl(raw)
    assert entries[0].source == "Skills deal [⟦1⟧*100]% more Fire damage."
    assert entries[1].source == "All skill damage increased by X%."
    assert "⟦1⟧" in entries[2].source and "⟦2⟧" in entries[2].source

    patched = stl_mod.inject_stl(
        raw,
        {
            entries[0].key: "Yetenekler [⟦1⟧*100]% daha fazla Ateş hasarı verir.",
            entries[1].key: "Tüm yetenek hasarı %X artar.",
        },
    )
    re_entries = stl_mod.extract_stl(patched)
    assert re_entries[0].source == "Yetenekler [⟦1⟧*100]% daha fazla Ateş hasarı verir."
    assert re_entries[1].source == "Tüm yetenek hasarı %X artar."


def test_stl_bad_input():
    stl_mod = _load_submodule("stl")
    from nxceviri.core.formats.base import FormatError

    assert not stl_mod.is_stl(b"")
    assert not stl_mod.is_stl(b"BAD!" * 20)
    with pytest.raises(FormatError):
        stl_mod.extract_stl(b"BAD!" * 20)


def test_cpk_build_read_and_patch():
    cpk_mod = _load_submodule("cpk")
    files = [
        (0x0011223344556677, "StringList\\TestA.stl|enUS", build_stl([(1, "Hello World")])),
        (0x1122334455667788, "StringList\\TestB.stl|enUS", b"B" * 20000),
        (0x2233445566778899, "Font\\Mini.fnt", b"FNT_DATA" * 500),
    ]
    blob = cpk_mod.build_cpk(files, seed=0x12345678, patch_mode=True)
    assert blob[:4] == cpk_mod.CPK_MAGIC_BYTES

    arc = cpk_mod.open_cpk_bytes(blob)
    assert set(arc.members().keys()) == {nm for _, nm, _ in files}
    for _h, nm, data in files:
        assert arc.read(nm) == data

    new_stl = build_stl([(1, "Merhaba Dünya")])
    updated = cpk_mod.patch_cpk_bytes(
        blob,
        replacements={"StringList\\TestA.stl|enUS": (0x0011223344556677, new_stl)},
        additions={"StringList\\TestC.stl|enUS": (0x33445566778899AA, b"NEW_DATA")},
    )
    arc2 = cpk_mod.open_cpk_bytes(updated)
    assert arc2.read("StringList\\TestA.stl|enUS") == new_stl
    assert arc2.read("StringList\\TestB.stl|enUS") == b"B" * 20000
    assert arc2.read("Font\\Mini.fnt") == b"FNT_DATA" * 500
    assert arc2.read("StringList\\TestC.stl|enUS") == b"NEW_DATA"


def test_xtx_r8_and_bc3_roundtrip():
    xtx_mod = _load_submodule("xtx")
    img_l = Image.new("L", (64, 32), 0)
    for y in range(32):
        for x in range(64):
            img_l.putpixel((x, y), (x * 4 + y) & 0xFF)
    blob_l = build_mini_xtx(img_l, xtx_mod.FMT_R8)
    dec_l = xtx_mod.decode_xtx_image(blob_l)
    assert dec_l.tobytes() == img_l.tobytes()

    img_rgba = Image.new("RGBA", (16, 16), (200, 100, 50, 255))
    blob_bc3 = build_mini_xtx(img_rgba, xtx_mod.FMT_BC3)
    dec_rgba = xtx_mod.decode_xtx_image(blob_bc3)
    assert dec_rgba.size == (16, 16)
    r, g, b, a = dec_rgba.getpixel((8, 8))
    assert abs(r - 200) <= 10 and abs(g - 100) <= 10 and abs(b - 50) <= 10 and a == 255


def test_fnt_patch_adds_turkish_capitals():
    fnt_mod = _load_submodule("fnt")
    raw_fnt = build_mini_fnt()
    before = fnt_mod.inspect_fnt_codepoints(raw_fnt)[0]
    assert ord("İ") not in before and ord("Ğ") not in before and ord("Ş") not in before

    patched, added = fnt_mod.patch_fnt(raw_fnt)
    assert set(added) == {"İ", "Ğ", "Ş"}
    after = fnt_mod.inspect_fnt_codepoints(patched)[0]
    assert ord("İ") in after and ord("Ğ") in after and ord("Ş") in after

    preview = fnt_mod.render_preview(patched, "Mini.fnt", "İĞŞ Ii Gğ Sş")
    assert preview.width >= 420 and preview.height >= 72


def test_exefs_ips32_patch():
    exefs_mod = _load_submodule("exefs")
    fake_code = b"\x00" * 64 + b"\x00File Corrupt\x00" + b"\x00Host loading\x00" + b"\x00" * 32
    ips = exefs_mod.make_exefs_string_patch(fake_code, {"exefs_file_corrupt": "Dosya Bozuk"})
    assert ips is not None
    assert ips.startswith(b"IPS32") and ips.endswith(b"EEOF")


def test_plugin_contract():
    plug_mod = _load_submodule("plugin")
    p = plug_mod.PLUGIN
    assert p.name == "diablo3"
    assert p.path_language("StringList\\UI.stl|enUS") == "en"
    assert p.path_language("StringList\\UI.stl|frFR") is None
    raw = build_stl([(0x1111, "{c_gold}Test{/c} {s1}")])
    assert p.detect("StringList\\UI.stl|enUS", raw[:64])
    assert not p.detect("StringList\\UI.stl|frFR", raw[:64])
    entries = p.extract(raw)
    assert len(entries) == 1
    assert p.paired_code(entries[0].codes[0]) == ("color", "open")
    assert p.paired_code(entries[0].codes[1]) == ("color", "close")
    assert p.movable_code(entries[0].codes[2]) is True
    assert p.inject(raw, {}) == raw

    # .sbt sinematik altyazı tespiti (yalnızca enUS, 16-bayt HEAD_SIZE ve UTF-8 BOM dahil)
    sample_sbt = b"00:00:08:71 - 00:00:11:67\r\nAnd at the End of Days,\r\n\r\n"
    bom_sbt = b"\xef\xbb\xbf" + sample_sbt
    assert p.path_language("Data_D3\\Locale\\enUS\\Cutscenes\\Cinematic_1_Intro.sbt") == "en"
    assert p.path_language("Data_D3\\Locale\\frFR\\Cutscenes\\Cinematic_1_Intro.sbt") is None
    assert p.detect("Data_D3\\Locale\\enUS\\Cutscenes\\Cinematic_1_Intro.sbt", sample_sbt[:16])
    assert p.detect("Data_D3\\Locale\\enUS\\Cutscenes\\Cinematic_7_Outro_Necromancer_F.sbt", bom_sbt[:16])
    assert not p.detect("Data_D3\\Locale\\frFR\\Cutscenes\\Cinematic_1_Intro.sbt", sample_sbt[:16])


def test_sbt_extract_inject_roundtrip():
    sbt_mod = _load_submodule("sbt")
    raw = (
        b"00:00:08:71 - 00:00:11:67\r\n"
        b"And at the End of Days,\r\n"
        b"\r\n"
        b"00:00:13:92 - 00:00:17:42\r\n"
        b"the first sign shall appear\r\n"
        b"in the heavens.\r\n"
    )
    entries = sbt_mod.extract_sbt(raw)
    assert len(entries) == 2
    assert entries[0].source == "And at the End of Days,"
    assert entries[0].context == "00:00:08:71 - 00:00:11:67"
    assert entries[1].source == "the first sign shall appear\nin the heavens."
    # Değişiklik yoksa bayt bayt aynı (round-trip)
    assert sbt_mod.inject_sbt(raw, {}) == raw
    assert sbt_mod.inject_sbt(raw, {entries[0].key: entries[0].source}) == raw
    # Çeviri enjeksiyonu CRLF korur
    out = sbt_mod.inject_sbt(raw, {entries[0].key: "Ve Günlerin Sonunda,"})
    assert b"00:00:08:71 - 00:00:11:67\r\nVe G\xc3\xbcnlerin Sonunda,\r\n\r\n" in out
    assert sbt_mod.extract_sbt(out)[0].source == "Ve Günlerin Sonunda,"
    assert sbt_mod.extract_sbt(out)[1].source == entries[1].source


def test_stl_string_pool_deduplication():
    stl_mod = _load_submodule("stl")
    raw = build_stl([(1, "Alpha"), (2, "Beta"), (3, "Beta"), (4, "Beta")])
    entries = stl_mod.extract_stl(raw)
    out = stl_mod.inject_stl(raw, {entries[1].key: "Aynı", entries[2].key: "Aynı", entries[3].key: "Aynı"})
    entries2 = stl_mod.extract_stl(out)
    assert [e.source for e in entries2] == ["Alpha", "Aynı", "Aynı", "Aynı"]
    # Tekilleştirme sayesinde aynı dizgeler tek ofseti paylaşır
    _eoff, _esz, recs = stl_mod._parse_records(out)
    assert recs[1][1] == recs[2][1] == recs[3][1]
