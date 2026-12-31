"""KINGDOM HEARTS - HD 1.5+2.5 ReMIX - çoklu-TitleID (6 program) akışlı Switch dışa aktarıcısı.

Tek NSP içindeki 6 PROGRAM NCA'nın (`010090C022978000`–`010090C022978005`) tamamı için Switch uyumlu
LayeredFS mod klasörü (`atmosphere/contents/<TitleID>/romfs/` + `atmosphere/exefs_patches/...`) üretir.

Güvenlik ve bellek ilkeleri:
- Orijinal NSP, `.nxproj` ve PC yama dosyaları yalnızca okunur; asla değiştirilmez.
- Büyük `.pkg` dosyaları belleğe yüklenmeden 16 MB'lık parçalarla hedefe akıtılır, yalnızca değişen
  kayıtlar sona (16 bayt hizalı) eklenir ve `.hed` güncellenir.
- Switch'e özgü satırlar (Program 0'da 25 satır, BBS'te 4 Switch 2 kayıt uyarısı, KH2'de 4 düğme kılavuzu)
  ve Switch'e özgü remastered dokular (`-17ec0.dds`, `-caf28.dds`) kimlik bazlı birleştirmeyle korunur.
- Yazılan her `.hed`/`.pkg` dosyası diskten yeniden açılıp tüm değişen kayıtların sağlamlığı doğrulanır.
"""

from __future__ import annotations

import shutil
import sqlite3
import struct
import time
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nxceviri.core.formats import derived
from nxceviri.core.formats.base import FormatError

from . import arsiv, ctd, exefs, font, grafik_tara, kh2_msg, pc_aktar, resim

STREAM_CHUNK_SIZE = 16 * 1024 * 1024  # 16 MB
KHDL_MAGIC = b"KHDL"
KHDL_VERSION = 1
KHDL_HEADER_SIZE = 32
SUBSDK9_PATH = Path(__file__).resolve().parent / "subsdk9" / "subsdk9"

# Program 0..5 TitleID ve arşiv haritası
PROGRAM_SPECS: tuple[tuple[int, str, str, tuple[str, ...]], ...] = (
    (0, "010090C022978000", "Launcher / SettingMenu / Days / Re:coded", ("Mare", "SettingMenu")),
    (1, "010090C022978001", "KH1 Final Mix", ("kh1_first", "kh1_second", "kh1_third", "kh1_fourth")),
    (2, "010090C022978002", "KH Re:Chain of Memories", ("Recom",)),
    (3, "010090C022978003", "KH2 Final Mix", ("kh2_first", "kh2_fifth")),
    (4, "010090C022978004", "KH Birth by Sleep Final Mix", ("bbs_first", "bbs_third", "bbs_fourth")),
    (5, "010090C022978005", "Theater", ("Theater",)),
)

# BBS bbs_first Switch'e özgü 4 Switch 2 kayıt mesajının Türkçe çevirisi (ASCII/BBS güvenli)
BBS_SWITCH_ONLY_TR: dict[int, bytes] = {
    0x00280000: b"Yukleniyor...\nLutfen Nintendo Switch\x81\xa5 2\nkonsolunuzu kapatmayin.",
    0x00280001: b"Siliniyor...\nLutfen Nintendo Switch\x81\xa5 2\nkonsolunuzu kapatmayin.",
    0x00280002: b"Kayit verisi kontrol ediliyor...\nLutfen Nintendo Switch\x81\xa5 2\nkonsolunuzu kapatmayin.",
    0x00280003: b"Kaydediliyor...\nLutfen Nintendo Switch\x81\xa5 2\nkonsolunuzu kapatmayin.",
}


@dataclass
class ArchiveExportReport:
    program_idx: int
    title_id: str
    archive: str
    modified_records: int
    verified_records: int
    pkg_size_bytes: int
    elapsed_sec: float


