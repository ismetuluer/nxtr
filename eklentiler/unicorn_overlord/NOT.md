# Unicorn Overlord — Oyun Haritası (NOT.md)

- **Oyun:** Unicorn Overlord (Vanillaware / Atlus)
- **TitleID:** `010069401ADB8000` (ana oyun v0), `010069401ADB8800` (güncelleme v262144)
- **Motor / Biçim:** CRI CPK + CRILAYLA, FMSB MsgSheet (`.fms`), FTEX/FTX0/`.tex` (NVN Tegra Block-Linear BC4/BC7)
- **Eklenti:** `eklentiler/unicorn_overlord/` (`name = "fmsb"`, `oyunlar = ["010069401ADB8000", "010069401ADB8800"]`)

## 1. Arşiv Yerleşimi ve Kaynak Dil

| RomFS dosyası | Boyut | İçerik |
|---|---:|---|
| `Unicorn.CPK` | 2,9 GB | Ana arşiv (4.752 üye): Japonca `MsgSheet/*.fms`, tüm `Font_4K/*.ftx`, `GUI/*.ftx`, `Help/*.ftx` |
| `UnicornPatch.CPK` | 472,9 MB | Güncelleme yaması (2.753 üye): güncel `Font_4K/*.ftx` (37), `GUI/*.ftx` (41), `Help/*.ftx` (8), Japonca `MsgSheet/*.fms` (26) |
| `Unicorn_US.CPK` | 4,6 MB | İngilizce (tek US/EU İngilizce izi) üst katman arşivi (47 üye): 32 `MsgSheet/*.fms`, 14 `Help/*.ftx`, 1 `Debug/*.inc` |
| `Unicorn_DE/ES/FR/IT.CPK` | ~5,8 MB | Diğer Batı dilleri (kapsam dışı; varsayılan kaynak dil İngilizce) |

- **Önemli mimari kural:** `Unicorn_US.CPK` ana ve yama CPK'nın üstüne biner. Yeni `Font_4K/*.ftx`, `GUI/*.ftx` ve `Help/*.ftx` üyeleri TOC'a eklenerek yalnızca `Unicorn_US.CPK` üzerinden geçersiz kılınabilir (`cpk_ext.py`). Böylece 2,9 GB'lık `Unicorn.CPK` ve 473 MB'lık `UnicornPatch.CPK` dosyalara hiç dokunulmaz.

## 2. Metinler

- **Kaynak:** `Unicorn_US.CPK>MsgSheet/*.fms` (32 dosya, 49.242 satır, UTF-8, FMSB/FEOC biçimi).
- **Kontrol kodları:** `#c(…)`…`#/c`, `@c(…)`…`@/c`, `#s(…)`…`#/s`, `#i`…`#/i`, `#b`…`#/b`, `^1/`…`^` (eşli çiftler), `#(56)`, `#FN(…)`, `#CN(…)` (serbest), `#w(40)`, `%s`/`%d` (konumsal), `<br>`, `<1>`, `<C>`.
- **Kapsam tablosu:** RomFS'teki 7 CPK'nın tamamında toplam 217 `.fms` dosyası vardır (`arac dogrula`: 217/217 geçti). Bunlardan yalnızca `Unicorn_US.CPK` içindeki 32 İngilizce dosya çeviriye alınır; `Unicorn.CPK`/`UnicornPatch.CPK` içindekiler Japonca (`language` → `"ja"`), `_DE/_ES/_FR/_IT` arşivlerindekiler diğer dillerdir.

## 3. Fontlar (`Font_4K/*.ftx`)

- **Biçim:** `FTEX` → `FTX0` → `.tex` (NVN), format `0x49` (BC4 UNORM, 8 bayt/4×4 blok), Tegra X1 Block-Linear GOB swizzle.
- **Yamalanan 10 Latin font dosyası** (tüm 4 Latin font ailesi ve kalın sürümleri):
  - `Font_4K/AlbertusNovaFont.ftx`, `AlbertusNovaFontB.ftx` (2048×1024, 1 sayfa, 31 sütun, 65×77 px)
  - `Font_4K/AlbertusNovaFont_L.ftx`, `AlbertusNovaFont_LB.ftx` (2048×2048, 2 sayfa: p0=15 sütun 134×153 px, p1=12 sütun 166×203 px `start_idx=120`)
  - `Font_4K/CongenialFont.ftx`, `CongenialFontB.ftx` (2048×1024, 1 sayfa, 31 sütun, 65×77 px)
  - `Font_4K/AiramFont.ftx`, `AiramFontB.ftx` (2048×1024, 1 sayfa, 26 sütun, 78×88 px)
  - `Font_4K/ManofaFont.ftx`, `ManofaFontB.ftx` (2048×1024, 1 sayfa, 21 sütun, 97×101 px)
- **Yerleşik Türkçe harfler:** `ç Ç ö Ö ü Ü â Â î Î û Û` tüm 10 fontta zaten vardır.
- **Eklenen 6 Türkçe harf (ExeFS yamasına gerek kalmadan, sürüm-bağımsız):**
  US `.fms` dosyalarında 0 kez geçen ve genişliği eşleşen 6 ortak yuvaya fontun kendi taban harflerinden (`I i G g S s Ç ç`) türetilerek yazılır (`font.py`), dışa aktarmada `normalize_text` ile otomatik dönüştürülür:
  - `İ` → `Ì` (U+00CC, indeks 131)
  - `ı` → `ì` (U+00EC, indeks 135)
  - `Ğ` → `Ò` (U+00D2, indeks 133)
  - `ğ` → `ò` (U+00F2, indeks 137)
  - `Ş` → `È` (U+00C8, indeks 109)
  - `ş` → `ë` (U+00EB, indeks 121)
