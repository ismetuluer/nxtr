# CALISMA_GUNLUGU.md — `doax3s`

## Şimdiki durum
- **Durum:** Tam %100 Türkçe Atmosphère modu (`mod_cikti_atmosphere`, **44.92 MB**) üretildi ve doğrulandı: **8.160 / 8.160 çeviri satırı** (`0 hata`, `0 uyarı`; 19 `message/usa/*.bin` + 2 `05/system/tss/*.tss` kayan duyuru şeridi), **3 düzeltilmiş G1N fontu** (`ı` temiz + `İ` noktalı + `ğ Ğ ş Ş`), **181 / 181 Türkçe PNG görsel** (ana + ikincil + 14 ek grafik + Prototip 3 açılış logosu).
- **Sıradaki adım:** `mod_cikti_atmosphere/atmosphere` klasörünü SD karta kopyalayıp cihazda son kontrolü yapmak (bu 44.92 MB sürüm henüz cihazda denenmedi).

## Cihaz sonuçları
- **Deneme 1:** "Now Loading" ekranında `User Break` (`game_common.nss + 0x3982e4`) çökmesi ve splash logosunun değişmemesi bildirildi.
  - **Neden 1 (çökme):** `btif` içinde `f5 = 0x0` (sıkıştırmasız) olan 6 `MES_*_USA.bin` dosyası `data_06.lnk` içine `is_comp = 1` (sıkıştırılmış) yazılmıştı → `arsiv.py` artık `f5 & 0x40000000` bayrağına birebir uyuyor (regresyon testi eklendi).
  - **Neden 2 (grafik):** `ninja_logo_1920x1080` iki ayrı KSLT'de duruyor (`ui/01_01_launch_screen/` + `ui/Texture/LAUNCH_TEXTURE/LAYOUT_NINJA_LOGO_1920X1080_KSLT.kslt`) → ikisi de yamalandı.
- **Deneme 2 (düzeltme sonrası):** Henüz cihazda denenmedi.

## Yapılanlar
1. **Teşhis & Envanter:** `python -m nxceviri.arac teshis` ve `font` çalıştırıldı; base (`01009CC00C97C000`, v0), update (`01009CC00C97C800`, v393216) ve 55 DLC bağımsız tarandı.
2. **4 Katmanlı Bağımsız Tarama:**
   - RomFS: 7 katman (`00`..`06`) `pkginfo`/`btif`/`data_XX.lnk` çözüldü; `message/usa/*.bin` 19 dosya (8.424 kayıt / 8.112 dolu satır, `MES_SYSTEM_USA.bin` katman `04`'te güncel); 55 DLC'de metin yok.
   - ExeFS `main`: UTF-8/UTF-16LE/UTF-32LE tarandı; kullanıcıya dönük İngilizce sistem dizgisi 0 (hepsi `MES_SYSTEM_USA.bin`'de).
   - Grafikler: KSLT (`TLSK3100`) BC3/DXT5 (`fmt=3`) ve RGBA8 (`fmt=0`) çözüldü; 40 `_ENG_` + 11 `COMMON` UI klasöründen 182 PNG `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı (17 numaralı seri, 0 boşluk).
   - Fontlar: G1N (`_N1G0000`) 4-bit bitmap çözüldü; `FOT_SEURATPRO_B/EB/JP.g1n` için eksik 5 Türkçe harf (`ğ Ğ İ ş Ş`) yamalandı ve yerel piksel önizlemeleri gözle doğrulandı.
3. **Eklenti Geliştirme:** `eklentiler/doax3s/` altında `arsiv.py`, `strpack.py`, `font.py`, `resim.py`, `plugin.py` ve `tests/test_doax3s.py` yazıldı; `nxceviri/` altına hiç dokunulmadı.
4. **Doğrulama:** `dogrula doax3s` 95/95 geçti, `arac eklentiler` `[TAMAM]` (0 içe aktarma bulgusu), 06/ overlay yeniden kurulum testi 9.26 MB ile %100 bayt-bayt doğrulandı.

## Karşılaşılan engeller ve çözümleri
- LNK zlib bloklarında `0x8000` sıkıştırma bayrağı ve 16 bayt blok hizalaması vardı → `hdr & 0x8000` ve `_align(pos + 4 + sz, 16)` ile tam çözüldü.
- G1N gliflerinde `stride = 21` yerine `stride = (w + 1) // 2` ve high-nibble-first düzeni vardı → PNG önizlemesiyle doğrulandı.
- İlk piksel önizlemesinde `İ` noktası gövdeye temas ediyordu → 3 px temiz boşluk bırakacak şekilde düzeltilip önizleme yeniden doğrulandı.
- `placeholders.problems()` yalnızca 2 argüman alıyor → `strpack.py` düzeltildi.

## Denenip işe yaramayanlar
- `00/data_00.lnk`'yi doğrudan yeniden yazmak 4.11 GB mod üreteceğinden tercih edilmedi; oyunun yerel `06/` katmanı kullanıldı.

## Cihaz sonuçları
- Henüz cihazda/emülatörde denenmedi.