def merge_ctd_v1_raw(sw_data: bytes, pc_data: bytes) -> bytes:
    """Switch `@CTD` v1 dosyasındaki her `msg_id` için PC'deki ham Türkçe baytları birleştirir.

    Switch'te olup PC'de olmayan `msg_id`ler (ör. Switch 2 uyarıları) korunur.
    """
    sw_doc = ctd.parse_ctd_v1(sw_data)
    pc_doc = ctd.parse_ctd_v1(pc_data)
    pc_by_id: dict[int, bytes] = {}
    for e in pc_doc.entries:
        pc_by_id.setdefault(e.msg_id, e.raw_bytes)

    new_blobs: list[bytes] = []
    changed = False
    for e in sw_doc.entries:
        if e.msg_id in pc_by_id:
            nb = pc_by_id[e.msg_id]
        elif e.msg_id in BBS_SWITCH_ONLY_TR:
            nb = BBS_SWITCH_ONLY_TR[e.msg_id]
        else:
            nb = e.raw_bytes
        if nb != e.raw_bytes:
            changed = True
        new_blobs.append(nb)

    if not changed:
        return sw_data

    pool = bytearray()
    msg_table = bytearray(sw_doc.n_msg * 12)
    for idx, (e, blob) in enumerate(zip(sw_doc.entries, new_blobs, strict=True)):
        soff = sw_doc.o_str + len(pool)
        pool.extend(blob + b"\x00")
        struct.pack_into("<III", msg_table, idx * 12, e.msg_id, soff, e.flags)
    total = sw_doc.o_str + len(pool)
    if total % 16 != 0:
        pool.extend(b"\x00" * (16 - (total % 16)))
    return sw_doc.header_raw + bytes(msg_table) + sw_doc.mid_pad + sw_doc.layouts + bytes(pool)


def merge_kh2_bar_raw(sw_data: bytes, pc_data: bytes) -> bytes:
    """Switch KH2 `BAR\\x01` içindeki `type=2` (`MSG`) bölümlerini PC'deki ham Türkçe baytlarla birleştirir.

    Switch'e özgü `msg_id`ler (ör. `sys:0000562E..5631`) ve `IMGD` gibi diğer BAR bölümleri korunur.
    """
    sw_hdr, sw_entries = kh2_msg.parse_bar(sw_data)
    _pc_hdr, pc_entries = kh2_msg.parse_bar(pc_data)
    pc_msgs: dict[bytes, bytes] = {e.name: e.data for e in pc_entries if e.entry_type == kh2_msg.BAR_TYPE_MSG}

    changed = False
    out_entries: list[kh2_msg.BarEntry] = []
    for e in sw_entries:
        if e.entry_type != kh2_msg.BAR_TYPE_MSG or e.name not in pc_msgs:
            out_entries.append(e)
            continue
        merged = _merge_kh2_msg_section_raw(e.data, pc_msgs[e.name])
        if merged != e.data:
            changed = True
        out_entries.append(kh2_msg.BarEntry(e.entry_type, e.name, e.offset, len(merged), merged))
    return kh2_msg.build_bar(sw_hdr, out_entries) if changed else sw_data


def _parse_kh2_msg_raw_map(sub: bytes) -> tuple[int, list[tuple[int, bytes]]]:
    ver, cnt = struct.unpack_from("<II", sub, 0)
    rows: list[tuple[int, bytes]] = []
    for i in range(cnt):
        mid, moff = struct.unpack_from("<II", sub, 8 + i * 8)
        p = moff
        while p < len(sub) and sub[p] != 0:
            p += 1 + kh2_msg._KH2_CTRL_ARGS.get(sub[p], 0)
        rows.append((mid, sub[moff:p]))
    return ver, rows


def _merge_kh2_msg_section_raw(sw_sub: bytes, pc_sub: bytes) -> bytes:
    ver, sw_rows = _parse_kh2_msg_raw_map(sw_sub)
    _pc_ver, pc_rows = _parse_kh2_msg_raw_map(pc_sub)
    pc_by_id: dict[int, bytes] = {}
    for mid, raw in pc_rows:
        pc_by_id.setdefault(mid, raw)

    changed = False
    merged_rows: list[tuple[int, bytes]] = []
    for mid, raw in sw_rows:
        nb = pc_by_id.get(mid, raw)
        if nb != raw:
            changed = True
        merged_rows.append((mid, nb))
    if not changed:
        return sw_sub

    hdr_sz = 8 + len(merged_rows) * 8
    tbl = bytearray(struct.pack("<II", ver, len(merged_rows)))
    pool = bytearray()
    for mid, blob in merged_rows:
        tbl.extend(struct.pack("<II", mid, hdr_sz + len(pool)))
        pool.extend(blob + b"\x00")
    return bytes(tbl) + bytes(pool)


def _normalize_dds_for_switch(data: bytes) -> bytes:
    """PC tek-mipmapsiz sıkıştırılmamış DDS başlığını Switch'in özgün `0x1007` biçimine uyarlar."""
    if len(data) < 128 or data[:4] != b"DDS ":
        return data
    flags, _h, _w, _pitch, _depth, mip_cnt = struct.unpack_from("<6I", data, 8)
    pf_flags, fourcc = struct.unpack_from("<2I", data, 80)
    if fourcc == 0 and pf_flags == 0x41 and mip_cnt <= 1 and flags != 0x1007:
        buf = bytearray(data)
        struct.pack_into("<I", buf, 8, 0x1007)
        struct.pack_into("<II", buf, 24, 0, 0)
        return bytes(buf)
    return data


