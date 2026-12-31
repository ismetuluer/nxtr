# aai eklentisi

Oyunun haritası: **kalıcı bilgi** (ne nerede, nasıl çözüldü). Bu oyuna gelen ajan dosyaları baştan didiklemeden
önce bunu okur. Kronoloji ve sıradaki adım `CALISMA_GUNLUGU.md`'dedir.

## Oyun ve dosyalar

- **Oyun:** Ace Attorney Investigations Collection (GK1 + GK2)
- **TitleID / sürüm:**
  - Ana oyun: `010005501E68C000` (v0 / v1.0.0.0)
  - Güncelleme: `010005501E68C800` (v131072 / v1.0.0.2)
  - DLC: `010005501E68D001` (v0 — *In-Game Music (Arranged) - Five Tracks Set*; yalnızca 1,239 B `Sound_DLC001Key` açma bayrağı içerir, 0 metin)
- **Motor ve arşiv yerleşimi:** Unity (IL2CPP v29 + Addressables). Toplam 238 RomFS dosyası (6.9 GB):
  - `Data/StreamingAssets/aa/Switch/*.bundle` (166 LZ4 UnityFS AssetBundle, 6.6 GB)
  - `Data/StreamingAssets/aa/catalog.json` (7.66 MB) ve `settings.json`
  - `Data/resources.assets` (119 MB), `Data/sharedassets0.assets` (20.6 MB), `Data/sharedassets4.assets` (6.1 MB) vb. 25 `.assets` + 8 `.resS`
  - `Data/Managed/Metadata/global-metadata.dat` (27.3 MB, IL2CPP v29)
- **Dil ayrımı ve kaynak dil:** Tek İngilizce kanalı vardır (`en` / `_eng`; ABD/AB ayrımı yok). Oyun hem tam (`*_assets_all_*.bundle`) hem de Bölüm 1/deneme (`*_trial_assets_all_*.bundle`) paketlerini birlikte kullanır; ikisi de kapsanır.

## Metinler nerede

| Dosya / iç yol | Ne var | Satır | Durum |
|---|---|---:|---|
| `Data/StreamingAssets/aa/Switch/gk1_scriptmessage_eng_assets_all_e5c652025109fa884fd2400579e49746.bundle` (güncelleme, 1.36 MB) | GK1 ana senaryo, kanıt, mantık, oyun sonu mesajları (273 TextAsset) | 26.733 | Kapsandı (`aai` / `gk1.py`) |
| `Data/StreamingAssets/aa/Switch/gk1_scriptmessage_eng_trial_assets_all_35dbe5e1532f2fdf7270239297e92fa4.bundle` (base, 59 KB) | GK1 Bölüm 1 / ortak mesajlar (21 TextAsset) | 1.115 | Kapsandı (`aai` / `gk1.py`) |
| `Data/StreamingAssets/aa/Switch/gk2_scriptmessage_eng_assets_all_6530afac6c97be991edb7c77e0523cd1.bundle` (güncelleme, 1.57 MB) | GK2 ana senaryo diyalog sayfaları (399 TextAsset; Japonca DS artığı `Backup` ve `detailMsg` + saf betikler dışlanır) | 32.316 | Kapsandı (`aai` / `gk2.py`) |
| `Data/StreamingAssets/aa/Switch/gk2_scriptmessage_eng_trial_assets_all_818ec5ed404135d6f21653b7740cfe75.bundle` (güncelleme, 126 KB) | GK2 Bölüm 1 diyalog sayfaları (44 TextAsset) | 2.325 | Kapsandı (`aai` / `gk2.py`) |
| `Data/StreamingAssets/aa/Switch/localization-string-tables-english(en)_assets_all_2d82cc452672cf6d54b1189a8e3ee015.bundle` (base, 11 KB) | Unity Localization `gk_common_gallery_en` tablosu (galeri metinleri) | 456 | Kapsandı (`aai` / `loc.py`) |
| `Data/StreamingAssets/aa/Switch/localization-string-tables-english(en)_trial_assets_all_c644b1dd6c582ebcac5a8dd00517b99d.bundle` (güncelleme, 78 KB) | 26 İngilizce StringTable (menü, ayar, kayıt/yükleme, diyalog, isim etiketleri, kanıt/mantık ad ve açıklamaları, seçimler); `FontTable_en` (7 font adı) bilerek dışlanır | 3.370 | Kapsandı (`aai` / `loc.py`) |
| `Data/resources.assets` → `English` TextAsset (`path_id=261`, 1.393 B) | `KEY=VALUE` sistem/kayıt/satın alma/çıkış onay pencereleri (`SYS_DLG_*`, `DIALOG_*`, `APP_QUIT_DIALOG_MSG`, `DIALOG_BUTTON_YES/NO`) | 20 | Kapsandı (`aai` / `loc.py`) |
| `Data/StreamingAssets/aa/Switch/localization-assets-shared_*` (2 paket) | `SharedTableData` anahtar adları (okunur bağlam için `collect_context`) | 0 | Bağlam kaynağı (`aai` / `loc.py`) |
| `Data/StreamingAssets/aa/Switch/gk_tuning_*` (2 paket, 16 CSV) | Sayısal düzen ve varlık eşleme tabloları (`w_ja, w_en…`) | 0 | Çeviri dışı (teknik tablo) |
| `gk_nsw_sound_dlc001_assets_all_*.bundle` (DLC `010005501E68D001`) | `Sound_DLC001Key` (2 bayt `FE FF` kilit açma bayrağı) | 0 | Çeviri dışı (metin yok) |
| Diğer diller (`fre/ger/jpn/kor/sim/tra` scriptmessage & localization paketleri) | İngilizce dışı diller | 0 | Çeviri dışı |
| **Toplam çevrilebilir metin** | **7 dosya (6 bundle + `Data/resources.assets`)** | **66.335** | **%100 kapsandı** |

