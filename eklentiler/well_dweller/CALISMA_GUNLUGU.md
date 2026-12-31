# Çalışma Günlüğü — `well_dweller`

## Şimdiki durum
- **Durum:** Tamamlandı (cihazda/emülatörde denenmedi).
- **Tamamlananlar:** 4 katmanlı bağımsız tarama, `eklentiler/well_dweller/` eklentisi (metin + 5 Latin font yaması + 13 yazılı görsel çıkarma/gömme), 8/8 sentetik birim testi, gerçek oyun üzerinde `dogrula` (`1,493 girdi GEÇTİ`), gerçek `game.win` üzerinde 100% işaretçi bütünlük testi + piksel font önizlemesi, `<oyun klasörü>/WellDweller.nxproj` kurulumu ve PC Türkçe yamasından 1.493/1.493 kayıpsız çeviri aktarımı, uçtan uca LayeredFS dışa aktarma doğrulaması.
- **Sıradaki adım:** Kullanıcının (isteğe bağlı olarak `<oyun klasörü>/grafik_temizleme/turkce/` içine en azından `s_lang0.png` = `TÜRKÇE` görselini koyup) `<oyun klasörü>/WellDweller.nxproj` projesini NXTR'de açarak **5. Dışa Aktar** ile mod üretmesi ve Nintendo Switch / emülatörde doğrulaması.

## Yapılanlar (kronoloji)
1. **Teşhis ve ön inceleme:**
   - `python -m nxceviri.arac teshis` ve `font` çalıştırıldı (Base v0 `0100217023F6C000` + Update v1.0.3 `0100217023F6C800`).
   - 24 RomFS dosyası (599,9 MB), motor: GameMaker (YYC) + Scribble (`translations.ini` + `game.win`).
   - PC Türkçe yaması (`WellDweller_Turkce_Yama/paket/records.json`: 1.493 kayıt) teknik ipucu ve çeviri kaynağı olarak incelendi.
2. **4 katmanlı bağımsız tarama:**
   - Katman 1 (RomFS metin): `translations.ini` `[english]` 1.493 benzersiz anahtar (PC ile 1.493/1.493 birebir kaynak+anahtar eşleşmesi); `translations - Copy.ini` eski yedek; `game.win` `STRG` 43.451 dahili/oyun dizgesi tarandı.
   - Katman 2 (ExeFS): `rtld`, `sdk` (NintendoSDK 22.2.0), `subsdk0`, `subsdk1` LZ4 açılıp tarandı (0 oyun UI dizgesi). `main` NSO `flags=0xbf`, başlık `5A424943` (`ZBIC` — FW 22.0+ BIC-FSE Zstd) olduğu ve `nso.decompress`'in `LZ4BlockError: Error code: 9` verdiği komut çıktısıyla kanıtlandı.
   - Katman 3 (Grafikler): `game.win` içindeki 188 `TXTR` (187'si düz PNG) ve 2.013 `SPRT` taranıp temas sayfalarıyla görsel olarak incelendi; **13 yazılı sprite** tespit edildi (`s_lang0`, `s_book_covers_0..3`, `s_not_blank_ui_0/12/22/31`, `s_banner_sq1`, `s_wanted1`, `s_wanted2`, `s_logo`).
   - Katman 4 (Fontlar): 17 `FONT` kaydı çözüldü; 5 Latin font (`fnt_default`, `fnt_default2`, `fnt_default3`, `fnt_title`, `scribble_fallback_font`) tespit edildi, hepsinin kendi TPAG dikdörtgeninde boş alan bulunduğu doğrulandı.
3. **TDD ve eklenti geliştirme (`eklentiler/well_dweller/`):**
   - `eklenti-olustur well_dweller` ile iskelet kuruldu.
   - Önce sentetik `translations.ini` ve sentetik GameMaker `FORM` üreticili `tests/test_well_dweller.py` yazıldı ve 7/8 başarısızlık görüldü.
   - `eklenti.toml`, `gmwin.py`, `font.py`, `resim.py`, `plugin.py` yazıldı (`nxceviri/` altına dokunulmadı).
   - `pytest` **8 passed**, `ruff format` + `ruff check` temiz, `arac eklentiler` `[TAMAM]` (0 içe aktarma bulgusu), `arac dogrula well_dweller` **GEÇTİ translations.ini (1,493 girdi)**.
4. **Gerçek `game.win` font yaması, piksel önizlemesi ve grafik çıkarma:**
   - 13 yazılı sprite `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı, `turkce/` ve `OKU.md` oluşturuldu.
   - 244,75 MB gerçek `game.win` üzerinde 5 Latin font yamalandı (`+36.992 B`); 711 oda, tüm katmanlar, `SOND`, `SPRT`, `OBJT`, `STRG`, `TXTR`, `AUDO` işaretçileri %100 doğrulandı.
   - Yerel piksel önizlemesi (`<oyun klasörü>/font_preview.png`) üretilip gözle incelendi; Glass Antiqua breve kalınlığı `_measure_stroke_width` ile kalibre edilip yeniden doğrulandı.
5. **`.nxproj` kurulumu, PC çeviri aktarımı ve uçtan uca dışa aktarma:**
   - `<oyun klasörü>/WellDweller.nxproj` temiz Switch kaynaklarından kuruldu.
   - 1.493/1.493 satır `(dosya, anahtar)` eşleşmesiyle kayıpsız aktarıldı (`1.492` birebir, `1` izinli serbest kod sırası değişimi: `key=550` `$`↔`@`; `0` reddedilen; `0` çevrilmemiş).
   - NXTR `export_mod` uçtan uca çalıştırıldı: 2 dosya (`translations.ini` 0,98 MB + `game.win` 233,45 MB = toplam 234,43 MB), `rows_written=1493`, `rows_error=0`, `rejected_rows=0`.

## Karşılaşılan engeller ve çözümleri
- **`FONT` başlık ofseti (`tpag_ptr`):** İlk yazılan `gmwin.py` `tpag_ptr`'yi +32'den okuyunca sentetik testte `0x3F800000` (float 1.0) yakalandı -> +28 (ve `range_end` +24) olarak düzeltildi.
- **`SPRT[4]` boş yuva:** Gerçek `game.win`'de silinmiş sprite (`ptr == 0`) pointer audit'te yakalandı -> `p == 0` atlama eklendi.
- **ExeFS `main` `ZBIC` sıkıştırması:** SDK 22.2.0 `ZBIC` NSO sıkıştırması standart LZ4/Zstd ile açılamıyor ve `kinnay/zbic` GPL-2.0 -> `NOT.md`'de kanıtıyla belgelendi.

## Denenip işe yaramayanlar
- `nxceviri.core.container.nso.decompress` ve `zstandard.ZstdDecompressor` ile `main` NSO açma denemesi (`flags=0xbf`, `ZBIC` başlığı yüzünden başarısız).

## Eklenti dışındaki betikler ve dosyalar
- Eklenti dışında kalıcı betik bırakılmadı (tüm kod `eklentiler/well_dweller/` içindedir; geçici inceleme betikleri oturum scratch klasöründedir).
- Oyun klasöründeki çıktılar: `<oyun klasörü>/WellDweller.nxproj`, `<oyun klasörü>/font_preview.png`, `<oyun klasörü>/grafik_temizleme/orijinal/` (13 PNG) + `turkce/` + `OKU.md`.

## Cihaz sonuçları
- Henüz cihazda / emülatörde denenmedi.
