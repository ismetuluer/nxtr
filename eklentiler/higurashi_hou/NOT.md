# Higurashi no Naku Koro ni Hou (`0100F6A00A684000`) — Oyun Haritası

## Sürüm ve Kimlikler
- Base TitleID: `0100F6A00A684000` (v0), ExeFS `main` build ID: `2676EE963BFBA82DFE1E117412E3B99800000000`
- Update TitleID: `0100F6A00A684800` (v262144), ExeFS `main` build ID: `255F1313E400E1315AF9B4B4DDC73F4EC7AFCE62`
- DLC TitleID: `0100F6A00A685001` (v0)
- İngilizce referans yamanın IPS dosyası (`215EEA8204AEEFCF09FD193A7EC7A070.ips`) farklı bir sürüme aittir; bu eklenti `v262144` sürümünü hedefler.

## Arşiv Yerleşimi (Entergram `ROM2`)
- `data.rom` (7.0 GB, `data_align=512`): 120.440 dosya (`main.snr` 17.41 MB, `newrodin.fnt` 16.30 MB, 503 `.txa`, 1.307 `.pic`, 239 `.bup`, 19 `.msk`, 12 `.mp4`, 118.357 `.nxa`).
- `patch.rom` (88.0 MB, `data_align=512`): 124 dosya (`main.snr` 26.10 MB, 13 `.txa`, 3 `.pic`, 107 `.nxa`). Güncelleme sürümü buradadır.
- `append.rom` (1.3 GB, `data_align=512`): 5.181 dosya (`append.txt`, 676 `.pic`, 122 `.bup`, 23 `.msk`, 2 `.mp4`, 4.357 `.nxa`).
- `ROM2` başlığı: `b"ROM2"` + `u32 version` + `u32 dir_size` + `u32 data_align` + 16 bayt.
  - Dizin girişi: `(name_off_flags, offset_units, size)` (`bit31` = dizin; dizin ofseti = `0x20 + (offset_units << 4)`, dosya ofseti = `offset_units * data_align`).
- Boyut küçültme: `exefs/main` yerel olarak `patch.rom` destekler (`rodata` @ `0x1423E2`). Değişen `main.snr` ve yamalanmış `newrodin.fnt` `patch.rom` içine (`data_align=1`) yazılır; 7.0 GB `data.rom`'a dokunulmaz.

## Kaynak Dil ve Metinler
- Kaynak dil: **Japonca (`ja`)**.
- `main.snr` (`patch.rom` 26.10 MB, `data.rom` 17.41 MB): **Shift-JIS (CP932)** kodlamalı.
  - Kontrol kodları: `@v…\.` (ses), `@r` (satır sonu), `@k` (bekle), `@|`, `@y`, `@c`, `@s`, `@w`, `@b`, `@x`, `@o`, `@a`, `@t`, `@z`…
  - `extract` bunları `⟦n⟧` yer tutucularına ayırır; `inject` ham baytları birebir korur.
  - Türkçe kodlama: `0x8540..0x8551` (18 ardışık boş Shift-JIS yuvası) → `ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â Â î Î û Û`.
- `exefs/main` (`.rodata`): **1.617 adet UTF-8 Japonca dizgi** (`@r` satır sonlu); Shift-JIS eşleşmesi yok.

## Font (`data.rom/newrodin.fnt` — `FNT4`)
- 65.536'lık doğrudan **UCS-2 / UTF-16 BMP** ofset tablosu (`0x10..0x40010`); boş glif ofseti `0x00040010`.
- 7.679 glif (ASCII 95, Latin-1 10, Hiragana 87, Katakana 90, CJK 6.682, Full/Halfwidth 163).
- Glif başlığı (10 bayt): `x_off(i8), y_off(u8), width(u8), height(u8), advance_x(u8), reserved(u8), tex_w(u8), tex_h(u8), compressed_len(u16)`.
- Latin harfler **doğal orantılıdır** (`A`=84, `W`=104, `g`=71, `i`=27, `あ`=100).
- Piksel verisi: 4 mipmap seviyesi (4-bit alfa, `0x11` katları), LSB-first LZSS (`len=(b0>>2)+3`, `dist=(((b0&3)<<8)|b1)+1`).
- **Türkçe harf durumu:** Orijinalde 18/18 eksik; `font_fnt4.py` tüm 18 harfi taban Latin gliflerinden türetip fontun sonuna (+27.7 KB) ekler.

