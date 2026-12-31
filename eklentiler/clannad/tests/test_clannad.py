"""clannad eklentisi testleri. Gerçek oyun dosyası kullanılmaz; tüm örnekler elle üretilir.

Çalıştırma (uygulama klasöründen): python -m pytest eklentiler/clannad/tests
"""

from __future__ import annotations

import importlib
import importlib.util
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

from nxceviri.core.formats.base import SOURCE_LANGUAGE, FormatError

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_clannad", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None
assert SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN


def _u16_str(text: str) -> bytes:
    return struct.pack("<H", len(text)) + text.encode("utf-16-le") + b"\x00\x00"


def _cmd(op: int, flags: int, body: bytes) -> bytes:
    length = 4 + len(body)
    raw = struct.pack("<HBB", length, op, flags) + body
    if length & 1:
        raw += b"\x00"
    return raw


def _build_pak(members: list[tuple[str, bytes]], *, block_size: int = 4, flags: int = 0x200) -> bytes:
    count = len(members)
    names_blob = b"".join(name.encode("cp932") + b"\x00" for name, _ in members)
    names_off = 0x28 + count * 8
    raw_hdr_len = names_off + len(names_blob)
    header_size = ((raw_hdr_len + block_size - 1) // block_size) * block_size
    if header_size == 0:
        header_size = block_size

    out = bytearray(header_size)
    struct.pack_into("<4I", out, 0, header_size, count, 1, block_size)
    struct.pack_into("<2I", out, 0x20, flags, names_off)
    out[names_off : names_off + len(names_blob)] = names_blob

    cur_off = header_size
    for i, (_name, data) in enumerate(members):
        struct.pack_into("<2I", out, 0x28 + i * 8, cur_off // block_size, len(data))
        out.extend(data)
        rem = len(data) % block_size
        if rem:
            out.extend(b"\x00" * (block_size - rem))
        cur_off = len(out)
    return bytes(out)


class _MemSource:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self.size = len(data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


class _MemGame:
    def __init__(self, files: dict[str, bytes]) -> None:
        self._files = files
        self.files = tuple(files.keys())

    def open(self, path: str) -> _MemSource:
        return _MemSource(self._files[path])


def _sample_script_with_jumps() -> bytes:
    # cmd0 (0x00): MESSAGE (0x21)
    c0 = _cmd(
        0x21,
        3,
        struct.pack("<HI", 10, 0) + _u16_str("テスト") + _u16_str("`Tomoya@Hello $S04world$S!$w") + b"\x0b",
    )
    # cmd1: SELECT (0x24)
    c1 = _cmd(
        0x24,
        1,
        b"\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a"
        + _u16_str("はい$dいいえ")
        + _u16_str("Yes$dNo")
        + b"\x00\x00\x03\x00\x00\x00",
    )
    # Target for jumps: cmd4 (after 3 jump cmds)
    # Build placeholders for cmd2 (0x0f fl=1), cmd3 (0x0f fl=0), cmd4 (0x13)
    c2_len = len(_cmd(0x0F, 1, b"\x01\x00\x00\x00\x00\x00"))
    c3_len = len(_cmd(0x0F, 0, b"\x00\x00\x00\x00"))
    c4_len = len(_cmd(0x13, 1, b"\x00\x0a(#1==0)\x00\x00\x00\x00\x00"))
    target_off = len(c0) + len(c1) + c2_len + c3_len + c4_len

    c2 = _cmd(0x0F, 1, struct.pack("<HI", 1, target_off))
    c3 = _cmd(0x0F, 0, struct.pack("<I", target_off))
    c4 = _cmd(0x13, 1, b"\x00\x0a(#1==0)\x00" + struct.pack("<I", target_off))
    c5 = _cmd(
        0x21,
        3,
        struct.pack("<HI", 11, 1) + _u16_str("終わり") + _u16_str("Goodbye $K12friend") + b"\x0b",
    )
    return c0 + c1 + c2 + c3 + c4 + c5


def test_script_round_trip_and_control_codes() -> None:
    data = _sample_script_with_jumps()
    assert PLUGIN.detect("SCRIPT.PAK>SEEN0001", data[:64])
    assert PLUGIN.detect("SEEN0001", data[:64])
    assert not PLUGIN.detect("SCRIPT.PAK", data[:64])
    assert not PLUGIN.detect("OTHER.PAK>SEEN0001", data[:64])
    assert not PLUGIN.detect("SCRIPT.PAK>SEEN0001", b"\x00\x00\x00\x00")

    entries = PLUGIN.extract(data)
    assert len(entries) == 3
    # Kontrol kodları yer tutucu olarak korunmalı
    assert "⟦1⟧" in entries[0].source
    assert "⟦2⟧" in entries[0].source
    assert "⟦1⟧" in entries[1].source  # $d seçenek ayracı
    assert "⟦1⟧" in entries[2].source  # $K12

    # Bayt bayt round-trip
    assert PLUGIN.inject(data, {e.key: e.source for e in entries}) == data
    assert PLUGIN.inject(data, {}) == data


def test_script_inject_updates_intraf_jumps() -> None:
    data = _sample_script_with_jumps()
    entries = PLUGIN.extract(data)
    # İlk satırı uzat (Türkçe karakterlerle)
    new_text = entries[0].source.replace("Hello", "Merhaba güzel şğüıİöç")
    patched = PLUGIN.inject(data, {entries[0].key: new_text})
    assert patched != data

    # Yeniden oku ve metnin değiştiğini, diğerlerinin kaldığını doğrula
    entries2 = PLUGIN.extract(patched)
    assert entries2[0].source == new_text
    assert entries2[1].source == entries[1].source
    assert entries2[2].source == entries[2].source

    # 0x0f (fl=1, fl=0) ve 0x13 hedefleri yeni c5 ofsetine güncellenmiş olmalı
    script_mod = importlib.import_module("eklenti_clannad.script")
    cmds = script_mod.parse_commands(patched)
    new_c5_off = cmds[5].offset
    assert struct.unpack_from("<I", cmds[2].body, 2)[0] == new_c5_off
    assert struct.unpack_from("<I", cmds[3].body, 0)[0] == new_c5_off
    nul = cmds[4].body.find(b"\x00", 2)
    assert struct.unpack_from("<I", cmds[4].body, nul + 1)[0] == new_c5_off


def test_script_rejects_broken_control_codes() -> None:
    data = _sample_script_with_jumps()
    entries = PLUGIN.extract(data)
    with pytest.raises(FormatError):
        PLUGIN.inject(data, {entries[0].key: "Kodlar silindi"})


def test_varstr_and_keyword_extract_inject() -> None:
    varstr = _cmd(0x1A, 1, struct.pack("<HH", 0, 201) + _u16_str("４月１４日（月）")) + _cmd(
        0x1A, 1, struct.pack("<HH", 0, 202) + _u16_str("April 14 (Mon.)")
    )
    en_entries = PLUGIN.extract(varstr, {SOURCE_LANGUAGE: "en"})
    assert len(en_entries) == 1
    assert en_entries[0].source == "April 14 (Mon.)"
    assert PLUGIN.inject(varstr, {en_entries[0].key: "14 Nisan (Pzt.)"}) != varstr
    assert PLUGIN.inject(varstr, {en_entries[0].key: en_entries[0].source}) == varstr

    ja_entries = PLUGIN.extract(varstr, {SOURCE_LANGUAGE: "ja"})
    assert len(ja_entries) == 1
    assert ja_entries[0].source == "４月１４日（月）"

    kw = _cmd(
        0x65,
        1,
        struct.pack("<HHH", 0, 0x1B, 1)
        + _u16_str("Anpan")
        + _u16_str("$C[960000]Anpan$C[000000]")
        + _u16_str("$C[960000]Anpan$C[000000]$dSweet roll.")
        + _u16_str("$C[960000]Anpan$C[000000]$dSweet roll."),
    )
    kw_entries = PLUGIN.extract(kw)
    assert len(kw_entries) == 4
    assert PLUGIN.inject(kw, {e.key: e.source for e in kw_entries}) == kw


def test_pak_archive_and_cross_file_jump_update() -> None:
    # SEEN0002 has 2 MESSAGE cmds; SEEN0001 jumps to SEEN0002's 2nd cmd via 0x15, 0x16, 0x10!
    s2_c0 = _cmd(0x21, 3, struct.pack("<HI", 1, 0) + _u16_str("一") + _u16_str("First") + b"\x0b")
    s2_c1 = _cmd(0x21, 3, struct.pack("<HI", 2, 1) + _u16_str("二") + _u16_str("Second") + b"\x0b")
    seen2 = s2_c0 + s2_c1
    old_tgt = len(s2_c0)

    s1_c0 = _cmd(0x15, 1, struct.pack("<H", 1) + b"seen0002\x00" + struct.pack("<I", old_tgt))
    s1_c1 = _cmd(0x16, 1, struct.pack("<HH", 1, 2) + b"seen0002\x00" + struct.pack("<I", old_tgt))
    s1_c2 = _cmd(0x10, 0, b"#1\x00seen0002\x00" + struct.pack("<I", old_tgt))
    seen1 = s1_c0 + s1_c1 + s1_c2

    pak_bytes = _build_pak([("SEEN0001", seen1), ("SEEN0002", seen2)])
    game = _MemGame({"SCRIPT.PAK": pak_bytes})
    af = PLUGIN.archive_formats()[0]
    assert af.detect("SCRIPT.PAK", pak_bytes[:64])
    assert not af.detect("FONT.PAK", pak_bytes[:64])

    arc = af.open(game, "SCRIPT.PAK")
    assert {"SEEN0001", "SEEN0002"}.issubset(set(arc.members()))
    assert arc.read("SEEN0002") == seen2

    # Translate SEEN0002's first message to a longer string -> shifts s2_c1 offset!
    e2 = PLUGIN.extract(seen2)
    new_seen2 = PLUGIN.inject(seen2, {e2[0].key: "Çok daha uzun bir birinci satır!"})
    rebuilt = af.rebuild({"SCRIPT.PAK": {"SEEN0002": new_seen2}}, game)
    new_pak = rebuilt["SCRIPT.PAK"]

    new_game = _MemGame({"SCRIPT.PAK": new_pak})
    new_arc = af.open(new_game, "SCRIPT.PAK")
    assert new_arc.read("SEEN0002") == new_seen2

    script_mod = importlib.import_module("eklenti_clannad.script")
    new_s2_cmds = script_mod.parse_commands(new_seen2)
    expected_tgt = new_s2_cmds[1].offset
    assert expected_tgt != old_tgt

    new_s1_cmds = script_mod.parse_commands(new_arc.read("SEEN0001"))
    # Verify 0x15, 0x16, 0x10 all point to expected_tgt!
    for cmd in new_s1_cmds:
        tgt = struct.unpack_from("<I", cmd.body, len(cmd.body) - 4)[0]
        assert tgt == expected_tgt


def test_cz2_lzw_round_trip() -> None:
    cz2_mod = importlib.import_module("eklenti_clannad.cz2")
    raw = bytes([0] * 500 + list(range(256)) * 10 + [255, 128, 64, 0] * 300)
    comp = cz2_mod.lzw_compress(raw)
    assert cz2_mod.lzw_decompress(comp) == raw


def test_font_pak_patch_adds_six_turkish_glyphs() -> None:
    cz2_mod = importlib.import_module("eklenti_clannad.cz2")
    font_mod = importlib.import_module("eklenti_clannad.font")

    # Build minimal synthetic info24 (w=24, h=25, cols=100, ng=400) + CZ2 atlas (2560 x 100)
    cw, ch, cols, ng = 24, 25, 100, 400
    t1 = bytearray(ng * 3)
    t2 = bytearray(65536 * 2)
    t3 = bytearray(65536 * 2)

    img_w, img_h = 2560, 100
    pixels = bytearray(img_w * img_h)

    def put_glyph(ch_s: str, gid: int, width: int, rows: list[tuple[int, int, int]]) -> None:
        t1[gid * 3 : gid * 3 + 3] = bytes([0, width, 4])
        struct.pack_into("<H", t2, ord(ch_s) * 2, gid)
        t3[ord(ch_s) * 2 : ord(ch_s) * 2 + 2] = bytes([0, width])
        gx = (gid % cols) * ch
        gy = (gid // cols) * ch
        for y, x0, x1 in rows:
            for x in range(x0, x1):
                pixels[(gy + y) * img_w + gx + x] = 255

    # Populate base Latin glyphs g, G, i, I, s, S, ç, Ç
    put_glyph("g", 71, 14, [(8, 3, 11), (12, 3, 11), (16, 3, 11), (20, 4, 10)])
    put_glyph("G", 39, 16, [(4, 3, 13), (10, 3, 5), (16, 3, 13)])
    put_glyph("i", 73, 6, [(4, 2, 4), (5, 2, 4), (9, 2, 4), (10, 2, 4), (14, 2, 4), (17, 2, 4)])
    put_glyph("I", 41, 6, [(4, 2, 4), (8, 2, 4), (12, 2, 4), (16, 2, 4)])
    put_glyph("s", 83, 12, [(8, 2, 10), (12, 2, 10), (16, 2, 10)])
    put_glyph("S", 51, 14, [(4, 2, 12), (10, 2, 12), (16, 2, 12)])
    put_glyph("ç", 197, 12, [(8, 2, 10), (16, 2, 10), (19, 5, 8), (20, 6, 8), (21, 5, 7)])
    put_glyph("Ç", 170, 14, [(4, 2, 12), (16, 2, 12), (19, 6, 9), (20, 7, 9), (21, 6, 8)])

    info_bytes = struct.pack("<4H", cw, ch, cols, ng) + bytes(t1) + bytes(t2) + bytes(t3)
    cz2_bytes = cz2_mod.build_cz2(img_w, img_h, bytes(pixels))
    font_pak = _build_pak([("info24", info_bytes), ("font24", cz2_bytes)], block_size=2048, flags=0x600)

    patched_pak, notes = font_mod.patch_font_pak(font_pak)
    assert notes

    # Re-open patched FONT.PAK and verify all 6 Turkish letters exist with non-empty pixels!
    pak_mod = importlib.import_module("eklenti_clannad.pak")
    members = pak_mod.read_pak_members(patched_pak)
    new_info = members["info24"]
    new_cz2 = members["font24"]
    new_w, new_h, new_px = cz2_mod.decode_cz2(new_cz2)
    assert (new_w, new_h) == (img_w, img_h)

    t2_off = 8 + ng * 3
    t3_off = t2_off + 65536 * 2
    for ch_s in "ğĞıİşŞ":
        gid = struct.unpack_from("<H", new_info, t2_off + ord(ch_s) * 2)[0]
        assert gid > 0, f"{ch_s} için glif kimliği atanmamış"
        width = new_info[t3_off + ord(ch_s) * 2 + 1]
        assert width > 0, f"{ch_s} genişliği 0"
        gx = (gid % cols) * ch
        gy = (gid // cols) * ch
        cell_sum = sum(new_px[(gy + y) * new_w + gx + x] for y in range(ch) for x in range(ch))
        assert cell_sum > 0, f"{ch_s} glif pikselleri boş"


def test_system_menu_round_trip_and_ips32_generation() -> None:
    exefs_mod = importlib.import_module("eklenti_clannad.exefs")
    blob = exefs_mod.build_system_menu_blob({"sys:1e5366": "Skip", "sys:1dc99b": "Count: %d"})
    assert PLUGIN.detect("SCRIPT.PAK>_SYSTEM_MENU", blob[:64])

    entries = PLUGIN.extract(blob)
    assert len(entries) == 2
    assert "⟦1⟧" in entries[1].source
    assert PLUGIN.inject(blob, {e.key: e.source for e in entries}) == blob

    # Sentetik main bellek görüntüsü ve ADRP+ADD doğrulaması (çift + tek uzunluklu UTF-8 ve UTF-16LE)
    spec_even = exefs_mod.MainStringSpec(
        key="sys:1e5366",
        orig_va=0x1E5366,
        enc="utf-8",
        adrp=((0x1000, 9, 9),),
        rela=(0x1C0300,),
    )
    spec_odd = exefs_mod.MainStringSpec(
        key="sys:1e2000",
        orig_va=0x1E2000,
        enc="utf-8",
        adrp=((0x1020, 8, 8),),
        rela=(),
    )
    spec_u16 = exefs_mod.MainStringSpec(
        key="sys:1e79cc",
        orig_va=0x1E79CC,
        enc="utf-16-le",
        adrp=(),
        rela=(0x1BAA90,),
    )
    fake_code = bytearray(0x220000)
    fake_code[0x1000:0x1008] = exefs_mod.encode_adrp_add(0x1000, 0x1E5366, 9, 9)
    fake_code[0x1020:0x1028] = exefs_mod.encode_adrp_add(0x1020, 0x1E2000, 8, 8)
    orig_u16 = "This is a work of fiction.".encode("utf-16-le") + b"\x00\x00"
    u16_off = 0x1E79CC - exefs_mod.RO_DELTA
    fake_code[u16_off : u16_off + len(orig_u16)] = orig_u16

    patches = exefs_mod.build_ips_patch(
        bytes(fake_code),
        {"sys:1e5366": "Atla", "sys:1e2000": "Alt", "sys:1e79cc": "Kurgu eseridir."},
        specs=[spec_even, spec_odd, spec_u16],
    )
    assert exefs_mod.BUILD_ID in patches
    ips = patches[exefs_mod.BUILD_ID]
    assert ips.startswith(b"IPS32")
    assert ips.endswith(b"EEOF")

    # IPS kayıtlarını belleğe uygula; tüm hizalı u16 çiftlerinin >= 0x0250 (veya 0) olduğunu doğrula
    sim_data = bytearray(exefs_mod.CAVE_END_VADDR)
    pos = 5
    found_even = False
    found_odd = False
    found_u16 = False
    while pos < len(ips) - 4:
        off, length = struct.unpack_from(">IH", ips, pos)
        pos += 6
        chunk = ips[pos : pos + length]
        pos += length
        vaddr = off - 0x100
        if vaddr >= exefs_mod.CAVE_START_VADDR:
            sim_data[vaddr : vaddr + length] = chunk
        if vaddr == exefs_mod.CAVE_START_VADDR:
            assert chunk == b"Atla\x00"
            found_even = True
        elif chunk == b"Alt\x00":
            # Tek uzunluklu dizgi tek adresten başlar -> '\x00' çift adrestedir
            assert vaddr % 2 == 1
            found_odd = True
        elif vaddr == 0x1E79CC:
            assert chunk == "Kurgu eseridir.".encode("utf-16-le") + b"\x00\x00"
            found_u16 = True
        elif vaddr == 0x1000:
            ins1, ins2 = struct.unpack_from("<2I", chunk, 0)
            assert exefs_mod.decode_adrp_add(ins1, ins2, 0x1000) == exefs_mod.CAVE_START_VADDR
    assert found_even
    assert found_odd
    assert found_u16
    for addr in range(exefs_mod.CAVE_START_VADDR, exefs_mod.CAVE_END_VADDR, 2):
        u16 = struct.unpack_from("<H", sim_data, addr)[0]
        assert u16 == 0 or u16 >= 0x0250, f"0x{addr:x} adresinde düşük u16=0x{u16:04x} sızdı"


def test_resim_cz0_cz1_cz3_round_trip() -> None:
    resim_mod = importlib.import_module("eklenti_clannad.resim")
    w, h = 16, 12
    img = Image.new("RGBA", (w, h))
    for y in range(h):
        for x in range(w):
            img.putpixel((x, y), ((x * 15) % 256, (y * 20) % 256, (x + y) * 7 % 256, 255))

    # CZ0 32-bit RGBA
    cz0_hdr = struct.pack("<4sIHHHHH", b"CZ0\x00", 18, w, h, 32, 3, 0)
    cz0 = cz0_hdr + img.tobytes()
    assert resim_mod.decode_image(cz0).tobytes() == img.tobytes()
    assert resim_mod.decode_image(resim_mod.encode_image(cz0, img)).tobytes() == img.tobytes()

    # CZ3 32-bit RGBA (line-diff + 16-bit LZW)
    cz3_hdr = struct.pack("<4sIHHHHH", b"CZ3\x00", 18, w, h, 32, 3, 0)
    cz3_seed = cz3_hdr + struct.pack("<I", 0)
    cz3 = resim_mod.encode_image(cz3_seed, img)
    assert cz3.startswith(b"CZ3\x00")
    assert resim_mod.decode_image(cz3).tobytes() == img.tobytes()

    # CZ1 32-bit RGBA (16-bit LZW)
    cz1_hdr = struct.pack("<4sIHHHHH", b"CZ1\x00", 18, w, h, 32, 3, 0)
    cz1_seed = cz1_hdr + struct.pack("<I", 0)
    cz1 = resim_mod.encode_image(cz1_seed, img)
    assert cz1.startswith(b"CZ1\x00")
    assert resim_mod.decode_image(cz1).tobytes() == img.tobytes()


def test_lzw_block_splitting_prevents_dictionary_overflow() -> None:
    cz2_mod = importlib.import_module("eklenti_clannad.cz2")
    resim_mod = importlib.import_module("eklenti_clannad.resim")

    raw = bytes((i * 37 + (i >> 3)) & 0xFF for i in range(4000))

    # CZ2 15/18-bit blok bölme testi
    cz2_blocks = cz2_mod.lzw_compress_blocks(raw, max_codes=200)
    assert len(cz2_blocks) > 1
    assert b"".join(cz2_mod.lzw_decompress(c) for c, _ in cz2_blocks) == raw
    assert sum(r for _, r in cz2_blocks) == len(raw)

    # CZ1/CZ3 16-bit blok bölme testi
    cz16_blocks = resim_mod.lzw16_compress_blocks(raw, max_codes=200)
    assert len(cz16_blocks) > 1
    assert all(len(c) // 2 <= 200 for c, _ in cz16_blocks)
    assert b"".join(resim_mod.lzw16_decompress(c) for c, _ in cz16_blocks) == raw
    assert sum(r for _, r in cz16_blocks) == len(raw)
