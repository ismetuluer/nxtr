# clannad — çalışma günlüğü

## Şimdiki durum

- Son güncelleme: 2026-12-24, Gemini
- Aşama: Bitti (metin + arşiv + font yaması teslim edildi ve doğrulandı; cihazda/emülatörde denenmedi)
- Çalışan / çalışmayan:
  - Çalışan: `SCRIPT.PAK` (218 betik + `_SYSTEM_MENU` = 219 dosya, ~104.098 İngilizce satır; `dogrula` 219/219 geçti), dosya-içi/dosyalar-arası atlama güncellemesi, ExeFS `main` IPS32 yaması (`CF38595316BAA425E792CE5CD122DFC6.ips` gerçek 1.0.7 `main` üzerinde doğrulandı), `FONT.PAK` 6 eksik Türkçe harf yaması (`ğ Ğ ı İ ş Ş`), ve 837 yazılı grafik çıkarma/geri yazma (`CZ0`/`CZ1`/`CZ3`/`PNG`).
  - Grafikler `<oyun klasörü>/grafik_temizleme/orijinal/` tek klasörüne ayıklandı (837 PNG).

## Sıradaki adım

1. Kullanıcı uygulamada CLANNAD'ı açıp (Base + Update 1.0.7) Metinleri Tara → birkaç başlangıç satırını çevir → Dışa Aktar yaparak modu cihazda/emülatörde dener.
2. Kullanıcı isterse ExeFS `main` sistem metinleri (IPS yaması) ve/veya grafik çevirisi (`grafik_temizleme/`) aynı `eklentiler/clannad/` eklentisine eklenir.

## Yapılanlar

- Cihazdaki açılış çökmesi (`01798112798_0100a3a00cc7e000.log`: `SWITCH.nss + 0x1121e8`, `User Break`) çözüldü: `CZ2` (`max_codes=260.000`) ve `CZ1`/`CZ3` (`max_codes=65.000`) LZW blok bölme düzeltmesi eklendi, `SCRIPT.PAK` 4-bayt hizalandı. 10/10 birim test, `ruff`, `mypy` geçti.
- Düzeltilmiş tam mod (`<oyun klasörü>/CLANNAD_TR_Mod`) ve hafif mod (`<oyun klasörü>/CLANNAD_TR_Mod_Hafif`, ~282 MB) üretilip tüm LZW blok sınırları doğrulandı.

- `D:\Nintendo\CLANNAD\CLANNAD.nxproj` (103.444 çevrilmiş satır, 0 hatalı satır) ve 823 değiştirilmiş Türkçe PNG ile tam Atmosphère Türkçe modu üretildi (`<oyun klasörü>/CLANNAD_TR_Mod`, 268.9 sn).
- Bağımsız doğrulama: `SCRIPT.PAK` 220/220 betik ve 40.752/40.752 atlama ofseti geçerli (0 hatalı); `FONT.PAK` 6 eksik Türkçe harf doğrulandı; 5 grafik PAK'ı geri okunarak doğrulandı; `CF38595316BAA425E792CE5CD122DFC6.ips` 194 Türkçe sistem dizgisi ve 238 gösterici (0 hatalı) doğrulandı.
- `pak.py` içinde `_verify_plugin_archives` için tek seferlik doğrulama eşlemesi eklendi (dosyalar-arası atlama ofsetleri güncellenirken NXTR dışa aktarma doğrulaması sorunsuz geçiyor).
- Uygulama tarayıcısındaki (`scanner.py`) "desteklenmeyen biçim" hatası giderildi: `plugin.detect` artık `SCRIPT.PAK>üye` yanında doğrudan `üye` adını da kabul ediyor; `pipeline.scan_sources` ile 219/219 dosya sıfır uyarıyla (`warnings=[]`) doğrulandı ve `%LOCALAPPDATA%\NXCeviri\eklentiler\clannad\plugin.py` güncellendi.

- ExeFS `main` 215 sistem/ayar metni (`eklentiler/clannad/exefs.py`, `exefs_specs.json`, `system_menu_en.json`) `SCRIPT.PAK>_SYSTEM_MENU` olarak çeviri tablosuna ve `exefs_patches` IPS32 üretimine bağlandı; gerçek CLANNAD 1.0.7 `main` üzerinde 11.859 bayt `CF38595316BAA425E792CE5CD122DFC6.ips` üretimi doğrulandı.
- Grafik modülü (`eklentiler/clannad/resim.py`, `graphic_targets.json`) eklendi (`CZ0`/`CZ1`/`CZ3`/`PNG` okuma ve geri yazma, `GraphicsSupport("grafik_temizleme", ...)`).
- 837 yazılı görsel tek klasöre (`<oyun klasörü>/grafik_temizleme/orijinal/`) ayıklandı (122.47 sn).
- `python -m pytest -q eklentiler/clannad/tests` → 9 passed; `ruff check` temiz; `mypy` temiz; `python -m nxceviri.arac dogrula clannad ...` → **219 dosya sınandı, 219 geçti, 0 kaldı**.

