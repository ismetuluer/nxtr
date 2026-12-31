"""kh1525 eklentisi testleri. Gerçek oyun dosyası kullanılmaz; tüm örnekler elle üretilir.

Çalıştırma (depo kökünden): python -m pytest eklentiler/kh1525/tests
"""

from __future__ import annotations

import hashlib
import importlib.util
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_kh1525", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

PLUGIN = MODULE.PLUGIN
arsiv = MODULE.arsiv
ctd = MODULE.ctd
font = MODULE.font
kh2_msg = MODULE.kh2_msg
resim = MODULE.resim
exefs = MODULE.exefs


def _align16(n: int) -> int:
    return (n + 15) & ~15


def build_synthetic_ctd(messages: list[tuple[int, int, str]]) -> bytes:
    """Elle küçük bir `@CTD` v503 (UTF-16LE) dosyası kurar."""
    n_msg = len(messages)
    n_lay = max((lay for _, lay, _ in messages), default=0) + 1
    o_msg = 0x20
    o_lay = _align16(o_msg + n_msg * 8)
    o_str = _align16(o_lay + n_lay * 20)
    pool = bytearray()
    msg_tbl = bytearray(n_msg * 8)
    for idx, (mid, lidx, text) in enumerate(messages):
        soff = o_str + len(pool)
        pool.extend(text.encode("utf-16-le") + b"\x00\x00")
        struct.pack_into("<II", msg_tbl, idx * 8, mid, (lidx << 20) | soff)
    if (o_str + len(pool)) % 16 != 0:
        pool.extend(b"\x00" * (16 - ((o_str + len(pool)) % 16)))
    hdr = struct.pack("<4sIIHHIIII", b"@CTD", 503, 0x00320000, n_lay, n_msg, o_msg, o_lay, o_str, 0)
    mid_pad = b"\x00" * (o_lay - (o_msg + n_msg * 8))
    layouts = bytes(range(20)) * n_lay
    layouts += b"\x00" * (o_str - (o_lay + n_lay * 20))
    return hdr + bytes(msg_tbl) + mid_pad + layouts + bytes(pool)


class _MemStorage:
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
        self.files = dict(files)

    def open(self, path: str) -> _MemStorage:
        return _MemStorage(self._files[path])


def build_synthetic_hed_pkg(items: list[tuple[str, bytes, bool, bool]]) -> tuple[bytes, bytes]:
    """`(path, data, encrypted, compress)` listesinden sentetik HED+PKG üretir."""
    pkg = bytearray()
    hed_entries = []
    for path, data, enc, comp in items:
        if len(pkg) % 16 != 0:
            pkg.extend(b"\x00" * (16 - (len(pkg) % 16)))
        off = len(pkg)
        rec, dlen, olen = arsiv.pack_pkg_record(data, encrypted=enc, compress=comp, create_date=0x66000000)
        pkg.extend(rec)
        hed_entries.append(
            arsiv.HedEntry(
                md5=hashlib.md5(path.encode("ascii")).digest(),
                offset=off,
                data_length=dlen,
                original_length=olen,
            )
        )
    return arsiv.build_hed(hed_entries), bytes(pkg)


