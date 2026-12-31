# NOT.md — DEAD OR ALIVE Xtreme 3 Scarlet (`doax3s`)

## Oyun ve Sürüm
- **TitleID (Ana oyun):** `01009CC00C97C000` (v0, JPN/Asya çok dilli — İngilizce dahil)
- **Güncelleme:** `01009CC00C97C800` (v393216)
- **DLC:** 55 adet DLC (`01009CC00C97D001` .. `01009CC00C97D1FF`) — tamamı bağımsız tarandı; yalnızca kostüm modelleri (`.tmc`/`.tmcl`/`.ywrk`), 66 eşya ikonu (`.kslt`) ve 1 ikili görev tablosu (`ZACKMISSION_CSN.bin`) içerir, metin yoktur.
- **Motor:** Koei Tecmo / Team Ninja özel motoru (`pkginfo` + `btif` + `data_XX.lnk` katmanlı arşiv, `STRPACK` metin, `G1N` font, `KSLT`/`TLSK3100` doku).
- **Cihaz/Emülatör durumu:** **Cihazda/emülatörde denenmedi.**

## Arşiv Yerleşimi ve Boyut Küçültme (06/ Katmanı)
- RomFS 7 katmandan oluşur: `00/` (base, `00/data_00.lnk` = 4.11 GB, 7.117 üye) ve `01/`..`06/` (güncelleme, `06/data_06.lnk` = 4.04 MB, 2 üye).
- Her katmanda `XX/package_data.bin` (`pkginfo\0` + `btif` dizini) ve `XX/data_XX.lnk` (`b000`..`b083`, `0x800` hizalı, 16 KB bloklu zlib sıkıştırmalı, `0x8000` bayrağı + 16 bayt blok hizalamalı) bulunur.
- Üst katmandaki bir dosya (aynı `hash`, `file_type`, `flags` ile `06/<rel>` yolunda) alt katmanlardaki (`00`..`05`) dosyayı doğrudan geçersiz kılar (ör. güncellemede `04/message/usa/MES_SYSTEM_USA.bin` ve `03/ui/font/*.g1n` bu şekilde bindirilmiştir).
- **Boyut küçültme:** `arsiv.py` 4.11 GB'lık `00/data_00.lnk`'ye hiç dokunmaz; yalnızca değişen metin, font ve grafik dosyalarını mevcut `06/` üyelerini koruyarak `06/data_06.lnk` + `06/package_data.bin` içine yazar. 19 metin + 3 yamalı font için toplam mod boyutu **9.26 MB**'dır (Skyline / `subsdk9` kancası gerekmez).

