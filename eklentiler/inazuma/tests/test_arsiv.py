"""inazuma CPK arşivi ve cpk_list.cfg.bin yeniden kurma testleri."""

from __future__ import annotations

import struct
from collections.abc import Collection

import pytest
from conftest import load_plugin_module
from iebuild import build_cpk, build_cpk_list, build_t2b_text

from nxceviri.core.archives.cpk import CpkFile, decompress_layla
from nxceviri.core.formats.base import FormatError

MOD = load_plugin_module()
PLUGIN = MOD.PLUGIN
from eklenti_inazuma import arsiv, cpk_list, layla  # noqa: E402

TEXT_CPK = "data/packs/ef8937b0b455c4978123aab7acccdf13.cpk"
CPK_LIST = "data/cpk_list.cfg.bin"


class _MemSource:
    def __init__(self, data: bytes) -> None:
        self._data = data

    @property
    def size(self) -> int:
        return len(self._data)

    def read(self, offset: int, size: int) -> bytes:
        return self._data[offset : offset + size]

    def read_all(self) -> bytes:
        return self._data


class _MemGame:
    def __init__(self, files: dict[str, bytes]) -> None:
        self._files = files

    @property
    def files(self) -> Collection[str]:
        return self._files.keys()

    def open(self, path: str) -> _MemSource:
        return _MemSource(self._files[path])


def _make_game() -> tuple[_MemGame, bytes, bytes]:
    shared_cfg = build_t2b_text([(0x10, 0, "Shared")])
    en_only = build_t2b_text([(0x20, 0, "Hello World")])
    members = {
        "data/common/text/de/shared.cfg.bin": shared_cfg,
        "data/common/text/en/shared.cfg.bin": shared_cfg,  # de ile aynı bayt -> CPK'da aynı ofset!
        "data/common/text/en/menu_text.cfg.bin": en_only,
        "data/common/text/common/system_text_map.cfg.bin": b"MAP_DATA_1234567",
    }
    raw_cpk = build_cpk(members, dedup=True, with_itoc=True, align=16)
    items = [
        (
            m.rpartition("/")[0] + "/",
            m.rpartition("/")[2],
            "data/packs/",
            "ef8937b0b455c4978123aab7acccdf13.cpk",
            len(d),
        )
        for m, d in members.items()
    ]
    raw_list = build_cpk_list(items)
    return _MemGame({TEXT_CPK: raw_cpk, CPK_LIST: raw_list}), raw_cpk, raw_list


def test_archive_format_detect_and_members() -> None:
    fmts = PLUGIN.archive_formats()
    assert len(fmts) == 1
    fmt = fmts[0]
    game, raw_cpk, _ = _make_game()

    assert fmt.detect(TEXT_CPK, raw_cpk[:64]) is True
    assert fmt.detect("data/packs/other.cpk", raw_cpk[:64]) is False
    assert fmt.detect(TEXT_CPK, b"NOT_CPK") is False

    arc = fmt.open(game, TEXT_CPK)
    members = arc.members()
    # Yalnızca EN .cfg.bin üyeleri listelenir
    assert sorted(members) == [
        "data/common/text/en/menu_text.cfg.bin",
        "data/common/text/en/shared.cfg.bin",
    ]
    # Diğer dillerdeki üyeler de read ile okunabilir
    assert arc.read("data/common/text/de/shared.cfg.bin") == arc.read("data/common/text/en/shared.cfg.bin")


def test_archive_rebuild_zero_changes_is_byte_identical() -> None:
    game, raw_cpk, _ = _make_game()
    cf = CpkFile(game.open(TEXT_CPK), TEXT_CPK)
    assert arsiv.rebuild_cpk_preserving_dedup(cf, {}) == raw_cpk


def test_archive_rebuild_updates_cpk_and_cpk_list_and_keeps_shared_sibling() -> None:
    fmt = PLUGIN.archive_formats()[0]
    game, _raw_cpk, raw_list = _make_game()

    orig_shared = fmt.open(game, TEXT_CPK).read("data/common/text/en/shared.cfg.bin")
    new_en_shared = PLUGIN.inject(orig_shared, {"T:00000010:0": "Paylaşılan Türkçe Metin (daha uzun!)"})
    assert len(new_en_shared) != len(orig_shared)

    built = fmt.rebuild({TEXT_CPK: {"data/common/text/en/shared.cfg.bin": new_en_shared}}, game)
    assert set(built) == {TEXT_CPK, CPK_LIST}

    # Yeniden açıp doğrula
    overlay = _MemGame({**game._files, **built})
    arc2 = fmt.open(overlay, TEXT_CPK)
    assert arc2.read("data/common/text/en/shared.cfg.bin") == new_en_shared
    # Eskiden aynı ofseti paylaşan DE kopyası orijinal kalmalı!
    assert arc2.read("data/common/text/de/shared.cfg.bin") == orig_shared
    assert arc2.read("data/common/text/common/system_text_map.cfg.bin") == b"MAP_DATA_1234567"

    # cpk_list.cfg.bin uzunluğu aynı, yalnızca değişen 4 bayt güncellenmiş olmalı
    new_list = built[CPK_LIST]
    assert len(new_list) == len(raw_list)
    offs = cpk_list.parse_size_offsets(new_list)
    assert struct.unpack_from("<I", new_list, offs["data/common/text/en/shared.cfg.bin"])[0] == len(new_en_shared)
    assert struct.unpack_from("<I", new_list, offs["data/common/text/de/shared.cfg.bin"])[0] == len(orig_shared)