def _extract_uk_us_remastered(pc_raw_record: bytes) -> dict[str, bytes]:
    """PC PKG kaydından yalnızca İngilizce (`UK_`, `US_`) remastered alt dosyalarını çıkarır."""
    assets = arsiv.unpack_remastered_assets(pc_raw_record)
    out: dict[str, bytes] = {}
    for name, _orig_off, data in assets:
        if name.startswith(("UK_", "US_")):
            if name.lower().endswith(".dds"):
                data = _normalize_dds_for_switch(data)
            out[name] = data
    return out


def merge_recom_ctd_raw(sw_ctd: bytes, pc_ctd: bytes) -> bytes:
    """Re:CoM `@CTD` dosyasını Switch'e özgü ek girdileri (Switch 2 / kontrolcü) koruyarak PC çevirisiyle birleştirir."""
    if len(sw_ctd) < 16 or len(pc_ctd) < 16 or sw_ctd[:4] != b"@CTD" or pc_ctd[:4] != b"@CTD":
        return pc_ctd
    s_grp, s_msg, s_tbl, s_txt = struct.unpack_from("<HHII", sw_ctd, 4)
    p_grp, p_msg, p_tbl, p_txt = struct.unpack_from("<HHII", pc_ctd, 4)
    if (s_grp, s_msg) == (p_grp, p_msg):
        return pc_ctd

    def _read_msgs(buf: bytes, cnt: int, tbl: int, txt: int) -> list[bytes]:
        res: list[bytes] = []
        for i in range(cnt):
            off, = struct.unpack_from("<I", buf, tbl + i * 4)
            end = buf.find(b"\x00", txt + off)
            res.append(buf[txt + off : end] if end >= 0 else b"")
        return res

    sw_msgs = _read_msgs(sw_ctd, s_msg, s_tbl, s_txt)
    pc_msgs = _read_msgs(pc_ctd, p_msg, p_tbl, p_txt)

    if (s_grp, s_msg) == (3, 10) and (p_grp, p_msg) == (3, 9):
        # UK_CT0002.ctdl: Switch [5] ek kontrolcü uyarısı, [6..9] = PC [5..8]
        mapping = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 6: 5, 7: 6, 8: 7, 9: 8}
    elif (s_grp, s_msg) == (7, 39) and (p_grp, p_msg) == (7, 35):
        # UK_CT0012.ctdl: Switch [8], [21], [25], [38] ek Nintendo Switch 2 mesajları
        mapping = {
            **{i: i for i in range(0, 8)},
            **{i: i - 1 for i in range(9, 21)},
            **{i: i - 2 for i in range(22, 25)},
            **{i: i - 3 for i in range(26, 38)},
        }
    else:
        return sw_ctd

    merged = [pc_msgs[mapping[i]] if i in mapping else sw_msgs[i] for i in range(s_msg)]
    new_tbl = bytearray()
    pool = bytearray()
    for msg in merged:
        new_tbl.extend(struct.pack("<I", len(pool)))
        pool.extend(msg + b"\x00")
        while len(pool) % 4 != 0:
            pool.append(0)
    header_and_groups = bytearray(sw_ctd[:s_tbl])
    tbl_padded = bytes(new_tbl) + b"\x00" * (s_txt - s_tbl - len(new_tbl))
    out = bytes(header_and_groups) + tbl_padded + bytes(pool)
    if len(out) % 16 != 0:
        out += b"\x00" * (16 - (len(out) % 16))
    return out


def _load_nxproj_translations(nxproj_path: Path) -> dict[str, dict[str, str]]:
    """`.nxproj` dosyasından `{dosya_yolu: {key: translation}}` haritasını okur."""
    by_file: dict[str, dict[str, str]] = {}
    con = sqlite3.connect(nxproj_path)
    try:
        for fpath, key, tr in con.execute(
            "SELECT f.path, e.key, e.translation FROM text_entries e "
            "JOIN text_files f ON e.file_id = f.id "
            "WHERE e.status IN ('approved', 'redacted', 'machine') AND e.translation != ''"
        ):
            by_file.setdefault(fpath, {})[key] = tr
    finally:
        con.close()
    return by_file


