"""KINGDOM HEARTS HD 1.5+2.5 ReMIX HED/PKG arşiv okuyucu ve yeniden kurucu.

Desteklenen arşiv yapısı:
- `<ad>.hed`: 32 baytlık kayıtlar (`<16sQII`: md5, pkg_offset, data_len, orig_len).
- `<ad>.pkg`: Her kayıt 16 bayt başlık (`<IIII`: decomp_size, remastered_count, comp_size, create_date)
  + `remastered_count * 48` bayt remastered alt dosya tablosu + gövde.
  - `comp_size == 0xFFFFFFFE`: şifresiz ham veri.
  - `comp_size == 0xFFFFFFFF`: şifreli ham veri (ilk 0x100 bayt XOR).
  - Diğer: şifreli zlib verisi (ilk 0x100 bayt XOR, ardından zlib).
"""

from __future__ import annotations

import hashlib
import struct
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nxceviri.core.formats.base import FormatError

HED_ENTRY_SIZE = 32
PKG_HEADER_SIZE = 16
REMASTERED_ENTRY_SIZE = 48
COMP_RAW_UNENCRYPTED = 0xFFFFFFFE
COMP_RAW_ENCRYPTED = 0xFFFFFFFF

# KH HD 1.5+2.5 ReMIX EGS/Switch PKG anahtar çizelgesi sabitleri (AES-128 benzeri 10 tur XOR)
_SBOX = bytes.fromhex(
    "7e8897550b06f108ebbb141cd87aec4134b2a346ef6bfee1cf53a50512d28e52"
    "4a80e981b0f0b49cff0f1513da734e77bed730e5f65a113767bc836f2776d0cd"
    "690d2e514290b8b64cadce5b1a1ff5af01f85e3a6e688be89fc9d9269229c833"
    "983254d4442566ac5f9921e48f1dc2d5a462f90261de59e7079afa2f953f86d3"
    "78a775edd62d6487bdc7c1aaf28c17cb318ac3cc04ee6aab5c2270ca9e716d85"
    "455db9a9a61047fb827d847bc6e238fc2b0e209dc5f339a8a06558437ce33618"
    "724979aed17440c4914f2463bfba239650b357df1e03487f354d3ee6a1dd093c"
    "3d3b568d932a9b4b0c28b1e0608919db2cf76cb51b94c0dceab70af416fda200"
)
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)

# Bilinen Mare / SettingMenu / Theater dosya yolları (MD5 -> okunabilir yol)
_LANG_PAIRS = (("uk", "en"), ("fr", "fr"), ("gr", "de"), ("it", "it"), ("sp", "sp"), ("jp", "jp"))
_KNOWN_EVENT_IDS = (0, 50, 100, 200, 300, 400, 500, 550, 600, 700, 800, 900)


def _build_known_paths() -> dict[bytes, str]:
    table: dict[bytes, str] = {}
    for folder, ev in _LANG_PAIRS:
        fixed = (
            f"{folder}/ctd/ct00100.ctd",
            f"{folder}/ctd/ctmn000.ctd",
            f"{folder}/message/diary/ctmn200.ctd",
            f"{folder}/message/diary/ctmn300.ctd",
            f"{folder}/font/eventfont.inf",
            f"{folder}/font/eventfont.cod",
            f"{folder}/font/eventfont.tm2",
            f"{folder}/font/menufont.inf",
            f"{folder}/font/menufont.cod",
            f"{folder}/font/menufont.tm2",
            f"{folder}/font/debug.inf",
            f"{folder}/font/debug.cod",
            f"{folder}/font/debug.tm2",
            f"{folder}/font/FontIcon.inf",
            f"{folder}/font/Icon.tm2",
            f"{folder}/l2d/days_theatre.l2d",
            f"{folder}/l2d/launcher.l2d",
            f"{folder}/l2d/pause.l2d",
            f"{folder}/l2d/recoded_theatre.l2d",
            f"{folder}/l2d/calibration.l2d",
            f"{folder}/l2d/initialsetting.l2d",
            f"{folder}/l2d/setting_1525.l2d",
            f"{folder}/l2d/setting_28.l2d",
            f"{folder}/l2d/win_count.l2d",
            f"{folder}/tim2/title/title_khfm.tm2",
            f"{folder}/tim2/title/title_recom.tm2",
            f"{folder}/tim2/title/title_days.tm2",
            f"{folder}/tim2/title/title_kh2.tm2",
            f"{folder}/tim2/title/title_bbs.tm2",
            f"{folder}/tim2/title/title_recoded.tm2",
        )
        for p in fixed:
            table[hashlib.md5(p.encode("ascii")).digest()] = p
        for num in _KNOWN_EVENT_IDS:
            for p in (
                f"{folder}/message/{ev}/event/hd/bin/cthd{num:03d}.ctd",
                f"{folder}/message/{folder}/event/hd/bin/cthd{num:03d}.ctd",
            ):
                table[hashlib.md5(p.encode("ascii")).digest()] = p
    return table


