"""well_dweller eklentisi testleri. Gerçek oyun dosyası kullanılmaz; tüm örnekler elle üretilir.

Çalıştırma (uygulama klasöründen): python -m pytest eklentiler/well_dweller/tests
"""

from __future__ import annotations

import importlib.util
import io
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from nxceviri.core.formats.base import SOURCE_LANGUAGE, FormatError
from nxceviri.core.translate import placeholders

KLASOR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "eklenti_well_dweller", KLASOR / "plugin.py", submodule_search_locations=[str(KLASOR)]
)
assert SPEC is not None
assert SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
PLUGIN = MODULE.PLUGIN
GMWIN = MODULE.gmwin

SAMPLE_INI = (
    "[english]\r\n"
    "1=Start\r\n"
    "2=Options\r\n"
    "550=Allows you to slingshot by tapping $ after holding @\r\n"
    "86=Line one. ~~Line two with [shake]danger[/shake] and [delay]pause.\r\n"
    "1086=Buy $ for @[s_currency_spark]?\r\n"
    "1511=CHALLENGE:[c_white]~Complete this. ~[wave]Reward: 100 [s_currency_spark][/wave]\r\n"
    "\r\n"
    "[japanese]\r\n"
    "1=スタート\r\n"
    "2=オプション\r\n"
    "\r\n"
    "[german]\r\n"
    "1=Starten\r\n"
    "2=Optionen\r\n"
).encode()


