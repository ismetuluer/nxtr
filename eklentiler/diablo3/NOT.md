# Diablo III: Eternal Collection — Oyun Haritası (`diablo3`)

## Kimlik ve Sürümler
- **Oyun:** Diablo III: Eternal Collection (Switch)
- **Motor / Arşiv:** Blizzard özel Diablo III konsol motoru + **Blizzard Console CPK v7** (`0xA1B2C3D4`, sürüm `7`; CRIWARE CPK değil)
- **Ana TitleID:** `01001B300B9BE000` (v0, 14.28 GB)
- **Güncelleme:** `01001B300B9BE800` (USA, v1441792 — Patch 2.7.7, 3.59 GB)
- **DLC (AOC):**
  - `01001B300B9BF064` — Blizzard's 30th Anniversary Bundle (`NX64_AOC_30Anniversary.data`, 34 B)
  - `01001B300B9BF065` — Prime Evil Collection In-Game Items (`NX64_AOC_PrimeEvilCollectionAndD2ResurrectedPreOrderBonusItems.data`, 35 B)
  - `01001B300B9BF066` — Heritage of Arreat Transmog (`NX64_AOC_PrimeEvilCollectionAndD2ResurrectedPreOrderBonusItems.data`, 35 B)

## Arşiv Yerleşimi ve Kaynak Dil
- RomFS toplam **40 dosya (16.0 GB)**: 37 adet `.cpk` + 3 adet `.data` (DLC kilit açma işaretçisi).
- **Kaynak dil:** Yalnızca `enUS` (tek İngilizce izi; `CoreCommon.cpk` içinde 13 dilin tamamı `|enUS`, `|frFR`, `|deDE`… son ekleriyle durur, eklenti `path_suffixes = (".stl|enus",)` ile yalnızca İngilizceyi aktarır).
- **Blizzard CPK v7 biçimi (`eklentiler/diablo3/cpk.py`):**
  - 72 baytlık başlık (`0xA1B2C3D4`, ver=7, `total_uncomp_sz`, `flags`, `n`, `n2`, `f6`, 6 bit genişliği `b0..b5`, `seed`, `blk_sz=65536`, `idx_gran=16384`).
  - `flags & 8` (yama CPK'ları): `data_off = f6`; taban CPK'lar (`flags=2`): `data_off = f6 * blk_sz`.
  - 4 adet MSB-first 1-bayt hizalı bit-packed tablo:
    - `t1`: `n × (64 + b0 + b1 + b2)` bit (`hash64` artan sırada, `size`, `comp`, `idx`). `hash64` tüm CPK'lar arasında dosya adına göre sabittir.
    - `t2`: `n × b3` bit (sanal açılmış akımdaki dosya ofseti `voff`).
    - `t3`: `n_phys × b4` bit (her 16 KB fiziksel sayfa başındaki `voff`).
    - `t4`: `n_virt × b5` bit (her 16 KB sanal dilim için fiziksel sayfa indeksi).
  - Ardından `n × u32` isim ofseti + NUL sonlandırmalı dosya adları.
  - Veri alanı: 16 KB fiziksel sayfalara sığdırılmış `u32 usz + u16 (flag|csz) + payload` blokları (`flag=0`: ZLIB `Z_SYNC_FLUSH`/standart; `flag=1`: Blizzard `blz`, yalnızca yama CPK'larında bazı ikili oyun/power dosyalarında).

## Metinler (Katman 1)
- **Konum:** `CPKs/CoreCommon.cpk` (79 MB) içinde **5.558 adet `StringList\*.stl|enUS`** dosyası (diğer 36 CPK'da `.stl` yoktur; `.ui` dosyaları yalnızca StringList anahtarlarına başvurur, ham metin taşımaz).
- **Toplam satır:** 130.601 kayıt, **127.932 boş olmayan çevrilebilir İngilizce satır** (3 adet boş/0-girişli dosya dahil: `Axe Bad Data.stl|enUS`, `Conv_x1_AdventureMode_TyraelDummy.stl|enUS`, `ItemPowers.stl|enUS`).
- **Biçim (`eklentiler/diablo3/stl.py`):** SNO v50 (`0xDEADBEEF`, ver=50). `0x28`'de `eoff, esz` (`0x10`-tabanlı); her kayıt 24 bayt (`pad8, str_off, str_len, name_hash, pad4`); dizge havuzu 8-bayt hizalı UTF-8 NUL sonlandırmalı.
- **Kontrol kodları:** `{c:...}`, `{c_gold}`…`{/c}` (renk çifti — `paired_code`), `{icon:...}` ve `{s1}`, `{Needed}` gibi adlandırılmış değişkenler (`movable_code`), `%s`/`%d`/`%1$s` konumsal belirteçler (katı).
- **Doğrulama:** `arac dogrula diablo3` → **5.558 / 5.558 GEÇTİ, 0 KALDI**.

## ExeFS Program Kodu Metinleri (Katman 2)
- `exefs/main` (açılmış boyut: 18.202.472 B). Diablo III tüm arayüz, ayar, onay ve sistem uyarılarını `StringList\*.stl|enUS` içinden okur.
- `main` içinde yalnızca 3 adet kullanıcıya dönük sabit İngilizce dizgi tespit edildi:
  - `File Corrupt` (`0xdcdb0f`)
  - `Host loading` (`0xdfe4f8`)
  - `Error text not found (please report)` (`0xde8f4f`)
- Geri kalan dizgiler geliştirici/debug/motor/protobuf/curl/FMOD iç dizgileridir. `eklentiler/diablo3/exefs.py` yerinde IPS32 yama üretici yardımcısını içerir.

## Fontlar (Katman 4)
- **Konum:** `Update/CPKs/Patch2_7_6.cpk` içinde 4 ana Latin SNO v76 bitmap atlas fontu (toplam 52 boyut):
  - `Font\ExocetLight.fnt` (25 boyut, 8–75pt, 69 sayfa)
  - `Font\SansSerif.fnt` (19 boyut, 8–45pt, 119 sayfa)
  - `Font\Serif.fnt` (4 boyut, 14–31pt, 21 sayfa)
  - `Font\Script.fnt` (4 boyut, 10–19pt, 4 sayfa)
  - (`Font\Axe Bad Data.fnt` yalnızca hata/debug yer tutucu fontudur.)
- **Biçim (`eklentiler/diablo3/fnt.py` + `xtx.py`):** NVIDIA Tegra `DFvN` (XTX) R8_UNORM (`0x01`) block-linear atlas sayfaları + 16 baytlık UV rect tabloları + 24 baytlık codepoint-sıralı glif kayıtları.
- **Türkçe harf durumu:** 15 harf (`ç ğ ı ö ş ü Ç Ö Ü â î û Â Î Û`) tüm 4 fontta yerleşik; yalnızca **3 büyük harf (`İ Ğ Ş`) eksik**.
- **Yama:** `fnt.patch_fnt()` eksik `İ Ğ Ş` harflerini her fontun kendi `I+i`, `G+ğ`, `S+ş` gliflerinden piksel düzeyinde türetip dosya sonuna yeni bir R8 XTX atlas sayfası ve güncellenmiş glif tabloları ekler (`unsupported_letters = ""`). Yeniden okuma doğrulamasında tüm 52 boyutta 18/18 harf eksiksizdir; yerel piksel önizlemesi üretilip gözle doğrulandı (`grafik_temizleme/font_onizleme.png`).

## Resimdeki Yazılar (Katman 3)
- **Konum ve biçim:** SNO v66 `.tex` (NVIDIA `DFvN` XTX: `RGBA8` `0x25`, `BC2/DXT3` `0x43`, `BC3/DXT5` `0x44`).
- **Tespit edilen 20 yazılı/logo/gösterge dokusu** (`eklentiler/diablo3/tex.py`):
  - Yükleme/başlık logoları: `2DUI_Bnet_LoadingScreen_Logo_enUS_x1_3.tex`, `2DUI_Bnet_LoadingScreen_Logo_enUS_x1.tex`, `2DUI_Bnet_LoadingScreen_Logo_enUS.tex`, `2DUIConsoleLogo_x1_1.tex`, `2DUIConsoleLogo_x1_2.tex`, `2DUIConsoleLogos.tex`, `2DUI_Bnet_Logos.tex`, `2DUI_Bnet_Logos2.tex`, `2DUI_Bnet_LogosLocalized.tex`, `2DUI_Bnet_LogosLocalized2.tex`, `2DUIConsoleExtendedExperiences.tex`, `2DUI_Bnet_ExtendedExperiences.tex`.
  - 1P–4P oyuncu göstergeleri: `Console_playerIndicator_P1.tex`, `P1_2.tex`, `P2.tex`, `P2_2.tex`, `P3.tex`, `P3_2.tex`, `P4.tex`, `P4_2.tex`.
- Tamamı tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarıldı; `turkce/` klasörüne konulan düzenlenmiş PNG'ler dışa aktarmada otomatik olarak aynı biçimde geri yazılır.

## Videolar (Katman 5)
- `CPKs/enUS_*Cutscene.cpk` (6 arşiv, toplam 97 `.ogv` Ogg Theora ara sahne videosu). Altyazılar `.stl|enUS` üzerinden gösterilir; videolara dokunulmadı.

## Mod Çıktısı ve Boyut Küçültme Planı
- **Yerel yama CPK küçültmesi (Skyline / `subsdk9` gerektirmez):** `Update/CPKs/Patch2_7_7.cpk` yalnızca **390 KB** (91 giriş) olup en son yüklenen yama arşividir.
- `BlizzardCpkFormat.rebuild()` orijinal `Patch2_7_7.cpk` içindeki 91 dosyanın ham bloklarını (BLZ dahil) bayt-bayt koruyarak değişen tüm `.stl|enUS`, yamalanmış 4 `.fnt` ve değişen `.tex` dosyalarını orijinal 64-bit hash'leriyle bu tek arşive ekler.
- Sonuç: 16 GB taban CPK'lar yerine yalnızca tek dosya **`romfs/Update/CPKs/Patch2_7_7.cpk` (~15–25 MB)**.
- **Yedek plan (cihaz testinde `Patch2_7_7.cpk`'nın `CoreCommon.cpk` `.stl` dosyalarını ezmediği görülürse):** `CPKs/CoreCommon.cpk` zaten 79 MB'tır; yalnızca `.stl|enUS` değişiklikleri doğrudan `CoreCommon.cpk` (~79 MB) içine yazılabilir, `.fnt` ve `.tex` ise `Patch2_7_7.cpk` (~15 MB) içinde kalır (toplam ~95 MB, yine GB düzeyine çıkmaz).

## Cihazda Deneme Durumu
- **Cihazda / emülatörde henüz denenmedi.**

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| `.cpk` dosyaları CRI CPK olarak açılmıyor | Blizzard Console CPK v7 (`0xA1B2C3D4`) özel biçimi | `eklentiler/diablo3/cpk.py` okuyucu/yazıcı |
| Büyük dosyalarda `zlib.decompress` `Error -5` veriyor | 16 KB fiziksel sayfa sınırında `Z_SYNC_FLUSH` ile bölünmüş akım | `zlib.decompressobj().decompress(chunk)` + 16 KB sayfa hizalama |
| 3 `.stl|enUS` dosyası `dogrula`'da kaldı (`Axe Bad Data`, `TyraelDummy`, `ItemPowers`) | 0 girişli boş StringList (`esz == 0, eoff == 0`) | `stl.py` `esz == 0` için 0 girdi döndürür |
| `.fnt` fontlarında `İ Ğ Ş` harfleri eksik | SNO v76 bitmap atlasında yalnızca küçük `ğ ı ş` ve `ç ö ü Ç Ö Ü â î û` var | `fnt.py` eksik 3 harfi kendi `I+i`, `G+ğ`, `S+ş` gliflerinden türetip yeni R8 XTX sayfasına ekler |
| `% Fire`, `% chance`, `% daha`, `%X` ifadeleri sahte `⟦n⟧` kodu sanılıp 399 satır bölündü | `stl.py` ilk regex'inde C `printf` bayraklarında boşluk (` `) ve büyük harf (`A–Z`) vardı | `stl.py` `_CODE_RE` yalnızca gerçek küçük harfli `printf` (`%d`, `%i`, `%u`, `%f`, `%s`) + `{...}` etiketlerini yakalar; regresyon testi eklendi |
| Açılışta `SNOFilesAsyncThread` Data Abort (`0x2761e4`, `x28 = x23 + 0x4a6360`) ile çöküyor | `fnt.py` ilk sürümünde sayfa/glif tablolarını dosya sonuna (`0x4a6360`) eklemişti; motor SNO font başlık/meta bloğunu başlangıçtan itibaren okuyor | `fnt.py` orijinal düzeni korur: `Header → Page Table (0xd8) → Size Table → Kerning → Glyph Tables → Orijinal XTX (delta kaydırılmış) → Yeni XTX` |
| Depodaki eklenti düzeltildiği hâlde dışa aktarmada eski font üretildi | `%LOCALAPPDATA%\NXCeviri\eklentiler\diablo3\` kopyası depo kopyasını gölgelemişti | Güncellenen eklenti dosyaları `%LOCALAPPDATA%\NXCeviri\eklentiler\diablo3\` klasörüne de senkronize edildi |
| Bölüm 1 yükleme ekranında `SNOFilesAsyncThread` `<no memory>` (`0xa2c440`, `0x11f524c7e0`) ile çöküyor | Switch'in ~210 MB'lık genel yığını (`0x11e8000000`) doldu: `.stl` dizge havuzunda tekilleştirme yoktu (+2,75 MB şişme), 4 fontta gereksiz büyük `512×512` ek sayfa vardı (+655 KB CPU + GPU), ayrıca kullanılmayan `2DUI_Bnet_LoadingScreen_Logo_enUS_x1_3.tex` (5,59 MB) paketteydi | `stl.py` dizge havuzunu tekilleştirir (~2 MB tasarruf), `fnt.py` en küçük 2'nin kuvveti atlası seçer (`128×128`/`256×256`, ~500 KB CPU + GPU tasarruf), kullanılmayan yükleme dokusu çıkarıldı |
| Açılış sinematiğindeki altyazı ("And at the End of Days,") İngilizce kalıyor | Sinematik altyazıları `.ogv` videosuna gömülü değil; `CPKs/CoreCommon.cpk` içindeki `Data_D3\Locale\enUS\Cutscenes\*.sbt` (261 dosya, 1.556 satır, 109 KB) düz metin dosyalarında duruyor | `sbt.py` eklendi; eklenti artık `.sbt` dosyalarını da tarar ve dışa aktarır (mevcut `.nxproj` yeniden taranarak çevrilebilir) |
| Başlangıç ekranı logosu `2DUIConsoleLogo_x1_1.png` alt-sağda `"HERHANGİ BİR TUŞA BAS"` yazısıyla çakışıyor | Dokunun `y=1140..1240` bandı oyunun `"HERHANGİ BİR TUŞA BAS"` metniyle aynı hizaya geliyor | YamaNX logosu `x=1400..1860, y=910..980` (logo bloğunun sağ altı, `"COLLECTION™"` altı ve `"HERHANGİ BİR TUŞA BAS"` üstü boş alana) taşındı |
