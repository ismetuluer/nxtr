# p4g eklentisi

Oyunun haritası: **kalıcı bilgi** (ne nerede, nasıl çözüldü).

## Oyun ve dosyalar

- **TitleID, base / güncelleme sürümü:** `010062B01525C000` (Base v0), `010062B01525C800` (Update v131072 / 1.0.2).
- **Arşiv yerleşimi:** RomFS'te toplam 12 dosya var:
  - `data_e.cpk` (118,6 MB, 1.915 üye) — **İngilizce üst katman CPK arşivi** (metinler + İngilizce `font0.fnt` burada).
  - `data.cpk` (6,7 GB, 47.184 üye) — Ana oyun verisi (dokular, modeller, sesler, Japonca temel dosyalar).
  - `data_movie.cpk` (1,3 GB) — Videolar.
  - `data_de.cpk`, `data_es.cpk`, `data_fr.cpk`, `data_it.cpk`, `data_c.cpk`, `data_ck.cpk`, `data_k.cpk` — Diğer dil üst katmanları.
  - `sysdat.cpk` (84 KB) — Shader'lar (`shaders/`).
  - `data_cri/sound/adx2/common.acf` (6,5 KB) — Ses yapılandırması.
- **Dil ayrımı:** Dil başına ayrı CPK dosyası kullanılır (`data_e.cpk` = İngilizce). Eklenti yalnızca `data_e.cpk` üzerinde çalışır (`path_language`: `data_e.cpk` → `"en"`).

## Metinler nerede