def _build_synthetic_gmwin() -> bytes:
    """Küçük, geçerli bir GameMaker FORM (bytecode 17) dosyası üretir.

    İçerik: GEN8, OPTN, SOND, AGRP, SPRT (1 metin sprite: s_lang0), BGND, PATH, SCPT, SHDR,
    FONT (2 font: fnt_default ve scribble_fallback_font), OBJT, FEDS, ACRV, TAGS, ROOM,
    EMBI, TPAG, TGIN, FEAT, STRG, TXTR (2 PNG sayfası), AUDO (1 ses).
    """
    # 1. İki sentetik PNG doku sayfası üret (256x256):
    #    tex 0: fnt_default (0,0,256x192) ve scribble_fallback_font (0,192,256x64)
    #    tex 1: s_lang0 sprite (10,10,64x20)
    tex0 = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d0 = ImageDraw.Draw(tex0)
    # Basit beyaz harf çizimleri (ASCII + ç/ö/ü/â/î/û + büyükleri)
    font0_chars = [
        (" ", 2, 2, 6, 20),
        ("A", 10, 2, 10, 20),
        ("C", 22, 2, 10, 20),
        ("G", 34, 2, 10, 20),
        ("I", 46, 2, 6, 20),
        ("O", 54, 2, 10, 20),
        ("S", 66, 2, 10, 20),
        ("U", 78, 2, 10, 20),
        ("a", 90, 2, 9, 20),
        ("c", 101, 2, 9, 20),
        ("g", 112, 2, 9, 20),
        ("i", 123, 2, 5, 20),
        ("o", 130, 2, 9, 20),
        ("s", 141, 2, 9, 20),
        ("u", 152, 2, 9, 20),
        ("Â", 10, 26, 10, 24),
        ("Ç", 22, 26, 10, 24),
        ("Ö", 34, 26, 10, 24),
        ("Ü", 46, 26, 10, 24),
        ("â", 58, 26, 9, 22),
        ("ç", 69, 26, 9, 24),
        ("î", 80, 26, 7, 22),
        ("ö", 89, 26, 9, 22),
        ("û", 100, 26, 9, 22),
        ("ü", 111, 26, 9, 22),
    ]
    for ch, gx, gy, gw, _gh in font0_chars:
        if ch == " ":
            continue
        if ch == "i":
            # Nokta üstte (gy+3..gy+5), gövde altta (gy+8..gy+16)
            d0.rectangle([gx + 1, gy + 3, gx + 3, gy + 5], fill=(255, 255, 255, 255))
            d0.rectangle([gx + 1, gy + 8, gx + 3, gy + 16], fill=(255, 255, 255, 255))
        elif ch in ("ç", "Ç"):
            # Gövde + altta çengel (gy+17..gy+21)
            d0.rectangle([gx + 1, gy + 6, gx + gw - 2, gy + 16], fill=(255, 255, 255, 255))
            d0.rectangle([gx + gw // 2 - 1, gy + 17, gx + gw // 2 + 1, gy + 21], fill=(255, 255, 255, 255))
        elif ch in ("Â", "â", "î", "û"):
            # Şapka üstte (gy+1..gy+4) + gövde
            d0.polygon([(gx + 1, gy + 4), (gx + gw // 2, gy + 1), (gx + gw - 2, gy + 4)], fill=(255, 255, 255, 255))
            d0.rectangle([gx + 1, gy + 7, gx + gw - 2, gy + 16], fill=(255, 255, 255, 255))
        elif ch in ("Ö", "ö", "Ü", "ü"):
            d0.rectangle([gx + 1, gy + 2, gx + 3, gy + 4], fill=(255, 255, 255, 255))
            d0.rectangle([gx + gw - 4, gy + 2, gx + gw - 2, gy + 4], fill=(255, 255, 255, 255))
            d0.rectangle([gx + 1, gy + 7, gx + gw - 2, gy + 16], fill=(255, 255, 255, 255))
        else:
            top = gy + 4 if ch.isupper() else gy + 8
            d0.rectangle([gx + 1, top, gx + gw - 2, gy + 16], fill=(255, 255, 255, 255))

    # Fallback font (ASCII yalnızca, 0..192+64 içinde y=192..210 arası)
    fb_chars = [
        (" ", 2, 2, 5, 14),
        ("A", 8, 2, 7, 14),
        ("C", 16, 2, 7, 14),
        ("G", 24, 2, 7, 14),
        ("I", 32, 2, 5, 14),
        ("O", 38, 2, 7, 14),
        ("S", 46, 2, 7, 14),
        ("U", 54, 2, 7, 14),
        ("a", 62, 2, 6, 14),
        ("c", 69, 2, 6, 14),
        ("g", 76, 2, 6, 14),
        ("i", 83, 2, 5, 14),
        ("o", 89, 2, 6, 14),
        ("s", 96, 2, 6, 14),
        ("u", 103, 2, 6, 14),
        ("^", 110, 2, 6, 14),
        (",", 117, 2, 4, 14),
        (".", 122, 2, 4, 14),
    ]
    for ch, gx, gy, gw, _gh in fb_chars:
        if ch == " ":
            continue
        ay = 192 + gy
        if ch == "i":
            d0.rectangle([gx + 1, ay + 1, gx + 3, ay + 3], fill=(255, 255, 255, 255))
            d0.rectangle([gx + 1, ay + 5, gx + 3, ay + 11], fill=(255, 255, 255, 255))
        elif ch == ".":
            d0.rectangle([gx + 1, ay + 9, gx + 2, ay + 11], fill=(255, 255, 255, 255))
        elif ch == ",":
            d0.rectangle([gx + 1, ay + 9, gx + 2, ay + 13], fill=(255, 255, 255, 255))
        elif ch == "^":
            d0.polygon([(gx, ay + 4), (gx + gw // 2, ay + 1), (gx + gw - 1, ay + 4)], fill=(255, 255, 255, 255))
        else:
            top = ay + 2 if ch.isupper() else ay + 5
            d0.rectangle([gx + 1, top, gx + gw - 2, ay + 11], fill=(255, 255, 255, 255))

    tex1 = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d1 = ImageDraw.Draw(tex1)
    d1.rectangle([10, 10, 73, 29], fill=(255, 255, 255, 255))

    def _to_png(im: Image.Image) -> bytes:
        b = io.BytesIO()
        im.save(b, format="PNG")
        return b.getvalue()

    png0 = _to_png(tex0)
    png1 = _to_png(tex1)

    # 2. İki geçişli ofset çözümü ile sentetik FORM dosyası kur
    strings = [
        "WellDweller",
        "Default",
        "Well Dweller",
        "s_lang0",
        "fnt_default",
        "Texturina",
        "scribble_fallback_font",
        "Droid Sans Mono",
        "obj_main",
        "rm_menu",
        "Layer_1",
        "texgrp_0",
        "",
        ".png",
        "feat_test",
    ]

    def build_pass(
        str_offs: dict[str, int],
        tpag_offs: list[int],
        txtr_base: int,
    ) -> tuple[bytes, dict[str, int], list[int], int]:
        def sp(s: str) -> int:
            return str_offs.get(s, 0)

        def chunk(tag: bytes, body: bytes) -> bytes:
            pad = (-len(body)) % 16
            return tag + struct.pack("<I", len(body) + pad) + body + b"\x00" * pad

        out = bytearray(b"FORM\x00\x00\x00\x00")

        # GEN8 (128 B)
        gen8 = bytearray(128)
        gen8[1] = 17  # bytecode 17
        struct.pack_into("<I", gen8, 4, sp("WellDweller"))
        struct.pack_into("<I", gen8, 8, sp("Default"))
        struct.pack_into("<I", gen8, 40, sp("WellDweller"))
        struct.pack_into("<I", gen8, 100, sp("Well Dweller"))
        out += chunk(b"GEN8", bytes(gen8))

        # OPTN (72 B, 1 sabit)
        optn = bytearray(72)
        struct.pack_into("<III", optn, 60, 1, sp("Default"), sp(""))
        out += chunk(b"OPTN", bytes(optn))

        # SPRT (1 sprite: s_lang0, s_ver=3, s_type=0, 1 frame -> tpag[2])
        sprt_body_off = len(out) + 8
        sprt_entry_off = sprt_body_off + 8
        sprt_entry = bytearray(92)
        struct.pack_into("<III", sprt_entry, 0, sp("s_lang0"), 64, 20)
        struct.pack_into("<iII", sprt_entry, 56, -1, 3, 0)
        struct.pack_into("<II", sprt_entry, 84, 1, tpag_offs[2] if len(tpag_offs) > 2 else 0)
        sprt_body = struct.pack("<II", 1, sprt_entry_off) + bytes(sprt_entry)
        out += chunk(b"SPRT", sprt_body)

        # FONT (2 font: fnt_default, scribble_fallback_font)
        font_body_off = len(out) + 8
        f_defs = [
            ("fnt_default", "Texturina", -28.0, tpag_offs[0] if tpag_offs else 0, 20, 0, 26, font0_chars),
            (
                "scribble_fallback_font",
                "Droid Sans Mono",
                -11.0,
                tpag_offs[1] if len(tpag_offs) > 1 else 0,
                11,
                0,
                14,
                fb_chars,
            ),
        ]
        # İki font ptr tablosu: 4 + 2*4 = 12 bayt
        f_entries: list[bytes] = []
        f_ptrs: list[int] = []
        cur_f = font_body_off + 4 + len(f_defs) * 4
        for fname, fdisp, fem, ftpag, fasc, fsdf, flh, gchars in f_defs:
            f_ptrs.append(cur_f)
            glist = sorted(gchars, key=lambda x: ord(x[0]))
            hdr = struct.pack(
                "<IIfIIHBBIIffIIII",
                sp(fname),
                sp(fdisp),
                fem,
                0,
                0,
                32,
                0,
                1,
                9647,
                ftpag,
                1.0,
                1.0,
                0,  # ascender_offset
                fasc,  # ascender
                fsdf,  # sdf_spread
                flh,  # line_height
            )
            assert len(hdr) == 56
            gc = len(glist)
            g_start = cur_f + 56 + 4 + gc * 4
            g_ptrs = [g_start + i * 18 for i in range(gc)]
            g_blobs = b"".join(
                struct.pack("<HHHHHhhHH", ord(ch), gx, gy, gw, gh, gw + 1, 0, 0, 0) for ch, gx, gy, gw, gh in glist
            )
            entry = hdr + struct.pack("<I", gc) + struct.pack(f"<{gc}I", *g_ptrs) + g_blobs
            if len(entry) % 4:
                entry += b"\x00" * (4 - len(entry) % 4)
            f_entries.append(entry)
            cur_f += len(entry)
        font_body = struct.pack("<I", len(f_defs)) + struct.pack(f"<{len(f_defs)}I", *f_ptrs) + b"".join(f_entries)
        out += chunk(b"FONT", font_body)

        # OBJT (1 nesne, 0 vertex, 15 boş olay listesi)
        objt_body_off = len(out) + 8
        obj0_off = objt_body_off + 8
        ev_list_off = obj0_off + 84
        ev_sub_base = ev_list_off + 4 + 15 * 4
        obj_hdr = bytearray(84)
        struct.pack_into("<I", obj_hdr, 0, sp("obj_main"))
        ev_ptrs = [ev_sub_base + i * 4 for i in range(15)]
        obj_body = bytes(obj_hdr) + struct.pack("<I15I", 15, *ev_ptrs) + b"\x00" * (15 * 4)
        out += chunk(b"OBJT", struct.pack("<II", 1, obj0_off) + obj_body)

        # ROOM (1 oda, 1 katman)
        room_body_off = len(out) + 8
        rm0_off = room_body_off + 8
        bgs_off = rm0_off + 100
        vws_off = bgs_off + 4
        obs_off = vws_off + 4
        tls_off = obs_off + 4
        lys_off = tls_off + 4
        ly0_off = lys_off + 8
        sqs_off = ly0_off + 48
        rm_hdr = bytearray(100)
        struct.pack_into("<II", rm_hdr, 0, sp("rm_menu"), sp(""))
        struct.pack_into("<IIII", rm_hdr, 40, bgs_off, vws_off, obs_off, tls_off)
        struct.pack_into("<II", rm_hdr, 92, lys_off, sqs_off)
        ly_hdr = bytearray(48)
        struct.pack_into("<III", ly_hdr, 0, sp("Layer_1"), 1, 2)
        rm_body = bytes(rm_hdr) + struct.pack("<IIIIII", 0, 0, 0, 0, 1, ly0_off) + bytes(ly_hdr) + struct.pack("<I", 0)
        out += chunk(b"ROOM", struct.pack("<II", 1, rm0_off) + rm_body)

        # TPAG (3 öğe: fnt_default, scribble_fallback_font, s_lang0)
        tpag_body_off = len(out) + 8
        new_tpag_offs = [tpag_body_off + 4 + 3 * 4 + i * 22 for i in range(3)]
        tpag_items = [
            (0, 0, 256, 192, 0, 0, 256, 192, 256, 192, 0),
            (0, 192, 256, 64, 0, 0, 256, 64, 256, 64, 0),
            (10, 10, 64, 20, 0, 0, 64, 20, 64, 20, 1),
        ]
        tpag_body = struct.pack("<I3I", 3, *new_tpag_offs) + b"".join(struct.pack("<11H", *it) for it in tpag_items)
        out += chunk(b"TPAG", tpag_body)

        # TGIN (version=1, count=1)
        tgin_body_off = len(out) + 8
        tg0_off = tgin_body_off + 12
        sub0 = tg0_off + 32
        tg_entry = (
            struct.pack(
                "<IIIIIIII",
                sp("texgrp_0"),
                sp(""),
                sp(".png"),
                0,
                sub0,
                sub0 + 4,
                sub0 + 8,
                sub0 + 12,
            )
            + b"\x00" * 16
        )
        out += chunk(b"TGIN", struct.pack("<III", 1, 1, tg0_off) + tg_entry)

        # FEAT (1 özellik)
        out += chunk(b"FEAT", struct.pack("<II", 1, sp("feat_test")))

        # STRG
        strg_body_off = len(out) + 8
        str_entry_ptrs: list[int] = []
        new_str_offs: dict[str, int] = {}
        cur_s = strg_body_off + 4 + len(strings) * 4
        s_blobs = bytearray()
        for s in strings:
            b = s.encode("utf-8")
            str_entry_ptrs.append(cur_s)
            new_str_offs[s] = cur_s + 4
            s_blobs += struct.pack("<I", len(b)) + b + b"\x00"
            pad = (-len(s_blobs)) % 4
            if pad:
                s_blobs += b"\x00" * pad
            cur_s = strg_body_off + 4 + len(strings) * 4 + len(s_blobs)
        strg_body = struct.pack("<I", len(strings)) + struct.pack(f"<{len(strings)}I", *str_entry_ptrs) + bytes(s_blobs)
        out += chunk(b"STRG", strg_body)

        # TXTR (2 PNG sayfası, 128 bayt hizalı)
        txtr_body_off = len(out) + 8
        hdr0_off = txtr_body_off + 4 + 2 * 4
        hdr1_off = hdr0_off + 28
        blobs_start = hdr1_off + 28
        pad0 = (-blobs_start) % 128
        bptr0 = blobs_start + pad0
        pad1 = (-(bptr0 + len(png0))) % 128
        bptr1 = bptr0 + len(png0) + pad1
        txtr_body = (
            struct.pack("<III", 2, hdr0_off, hdr1_off)
            + struct.pack("<7I", 1, 0, len(png0), 256, 256, 0, bptr0)
            + struct.pack("<7I", 1, 0, len(png1), 128, 128, 1, bptr1)
            + b"\x00" * pad0
            + png0
            + b"\x00" * pad1
            + png1
        )
        out += chunk(b"TXTR", txtr_body)

        # AUDO (1 küçük ses)
        audo_body_off = len(out) + 8
        a0_off = audo_body_off + 8
        audo_body = struct.pack("<III", 1, a0_off, 4) + b"WAVE"
        out += chunk(b"AUDO", audo_body)

        struct.pack_into("<I", out, 4, len(out) - 8)
        return bytes(out), new_str_offs, new_tpag_offs, txtr_body_off

    _, so, to, tb = build_pass({}, [0, 0, 0], 0)
    final_gm, _, _, _ = build_pass(so, to, tb)
    return final_gm


# ---- translations.ini testleri ----


def test_detect_accepts_only_translations_ini() -> None:
    assert PLUGIN.detect("translations.ini", SAMPLE_INI[:64])
    assert PLUGIN.detect("translations.ini", b"\xef\xbb\xbf" + SAMPLE_INI[:60])
    assert not PLUGIN.detect("translations - Copy.ini", SAMPLE_INI[:64])
    assert not PLUGIN.detect("options.ini", b"[LLVM-Switch]\r\nSDKDir=C:/x\r\n")
    assert not PLUGIN.detect("translations.ini", b"NOT_AN_INI")


def test_languages_and_default_english_extract() -> None:
    langs = PLUGIN.languages(SAMPLE_INI)
    assert langs == ["en", "ja", "de"]
    entries = PLUGIN.extract(SAMPLE_INI)
    assert [e.key for e in entries] == ["1", "2", "550", "86", "1086", "1511"]
    assert entries[0].source == "Start"
    # Başka dil seçilince yalnızca o dil döner
    ja_entries = PLUGIN.extract(SAMPLE_INI, {SOURCE_LANGUAGE: "ja"})
    assert [(e.key, e.source) for e in ja_entries] == [("1", "スタート"), ("2", "オプション")]


def test_round_trip_is_byte_identical() -> None:
    entries = PLUGIN.extract(SAMPLE_INI)
    assert PLUGIN.inject(SAMPLE_INI, {e.key: e.source for e in entries}) == SAMPLE_INI
    assert PLUGIN.inject(SAMPLE_INI, {}) == SAMPLE_INI
    bom_ini = b"\xef\xbb\xbf" + SAMPLE_INI
    assert PLUGIN.inject(bom_ini, {e.key: e.source for e in PLUGIN.extract(bom_ini)}) == bom_ini


def test_control_codes_movable_and_paired() -> None:
    entries = {e.key: e for e in PLUGIN.extract(SAMPLE_INI)}
    # 550: $ ve @ serbest yer değiştirebilmeli (tolerate_reorder altında)
    e550 = entries["550"]
    assert len(e550.codes) == 2
    assert PLUGIN.movable_code(e550.codes[0]) is True
    assert PLUGIN.movable_code(e550.codes[1]) is True
    swapped = "⟦2⟧ tuşunu basılı tutup ⟦1⟧ tuşuna bas"
    with placeholders.tolerate_reorder():
        out = PLUGIN.inject(SAMPLE_INI, {"550": swapped})
    assert b"550=@ tu\xc5\x9funu bas\xc4\xb1l\xc4\xb1 tutup $ tu\xc5\x9funa bas\r\n" in out

    # 86: ~~, [shake]/[/shake] çifti, [delay] katı
    e86 = entries["86"]
    assert PLUGIN.paired_code(e86.codes[1]) == ("shake", "open")
    assert PLUGIN.paired_code(e86.codes[2]) == ("shake", "close")
    assert PLUGIN.movable_code(e86.codes[0]) is False  # ~~
    assert PLUGIN.movable_code(e86.codes[3]) is False  # [delay]

    # 1086: [s_currency_spark] simgesi serbest
    e1086 = entries["1086"]
    assert PLUGIN.movable_code(e1086.codes[2]) is True

    # Eksik kontrol kodu FormatError verir
    with pytest.raises(FormatError):
        PLUGIN.inject(SAMPLE_INI, {"550": "kod yok"})


def test_inject_rejects_newline_and_unknown_key() -> None:
    assert PLUGIN.forbids_newline("1") is True
    with pytest.raises(FormatError):
        PLUGIN.inject(SAMPLE_INI, {"1": "iki\nsatır"})
    with pytest.raises(FormatError):
        PLUGIN.inject(SAMPLE_INI, {"999999": "bilinmeyen"})


def test_corrupt_ini_raises_format_error() -> None:
    with pytest.raises(FormatError):
        PLUGIN.extract(b"")
    with pytest.raises(FormatError):
        PLUGIN.extract(b"[other]\r\n1=abc\r\n")


# ---- game.win font yaması ve grafik çıkarma/yerleştirme testleri ----


def test_derived_files_patches_turkish_fonts_and_preserves_structure(tmp_path: Path) -> None:
    gm = _build_synthetic_gmwin()
    files = ["translations.ini", "game.win"]

    def reader(path: str) -> bytes:
        if path == "game.win":
            return gm
        raise KeyError(path)

    derived = PLUGIN.derived_files(reader, files, tmp_path)
    assert "game.win" in derived.files
    patched = derived.files["game.win"]
    assert patched[:4] == b"FORM"
    assert struct.unpack_from("<I", patched, 4)[0] == len(patched) - 8
    assert derived.font_notes

    # Yamalanmış game.win yeniden okunup tüm Türkçe + şapkalı harflerin eklendiği doğrulanır
    parsed = GMWIN.parse_game_win(patched)
    fonts = {f.name: f for f in GMWIN.read_fonts(patched, parsed)}
    expected_all = set("çğıİöşüÇĞÖŞÜâîûÂÎÛ")
    for fname in ("fnt_default", "scribble_fallback_font"):
        fnt = fonts[fname]
        glyph_chars = {chr(g.code) for g in fnt.glyphs}
        assert expected_all.issubset(glyph_chars), f"{fname} eksik: {expected_all - glyph_chars}"
        # Yeni eklenen her glif atlasında en az 1 görünür alfa pikseli taşımalı
        tex_img = GMWIN.read_texture_image(patched, parsed, fnt.tex_id)
        for ch in "ğĞıİşŞÎÛ":
            g = next(x for x in fnt.glyphs if x.code == ord(ch))
            box = (
                fnt.tpag.src_x + g.x,
                fnt.tpag.src_y + g.y,
                fnt.tpag.src_x + g.x + g.w,
                fnt.tpag.src_y + g.y + g.h,
            )
            crop = tex_img.crop(box)
            assert crop.getchannel("A").getbbox() is not None, f"{fname} '{ch}' boş çizildi"

    # İşaretçilerin tamamı geçerli STRG/TPAG/AUDO hedeflerini göstermeli
    gen8_disp_ptr = struct.unpack_from("<I", patched, parsed.chunks["GEN8"][0] + 100)[0]
    assert GMWIN.read_strg_string(patched, gen8_disp_ptr) == "Well Dweller"
    audo_off, _ = parsed.chunks["AUDO"]
    a0_ptr = struct.unpack_from("<I", patched, audo_off + 4)[0]
    assert patched[a0_ptr + 4 : a0_ptr + 8] == b"WAVE"


def test_graphics_export_and_reinject(tmp_path: Path) -> None:
    gm = _build_synthetic_gmwin()
    gfx_dir = tmp_path / "grafik_temizleme"

    def reader(path: str) -> bytes:
        if path == "game.win":
            return gm
        raise KeyError(path)

    exported = PLUGIN.graphics.export(reader, ["game.win"], gfx_dir)
    assert "s_lang0.png" in exported
    orig_png = gfx_dir / "orijinal" / "s_lang0.png"
    assert orig_png.is_file()
    assert (gfx_dir / "turkce").is_dir()

    # turkce/ içine farklı bir kırmızı resim koyup derived_files'ın onu TXTR[1]'e bastığını doğrula
    mod_img = Image.new("RGBA", (64, 20), (220, 40, 40, 255))
    mod_img.save(gfx_dir / "turkce" / "s_lang0.png")

    derived = PLUGIN.derived_files(reader, ["game.win"], tmp_path)
    patched = derived.files["game.win"]
    parsed = GMWIN.parse_game_win(patched)
    tex1 = GMWIN.read_texture_image(patched, parsed, 1)
    assert tex1.getpixel((15, 15)) == (220, 40, 40, 255)
