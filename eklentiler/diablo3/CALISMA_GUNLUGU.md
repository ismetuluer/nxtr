# Çalışma Günlüğü — `diablo3`

## Şimdiki durum
**Çökme düzeltildi, 399 satır onarıldı, logolar sağ alt köşeye taşındı ve tam Atmosphère modu yeniden üretildi (10,25 MB; yeni sürüm cihazda denenmedi).**
- Mod klasörü: `<oyun klasörü>/Diablo_III_TR_Mod_Atmosphere/` (`atmosphere/contents/01001B300B9BE000/romfs/Update/CPKs/Patch2_7_7.cpk`, **10,25 MB**).
- İçerik: **127.504 / 127.504** çeviri satırı (0 hata, 0 uyarı, 0 atlanan satır), 4 yamalı `.fnt` (orijinal `pt_off=0xd8` yerleşimiyle düzeltilmiş), sağ alt köşeye yerleştirilmiş 2 YamaNX/mechastyler logolu `.tex`.

## Sıradaki adım
1. Kullanıcı güncellenmiş `Diablo_III_TR_Mod_Atmosphere/atmosphere/` klasörünü SD karta kopyalayıp cihazda açılış, ana menü (sağ alt logo + Türkçe metinler + `İ Ğ Ş`) ve oyun içi ekranları test edecek.

## Cihaz sonuçları
- **Deneme 1 (`01798317426_01001b300b9be000.log`):** Açılışta `SNOFilesAsyncThread` içinde `DiabloIIINX64r.nss + 0x2761e4` adresinde `Data Abort` (Fault `0x0`, `x28 - x23 = 0x4a6360` = `ExocetLight.fnt` `pt_off`). Neden: `fnt.py` yeni sayfa/glif tablolarını dosya sonuna eklemişti. Düzeltildi: tüm meta tablolar orijinal başlangıç yerleşiminde (`pt_off = 0xd8`), XTX verileri arkada.
- **Deneme 2:** Bekleniyor.

## Yapılanlar
- `arac teshis` çalıştırıldı: TitleID `01001B300B9BE000` (v0 + v1441792 + 3 DLC), 40 dosya (37 `.cpk` + 3 `.data`), 16.0 GB.
- `arac font` çalıştırıldı: Genel taramada 0 font (fontlar CPK içi SNO v76 `.fnt`).
- `main` NSO açılıp incelendi: `0x76089c` / `0x761280` CPK v7 okuyucu makine kodundan 4 bit-packed tablo (`t1, t2, t3, t4`) ve 16 KB sayfa düzeni %100 çözüldü; tüm 37 CPK'da doğrulandı.
- 4 katmanlı bağımsız envanter tamamlandı:
  1. RomFS metinleri: `CPKs/CoreCommon.cpk` içinde 5.558 `.stl|enUS` (127.932 satır).
  2. ExeFS `main`: 3 kullanıcıya dönük sabit dizgi (`File Corrupt`, `Host loading`, `Error text not found (please report)`).
  3. Grafikler: 20 yazılı/logo/gösterge `.tex` dosyası `DFvN` (XTX) çözücüyle `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı.
  4. Fontlar: 4 ana Latin `.fnt` (52 boyut) incelendi; 15 harf yerleşik, 3 harf (`İ Ğ Ş`) eksik. `fnt.py` ile yamalandı, yeniden okunup 18/18 doğrulandı, yerel piksel önizlemesi (`grafik_temizleme/font_onizleme.png`) gözle kontrol edildi.
- Eklenti modülleri yazıldı (`eklentiler/diablo3/`): `cpk.py`, `stl.py`, `xtx.py`, `fnt.py`, `tex.py`, `exefs.py`, `plugin.py`, `tests/test_diablo3.py`.
- `pytest eklentiler/diablo3/tests/test_diablo3.py` → 8/8 geçti.
- `arac eklentiler` → `[TAMAM] diablo3 0.1.0`, içe aktarma bulgusu yok.
- `arac dogrula diablo3` → **5.558 dosya sınandı, 5.558 geçti, 0 kaldı**.
- `git status --porcelain nxceviri/` → boş.

## Engeller ve çözümleri
- Büyük `.fnt` dosyalarında `zlib.decompress` `Error -5` verdi → 16 KB sayfa sınırında `Z_SYNC_FLUSH` kullanıldığı tespit edildi, `zlib.decompressobj().decompress()` ile çözüldü.
- `fnt.py` `_GlyphRec.pack` 22 bayt yazıyordu (`BB` yerine `HH` olmalıydı) → 24 bayt olarak düzeltildi, 4 fontta da tam doğrulandı.
- 3 boş `.stl|enUS` dosyası (`esz == 0`) `dogrula`'da kaldı → `stl.py` `esz == 0` desteği eklendi, 5.558/5.558 geçti.

## Denenip işe yaramayanlar
- `flag=1` (`blz`) blokları için raw deflate / zstd / lz4 denendi, çalışmadı (`Contrib/blz` özel sıkıştırma). `CoreCommon.cpk` (.stl), `Patch2_7_6.cpk` (.fnt) ve `ClientCommon.cpk` (.tex) dosyalarının tamamı `flag=0` (ZLIB) olduğundan, `Patch2_7_7.cpk` içindeki mevcut `flag=1` blokları hiç açılmadan bayt-bayt korunarak yama kuruldu.

## Eklenti dışındaki betikler ve dosyalar
- Yok. (Analiz sırasındaki geçici dosyalar yalnızca ajan scratch klasöründeydi.)

## Cihaz sonuçları
- Cihaz testi #1 sonrası düzeltmeler (2026-12-27):
  - **2. çökme (`SNOFilesAsyncThread` `<no memory>` at `0xa2c440`):** Switch'in ~210 MB'lık genel yığınındaki (`0x11e8000000`) bellek baskısını azaltmak için `stl.py` dizge havuzu tekilleştirildi (~2 MB tasarruf), `fnt.py` en küçük 2'nin kuvveti atlas seçimine geçirildi (`256×256` / `128×128`), kullanılmayan `2DUI_Bnet_LoadingScreen_Logo_enUS_x1_3.png` (5,59 MB) çıkarıldı.
  - **Sinematik altyazıları (`.sbt`):** `CPKs/CoreCommon.cpk` içindeki 261 `Data_D3\Locale\enUS\Cutscenes\*.sbt` dosyası (1.556 satır) bulundu; `sbt.py` yazıldı, 261/261 gerçek dosya round-trip geçti, `plugin.py`'ye bağlandı.
  - **Logo konumu:** `2DUIConsoleLogo_x1_1.png` içindeki YamaNX/mechastyler logosu `"HERHANGİ BİR TUŞA BAS"` ile çakışmayacak şekilde `(1400, 910)` konumuna alındı.
  - **Doğrulama:** 11/11 birim testi geçti, `%LOCALAPPDATA%\NXCeviri\eklentiler\diablo3\` senkronize edildi, güncel `.nxproj` ile yeni mod dışa aktarıldı. Yeni mod henüz cihazda denenmedi.