| Dosya / iç yol (`data_e.cpk`) | Ne var | Biçim | Durum |
|---|---|---|---|
| `commu/msg_POEM.bmd` | Şiir mesajları | `MSG1` | Kapsandı |
| `event/**/*.PM1` (1.027 dosya) | Olay/ara sahne diyalogları | `PMD1` → gömülü `MSG1` (bölüm 6) | Kapsandı |
| `event_data/**/*.bf`, `field/**/*.bf` vb. (490 üst + 181 PAK içi) | Akış betiği diyalogları | `FLW0` → gömülü `MSG1` (bölüm 3) | Kapsandı |
| `battle/BSV105.BVP`, `battle/BSV108.BVP` (+ `battle_pack*.bin` içi 2) | Savaş konuşma paketleri (500'er yuva) | `BVP` → 500× `MSG1` | Kapsandı |
| `init.bin` (`init/datMsg.pak`, `event/cmm.bin`) | Eşya/beceri yardımları (13 `.bmd`), Social Link `.dat` tabloları | `PAK v1` → `PAK v2` → `MSG1` / `.dat` | Kapsandı |
| `init_free.bin` (`battle/MSG.TBL`, `battle/AICALC.TBL`, `init/itemtbl.bin`, `init/cmpTable.bin`, `init/fclTable.bin`, `field/script/*.bf`, `*.arc`) | Arcana/beceri/düşman/Persona/eşya adları, savaş AI betikleri, menü/tesis tabloları (`.ctd`/`.ftd`) | `PAK v1` → `TBL` / `itemtbl` / `PAK v2` / `FLW0` / `MSG1` | Kapsandı |
| Diğer `.bin` / `.arc` / `.pac` / `.pack` (150 PAK) | Bölüm/tesis/savaş/sonuç metinleri | `PAK v1` (252B ad, 64B hiza) ve `PAK v2` (`u32` sayı + 32B ad) | Kapsandı |
| `dict/nEntry.arc>namedic_dat.txt` | Japonca kanji sözlüğü (Shift-JIS) | Düz metin (Japonca) | Kapsanmadı (İngilizce değil) |
| `FILELIST_hash.hflc` | Dosya hash listesi | İkili tablo | Metin değil |
| `*.tmx`, `*.dds`, `*.spr`, `*.png` | Dokular/arayüz resimleri | Grafik | Ayrıntı: Resimdeki yazılar |

## Biçim

- **Kodlama:** Tek bayt ASCII (`0x20..0x7E`, `\n=0x0A`) + 2 bayt Atlus P4G glif kodlaması (`0x80..0xEF`, `0x80..0xFF`; `glif_indeksi = (b1 - 0x80) * 128 + (b2 - 0x80)`).
  - Yerleşik Latin harfler `0x9C` bloğundadır: `ç` (`9C E1`), `Ç` (`9C C2`), `ö` (`9C F0`), `Ö` (`9C D1`), `ü` (`9C F5`), `Ü` (`9C D6`), `â` (`9C DC`), `Â` (`9C BD`), `î` (`9C E8`), `Î` (`9C C9`), `û` (`9C F4`), `Û` (`9C D5`).
  - Yamalanan 6 Türkçe harf kullanılmayan `0x9C` yuvalarına yerleştirilir: `ı` (`9C F1`, 3697), `İ` (`9C F2`, 3698), `ş` (`9C F3`, 3699), `Ş` (`9C F8`, 3704), `ğ` (`9C F6`, 3702), `Ğ` (`9C F7`, 3703).
- **MSG1 (`.bmd`):** 32B başlık (`<II4sIIIIHH`), girdi tablosu `(tür, ofset)`, diyalog (tür 0: 24B ad + sayfa sayısı + konuşmacı kimliği + sayfa ofsetleri + metin) ve seçim (tür 1: 24B ad + seçenek sayısı + desen + ofsetler + metin), konuşmacı tablosu, yeniden konumlandırma tablosu (`reloc`).
- **Kontrol kodları:** `0xF1..0xFF` ile başlayan bayt dizileri; uzunluk = `(b & 0x0F) * 2` bayt (`0xF1 0x41` başla, `0xF1 0x21` bitir, `0xF2 0x01` renk, `0xF2 0x05` konuşmacı/portre, `0xF1 0x24/0x25` kahraman adı vb.). Bilinmeyen 2 baytlık glifler de `⟦n⟧` olarak korunur.
- **FLW0 (`.bf`):** Bölüm 3 gömülü `MSG1`, bölüm 4 etiket dizgileri (sona kaydırılır).
- **PMD1 (`.pm1`):** Bölüm 6 gömülü `MSG1`. Yeni `MSG1` eskisinden küçük/eşitse yerinde güncellenir; büyükse dosya sonuna (16B hizalı) eklenir, böylece bölüm 7/8/9 içindeki mutlak ofsetler bozulmaz.
- **BVP (`.bvp`):** 12B yuva tablosu `(flag, off, sz)` + 16B hizalı `MSG1` blokları.
- **PAK (`v1_252` / `v2_32`):** `v1_252` = 252B ad + `u32` boyut + 64B hizalı veri; `v2_32` = `u32` sayı + (32B ad + `u32` boyut + veri).

## Fontlar

- `data_e.cpk > init.bin > system/font/font0.fnt` (2.418.552 B): Atlus `FNT0` biçimi (32B başlık + 64B 4bpp palet + 7.420B genişlik tablosu + 3.709 × 64×64 4bpp Huffman sıkıştırmalı glif).
- `ç Ç ö Ö ü Ü â Â î Î û Û` yerleşiktir.
- Eksik 6 harf (`ı İ ş Ş ğ Ğ`) eklentinin `font.py` modülüyle `font0.fnt`'nin kendi `i I s S ç Ç g G` gliflerinden türetilip `3697, 3698, 3699, 3704, 3702, 3703` yuvalarına dışa aktarmada yazılır. `unsupported_letters = ""`.

## Resimdeki yazılar

- `resim.py` (`GraphicsSupport` + `derived_files`): `data_e.cpk` içindeki doğrudan `.tmx`, `.spr`, `.dds`, `.png` dosyaları ve 30 arayüz/menü/harita PAK arşivindeki (`title/title.bin`, `battle/panel/btlpanel.bin`, `facility/*.arc`, `field/lmap_spr/*.arc`, `init_free.bin` vb.) tüm `TMX0` (`PSMCT32`, `PSMT8` CSM1 paletli, `PSMT4`) ve `SPR0` dokularını tek bir düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarır (**437 benzersiz görsel**, RGBA SHA-1 ile tekilleştirilmiş).
- `grafik_temizleme/turkce/` klasörüne aynı adla koyulan Türkçe PNG'ler dışa aktarmada özgün RGBA SHA-1 özetiyle eşleşen tüm kopyalara (`l_map_01..08.arc`, `btlpanel`/`btlpnlop` vb.) aynı boyut ve `TMX0`/`SPR0`/`PNG` biçiminde geri yazılır.

## Video ve program kodu

- **ExeFS `main` (Update 1.0.2, BuildID `66B2B6D53549A6364A43F69E282E3882F4D7028E`):** TV rehberi uyarıları, hızlı kayıt mesajı, internet uyarısı, isim girişi (`Enter your first name`), `> Proceed?`, bölge/savaş içi kısa etiketler ve 24 anime ara sahne altyazısı (`...Welcome to the Velvet Room.` vb.) `rodata`/`data` bölümlerindedir (P4G `0x9C` kodlamasıyla). `atmosphere/exefs_patches/Persona 4 Golden TR/66B2B6D53549A6364A43F69E282E3882F4D7028E.ips` (568 IPS32 kaydı) ile yamalanır.

## Mod çıktısı

- Yalnızca değişen `data_e.cpk` (~119–150 MB) `romfs/data_e.cpk` olarak yazılır; 6,7 GB'lık `data.cpk`'ya dokunulmaz.

## Belirti → neden → çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| `PMD1` içi `MSG1` büyüyünce oyun çökmesi riski | Bölüm 7 içindeki mutlak dosya ofsetleri sonraki bölümleri gösterir | Yeni `MSG1` büyüdüğünde bölüm 6 dosya sonuna (16B hizalı) eklenir; diğer bölümler yer değiştirmez |
| `init.bin` hem metin hem font içeriyor | `layeredfs.py` `derived_files` üyesini aynı addaki metin üyesinin üstüne yazar | `P4GCpkArchive`, `init.bin` iç üyelerini `init.bin/<üye>` olarak ayrı sunar; `rebuild` hepsini tek `init.bin` içinde birleştirir |
