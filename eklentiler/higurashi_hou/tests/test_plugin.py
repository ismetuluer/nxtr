"""higurashi_hou eklentisi birim ve round-trip testleri (elle üretilmiş küçük örnekler)."""

from __future__ import annotations

import importlib
import struct
import sys
from pathlib import Path

try:
    import pytest
except ImportError:
    pytest = None  # type: ignore[assignment]

# Eklentiyi paket olarak yükle
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eklentiler.higurashi_hou import exefs_patch, font_fnt4, remilya_import, rom2, snr, txa_pic
from eklentiler.higurashi_hou.plugin import PLUGIN
from nxceviri.core.formats.base import FormatError


def _make_sample_snr() -> bytes:
    """Küçük bir sentetik SNR dosyası üretir (SAVEINFO + MSGSET + jump + SELECT)."""
    header = bytearray(0x50)
    header[0:4] = b"SNR "
    code_off = 0x50
    struct.pack_into("<I", header, 0x20, code_off)

    # 1) SAVEINFO (0xA0, level=0, U8String)
    sv_raw = "雛見沢の死".encode("cp932") + b"\x00"
    insn_sv = b"\xa0\x00" + bytes([len(sv_raw)]) + sv_raw

    # 2) MSGSET (0x86, id=1, flag=1, extra=0x7F, U16String)
    m1_raw = b"@vS01/001." + "「圭一、おはよう」".encode("cp932") + b"@k@r\x00"
    insn_m1 = b"\x86\x01\x00\x00\x01\x7f" + struct.pack("<H", len(m1_raw)) + m1_raw

    # 3) J (0x47) -> hedef: insn_m2
    m2_target = code_off + len(insn_sv) + len(insn_m1) + 5
    insn_j = b"\x47" + struct.pack("<I", m2_target)

    # 4) MSGSET (0x86)
    m2_raw = "みんな、いなくなった。".encode("cp932") + b"\x00"
    insn_m2 = b"\x86\x02\x00\x00\x01\x7f" + struct.pack("<H", len(m2_raw)) + m2_raw

    # 5) SELECT (0x8D)
    st_raw = "選択".encode("cp932") + b"\x00"
    si_raw = "はい".encode("cp932") + b"\x00" + "いいえ".encode("cp932") + b"\x00\x00"
    insn_sel = b"\x8d\x01\x00\x01\x00\x00\x00\x00" + bytes([len(st_raw)]) + st_raw + bytes([len(si_raw)]) + si_raw

    # 6) EXIT (0x00 0x00 0x00)
    insn_exit = b"\x00\x00\x00"

    body = insn_sv + insn_m1 + insn_j + insn_m2 + insn_sel + insn_exit
    raw = bytes(header) + body
    struct.pack_into("<I", header, 0x04, len(raw))
    return bytes(header) + body


def _make_sample_fnt4() -> bytes:
    """Küçük bir sentetik FNT4 yazı tipi üretir (A, C, G, I, O, S, U, a, c, g, i, o, s, u)."""
    hdr = bytearray(font_fnt4.HEADER_END)
    hdr[0:4] = b"FNT4"
    struct.pack_into("<I", hdr, 0x04, 1)
    struct.pack_into("<HH", hdr, 0x0C, 80, 20)
    # Varsayılan olarak tüm kod noktaları boş glife işaret etsin
    for cp in range(font_fnt4.CODEPOINT_COUNT):
        struct.pack_into("<I", hdr, font_fnt4.TABLE_OFFSET + cp * 4, font_fnt4.EMPTY_GLYPH_OFFSET)

    blob = bytearray()
    # Boş glif
    empty_g = font_fnt4.Fnt4Glyph(0, 80, 16, 16, 16, 0, 16, 16, b"\x00" * (16 * 16))
    blob.extend(font_fnt4.encode_glyph(empty_g))

    # Gerekli taban Latin glifleri
    for ch in "ACGIOSUacgiosu":
        px = bytearray(64 * 64)
        for y in range(20, 48):
            for x in range(20, 44):
                px[y * 64 + x] = 255
        if ch == "i":
            # Nokta + gövde ayırımı
            for y in range(10, 15):
                for x in range(29, 35):
                    px[y * 64 + x] = 255
            for y in range(15, 20):
                for x in range(20, 44):
                    px[y * 64 + x] = 0
        g = font_fnt4.Fnt4Glyph(0, 48, 24, 30, 28, 0, 64, 64, bytes(px))
        off = font_fnt4.HEADER_END + len(blob)
        blob.extend(font_fnt4.encode_glyph(g))
        struct.pack_into("<I", hdr, font_fnt4.TABLE_OFFSET + ord(ch) * 4, off)

    out = bytes(hdr) + bytes(blob)
    out = out[:8] + struct.pack("<I", len(out)) + out[12:]
    return out


