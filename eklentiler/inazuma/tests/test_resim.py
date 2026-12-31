"""inazuma G4TX + NXTCH000 (Tegra X1 Block-Linear BC7/BC3) grafik birim testleri."""

from __future__ import annotations

import struct
from pathlib import Path

from conftest import load_plugin_module
from iebuild import build_cpk, build_cpk_list
from PIL import Image

from nxceviri.core.archives.cpk import CpkFile

load_plugin_module()
from eklenti_inazuma import arsiv, resim  # noqa: E402


def _build_synthetic_g4tx(images: list[tuple[Image.Image, int]]) -> bytes:
    """Sentetik `G4TX` + `NXTCH000` (256 bayt başlık + Tegra X1 Block-Linear veri) kurucusu.

    ``images``: ``[(RGBA Image, fmt_code (0x4D=BC7 | 0x44=BC3)), ...]``.
    """
    out = bytearray(b"G4TX" + b"\x00" * 0x5C)
    for img, fmt_code in images:
        w, h = img.size
        if fmt_code == 0x25:
            bw, bh, bpp = w, h, 4
            lin = resim._encode_level(img, "RGBA8")
        else:
            bw, bh, bpp = (w + 3) // 4, (h + 3) // 4, 16
            codec = "BC7" if fmt_code == 0x4D else "BC3"
            lin = resim._encode_level(img, codec)
        log2_bh = 0
        gobs_x = (bw * bpp + 63) // 64
        block_rows = (1 << log2_bh) * 8
        blocks_y = (bh + block_rows - 1) // block_rows
        tex_sz = blocks_y * gobs_x * (512 * (1 << log2_bh))
        swizzled = resim.swizzle_block_linear(lin, bw, bh, bpp, log2_bh, total_size=tex_sz)

        hdr = bytearray(0x100)
        hdr[0:8] = b"NXTCH000"
        struct.pack_into("<QIIIIIIII", hdr, 8, tex_sz, 0x200, w, h, 1, 1, fmt_code, 1, tex_sz)
        struct.pack_into("<I", hdr, 0x74, log2_bh)
        out.extend(hdr)
        out.extend(swizzled)
    return bytes(out)


def test_swizzle_deswizzle_round_trip() -> None:
    bw, bh, log2_bh = 11, 9, 1
    orig = bytes((i * 37) & 0xFF for i in range(bw * bh * 16))
    gobs_x = (bw * 16 + 63) // 64
    block_rows = (1 << log2_bh) * 8
    blocks_y = (bh + block_rows - 1) // block_rows
    total = blocks_y * gobs_x * (512 * (1 << log2_bh))
    swizzled = resim.swizzle_block_linear(orig, bw, bh, 16, log2_bh, total_size=total)
    assert resim.deswizzle_block_linear(swizzled, bw, bh, 16, log2_bh) == orig


def test_parse_decode_and_patch_bc7_and_bc3() -> None:
    img_bc7 = Image.new("RGBA", (32, 16), (20, 120, 220, 255))
    img_bc3 = Image.new("RGBA", (16, 16), (220, 40, 40, 200))
    raw = _build_synthetic_g4tx([(img_bc7, 0x4D), (img_bc3, 0x44)])

    slots = resim.parse_g4tx(raw)
    assert len(slots) == 2
    assert (slots[0].codec, slots[0].width, slots[0].height) == ("BC7", 32, 16)
    assert (slots[1].codec, slots[1].width, slots[1].height) == ("BC3", 16, 16)

    dec0 = resim.decode_slot(raw, slots[0])
    dec1 = resim.decode_slot(raw, slots[1])
    assert dec0.size == (32, 16)
    assert dec1.size == (16, 16)

    # Değişiklik yoksa bayt bayt aynı kalmalı
    same, changed = resim.patch_g4tx(raw, {0: dec0, 1: dec1})
    assert changed is False
    assert same == raw

    # Alt doku 0 değiştirildiğinde dosya boyutu aynı kalır, alt doku 1 bayt bayt korunur
    new_img0 = Image.new("RGBA", (32, 16), (240, 220, 10, 255))
    patched, changed2 = resim.patch_g4tx(raw, {0: new_img0})
    assert changed2 is True
    assert len(patched) == len(raw)
    assert (
        patched[slots[1].data_offset : slots[1].data_offset + slots[1].data_size]
        == (raw[slots[1].data_offset : slots[1].data_offset + slots[1].data_size])
    )
    dec0_new = resim.decode_slot(patched, slots[0])
    r, g, b, a = dec0_new.getpixel((8, 8))
    assert r > 220
    assert g > 200
    assert b < 30
    assert a == 255


def test_parse_decode_and_patch_rgba8_0x25() -> None:
    img = Image.new("RGBA", (32, 32), (10, 80, 200, 255))
    raw = _build_synthetic_g4tx([(img, 0x25)])
    slots = resim.parse_g4tx(raw)
    assert slots[0].codec == "RGBA8"
    assert resim.decode_slot(raw, slots[0]).tobytes() == img.tobytes()

    new_img = Image.new("RGBA", (32, 32), (240, 50, 20, 180))
    patched, changed = resim.patch_g4tx(raw, {0: new_img})
    assert changed is True
    assert resim.decode_slot(patched, slots[0]).tobytes() == new_img.tobytes()


def test_apply_rebuilds_only_touched_original_cpk(tmp_path: Path) -> None:
    vpath = "data/nx/menu/00_soccer/soccer00/en/btn.g4tx"
    pack = "data/packs/11111111111111111111111111111111.cpk"
    orig_g4tx = _build_synthetic_g4tx([(Image.new("RGBA", (16, 16), (10, 20, 200, 255)), 0x4D)])
    raw_cpk = build_cpk({vpath: orig_g4tx})
    raw_list = build_cpk_list(
        [
            (
                "data/nx/menu/00_soccer/soccer00/en/",
                "btn.g4tx",
                "data/packs/",
                "11111111111111111111111111111111.cpk",
                len(orig_g4tx),
            ),
        ]
    )
    game_files = {"data/cpk_list.cfg.bin": raw_list, pack: raw_cpk}

    tr_png = tmp_path / "grafik_temizleme" / "turkce" / "menu/00_soccer/soccer00/en/btn.png"
    tr_png.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (16, 16), (20, 220, 40, 255)).save(tr_png)

    derived = resim.apply(lambda p: game_files[p], game_files.keys(), tmp_path)
    assert set(derived.files) == {pack}
    assert not derived.warnings
    assert len(derived.notes) == 1

    # Orijinal MD5 paket adı korunmalı ve cpk_list yönlendirmesi oluşturulmamalı
    cf = CpkFile(resim._BytesStorage(derived.files[pack]), pack)  # type: ignore[arg-type]
    assert list(cf.entries) == [vpath]
    assert arsiv.consume_pack_redirects() == {}


def test_collect_turkish_pngs_supports_any_ok_dir_and_skips_underscore(tmp_path: Path) -> None:
    tr = tmp_path / "turkce"
    root_btn = tr / "menu/00_soccer/soccer08/soccer08_08/en/soccer08_08__03.png"
    ok_btn = tr / "menu/00_soccer/soccer08/soccer08_08/en/ok/soccer08_08__03.png"
    scratch = tr / "_telop_waza_work/qa/debug.png"
    for p in (root_btn, ok_btn, scratch):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"png")

    got = resim._collect_turkish_pngs(tr)
    assert got == {"data/nx/menu/00_soccer/soccer08/soccer08_08/en/soccer08_08.g4tx": {3: ok_btn}}