- **Görsel doğrulama:** Tüm 5 temel font ailesi için yerel önizleme şeridi üretilip gözle doğrulandı. Cihazda henüz denenmedi.

## 4. Resimdeki Yazılar (`grafik_temizleme/`)

- **Biçim:** `FTEX` → `FTX0` → `.tex` (NVN), format `0x4D` (BC7 UNORM, 16 bayt/4×4 blok), Tegra X1 Block-Linear.
- **Ayıklanan hedef seti (35 FTEX dosyası, toplam 158 PNG sayfası):**
  - 14 İngilizce yardım ekranı (`Unicorn_US.CPK`: `Help/*.ftx`, 1024×512)
  - 21 ana arayüz / logo / jenerik / açılış FTEX dosyası (`GUI/Interface*.ftx`, `GUI/Logo.ftx`, `GUI/Staffroll.ftx`, `GUI/fin.ftx`, `GUI/Graph.ftx`, `GUI/Edit_CoatOfArms.ftx`, `GUI/Opening*.ftx`)
- **Klasör düzeni:** `<oyun klasörü>/grafik_temizleme/orijinal/` (tek düz klasör, 158 PNG), `turkce/` (kullanıcı Türkçelerini aynı adla koyar), `GRAFIK_NOTASYONU.md` (PNG → CPK → FTX yolu → sayfa → NVT adı → boyut haritası).
- **Notasyon:** Tek sayfa `Help__Help_St_BraveSkill1.png`; çok sayfa `GUI__Interface__p00.png`.
- **Geri yazma:** `resim.patch_graphics` yalnızca `orijinal/`den bayt olarak farklı olan PNG'leri BC7 Mode 6 ile (yalnız değişen 4×4 blokları yeniden kodlayarak) FTEX'e sarar ve `Unicorn_US.CPK` içine override üyesi olarak yazar.

## 5. Video ve Program Kodu

- ExeFS (`main`) yaması gerekmedi (font yuvaları sürüm-bağımsız olarak `Unicorn_US.CPK` + `normalize_text` ile çözüldü).
- Video içi yazı taraması yapılmadı.

## 6. Mod Çıktısı

- Atmosphère LayeredFS: `<oyun klasörü>/Unicorn_Overlord_TR_Mod/atmosphere/contents/010069401ADB8000/romfs/Unicorn_US.CPK`
- İçerik: 32 çevrilmiş `MsgSheet/*.fms` + 14 `Help/*.ftx` + 1 `Debug/*.inc` + 10 yamalanmış `Font_4K/*.ftx` (toplam 57 üye).
- **Cihazda denenmedi.**

## 7. Belirti → Neden → Çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| Tegra deswizzle sonrası 4×4 bloklar dama tahtası gibi kayıyor | GOB içi sektör bit sırası (`x4` ve `y1` yer değiştirmesi) | `y_bits = ((ly & 6) << 5) \| ((ly & 1) << 4)` ve `((x16 & 2) << 7) + ((x16 & 1) << 5)` |
| `AiramFont` `ğ` ve `AlbertusNovaFont_L` `İ` aksanı sağa kayıyor | Hücre kenarından komşu gliften 1–2 px taşma `ink_bbox`'ı genişletiyor | `_ink_bbox` kenar marjı (3 px) + en yoğun yatay bileşeni seç, `İ` noktasını kendi bbox'ından kırp |
| Yerleşik `CpkFile.rebuild` yeni font/grafik üyesi eklemeyi reddediyor | Yerleşik yazıcı yalnızca mevcut TOC satırlarını günceller | Eklentide `UnicornCpkArchive` (`cpk_ext.py`) orijinal `@UTF` şemasıyla yeni TOC satırları ekleyip yeniden maskeler |
| Yamalı fontlar yüklenmiyor (`Ì ì Ò ò È ë` görünüyor) ve `UcSysMsg.fms` menüleri boş çıkıyor | Oyun CPK TOC'unda ASCII (büyük/küçük harf duyarlı) alfabetik ikili arama yapıyor; yeni üyeler sona eklenince `Font_4K/*` ve `MsgSheet/UcSysMsg.fms` bulunamayıp orijinal/Japonca dosyalara düşüyor | `cpk_ext.py` içinde tüm TOC satırlarını `(DirName, FileName)` ASCII alfabetik sıraya diz ve `ID`'leri `0..N-1` ata |
| `WIN`, `Critical`, `Guard`, `Now Loading`, `HIT` tek parça PNG olarak bulunamıyor | Tek resim veya `main` dizgesi değil; `GUI/Interface.ftx` (`p16`, `p25`) içindeki tek tek harf sprite'ları `GUI/Interface.mbs` (5,3 MB Vanillaware `FMBS` animasyon betiği) üzerinden harf harf diziliyor | Kelime değiştirmek için `FMBS` animasyon/parça tablolarının (`RESULT_WIN_*`, `STR_CRITICAL_*`, `STR_GUARD*`, `LOADING_ICON`, `STAGE_CLEAR_*`) çözülüp yeniden yazılması gerekir |