## Biçim

### 1. GK1 (`gk1.py` — `gk1_scriptmessage_eng_*`)
- **Başlık ve alanlar:** Küçük uçlu `u32` akışı: `u32 count`, ardından `count` × 16 bayt `(f0, f1, f2, word_len)`, ardından ardışık `word_len` uzunluğunda `u32` veri blokları.
- **Kodlama ve kontrol kodları:** Metin UTF-32LE kod noktalarıdır (`0x0A` = satır sonu). Kontrol kodları `0x00FFFFFF` işaretçisiyle başlar, ardından `opcode` ve sabit sayıda `u32` argüman gelir. 29 opkodun tamamı tüm 294 dosyada sıfır bilinmeyen kodla doğrulanmıştır (`0x02` renk, `0x03`/`0x04` mesaj sonu, `0x05` bekleme, `0x08` konuşmacı/ifade, `0x11` 14-argümanlı telsiz/anons, `0x29` tuş simgesi vb.).
- **Yer tutucular ve geri yazım:** Başlangıçtaki görünmez kodlar (`0x29` hariç) `prefix`, yalnızca sondaki mesaj sonlandırıcıları (`0x03`, `0x04`, `0x14`) `suffix` olarak ayrılır; metin içi tüm kodlar `⟦1⟧`, `⟦2⟧`… yer tutucusuna çevrilir. `0x29` (tuş simgesi) `movable_code` ile serbesttir. Geri yazarken `word_len` alanı güncellenir; UnityPy `TextAsset.m_Script` alanına `utf-8` + `surrogateescape` ile yazılır ve bundle LZ4 sıkıştırmayla kaydedilir.

### 2. GK2 (`gk2.py` — `gk2_scriptmessage_eng_*`)
- **Başlık ve alanlar:** 12 bayt başlık: `b" TPS"` + `ver` (`u16=0x0100`) + `count` (`u16`) + `max_u16` (`u16`) + `xor_key` (`u16=0x55AA`). Girdi tablosu ilk ofsete göre iki biçimdedir: 10 bayt (`<I off, <H u16_len, <I entry_id`, 435 dosya) veya 8 bayt (`<H off, <H u16_len, <I entry_id`, 8 dosya).
- **Kodlama ve kontrol kodları:** Her girdi `offset` konumunda `u16_len` adet `word ^ 0x55AA` (UTF-16LE) + şifreli `0x0000` sonlandırıcı içerir. `0xE000..0xEFFF` aralığındaki tüm 343 opkodun argüman sayısı 443 dosyada sıfır sapmayla doğrulanmıştır. Sayfa sonu opkodları (`0xE102`, `0xE104`, `0xE106`) ile diyalog kutularına bölünür; yalnızca 60 satır içi opkod (`_GK2_INLINE_OPS`, renk `0xE040..0xE04D`, bekleme/hız `0xE107`/`0xE108`, tuş simgesi `0xE2B0` vb.) metin gövdesinde korunur, geri kalan 208 sahne/betik opkodu `prefix`/`suffix` olarak bayt düzeyinde saklanır. `0xE2B0` (tuş simgesi) `movable_code` ile serbesttir.
- **Geri yazım:** Değişen girdilerin ofsetleri, uzunlukları ve `max_u16` başlık alanı güncellenir; 8 baytlık tabloda `0xFFFF` ofset taşması kontrol edilir.