def _stream_patch_hed_pkg(
    hed_bytes: bytes,
    pkg_storage: Any,
    patched_by_md5: Mapping[bytes, tuple[bytes, int, int]],
    out_hed_path: Path,
    out_pkg_path: Path,
) -> tuple[int, int]:
    """Orijinal `.pkg` dosyasını 16 MB'lık parçalarla diske akıtır, değişen kayıtları sona ekler ve doğrular."""
    entries = arsiv.parse_hed(hed_bytes)
    out_hed_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_pkg = out_pkg_path.with_suffix(".pkg.yaziliyor")
    tmp_hed = out_hed_path.with_suffix(".hed.yaziliyor")

    try:
        # 1. Orijinal PKG'yi parça parça kopyala
        pkg_size = pkg_storage.size
        with open(tmp_pkg, "wb") as out_f:
            pos = 0
            while pos < pkg_size:
                chunk = pkg_storage.read(pos, min(STREAM_CHUNK_SIZE, pkg_size - pos))
                if not chunk:
                    break
                out_f.write(chunk)
                pos += len(chunk)

            # 2. Değişen kayıtları 16 bayt hizalı olarak sona ekle
            new_entries: list[arsiv.HedEntry] = []
            written_md5s: list[bytes] = []
            cur_off = pos
            for e in entries:
                if e.md5 not in patched_by_md5:
                    new_entries.append(e)
                    continue
                rec_bytes, dlen, olen = patched_by_md5[e.md5]
                if cur_off % 16 != 0:
                    pad = 16 - (cur_off % 16)
                    out_f.write(b"\x00" * pad)
                    cur_off += pad
                out_f.write(rec_bytes)
                new_entries.append(arsiv.HedEntry(md5=e.md5, offset=cur_off, data_length=dlen, original_length=olen))
                cur_off += len(rec_bytes)
                written_md5s.append(e.md5)

        tmp_hed.write_bytes(arsiv.build_hed(new_entries))

        # 3. Yazılan her değişen kaydı diskten yeniden okuyup doğrula
        verified = 0
        new_by_md5 = {e.md5: e for e in new_entries}
        with open(tmp_pkg, "rb") as vf:
            for md5 in written_md5s:
                ent = new_by_md5[md5]
                vf.seek(ent.offset)
                raw = vf.read(ent.data_length)
                if len(raw) != ent.data_length:
                    raise FormatError(f"Doğrulama hatası: {md5.hex()} uzunluğu uyuşmuyor.")
                arsiv.unpack_pkg_record(raw)
                verified += 1

        tmp_pkg.replace(out_pkg_path)
        tmp_hed.replace(out_hed_path)
        return verified, cur_off
    finally:
        tmp_pkg.unlink(missing_ok=True)
        tmp_hed.unlink(missing_ok=True)


def _write_delta_hed_pkg(
    hed_bytes: bytes,
    orig_pkg_size: int,
    patched_by_md5: Mapping[bytes, tuple[bytes, int, int]],
    out_hed_path: Path,
    out_delta_path: Path,
) -> tuple[int, int]:
    """Yalnızca eklenen değişen kayıtları `KHDL` v1 `.delta` dosyasına yazar ve `.hed` tablosunu günceller.

    Orijinal `.pkg` kopyalanmaz; boyut GB'lar yerine yalnızca değişen kayıtlar kadardır.
    Dönüş: `(doğrulanan_kayıt_sayısı, delta_dosya_boyutu)`.
    """
    entries = arsiv.parse_hed(hed_bytes)
    out_hed_path.parent.mkdir(parents=True, exist_ok=True)
    out_delta_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_delta = out_delta_path.with_suffix(".delta.yaziliyor")
    tmp_hed = out_hed_path.with_suffix(".hed.yaziliyor")

    try:
        new_entries: list[arsiv.HedEntry] = []
        written_md5s: list[bytes] = []
        appended = bytearray()
        cur_off = orig_pkg_size
        for e in entries:
            if e.md5 not in patched_by_md5:
                new_entries.append(e)
                continue
            rec_bytes, dlen, olen = patched_by_md5[e.md5]
            if cur_off % 16 != 0:
                pad = 16 - (cur_off % 16)
                appended.extend(b"\x00" * pad)
                cur_off += pad
            appended.extend(rec_bytes)
            new_entries.append(arsiv.HedEntry(md5=e.md5, offset=cur_off, data_length=dlen, original_length=olen))
            cur_off += len(rec_bytes)
            written_md5s.append(e.md5)

        new_size = cur_off
        khdl_hdr = struct.pack("<4sIQQQ", KHDL_MAGIC, KHDL_VERSION, orig_pkg_size, new_size, 0)
        tmp_delta.write_bytes(khdl_hdr + bytes(appended))
        tmp_hed.write_bytes(arsiv.build_hed(new_entries))

        # Diskten yeniden açıp KHDL başlığını ve her değişen kaydı doğrula
        verified = 0
        new_by_md5 = {e.md5: e for e in new_entries}
        with open(tmp_delta, "rb") as vf:
            vhdr = vf.read(KHDL_HEADER_SIZE)
            m, ver, osz, nsz, _res = struct.unpack("<4sIQQQ", vhdr)
            if m != KHDL_MAGIC or ver != KHDL_VERSION or osz != orig_pkg_size or nsz != new_size:
                raise FormatError("KHDL delta başlık doğrulaması başarısız.")
            for md5 in written_md5s:
                ent = new_by_md5[md5]
                vf.seek(KHDL_HEADER_SIZE + (ent.offset - orig_pkg_size))
                raw = vf.read(ent.data_length)
                if len(raw) != ent.data_length:
                    raise FormatError(f"Delta doğrulama hatası: {md5.hex()} uzunluğu uyuşmuyor.")
                _dsz, _rcnt, csz, _cdate = struct.unpack_from("<IIII", raw, 0)
                if csz not in (arsiv.COMP_RAW_UNENCRYPTED, arsiv.COMP_RAW_ENCRYPTED) and (csz & 15) != 0:
                    raise FormatError(f"Delta doğrulama hatası: {md5.hex()} csz 16B hizalı değil ({csz:#x}).")
                arsiv.unpack_pkg_record(raw)
                for j in range(_rcnt):
                    _roff, _ro_off, _rdsz, rcsz = struct.unpack_from("<IIII", raw, 16 + j * 48 + 32)
                    if rcsz not in (arsiv.COMP_RAW_UNENCRYPTED, arsiv.COMP_RAW_ENCRYPTED) and (rcsz & 15) != 0:
                        raise FormatError(f"Delta doğrulama hatası: {md5.hex()} rem[{j}] rcsz 16B hizalı değil.")
                for rname, _ro, rdata in arsiv.unpack_remastered_assets(raw):
                    low = rname.lower()
                    if low.endswith(".png") and (not rdata.startswith(b"\x89PNG\r\n\x1a\n") or b"IEND" not in rdata[-16:]):
                        raise FormatError(f"Delta doğrulama hatası: {md5.hex()} {rname} bozuk PNG.")
                    if low.endswith(".dds") and not rdata.startswith(b"DDS "):
                        raise FormatError(f"Delta doğrulama hatası: {md5.hex()} {rname} bozuk DDS.")
                verified += 1

        delta_sz = tmp_delta.stat().st_size
        tmp_delta.replace(out_delta_path)
        tmp_hed.replace(out_hed_path)
        return verified, delta_sz
    finally:
        tmp_delta.unlink(missing_ok=True)
        tmp_hed.unlink(missing_ok=True)


