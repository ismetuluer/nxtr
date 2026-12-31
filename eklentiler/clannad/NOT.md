# clannad eklentisi

Oyunun haritası: **kalıcı bilgi** (ne nerede, nasıl çözüldü). Bu oyuna gelen ajan dosyaları baştan didiklemeden
önce bunu okur.

## Oyun ve dosyalar

- **TitleID, base / güncelleme sürümü:** `0100A3A00CC7E000` (Base v0), `0100A3A00CC7E800` (Update v458752 / 1.0.7).
- **Motor:** Prototype / LucaSystem (`.PAK` arşivleri, ikili bayt-kod betikleri, `CZ2` LZW sıkıştırmalı font/grafik).
- **Arşiv yerleşimi:** RomFS'te toplam 23 dosya var: 19 `.PAK` dosyası + 4 açılış videosu (`movie/OP00*.webm`).
  - `SCRIPT.PAK` (update, 20.8 MB, 230 üye): tüm senaryo, seçim, tarih/değişken ve Dangopedia metinleri.
  - `FONT.PAK` (base, 204.1 MB, 68 üye): 12 `info*` tablosu (11 boyut: `57, 52, 50, 48, 46, 44, 40, 38, 34, 32, 24` + yinelenen `info24`) ve 56 `CZ2` atlası (5 font ailesi: `ゴシック`, `丸ゴシック`, `太丸ゴシック`, `明朝`, `モダン`).
  - Grafik arşivleri: `PARTS.PAK` (base, 116 üye), `PARTS2.PAK` (update, 117 üye), `SYSCG.PAK` (base, 42 üye), `SYSCG2.PAK` (base, 68 üye), `MANUAL.PAK` (update, 141 üye), `EVENTCG.PAK` (base, 632 üye), `OTHCG.PAK` (base, 2913 üye), `CHARCG.PAK` (base, 1131 üye), `BGCG.PAK` (base, 3 üye), `GENCG.PAK` (base, 0 üye).
  - Ses / gölgelendirici: `VOICE0/1/2.PAK`, `MUSIC.PAK`, `SE.PAK`, `SYSSE.PAK`, `SHADER.PAK`.
- **Dil dosyaları ve kaynak dil:** Tek oyun paketinde Japonca (`ja`) ve İngilizce (`en`) çift dilli olarak aynı betik komutlarının içinde saklanır. Varsayılan kaynak dil İngilizce (`en`).

## Metinler nerede

| Dosya / iç yol | Ne var | Satır (EN) | Durum |
|---|---|---|---|
| `SCRIPT.PAK>SEEN*`, `Z_SEEN*`, `Z_TEST` (216 betik) | `0x21` MESSAGE (103.175 diyalog/anlatım) ve `0x24` SELECT (318 seçim) | 103.493 | Kapsandı (`clannad`, `dogrula` geçti) |
| `SCRIPT.PAK>_VARSTR` | `0x1A` VARSTR (tarihler, rota/karakter adları, JP+EN çiftleri) | 106 | Kapsandı (`clannad`, `dogrula` geçti) |
| `SCRIPT.PAK>_KEYWORD` | `0x65` KEYWORD (Dangopedia 71 madde x 4 dizgi) | 284 | Kapsandı (`clannad`, `dogrula` geçti) |
| `SCRIPT.PAK>_VARNUM`, `_CGMODE`, `_SCR_LABEL`, `_VOICE_PARAM`, `_BUILD_COUNT`, `_TASK`, `_VOICEOTHER`, `_IMAGE_SUNOHARAX0..2`, `_ARFLAG`, `_QUAKE` (12 dosya) | İkili oyun tabloları / etiket / ses parametreleri (metin değil) | 0 | Kapsanmadı (metin içermeyen sistem tabloları) |
| ExeFS `main` (`SCRIPT.PAK>_SYSTEM_MENU`, yapı kimliği `CF38595316BAA425E792CE5CD122DFC6`) | Ayarlar / sistem menüsü UTF-8 (214) + UTF-16LE açılış uyarısı (1) | 215 | Kapsandı (`exefs.py` → IPS32, `dogrula` geçti) |

## Biçim

### LucaSystem `.PAK` arşivi (`SCRIPT.PAK`, `FONT.PAK`)
- `0x00`: `header_size` (`u32`) · `0x04`: `file_count` (`u32`) · `0x08`: `id_start` (`u32`) · `0x0C`: `block_size` (`u32`; `SCRIPT.PAK`=4, `FONT.PAK`=2048).
- `0x20`: `flags` (`u32`; `0x200` / `0x600` sıkıştırılmamış tablo + ad listesi) · `0x24`: `names_offset` (`u32` = `0x28 + file_count * 8`).
- `0x28`: `file_count` adet `(offset_in_blocks: u32, size_in_bytes: u32)`.
- `names_offset..header_size`: null sonlandırmalı CP932/ASCII dosya adları.