def test_rom2_roundtrip() -> None:
    files = {
        "main.snr": b"SNR test data 1234",
        "dir/sub/a.bin": b"\x00\x01\x02\x03" * 20,
        "dir/b.txt": b"merhaba",
    }
    packed = rom2.build_rom2(files, data_align=1)
    assert packed.startswith(b"ROM2")

    class MemStorage:
        def __init__(self, b: bytes) -> None:
            self._b = b

        def read(self, off: int, size: int) -> bytes:
            return self._b[off : off + size]

    reader = rom2.Rom2Reader(MemStorage(packed))
    assert set(reader.members()) == set(files)
    for k, v in files.items():
        assert reader.read(k) == v


def test_rom2_align_512() -> None:
    files = {"x.bin": b"abc", "y/z.bin": b"0123456789"}
    packed = rom2.build_rom2(files, data_align=512)
    entries = rom2.list_rom2_entries(lambda o, s: packed[o : o + s])
    assert len(entries) == 2
    for e in entries:
        assert e.offset % 512 == 0
        assert packed[e.offset : e.offset + e.size] == files[e.path]


def test_fnt4_lzss_roundtrip() -> None:
    raw = (b"\x00" * 500 + b"\x11\x22\x33\x44\x55\x66\x77\x88" * 10 + b"\xff" * 200)
    comp = font_fnt4.lzss_compress(raw)
    assert font_fnt4.lzss_decompress(comp, len(raw)) == raw


def test_fnt4_turkish_patch() -> None:
    raw = _make_sample_fnt4()
    assert len(font_fnt4.missing_turkish(raw)) == 18
    patched, added = font_fnt4.patch_fnt4_turkish(raw)
    assert len(added) == 18
    assert font_fnt4.missing_turkish(patched) == ""
    for ch in font_fnt4.TURKISH_CHARS:
        g = font_fnt4.decode_glyph(patched, ord(ch))
        assert g is not None
        assert g.tex_w == 64


def test_snr_roundtrip_and_turkish_inject() -> None:
    data = _make_sample_snr()
    assert PLUGIN.detect("patch.rom>main.snr", data[:64]) is True
    assert PLUGIN.detect("other.bin", b"NOPE") is False
    assert PLUGIN.language(data) == "ja"

    entries = PLUGIN.extract(data)
    assert len(entries) == 6  # sv + m1 + m2 + st + si#0 + si#1
    # Değişiklik olmadan birebir aynı
    same = PLUGIN.inject(data, {e.key: e.source for e in entries})
    assert same == data

    # MSGSET satırını orijinalinden ÇOK DAHA UZUN Türkçe metinle değiştir -> relocator jump hedefini kaydırır!
    m1 = [e for e in entries if e.key.startswith("m:") and e.codes][0]
    long_tr = "⟦1⟧Çok uzun bir Türkçe cümle: ğĞıİşŞçÇöÖüÜâÂîÎûÛ!⟦2⟧⟦3⟧"
    updated = PLUGIN.inject(data, {m1.key: long_tr})
    assert len(updated) > len(data)
    # Yeniden oku: tüm satırlar sağlam ve m1 Türkçe, jump hedefi güncel!
    re_entries = PLUGIN.extract(updated)
    assert len(re_entries) == 6
    assert [e for e in re_entries if e.key == m1.key][0].source == long_tr

    # SELECT seçeneğini Türkçeye çevir
    si0 = [e for e in entries if e.key.startswith("si:")][0]
    upd_sel = PLUGIN.inject(data, {si0.key: "Evet, gidelim"})
    assert [e for e in PLUGIN.extract(upd_sel) if e.key == si0.key][0].source == "Evet, gidelim"

    # Kontrol kodu bozma -> FormatError
    try:
        PLUGIN.inject(data, {m1.key: "kodsuz"})
    except FormatError:
        pass
    else:
        raise AssertionError("FormatError bekleniyordu")

    # SAVEINFO u8 sınırı (>255 bayt) -> FormatError
    sv = [e for e in entries if e.key.startswith("sv:")][0]
    try:
        PLUGIN.inject(data, {sv.key: "Ş" * 140})
    except FormatError:
        pass
    else:
        raise AssertionError("FormatError bekleniyordu")


