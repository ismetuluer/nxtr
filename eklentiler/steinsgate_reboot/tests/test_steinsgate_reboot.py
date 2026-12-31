"""STEINS;GATE RE:BOOT eklentisi için sentetik birim ve round-trip testleri.

Gerçek oyun dosyası veya oyundan kopyalanmış veri içermez; tüm test girdileri bellekte üretilir.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import struct
import sys
import types
import zlib
from pathlib import Path
from typing import Any

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

from nxceviri.core.archives import psb
from nxceviri.core.formats.base import SOURCE_LANGUAGE, SOURCE_PATH, FormatError

PLUGIN_DIR = Path(__file__).resolve().parent.parent


def _load_plugin_pkg() -> Any:
    pkg_name = "steinsgate_reboot_testpkg"
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        PLUGIN_DIR / "plugin.py",
        submodule_search_locations=[str(PLUGIN_DIR)],
    )
    assert spec is not None
    assert spec.loader is not None
    # Paket iskeleti
    pkg = types.ModuleType(pkg_name)
    pkg.__path__ = [str(PLUGIN_DIR)]
    sys.modules[pkg_name] = pkg

    for sub in ("arsiv", "metin", "exefs", "font", "resim", "delta", "plugin"):
        sub_path = PLUGIN_DIR / f"{sub}.py"
        if not sub_path.exists():
            continue
        sub_spec = importlib.util.spec_from_file_location(f"{pkg_name}.{sub}", sub_path)
        assert sub_spec is not None
        assert sub_spec.loader is not None
        mod = importlib.util.module_from_spec(sub_spec)
        sys.modules[f"{pkg_name}.{sub}"] = mod
        setattr(pkg, sub, mod)
        sub_spec.loader.exec_module(mod)
    return pkg


# --- Sentetik PSB v3 üretici ---


def _build_name_trie(names: list[str]) -> bytes:
    """Sıralı ASCII ad listesi için PSB çift-dizili (charset/tree/tails) trie üretir."""
    children: dict[int, dict[int, int]] = {0: {}}
    next_id = 1
    end_node: dict[str, int] = {}
    for name in names:
        u = 0
        for b in name.encode("utf-8") + b"\x00":
            if b not in children[u]:
                children[u][b] = next_id
                children[next_id] = {}
                next_id += 1
            u = children[u][b]
        end_node[name] = u

    # BFS ile her iç düğüm için çakışmasız base (charset) bul
    base_arr: list[int] = [0]
    parent_arr: list[int] = [0]
    used: set[int] = {0}
    id_to_pos: dict[int, int] = {0: 0}
    queue = [0]
    while queue:
        u = queue.pop(0)
        upos = id_to_pos[u]
        ch_map = children[u]
        if not ch_map:
            continue
        keys = sorted(ch_map.keys())
        bval = 1
        while any((bval + k) in used for k in keys):
            bval += 1
        while len(base_arr) <= upos:
            base_arr.append(0)
        base_arr[upos] = bval
        for k in keys:
            cpos = bval + k
            used.add(cpos)
            id_to_pos[ch_map[k]] = cpos
            while len(parent_arr) <= cpos:
                parent_arr.append(0)
            parent_arr[cpos] = upos
            while len(base_arr) <= cpos:
                base_arr.append(0)
            queue.append(ch_map[k])

    tails = [id_to_pos[end_node[name]] for name in names]
    return psb.int_array_bytes(base_arr) + psb.int_array_bytes(parent_arr) + psb.int_array_bytes(tails)


def _build_minimal_psb(root_obj: Any) -> bytes:
    """Herhangi bir Python sözlük/liste/dizge/sayı ağacından geçerli PSB v3 baytları üretir."""
    name_set: set[str] = set()
    str_list: list[str] = []
    str_idx: dict[str, int] = {}

    def walk(v: Any) -> None:
        if isinstance(v, dict):
            for k, val in v.items():
                name_set.add(k)
                walk(val)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str) and v not in str_idx:
            str_idx[v] = len(str_list)
            str_list.append(v)

    walk(root_obj)
    names = sorted(name_set)
    names_blob = _build_name_trie(names)

    # Dizge tablosu
    str_offsets: list[int] = []
    str_data = bytearray()
    for s in str_list:
        str_offsets.append(len(str_data))
        str_data.extend(s.encode("utf-8") + b"\x00")
    strings_blob = psb.int_array_bytes(str_offsets)
    strdata_blob = bytes(str_data)

    # Boş kök ile iskelet kurup replace_root ile kökü kodla
    empty_arr = psb.int_array_bytes([])
    root_blob = bytes([0x01])
    off_names = 0x2C
    off_root = off_names + len(names_blob)
    off_strings = off_root + len(root_blob)
    off_strdata = off_strings + len(strings_blob)
    off_coff = off_strdata + len(strdata_blob)
    off_clen = off_coff + len(empty_arr)
    off_cdata = off_clen + len(empty_arr)

    hdr_body = struct.pack(
        "<8I",
        0x2C,
        off_names,
        off_strings,
        off_strdata,
        off_coff,
        off_clen,
        off_cdata,
        off_root,
    )
    adler = zlib.adler32(hdr_body) & 0xFFFFFFFF
    base_psb = (
        b"PSB\0"
        + struct.pack("<HH", 3, 0)
        + hdr_body
        + struct.pack("<I", adler)
        + names_blob
        + root_blob
        + strings_blob
        + strdata_blob
        + empty_arr
        + empty_arr
    )
    return psb.replace_root(base_psb, root_obj)


def _build_synthetic_cff_otf() -> bytes:
    """Test için minimal CFF OpenType fontu (a-z, A-Z, ö, Ö, ç, Ç var; ğ Ğ ı İ ş Ş eksik)."""
    fb = FontBuilder(1000, isTTF=False)
    chars = list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZçÇöÖüÜ")
    glyph_order = [".notdef"] + [f"g_{ord(c):04X}" for c in chars]
    fb.setupGlyphOrder(glyph_order)
    cmap = {ord(c): f"g_{ord(c):04X}" for c in chars}
    fb.setupCharacterMap(cmap)

    charstrings: dict[str, Any] = {}
    metrics: dict[str, tuple[int, int]] = {}
    for gname in glyph_order:
        pen = T2CharStringPen(600, None)
        if gname != ".notdef":
            # Basit kutu + üst nokta ('i' için iki kontur, 'ö' için iki nokta + gövde)
            if gname == f"g_{ord('i'):04X}":
                pen.moveTo((250, 0))
                pen.lineTo((350, 0))
                pen.lineTo((350, 500))
                pen.lineTo((250, 500))
                pen.closePath()
                pen.moveTo((250, 620))
                pen.lineTo((350, 620))
                pen.lineTo((350, 720))
                pen.lineTo((250, 720))
                pen.closePath()
            elif gname == f"g_{ord('ç'):04X}":
                pen.moveTo((100, 0))
                pen.lineTo((500, 0))
                pen.lineTo((500, 500))
                pen.lineTo((100, 500))
                pen.closePath()
                pen.moveTo((260, -150))
                pen.lineTo((340, -150))
                pen.lineTo((340, -20))
                pen.lineTo((260, -20))
                pen.closePath()
            else:
                pen.moveTo((100, 0))
                pen.lineTo((500, 0))
                pen.lineTo((500, 680))
                pen.lineTo((100, 680))
                pen.closePath()
        charstrings[gname] = pen.getCharString()
        metrics[gname] = (600, 100)

    fb.setupCFF(
        psName="SynthTestFont",
        fontInfo={"FullName": "SynthTestFont", "FamilyName": "SynthTestFont"},
        charStringsDict=charstrings,
        privateDict={"defaultWidthX": 600, "nominalWidthX": 0},
    )
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupNameTable({"familyName": "SynthTestFont", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120)
    fb.setupPost()
    buf = io.BytesIO()
    fb.save(buf)
    return buf.getvalue()


# --- 1. mzs + Arşiv testleri ---


def test_mzs_roundtrip_and_archive_rebuild() -> None:
    pkg = _load_plugin_pkg()
    arsiv = pkg.arsiv
    test_key = b"SyntheticKey1"
    payload = b"PSB\0" + b"Merhaba Dunya! " * 40
    enc = arsiv.mzs_encode(payload, "config_info.psb.m", test_key)
    assert enc[:4] == b"mzs\0"
    dec = arsiv.mzs_decode(enc, "config_info.psb.m", test_key)
    assert dec == payload

    # Sentetik arşiv kur ve rebuild test et
    m1_raw = _build_minimal_psb({"a": "hello"})
    m2_raw = _build_minimal_psb({"b": "world"})
    m1_enc = arsiv.mzs_encode(m1_raw, "alpha.psb.m", test_key)
    m2_enc = arsiv.mzs_encode(m2_raw, "beta.psb.m", test_key)
    body = m1_enc + m2_enc
    idx_psb = _build_minimal_psb(
        {
            "id": "archive",
            "version": 1.0,
            "expire_suffix_list": [".psb.m"],
            "file_info": {
                "alpha": [0, len(m1_enc)],
                "beta": [len(m1_enc), len(m2_enc)],
            },
        }
    )
    idx_enc = arsiv.mzs_encode(idx_psb, "config_info.psb.m", test_key)

    new_m1 = _build_minimal_psb({"a": "merhaba"})
    new_idx, new_body = arsiv.rebuild_archive(
        "config_info.psb.m",
        idx_enc,
        body,
        {"alpha": new_m1},
        key=test_key,
    )
    # alpha değişmiş, beta bayt bayt aynı kalmış olmalı
    dec_idx = psb.Psb(arsiv.mzs_decode(new_idx, "config_info.psb.m", test_key)).root()
    assert isinstance(dec_idx, dict)
    fi = dec_idx["file_info"]
    assert isinstance(fi, dict)
    o1, s1 = fi["alpha"]
    o2, s2 = fi["beta"]
    assert arsiv.mzs_decode(new_body[o1 : o1 + s1], "alpha.psb.m", test_key) == new_m1
    assert new_body[o2 : o2 + s2] == m2_enc


# --- 2. Metin (scenario + config) round-trip, değişiklik, kontrol kodu testleri ---


def test_scenario_roundtrip_tips_codes_and_error() -> None:
    pkg = _load_plugin_pkg()
    plugin = pkg.plugin.SteinsGateRebootPlugin()

    scn = _build_minimal_psb(
        {
            "name": "test.ks",
            "languages": ["en", "tc", "sc"],
            "scenes": [
                {
                    "label": "*start",
                    "texts": [
                        [
                            "倫太郎",
                            [
                                [None, "日本語テスト", 6],
                                ["倫太郎", 'Hello <tips,12,super hacka>!\nLine 2 %p', 37],
                                ["倫太郎", "繁體中文", 4],
                                ["倫太郎", "简体中文", 4],
                            ],
                        ],
                        [
                            "紅莉栖",
                            [
                                [None, "二行目", 3],
                                ["紅莉栖", "Second line.", 12],
                                ["紅莉栖", "第二行", 3],
                                ["紅莉栖", "第二行", 3],
                            ],
                        ],
                    ],
                }
            ],
        }
    )

    assert plugin.detect("scenario_info.psb.m>resg01_01.ks", scn[:64])
    entries = plugin.extract(scn, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "scenario_info.psb.m>resg01_01.ks"})
    assert len(entries) == 2
    assert "super hacka" in entries[0].source
    assert len(entries[0].codes) >= 3  # <tips,12, + > + %p (veya \n)

    # Değişikliksiz round-trip bayt bayt aynı olmalı
    same = plugin.inject(scn, {e.key: e.source for e in entries})
    assert same == scn

    # Türkçe karakterlerle değişiklik
    tr0 = entries[0].source.replace("Hello", "Merhaba").replace("super hacka", "süper çığış")
    tr1 = "İkinci satır: ğĞıİşŞçÇöÖüÜ"
    patched = plugin.inject(scn, {entries[0].key: tr0, entries[1].key: tr1})
    assert patched != scn
    re_entries = plugin.extract(patched, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "scenario_info.psb.m>resg01_01.ks"})
    assert re_entries[0].source == tr0
    assert re_entries[1].source == tr1

    # Konuşmacı adı ("倫太郎") bozulmamış olmalı
    root_after = psb.Psb(patched).root()
    assert isinstance(root_after, dict)
    assert root_after["scenes"][0]["texts"][0][1][1][0] == "倫太郎"

    # Kontrol kodu silinince FormatError
    with pytest.raises(FormatError):
        plugin.inject(scn, {entries[0].key: "Kodsuz metin"})


def test_config_tables_roundtrip() -> None:
    pkg = _load_plugin_pkg()
    plugin = pkg.plugin.SteinsGateRebootPlugin()

    # config/text
    text_psb = _build_minimal_psb(
        {
            "DIALOG_SAVE": ["セーブ", "%CSave ${dialog} (${needspace}KB)?", "儲存", "保存"],
            "GAME_TITLE": "STEINS;GATE RE:BOOT",
        }
    )
    entries = plugin.extract(text_psb, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "config_info.psb.m>text"})
    assert plugin.detect("text", text_psb[:64])
    assert plugin.detect("maildata", text_psb[:64])
    assert not plugin.detect("backup", text_psb[:64])
    assert len(entries) == 1
    assert plugin.inject(text_psb, {entries[0].key: entries[0].source}) == text_psb
    tr = entries[0].source.replace("Save", "Kaydet")
    patched = plugin.inject(text_psb, {entries[0].key: tr})
    assert plugin.extract(patched, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "config_info.psb.m>text"})[0].source == tr

    # config/flowdata
    flow_psb = _build_minimal_psb(
        {
            "lang": [{"id": "n0101", "labels": ["Intro", "開場", "开场"], "descs": ["", "", ""]}],
            "node": [],
            "path": [],
            "timeline": [],
            "worldline": [],
        }
    )
    fe = plugin.extract(flow_psb, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "config_info.psb.m>flowdata"})
    assert len(fe) == 1
    assert fe[0].source == "Intro"
    assert plugin.inject(flow_psb, {fe[0].key: "Intro"}) == flow_psb
    fp = plugin.inject(flow_psb, {fe[0].key: "Giriş"})
    assert plugin.extract(fp, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "config_info.psb.m>flowdata"})[0].source == "Giriş"

    # config/tips
    tips_psb = _build_minimal_psb(
        {
            "language": [
                {"tips_list": [{"ctgr": "科学", "name": "テスト", "note": "説明", "ruby": ""}]},
                {"tips_list": [{"ctgr": "Science", "name": "Time", "note": "A concept.", "ruby": "Time (alt)"}]},
            ]
        }
    )
    te = plugin.extract(tips_psb, {SOURCE_LANGUAGE: "en", SOURCE_PATH: "config_info.psb.m>tips"})
    assert len(te) == 4
    assert plugin.inject(tips_psb, {e.key: e.source for e in te}) == tips_psb


# --- 3. ExeFS IPS32 testleri ---


def test_exefs_ips32_patch() -> None:
    pkg = _load_plugin_pkg()
    exefs = pkg.exefs
    # Sentetik NSO kodu (build_id + 2 hedef dizgi)
    fake_code = bytearray(0x400)
    fake_code[0x100:0x110] = b"Save Complated.\x00"
    fake_code[0x200:0x212] = b"Cancel this menu?\x00"
    blob = exefs.build_virtual_blob(bytes(fake_code))
    entries = exefs.extract_exefs(blob)
    assert len(entries) >= 2
    _new_blob, changed = exefs.inject_exefs(blob, {entries[0].key: "Kaydedildi."})
    assert changed
    patches = exefs.build_ips32_patches(bytes(fake_code), changed, build_id="AABBCCDD")
    assert "AABBCCDD" in patches
    ips = patches["AABBCCDD"]
    assert ips[:5] == b"IPS32"
    assert ips[-4:] == b"EEOF"

    # Çok uzun çeviri reddedilmeli
    with pytest.raises(FormatError):
        exefs.inject_exefs(blob, {entries[0].key: "Bu ceviri orijinal alandan cok ama cok uzun!"})


# --- 4. Font yaması testleri ---


def test_cff_font_patch_adds_turkish_glyphs() -> None:
    pkg = _load_plugin_pkg()
    font_mod = pkg.font
    orig = _build_synthetic_cff_otf()
    patched, added = font_mod.patch_otf_font(orig, target_chars="ğĞıİşŞ")
    assert set(added) == set("ğĞıİşŞ")
    tt = TTFont(io.BytesIO(patched))
    cmap = tt.getBestCmap() or {}
    for ch in "çğıİöşüÇĞÖŞÜ":
        assert ord(ch) in cmap, f"Eksik karakter: {ch}"


# --- 5. Delta AADL v1 testleri ---


def test_aadl_delta_roundtrip() -> None:
    pkg = _load_plugin_pkg()
    delta = pkg.delta
    orig = bytes(range(256)) * 200
    new = bytearray(orig)
    new[4096:4200] = b"TURKCE_YAMA_" * 8 + b"ABCD1234"
    new_bytes = bytes(new)
    plan = [(0, 4096, 0), (4096, 104, -1), (4200, len(orig) - 4200, 4200)]
    delta_bytes, _ = delta.build_archive_delta(orig, new_bytes, plan)
    rebuilt = delta.apply_aadl_delta(orig, delta_bytes)
    assert hashlib.sha256(rebuilt).hexdigest() == hashlib.sha256(new_bytes).hexdigest()
