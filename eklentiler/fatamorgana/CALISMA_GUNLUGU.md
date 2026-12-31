# Çalışma Günlüğü — fatamorgana

- **Şimdiki durum:** Final eksiksiz küçültülmüş mod oluşturuldu (`<oyun klasörü>/Mod_Turkce_Atmosphere`, toplam **243.4 MB**; ham ~1.25 GB): 91,850 çeviri satırı + `Data/level2,3,5,7,8,9,12,13` sabit sahne UI yaması (`Ses / Konuşma / Metin / Sistem / Diğer / -Masumiyet İçin Ağıt- / -Reenkarnasyon- / VERİ YOK` vb.) + `Data/Managed/Metadata/global-metadata.dat` `ButtonCaption` + `NO DATA` yaması (10/10 tam: `Back→Geri`, `Another→Diğer`, `Scroll→Gezin`, `Hide→Gizle`, `Prev→Önceki`, `Next→Sonraki`, `Choose→Seç`, `Voice Save→Ses Kaydet`, `Playback→Oynat`, `NO DATA→VERİ YOK`) + Latin TMP SDF font yamaları + 159 Türkçe görsel (13 logolu `BG_mainmenu_*`, `FD_エンディング5B.png` ve Nano Banana `滅びゆく物語に2.png` dahil) + 19 `ChapterMenuData` bölüm özeti (`Data/sharedassets10.assets`) + 2 Türkçe altyazılı video (`MOV_intro.mp4` [YamaNX logolu, 60.16 MB], `MOV_introFD.mp4` [AAC sesli, 97.52 MB]) + `exefs/subsdk9` + `AADL` v1 `.delta` (`bgimage` 655.9 MB → 4.07 MB, `resources.assets` 40.9 MB → 24.45 MB, `lyrics_en` 50.2 MB → 28.14 MB). Tüm deltalar SHA-256 ve `UnityPy` geri okuma ile doğrulandı.
- **Sıradaki adım:** Kullanıcının son `Mod_Turkce_Atmosphere` paketini cihazda/emülatörde test etmesi.

## Cihaz sonuçları
- **2026-12-28 (kullanıcı bildirimi + `album/` ekran görüntüleri):** `Mod_Turkce_Atmosphere` (`exefs/subsdk9` + `tr_delta/*.delta` + `MOV_intro.mp4`) cihazda/emülatörde başarıyla açıldı; metinler, Türkçe fontlar (`Ayarlar`, `Müzik Sesi`, `Seslendirme Sırasında Müzik Sesini Kıs`, `Hayır/Evet`), 102 görsel ve `MOV_intro.mp4` altyazısı çalıştı. Eksik kalanlar (`sihen_1..9`, `MOV_introFD.mp4`, Ayarlar `Sound/Voice/Text/System`) tespit edildi.

## Yapılanlar
- `export_mod` ile `Mod_Turkce_Atmosphere` oluşturuldu: 91,850/92,051 satır yazıldı (184 çevrilmemiş, 17 satır biçim kuralı nedeniyle orijinal bırakıldı), 17 font yamalandı, 45 Türkçe görsel (`turkce/`) ilgili `.assets` ve `lyrics_en` paketlerine yazıldı.
- `kirikiri.py`: `Üç`/`×××...` gibi salt Türkçe/sembol satırların geri okunması (`_has_english`), aynı satırda `#L` + `#T` çakışması ve tag içi `"` için anahtarlı `FormatError` düzeltildi.
- `py -m pytest -q eklentiler/fatamorgana/tests`: 4/4 geçti.
- `eklentiler/fatamorgana/kirikiri.py` ve `plugin.py`: KiriKiri `.ks` (`ks_en`, 52 dosya) ve CSV (`SystemMessageData`, `ChapterMenuData`, `ConcertHallData*`) metin çıkarıcı/yazıcı yazıldı.
- `arac dogrula fatamorgana ...`: **3/3 GEÇTİ** (`Data/resources.assets`: 91,815 girdi; `Data/sharedassets10.assets`: 19 girdi; `Data/sharedassets9.assets`: 217 girdi; toplam 92,051 girdi).
- `eklentiler/fatamorgana/font.py`: `NotoSerif-* SDF` (`sharedassets0.assets`) ve `LibreBaskerville-*`, `MotoyaMinchoPro-*`, `MotoyaReisyoStd-*`, `OvertheRainbow`, `font_1_ant-kaku` (`resources.assets`) fontlarına eksik 6 Türkçe harf (`ğ Ğ ı İ ş Ş`) yamalandı; yerel piksel önizlemeleri (`font_onizleme_NotoSerif.png`, `font_onizleme_LibreBaskerville.png`) üretilip gözle doğrulandı.
- `eklentiler/fatamorgana/resim.py`: 106 yazılı görsel tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarıldı.
- `py -m pytest -q eklentiler/fatamorgana/tests`: **4 passed**.
- `arac eklentiler`: `[TAMAM] fatamorgana 0.1.0`, izinsiz içe aktarma yok.

## Engeller ve çözümleri
- UnityPy `env.file.save()` değişiklik yokken bile `.assets` başlığını yeniden yazdığı için round-trip bozuluyordu → değişiklik olmayan `TextAsset`lerde `data` aynen döndürüldü.
- `Alpha8` `tex.image` RGBA döndüğünden `A` kanalı alındı (`getchannel("A")`) ve `y0 = g.y` top-down koordinatı kullanıldı.

## Denenip işe yaramayanlar
- Yok.

## Eklenti dışındaki betikler ve dosyalar
- Konuşma `scratch/` klasöründe geçici keşif betikleri ve font piksel önizlemeleri (`font_onizleme_NotoSerif.png`, `font_onizleme_LibreBaskerville.png`) oluşturuldu.

## Cihaz sonuçları
- Cihazda/emülatörde henüz denenmedi.