def test_snr_bad_input() -> None:
    try:
        PLUGIN.extract(b"BAD!")
    except FormatError:
        pass
    else:
        raise AssertionError("FormatError bekleniyordu")


def test_exefs_ips32_record() -> None:
    fake_code = b"\x00" * 0x100 + struct.pack("<5H", 0x3000, 0x3001, 0x3002, 0xFF0C, 0xFF0E)
    patches = exefs_patch.build_turkish_exefs_ips(fake_code, {"ui:yes": "Evet", "ui:no": "Hayır"})
    assert len(patches) == 1
    ips = next(iter(patches.values()))
    assert ips.startswith(b"IPS32")
    assert ips.endswith(b"EEOF")


def test_txa_pic_lzss_4_12_roundtrip() -> None:
    sample = (b"\x00\x00\x00\xff" * 64) + bytes(range(256)) + (b"\xab\xcd" * 100)
    packed = txa_pic.lzss_compress_4_12(sample)
    assert txa_pic.lzss_decompress_4_12(packed, len(sample)) == sample


def test_pic4_type2_decode() -> None:
    # 1 tile'lı sentetik PIC4 type=2 (palet + indeks düzlemi + alfa düzlemi)
    bw, bh = 4, 2
    stride = 4
    pal = bytearray(1024)
    pal[4:8] = bytes((0x11, 0x22, 0xFF, 0xFF))  # indeks 1: BGRA = (11,22,FF,FF) -> RGBA (FF,22,11)
    idx_plane = bytes([0, 1, 1, 0, 1, 0, 0, 1])
    alpha_plane = bytes([0, 255, 128, 0, 64, 0, 0, 255])
    packed = txa_pic.lzss_compress_4_12(bytes(pal) + idx_plane + alpha_plane)
    thdr = struct.pack("<HHHHHHHH I", 2, 0, 0, 0, 0, 0, bw, bh, len(packed))
    tile = thdr + packed
    first_off = 0x20 + 12
    tbl = struct.pack("<III", (1 << 16) | 1, first_off, len(tile))
    hdr = struct.pack("<4sIIHHHHIII", b"PIC4", 2, first_off + len(tile), 8, 8, 8, 8, 1, 12, 0)
    img = txa_pic.decode_pic4(hdr + tbl + tile)
    assert img.size == (8, 8)
    assert img.getpixel((1, 0)) == (0xFF, 0x22, 0x11, 255)
    assert img.getpixel((2, 0)) == (0xFF, 0x22, 0x11, 128)
    assert img.getpixel((0, 0)) == (0, 0, 0, 0)