### 3. Unity Localization & `Data/resources.assets` (`loc.py`)
- **StringTable'lar:** `MonoBehaviour` TypeTree (`m_TableData` + `m_LocaleId`). `FontTable_en` (7 satır) dışlanır. TMP etiketleri (`<color=…>`, `<b>`, `<align=…>`, `<sprite …>`) ve `{0}` değişkenleri `markup.tokenize` ile yer tutucuya çevrilir (`paired_code` + `movable_code` destekli).
- **`Data/resources.assets` `English`:** `KEY=VALUE` biçimi (`\r\n` satır sonu korunur; metin içi düz `\n` dizisi `⟦n⟧` yer tutucusuna çevrilir).

## Fontlar

- **`arac font` sonucu:** `Sonuç: Türkçe harflerin tümü var: ek iş gerekmez.` — **Yanıltıcı olumlu**: araç yalnızca `LiberationSans` (TrueType) üzerinde kontrol yaptı; oyunun gerçekten İngilizce arayüz ve diyalogda kullandığı Fontworks Pro fontları ≥200 CJK glifi taşıyan `CFF-CID` (`Adobe-Japan1-7`) biçiminde olduğundan yerleşik denetleyici tarafından "dile özgü" diye atlandı.
- **`FontTable_en` ile doğrulanan gerçek İngilizce fontlar:**
  - `FOT-MODEMINALARGEPRO-R`, `FOT-MODEMINALARGEPRO-M`, `FOT-MODEMINALARGEPRO-B` (CFF-CID, 15.446 glif): `ç Ç ö Ö ü Ü ı â î û Â Î Û` (13/18) yerleşik, **eksik 5 harf: `ğ İ ş Ğ Ş`**.
  - `FOT-UDMarugo_LargePro-DB` (CFF-CID, 15.444 glif, `resources.assets` ve `sharedassets4.assets`): 13/18 yerleşik, **eksik 5 harf: `ğ İ ş Ğ Ş`**.
  - `FOT-UDKAKUGO_SMALLPR6-M` (CFF-CID, 23.060 glif): 18/18 tam, yama gerekmez.
  - `borujinia` (17 glif — kurgusal Borginya alfabesi) ve `FOT-SHINGYOREISTD-R SDF` (56 Japonca kanji/rakam) İngilizce Latin metinlerde kullanılmaz.
  - Tüm ilgili TextMeshPro varlıkları (`* SDF`) `m_AtlasPopulationMode = 1` (dinamik) olduğundan kaynak `Font` (`m_FontData`) yamalandığında oyunda otomatik olarak yeni glifleri üretir.
