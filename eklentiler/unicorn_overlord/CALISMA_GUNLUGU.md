# Çalışma Günlüğü — unicorn_overlord

## Şimdiki durum
Düzeltilmiş CPK TOC (ASCII alfabetik, `ID=0..56`) ve güncel `Unicorn Overlord.nxproj` ile yeni LayeredFS modu (`<oyun klasörü>/Unicorn_Overlord_TR_Mod/`) üretildi ve yeniden açılarak doğrulandı (**yeni sürüm cihazda henüz denenmedi**).

## Sıradaki adım
1. Kullanıcının yeni `Unicorn_Overlord_TR_Mod/atmosphere` klasörünü Switch/emülatörde deneyip 10 yamalı Türkçe fontun (`ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü`), başlık menüsünün (`Yeni Oyun`, `Oyunu Yükle`) ve `UcSysMsg.fms` sol menü/sekme metinlerinin düzgün göründüğünü doğrulaması.

## Yapılanlar
1. **Teşhis & Font taraması:** `arac teshis` (7 CPK, 217 FMSB, TitleID `010069401ADB8000` v0 + v262144) ve `arac font` (genel taramada okunabilen font yok; `Font_4K/*.ftx` özel NVN BC4 biçiminde).
2. **FTEX/NVN biçimi çözüldü:** `FTEX` → `FTX0` → `.tex` (format `0x49` = BC4, `0x4D` = BC7, Tegra X1 Block-Linear GOB swizzle).
3. **Font analizi & 10 Latin font yaması:** `Font_4K/` içindeki 10 Latin fontun (4 aile + kalın/büyük sürümler) ortak 167 karakterlik Batı Avrupa ızgarasını paylaştığı, `ç Ç ö Ö ü Ü â Â î Î û Û`'nin yerleşik olduğu, eksik 6 harfin (`İ ı Ğ ğ Ş ş`) US `.fms`'te 0 kez geçen 6 ortak yuvaya (`Ì ì Ò ò È ë`) sürüm-bağımsız olarak yazılabileceği doğrulandı. Yerel önizleme şeridi (`font_preview_v2.png`) ile 5 temel font ailesinin tamamı gözle doğrulandı.
4. **Eklenti yazıldı (`eklentiler/unicorn_overlord/`):** `ftex.py`, `cpk_ext.py`, `fmsb.py`, `font.py`, `resim.py`, `plugin.py`, `tests/test_unicorn_overlord.py`. `nxceviri/` altına hiçbir dosya yazılmadı.
5. **Doğrulama:**
   - `python -m pytest -q eklentiler/unicorn_overlord/tests/test_unicorn_overlord.py` → 3 passed.
   - `python -m nxceviri.arac eklentiler` → `[TAMAM] unicorn_overlord 0.1.0`, içe aktarma bulgusu yok.
   - `python -m nxceviri.arac dogrula fmsb <base> <update>` → 217 dosya sınandı, 217 geçti, 0 kaldı.
6. **Grafik ayıklama:** 35 FTEX dosyasının (14 `Help/*.ftx` + 21 `GUI/*.ftx`) toplam 158 sayfası `<oyun klasörü>/grafik_temizleme/orijinal/` tek düz klasörüne PNG çıkarıldı ve `<oyun klasörü>/grafik_temizleme/GRAFIK_NOTASYONU.md` yazıldı.

## Karşılaşılan engeller ve çözümleri
- Tegra GOB içi bit sırası ilk denemede 4×4 blokları kaydırdı; `((ly & 6) << 5) | ((ly & 1) << 4)` + `((x16 & 2) << 7) + ((x16 & 1) << 5)` ile düzeltildi.
- `AiramFont` `ğ` ve `AlbertusNovaFont_L` `İ` aksanları kenardaki 1-2 px komşu taşmasından kaydı; `_ink_bbox` kenar marjı ve yoğun bileşen seçimiyle sıfır kaymaya çekildi.
- Yerleşik `CpkFile.rebuild` yeni üye eklemiyordu; `cpk_ext.py` ile `@UTF` TOC yeniden kurulumu yazıldı.

## Denenip işe yaramayanlar
- `main` NSO içinde `U+1E9E` / `ÂÊÎÔÛ` karakter tablosu araması: doğrudan düz Unicode dizisi bulunmadı; ExeFS yaması yerine 10 Latin fontta ortak ve US metinde 0 kez geçen 6 Latin-1 yuvasını (`Ì ì Ò ò È ë`) kullanmak hem tüm 10 fontu kapsadı hem de sürüm-bağımsız oldu.

## Eklenti dışındaki betikler ve dosyalar
- Yok (tüm geçici scratch dosyaları iş sonunda temizlendi).

## Cihaz sonuçları
- **Tur 1 (`album/`, 23 ekran görüntüsü, 2026-12-22):**
  - Belirti: `İ ı Ğ ğ Ş ş` yerine `Ì ì Ò ò È ë` göründü; sol menü/sekmeler/lider etkisi boş (`-`, `--`, `.`) çıktı; başlık menüsü İngilizce (`New Game`, `Load Game`, `Option`…) kaldı.
  - Kök neden: `cpk_ext.py` yeni `Font_4K/*.ftx` üyelerini TOC'un en sonuna eklediği için oyunun ASCII alfabetik ikili araması bozuldu (`Font_4K/*` ve `MsgSheet/UcSysMsg.fms` bulunamayıp orijinal fontlara ve Japonca `UcSysMsg.fms`'e düştü).
  - Düzeltme: `cpk_ext.py` tüm TOC satırlarını `(DirName, FileName)` ASCII alfabetik sıraya dizecek ve `ID=0..N-1` atayacak şekilde düzeltildi; `tests/test_unicorn_overlord.py` güncellendi (3/3 geçti). Yeni mod henüz üretilmedi.
  - `WIN`, `Critical`, `Guard`, `Now Loading`: `GUI/Interface.ftx` `p16` & `p25` harf sprite'larından `GUI/Interface.mbs` (`FMBS`, 5,29 MB) ile harf harf dizildiği doğrulandı.
