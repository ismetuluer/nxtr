# Çalışma Günlüğü — american_fugitive

## Şimdiki Durum
**PC Türkçe yama aktarıldı (cihazda/emülatörde denenmedi).** `American Fugitive.nxproj` içine 5.095 Switch satırı ve PC yamasından 4.564 Türkçe çeviri aktarıldı (4.373 onaylandı, 191 hatalı etiket farkı, 531 çevrilmedi).

## Sıradaki Adım
- Kullanıcı NXTR'de `American Fugitive.nxproj` dosyasını açıp `Kontrol Et` sekmesinde 191 etiket farkına bakabilir ve `Fontları Tara` ile yerleşik font yamasını açıp modu dışa aktarabilir.
- Mod üretildikten sonra cihazda/emülatörde denenecek.

## Yapılanlar
- `python -m nxceviri.arac teshis`: Unity motoru (`010002B00C534000` v0 + `010002B00C534800` v589824), 571 dosya.
- `python -m nxceviri.arac font`: Sonuç (b) — yerleşik font yaması eksik `ğ ı İ ş Ğ Ş` harflerini ekleyebilir.
- `python -m nxceviri.arac dogrula unity`: 283 dosyada 0 girdi.
- `python -m nxceviri.arac ara "Redrock"`: Metinlerin `Data/resources.assets` içindeki `I2Languages` (`path_id=2889`, 5.120 terim, 12 sütun) nesnesinde olduğu bulundu.
- `eklentiler/american_fugitive/` oluşturuldu: `eklenti.toml`, `i2.py`, `plugin.py`, `tests/test_american_fugitive.py`, `NOT.md`.
- `python -m pytest -q eklentiler\american_fugitive\tests`: 9 passed (1.77s).
- `.venv\Scripts\python.exe -m nxceviri.arac eklentiler`: `[TAMAM] american_fugitive 0.1.0`, içe aktarma bulgusu yok.
- `.venv\Scripts\python.exe -m nxceviri.arac dogrula american_fugitive`: `GEÇTİ Data/resources.assets (5,095 girdi)` — 1 sınandı, 1 geçti, 0 kaldı.
- UI yazılı dokuların tamamı tek düz klasöre çıkarıldı: `grafik_temizleme/orijinal/` (29 PNG + `OKU.md`) ve `grafik_temizleme/turkce/` hazırlandı.

## Engeller ve Çözümleri
- Yerleşik `unity` eklentisi `I2Languages` nesnesini okumadı: `TermData` alanında `Description` + `Flags` + `Languages_Touch` sırası ve `mLanguages`'ta boş kodlu sütunlar (`Description`, `简体中文`) nedeniyle. Eklentide özel `i2.py` modülüyle çözüldü.

## Denenip İşe Yaramayanlar
- Yerleşik `unity` eklentisi: 0 satır.

## Eklenti Dışındaki Betikler ve Dosyalar
- Yok.

## Cihaz Sonuçları
- İlk denemede (`NXTR.exe` PyInstaller derlemesiyle üretilen modda) Türkçe harfler görünmedi: `NXTR - Bilgi.txt` içinde 16 TMP SDF fontunun tamamı `atlas okunamadı (PyInstallerImportError)` nedeniyle atlanmıştı.
- Kaynak Python ortamı (`.venv`) ile 4 font paketi (`latin`, `frontend_data`, `game_data`, `area1_..._splash_data`) yamalanıp doğrudan `American Fugitive Türkçe` mod klasörüne yazıldı ve 12 ana Latin TMP SDF fontunun tamamında 12 Türkçe harfin varlığı yeniden okunarak doğrulandı. Kullanıcı cihazda yeniden deneyecek.
