"""PC Türkçe yamasından (`SRSKHTR1` paketleyicisi) Switch `.nxproj` projesine çeviri aktarıcı.

Yalnızca standart kütüphane ve izinli `nxceviri` modüllerini kullanır.
Orijinal oyun dosyalarına ve PC yama dosyasına asla yazmaz (yalnızca okur).
"""

from __future__ import annotations

import sqlite3
import struct
import zlib
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from nxceviri.core.formats.base import FormatError
from nxceviri.core.translate import placeholders

from . import arsiv, ctd

SRSKHTR1_MAGIC = b"SRSKHTR1"

# Program 0 (Mare + SettingMenu) Switch'e özgü veya PC yamasında kontrol kodu bozulmuş 34 satırın
# Switch yer tutucularını (`⟦1⟧`..`⟦4⟧`) birebir koruyan doğrulanmış Türkçe karşılıkları.
SWITCH_OVERRIDES: dict[tuple[str, str], str] = {
    # --- 9 kontrol kodu düzeltmesi (PC yamasında kod kaybolmuş veya PC metni kullanılmış) ---
    (
        "Mare.hed>uk/ctd/ctmn000.ctd",
        "3400000D",
    ): "Sistem verileri oluşturuluyor...\nLütfen Nintendo Switch⟦1⟧\nkonsolunuzu kapatmayın.",
    (
        "Mare.hed>uk/message/en/event/hd/bin/cthd300.ctd",
        "02980000",
    ): (
        "⟦1⟧Roxas'ın görevinde ona eşlik eden\nLarxene, onun bir Keyblade kullanıcısı\n"
        "olmasından dolayı hoşnutsuz görünüyordu.\n\nRoxas'a Keyblade kullanmadan\n"
        "nasıl savaşacağını öğretti.\n\nKeyblade olmadan antrenman yaparak\n"
        "Roxas, bu silahın etkinliğini bir kez\ndaha fark etti, ancak neden yalnızca o\n"
        "kullanabiliyor sorusu daha da derinleşti."
    ),
    (
        "Mare.hed>uk/message/en/event/hd/bin/cthd300.ctd",
        "02A08001",
    ): "⟦1⟧Xion'dan garip bir şekilde ayrıldığından beri,\nRoxas görevlerden sonra\ndondurmasını yalnız yiyor.",
    (
        "Mare.hed>uk/message/en/event/hd/bin/cthd300.ctd",
        "02A10000",
    ): (
        "⟦1⟧Kaleye dönmeden önce,\nRoxas, sevdiği şeyleri korurken\nyaralanmış olan Beast'ı ve ona bakmak\n"
        "için orada bulunan Belle'i gördü.\n\nİkisi arasında aşk filizlenmişti.\n"
        "Xaldin, aşkın gücünün değersiz olduğunu\nilan etti. Roxas bu gücün ne olduğunu\n"
        "sordu, ancak Xaldin, kalbi olmayan bir\nNobody'ye bu kavramı açıklamanın anlamsız\n"
        "olduğunu söyleyerek oradan ayrıldı."
    ),
    (
        "Mare.hed>uk/message/en/event/hd/bin/cthd300.ctd",
        "02A48000",
    ): "⟦1⟧Xion olmadan günler geçti.\n\nAxel artık her zamanki yere\ngelmiyordu ve Roxas tek başına\noturup dondurmasını yiyordu.",
    (
        "Mare.hed>uk/message/en/event/hd/bin/cthd400.ctd",
        "02D1D601",
    ): (
        "⟦1⟧Sallandıkça uçup\nEeyore'un evine iner.\n\nEvinin enkazı arasında\n"
        "Eeyore'un kuyruğunu bulurlar ve\nbu da Eeyore'u çok mutlu eder."
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "00340604",
    ): "⟦1⟧Bu düğmeye zaten bir eylem atanmış.⟦2⟧",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "00348307",
    ): "⟦1⟧Bu eylem farklı bir tuşa atanamaz.⟦2⟧",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "00358206",
    ): "Sistem verileri oluşturuluyor...\nLütfen Nintendo Switch⟦1⟧\nkonsolunuzu kapatmayın.",
    # --- 25 Switch'e özgü satır (Switch / Switch 2 Bulut-İndirme kayıt dönüştürme ekranları) ---
    (
        "Mare.hed>uk/ctd/ctmn000.ctd",
        "34000014",
    ): "Sistem verileri oluşturuluyor...\nLütfen Nintendo Switch⟦1⟧ 2\nkonsolunuzu kapatmayın.",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "00358207",
    ): "Sistem verileri oluşturuluyor...\nLütfen Nintendo Switch⟦1⟧ 2\nkonsolunuzu kapatmayın.",
    ("SettingMenu.hed>uk/ctd/ct00100.ctd", "003B0000"): "Tamam",
    ("SettingMenu.hed>uk/ctd/ct00100.ctd", "003B0001"): "Evet",
    ("SettingMenu.hed>uk/ctd/ct00100.ctd", "003B0002"): "Hayır",
    ("SettingMenu.hed>uk/ctd/ct00100.ctd", "003B0003"): "Bulut",
    ("SettingMenu.hed>uk/ctd/ct00100.ctd", "003B0004"): "İndirme",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0100",
    ): (
        "\nİnternete bağlanılamadı.\nAşağıdaki oyun için kayıt verisi dönüştürülebilir:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n\n"
        "Kayıt verisini dönüştürmeden oynansın mı?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0101",
    ): (
        "\nİnternete bağlanılamadı.\nAşağıdaki oyunlar için kayıt verisi dönüştürülebilir:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n"
        "⟦3⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Download Version⟦4⟧\n\n"
        "Kayıt verisini dönüştürmeden oynansın mı?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0102",
    ): (
        "\nİnternete bağlanılamadı.\nAşağıdaki oyun için kayıt verisi dönüştürülebilir:\n\n"
        "⟦1⟧KINGDOM HEARTS HD 2.8 Final Chapter Prologue Cloud Version⟦2⟧\n\n"
        "Kayıt verisini dönüştürmeden oynansın mı?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0200",
    ): "\nLütfen internete bağlanın ve\ndevam etmek için ⟦1⟧Tamam⟦2⟧ seçeneğini seçin.",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0300",
    ): (
        "\n\nŞu oyun için kayıt verisi bulundu:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n\n"
        "Mevcut kayıt verisi dönüştürülüp bu oyunda kullanılabilir.\n"
        "Kayıt verisi şimdi dönüştürülsün mü?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0301",
    ): (
        "\n\nŞu oyun için kayıt verisi bulundu:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Download Version⟦2⟧\n\n"
        "Mevcut kayıt verisi dönüştürülüp bu oyunda kullanılabilir.\n"
        "Kayıt verisi şimdi dönüştürülsün mü?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0302",
    ): (
        "\n\nŞu oyunlar için kayıt verisi bulundu:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n"
        "⟦3⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Download Version⟦4⟧\n\n"
        "Mevcut kayıt verisi dönüştürülüp bu oyunda kullanılabilir.\n"
        "Kayıt verisi şimdi dönüştürülsün mü?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0400",
    ): (
        "\n\nŞu oyun için kayıt verisi bulundu:\n\n"
        "⟦1⟧KINGDOM HEARTS HD 2.8 Final Chapter Prologue Cloud Version⟦2⟧\n\n"
        "Mevcut kayıt verisi dönüştürülüp bu oyunda kullanılabilir.\n"
        "Kayıt verisi şimdi dönüştürülsün mü?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0500",
    ): "\nKayıt verisi dönüştürülüyor...\nLütfen Nintendo Switch⟦1⟧\nkonsolunuzu kapatmayın.",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0501",
    ): "\nKayıt verisi dönüştürülüyor...\nLütfen Nintendo Switch⟦1⟧ 2\nkonsolunuzu kapatmayın.",
    ("SettingMenu.hed>uk/ctd/ct00100.ctd", "003B0502"): "Dönüştürülüyor...",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0600",
    ): (
        "\n⟦1⟧Kayıt verisi dönüştürülemedi.⟦2⟧\n\n"
        "Kayıt verisini dönüştürmeden önce lütfen internet\nbağlantınızın kararlı olduğundan emin olun.\n\n"
        "Tekrar denensin mi?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0601",
    ): (
        "\n⟦1⟧Kayıt verisi dönüştürülemedi.⟦2⟧\n\n"
        "Orijinal kayıt verisi bozulmuş olabilir.\nVeri dönüştürülemeyebilir.\n\n"
        "Tekrar denensin mi?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0700",
    ): "\nKayıt verisi dönüştürme tamamlandı.\nOyun şimdi yeniden başlatılacak.",
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0800",
    ): (
        "Dönüştürülecek kayıt verisini seçin.\n\n[Bulut]\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n\n[İndirme]\n"
        "⟦3⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Download Version⟦4⟧"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0900",
    ): (
        "\nAşağıdaki oyun için kayıt verisi dönüştürülebilir:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n\n"
        "Kayıt verisini dönüştürmeden oynansın mı?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0901",
    ): (
        "\nAşağıdaki oyunlar için kayıt verisi dönüştürülebilir:\n\n"
        "⟦1⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Cloud Version⟦2⟧\n"
        "⟦3⟧KINGDOM HEARTS - HD 1.5+2.5 ReMIX - Download Version⟦4⟧\n\n"
        "Kayıt verisini dönüştürmeden oynansın mı?"
    ),
    (
        "SettingMenu.hed>uk/ctd/ct00100.ctd",
        "003B0902",
    ): (
        "\nAşağıdaki oyun için kayıt verisi dönüştürülebilir:\n\n"
        "⟦1⟧KINGDOM HEARTS HD 2.8 Final Chapter Prologue Cloud Version⟦2⟧\n\n"
        "Kayıt verisini dönüştürmeden oynansın mı?"
    ),
}