## Metinler (`STRPACK\0`)
- Konum: `00/data_00.lnk` içinde `message/usa/*.bin` (**19 dosya**, **8.424 kayıt**, **8.112 dolu satır**; `MES_SYSTEM_USA.bin` katman `04`'te güncellenmiştir ve okuyucu güncel sürümü otomatik alır).
- Diğer diller: `message/jpn/`, `message/chn/`, `message/schn/`, `message/kor/` (`path_language` ile ayrılır; varsayılan yalnızca İngilizce `usa` aktarılır).
- Kodlama: **UTF-32LE**, dizgiler 16 bayt hizalı, boş kayıtlar `length = 2` (`\x00\x00`).
- Kontrol kodları:
  - `^00~...~` (tuş/simge ikonları: `^00~SQUARE~`, `^00~DECIDE~`, `^00~TICKET|L~` — serbest yer değiştirebilir, `movable_code = True`)
  - `^01~RENK~` / `^02~R G B A~` ... `^01~DEFAULT~` (renk çiftleri — `paired_code`)
  - `%d`, `%02d`, `%3d`, `%04d`, `%s` (konumsal değişkenler — katı)
- Diğer `.bin` dosyaları (`voice_msg/`, `mission/`, `quest/`, `unlock/`): ikili veri/kimlik tabloları, oyun metni yok.
- **Kayan haber/etkinlik şeridi (`.tss`):** `05/system/tss/HAC_P_ASABA_1.tss` ve `HAC_P_ASABA_2.tss` (`tss_data` / `tss_info`, UTF-32LE, 164 adet 7'li dil grubu, `i % 7 == 4` İngilizce = **24 benzersiz duyuru**). `tss.py` ile bayt-bayt round-trip desteklenir; `日付１`/`日付２` dinamik tarih belirteçleri serbest kontrol kodu (`⟦n⟧`) olarak korunur. Gevşek RomFS dosyası olduğundan doğrudan `romfs/05/system/tss/` altına yazılır.

## Program Kodu (ExeFS `main`)
- `main` NSO (11.05 MB) UTF-8, UTF-16LE ve UTF-32LE olarak bağımsız tarandı.
- Kullanıcıya dönük İngilizce sistem/ayar/onay/uyarı dizgisi **0 adet** (tüm dizgiler libcurl/NetZ/SDK/debug logları; oyun içi tüm sistem metinleri `MES_SYSTEM_USA.bin` içindedir). `exefs_patches` gerekmez.

## Fontlar (`G1N` — `_N1G0000`)
- Konum: `ui/font/FOT_SEURATPRO_B.g1n` (42×42 px, 4-bit), `ui/font/FOT_SEURATPRO_EB.g1n` (40×40 px, 4-bit), `ui/font/FOT_SEURATPRO_JP.g1n` (42×42 px, 4-bit).
- Biçim: `0x24..0x64` 16 renkli RGBA palet, `0x64..0x20064` `u16[65536]` Unicode→GID tablosu, `0x20064..glyph_data_off` 12 baytlık glif metrikleri (`w, h, ..., offset`), devamında `stride = (w + 1) // 2` (high-nibble-first) 4-bit bitmap'ler.
- Türkçe karakter durumu:
  - **Yerleşik (13):** `ç ı ö ü Ç Ö Ü â î û Â Î Û`
  - **Eksik (5) — yamayla eklendi:** `ğ Ğ İ ş Ş` (fontun kendi `g G I i s S ç Ç` gliflerinden türetilip `gid 9772..9776` olarak eklendi; `İ` için gövde ile nokta arasında 3 px temiz boşluk bırakıldı).
  - `unsupported_letters = ""`.

## Resimdeki Yazılar (`KSLT` — `TLSK3100`)
- 40 `_ENG_` `.kslt` dosyası (145 doku; 131 BC3/DXT5 + 14 RGBA8/4×4 `dammy`) + 11 yazılı `COMMON` UI klasörü (`01_01_title`, `04_activity_paused`, `04_activity_result`, `70_thank_you`, `99_movtex_act_*`, `99_movtex_win/lose`).
- `grafik_temizleme/orijinal/` klasörüne toplam **182 PNG** (4×4 `dammy` hariç) çıkarıldı.
- Numaralı seriler: 17 seri kontrol edildi, **0 boşluk/atlama**.
- `grafik_temizleme/turkce/` içine konan değişen PNG'ler `derived_files` ile aynı boyut ve biçimde (BC3/RGBA8) `06/` katmanına yazılır.

## Videolar
- `00/movie/MOV_OPENING.mp4` (83.2 MB) ve `00/movie/MOV_STAFFROLL.mp4` (273.4 MB) — dilden bağımsız tek kopya; kredi yazıları `MES_STAFFROLL_USA.bin` üzerinden de çizilir.

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| G1N pikselleri üst yarıda eğik/çizgili görünüyor | Her glif dosyada sabit `42×21=882` B yer kaplar ama gerçek piksel satır genişliği `stride = (w + 1) // 2` (high-nibble-first) şeklindedir | Pikselleri `y * ((w + 1) // 2) + x // 2` ve `(byte >> 4)` (çift x) ile oku/yaz |
| `STRPACK` boş satırları UTF-32LE açmada hata veriyor | Boş kayıtlar 4 bayt yerine `length = 2` (`b"\x00\x00"`) saklanır | `length <= 2` ve sıfır baytlı kayıtları atla, `inject`'te ham baytını koru |
| Büyük `İ` harfinde nokta gövdeye yapışıyor | `I` glifi üst kenara yakın (`y=6`) başladığı için `i` noktası `y=0..4`'e sıkışır | Nokta ile gövde arasında 3 px boşluk kalacak şekilde `I`'nın üst ucunu temizce kısalt |
| `00/data_00.lnk` 4.1 GB mod üretme riski | Tüm taban arşiv kopyalanırsa mod 4.1 GB olur | Değişen dosyaları mevcut `06/` güncelleme katmanına (`06/data_06.lnk` + `06/package_data.bin`) yaz (~9.9 MB) |
| Açılışta "Now Loading" sırasında `User Break` çökmesi | `btif` içinde `f5 = 0x0` (sıkıştırmasız) olan 6 `MES_*_USA.bin` dosyası `data_06.lnk` içine `is_comp = 1` (sıkıştırılmış) yazılmıştı | `arsiv.py` içinde `f5 & 0x40000000` varsa sıkıştır (`is_comp=1`), `f5 == 0` ise sıkıştırmasız (`is_comp=0`) yaz |
| Team NINJA açılış logosu değişmiyor | `ninja_logo_1920x1080` iki yerde duruyor: `ui/01_01_launch_screen/LAYOUT_01_01_LAUNCH_SCREEN_EXT_KSLT.kslt` VE `ui/Texture/LAUNCH_TEXTURE/LAYOUT_NINJA_LOGO_1920X1080_KSLT.kslt` | Her iki KSLT kopyası da (`ui/01_01_launch_screen/` + `ui/texture/launch_texture/`) yamalanır |