## ExeFS `main` Yaması (`exefs_patch.py`)
- `v262144` Shift-JIS → UCS-2 tablosu VA: `0x1538E4`.
- `0x8540..0x8551` (18 yuva, orijinalde `0x30FB`) → VA `0x153EC4` (IPS32 dosya ofseti `0x153FC4`, 36 bayt).

## Grafikler ve Videolar
- `TXA4` (`adv.txa`, `manual.txa`, `config.txa`, vb.): 4+12 LSB-first LZSS (`ln=(b0>>4)+3`, `dist=(((b0&0xF)<<8)|b1)+1`), açılınca 1024 bayt BGRA palet + `w×h` 8-bit indeks. Giriş 0 uzunluğu `data[0x20]` alanında saklanır (`adv.txa`: `0x18`, `config.txa`: `0x1C`).
- `PIC4` (`picture/t/`, `picture/c/`): `coord` alanında `x = coord & 0xFFFF`, `y = (coord >> 16) & 0xFFFF`; her tile `flags` alanının alt baytına göre ayrılır:
  - `(flags & 0xFF) == 3`: 32 bayt başlık + 4+12 LSB-first LZSS (`1024B BGRA palet + align4(bw)×bh` 8-bit indeks, 1-px kenarlıklı `bw×bh`). Orijinal Japonca `data.rom` dosyalarında üst bitler doludur (`0x10003`); yalnızca alt bayt kontrol edilir.
  - `(flags & 0xFF) == 2`: sparse-rect (mask-strip) tile — 20 bayt başlık (`type, n_a, n_b, fmt_hi, x0, y0, bw, bh, data_len`) + dikdörtgen tablosu + 4+12 LSB-first LZSS (`1024B BGRA palet + align4(bw)×bh` indeks düzlemi + `align4(bw)×bh` 8-bit alfa düzlemi). `txa_pic.py` hem `type=3` hem `type=2` okur (`rebuild_pic4_from_image` şu an `type=3` üretir).
- `data.rom` + `patch.rom`: 503 `.txa` (22 kök + 481 `quiz/*.txa`), 1.307 `.pic` (`t`: 223, `c`: 17, `e`: 264, `a`: 78, `q`: 51, `x`: 46, `eye`: 16, `s`: 16, kök: 596), 12 `.mp4` (`mv01`–`mv12`).
- DLC `append.rom`: 676 `.pic` (`org/1`: 306, `org/2`: 334, `org/3`: 18, `org/houp`: 13, `org`: 4, `q`: 1), 2 `.mp4` (`mv13-cs`, `mv13-pc`).
- İngilizce modun atladıkları: `manual.txa`, `effects.txa`, `quiz.txa`, `splash.txa`, `systex.txa`, 481 `quiz/*.txa`, `picture/t/` (4: `ad003`, `ad004`, `ad005`, `hazi_fre`), `picture/c/` (9: `end04_hir`, `end07_yoi`, `end10_mio1`, `end11_mio2`, `end13_kot`, `end14_tok`, `end15_end`, `end16_kam`, `end17_hin`).
- Çıkarılan orijinaller: `<oyun klasörü>/grafik_temizleme/orijinal/` (**1.317 PNG**, düz klasör; `type=2` olan 17 boş `picture/t/` PNG'si çözülmüş hâlleriyle değiştirildi).
- **Remilya/Higurashi Türkçe grafik doğrulaması (gözle kontrol edildi):**
  - `turkce/` klasörüne **68 doğrulanmış `picture/t/` PNG'si** aktarıldı (`day_1/2/10/11`, `hima_aka1/2`, `ma_1/2/3`, `mina_katari1..24`, `omo1_1..5`, `omo2_1/2`, `si_saikorosi`, `takano_1..8`, `mea_are1..4`, `mea_dokuhaku1..7`, `mea_note0..6,8`). 4:3 olan `day_*` ve `omo*` (11 dosya) en-boy oranı bozulmadan 1920×1080 tuvale ortalanıp kenar rengiyle dolduruldu.
  - `turkce_dlc/` klasörüne **1 doğrulanmış DLC (`append.rom`) PNG'si** aktarıldı: `pic__picture_org_3_si_saikorosi_long.png` (`collect_turkish_graphics` şu an yalnızca `patch.rom` paketlediği için ayrı tutuldu).
  - **Dışlanan / bekletilen yanlış veya sorunlu eşleşmeler (44 dosya):**
    - `maturi_txt1..13` (17 dosya, `txt2b/2c/3b/6b/6c/10b` dahil): Switch `picture/t/` metinleri Remilya'daki metinlerden tamamen farklı.
    - `txa__kakera__54.png`: isim çakışması (`kakera` parçası vs metin kartı `54`).
    - `oni_gomen1..3.png`: `monologue_oni1..3` ile içerik uyuşmuyor.
    - `wagabu.png`, `si_maturi1.png`, `si_maturi2.png`: anlam/şiir tamamen farklı.
    - `mea_note7.png`: Remilya PNG'sinde `mea_note6`'dan kopyala-yapıştır fazladan satır var.
    - `mea_s57a/b`, `mea_s58a/b` (4 dosya): Switch metin bölmeleri Remilya'dan farklı (`57a`=`M.S. 1982` vs 4. yıl metni).
    - `ta_3a1..3`, `ta_3b1..3`, `ta_4a..d` (10 dosya): 1920×72 şeritler, metinler tamamen farklı.
    - `oni_usoda.png`: doğru eşleşme (`嘘だッ!` ↔ `YALAN!`), ancak Switch orijinali **beyaz**, Remilya **siyah** (koyu sahnede okunurluk riski nedeniyle bekletildi).
    - `pic__picture_org_1_tatari_list.png`: başlık büyük ölçüde İngilizce (`Great Hinamizawa Disaster...`), bekletildi.
    - `pic__picture_org_2_matu_t1.png`: arka plan sanatı farklı (gece vs gün batımı), bekletildi.
  - Kalan 102 Remilya PNG'si Switch `ROM2` içinde ad olarak yok (PC'ye özgü `gettip_*`, `onik001..005`, `monologue_*`, `meaed*`, `omake_*`, `tuika_*`, vb.); 72 tanesi yalnızca `append.rom` DLC Klasik Mod (`picture/org/*_j.pic`) içinde yer alır.

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| `ROM2` okurken çöp baytlar geliyor | `data.rom`/`patch.rom`/`append.rom` `data_align=512`, `patch.rmm` `data_align=1` | `hdr[0x0C]` alanındaki `data_align` ile çarp |
| `main.snr` UTF-8 ile okunmuyor | `main.snr` Shift-JIS (CP932), yalnızca `exefs/main` UTF-8 | `snr.py` CP932 + `0x8540..0x8551` Türkçe eşleme kullanır |
| Türkçe harfler `main.snr`'de kodlanamıyor | Shift-JIS Türkçe harfleri içermez | `0x8540..0x8551` → UCS-2 IPS32 yaması + `FNT4` 18 glif yaması |
| `FNT4` açılış boyutu `tw*th`'den büyük | 4 mipmap seviyesi art arda saklanıyor | `mipmap_total_size(tex_w, tex_h)` kullan |