def test_remilya_import_matching() -> None:
    script = (
        'OutputLine(NULL, "　彼女は何を謝っているのだろう。",\n'
        '           NULL, "Acaba ne için özür diliyor?", Line_Normal);\n'
        'OutputLine(NULL, "「だ、……大丈夫かな？",\n'
        '           NULL, "\\"İyi, ...iyi misin?", Line_Normal);\n'
        'OutputLine(NULL, "…かな？」",\n'
        '           NULL, "...acaba?\\"", Line_Normal);\n'
        'OutputLine(NULL, "…祖父と私は神となり、",\n'
        '           NULL, "...Dedem ve ben tanrı olup,", Line_Normal);\n'
        'OutputLine(NULL, "永遠の安寧を得るのだ。",\n'
        '           NULL, "sonsuz huzura kavuşacağız.", Line_Normal);\n'
        'OutputLine(NULL, "レナ",\n'
        '           NULL, "Rena,", Line_Normal);\n'
    )
    pairs = remilya_import.parse_output_lines(script, "onik_000.txt")
    assert len(pairs) == 6
    exact = {remilya_import.normalize_jp(p.jp): p.tr for p in pairs}
    loose = {remilya_import.normalize_jp_loose(p.jp): p.tr for p in pairs}
    entries = [
        snr.TextEntry(key="m:000001", index=0, source="⟦1⟧彼女は何を謝っているのだろう。⟦2⟧", codes=(), max_length=None, context=""),
        snr.TextEntry(key="m:000002", index=1, source="レナ⟦1⟧⟦2⟧「だ、……大丈夫かな？⟦3⟧⟦4⟧　…かな？」", codes=(), max_length=None, context=""),
        snr.TextEntry(key="m:000003", index=2, source="⟦1⟧祖父と私は神となり、⟦2⟧…永遠の安寧を得るのだ。", codes=(), max_length=None, context=""),
        snr.TextEntry(key="si:000001#0", index=3, source="レナ", codes=(), max_length=20, context=""),
    ]
    matched, cnt, total = remilya_import.match_entries(
        entries,
        exact,
        loose_map=loose,
        speaker_map={"レナ": "Rena"},
    )
    assert (cnt, total) == (3, 4)
    assert matched["m:000001"] == "⟦1⟧Acaba ne için özür diliyor?⟦2⟧"
    assert matched["m:000002"] == 'Rena⟦1⟧⟦2⟧"İyi, ...iyi misin?⟦3⟧⟦4⟧...acaba?"'
    assert matched["m:000003"] == "⟦1⟧...Dedem ve ben tanrı olup,⟦2⟧sonsuz huzura kavuşacağız."
    assert "si:000001#0" not in matched

    # Ardışık 2 PC satırı birleşimi + @- koruma + kısa ünlem güvenliği (ふぁ… != ふぁ！！)
    punct = {
        remilya_import.normalize_jp_punct("いや、なんでもない！"): "Yok, önemli bir şey değil.",
        remilya_import.normalize_jp_punct("ふぁ！！"): "Haah!!",
    }
    merged = {
        remilya_import.normalize_jp_punct("祖父と私は神となり永遠の安寧を得るのだ"): "Dedem ve ben tanrı olup sonsuz huzura kavuşacağız.",
    }
    e2 = [
        snr.TextEntry(key="m:000010", index=0, source="赤坂⟦1⟧@-⟦2⟧「いや、…なんでもない」", codes=(), max_length=None, context=""),
        snr.TextEntry(key="m:000011", index=1, source="大石⟦1⟧⟦2⟧「……ふぁ……」", codes=(), max_length=None, context=""),
        snr.TextEntry(key="m:000012", index=2, source="⟦1⟧祖父と私は神となり、永遠の安寧を得るのだ。", codes=(), max_length=None, context=""),
    ]
    m2, c2, _ = remilya_import.match_entries(
        e2,
        {},
        loose_map={},
        punct_map=punct,
        merged_map=merged,
        speaker_map={"赤坂": "Akasaka", "大石": "Ooishi"},
    )
    assert c2 == 2
    assert m2["m:000010"] == "Akasaka⟦1⟧@-⟦2⟧Yok, önemli bir şey değil."
    assert "m:000011" not in m2  # 2 harfli kısa ünlem punct_map'te yanlış eşleşmemeli
    assert m2["m:000012"] == "⟦1⟧Dedem ve ben tanrı olup sonsuz huzura kavuşacağız."