def build_synthetic_font(itype: int = 3) -> tuple[bytes, bytes, bytes]:
    """`i I s S ç Ç g G` gliflerini içeren küçük 128×128 TIM2 + .inf + .cod fontu kurar."""
    w, h, cw, ch = 128, 128, 16, 16
    chars = ["i", "I", "s", "S", "ç", "Ç", "g", "G"]
    recs = []
    if itype == 3:
        pix = bytearray(w * h * 4)
        clut = b""
        ccol, ctype = 0, 0
    else:
        pix = bytearray(w * h)
        clut = bytearray(256 * 4)
        for i in range(256):
            clut[i * 4 : i * 4 + 4] = bytes((255, 255, 255, i))
        clut = bytes(clut)
        ccol, ctype = 256, 3

    def set_px(x: int, y: int, val: int) -> None:
        if itype == 3:
            off = (y * w + x) * 4
            pix[off : off + 4] = bytes((255, 255, 255, min(128, val // 2)))
        else:
            pix[y * w + x] = val

    for idx, ch_s in enumerate(chars):
        gx = (idx % 8) * cw
        gy = (idx // 8) * ch
        recs.append(font.GlyphRec(codepoint=ord(ch_s), x=gx, y=gy, flags=0, advance=10))
        if ch_s == "i":
            # Nokta (y=2..3) + boşluk (y=4..5) + gövde (y=6..12)
            for y in (2, 3):
                for x in (6, 7):
                    set_px(gx + x, gy + y, 255)
            for y in range(6, 13):
                for x in (6, 7):
                    set_px(gx + x, gy + y, 255)
        else:
            for y in range(4, 12):
                for x in range(4, 11):
                    set_px(gx + x, gy + y, 255)
            if ch_s in ("ç", "Ç"):
                for y in (12, 13, 14):
                    set_px(gx + 7, gy + y, 255)

    inf_b = font.build_inf(font.FontInf(count=len(recs), atlas_w=w, atlas_h=h, cell_w=cw, cell_h=ch, tail=b"\xcd" * 8))
    cod_b = font.build_cod(recs)
    isz = len(pix)
    csz = len(clut)
    hsz = 48
    tsz = hsz + isz + csz
    file_hdr = struct.pack("<4sBBH8s", b"TIM2", 4, 0, 1, b"\x00" * 8)
    pic_hdr = struct.pack("<IIIHHBBBBHH24s", tsz, csz, isz, hsz, ccol, 0, 1, ctype, itype, w, h, b"\x00" * 24)
    tm2_b = file_hdr + pic_hdr + bytes(pix) + clut
    return inf_b, cod_b, tm2_b


def test_ctd_round_trip_is_byte_identical() -> None:
    sample = build_synthetic_ctd(
        [
            (0x00320000, 0, ""),
            (0x00320001, 0, "Languages"),
            (0x00320002, 1, "[BGTRANS:a.tm2]Press \ue129 to continue.\nNext line."),
            (0x00320003, 2, "Türkçe ğüşiöçİĞÜŞÖÇ"),
        ]
    )
    assert PLUGIN.detect("uk/ctd/ct00100.ctd", sample[:64])
    assert not PLUGIN.detect("uk/ctd/ct00100.ctd", b"NOPE")
    entries = PLUGIN.extract(sample)
    assert [e.key for e in entries] == ["00320001", "00320002", "00320003"]
    assert len(entries[1].codes) == 2
    assert PLUGIN.inject(sample, {e.key: e.source for e in entries}) == sample
    assert PLUGIN.inject(sample, {}) == sample


def test_ctd_inject_changes_only_target_and_rejects_broken_code() -> None:
    sample = build_synthetic_ctd(
        [
            (0x00320001, 0, "Languages"),
            (0x00320002, 1, "[VOICE:v01]Press \ue129 now."),
        ]
    )
    entries = PLUGIN.extract(sample)
    patched = PLUGIN.inject(sample, {"00320001": "Diller"})
    after = PLUGIN.extract(patched)
    assert after[0].source == "Diller"
    assert after[1].source == entries[1].source
    assert after[1].codes == entries[1].codes

    with pytest.raises(Exception, match="kontrol kodu"):
        PLUGIN.inject(sample, {"00320002": "Kodsuz bozuk çeviri"})


def test_hed_pkg_archive_raw_encrypted_zlib_and_rebuild() -> None:
    c1 = build_synthetic_ctd([(1, 0, "Hello")])
    c2 = build_synthetic_ctd([(2, 0, "World")])
    c3 = build_synthetic_ctd([(3, 0, "Compressed")])
    hed, pkg = build_synthetic_hed_pkg(
        [
            ("uk/ctd/ct00100.ctd", c1, False, False),
            ("uk/ctd/ctmn000.ctd", c2, True, False),
            ("uk/message/diary/ctmn200.ctd", c3, True, True),
        ]
    )
    game = _MemGame({"Test.hed": hed, "Test.pkg": pkg})
    arc = arsiv.KhHedPkgArchive()
    assert arc.detect("Test.hed", hed[:64])
    reader = arc.open(game, "Test.hed")
    assert set(reader.members()) == {
        "uk/ctd/ct00100.ctd",
        "uk/ctd/ctmn000.ctd",
        "uk/message/diary/ctmn200.ctd",
    }
    assert reader.read("uk/ctd/ct00100.ctd") == c1
    assert reader.read("uk/ctd/ctmn000.ctd") == c2
    assert reader.read("uk/message/diary/ctmn200.ctd") == c3

    c2_new = PLUGIN.inject(c2, {"00000002": "Dünya"})
    rebuilt = arc.rebuild({"Test.hed": {"uk/ctd/ctmn000.ctd": c2_new}}, game)
    game2 = _MemGame(rebuilt)
    reader2 = arc.open(game2, "Test.hed")
    assert reader2.read("uk/ctd/ct00100.ctd") == c1
    assert reader2.read("uk/ctd/ctmn000.ctd") == c2_new
    assert reader2.read("uk/message/diary/ctmn200.ctd") == c3


@pytest.mark.parametrize("itype", [3, 5])
def test_font_patch_adds_six_turkish_glyphs_and_renders_preview(itype: int, tmp_path: Path) -> None:
    inf_b, cod_b, tm2_b = build_synthetic_font(itype=itype)
    n_inf, n_cod, n_tm2, added = font.patch_kh_font(inf_b, cod_b, tm2_b)
    assert added == ["ı", "İ", "ş", "Ş", "ğ", "Ğ"]
    inf2 = font.parse_inf(n_inf)
    recs2 = font.parse_cod(n_cod, inf2.count)
    cps = {r.codepoint for r in recs2}
    for ch in "ıİşŞğĞ":
        assert ord(ch) in cps
    preview = font.render_preview(n_inf, n_cod, n_tm2, tmp_path / f"preview_{itype}.png")
    assert preview.is_file() and preview.stat().st_size > 0


def test_resim_tim2_round_trip() -> None:
    _, _, tm2_b = build_synthetic_font(itype=3)
    img = font.parse_tim2(tm2_b).to_rgba()
    assert isinstance(img, Image.Image) and img.size == (128, 128)
    re_encoded = resim.encode_tim2_from_rgba(tm2_b, img)
    assert len(re_encoded) == len(tm2_b)


def test_exefs_ips32_patch() -> None:
    ro = b"PADDING" + b"Failed to save game data.\x00"
    fake_nso = bytearray(0x100 + len(ro))
    fake_nso[0:4] = b"NSO0"
    fake_nso[0x40:0x50] = bytes.fromhex("0123456789ABCDEF0123456789ABCDEF")
    # ro_off=0x100, ro_loc=0x2000, ro_sz=len(ro), flags=0 (sıkıştırılmamış)
    struct.pack_into("<III", fake_nso, 0x20, 0x100, 0x2000, len(ro))
    fake_nso[0x100:] = ro
    patches = exefs.make_exefs_patches(bytes(fake_nso))
    assert "0123456789ABCDEF0123456789ABCDEF" in patches
    ips = patches["0123456789ABCDEF0123456789ABCDEF"]
    assert ips.startswith(b"IPS32") and ips.endswith(b"EEOF")
    # Gerçek VA = 0x2000 + 7 = 0x2007 -> IPS ofset = 0x2107
    off, sz = struct.unpack_from(">IH", ips, 5)
    assert off == 0x2007 + 0x100 and sz == len(b"Failed to save game data.\x00")


def test_ctd_v1_bbs_round_trip_and_inject() -> None:
    # Sentetik @CTD v1 (BBS): 2 mesaj, 1 yerleşim
    o_msg = 0x20
    o_lay = 0x40  # 2*12=24 -> 16 hiza = 0x40
    o_str = 0x60  # 1*32=32 -> 0x60
    s0 = b"Ventus\x00"
    s1 = b"Press {BTN_A} now\x00"
    pool = s0 + s1
    if (o_str + len(pool)) % 16 != 0:
        pool += b"\x00" * (16 - ((o_str + len(pool)) % 16))
    hdr = struct.pack("<4sIIHHIIII", b"@CTD", 1, 0, 1, 2, o_msg, o_lay, o_str, 0)
    tbl = struct.pack("<III", 0x30000000, o_str, 0) + struct.pack("<III", 0x30000001, o_str + len(s0), 0)
    pad = b"\x00" * (o_lay - (o_msg + len(tbl)))
    lay = b"\xaa" * 32
    raw = hdr + tbl + pad + lay + pool

    assert PLUGIN.detect("bbs.ctd", raw[:64])
    entries = PLUGIN.extract(raw)
    assert [e.key for e in entries] == ["30000000", "30000001"]
    assert len(entries[1].codes) == 1
    assert PLUGIN.inject(raw, {e.key: e.source for e in entries}) == raw
    patched = PLUGIN.inject(raw, {"30000000": "Terra"})
    assert PLUGIN.extract(patched)[0].source == "Terra"


def test_kh2_bar_msg_round_trip_and_inject() -> None:
    # Sentetik KH2 BAR\x01 + type=2 MSG ("Hi!" = 0x35 0xA2 0x48, "Ok" = 0x3C 0xA4)
    m0 = bytes([0x35, 0xA2, 0x48, 0x00])  # "Hi!"
    m1 = bytes([0x3C, 0xA4, 0x07, 0xFF, 0x00, 0x00, 0xFF, 0x48, 0x00])  # "Ok" + renk kodu + "!"
    hdr_sz = 8 + 2 * 8
    msg_sec = struct.pack("<IIIIII", 1, 2, 10, hdr_sz, 11, hdr_sz + len(m0)) + m0 + m1
    bar_hdr = struct.pack("<4sIII", b"BAR\x01", 2, 0, 0)
    e0 = kh2_msg.BarEntry(2, b"al\x00\x00", 0, len(msg_sec), msg_sec)
    e1 = kh2_msg.BarEntry(24, b"md_m", 0, 8, b"IMGD1234")
    bar = kh2_msg.build_bar(bar_hdr, [e0, e1])

    assert PLUGIN.detect("al.bar", bar[:64])
    entries = PLUGIN.extract(bar)
    assert [(e.key, e.source) for e in entries] == [("al:0000000A", "Hi!"), ("al:0000000B", "Ok⟦1⟧!")]
    assert PLUGIN.inject(bar, {e.key: e.source for e in entries}) == bar
    patched = PLUGIN.inject(bar, {"al:0000000A": "Hello!"})
    after = PLUGIN.extract(patched)
    assert after[0].source == "Hello!" and after[1].source == "Ok⟦1⟧!"
    # IMGD bölümü bozulmamış olmalı
    _, bar_entries = kh2_msg.parse_bar(patched)
    assert bar_entries[1].data == b"IMGD1234"


def test_repack_remastered_record_preserves_other_assets() -> None:
    # Sentetik remastered PKG kaydı (şifreli + zlib, 2 remastered alt dosya: FR_a.bin ve UK_a.bin)
    import zlib

    main_d = b"MAIN_SWITCH_DATA_1234567890" * 4
    fr_d = b"FRENCH_ORIG_DATA" * 4
    uk_d = b"ENGLISH_ORIG_DATA" * 4
    c_main = zlib.compress(main_d)
    c_fr = zlib.compress(fr_d)
    c_uk = zlib.compress(uk_d)
    hdr16 = struct.pack("<IIII", len(main_d), 2, len(c_main), 0x66000000)
    off0 = 16 + 2 * 48 + _align16(len(main_d))
    off1 = off0 + _align16(len(fr_d))
    rtbl = (
        b"FR_a.bin".ljust(32, b"\x00")
        + struct.pack("<IIII", off0, 0xFFFF, len(fr_d), len(c_fr))
        + b"UK_a.bin".ljust(32, b"\x00")
        + struct.pack("<IIII", off1, 0xFFFF, len(uk_d), len(c_uk))
    )
    b_main = arsiv.xor_crypt(c_main + b"\x00" * (_align16(len(c_main)) - len(c_main)), hdr16)
    b_fr = arsiv.xor_crypt(c_fr + b"\x00" * (_align16(len(c_fr)) - len(c_fr)), hdr16)
    b_uk = arsiv.xor_crypt(c_uk + b"\x00" * (_align16(len(c_uk)) - len(c_uk)), hdr16)
    orig_rec = hdr16 + rtbl + b_main + b_fr + b_uk

    uk_new = b"TURKCE_YENI_VERI!" * 6
    new_rec, dlen, olen = arsiv.repack_remastered_record(orig_rec, remastered_overrides={"UK_a.bin": uk_new})
    assert dlen == len(new_rec) and olen == len(main_d)
    # Switch motoru için sıkıştırılmış csz/rcsz 16 baytın katı olmalı
    _ndsz, _nrcnt, ncsz, _ = struct.unpack_from("<IIII", new_rec, 0)
    assert ncsz % 16 == 0
    for j in range(2):
        _roff, _ro, _rdsz, rcsz = struct.unpack_from("<IIII", new_rec, 16 + j * 48 + 32)
        assert rcsz % 16 == 0
    dec_main, _, _, _ = arsiv.unpack_pkg_record(new_rec)
    assert dec_main == main_d
    rems = {name: data for name, _o, data in arsiv.unpack_remastered_assets(new_rec)}
    assert rems["FR_a.bin"] == fr_d
    assert rems["UK_a.bin"] == uk_new


def test_xor_crypt_handles_unaligned_lengths() -> None:
    seed = bytes(range(16))
    payload = bytes(range(216))  # 16'nın katı değil (PC OpenKh.Egs akışları)
    enc = arsiv.xor_crypt(payload, seed)
    assert enc[-8:] != payload[-8:]
    assert arsiv.xor_crypt(enc, seed) == payload


def test_resim_l2d_embedded_tim2_export_and_inject(tmp_path: Path) -> None:
    _, _, tm2_b = build_synthetic_font(itype=3)
    l2d = b"L2D@0500" + (b"\x00" * 56) + tm2_b + (b"\x55" * 32)
    slices = resim.find_l2d_tim2_slices(l2d)
    assert slices == [(64, len(tm2_b))]

    files = ["Mare.hed>uk/l2d/test.l2d"]
    exported = resim.export_originals(lambda _p: l2d, files, tmp_path)
    assert exported == ["Mare.hed__uk_l2d_test__tex00.png"]
    # Değiştirilmiş PNG ile yerinde L2D yaması
    img = Image.open(tmp_path / "orijinal" / exported[0]).convert("RGBA")
    img.putpixel((0, 0), (10, 20, 30, 255))
    img.save(tmp_path / "turkce" / exported[0], "PNG")
    patches = resim.collect_turkish_patches(lambda _p: l2d, files, tmp_path / "turkce")
    assert "Mare.hed>uk/l2d/test.l2d" in patches
    patched = patches["Mare.hed>uk/l2d/test.l2d"]
    assert len(patched) == len(l2d)
    assert patched[:64] == l2d[:64] and patched[64 + len(tm2_b) :] == l2d[64 + len(tm2_b) :]


def test_resim_imgd_imgz_and_dds_round_trip() -> None:
    # Sentetik 4x4 32-bit IMGD (PS2 0..128 alfa) + IMGZ
    w, h = 4, 4
    px = bytes([200, 100, 50, 128] * (w * h))
    imgd_hdr = bytearray(64)
    imgd_hdr[0:4] = b"IMGD"
    struct.pack_into("<IIII", imgd_hdr, 4, 0x100, 64, len(px), 64 + len(px))
    struct.pack_into("<HH", imgd_hdr, 0x1C, w, h)
    struct.pack_into("<H", imgd_hdr, 0x32, 0x13)
    imgd = bytes(imgd_hdr) + px
    imgz = struct.pack("<4sIIIII", b"IMGZ", 0x100, 16, 1, 32, len(imgd)) + b"\x00" * 8 + imgd
    assert resim.find_imgz_slices(imgz) == [(32, len(imgd))]
    im = resim.parse_imgd_to_rgba(imgd)
    assert im.size == (w, h) and im.getpixel((0, 0)) == (200, 100, 50, 255)
    assert resim.encode_imgd_from_rgba(imgd, im) == imgd

    # Sentetik 4x4 32-bit BGRA DDS (Switch 0x1007)
    dds_hdr = bytearray(128)
    dds_hdr[0:4] = b"DDS "
    struct.pack_into("<6I", dds_hdr, 4, 124, 0x1007, h, w, w * 4, 0)
    struct.pack_into("<8I", dds_hdr, 76, 32, 0x41, 0, 32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000)
    bgra = bytes([50, 100, 200, 255] * (w * h))
    dds = bytes(dds_hdr) + bgra
    dim = resim.parse_dds_to_rgba(dds)
    assert dim.size == (w, h) and dim.getpixel((0, 0)) == (200, 100, 50, 255)
    assert resim.encode_dds_from_rgba(dds, dim) == dds