## Durum ve Sınırlar
- `snr.py` + `snr_vm.py` **v0.2.0 — TAM UZUNLUK-BAĞIMSIZ `relocator`**:
  - `patch.rom>main.snr` (26.10 MB, `v262144`, `unk2=65`): **1.758.146 talimat**, **193.507 girdi** (`MSGSET` 190.588 + `SAVEINFO` 1.227 + `SELECT` 268 + `MSGADD`), **108.233 `CodeAddress` hedefi**, **`0` geçersiz hedef**.
  - `data.rom>main.snr` (17.41 MB, `v0`, `unk2=63`): **159.354 girdi** (`MSGINIT` otomatik 1×`NumberSpec`).
  - Kalıcı anahtarlar (`m:000000`, `a:000000`, `sv:000000`, `st:000000`, `si:000000#0`) relocation'da asla kaymaz.
  - Higurashi Switch `SNR` farkları (`DCNick3/shin` Umineko referansına göre): `0x85` v0=1×NS / v262144=3×NS, `0x86` +1 extra `NumberSpec`, `0x8C` `U16String`, `0x8D` `U8String`+`U8StringArray`, `0x9C` `U8String`, `0xA0` `U8String`, `0xC5` 1×NS, `0x4A` `u8` count, `0xFF` `U8String`, özel komutlar `0x8B`, `0xC8`, `0xD0..0xDB`.
  - `FIXUP` (`｢｣ｱｲｳ...` ↔ `「」あいう...`) okurken hiraganaya açılır; değişmeyen satırlar orijinal ham baytlarıyla korunur.
- `remilya_import.py`: `07th-mod` `OutputLine` (`jp -> tr`) eşleştirme yardımcısı (`onik_000.txt` üzerinden **47 gerçek Türkçe satır** 26.1 MB `patch_main.snr` içine uzunluk-bağımsız enjekte edildi: `+1.480` bayt).
- **Cihazda/emülatörde denenmedi.**