def test_cpk_list_rejects_unknown_member() -> None:
    _, _, raw_list = _make_game()
    with pytest.raises(FormatError):
        cpk_list.patch_sizes(raw_list, {"data/common/text/en/yok.cfg.bin": 123})


def test_cpk_list_patch_entries_redirects_pack_name_and_updates_sizes() -> None:
    _, _, raw_list = _make_game()
    patched = cpk_list.patch_entries(
        raw_list,
        sizes={"data/common/text/en/menu_text.cfg.bin": 999},
        redirects={"data/common/text/en/shared.cfg.bin": ("tr_grafik.cpk", 4321)},
    )
    assert b"\x01t2b\xfe" in patched[-32:]
    packs = cpk_list.parse_pack_map(patched)
    assert packs["data/common/text/en/shared.cfg.bin"] == "data/packs/tr_grafik.cpk"
    assert packs["data/common/text/en/menu_text.cfg.bin"] == TEXT_CPK
    offs = cpk_list.parse_size_offsets(patched)
    assert struct.unpack_from("<I", patched, offs["data/common/text/en/menu_text.cfg.bin"])[0] == 999
    assert struct.unpack_from("<I", patched, offs["data/common/text/en/shared.cfg.bin"])[0] == 4321


def test_build_simple_cpk_round_trip() -> None:
    members = {
        "data/nx/menu/b/icon.g4tx": b"G4TX_B_" + b"\xab" * 100,
        "data/nx/menu/a/logo.g4tx": b"G4TX_A_" + b"\xcd" * 33,
    }
    raw = arsiv.build_simple_cpk(members)
    cf = CpkFile(_MemSource(raw), "tr_grafik.cpk")
    assert set(cf.entries) == set(members)
    for k, v in members.items():
        assert cf.read(k) == v
    assert cf.header.get(0, "CpkMode") == 2
    assert cf.header.get(0, "Sorted") == 1
    assert cf.header.get(0, "Files") == 2
    itoc_off = cf.header.get(0, "ItocOffset")
    etoc_off = cf.header.get(0, "EtocOffset")
    assert isinstance(itoc_off, int)
    assert itoc_off > 0
    assert isinstance(etoc_off, int)
    assert etoc_off > 0


def test_compress_layla_round_trip() -> None:
    samples = [
        b"Kisa veri",
        bytes(range(256)) + b"\x00" * 512 + b"ABCD" * 200,
        b"P" * 0x100 + (b"G4TX_BLOCK_12345" * 120) + bytes((i * 19) & 0xFF for i in range(400)),
        b"\xaa" * 0x100 + b"\x01\x02\x03" * 500,  # distance=3 overlapping RLE
    ]
    for idx, sample in enumerate(samples):
        comp = layla.compress_layla(sample)
        if idx == 0:
            assert comp == sample
        else:
            assert comp.startswith(b"CRILAYLA")
            assert len(comp) < len(sample)
            assert decompress_layla(comp) == sample


def test_rebuild_cpk_with_compression_round_trip() -> None:
    game, _raw_cpk, _ = _make_game()
    cf = CpkFile(game.open(TEXT_CPK), TEXT_CPK)
    big_member = b"G4TX" + b"\x00" * 0x100 + (b"LEVEL5_TEX_DATA_" * 200)
    rebuilt = arsiv.rebuild_cpk_preserving_dedup(
        cf,
        {"data/common/text/en/menu_text.cfg.bin": big_member},
        compress=True,
    )
    cf2 = CpkFile(_MemSource(rebuilt), TEXT_CPK)
    ent = cf2.entries["data/common/text/en/menu_text.cfg.bin"]
    assert ent.size < ent.extract_size
    assert ent.extract_size == len(big_member)
    assert cf2.read("data/common/text/en/menu_text.cfg.bin") == big_member
