# CALISMA_GUNLUGU.md — layton_nwos

## Şimdiki Durum
- **Durum:** Bitti (cihazda/emülatörde henüz denenmedi). Eklenti, 9/9 birim testi, `dogrula` (11.580 girdi), 8/8 Switch font yaması + yerel piksel önizlemesi, **122** Türkçe görsel (124/124 dosyadan değişenler), 11.575/11.580 satırlı `.nxproj` ve güncellenmiş Atmosphère LayeredFS mod çıktısı (3 dosya, geri okuma doğrulaması geçti) tamamlandı.
- **Sıradaki adım:** Kullanıcının üretilen LayeredFS modunu cihazda/emülatörde denemesi; isterse reddedilen 5 satırı (`2363`, `2366`, `11123`, `12123`, `15126`) `.nxproj` üzerinden elle Türkçeleştirmesi.

## Yapılanlar
1. Teşhis (`teshis`) ve font taraması (`arac font`) yapıldı: UE5 PAK v12 + IoStore v8 (Oodle Kraken, şifresiz), TitleID `01007E301AA90000` (Base v0 + Update v131072 / v1.0.2).
2. 4 katman bağımsız tarandı: `DA_TextMaster.uasset` (12.647 kayıt, 11.580 dolu `en_US`), `BP_Quiz1920Stage.uasset` (2 bayt harf kutusu), ExeFS `main` (oyun içi kullanıcı dizgisi yok), 124 yazılı UI/Tutorial görseli, 8 CFF/OTF oyun fontu (`ğ İ ş Ğ Ş` eksik).
3. `eklentiler/layton_nwos/` eklentisi (`oodle.py`, `iostore.py`, `pak_v12.py`, `textmaster.py`, `font.py`, `grafik.py`, `plugin.py`) ve 8 sentetik birim testi (`tests/test_layton_nwos.py`) yazıldı; `nxceviri/` altına dokunulmadı.
4. `python -m pytest -q eklentiler/layton_nwos/tests` → **8 passed**; `python -m nxceviri.arac dogrula layton_nwos ...` → **GEÇTİ (11,580 girdi)**; `python -m nxceviri.arac eklentiler` → **[TAMAM]**, içe aktarma bulgusu yok.
5. 8/8 Switch `.ufont` dosyası yamalandı (`+ğİşĞŞ`), yeniden okunup doğrulandı ve `font_onizleme.png` yerel piksel önizlemesi gözle doğrulandı.
6. `grafik_temizleme/orijinal/` içine 124 Switch görseli çıkarıldı; PC TR yamasındaki 33/33 Türkçe görsel Switch boyutlarına eşleştirilerek `grafik_temizleme/turkce/` klasörüne aktarıldı.
7. Temiz `.nxproj` oluşturuldu ve PC TR yamasından 11.575/11.580 satır kayıpsız aktarıldı (5 satır kontrol kodu uyuşmazlığından reddedildi, 0 Switch-özel yeni satır).

## Engeller ve Çözümleri
- **PAK v12 ve 9.2 GB `.ucas` belleğe alma riski:** Hem `LaytonIoStoreArchive` (`.utoc`) hem `LaytonPakArchive` (`.pak`) `ArchiveFormat` olarak tanımlandı; `derived_files` yalnızca `read(f"{arşiv}>{üye}")` üzerinden tek tek üyeleri okuduğu için ne 1.09 GB `.pak` ne de 9.22 GB `.ucas` belleğe alınıyor.
- **PC vs Switch doku çözünürlüğü farkı:** 13 UI dokusu Switch'te 1/2 çözünürlükte; `grafik.py` tüm Türkçe PNG'leri Switch'in orijinal boyutuna `LANCZOS` ile ölçekleyip Switch'in kendi piksel biçimine (`PF_DXT5`/`PF_BC7`/`PF_B8G8R8A8`) yeniden kodluyor.

## Denenip İşe Yaramayanlar
- İlk denemede `.ufont` doğrudan `TTFont`'a verilince `bad sfntVersion` verdi; 4 bayt `<I` uzunluk başlığı ve dosya sonundaki ek baytlar (`0/4/20/2779 B`) `unwrap_ufont`/`wrap_ufont` ile çözüldü.

## Eklenti Dışındaki Betikler ve Dosyalar
- Geçici keşif ve aktarım betikleri oturumun scratch klasöründedir; eklenti (`eklentiler/layton_nwos/`) tamamen bağımsızdır ve NXTR arayüzünden doğrudan çalışır.

## Cihaz Sonuçları
- Henüz cihazda/emülatörde denenmedi.