- `python -m nxceviri.arac teshis` → TitleID `0100A3A00CC7E000` (v0) + `0100A3A00CC7E800` (v458752 / 1.0.7), 23 dosya (19 `.PAK` + 4 `.webm`).
- `eklentiler/clannad/` içinde `pak.py`, `script.py`, `cz2.py`, `font.py`, `plugin.py` ve `tests/test_clannad.py` yazıldı; `nxceviri/` altına dokunulmadı.
- `python -m pytest -q eklentiler/clannad/tests` → 7 passed.
- `python -m ruff check eklentiler/clannad` → All checks passed.
- `python -m nxceviri.arac eklentiler` → `[TAMAM] clannad 0.1.0`, içe aktarma bulgusu yok.
- `python -m nxceviri.arac dogrula clannad "<base>" "<update>"` → **218 dosya sınandı, 218 geçti, 0 kaldı**.
- Gerçek `FONT.PAK` üzerinde `patch_font_pak` çalıştırıldı (107 sn): 12 tablo + 56 CZ2 atlası yamalandı, yeniden okunarak `ğ Ğ ı İ ş Ş` gliflerinin tümü doğrulandı.

## Engeller ve çözümler

- İlk `dogrula` çalıştırmasında `detect_script_head` 22 betik dosyasını kaçırdı (2./3. komut 64 baytı aştığı için) ve ardından 3 sistem tablosunu (`_BUILD_COUNT`, `_CGMODE`, `_VOICEOTHER`) yanlış tanıdı → `detect_script_head` ve `plugin.detect` düzeltildi, `dogrula` 218/218 geçti.
- `CZ2` sıkıştırmasında 1-bit bayraklı 15/18-bit LZW çözüldü ve yalnızca Block 0 yamalama yöntemiyle tüm 56 font atlası kayıpsız işlendi.

## Denenip işe yaramayanlar

- Standart 16-bit LZW `CZ2` bloklarında `code >= 32768` eşiğinde başarısız oldu; 15/18-bit bayraklı LZW ile çözüldü.

## Eklenti dışındaki betikler ve dosyalar

- Geçici analiz betikleri yalnızca ajan scratch klasöründe kaldı (`teshis-raporu.md` ve `inspect_*.py`).

## Cihaz sonuçları

- 2026-12-24: `IPS` silinince oyun açıldı (`SCRIPT.PAK`, `FONT.PAK` ve grafik PAK'ları sorunsuz çalışıyor). `IPS` içindeki `.data` çakışması (`0x212920..0x212aa0` global yapı alanı) `exefs.py::SAFE_CAVES` ile düzeltilip yeni `CF38595316BAA425E792CE5CD122DFC6.ips` her iki mod klasörüne yazıldı; yeni IPS henüz cihazda denenmedi.

## Açık sorular

- Kullanıcı ExeFS `main` içindeki ~229 ayar/sistem metnini (IPS) ve grafik arşivlerindeki (`PARTS.PAK`, `SYSCG.PAK` vb.) yazılı resimleri de aynı eklentiye ekletmek istiyor mu?

## 2026-12-24 (devir)
- Cihazda IPS olmadan mod acildi (Rusca IPS de cihazda calismadi; IPS suphelisi, sistem menusu Ingilizce kalir). Ekran goruntuleri: betik, grafik, font calisiyor.
- İ glifi: taban cizgisi sabit, nokta en uste, govde dikey kisaltilir (font.py). FONT.PAK yeniden uretildi (cihazda denenmedi).
- MANUAL.PAK (141 CZ1 sayfa, kilavuz) graphic_targets.json'a eklendi; orijinal/ klasorune MANUAL__620xx.png olarak cikarildi; ceviri bekleniyor.

- Ü/Ö 'gariplik' ttani: font.py y_off'u (isaretli bayt) yok sayiyordu; İ/Ğ artik oyunun Ü/Ö'sü gibi govde asagi + y_off yukari. Tam disa aktarma (MANUAL.PAK dahil, 69 sayfa) yapildi; IPS cihazda calismadigi icin moddan cikarildi. Cihazda denenmedi.

- KOK NEDEN BULUNDU: 0x212640..0x232640 araligi uint16_t sjis_to_utf16[65536] tablosudur; acilistaki 0x003090 dongusu ters tablo (reverse_table[u16]=i) kuruyor. Tek uzunluklu ASCII/UTF-8 dizgileri (orn. 'Alt\0' -> 0x0074='t', 'Secenek Konumu\0' -> 0x0075='u', 'Ses\0' -> 0x0073='s') ters tabloda ASCII harfleri ezip texture2d.vsbin / fill.vsbin yuklemesini bozuyordu (0x1121e8).
- COZUM: exefs.py UTF-8 dizgilerini 0x213000..0x21F000 icinde sonlandirici '\0' cift adrese gelecek sekilde hizaliyor (0 adet <0x0250 tasma) ve UTF-16LE uyarisini .ro icine yerinde (0x1e79cc) yaziyor. Final IPS uretildi (11.608 B, 431 kayit, bad_u16=0); cihazda denenmesi bekleniyor.


## 2026-12-25 (tamamlandi)
- IPS32 (cift-nul hizali + .ro yerinde UTF-16LE + sys:1ddd21 Varsayilanlar uyarisi + menu kisaltmalari) Switch'te dogrulandi.
- Eksik OTHCG 25707..25751 (Hayal Dunya 2, 45 kare) graphic_targets.json'a eklendi (toplam 936 grafik).
- Temiz OP00.webm uzerine 19 Turkce sarki sozu altyazisi basilip OP00_EN.webm (74,2 MB) ve OP00_EN_51.webm (87,2 MB) uretildi.
- 3,6 KB bagimsiz exefs/subsdk9 (nn::fs OpenFile/GetFileSize/ReadFile/CloseFile + NXDL delta) ile tam mod 2.545,5 MB -> 506,8 MB (%80,1 kuculme, SHA-256 birebir) olarak Switch'te calisti.
- Genellestirilmis dersler (.agents/skills + .claude/skills + docs/rehber/sorun-giderme.md) guncellendi.

