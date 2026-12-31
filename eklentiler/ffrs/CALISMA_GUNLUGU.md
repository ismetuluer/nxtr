# Çalışma Günlüğü — ffrs

## Şimdiki durum
**Bitti (cihazda denenmedi).** `eklentiler/ffrs/` eklentisi tamamlandı; gerçek oyunda `dogrula` 37/37 geçti, 10 `SE-*.ufont` fontu yamalanıp doğrulandı ve yerel piksel önizlemesi üretildi, 57 görsel `grafik_temizleme/orijinal/` klasörüne çıkarıldı, 7/7 birim testi geçti.

## Sıradaki adım
Kullanıcının uygulamada (Oyunu Ekle → Metinleri Tara → İngilizce seç → Çevir → Kontrol Et → Dışa Aktar) küçük bir deneme modu (`FFRS-Switch_NXCeviri_P.pak`) üretip Switch cihazında/emülatörde doğrulaması.

## Yapılanlar
- `python -m nxceviri.arac teshis` → TitleID `0100606026F12000` (v0 + v131072 + 3 DLC unlocker), UE5 (PAK v11 + IoStore v8, Oodle Kraken `0x06`, şifresiz).
- `python -m nxceviri.arac font` → yalnızca `LastResort.ttf` görüldü (Sonuç c); gerçek oyun fontları Oodle PAK içindeki 10 `SE-*.ufont` dosyasında bulundu.
- `eklentiler/ffrs/` oluşturuldu (`nxceviri/` altında hiçbir değişiklik yapılmadı):
  - `oodle.py`: saf Python Oodle Kraken (`0x06`) açıcısı (harici DLL gerektirmez).
  - `pak_oodle.py`: `FfrsPakArchive` (`ArchiveFormat`) — Oodle `.pak` okur, yalnızca değişen üyeleri sıkıştırmasız küçük `FFRS-Switch_NXCeviri_P.pak` (~4–6 MB) olarak yazar.
  - `locres.py`: Unreal `.locres` (sürüm 0–3) bayt korumalı okuma/yazma ve kontrol kodu (`{…}`, `<…>`…`</>`, `|plural(…)`) desteği.
  - `font.py`: 10 `SE-*.ufont` fontuna eksik `ğ Ğ ı İ ş Ş` gliflerini ekler, `TTFont` ile yeniden açıp doğrular ve yerel piksel önizlemesi üretir (`<oyun klasörü>/font_onizleme.png`, 203 KB).
  - `iostore.py` + `grafik.py`: IoStore v8 (`.utoc`/`.ucas`) okuyucu ve yama yazıcısı (`build_patch_iostore`); 52 `L10N/en/UI/Textures/` + 5 `T_Splash001..005` görselini `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG çıkarır, `turkce/` klasöründeki Türkçe PNG'leri (BGRA8 + `etcpak` BC7) geri kodlayıp `FFRS-Switch_NXCeviri_P.utoc` + `FFRS-Switch_NXCeviri_P.ucas` olarak moda ekler.
  - `locres.py`: `paired_code` içindeki `markup.tag_pair(code.raw)` çağrısı düzeltildi.
  - `plugin.py`: tüm kancaları (`archive_formats`, `derived_files`, `graphics`, `font_support`, `unsupported_letters = ""`, `path_language`, `movable_code`, `paired_code`) birleştirir.
  - `tests/test_ffrs.py`: elle üretilmiş örneklerle 7 birim/round-trip testi (7/7 geçti).
- `python -m nxceviri.arac eklentiler`: `[TAMAM] ffrs 0.1.0`, `İçe aktarma:` bulgusu yok.
- `python -m nxceviri.arac dogrula ffrs`: İlk turda 37/37 geçti; ardından `plugin.py` `detect` yalnızca `/localization/game/` altındaki `.locres` dosyalarını alacak şekilde daraltıldı (`Engine/` ve `DebugMenu/` kapsam dışı bırakıldı) ve ders oyun adı vermeden `docs/formats/unreal.md`'ye eklendi.

## Engeller ve çözümleri
- Oodle Kraken sıkıştırması nedeniyle yerleşik `.pak` okuyucusu `.locres` ve `.ufont` dosyalarını açamıyordu → `oodle.py` + `pak_oodle.py` ile çözüldü.
- `GameFileStorage` adı `nxceviri.core.formats.base` içinde yoktu → `pak_oodle.py` içinde yerel `Protocol` ile çözüldü.
- Ortamda `pytest`/`ruff`/`mypy` dev paketleri kurulu değil → testler doğrudan `.venv\Scripts\python.exe` test çalıştırıcısıyla koşturulup 7/7 doğrulandı.

## Denenip işe yaramayanlar
- Yok.

## Eklenti dışındaki betikler ve dosyalar
- `<oyun klasörü>/font_onizleme.png` (yerel font piksel önizlemesi)
- `<oyun klasörü>/grafik_temizleme/orijinal/` (57 PNG) ve `turkce/` (hazır boş klasör)

## Cihaz sonuçları
- Henüz cihazda / emülatörde denenmedi.
