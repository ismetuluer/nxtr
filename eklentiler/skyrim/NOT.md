# The Elder Scrolls V: Skyrim (Switch) — Oyun Haritası

- **TitleID (Ana oyun):** `01000A10041EA000` (v0)
- **TitleID (Güncelleme):** `01000A10041EA800` (v393216 / 1.1.404.0)
- **TitleID (DLC Anniversary Edition):** `01000A10041EB009` (v65536)
- **Motor:** Creation Engine (Bethesda)
- **Kaynak dil:** İngilizce (`ENGLISH`, tek iz; ayrı US/EU izi yok)
- **Cihazda deneme:** Switch'te doğrulandı (ürün sahibi, 2026-12): 10 MB'lık ESL + tek BSA + gevşek font yöntemiyle ana oyun, DLC'ler, Creation Club (`Camping`, `Fishing` dahil) metinleri ve yamalı Türkçe fontlar (`ğ Ğ ı İ ş Ş ç ö ü`) eksiksiz çalıştı.

## Arşiv yerleşimi

RomFS'te 196 dosya (~12.4 GB):
- **89 adet `.bsa` (BSA v105, SSE/Switch biçimi, LZ4 frame sıkıştırmalı veya sıkıştırmasız):**
  - `Data/Skyrim - Interface.bsa` (108.3 MB, `aflags=0x3`, sıkıştırmasız): ana oyun + resmi DLC'ler (`skyrim`, `update`, `dawnguard`, `hearthfires`, `dragonborn`, `hyrule`) için 165 string dosyası (18 İngilizce), `interface/translate_*.txt` (9 dil), `interface/fontconfig*.txt`, `interface/fonts_*.swf` ve 180 kumanda simgesi `.dds`.
  - 75 adet `Data/cc*.bsa` (Creation Club / Anniversary Edition, `aflags=0x83` / `0x87`): her birinde 27 string dosyası (3 İngilizce), toplam 225 İngilizce string dosyası.
  - Diğer 13 büyük BSA (`Voices_en0/1`, `Sounds`, `Textures0-3`, `Meshes0/1`, `Misc`, `Shaders`, `Animations`, `Hyrule`): metin içermez.
- **81 adet `.esm` / `.esl` (TES4):** Tümü `Localized` bayraklı (`flags & 0x80 == 0x80`); gömülü metin yok, tüm metinlerini BSA içindeki string tablolarından okur.
- **9 adet gevşek `Data/Interface/Translate_*.txt`:** UTF-32LE BOM (`FF FE 00 00`) kodlamalı `$KEY\tVALUE` arayüz çevirileri. Gevşek `Translate_ENGLISH.txt` (659 satır) güncelleme ile eklenmiş olup BSA içindekini (658 satır) geçersiz kılar.
- **Diğer dosyalar:** `Skyrim.ini` + 9 dil `.ini`, `Data/Interface/StartMenu.swf`, `Data/Video/BGS_Logo.bik`, `BatchFiles/*.txt`, `*.ccc`.

## Metinler nerede?

1. **`.strings` (NUL sonlandırmalı UTF-8):** Eşya, yer, karakter, büyü, görev adları ve kısa arayüz etiketleri. Anahtar: 8 haneli hex `StringID`.
2. **`.dlstrings` (uzunluk önekli UTF-8):** Kitaplar, notlar, eşya/büyü açıklamaları, yükleme ekranı ipuçları. Anahtar: 8 haneli hex `StringID`.
3. **`.ilstrings` (uzunluk önekli UTF-8):** Diyalog satırları ve altyazılar. Anahtar: 8 haneli hex `StringID`.
   - Toplam 76 BSA'da 243 İngilizce string dosyası, **99.500 satır**, tamamı geçerli UTF-8, yinelenen StringID yok.
4. **`Data/Interface/Translate_ENGLISH.txt` (659 satır) ve `Data/Skyrim - Interface.bsa>interface/translate_english.txt` (658 satır):** UTF-32LE BOM, CRLF, `$KEY\tVALUE`. İki yinelenen anahtar (`$Download`, `$Downloading`) `#2` ekiyle ayrılır.
5. **Kontrol kodları:** `<font ...>`, `</font>`, `<b>...</b>`, `<i>...</i>`, `<p>...</p>`, `<div>...</div>`, `<br>`, `<img ...>`, `<Alias=...>`, `<Global=...>`, `<mag>`, `<dur>`, `<50>`, `[pagebreak]`, `%s`/`%d`. Aç/kapa etiketleri `paired_code`, adlandırılmış oyun değişkenleri `movable_code` ile desteklenir.

## Fontlar

