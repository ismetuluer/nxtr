# Well Dweller — Oyun Haritası (`well_dweller`)

> Bu dosya oyunun kalıcı haritasıdır. Devralan ajan önce bu dosyayı, ardından `CALISMA_GUNLUGU.md` dosyasını okur.

## 1. Oyun ve Sürüm Bilgisi

- **Oyun:** Well Dweller (Top Hat Studios / Kyle Thompson)
- **TitleID:** `0100217023F6C000` (Ana oyun `v0`) / `0100217023F6C800` (Güncelleme `v196608` — `Up v1.0.3`)
- **DLC:** Yok
- **Motor:** GameMaker Studio 2 / 2024+ (YYC — YoYo Compiler; `game.win` bytecode 17, `CODE` chunk yok; GML kodu ExeFS `main` içinde ARM64 olarak derlenmiştir) + **Scribble** metin motoru (`scribble_license.txt`) + **Input 6.2.4** (`input_license.txt`)
- **Nintendo SDK:** NativeSDK 22.2.0 (`options.ini` içinde doğrulanmıştır)
- **Cihazda / emülatörde denendi mi?** Hayır — cihazda denenmedi.

## 2. Arşiv Yerleşimi ve Kaynak Dil (RomFS: 24 dosya, 599,9 MB)

- `translations.ini` (1.024.133 B, `[update]`): Oyunun tüm yerelleştirme tablosu. UTF-8 (BOM yok), CRLF (`\r\n`), 10 dil bölümü (`[english]`, `[japanese]`, `[german]`, `[french]`, `[spanish]`, `[russian]`, `[portuguese]`, `[korean]`, `[chinese]`, `[tchinese]`).
  - Tek İngilizce izi vardır (US/EU ayrımı yok); `[english]` bölümünde **1.493 benzersiz anahtar** bulunur (0 yinelenen anahtar).
  - Eklenti varsayılan olarak yalnızca `[english]` (`en`) bölümünü aktarır; diğer 9 dil bölümü dokunulmadan bayt düzeyinde korunur.
- `translations - Copy.ini` (92.985 B, `[base]`): Geliştirme döneminden kalma eski yedek (1.430 satır, boş Avrupa bölümleri). Oyun kullanmaz; eklenti `detect` ile dışlar.
- `game.win` (244.750.712 B, `[update]`): GameMaker `FORM` (IFF) ana varlık paketi (31 chunk: `GEN8`..`AUDO`).
  - `FONT` (`0x00440088`, 247.480 B): 17 bitmap/SDF font tanımı.
  - `TPAG` (`0x0098D438`, 72.056 B): 2.771 doku kırpım öğesi.
  - `STRG` (`0x009A15B8`, 1.479.752 B): 43.451 dahili/oyun dizgesi (aşağıda §3).
  - `TXTR` (`0x00B0AA08`, 80.679.288 B): 188 doku sayfası (`TXTR[0]` 64×64 BZ2+QOI gürültü filtresi; `TXTR[1..187]` tamamı düz **PNG**, Switch swizzle / ASTC / BC7 yok!).
  - `AUDO` (`0x057FBB88`, 152.493.552 B): Ses verileri (dokunulmaz; yalnızca pointer listesi `tail_delta` kadar kaydırılır).
- `audiogroup_music.dat` (331,1 MB, `[update]`) ve `audiogroup_ambient.dat` (31,8 MB, `[base]`): Yalnızca ses (`FORM`/`AUDO`), metin yok.
- Diğer RomFS dosyaları: 7 gevşek `.png` logo/açılış görseli, `sdl2.txt`, `controllertypes.csv`, `controllerblacklist.csv`, `test_load_mapping.json`, `options.ini`, `layout.xml`, `preselected_user`, `MicrosoftGame.Config` (eski Xbox GDK artığı), `GMEXT-GDK.html`, `GMEXT-Steamworks.html`, `input_license.txt`, `scribble_license.txt` — kullanıcıya dönük oyun metni içermez.