- **Yama yöntemi (`font.py`):** 4 hedef CFF-CID fontunda eksik 5 harf (`ğ İ ş Ğ Ş`), fontun kendi `g`/`G`/`I`/`s`/`S`/`i`/`ö`/`Ö`/`ç`/`Ç` kontur ve metriklerinden türetilip `glyphOrder`, `CFF ` (`CharStrings`, `charset`, `FDSelect`), `hmtx`, `vmtx`, `VORG` ve `cmap` tablolarının **sonuna** (eski GID'leri kaydırmadan) eklenir; yazım sonrası `TTFont` ile yeniden açılıp 18/18 doğrulama yapılır.
- **Font kapsayıcıları (8 dosya):** `Data/resources.assets` (`game_file_patches` ile metin yazımı üstüne yerinde yamanır), `Data/sharedassets0.assets`, `Data/sharedassets4.assets`, `gk_common_ui_trial`, `gk_common_ingameui`, `gk_common_ingameui_trial`, `gk_common_title`, `gk_common_title_trial` (`derived_files` ile yamanır). (`gk2_message_todo_delete_trial` kullanılmayan geliştirici artığıdır.)
- **Önizleme ve harf dönüştürme:** `<oyun klasörü>/font_onizleme.png` (1680×852, taban çizgisi kılavuzlu) üretildi ve görsel olarak doğrulandı. Eksik kalan harf yok (`unsupported_letters = ""`); harf dönüştürmeye gerek kalmadı.

## Resimdeki yazılar

- **Kapsam:** Tüm 166 bundle ve 25 `.assets` bağımsız tarandı. İngilizce yazılı dokular 38 bundle içindeki `_eng` `Texture2D` nesnelerinde + `localization-assets-english(en)` + `gk_common_ingameui_trial` içindeki 2 İngilizce SpriteAtlas'ta (`SousaPart_Title_StEd_eng`, `SousaPart_Title_Tuikyuu_eng`) yer alır.
- **Doku biçimleri:** `BC7` (25, ana FHD dokular), `ASTC_6x6` (50, Klasik piksel modu `_cm_eng`), `DXT5/BC3` (12, bazı Spine/UI atlasları), `RGBA32` (4, mantık ikonları ve tarih/logo dokuları).
- **Kopyalar ve çalışma dizini:** `<oyun klasörü>/grafik_temizleme/orijinal/` tek düz klasörüne çıkarılır, `OKU.md` ve `.aai_grafik_indeks.json` üretilir. Aynı doku birden çok bundle'da geçiyorsa (ör. `Sousa_TextCutBG_R_03..07_eng`) indeks tüm konumları kaydeder ve `derived_files` hepsini eşzamanlı günceller.
- **Numaralı seri boşluk kontrolü:** `MAP1_000_05_BG[0..3]` (2 yok — yazısız dil-bağımsız), `Sousa_TextCutBG_R_[3..7]_eng` (00/01/02/06 yazısız), `eft_mark[2..7]_eng` (6 yok), `upcut_00_[1..12]_eng` (6/7/8/10 yazısız); `Situation_[0..6]`, `efc_BigFont[0..5]`, `ed_credit[0..18]`, `upcut_ed_[2..17]`, `chr202_[0..7]`, `map09_[0..3]`, `opcut_01_[8..13]` kesintisizdir.
- **Bulmaca / kanıt uyarısı:** Kanıt inceleme/çelişki görsellerindeki tarih/saat/ipucu yazıları çevrilirken hikâye metniyle tutarlı olunmalıdır.

## Video ve program kodu

- **Videolar (Katman 5):** Oyunda `.mp4`/`.webm`/`.usm`/`VideoClip` yoktur. `gk2_movie_assets_all_5ba48a6c0e2ccc6a0c64870bc858d035.bundle` (491 MB) içindeki 23 `.mods` TextAsset'i ardışık ham **DXT1 DDS kareleridir**:
  - `mgm_0_00.mods_eng` (1024×768, 331 kare, 130 MB) ve `mgm_0_03.mods_eng` (512×384, 331 kare, 32.5 MB): GK2 Bölüm 2 güvenlik kamerası kanıt kaydı; sağ altta gömülü zaman damgası `3/27 6:45:16 AM`..`6:45:26 AM` bulunur.
  - **Temiz kopya:** Aynı paketteki Japonca temel sürüm `mgm_0_00.mods` ve `mgm_0_03.mods` 24 saat biçiminde (`3/27 6:45:16`, `AM` olmadan) temizdir. Gömülü İngilizce altyazı veya yazılı açılış/ara sahne videosu yoktur (açılış/kapanış sahneleri doku + Spine ile Katman 3'te çizilir).
- **ExeFS `main` ve `global-metadata.dat` (Katman 2):**
  - Base v0 `main` BuildID: `D323B2484AD188863010DC0759AC2AEB`
  - Update v1.0.0.2 `main` BuildID: `F2755F077E2B2DFD89E1C59DCDDCE91E` (91.6 MB açılmış)
  - ExeFS dosyaları: `rtld`, `main`, `subsdk0`, `sdk`, `main.npdm` (`subsdk9` yuvası boştur).
  - `main` (UTF-8 + UTF-16LE) ve `global-metadata.dat` (63.135 IL2CPP v29 dizgesi) taramasında **0** kullanıcıya dönük AAI sistem/ayar/onay/uyarı dizgesi bulundu; tüm sistem/kayıt/onay metinleri `localization-string-tables-english(en)_trial` (`gk_common_dialog_en`, `gk_common_option_en`, `gk_common_saveload_en`) ve `Data/resources.assets` `English` TextAsset'indedir ve çeviri tablosuna dahildir. ExeFS IPS yaması gerekmez.

## Mod çıktısı ve GB düzeyinde boyut küçültme planı

- **LayeredFS yolu:** `atmosphere/contents/010005501E68C000/romfs/...`
- **Ham LayeredFS boyutları:**
  - Yalnızca metin (6 bundle): ~3.2 MB (`Data/resources.assets` metin+font dahil ~122 MB).
  - Metin + 8 font kapsayıcısı: ~356 MB.
  - Metin + fontlar + tüm 44 grafik paketi (tam kopya): **~4.9 GB** (en büyükleri: `gk1_ipnce_fhd` 1.56 GB, `gk2_mapbg` 509 MB, `gk2_upcut` 468 MB, `gk2_upcutlocal` 348 MB, `gk1_ipnce_classic` 259 MB, `gk1_spine` 241 MB, `gk2_mapbgclassic` 186 MB, `gk1_ipnce_fhd_trial` 185 MB, `gk2_bustup` 148 MB).
- **CRC denetimi:** `catalog.json` içinde yalnızca 9/166 pakette sıfırdan farklı `m_Crc` vardır; `resim.patch_catalog_crc_bytes` değiştirilen paketlerin `m_Crc` değerini eşit uzunlukta `0` yapar.
- **Uygulanan GB boyut küçültme çözümü (`exefs/subsdk9` + `AADL` v1 aralık-tabanlı delta):**
  1. ExeFS'te boş olan `subsdk9` yuvasına `eklentiler/aai/subsdk9/subsdk9` (`4.535 B`, Skyline/`main.npdm` gerektirmez) yerleştirildi. `nn::fs::OpenFile` / `GetFileSize` / `ReadFile` / `CloseFile` çağrılarını sararak `<mount>:/tr_delta/<dosya>.delta` varsa sanal birleştirilmiş dosyayı sunar.
  2. `eklentiler/aai/delta.py` ile 5 MB üstü UnityFS `.bundle` dosyalarında değişmeyen 128 KB orijinal LZ4 blokları yeniden sıkıştırılmadan orijinal dosyadan referanslanır; `.assets` dosyalarında kaydırma-duyarsız aralık deltası üretilir (`Data/resources.assets`: `119 MB → 0.13 MB`, `gk1_ipnce_fhd`: `1750 MB → 122.5 MB`, `gk2_mapbg`: `586.6 MB → 52.2 MB`).
  3. Her `.delta` dosyası `apply_aadl_delta` ile bellekte geri kurulup açılmış akış bazında %100 doğrulanır.
- **Test durumu:** Gerçek oyun dosyalarında `arac dogrula` (9/9), sentetik testler (11/11), yerel font önizlemesi ve `AADL` delta geri okuma doğrulaması geçti; **cihazda/emülatörde denenmedi**.

## Belirti → neden → çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| `arac font` "Türkçe harflerin tümü var" diyor ama oyunda `ğ İ ş Ğ Ş` kutucuk çıkabilir | `FOT-MODEMINALARGEPRO-*` ve `FOT-UDMarugo_LargePro-DB` ≥200 CJK glifli `CFF-CID` fontları olduğu için yerleşik denetleyici atlıyor | `font.py` ile 4 CFF-CID fontun sonuna `ğ İ ş Ğ Ş` gliflerini GID kaydırmadan ekle |
| UnityPy `TextAsset.save()` sırasında `AttributeError: 'bytes' object has no attribute 'encode'` | UnityPy 1.24+ `TextAsset.m_Script` alanını `surrogateescape` kodlu `str` olarak bekler | İkili GK1/GK2 verisini `new_blob.decode("utf-8", "surrogateescape")` ile ata |
| `arac dogrula` GK1/GK2 işaret metni sınamasında `NXTR-DOGRULAMA-3⟦1⟧` yerine `NXTR-DOGRULAMA-3` okuyor | `dogrula` tüm yer tutucuları metin sonuna yerleştirir; sondaki satır içi kodlar `suffix` olarak kırpılıyordu | GK1'de yalnızca `{0x03, 0x04, 0x14}` sonlandırıcılarını, GK2'de yalnızca satır içi olmayan 208 opkodu sondan kırp |
| `Data/resources.assets` hem metin hem font içerdiği için `derived_files` metin çevirisini ezebilir | `layeredfs.py` `derived_files` çıktısını metin çıktısının üstüne yazar | `Data/resources.assets` font yamasını `game_file_patches()` kancasına koy; diğer 7 font kapsayıcısını `derived_files()` içinde yama |
| `markup.tag_pair` çağrısında `AttributeError: 'str' object has no attribute 'decode'` | `nxceviri.core.translate.markup.tag_pair` ham `bytes` (`code.raw`) bekler | `paired_loc_code` içinde doğrudan `markup.tag_pair(code.raw, single=_SINGLE_TAGS)` çağır |