def _exefs_subsdk_target(out_root: Path, layout: str, title_id: str, mod_name: str) -> Path:
    if layout == "emulator":
        return out_root / title_id / mod_name / "exefs" / "subsdk9"
    return out_root / "atmosphere" / "contents" / title_id / "exefs" / "subsdk9"


def _romfs_target(out_root: Path, layout: str, title_id: str, mod_name: str) -> Path:
    if layout == "emulator":
        return out_root / title_id / mod_name / "romfs"
    return out_root / "atmosphere" / "contents" / title_id / "romfs"


def _exefs_patch_target(out_root: Path, layout: str, title_id: str, mod_name: str, build_id: str) -> Path:
    if layout == "emulator":
        return out_root / title_id / mod_name / "exefs" / f"{build_id}.ips"
    return out_root / "atmosphere" / "exefs_patches" / mod_name / f"{build_id}.ips"


def export_multi_program_mod(
    *,
    nsp_path: Path,
    pc_exe_path: Path,
    nxproj_path: Path,
    out_dir: Path,
    program_romfs_opener: Callable[[int], tuple[Any, bytes | None, str | None]],
    programs: tuple[int, ...] = (0, 1, 2, 3, 4, 5),
    layout: str = "atmosphere",
    mod_name: str = "KH1525_TR",
    graphics_dir: Path | None = None,
    text_graphics_dir: Path | None = None,
    only_archives: Collection[str] | None = None,
    use_delta: bool = True,
    log_fn: Callable[[str], None] = print,
) -> list[ArchiveExportReport]:
    """Seçilen tüm programlar (0–5) için Switch LayeredFS + ExeFS IPS32 modunu üretir.

    `program_romfs_opener(idx)` -> `(romfs_obj, raw_main_nso_bytes, main_build_id)` döndürür.
    """
    nxproj_tr = _load_nxproj_translations(nxproj_path) if nxproj_path.is_file() else {}
    tgfx_map = grafik_tara.load_translated_graphics_map(text_graphics_dir) if text_graphics_dir is not None else {}
    only_set = set(only_archives) if only_archives is not None else None
    needed_pkgs = {
        pname
        for idx, _tid, _label, pnames in PROGRAM_SPECS
        if idx in programs
        for pname in pnames
        if idx != 0 and (only_set is None or pname in only_set)
    }
    pc_pkgs = dict(pc_aktar.iter_pc_patch_packages(pc_exe_path, only=needed_pkgs)) if needed_pkgs else {}

    reports: list[ArchiveExportReport] = []
    for idx, title_id, label, pnames in PROGRAM_SPECS:
        if idx not in programs:
            continue
        # metinli_grafikler içinden gelen ek arşivleri de (varsa) dahil et
        extra_arch = [arch for (p_i, arch) in tgfx_map if p_i == idx and arch not in pnames]
        run_pnames = [p for p in (*pnames, *sorted(extra_arch)) if only_set is None or p in only_set]
        if not run_pnames:
            continue
        log_fn(f"\n=== Program {idx} ({title_id}) — {label} ===")
        romfs, main_code, build_id = program_romfs_opener(idx)
        romfs_out = _romfs_target(out_dir, layout, title_id, mod_name)

        # Delta kipi açıksa bağımsız 4 KB subsdk9 kancasını programın exefs/ klasörüne kopyala
        if use_delta:
            if not SUBSDK9_PATH.is_file():
                raise FormatError(f"subsdk9 delta kancası bulunamadı: {SUBSDK9_PATH}")
            dst_subsdk = _exefs_subsdk_target(out_dir, layout, title_id, mod_name)
            dst_subsdk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SUBSDK9_PATH, dst_subsdk)
            log_fn(f"  [subsdk9] {dst_subsdk.name} ({dst_subsdk.stat().st_size} B) kopyalandı.")

        # ExeFS IPS32 yaması
        if main_code and build_id:
            ips_map = exefs.make_exefs_patches(main_code, build_id=build_id)
            for bid, ips_bytes in ips_map.items():
                ips_path = _exefs_patch_target(out_dir, layout, title_id, mod_name, bid)
                ips_path.parent.mkdir(parents=True, exist_ok=True)
                ips_path.write_bytes(ips_bytes)
                log_fn(f"  [ExeFS] {ips_path.name} ({len(ips_bytes)} B) yazıldı.")

        for pname in run_pnames:
            t0 = time.monotonic()
            hed_name = f"{pname}.hed"
            pkg_name = f"{pname}.pkg"
            hed_bytes = romfs.open(hed_name).read_all()
            pkg_storage = romfs.open(pkg_name)
            sw_entries = {e.md5: e for e in arsiv.parse_hed(hed_bytes)}
            patched_by_md5: dict[bytes, tuple[bytes, int, int]] = {}

            if idx == 0:
                # Program 0: .nxproj çevirileri + yerel font yaması + grafik_temizleme/turkce/
                rdr = arsiv.KhHedPkgReader(hed_name, hed_bytes, pkg_storage)
                for member_name in rdr.members():
                    full_key = f"{hed_name}>{member_name}"
                    if full_key in nxproj_tr:
                        ent = rdr._resolve(member_name)
                        orig_ctd = rdr.read(member_name)
                        new_ctd = ctd.inject_ctd(orig_ctd, nxproj_tr[full_key])
                        if new_ctd != orig_ctd:
                            sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                            patched_by_md5[ent.md5] = arsiv.repack_remastered_record(sw_rec, main_data=new_ctd)

                # Font yaması (eventfont + menufont)
                for fam in ("uk/font/eventfont", "uk/font/menufont"):
                    if f"{fam}.inf" in rdr.members() and f"{fam}.cod" in rdr.members() and f"{fam}.tm2" in rdr.members():
                        ni, nc, nt, added = font.patch_kh_font(
                            rdr.read(f"{fam}.inf"), rdr.read(f"{fam}.cod"), rdr.read(f"{fam}.tm2")
                        )
                        if added:
                            for ext_s, new_b in ((".inf", ni), (".cod", nc), (".tm2", nt)):
                                ent = rdr._resolve(f"{fam}{ext_s}")
                                sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                                patched_by_md5[ent.md5] = arsiv.repack_remastered_record(sw_rec, main_data=new_b)

                # Türkçe grafikler (varsa)
                if graphics_dir is not None:
                    tr_dir = derived.turkish_dir(graphics_dir)
                    if tr_dir is not None:
                        all_m = [f"{hed_name}>{m}" for m in rdr.members()]
                        gfx_map = resim.collect_turkish_patches(
                            lambda fp: rdr.read(fp.split(">", 1)[1]), all_m, tr_dir
                        )
                        for fp, new_b in gfx_map.items():
                            ent = rdr._resolve(fp.split(">", 1)[1])
                            sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                            patched_by_md5[ent.md5] = arsiv.repack_remastered_record(sw_rec, main_data=new_b)

            elif idx == 5:
                # Program 5 (Theater): @CTD v503 PC'den kimlikle birleştir + yerel font yaması
                rdr = arsiv.KhHedPkgReader(hed_name, hed_bytes, pkg_storage)
                for md5, pc_rec in pc_pkgs.get(pname, {}).items():
                    if md5 not in sw_entries:
                        continue
                    pc_d, _, _, _ = arsiv.unpack_pkg_record(pc_rec)
                    if ctd.is_ctd(pc_d):
                        ent = sw_entries[md5]
                        sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                        sw_d, _, _, _ = arsiv.unpack_pkg_record(sw_rec)
                        pc_map = {e.key: e.source for e in ctd.extract_ctd(pc_d)}
                        sw_entries_ctd = {e.key: e.source for e in ctd.extract_ctd(sw_d)}
                        # Paylaşımlı Mare kontrol kodu düzeltmelerini anahtara göre uygula
                        override_by_key = {k: v for (_fp, k), v in pc_aktar.SWITCH_OVERRIDES.items()}
                        from nxceviri.core.translate import placeholders as _ph

                        filtered: dict[str, str] = {}
                        for k, sw_src in sw_entries_ctd.items():
                            cand = override_by_key.get(k) or pc_map.get(k)
                            if cand is not None and not _ph.problems(sw_src, cand):
                                filtered[k] = cand
                        new_ctd = ctd.inject_ctd(sw_d, filtered)
                        if new_ctd != sw_d:
                            patched_by_md5[md5] = arsiv.repack_remastered_record(sw_rec, main_data=new_ctd)
                for fam in ("uk/font/eventfont", "uk/font/menufont"):
                    if f"{fam}.inf" in rdr.members() and f"{fam}.cod" in rdr.members() and f"{fam}.tm2" in rdr.members():
                        ni, nc, nt, added = font.patch_kh_font(
                            rdr.read(f"{fam}.inf"), rdr.read(f"{fam}.cod"), rdr.read(f"{fam}.tm2")
                        )
                        if added:
                            for ext_s, new_b in ((".inf", ni), (".cod", nc), (".tm2", nt)):
                                ent = rdr._resolve(f"{fam}{ext_s}")
                                sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                                patched_by_md5[ent.md5] = arsiv.repack_remastered_record(sw_rec, main_data=new_b)

            elif idx == 4:
                # Program 4 (BBS): @CTD v1 kimlik bazlı birleştir + FontEn.arc (.cod/.inf/.mtx) + US_* remastered nakli
                for md5, pc_rec in pc_pkgs.get(pname, {}).items():
                    if md5 not in sw_entries:
                        continue
                    ent = sw_entries[md5]
                    sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                    try:
                        pc_d, _, _, _ = arsiv.unpack_pkg_record(pc_rec)
                    except FormatError:
                        continue
                    sw_d, _, _, _ = arsiv.unpack_pkg_record(sw_rec)
                    if sw_d.startswith(b"@CTD") and pc_d.startswith(b"@CTD"):
                        merged = merge_ctd_v1_raw(sw_d, pc_d)
                        if merged != sw_d:
                            patched_by_md5[md5] = arsiv.repack_remastered_record(sw_rec, main_data=merged)
                    else:
                        uk_rem = _extract_uk_us_remastered(pc_rec)
                        new_main_bbs: bytes | None = None
                        # FontEn.arc (9ca8381998): 6 Türkçe glif için PC .cod/.inf/.mtx tablolarını aktar,
                        # ancak Switch buton ikon atlasını (US_FontEn_arc3.png) koru!
                        if md5.hex().startswith("9ca8381998"):
                            new_main_bbs = pc_d
                            uk_rem.pop("US_FontEn_arc3.png", None)
                        if new_main_bbs is not None or uk_rem:
                            patched_by_md5[md5] = arsiv.repack_remastered_record(
                                sw_rec, main_data=new_main_bbs, remastered_overrides=uk_rem
                            )

            elif idx == 3:
                # Program 3 (KH2): BAR\x01 MSG kimlik bazlı birleştir + fontinfo + US_* remastered nakli
                for md5, pc_rec in pc_pkgs.get(pname, {}).items():
                    if md5 not in sw_entries:
                        continue
                    ent = sw_entries[md5]
                    sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                    pc_d, _, _, _ = arsiv.unpack_pkg_record(pc_rec)
                    sw_d, _, _, _ = arsiv.unpack_pkg_record(sw_rec)
                    uk_rem = _extract_uk_us_remastered(pc_rec)
                    new_main: bytes | None = None
                    if sw_d.startswith(b"BAR\x01") and pc_d.startswith(b"BAR\x01"):
                        # Mesaj bölümü varsa kimlikle birleştir; fontinfo (b911a891600c) ise PC fontinfo kullan
                        if md5.hex().startswith("b911a891600c"):
                            new_main = pc_d
                        else:
                            merged = merge_kh2_bar_raw(sw_d, pc_d)
                            if merged != sw_d:
                                new_main = merged
                    if new_main is not None or uk_rem:
                        patched_by_md5[md5] = arsiv.repack_remastered_record(
                            sw_rec, main_data=new_main, remastered_overrides=uk_rem
                        )

            elif idx in (1, 2):
                # Program 1 (KH1) & Program 2 (Re:CoM): UK_/US_ remastered + KH1 doğrudan metin/font tabloları
                for md5, pc_rec in pc_pkgs.get(pname, {}).items():
                    if md5 not in sw_entries:
                        continue
                    ent = sw_entries[md5]
                    sw_rec = pkg_storage.read(ent.offset, ent.data_length)
                    try:
                        uk_rem = _extract_uk_us_remastered(pc_rec)
                    except FormatError:
                        continue
                    new_main_12: bytes | None = None
                    if idx == 1:
                        sw_d, _, _, _ = arsiv.unpack_pkg_record(sw_rec)
                        pc_d, _, _, _ = arsiv.unpack_pkg_record(pc_rec)
                        sw_rcnt = struct.unpack_from("<I", sw_rec, 4)[0]
                        if (sw_rcnt == 0 or md5.hex().startswith("f155ee56c9")) and pc_d != sw_d:
                            new_main_12 = pc_d
                    elif idx == 2 and uk_rem:
                        # Re:CoM'da Switch'e özgü ek girdili @CTD dosyalarını güvenle birleştir
                        sw_rem = {n: d for n, _, d in arsiv.unpack_remastered_assets(sw_rec)}
                        for n, pd in list(uk_rem.items()):
                            sd = sw_rem.get(n)
                            if sd and sd.startswith(b"@CTD") and pd.startswith(b"@CTD"):
                                uk_rem[n] = merge_recom_ctd_raw(sd, pd)
                    if new_main_12 is not None or uk_rem:
                        patched_by_md5[md5] = arsiv.repack_remastered_record(
                            sw_rec, main_data=new_main_12, remastered_overrides=uk_rem
                        )

            # metinli_grafikler/turkce/ içindeki Türkçeleştirilmiş grafikleri en yüksek öncelikle uygula
            arch_tgfx = tgfx_map.get((idx, pname), {})
            if arch_tgfx:
                applied_gfx = 0
                for md5, items in arch_tgfx.items():
                    if md5 not in sw_entries:
                        continue
                    ent = sw_entries[md5]
                    base_rec = patched_by_md5[md5][0] if md5 in patched_by_md5 else pkg_storage.read(ent.offset, ent.data_length)
                    new_m, new_r = grafik_tara.apply_graphics_to_record(base_rec, items)
                    if new_m is not None or new_r:
                        patched_by_md5[md5] = arsiv.repack_remastered_record(
                            base_rec, main_data=new_m, remastered_overrides=new_r
                        )
                        applied_gfx += len(items)
                if applied_gfx:
                    log_fn(f"  [{pname}] {applied_gfx} Türkçeleştirilmiş grafik kaydı işlendi.")

            if not patched_by_md5:
                log_fn(f"  [{pname}] Değişen kayıt yok, atlandı.")
                continue

            if use_delta:
                log_fn(f"  [{pname}] {len(patched_by_md5)} kayıt .delta olarak yazılıyor ve doğrulanıyor...")
                verified, final_sz = _write_delta_hed_pkg(
                    hed_bytes,
                    pkg_storage.size,
                    patched_by_md5,
                    romfs_out / hed_name,
                    romfs_out / "tr_delta" / f"{pkg_name}.delta",
                )
            else:
                log_fn(f"  [{pname}] {len(patched_by_md5)} kayıt tam .pkg olarak yazılıyor ve doğrulanıyor...")
                verified, final_sz = _stream_patch_hed_pkg(
                    hed_bytes, pkg_storage, patched_by_md5, romfs_out / hed_name, romfs_out / pkg_name
                )
            dt = time.monotonic() - t0
            rep = ArchiveExportReport(
                program_idx=idx,
                title_id=title_id,
                archive=pname,
                modified_records=len(patched_by_md5),
                verified_records=verified,
                pkg_size_bytes=final_sz,
                elapsed_sec=dt,
            )
            reports.append(rep)
            log_fn(
                f"  [TAMAM] {pname}: {verified}/{len(patched_by_md5)} kayıt doğrulandı, "
                f"{final_sz / (1024**2):.1f} MB ({dt:.1f} sn)"
            )

    return reports