### LucaSystem Betik Bayt-Kodu (`SCRIPT.PAK` üyeleri)
- Her komut 2 bayt hizalıdır: `u16 length`, `u8 opcode`, `u8 flags`, `body[length-4]`; sonraki komut `pos + length + (length & 1)` ofsetindedir.
- Dizgi biçimi: `u16 char_count` + `UTF-16LE` + `\x00\x00`.
- Metin opcode'ları:
  - `0x21` (`MESSAGE`, `flags=3`): `body[0:6]` ön ek (`u16 line_id, u32 seq`), JP dizgi, EN dizgi, 1 bayt kuyruk.
  - `0x24` (`SELECT`): `body[0:10]` ön ek, JP dizgi, EN dizgi, 6 bayt kuyruk.
  - `0x1A` (`VARSTR`, `_VARSTR`): `body[0:4]` (`u16, u16 var_id`), 1 UTF-16LE dizgi.
  - `0x65` (`KEYWORD`, `_KEYWORD`, `sub_op=0x001B`): `body[0:6]`, 4 UTF-16LE dizgi (`key`, `title`, `desc1`, `desc2`).
- Kontrol kodları: `` ` `` ve `@` (konuşmacı çifti, `paired_code`), `$d` (satır sonu / seçenek ayracı), `$C[hex]` (renk), `$S<num>` / `$S` (boyut), `$K<num>` (Dangopedia bağlantısı, `movable_code`), `$w` (duraklama, `movable_code`), `$b` (kalın).
- **Atlama (JUMP) ofsetleri (geri yazarken otomatik güncellenir):**
  - Dosya içi (`inject`): `0x0F` (`GOTO`, `flags=0` → `body[0:4]`, `flags=1` → `body[2:6]`), `0x13` (`IF`, `body[nul+1:]`).
  - Dosyalar arası (`SCRIPT.PAK` `rebuild`): `0x10` (`SWITCH`), `0x15` (`JUMP`), `0x16` (`CALL`).

## Fontlar

- `python -m nxceviri.arac font` sonucu: genel taramada okunabilen font yok; `clannad` eklentisi `FONT.PAK` fontlarını `derived_files` ile kendisi yamalar (`unsupported_letters = ""`).
- `info<boyut>` (283.716 bayt): `u16 w, u16 h, u16 cols=100, u16 num_glyphs=7188`, `7188 * 3` bayt glif metrikleri, `u16[65536]` UCS-2 → glif kimliği tablosu, `(u8 x_off, u8 width)[65536]` UCS-2 → metrik tablosu.
- Türkçe harf durumu: `ç Ç ö Ö ü Ü â Â î Î û Û` **yerleşik olarak var**. Yalnızca **6 harf eksik: `ğ Ğ ı İ ş Ş`**.
- `CZ2` atlası: 100 sütun x 72 satır kare hücreler (`ch x ch`). Sıkıştırma: 1-bit bayrak (`0` → 15-bit kod, `1` → 18-bit kod) LSB-first LZW (sözlük `257`'den başlar).
- Yama (`eklentiler/clannad/font.py`): her `info` tablosunda ilk 400 glifteki 6 kullanılmayan yuva (`218, 219, 220, 221, 336, 337`) `ğ Ğ ı İ ş Ş` harflerine atanır (`info` boyutu sabit kalır). Her `CZ2` atlasının yalnızca Block 0'ı açılıp `g G i I s S ç Ç` piksellerinden türetilen 6 glif yazılır ve yalnızca Block 0 yeniden sıkıştırılır (Block 1..N bayt bayt korunur). Gerçek 204 MB `FONT.PAK` üzerinde 12 tablo + 56 CZ2 atlası yamalanıp yeniden okunarak doğrulandı (~107 sn).

## Resimdeki yazılar

- Yazılı görsel envanteri (`eklentiler/clannad/graphic_targets.json`, toplam **837** görsel):
  - `PARTS.PAK`: 5 görsel (`PARTS__64006.png`..`PARTS__64111.png` — `CZ0`/`CZ1`/`CZ3`)
  - `PARTS2.PAK`: 2 görsel (`PARTS2__CONFIG_BG_EN.png`, `PARTS2__CONFIG_TAB_EN.png` — `CZ0`/`CZ1`)
  - `SYSCG.PAK`: 6 görsel (`SYSCG__60015.png`..`SYSCG__60023.png` — `CZ0`/`CZ3`)
  - `EVENTCG.PAK`: 50 görsel (`EVENTCG__1247.png`.. — `CZ3`)
  - `OTHCG.PAK`: 774 görsel (`OTHCG__25001.png`.. — `CZ3`/`CZ0`)
- Biçimler (`eklentiler/clannad/resim.py`): `CZ0` (ham RGBA/8bpp), `CZ1` (16-bit LE LZW), `CZ3` (16-bit LE LZW + `colorblock` şerit satır-farkı), ham `PNG`.
- Klasör düzeni: `<oyun klasörü>/grafik_temizleme/orijinal/` (837 PNG tek düz klasörde çıkarıldı) ve `<oyun klasörü>/grafik_temizleme/turkce/` (değişen PNG'ler dışa aktarmada otomatik olarak ilgili `.PAK` dosyasına geri yazılır).

## Video ve program kodu

- `movie/OP00*.webm`: 4 açılış videosu (`OP00.webm`, `OP00_51.webm`, `OP00_EN.webm`, `OP00_EN_51.webm`).
- ExeFS `main`: yapı kimliği `CF38595316BAA425E792CE5CD122DFC6` (Update 1.0.7). 215 sistem/ayar metni `SCRIPT.PAK>_SYSTEM_MENU` sanal üyesiyle çeviri tablosuna dahil edilir; dışa aktarmada `exefs_patches(code)` ile `CF38595316BAA425E792CE5CD122DFC6.ips` (IPS32, `0x212820` sonrası 16-bayt hizalı veri + AArch64 `ADRP+ADD` ve `.rela.dyn` yönlendirmeleri) üretilir.

## Mod çıktısı

- Atmosphère (tam mod): `atmosphere/contents/0100A3A00CC7E000/romfs/SCRIPT.PAK`, `FONT.PAK`, grafik PAK'ları (`PARTS`, `PARTS2`, `SYSCG`, `EVENTCG`, `OTHCG`, `MANUAL`), `movie/OP00_EN*.webm` ve `atmosphere/exefs_patches/CLANNAD_TR/CF38595316BAA425E792CE5CD122DFC6.ips`.
- Atmosphère (küçük delta mod — 506,8 MB, %80,1 küçülme): `EVENTCG.PAK`, `OTHCG.PAK` ve `FONT.PAK` yerine `romfs/tr_delta/*.delta` + `exefs/subsdk9` (3,6 KB bağımsız `nn::fs` kancası, Skyline/`main.npdm` gerektirmez).
- Emülatör: `0100A3A00CC7E000/<Mod Adı>/romfs/...` ve `0100A3A00CC7E000/<Mod Adı>/exefs/CF38595316BAA425E792CE5CD122DFC6.ips`.
- **Cihaz durumu:** Switch'te doğrulandı — betikler (103.445 satır), Türkçe fontlar (`y_off` hizalı), 936 grafik (Kılavuz ve Hayal Dünya 2 dahil), Ayarlar menüsü IPS yaması (193 satır), Türkçe açılış videoları ve 506,8 MB `subsdk9` delta modu sorunsuz çalışıyor.

## Belirti → neden → çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| `0x15`/`0x16`/`0x10` başka betik dosyasına bayt ofsetiyle atlıyor | LucaSystem betikleri arası atlamalar mutlak bayt ofseti taşır | `SCRIPT.PAK` `rebuild` aşamasında tüm betiklerin eski→yeni ofset haritası çıkarılıp tüm dosyalar arası atlamalar güncellenir |
| `CZ2` sıkıştırması `code >= 32768` eşiğinde standart 16-bit LZW ile açılmıyor | LucaSystem `CZ2` 1-bit bayraklı (`0`→15-bit, `1`→18-bit) LSB-first LZW kullanır | `cz2.py` içinde 15/18-bit bayraklı LZW açıcı/yazıcı uygulandı |
| `detect_script_head` ilk 64 baytı aşan 2. veya 3. komutta `False` dönüyordu | `checked == 1` şartı 2-3 kısa komuttan sonra uzun `0x21` gelen betikleri eliyordu | `pos > len(head)` durumunda `checked >= 1` kabul edildi; `_` ile başlayan metin dışı sistem tabloları elendi |
| Uygulamada "Metinleri Tara" "desteklenmeyen biçim" verdi (`dogrula` geçtiği hâlde) | `scanner.py` özel arşiv üyelerini `detect()`'e `arşiv>üye` yerine yalnızca `üye` adıyla (`SEEN0414`) gönderiyordu | `plugin.detect` hem `SCRIPT.PAK>üye` hem de uzantısız doğrudan `üye` adını kabul edecek şekilde düzeltildi |
| Oyun açılışta `SWITCH.nss + 0x1121e8` / `User Break` (`AbortImpl`) ile çöktü (`IPS` silinince açıldı) | `.data` bölümündeki `0x212640..0x232640` aralığı `uint16_t sjis_to_utf16[65536]` tablosudur; açılıştaki `0x003090` döngüsü bu aralıktaki her sıfır olmayan 2-bayt hizalı `u16` için `reverse_table[u16] = i` yazar. Tek uzunluklu ASCII/UTF-8 dizgisinin sonundaki `(harf, 0x00)` = `0x00XX` (veya UTF-16LE ASCII) ters tabloda `'t'`/`'u'`/`'s'` gibi harfleri ezip `texture2d.vsbin` / `fill.vsbin` shader yüklemesini bozuyordu | `exefs.py` UTF-8 dizgilerini `0x213000..0x21F000` içinde `\x00` bitiricisi **çift** adrese gelecek şekilde hizalar (`len(raw) % 2 == 1` ise tek adresten başlar -> sıfır `< 0x0250` taşma); UTF-16LE açılış uyarısını `.ro` içindeki özgün yerine (`0x1e79cc`) yazar |
