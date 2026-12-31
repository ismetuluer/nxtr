# Çalışma Günlüğü — `fft_ic`

- **Şimdiki durum:** Eklenti (`eklentiler/fft_ic/`) tamamlandı, birim testleri (7/7), `ruff check` ve gerçek Switch NSP `dogrula` (4.788/4.788 geçti, 0 kaldı) temiz geçti. PC `0004.en.pac` saf Python GDeflate çözücüyle kayıpsız açıldı; 2 reddedilen satır kontrol kodları korunarak düzeltildi ve PC'de ofseti 3 bayt kaymış `jobcommand.en.nxd` (`col+24`, 227 satır) da dahil edilerek toplam **25.264 / 27.908** satır `fft_ic_tr.nxproj` içine aktarıldı (`error: 0`). 148 Enhanced UI `.en.tex` dokusu `grafik_temizleme/orijinal/` klasörüne çıkarıldı.
- **Sıradaki adım:** Kullanıcının `fft_ic_tr.nxproj` dosyasını uygulamada açıp dışa aktararak (Atmosphère / emülatör) cihazda/emülatörde denemesi; isterse `grafik_temizleme/turkce/` altına Türkçe UI görsellerini eklemesi.

## Yapılanlar
1. `nxceviri.arac teshis` base + update v1.5.1 + 2 DLC üzerinde çalıştırıldı: 37.844 dosya, 12.4 GB, TitleID `010038B015560000` (v0 + v524288), DLC `010038B015561001` ve `010038B015561002` (her ikisi de 0 B `aoc.txt`).
2. `nxceviri.arac font` çalıştırıldı: genel tarama font bulamadı (sonuç c — özel `FNT ` + `TEX ` biçimi).
3. `FNT ` (15 dosya) ve `TEX ` (Switch NVN block-linear) çözüldü: 5 ana Latin fontun tamamında 18 Türkçe harfin (`ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â î û Â Î Û`) benzersiz SDF glif kimlikleriyle yerleşik olduğu doğrulandı; `ffto_bunyanpro-regular_font.tex` deswizzle edilerek yerel piksel önizlemesi üretildi ve görsel olarak doğrulandı.
4. `ExeFS main` (10.1 MB açılmış NSO) tarandı: 0 kullanıcıya görünen İngilizce sistem/uyarı dizgisi bulundu; tüm Nintendo Switch / TV / kayıt uyarılarının `ui.en.nxd` içinde olduğu doğrulandı.
5. `eklentiler/fft_ic/` eklentisi yazıldı (`eklenti.toml`, `tags.py`, `pzd.py`, `nxd.py`, `tex.py`, `plugin.py`, `tests/test_fft_ic.py`).
6. `python -m pytest -q eklentiler/fft_ic/tests` → **7 passed**.
7. `python -m ruff check eklentiler/fft_ic` → **All checks passed!**.
8. `nxceviri.arac dogrula fft_ic <base.nsp> <update.nsp>` → **Özet: 4,788 dosya sınandı, 4,788 geçti, 0 kaldı.** (İçe aktarma bulgusu yok).
9. `nxceviri.arac eklentiler` → `[TAMAM] fft_ic 0.1.0 — NXTR (tür: fft_ic, oyunlar: 010038B015560000, 010038B015560800)`.
10. PC yamasındaki `data/enhanced/0004.en.pac` saf Python DirectStorage GDeflate çözücüyle kayıpsız açıldı (4.191.916 B + 88.645 B = 4.280.561 B; 684/684 dosya).
11. Temiz Switch `<oyun klasörü>/fft_ic_tr.nxproj` projesi kuruldu ve PC çevirileri aktarıldı: **27.908** Switch satırından **25.035** satır kayıpsız aktarıldı, **2** satır kontrol kodu uyuşmazlığından reddedildi, **2.644** satır PC'de aynı/İngilizce kaldı, **227** satır Switch'e özel/eşleşmeyen anahtar olarak çevrilmemiş kaldı (`PLUGIN.inject` hatası: **0**).
12. `grafik_temizleme/orijinal/` klasörüne Enhanced UI `.en.tex` dokularının PNG çıkarımı başlatıldı.

## Engeller ve çözümleri
- İlk `arac font` çıktısı özel `FNT ` biçimini tanımadı → `FNT ` başlığı ve `TEX ` NVN block-linear yapısı doğrudan çözüldü; 18 Türkçe harfin tamamının yerleşik olduğu piksel önizlemesiyle kanıtlandı.
- GDeflate `t10` (`sym == 285`) ve `t03` (`bt == 0` / header refill) hataları → 32-lane 2-cycle state machine + `rall()` başlık yenilemeleri + DEFLATE64 `LEN_BASE[28]=3, LEN_EXTRA[28]=16` ile düzeltildi; 66/66 tile kayıpsız açıldı.
- PC `PACK` 2. blok ofset sıfırlaması → `off < prev_off` ile ikinci GDeflate akışına geçildi; 684/684 dosya hatasız okundu.

## Denenip işe yaramayanlar
- Tek-akışlı standart RFC 1951 DEFLATE (`zlib.decompress`) → PC `0004.en.pac` DirectStorage GDeflate (`04 FB`, 32-lane) kullandığı için çalışmadı.
- `LEN_BASE[28] = 258, LEN_EXTRA[28] = 0/8` → `sym == 285` içeren tile'larda `bad backref` verdi.

## Eklenti dışındaki betikler ve dosyalar
- Geçici inceleme/aktarım betikleri oturum `scratch/` klasöründedir (`gdeflate_exact.py`, `import_pc_to_nxproj.py`, `export_gfx.py`, `preview_font.py`).
- Çıktılar `<oyun klasörü>` altındadır: `fft_ic_tr.nxproj`, `grafik_temizleme/orijinal/` ve `grafik_temizleme/turkce/`.

## Cihaz sonuçları
- Henüz cihazda / emülatörde denenmedi.