def _find_overlay_offset(exe_path: Path) -> int:
    with open(exe_path, "rb") as f:
        head = f.read(4096)
        pe_off = struct.unpack_from("<I", head, 0x3C)[0]
        n_sec = struct.unpack_from("<H", head, pe_off + 6)[0]
        opt_sz = struct.unpack_from("<H", head, pe_off + 20)[0]
        sec_off = pe_off + 24 + opt_sz
        max_end = 0
        for i in range(n_sec):
            off = sec_off + i * 40
            raw_sz, raw_ptr = struct.unpack_from("<II", head, off + 16)
            max_end = max(max_end, raw_ptr + raw_sz)
        f.seek(max_end)
        if f.read(8) != SRSKHTR1_MAGIC:
            raise FormatError("PC yama dosyasında SRSKHTR1 imzası bulunamadı.")
        return max_end


def iter_pc_patch_packages(exe_path: Path, only: set[str] | None = None) -> Iterator[tuple[str, dict[bytes, bytes]]]:
    """PC yama kurucusundan `(paket_adi, {md5: ham_pkg_kaydi})` üretir."""
    ov = _find_overlay_offset(exe_path)
    with open(exe_path, "rb") as f:
        f.seek(ov + 8)
        meta_sz, = struct.unpack("<Q", f.read(8))
        meta = f.read(meta_sz)
        pos = 0
        n1, = struct.unpack_from("<H", meta, pos)
        pos += 2 + n1
        n2, = struct.unpack_from("<H", meta, pos)
        pos += 2 + n2
        pkg_cnt, = struct.unpack_from("<I", meta, pos)
        pos += 4
        for _ in range(pkg_cnt):
            nl, = struct.unpack_from("<H", meta, pos)
            pos += 2
            name = meta[pos : pos + nl].decode("utf-8")
            pos += nl
            pos += 1  # flag
            orig_pkg, _new_pkg = struct.unpack_from("<QQ", meta, pos)
            pos += 16
            hed1_sz, = struct.unpack_from("<I", meta, pos)
            pos += 4
            hed1 = meta[pos : pos + hed1_sz]
            pos += hed1_sz
            hed2_sz, = struct.unpack_from("<I", meta, pos)
            pos += 4
            hed2 = meta[pos : pos + hed2_sz]
            pos += hed2_sz
            pos += 28
            doff, dlen = struct.unpack_from("<QQ", meta, pos)
            pos += 16
            if only is not None and name not in only:
                continue
            e1 = {hed1[i : i + 16]: struct.unpack_from("<QII", hed1, i + 16) for i in range(0, len(hed1), 32)}
            e2 = {hed2[i : i + 16]: struct.unpack_from("<QII", hed2, i + 16) for i in range(0, len(hed2), 32)}
            chg = {k: v for k, v in e2.items() if e1.get(k) != v}
            f.seek(ov + doff)
            payload = zlib.decompress(f.read(dlen))
            recs = {md5: payload[off - orig_pkg : off - orig_pkg + dsz] for md5, (off, dsz, _osz) in chg.items()}
            yield name, recs