- `Skyrim_en.ini` → `Interface\FontConfig.txt` → `interface/fonts_console.swf` + `interface/fonts_en.swf` (`Data/Skyrim - Interface.bsa` içinde).
- `interface/fonts_en.swf` (CWS / zlib sıkıştırmalı SWF v10, `DefineFont3` Tag 75 + `DefineFontAlignZones` Tag 73):
  - **5 ana Latin font:** `Futura CondensedLight` (id=1), `Futura Condensed` Normal (id=3), `Futura Condensed` Bold (id=5), `SkyrimBooks_Gaelic` (id=9), `SkyrimBooks_Handwritten_Bold` (id=11).
  - Yerleşik Türkçe harfler: `ç ö ü Ç Ö Ü` (ve şapkalı `â î û Â Î Û`).
  - Eksik Türkçe harfler: **`ğ Ğ ı İ ş Ş`**.
  - **Uygulanan yama (`eklentiler/skyrim/font.py`):** 5 ana Latin fontun `DefineFont3` vektör gliflerine `ğ Ğ ı İ ş Ş` eklenir (`i` noktasız gövde, `I`+nokta, `s`/`S`+`ç` çengeli, `g`/`G`+vektör kavis), `CodeTable` Unicode sırasına göre sıralanır, `DefineFontAlignZones` (Tag 73) glif indeksleri paralel güncellenir, `interface/fontconfig.txt` içindeki `validNameChars` genişletilir ve `derived_files` üzerinden `Data/Skyrim - Interface.bsa` içine yazılır. Yeniden okunarak 5 fontta 0 eksik harf doğrulandı; `unsupported_letters = ""`.
  - Diğer 7 font fantastik alfabe/sembol fontudur (`Dragon_script`, `Daedric`, `Dwemer`, `Falmer`, `SkyrimSymbols`, `Mage Script`, `SkyrimBooks_Unreadable`); dokunulmaz.

## Resimdeki yazılar

- `Data/Skyrim - Interface.bsa` içinde 180 adet `interface/exported/*.png.dds` (kumanda/düğme simgeleri, metin içermez).
- Oyun arayüzü Scaleform SWF + vektör font tabanlı olduğundan menü ve başlıklar resim değil metin/fonttur.

## Video ve program kodu

- `Data/Video/BGS_Logo.bik`: Bethesda açılış logosu (çeviri gerekmez).
- `exefs/main`: program koduna gömülü çevrilecek metin tespit edilmedi.

## Mod çıktısı

- Değişen BSA dosyaları (`Data/Skyrim - Interface.bsa` — font yaması dahil — ve çeviri içeren `Data/cc*.bsa`) + `Data/Interface/Translate_ENGLISH.txt` LayeredFS `romfs/` altına yazılır.

## Belirti → neden → çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| `Translate_ENGLISH.txt` UTF-16LE olarak okununca bozuluyor | Switch sürümünde dosya UTF-32LE BOM (`FF FE 00 00`) ile kodlu | BOM'a bakarak UTF-32LE / UTF-16LE otomatik algıla ve aynı kodlamayla geri yaz |
| `.dlstrings`/`.ilstrings` havuzu ham UTF-8 çözülünce hata veriyor | Her dizginin başında 4 baytlık `uint32` uzunluk öneki var | Önce `uint32` uzunluğu oku, sonra metni UTF-8 çöz |
| `fonts_en.swf` yamalanınca oyun fontu bozulabilir | `DefineFont3` yanında `DefineFontAlignZones` (Tag 73) her glif için 10 baytlık paralel kayıt tutar | Yeni glifler eklenip `CodeTable` sıralanınca Tag 73 kayıtlarını aynı glif indeks haritasıyla güncelle |
| `Daedric`/`Dwemer` rün fontları gereksiz yamalanıyor | Rün fontlarında ASCII `iIsSgG` var ama Latin-1 `çöü` yok | Yalnızca `iIsSgGçöü` içeren Latin fontları yama |
| Gevşek dosyalar (`Data/Strings/`) veya `Skyrim.ini` BSA'sı Creation Club metinlerini (`Camping`, `Fishing`) ezmiyor | Creation Club `.bsa` arşivleri (`aflags=0x83`) kendi `.esm`/`.esl` eklentileriyle en sonda yüklenip önceki arşivleri ezer | 53 baytlık boş `Data/SkyrimTurkce.esl` + 9,5 MB `Data/SkyrimTurkce.bsa` oluşturup `Data/Skyrim.ccc` ve `[01000A10041EB009] Skyrim_aoc.ccc` sonuna ekle |
| `SkyrimTurkce.bsa` içindeki yamalı `fonts_en.swf` Türkçe harfleri göstermiyor | Scaleform fontları oyun açılışında `.ccc` eklentilerinden önce `Skyrim - Interface.bsa`'dan yüklenir | `Skyrim.ini` (`bInvalidateOlderFiles=1`) + gevşek `Data/Interface/fonts_en.swf` ve `Data/Interface/FontConfig.txt` ekle (~10 MB toplam mod) |