## 3. Metinler ve Kontrol Kodları

- **Ana kaynak:** `translations.ini` (`[english]`, 1.493 satır).
- **Kontrol kodları (`plugin.py`):**
  - Scribble köşeli etiketleri (`[delay]`, `[shake]`/`[/shake]`, `[wave]`/`[/wave]`, `[pulse]`, `[c_white]`/`[c_red]`/`[c_yellow]`, `[s_currency_spark]`, `[s_down_arrow]`, `[s_up_arrow]`, `[swap_image,N]`, `[change_skel,...]`, `[switch_song,...]`, `[stop_song]`, `[snd_*]`, vb. — 50 farklı etiket).
  - Dinamik yer tutucular: `$` (66 kez) ve `@` (4 kez — `1086`, `1272`, `550`, `2054`). Oyun çalışma anında bunları sayı, eşya adı veya Switch kontrolcü düğme simgesiyle (`[s_buttons,...]`) değiştirir.
  - Satır / paragraf sonu: `~` (satır sonu) ve `~~` (paragraf sonu). Ham `\n` / `\r` yasaktır (`forbids_newline = True`).
  - **Serbest kodlar (`movable_code`):** `$`, `@`, `[s_currency_spark]`, `[s_down_arrow]`, `[s_up_arrow]`. (Örn. anahtar `550`'de `$` ve `@` Türkçe söz dizimine göre yer değiştirebilir.)
  - **Aç/kapa çiftleri (`paired_code`):** `[shake]`/`[/shake]`, `[wave]`/`[/wave]`.
- **`game.win` `STRG` içindeki gömülü dizgeler (kapsam dışı teknik not):**
  - 43.451 dizgenin büyük çoğunluğu varlık/oda/betik adları ile Input/Scribble/Steamworks hata ayıklama dizgeleridir.
  - Az sayıda sabit kodlu İngilizce dizge (`3039..3046` jenerik/credits, `3016` `"Choose a Language:"`, `3563` `"Select Language:"`, `1775..1795` titreşim/rumble etiketleri, `2221..2222` `"PRESS A OR ENTER TO START"` / `"LOADING..."`, vb.) `STRG`'de bulunur. Ancak Switch sürümü **YYC** ile derlendiğinden (`CODE` chunk yok) GML dizge sabitleri derlenmiş `exefs/main` içinde bulunur; `STRG` yamalamak tek başına YYC derlenmiş sabitleri değiştirmeyebilir.

## 4. Fontlar (`game.win` `FONT` + `TXTR`)

17 font tanımı vardır; tamamı `TXTR` içindeki düz PNG atlaslarında durur:

| Font | Aile | Boyut | TXTR | Durum |
|---|---|---|---|---|
| `fnt_default` | Texturina | -28 | `TXTR[37]` | `ç ö ü Ç Ö Ü â î û Â` var; **`ğ Ğ ı İ ş Ş Î Û` eklendi** (153→161 glif) |
| `fnt_default2` | Texturina ExtraBold | -50 | `TXTR[40]` | `ç ö ü Ç Ö Ü â î û Â` var; **`ğ Ğ ı İ ş Ş Î Û` eklendi** (147→155 glif) |
| `fnt_default3` | Texturina Black | -35 | `TXTR[37]` | `ç ö ü Ç Ö Ü â î û Â` var; **`ğ Ğ ı İ ş Ş Î Û` eklendi** (153→161 glif) |
| `fnt_title` | Glass Antiqua | -172 | `TXTR[36]` | `ç ö ü Ç Ö Ü â î û Â` var; **`ğ Ğ ı İ ş Ş Î Û` eklendi** (146→154 glif) |
| `scribble_fallback_font` | Droid Sans Mono | -11 | `TXTR[38]` | Yalnızca ASCII; **18 harfin tamamı (`ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü â î û Â Î Û`) eklendi** (96→114 glif) |
| `fnt_sr`, `font_numbers`, `font_countdown` | Sayı/Sayaç | — | `TXTR[38..39]` | Yalnızca rakam ve `GO` (dokunulmaz) |
| `fnt_chinese`, `fnt_japanese`, `fnt_tchinese`, `fnt_korean`, `fnt_ru`, `fnt_ru_title` + `fnt_fixed_*` | CJK / Kiril | — | `TXTR[32..39]` | Diğer diller (dokunulmaz) |

- Tüm 5 Latin font `sdf_spread = 0` (düz anti-aliased RGBA bitmap) ve `kerning_count = 0` biçimindedir; her birinin kendi `TPAG` dikdörtgeninin altında geniş boş alan vardır, bu yüzden `TPAG` boyutları değişmeden yeni glifler doğrudan kendi atlasına yerleştirilir.
- Breve (`˘`) kalınlığı her fontun kendi `I`/`i` gövde kalınlığından ölçülür (Glass Antiqua ince, Texturina Black kalın yay alır).
- `unsupported_letters = ""` (harf dönüştürme kapalı).
- Yerel piksel önizlemesi üretilip gözle doğrulandı (`<oyun klasörü>/font_preview.png`).

## 5. Resimdeki Yazılar (`game.win` `SPRT`/`TXTR`)

- PC Türkçe yaması yalnızca `translations.ini` + `data.win` fontlarını içerir; çevrilmiş doku dosyası yoktur.
- Bağımsız taramada `game.win` içindeki 2.013 sprite'ın tamamı taranıp **13 yazılı sprite** tespit edildi ve eklenti `GraphicsSupport("grafik_temizleme", ...)` ile tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı (`turkce/` + `OKU.md` hazırlandı):
  1. `s_lang0.png` (`145×22`, `TXTR[134]`): **`ENGLISH`** (dil seçim ekranı düğmesi — öncelikli)
  2. `s_book_covers_0.png`..`3.png` (`359×472`, `TXTR[131/133]`): 4 hikâye kitabı kapağı (`THE WELL DWELLER`, `THE WITCH'S BARGAIN`, `THE DOLLMAKER`, `THE LOOKOUT TOWER`)
  3. `s_not_blank_ui_0.png`, `_12.png`, `_22.png`, `_31.png` (`77×104` / `76×101`, `TXTR[133/134]`): 4 küçük kitap simgesi
  4. `s_banner_sq1.png` (`486×128`, `TXTR[24]`): `HAPPY BIRTHDAY SQUINTON!`
  5. `s_wanted1.png` (`91×104`), `s_wanted2.png` (`91×102`, `TXTR[101]`): `WANTED` posterleri
  6. `s_logo.png` (`375×233`, `TXTR[133]`): `Well Dweller` ana başlık logosu (isteğe bağlı)
- Gevşek RomFS PNG'leri (`splash.png`, `SplashScreenImage.png`, `Square*Logo.png`, `StoreLogo.png`): yalnızca `Well Dweller` logo görseli.
- Not: Switch sprite dokuları mantıksal boyutun tam yarısı (0.5×) olarak `TXTR`'de saklanır; `orijinal/` çıktısı birebir `TXTR` piksel boyutundadır.

## 6. Video ve Program Kodu (ExeFS)

- **Videolar:** RomFS içinde video dosyası yoktur (0 video).
- **ExeFS (`Update v1.0.3`):** `main` (22.050.024 B, Build ID `9800A62AB3E6716BD5E0D174E3D00C0D9415AEA9`, `flags=0xbf`), `main.npdm`, `rtld`, `sdk` (NintendoSDK 22.2.0), `subsdk0` (NVIDIA/GLES/LLVM), `subsdk1` (nvmm). Base v0 `main` Build ID: `C66955CB8EB7C48507AB69C7D8B0DDE9A7EB9FB3`.
- `rtld`, `sdk`, `subsdk0`, `subsdk1` standart LZ4 (`flags=0x3f`) ile açılıp tarandı: 0 oyun arayüz dizgesi (yalnızca sistem/sürücü kütüphaneleri).
- **`main` NSO engeli (kanıtlı):** `flags = 0xbf` (bit 7 = `0x80`), bölüm başlığı `5A 42 49 43` (**`ZBIC`** — Nintendo Switch FW 22.0+ / SDK 22.2.0'a özel, Binary Interpolative Coding kullanan Zstd v1.5.7 türevi).
  - Hem `nxceviri.core.container.nso.decompress` (`LZ4BlockError: Error code: 9`) hem standart `zstandard` bu biçimi açamaz; açık kaynaklı `kinnay/zbic` paketi GPL-2.0 lisanslıdır ve projeye eklenemez.
  - Switch sistem uyarıları (Joy-Con bağlama, kullanıcı seçimi, kayıt alanı) Nintendo OS applet'leri tarafından sistem dilinde gösterilir; oyun metinleri `translations.ini` üzerindendir.

## 7. Mod Çıktısı ve Boyut Planı

- **Üretilen LayeredFS mod dosyaları (2 dosya, toplam ~234,43 MB):**
  - `atmosphere/contents/0100217023F6C000/romfs/translations.ini` (0,98 MB)
  - `atmosphere/contents/0100217023F6C000/romfs/game.win` (233,45 MB — `audiogroup_music.dat` 331 MB ve `audiogroup_ambient.dat` 31,8 MB dokunulmaz)
- **Boyut küçültme planı:** Mod ~234 MB olup GB düzeyinde değildir; bu yüzden doğrudan standart LayeredFS çıkışı yeterlidir ve en risksiz yoldur. Kullanıcı ileride boyutu ~5–10 MB düzeyine indirmek isterse, `game.win`'in `FONT` chunk büyümesi (`+1,1 KB`) nedeniyle ofset kayması içeren bölümleri segment eşleme tablosuyla (offset-translated `.delta`) sunan bağımsız bir `exefs/subsdk9` `nn::fs::ReadFile` kancası eklenebilir (`main` ZBIC açmayı gerektirmez).

## 8. Belirti → Neden → Çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| `nso.decompress` `main` üzerinde `LZ4BlockError: Error code: 9` veriyor | SDK 22.2.0 `main` NSO'su `flags=0xbf` ile `ZBIC` (BIC-FSE Zstd) sıkıştırmalıdır | `main` IPS yaması yapılmaz; tüm oyun metinleri `translations.ini` + font/grafik `game.win` üzerinden işlenir |
| `FONT` okunurken `tpag_ptr` yerine `0x3F800000` (1.0f) okunuyor | GM 2024 `FONT` başlığında `range_end` +24, `tpag_ptr` +28, `scale_x` +32, `glyph_count` +56 ofsetindedir | `gmwin.py`'de `tpag_ptr` +28 ve `range_end` +24 olarak sabitlendi |
| `SPRT[4]` okunurken çöküyor | Silinmiş sprite yuvası (`ptr == 0`) | `SPRT` yürütücüsünde `p == 0` atlanır ve `next_map` sıfır olmayan işaretçilerden kurulur |
| `key=550` çevirisinde `$` ve `@` sırası değiştiği için katı kod denetimi uyarı veriyor | `$` ve `@` ayrı adlandırılmış yer tutuculardır | `movable_code` `$` ve `@` için `True` döner; NXTR `tolerate_reorder` ile kayıpsız yazar |
| `fnt_title` (Glass Antiqua) üzerinde `ğ`/`Ğ` yayı çok kalın görünüyor | Sabit oranlı çizgi kalınlığı ince başlık fontuna kalın geliyordu | `font.py` `_measure_stroke_width` ile `I`/`i` gövde kalınlığını ölçüp breve çizgisini kalibre eder |