def import_program0_to_nxproj(nxproj_path: Path, pc_exe_path: Path) -> dict[str, int]:
    """Program 0 (`Mare` + `SettingMenu`) PC Türkçe çevirilerini ve Switch düzeltmelerini `.nxproj`'a yazar."""
    pc_tr: dict[str, dict[str, str]] = {}
    for pkg_name, recs in iter_pc_patch_packages(pc_exe_path, only={"Mare", "SettingMenu"}):
        for md5, raw_rec in recs.items():
            data, _, _, _ = arsiv.unpack_pkg_record(raw_rec)
            if ctd.is_ctd(data):
                known = arsiv.KNOWN_PATHS.get(md5, md5.hex() + ".ctd")
                pc_tr[f"{pkg_name}.hed>{known}"] = {e.key: e.source for e in ctd.extract_ctd(data)}

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    stats = {"from_pc": 0, "from_override": 0, "skipped": 0, "errors": 0}

    con = sqlite3.connect(nxproj_path)
    try:
        cur = con.cursor()
        rows = cur.execute(
            "SELECT e.id, f.path, e.key, e.source FROM text_entries e JOIN text_files f ON e.file_id = f.id"
        ).fetchall()
        updates: list[tuple[str, str, str, int]] = []
        for eid, fpath, key, src in rows:
            override = SWITCH_OVERRIDES.get((fpath, key))
            if override is not None:
                if placeholders.problems(src, override):
                    stats["errors"] += 1
                    continue
                updates.append((override, "redacted", now, eid))
                stats["from_override"] += 1
                continue
            tr = pc_tr.get(fpath, {}).get(key)
            if tr is None:
                stats["skipped"] += 1
                continue
            if placeholders.problems(src, tr):
                stats["errors"] += 1
                continue
            updates.append((tr, "redacted", now, eid))
            stats["from_pc"] += 1

        with con:
            cur.executemany(
                "UPDATE text_entries SET translation = ?, status = ?, updated_at = ? WHERE id = ?",
                updates,
            )
            cur.execute("UPDATE project SET updated_at = ? WHERE id = 1", (now,))
    finally:
        con.close()
    return stats