KNOWN_PATHS: dict[bytes, str] = _build_known_paths()


def xor_key_from_seed(seed16: bytes) -> bytes:
    """16 baytlık PKG kayıt başlığından 16 baytlık XOR anahtarını türetir."""
    if len(seed16) != 16:
        raise FormatError("PKG şifre tohumu tam 16 bayt olmalıdır.")
    k = bytearray(seed16)
    for i in range(16):
        if k[i] == 0:
            k[i] = i
    w = list(struct.unpack("<4I", k))
    for i in range(4, 44):
        temp = w[i - 1]
        if i % 4 == 0:
            temp = ((temp >> 8) | ((temp & 0xFF) << 24)) & 0xFFFFFFFF
            b0 = _SBOX[temp & 0xFF]
            b1 = _SBOX[(temp >> 8) & 0xFF]
            b2 = _SBOX[(temp >> 16) & 0xFF]
            b3 = _SBOX[(temp >> 24) & 0xFF]
            temp = (b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)) ^ _RCON[i // 4 - 1]
        w.append(w[i - 4] ^ temp)
    out = [0, 0, 0, 0]
    for r in range(11):
        for j in range(4):
            out[j] ^= w[r * 4 + j]
    return struct.pack("<4I", *out)


def xor_crypt(data: bytes, seed16: bytes) -> bytes:
    """Verinin ilk 0x100 baytını XOR anahtarıyla şifreler / çözer (16 bayta tam bölünmeyen PC akışlarını da destekler)."""
    key = xor_key_from_seed(seed16)
    buf = bytearray(data)
    limit = min(len(buf), 0x100)
    for i in range(limit):
        buf[i] ^= key[i & 15]
    return bytes(buf)


@dataclass(frozen=True)
class HedEntry:
    md5: bytes
    offset: int
    data_length: int
    original_length: int


def parse_hed(data: bytes) -> list[HedEntry]:
    """`.hed` dosyasını 32 baytlık kayıt listesine ayrıştırır."""
    if not data or len(data) % HED_ENTRY_SIZE != 0:
        raise FormatError("HED dosyası boş veya boyutu 32 baytın katı değil.")
    entries: list[HedEntry] = []
    for off in range(0, len(data), HED_ENTRY_SIZE):
        md5, pkg_off, dlen, olen = struct.unpack_from("<16sQII", data, off)
        entries.append(HedEntry(md5=md5, offset=pkg_off, data_length=dlen, original_length=olen))
    return entries


def build_hed(entries: list[HedEntry]) -> bytes:
    """Kayıt listesinden `.hed` ikili dosyasını üretir."""
    out = bytearray(len(entries) * HED_ENTRY_SIZE)
    for i, e in enumerate(entries):
        struct.pack_into("<16sQII", out, i * HED_ENTRY_SIZE, e.md5, e.offset, e.data_length, e.original_length)
    return bytes(out)


def _align16(n: int) -> int:
    return (n + 15) & ~15


def unpack_pkg_record(raw_record: bytes) -> tuple[bytes, bytes, int, int]:
    """Tek bir PKG kaydını çözer.

    Dönüş: `(ana_veri, remastered_tablo_ve_ekleri, comp_size, create_date)`
    """
    if len(raw_record) < PKG_HEADER_SIZE:
        raise FormatError("PKG kaydı 16 bayt başlıktan kısa.")
    hdr16 = raw_record[:PKG_HEADER_SIZE]
    dsz, rcnt, csz, cdate = struct.unpack("<IIII", hdr16)
    rtbl_end = PKG_HEADER_SIZE + rcnt * REMASTERED_ENTRY_SIZE
    if rtbl_end > len(raw_record):
        raise FormatError("PKG remastered tablosu kayıt sınırını aşıyor.")
    rtbl = raw_record[PKG_HEADER_SIZE:rtbl_end]
    body = raw_record[rtbl_end:]
    if csz == COMP_RAW_UNENCRYPTED:
        data = body[:dsz]
        tail = body[_align16(dsz) :]
    elif csz == COMP_RAW_ENCRYPTED:
        aligned = _align16(dsz)
        data = xor_crypt(body[:aligned], hdr16)[:dsz]
        tail = body[aligned:]
    else:
        aligned = _align16(csz)
        dec = xor_crypt(body[:aligned], hdr16)
        try:
            data = zlib.decompress(dec[:csz])
        except zlib.error:
            try:
                data = zlib.decompress(dec[2:csz], -15)
            except zlib.error as exc:
                raise FormatError(f"PKG zlib açma hatası: {exc}") from exc
        tail = body[aligned:]
    return data, rtbl + tail, csz, cdate


def unpack_remastered_assets(raw_record: bytes) -> list[tuple[str, int, bytes]]:
    """PKG kaydının içindeki tüm remastered alt dosyaları `(ad, orig_offset, veri)` olarak çıkarır.

    Hem 16 bayt hizalı (resmî Switch) hem de hizasız (PC OpenKh.Egs yaması) kayıt düzenlerini tanır.
    """
    if len(raw_record) < PKG_HEADER_SIZE:
        raise FormatError("PKG kaydı 16 bayt başlıktan kısa.")
    hdr16 = raw_record[:PKG_HEADER_SIZE]
    dsz, rcnt, csz, _cdate = struct.unpack("<IIII", hdr16)
    if rcnt == 0:
        return []
    rtbl_end = PKG_HEADER_SIZE + rcnt * REMASTERED_ENTRY_SIZE
    main_u = dsz if csz in (COMP_RAW_UNENCRYPTED, COMP_RAW_ENCRYPTED) else csz
    main_m = _align16(main_u) if csz in (COMP_RAW_UNENCRYPTED, COMP_RAW_ENCRYPTED) else main_u
    sum_u = rtbl_end + main_u
    sum_a = rtbl_end + _align16(main_u)
    sum_m = rtbl_end + main_m
    meta: list[tuple[str, int, int, int]] = []
    for j in range(rcnt):
        ent = raw_record[PKG_HEADER_SIZE + j * REMASTERED_ENTRY_SIZE : PKG_HEADER_SIZE + (j + 1) * REMASTERED_ENTRY_SIZE]
        rname = ent[:32].split(b"\x00", 1)[0].decode("latin1", "replace")
        _roff, ro_off, rdsz, rcsz = struct.unpack_from("<IIII", ent, 32)
        is_raw = rcsz in (COMP_RAW_UNENCRYPTED, COMP_RAW_ENCRYPTED)
        ru = rdsz if is_raw else rcsz
        sum_u += ru
        sum_a += _align16(ru)
        sum_m += _align16(ru) if is_raw else ru
        meta.append((rname, ro_off, rdsz, rcsz))

    # Düzen: "all" (Switch 16B hizalı), "none" (PC hizasız), "mixed" (PC sıkıştırılmış hizasız, ham 16B hizalı)
    if sum_a == len(raw_record):
        mode = "all"
    elif sum_u == len(raw_record):
        mode = "none"
    elif sum_m == len(raw_record):
        mode = "mixed"
    else:
        mode = "all"

    def _step(raw_len: int, is_raw: bool) -> int:
        if mode == "all":
            return _align16(raw_len)
        if mode == "mixed":
            return _align16(raw_len) if is_raw else raw_len
        return raw_len

    cur = rtbl_end + _step(main_u, csz in (COMP_RAW_UNENCRYPTED, COMP_RAW_ENCRYPTED))
    out: list[tuple[str, int, bytes]] = []
    for rname, ro_off, rdsz, rcsz in meta:
        if rcsz == COMP_RAW_UNENCRYPTED:
            sub = raw_record[cur : cur + rdsz]
            cur += _step(rdsz, True)
        elif rcsz == COMP_RAW_ENCRYPTED:
            step = _step(rdsz, True)
            sub = xor_crypt(raw_record[cur : cur + step], hdr16)[:rdsz]
            cur += step
        else:
            step = _step(rcsz, False)
            dec = xor_crypt(raw_record[cur : cur + step], hdr16)
            try:
                sub = zlib.decompress(dec[:rcsz])
            except zlib.error:
                try:
                    sub = zlib.decompress(dec[2:rcsz], -15)
                except zlib.error as exc:
                    raise FormatError(f"Remastered zlib açma hatası ({rname}): {exc}") from exc
            cur += step
        out.append((rname, ro_off, sub))
    return out


def repack_remastered_record(
    sw_raw_record: bytes,
    *,
    main_data: bytes | None = None,
    remastered_overrides: Mapping[str, bytes] | None = None,
) -> tuple[bytes, int, int]:
    """Mevcut Switch PKG kaydını (ana veri ve/veya remastered alt dosyaları değiştirerek) yeniden paketler.

    Değişmeyen tüm remastered alt dosyalar, Switch'e özgü ekstra alt dosyalar ve şifreleme/sıkıştırma
    kipleri aynen korunur. `roff` (açılmış ofset) tablosu da güncellenir.
    Dönüş: `(yeni_kayıt_baytları, data_length, original_length)`.
    """
    if len(sw_raw_record) < PKG_HEADER_SIZE:
        raise FormatError("PKG kaydı 16 bayt başlıktan kısa.")
    old_hdr16 = sw_raw_record[:PKG_HEADER_SIZE]
    old_dsz, rcnt, old_csz, old_cdate = struct.unpack("<IIII", old_hdr16)

    orig_main, _extra, _csz, _cdate = unpack_pkg_record(sw_raw_record)
    new_main = orig_main if main_data is None else main_data
    overrides = remastered_overrides or {}

    # Önce tüm mevcut remastered alt dosyaları (ad, ro_off, rcsz_old, decomp_bytes) çıkar
    rtbl_end = PKG_HEADER_SIZE + rcnt * REMASTERED_ENTRY_SIZE
    main_al = _align16(old_dsz if old_csz in (COMP_RAW_UNENCRYPTED, COMP_RAW_ENCRYPTED) else old_csz)
    cur = rtbl_end + main_al
    rem_items: list[tuple[bytes, int, int, bytes]] = []
    for j in range(rcnt):
        ent = sw_raw_record[PKG_HEADER_SIZE + j * REMASTERED_ENTRY_SIZE : PKG_HEADER_SIZE + (j + 1) * REMASTERED_ENTRY_SIZE]
        name_raw = ent[:32]
        rname = name_raw.split(b"\x00", 1)[0].decode("latin1", "replace")
        _roff, ro_off, rdsz, rcsz = struct.unpack_from("<IIII", ent, 32)
        if rcsz == COMP_RAW_UNENCRYPTED:
            sub = sw_raw_record[cur : cur + rdsz]
            cur += _align16(rdsz)
        elif rcsz == COMP_RAW_ENCRYPTED:
            al = _align16(rdsz)
            sub = xor_crypt(sw_raw_record[cur : cur + al], old_hdr16)[:rdsz]
            cur += al
        else:
            al = _align16(rcsz)
            dec = xor_crypt(sw_raw_record[cur : cur + al], old_hdr16)
            try:
                sub = zlib.decompress(dec[:rcsz])
            except zlib.error:
                sub = zlib.decompress(dec[2:rcsz], -15)
            cur += al
        if rname in overrides:
            sub = overrides[rname]
        rem_items.append((name_raw, ro_off, rcsz, sub))

    # Yeni ana başlık ve gövde (yeni hdr16 tüm alt dosyaların XOR tohumu olarak kullanılır!)
    # Switch motoru sıkıştırılmış akışlarda csz/rcsz değerinin 16 baytın katı olmasını (0xCD dolgulu) bekler!
    new_dsz = len(new_main)
    if old_csz == COMP_RAW_UNENCRYPTED:
        new_csz = COMP_RAW_UNENCRYPTED
        new_hdr16 = struct.pack("<IIII", new_dsz, rcnt, new_csz, old_cdate)
        main_body = new_main + b"\xcd" * (_align16(new_dsz) - new_dsz)
    elif old_csz == COMP_RAW_ENCRYPTED:
        new_csz = COMP_RAW_ENCRYPTED
        new_hdr16 = struct.pack("<IIII", new_dsz, rcnt, new_csz, old_cdate)
        main_body = xor_crypt(new_main + b"\xcd" * (_align16(new_dsz) - new_dsz), new_hdr16)
    else:
        comp_main = zlib.compress(new_main, level=6)
        comp_main_padded = comp_main + b"\xcd" * (_align16(len(comp_main)) - len(comp_main))
        new_csz = len(comp_main_padded)
        new_hdr16 = struct.pack("<IIII", new_dsz, rcnt, new_csz, old_cdate)
        main_body = xor_crypt(comp_main_padded, new_hdr16)

    # Remastered tablosu + şifreli/sıkıştırılmış alt gövdeler
    new_rtbl = bytearray()
    rem_bodies = bytearray()
    decomp_off = PKG_HEADER_SIZE + rcnt * REMASTERED_ENTRY_SIZE + _align16(new_dsz)
    for name_raw, ro_off, old_rcsz, sub in rem_items:
        rdsz = len(sub)
        if old_rcsz == COMP_RAW_UNENCRYPTED:
            rcsz = COMP_RAW_UNENCRYPTED
            rbody = sub + b"\xcd" * (_align16(rdsz) - rdsz)
        elif old_rcsz == COMP_RAW_ENCRYPTED:
            rcsz = COMP_RAW_ENCRYPTED
            rbody = xor_crypt(sub + b"\xcd" * (_align16(rdsz) - rdsz), new_hdr16)
        else:
            rcomp = zlib.compress(sub, level=6)
            rcomp_padded = rcomp + b"\xcd" * (_align16(len(rcomp)) - len(rcomp))
            rcsz = len(rcomp_padded)
            rbody = xor_crypt(rcomp_padded, new_hdr16)
        new_rtbl.extend(name_raw)
        new_rtbl.extend(struct.pack("<IIII", decomp_off, ro_off, rdsz, rcsz))
        rem_bodies.extend(rbody)
        decomp_off += _align16(rdsz)

    record = new_hdr16 + bytes(new_rtbl) + main_body + bytes(rem_bodies)
    return record, len(record), new_dsz


def pack_pkg_record(
    data: bytes,
    *,
    encrypted: bool = False,
    compress: bool = False,
    create_date: int = 0,
    remastered_count: int = 0,
    remastered_table: bytes = b"",
    remastered_tail: bytes = b"",
) -> tuple[bytes, int, int]:
    """Veriyi 16 bayt hizalı PKG kaydına paketler. Dönüş: `(kayıt_baytları, data_length, original_length)`."""
    dsz = len(data)
    if not encrypted and not compress:
        csz = COMP_RAW_UNENCRYPTED
        hdr16 = struct.pack("<IIII", dsz, remastered_count, csz, create_date)
        pad_len = _align16(dsz) - dsz
        body = data + (b"\x00" * pad_len)
    elif encrypted and not compress:
        csz = COMP_RAW_ENCRYPTED
        hdr16 = struct.pack("<IIII", dsz, remastered_count, csz, create_date)
        pad_len = _align16(dsz) - dsz
        body = xor_crypt(data + (b"\x00" * pad_len), hdr16)
    else:
        comp = zlib.compress(data, level=6)
        pad_len = _align16(len(comp)) - len(comp)
        comp_padded = comp + (b"\xcd" * pad_len)
        csz = len(comp_padded)
        hdr16 = struct.pack("<IIII", dsz, remastered_count, csz, create_date)
        body = xor_crypt(comp_padded, hdr16)
    record = hdr16 + remastered_table + body + remastered_tail
    return record, len(record), dsz


def _guess_ext(head4: bytes) -> str:
    if head4 == b"@CTD":
        return ".ctd"
    if head4 == b"TIM2":
        return ".tm2"
    if head4 == b"\x89PNG":
        return ".png"
    if head4 == b"<?xm":
        return ".xml"
    if head4 == b"L2D@":
        return ".l2d"
    if head4 == b"BAR\x01":
        return ".bar"
    if head4 == b"ARC\x00":
        return ".arc"
    if head4 == b"SEDB":
        return ".scd"
    return ".bin"


class KhHedPkgReader:
    """Açık bir `.hed` + `.pkg` arşiv çifti."""

    def __init__(self, hed_path: str, hed_data: bytes, pkg_storage: Any) -> None:
        self.hed_path = hed_path
        self.pkg_path = hed_path[:-4] + ".pkg"
        self.entries = parse_hed(hed_data)
        self._pkg = pkg_storage
        self._by_name: dict[str, HedEntry] = {}
        self._by_md5: dict[bytes, HedEntry] = {}
        self._members: dict[str, int] = {}
        self._index()

    def _index(self) -> None:
        for e in self.entries:
            self._by_md5[e.md5] = e
            known = KNOWN_PATHS.get(e.md5)
            if known is not None:
                name = known
            else:
                # Hızlı uzantı tahmini (yalnızca şifresiz kayıtların ilk 4 baytına bak)
                hdr = self._pkg.read(e.offset, 20)
                if len(hdr) >= 20:
                    _dsz, rcnt, csz, _cdate = struct.unpack_from("<IIII", hdr, 0)
                    if csz == COMP_RAW_UNENCRYPTED and rcnt == 0:
                        ext = _guess_ext(hdr[16:20])
                    else:
                        ext = ".bin"
                else:
                    ext = ".bin"
                name = f"{e.md5.hex()}{ext}"
            self._by_name[name] = e
            self._members[name] = e.original_length

    def members(self) -> dict[str, int]:
        return dict(self._members)

    def _resolve(self, member: str) -> HedEntry:
        entry = self._by_name.get(member)
        if entry is not None:
            return entry
        # Ham 32 haneli hex MD5 eş adı desteği
        stem = member.split("/", 1)[-1].split(".", 1)[0]
        if len(stem) == 32:
            try:
                raw_md5 = bytes.fromhex(stem)
                if raw_md5 in self._by_md5:
                    return self._by_md5[raw_md5]
            except ValueError:
                pass
        raise FormatError(f"HED/PKG arşivinde üye bulunamadı: {member}")

    def read(self, member: str) -> bytes:
        entry = self._resolve(member)
        raw_rec = self._pkg.read(entry.offset, entry.data_length)
        data, _extra, _csz, _cdate = unpack_pkg_record(raw_rec)
        return data


class KhHedPkgArchive:
    """NXTR `ArchiveFormat` uyumlu KH HD 1.5+2.5 ReMIX HED/PKG arşiv biçimi."""

    name = "kh_hedpkg"
    label = "KINGDOM HEARTS HED/PKG arşivi"
    suffixes = (".hed",)

    def detect(self, path: str, head: bytes) -> bool:
        return path.lower().endswith(".hed") and len(head) >= HED_ENTRY_SIZE

    def open(self, game: Any, path: str) -> KhHedPkgReader:
        pkg_path = path[:-4] + ".pkg"
        if pkg_path not in game.files:
            raise FormatError(f"Eşleşen PKG dosyası bulunamadı: {pkg_path}")
        hed_data = game.open(path).read_all()
        pkg_storage = game.open(pkg_path)
        return KhHedPkgReader(path, hed_data, pkg_storage)

    def rebuild(self, changes: Mapping[str, Mapping[str, bytes]], game: Any) -> dict[str, bytes]:
        """Değişen üyeleri `.pkg` sonuna ekleyerek `.hed` ve `.pkg` dosyalarını yeniden kurar.

        Değişmeyen tüm baytlar ve remastered ek verileri bayt düzeyinde korunur.
        """
        outputs: dict[str, bytes] = {}
        for hed_path, member_map in changes.items():
            if not member_map:
                continue
            pkg_path = hed_path[:-4] + ".pkg"
            reader = self.open(game, hed_path)
            orig_pkg = bytearray(game.open(pkg_path).read_all())
            # Her değişen üyeyi md5 -> yeni veri haritasına çevir
            by_md5: dict[bytes, bytes] = {}
            for member_name, new_data in member_map.items():
                try:
                    target = reader._resolve(member_name)
                    by_md5[target.md5] = new_data
                except FormatError:
                    # Yeni üye ekleme (yolun MD5'i ile)
                    by_md5[hashlib.md5(member_name.encode("ascii")).digest()] = new_data

            new_entries: list[HedEntry] = []
            seen: set[bytes] = set()
            for e in reader.entries:
                if e.md5 not in by_md5:
                    new_entries.append(e)
                    continue
                seen.add(e.md5)
                new_data = by_md5[e.md5]
                old_rec = bytes(orig_pkg[e.offset : e.offset + e.data_length])
                old_dsz, old_rcnt, old_csz, old_cdate = struct.unpack_from("<IIII", old_rec, 0)
                rtbl_end = PKG_HEADER_SIZE + old_rcnt * REMASTERED_ENTRY_SIZE
                rtbl = old_rec[PKG_HEADER_SIZE:rtbl_end]
                if old_csz == COMP_RAW_UNENCRYPTED:
                    old_tail = old_rec[rtbl_end + _align16(old_dsz) :]
                    enc, comp = False, False
                elif old_csz == COMP_RAW_ENCRYPTED:
                    old_tail = old_rec[rtbl_end + _align16(old_dsz) :]
                    enc, comp = True, False
                else:
                    old_tail = old_rec[rtbl_end + _align16(old_csz) :]
                    enc, comp = True, True
                packed, dlen, olen = pack_pkg_record(
                    new_data,
                    encrypted=enc,
                    compress=comp,
                    create_date=old_cdate,
                    remastered_count=old_rcnt,
                    remastered_table=rtbl,
                    remastered_tail=old_tail,
                )
                # Yeni kaydı PKG sonuna (16 bayt hizalı) ekle
                if len(orig_pkg) % 16 != 0:
                    orig_pkg.extend(b"\x00" * (16 - (len(orig_pkg) % 16)))
                new_off = len(orig_pkg)
                orig_pkg.extend(packed)
                new_entries.append(HedEntry(md5=e.md5, offset=new_off, data_length=dlen, original_length=olen))

            # Arşivde daha önce olmayan yeni üyeler varsa ekle
            for md5, new_data in by_md5.items():
                if md5 in seen:
                    continue
                packed, dlen, olen = pack_pkg_record(new_data, encrypted=False, compress=False)
                if len(orig_pkg) % 16 != 0:
                    orig_pkg.extend(b"\x00" * (16 - (len(orig_pkg) % 16)))
                new_off = len(orig_pkg)
                orig_pkg.extend(packed)
                new_entries.append(HedEntry(md5=md5, offset=new_off, data_length=dlen, original_length=olen))

            outputs[hed_path] = build_hed(new_entries)
            outputs[pkg_path] = bytes(orig_pkg)
        return outputs
