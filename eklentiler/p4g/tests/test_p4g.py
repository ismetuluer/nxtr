"""Persona 4 Golden (p4g) eklentisi için elle üretilmiş örneklerle birim ve round-trip testleri."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path
from types import ModuleType

import pytest

from nxceviri.core.formats.base import SOURCE_PATH, FormatError

PLUGIN_DIR = Path(__file__).resolve().parent.parent


def _load_plugin_pkg() -> ModuleType:
    pkg_name = "p4g_test_pkg"
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]
    pkg = ModuleType(pkg_name)
    pkg.__path__ = [str(PLUGIN_DIR)]
    sys.modules[pkg_name] = pkg
    spec = importlib.util.spec_from_file_location(f"{pkg_name}.plugin", PLUGIN_DIR / "plugin.py")
    assert spec is not None
    assert spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_plugin_pkg()
PLUGIN = MOD.PLUGIN
ENC = sys.modules["p4g_test_pkg.encoding"]
MSG1 = sys.modules["p4g_test_pkg.msg1"]
CONT = sys.modules["p4g_test_pkg.containers"]
TBL = sys.modules["p4g_test_pkg.tables"]
FONT = sys.modules["p4g_test_pkg.font"]


def _build_msg1(
    dialogs: list[tuple[str, int, list[bytes]]],
    selects: list[tuple[str, list[bytes]]] | None = None,
    speakers: list[bytes] | None = None,
) -> bytes:
    """Elle üretilmiş küçük, geçerli bir Atlus MSG1 (.bmd) dosyası kurar."""
    blocks = []
    for name, spk_id, pages in dialogs:
        blocks.append(
            MSG1._MsgBlock(
                kind=0,
                name_raw=name.encode("ascii").ljust(24, b"\x00")[:24],
                name=name,
                meta=(len(pages), spk_id),
                page_starts=[],
                pages=pages,
                trailing_pad=b"",
            )
        )
    for name, opts in selects or []:
        blocks.append(
            MSG1._MsgBlock(
                kind=1,
                name_raw=name.encode("ascii").ljust(24, b"\x00")[:24],
                name=name,
                meta=(0, len(opts), 0, 0),
                page_starts=[],
                pages=opts,
                trailing_pad=b"",
            )
        )
    parsed = MSG1._ParsedMsg1(
        file_type=7,
        unk0=0,
        is_relocated=0,
        version=2,
        blocks=blocks,
        speakers=speakers or [],
        speaker_ext=0,
        speaker_reserved=0,
        has_speaker_table=bool(speakers),
        trailing_after_reloc=b"",
    )
    return MSG1._rebuild_msg1(parsed)


def _build_flw0(bmd: bytes, tail_labels: bytes = b"label_a\x00label_b\x00") -> bytes:
    """Elle üretilmiş küçük FLW0 (.bf) dosyası."""
    code = b"\x01\x02\x03\x04" * 4
    sec_cnt = 5
    hdr_total = 32 + sec_cnt * 16
    code_off = hdr_total
    msg_off = code_off + len(code)
    lbl_off = msg_off + len(bmd)
    hdr = struct.pack("<II4sIIIII", 0, lbl_off, b"FLW0", 0, sec_cnt, 0, 0, 0)
    secs = b"".join(
        [
            struct.pack("<IIII", 0, 32, 0, code_off),
            struct.pack("<IIII", 1, 32, 0, code_off),
            struct.pack("<IIII", 2, 4, 4, code_off),
            struct.pack("<IIII", 3, 1, len(bmd), msg_off),
            struct.pack("<IIII", 4, 1, len(tail_labels), lbl_off),
        ]
    )
    return hdr + secs + code + bmd + tail_labels


def _build_pmd1(bmd: bytes) -> bytes:
    """Elle üretilmiş küçük PMD1 (.pm1) dosyası (bölüm 7 mutlak ofset taşır)."""
    sec_cnt = 4
    hdr_total = 32 + sec_cnt * 16  # 0x60
    # Bölüm 1: 32B, Bölüm 6: MSG1 (16B hizalı), Bölüm 7: 16B (bölüm 8 ofsetini taşır!), Bölüm 8: 32B
    s1_off = hdr_total
    s1 = b"test.AMD".ljust(32, b"\x00")
    s6_off = s1_off + len(s1)
    s6 = bmd + b"\x00" * ((-len(bmd)) & 15)
    s7_off = s6_off + len(s6)
    s8_off = s7_off + 16
    s7 = struct.pack("<IIII", 3, s8_off, 4, 0)  # mutlak s8_off işaretçisi!
    s8 = b"\xaa" * 32
    total = s8_off + len(s8)
    hdr = struct.pack("<II4sIIIII", 0, total, b"PMD1", 0, sec_cnt, 0, 0, 0)
    secs = b"".join(
        [
            struct.pack("<IIII", 1, 32, 1, s1_off),
            struct.pack("<IIII", 6, len(s6), 1, s6_off),
            struct.pack("<IIII", 7, 16, 1, s7_off),
            struct.pack("<IIII", 8, len(s8), 1, s8_off),
        ]
    )
    return hdr + secs + s1 + s6 + s7 + s8


def _build_bvp(bmds: list[bytes]) -> bytes:
    table = bytearray(len(bmds) * 12)
    body = bytearray()
    base = len(table)
    for i, bmd in enumerate(bmds):
        while (base + len(body)) % 16 != 0:
            body.append(0)
        struct.pack_into("<III", table, i * 12, 1, base + len(body), len(bmd))
        body.extend(bmd)
    while (base + len(body)) % 16 != 0:
        body.append(0)
    return bytes(table) + bytes(body)


def _build_pak_v2(members: list[tuple[str, bytes]]) -> bytes:
    out = bytearray(struct.pack("<I", len(members)))
    for name, payload in members:
        out.extend(name.encode("ascii").ljust(32, b"\x00")[:32])
        out.extend(struct.pack("<I", len(payload)))
        out.extend(payload)
    return bytes(out)


def _build_pak_v1(members: list[tuple[str, bytes]]) -> bytes:
    out = bytearray()
    for i, (name, payload) in enumerate(members):
        out.extend(name.encode("ascii").ljust(252, b"\x00")[:252])
        out.extend(struct.pack("<I", len(payload)))
        out.extend(payload)
        if i + 1 < len(members):
            rem = len(out) % 64
            if rem:
                out.extend(b"\x00" * (64 - rem))
    return bytes(out)


def _build_ctd(strings: list[bytes], stride: int = 32, hdr_sz: int = 16) -> bytes:
    data_sz = len(strings) * stride
    if hdr_sz == 16:
        hdr = struct.pack("<IIII", data_sz, len(strings), 0, 0)
    else:
        hdr = struct.pack("<II", data_sz, len(strings))
    body = b"".join(s.ljust(stride, b"\x00")[:stride] for s in strings)
    return hdr + body


def test_msg1_roundtrip_and_turkish_inject() -> None:
    bmd = _build_msg1(
        dialogs=[
            ("MSG_001", 0, [b"\xf1\x41Hello \xf1\x25!\nHow are you?\xf1\x21", b"\xf1\x41Second page.\xf1\x21"]),
        ],
        selects=[("SEL_001", [b"Yes", b"No"])],
        speakers=[b"Yosuke"],
    )
    assert PLUGIN.detect("commu/test.bmd", bmd[:64])
    entries = PLUGIN.extract(bmd, {SOURCE_PATH: "commu/test.bmd"})
    assert len(entries) == 5

    # Değişiklik olmadan bayt bayt aynı (round-trip)
    unchanged = {e.key: e.source for e in entries}
    assert PLUGIN.inject(bmd, unchanged) == bmd
    assert PLUGIN.inject(bmd, {}) == bmd

    # Türkçe karakterlerle değişiklik (ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü)
    dlg_entry = next(e for e in entries if e.key == "MSG_001:0")
    tr_text = dlg_entry.source.replace("Hello", "Merhaba").replace("How are you?", "Nasılsın? ÇĞİÖŞÜ çğıöşü")
    patched = PLUGIN.inject(bmd, {"MSG_001:0": tr_text, "SEL_001:0": "Evet", "spk:0": "Yosuke"})
    assert patched != bmd
    re_entries = {e.key: e.source for e in PLUGIN.extract(patched, {SOURCE_PATH: "commu/test.bmd"})}
    assert re_entries["MSG_001:0"] == tr_text
    assert re_entries["SEL_001:0"] == "Evet"
    assert re_entries["SEL_001:1"] == "No"


def test_msg1_broken_placeholder_rejected() -> None:
    bmd = _build_msg1(dialogs=[("MSG_001", 0xFFFF, [b"\xf1\x41Hello \xf1\x25!\xf1\x21"])])
    with pytest.raises(FormatError):
        PLUGIN.inject(bmd, {"MSG_001:0": "Kodlar silindi!"})


def test_flw0_roundtrip_and_growth() -> None:
    bmd = _build_msg1(dialogs=[("MSG_BF", 0xFFFF, [b"\xf1\x41Hi\xf1\x21"])])
    bf = _build_flw0(bmd)
    assert PLUGIN.detect("event_data/test.bf", bf[:64])
    entries = PLUGIN.extract(bf, {SOURCE_PATH: "event_data/test.bf"})
    assert PLUGIN.inject(bf, {e.key: e.source for e in entries}) == bf

    longer = entries[0].source.replace("Hi", "Çok daha uzun bir Türkçe diyalog cümlesi: ğüşiöç ĞÜŞİÖÇ")
    patched = PLUGIN.inject(bf, {entries[0].key: longer})
    assert patched.endswith(b"label_a\x00label_b\x00")
    re_entries = PLUGIN.extract(patched, {SOURCE_PATH: "event_data/test.bf"})
    assert re_entries[0].source == longer


def test_pmd1_preserves_other_section_offsets_when_growing() -> None:
    bmd = _build_msg1(dialogs=[("MSG_PM", 0xFFFF, [b"\xf1\x41Hi\xf1\x21"])])
    pm1 = _build_pmd1(bmd)
    orig_s7_ptr = struct.unpack_from("<I", pm1, struct.unpack_from("<I", pm1, 32 + 2 * 16 + 12)[0] + 4)[0]

    entries = PLUGIN.extract(pm1, {SOURCE_PATH: "event/e070/test.PM1"})
    assert PLUGIN.inject(pm1, {e.key: e.source for e in entries}) == pm1

    # Büyüyen metin: bölüm 6 sona eklenir, bölüm 7 ve bölüm 8 yer değiştirmez!
    huge = entries[0].source.replace("Hi", "Uzun Türkçe metin " * 20)
    patched = PLUGIN.inject(pm1, {entries[0].key: huge})
    s7_off = struct.unpack_from("<I", patched, 32 + 2 * 16 + 12)[0]
    s8_off = struct.unpack_from("<I", patched, 32 + 3 * 16 + 12)[0]
    assert struct.unpack_from("<I", patched, s7_off + 4)[0] == orig_s7_ptr == s8_off
    re_entries = PLUGIN.extract(patched, {SOURCE_PATH: "event/e070/test.PM1"})
    assert re_entries[0].source == huge


def test_bvp_and_nested_pak_and_tables() -> None:
    bmd1 = _build_msg1(dialogs=[("B1", 0xFFFF, [b"One"])])
    bmd2 = _build_msg1(dialogs=[("B2", 0xFFFF, [b"Two"])])
    bvp = _build_bvp([bmd1, bmd2])
    assert PLUGIN.detect("battle/BSV105.BVP", bvp[:64])
    bvp_e = PLUGIN.extract(bvp, {SOURCE_PATH: "battle/BSV105.BVP"})
    assert len(bvp_e) == 2
    assert PLUGIN.inject(bvp, {e.key: e.source for e in bvp_e}) == bvp
    bvp_p = PLUGIN.inject(bvp, {bvp_e[0].key: "Bir"})
    assert PLUGIN.extract(bvp_p, {SOURCE_PATH: "battle/BSV105.BVP"})[0].source == "Bir"

    # İç içe PAK v1 -> PAK v2 -> .bmd + .ctd
    ctd = _build_ctd([b"Settings", b"Save Game"], stride=32, hdr_sz=16)
    inner_pak = _build_pak_v2([("msg.bmd", bmd1), ("menu.ctd", ctd)])
    outer_pak = _build_pak_v1([("sub/menu.bin", inner_pak)])
    pak_e = PLUGIN.extract(outer_pak, {SOURCE_PATH: "init_free.bin"})
    assert len(pak_e) == 3
    assert PLUGIN.inject(outer_pak, {e.key: e.source for e in pak_e}) == outer_pak

    ctd_key = next(e.key for e in pak_e if "menu.ctd" in e.key and e.source == "Settings")
    pak_p = PLUGIN.inject(outer_pak, {ctd_key: "Ayarlar"})
    re_pak = {e.key: e.source for e in PLUGIN.extract(pak_p, {SOURCE_PATH: "init_free.bin"})}
    assert re_pak[ctd_key] == "Ayarlar"

    # Sabit genişlik taşması reddedilmeli
    with pytest.raises(FormatError):
        PLUGIN.inject(outer_pak, {ctd_key: "A" * 40})


def test_detect_rejects_invalid_and_other_language_cpk() -> None:
    assert not PLUGIN.detect("data_de.cpk>commu/test.bmd", b"\x07\x00\x00\x00\x20\x00\x00\x00MSG1" + b"\x00" * 52)
    assert not PLUGIN.detect("data_e.cpk>title/title.bin", b"fc001_title01.AM" + b"\x00" * 48)
    assert not PLUGIN.detect("data_e.cpk>empty.bmd", b"")
    with pytest.raises(FormatError):
        MSG1.extract_msg1(b"NOT_MSG1")


def test_msg_tbl_and_aicalc_and_itemtbl() -> None:
    bmd = _build_msg1(dialogs=[("TBL_M", 0xFFFF, [b"Battle text"])])
    secs = [
        b"00".ljust(21, b"\x00") + b"Fool".ljust(21, b"\x00"),
        b"Attack".ljust(23, b"\x00") + b"Agi".ljust(23, b"\x00"),
        b"000".ljust(21, b"\x00") + b"Shadow".ljust(21, b"\x00"),
        b"000".ljust(21, b"\x00") + b"Izanagi".ljust(21, b"\x00"),
        bmd,
    ]
    raw_tbl = TBL._rebuild_tbl_sections(secs)
    entries = PLUGIN.extract(raw_tbl, {SOURCE_PATH: "battle/MSG.TBL"})
    by_key = {e.key: e.source for e in entries}
    assert by_key["arcana:0001"] == "Fool"
    assert by_key["skill:0000"] == "Attack"
    assert by_key["persona:0001"] == "Izanagi"
    assert by_key["msg:TBL_M:0"] == "Battle text"
    assert PLUGIN.inject(raw_tbl, by_key) == raw_tbl

    patched = PLUGIN.inject(raw_tbl, {"arcana:0001": "Deli", "msg:TBL_M:0": "Savaş metni"})
    re_by_key = {e.key: e.source for e in PLUGIN.extract(patched, {SOURCE_PATH: "battle/MSG.TBL"})}
    assert re_by_key["arcana:0001"] == "Deli"
    assert re_by_key["msg:TBL_M:0"] == "Savaş metni"

    # AICALC.TBL: gömülü FLW0
    bf = _build_flw0(bmd)
    aicalc = TBL._rebuild_tbl_sections([b"\x00" * 16, bf])
    ai_e = PLUGIN.extract(aicalc, {SOURCE_PATH: "battle/AICALC.TBL"})
    assert len(ai_e) == 1
    assert PLUGIN.inject(aicalc, {ai_e[0].key: ai_e[0].source}) == aicalc
    ai_p = PLUGIN.inject(aicalc, {ai_e[0].key: "Yapay zekâ"})
    assert PLUGIN.extract(ai_p, {SOURCE_PATH: "battle/AICALC.TBL"})[0].source == "Yapay zekâ"


def test_tmx0_and_spr0_decode_encode_roundtrip() -> None:
    resim_mod = sys.modules["p4g_test_pkg.resim"]
    # 4x4 PSMCT32 (RGBA8888, PS2 alfa=0x80) TMX0 oluştur
    w, h = 4, 4
    pixels = bytes([200, 100, 50, 0x80] * (w * h))
    hdr = bytearray(64)
    struct.pack_into("<HHI4s", hdr, 0, 2, 1, 64 + len(pixels), b"TMX0")
    struct.pack_into("<BHHBB", hdr, 0x11, 0, w, h, 0x00, 0)
    tmx = bytes(hdr) + pixels

    img = resim_mod.decode_tmx0(tmx)
    assert img is not None
    assert img.size == (4, 4)
    assert img.getpixel((0, 0)) == (200, 100, 50, 255)

    re_tmx = resim_mod.encode_tmx0(tmx, img)
    assert len(re_tmx) == len(tmx)
    assert re_tmx == tmx
