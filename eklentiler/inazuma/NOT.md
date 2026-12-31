# inazuma eklentisi — Oyun Haritası

## Oyun ve Sürüm Bilgisi

- **Oyun:** INAZUMA ELEVEN: Victory Road (Level-5)
- **TitleID:** Ana oyun `0100B36008F90000` (v0), Güncelleme `0100B36008F90800` (v7.3.0 / `v1376256`), DLC'ler `0100B36008F91001` ve `0100B36008F91002`
- **Kaynak dil:** İngilizce (`data/common/text/en/**`)
- **Durum:** Tamamlandı ve gerçek v7.3.0 dosyalarında doğrulandı (**cihazda/emülatörde denenmedi**)

## Arşiv Yerleşimi

Oyunun RomFS içeriği 950 dosyadan (~28,8 GB) oluşur:
- `data/cpk_list.cfg.bin` (13,0 MB, T2B): Oyundaki tüm 257.472 sanal dosyanın hangi `.cpk` paketinde bulunduğunu ve **sıkıştırılmamış (`extract_size`)** boyutunu tutan ana dizin (`CPK_ITEM`: `[dir, file, pack_dir, pack_name, extract_size]`).
- `data/packs/<md5>.cpk` (936 arşiv): Tüm oyun verileri.
  - **Metin arşivi:** `data/packs/ef8937b0b455c4978123aab7acccdf13.cpk` (39,5 MB, 44.243 üye; `Align=16`, `CpkMode=2`, `TOC` + `ITOC` (`CpkExtendId`: yalnızca `ID` ve `TocIndex`) + `ETOC`; 4.413 paylaşılan yinelenen `(offset, size)` bloğu içerir).
  - **Font arşivi:** `data/packs/2a01eefecbc3c3d4a83b46c847e941c9.cpk` (37 üye).
  - **Oyun verileri (`gamedata`):** `data/packs/672c0647c5ff4adf150dc88695184817.cpk`.

## Metin Dosyaları ve Kapsam Tablosu

| Dosya / Grup | Sayı | Kapsam | Açıklama |
|---|---:|---|---|
| `ef8937...cpk>data/common/text/en/**/*.cfg.bin` | 4.068 | **Kapsandı** | Tüm İngilizce oyun metinleri (92 genel + 3.976 `event/`), %100 T2B, 95.838 boş olmayan satır (`TEXT_INFO` + `NOUN_INFO`). |
| `ef8937...cpk>data/common/text/{de,es,fr,it,ja,pt,zh_hans,zh_hant}/**` | 34.938 | Kapsanmadı | Diğer diller (varsayılan kaynak dil yalnızca İngilizce). |
| `ef8937...cpk>data/common/text/{common,event,map}/*_map.cfg.bin` | 5.166 | Kapsanmadı | Konuşmacı / hareket eşleme tabloları (`TEXT_WASHA_MAP`, `TEXT_MOTION_MAP`), çevrilebilir metin yok. |
| `ef8937...cpk>data/{nx,ounce}/text/ja/licensetext_platform.cfg.bin` | 2 | Kapsanmadı | Japonca / OSS lisans metni (`lua` vb.). |
| `data/common/system/app_config_6.00.23.00.cfg.bin` | 1 | Kapsanmadı | Uygulama/bellek yapılandırma tablosu (`RT_INFO`, `MEM_DEF_INFO`). |
| `672c0647...cpk>data/common/gamedata/**` (`*text*.cfg.bin`) | 10 | Kapsanmadı | Kimlik eşleme (`RDBN`), hata ayıklama testleri (`z01_debug`) veya kullanılmayan Japonca 3 satırlık prototip (`soccer_common_text.cfg.bin`). |

## Metin Biçimi (Level-5 T2B `.cfg.bin`)

- **Başlık (16 bayt):** `<4I` → `(n_ent, str_off, str_len, str_cnt)`.
- **Düğümler (`0x10`..`str_off`):** Her düğüm `crc(u32)` + `pcount(u8)` + `n_tb = (pcount + 3) // 4` tür baytı (parametre başına 2 bit: `0`=dizge ofseti, `1`=int, `2`=float) + 4 bayt hizalama dolgusu + `pcount * 4` bayt değer. Düğüm sonu ile `str_off` arası 16 bayt `0xFF` dolguludur.
- **Düğüm şemaları (tüm 4.068 EN dosyasında):**
  - `TEXT_INFO_BEGIN (1,)`, `TEXT_INFO (1,1,0)` veya `(1,1,0,1)` (metin `vals[2]`, isteğe bağlı varyant `vals[3]`), `TEXT_INFO_END ()`.
  - `NOUN_INFO_BEGIN (1,)`, `NOUN_INFO (1,1,0,0,0,0,0,0,0,0,1,1,1,1,1)` (yalnızca `vals[5]` dolu), `NOUN_INFO_END ()`.
- **Anahtarlar:** `TEXT_INFO` → `v3 == 0` ise `T:{crc:08x}:{sub}`, değilse `T:{crc:08x}:{sub}:{v3}`. `NOUN_INFO` → `N:{crc:08x}:{sub}`. Tüm 4.068 dosyada 0 çakışma (ek güvenlik: `#i` soneki).
- **Dizge havuzu:** Null sonlu UTF-8; 0 orta-dizge işaretçisi; 10.542 paylaşılan işaretçi. Değişiklik yoksa dosya bayt bayt korunur; paylaşılan bir girdi değişirse yeni ayrı parça alır, paylaşan öteki girdi bozulmaz. Havuz sonu 16 bayt `0xFF` hizalıdır; ardından altbilgi (`\x01t2b\xfe`) gelir.

## Kontrol Kodları

- `\n` (ters bölü + n): Satır sonu (katı; gerçek `\n`/`\r` yasak, `forbids_newline = True`).
- `<[^<>]+>`: Ad/değişken/tuş kodları (`<FUL:...>`, `<FST:...>`, `<VALUE>`, `<CMD_...>` vb.). `<PASSIVE_COLOR>` hariç tümü serbest (`movable_code = True`).
- `[$gaiji_...]`: Sistem/tuş simgeleri (`movable_code = True`).
- `[C...]` ve `<PASSIVE_COLOR>` → renk açılışı `("color", "open")`, `[C]` → renk kapanışı `("color", "close")`.
- `[Substitute Player]`, `[MF]`, `[GK]`, `[WARNING]` gibi düz İngilizce köşeli parantezler kod değildir.

## Fontlar

- `font_style/ja/font_style.cfg_0.00.08.bin` oyunun ana stil tablosudur (1.522 stilin **1.462**'si `font_ja` kullanır).
- **`font_ja`** (`data/common/font/font/font_ja/font.cfg.bin` + `data/nx/font/font_ja/font.g4tx`): `CHR` tablosunda UTF-8 big-endian tamsayı olarak (`vals[2]`) tüm Türkçe harfleri (`ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â î û Â Î Û`) eksiksiz ve doğru genişliklerle yerleşik olarak içerir.
- `font_ja_endroll` (21 stil, jenerik) ve `font_def` (11 stil, varsayılan/hata ayıklama) yalnızca Latin-1 içerir (`ğ Ğ ı İ ş Ş` yok).
- Sonuç: `unsupported_letters = ""`, ek font yaması gerekmez; mod yalnızca metin CPK'sı ve `cpk_list.cfg.bin` içerir.

## Resimdeki Yazılar

- Oyunda 71 CPK paketine dağılmış **1.909** adet İngilizce yerelleştirilmiş `.g4tx` doku dosyası (**3.033** alt-doku PNG'si, toplam 1,63 GB sıkıştırılmamış) vardır.
- **Biçim:** Switch `G4TX` içinde 256 baytlık `NXTCH000` başlığı + Tegra X1 Block-Linear swizzled veri (`NXTCH+0x74` = `log2(block_height)`):
  - `0x4D` (77): BC7 (`DXGI_FORMAT_BC7_UNORM`, ~%99)
  - `0x44` (68): BC3 / DXT5 (`DXGI_FORMAT_BC3_UNORM`)
- **Kategori dağılımı (3.033 PNG):** `telop_waza` (özel teknik başlıkları, 1.257), `hlp` (yardım ekranları, 220), `team00` (125), `soccer08` (113), `win05` (66), `soccer11` (65), `vs01` (64), `shop01` (60), `mainmenu90` (56), `soccer00` (48), `vsroute01` (48), `universe01` (48), `soccer10` (44), `btl06` (40), `stamp_img` (37), `ev_end_title` (32), `quest01` (30), `soccer22` (29) vb.
- **Eklenti desteği (`resim.py`):**
  - `GraphicsSupport("grafik_temizleme", resim.export)` tüm 3.033 PNG'yi `<oyun klasörü>/grafik_temizleme/orijinal/` altına çıkarır, `turkce/` ve `OKUBENI.txt` oluşturur.
  - `derived_files` (`resim.apply`) yalnızca `turkce/` içinde pikseli değişen PNG'leri (`tobytes()` kıyasıyla) 4×4 değişen blok korumalı BC7/BC3 + Tegra X1 Block-Linear swizzle ile aynı boyutta geri yazar ve yalnızca dokunulan CPK paket(ler)ini yeniden kurar (değişmeyen CPK'lar kopyalanmaz).
  - Görsel doğrulama: `hlp_0400.g4tx` (`0x4D` BC7) ve `gallery01_03.g4tx` (`0x44` BC3) 1:1 PNG olarak görsel doğrulandı; cihazda denenmedi.

## Video ve Program Kodu

- RomFS kökünde 2 logo `.usm` (`IE_15th.usm`, `L5logo.usm`), CPK içinde 97 `.usm` video var (`NIE_Title_EN_01.usm` vb. başlık videoları).
- Program kodu (`exefs/main`) yaması gerekmemektedir.

## Mod Çıktısı

Dışa aktarma yalnızca **orijinal MD5 CPK adlarıyla** yazar (özel adla `tr_grafik.cpk` yönlendirmesi hem `CpkMode=1` hem `CpkMode=2` ile Switch'te reddedildi):
1. `romfs/data/cpk_list.cfg.bin` (orijinal bayt uzunluğu **13.020.048 B** korunur; yalnızca değişen `.cfg.bin` üyelerinin 4 baytlık `extract_size` alanı yerinde güncellenir)
2. `romfs/data/packs/ef8937b0b455c4978123aab7acccdf13.cpk` (değişmeyen üyelerin yinelenen ofsetleri ve `ITOC` korunur; değişen metin üyeleri sıkıştırılmadan 16 bayt hizalı yazılır)
3. Değişen İngilizce `.g4tx` dokularını barındıran **orijinal MD5 grafik CPK paketleri** (`arsiv.rebuild_cpk_preserving_dedup` ile değişmeyen ortak bloklar, `ITOC` ve `ETOC` korunarak yeniden kurulur)

## v2.0.0 Türkçe Yama Aktarımı (`yama_aktar.py`)

- Eski v2.0.0 yaması 3.065 EN dosya içerir; v7.3.0'da 1.003 yeni dosya ve toplam 6.628 yeni satır vardır.
- `yama_aktar.py` bir `.nxproj` projesine eski v2.0.0 yamadaki çevirileri `(üye yolu, anahtar)` eşleşmesi, ham kontrol kodu yeniden numaralaması (sırası değişen serbest/çift kodlar için) ve `placeholders.check` doğrulamasıyla aktarır.
- Gerçek v7.3.0 + v2.0.0 yama uçtan uca ölçümü (95.838 satır):
  - **50.943** satır kayıpsız aktarıldı (586'sı sıra uyarılı serbest/çift kod)
  - **37.328** satır kaynakla aynı (çoğu karakter adı / romaji / jenerik)
  - **939** satır kontrol kodu uyuşmazlığı nedeniyle reddedildi (%1,8)
  - **6.628** satır v7.3.0'da yeni / eksik (çevrilmemiş olarak bırakıldı)

## Doğrulama Sonuçları

- `python -m nxceviri.arac eklentiler`: `[TAMAM] inazuma 0.1.0`, içe aktarma bulgusu yok.
- `python -m nxceviri.arac dogrula inazuma <v7.3.0 NSP'ler>`: **4.068 / 4.068 dosya GEÇTİ, 0 kaldı**, içe aktarma bulgusu yok.
- `python -m nxceviri.arac font <v7.3.0 NSP'ler>`: `inazuma` eklentisinin `font_support` açıklaması listelendi (`font_ja` tüm Türkçe harfleri yerleşik içeriyor).
- Uçtan uca `scan_sources` → `extract_texts` (4.059 dosya, 95.838 satır, 0 uyarı) → `yama_aktar` → `export_mod`: **50.943 satır yazıldı, 0 hata, 0 uyarı**; çıktı `data/cpk_list.cfg.bin` (13.020.048 B) + `data/packs/ef8937b0b455c4978123aab7acccdf13.cpk` (44.326.456 B); tüm 44.243 CPK üyesinde `cpk_list.cfg.bin` boyut uyuşmazlığı **0**.
- Birim testler: `eklentiler/inazuma/tests` 12/12 geçti; çekirdek eklenti testleri 45/45 geçti; `ruff` ve `mypy` temiz.
- **Cihazda/emülatörde denenmedi.**

## Belirti → Neden → Çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| Eski v2.0.0 yaması v7.3.0'da çöker veya yeni içerik açılmaz | v2.0.0'daki `cpk_list.cfg.bin` v7.3.0'ın 257.472 kaydıyla uyumsuz | Eklenti v7.3.0'ın kendi `cpk_list.cfg.bin` dosyasını yerinde günceller |
| CPK yeniden kurulduğunda dosya gereksiz 2,25 MB büyür | Yerleşik `CpkFile.rebuild` paylaşılan yinelenen `(offset, size)` bloklarını ayırır | `arsiv.py::rebuild_cpk_preserving_dedup` değişmeyen ortak blokları korur |
| `TEXT_INFO` anahtarları `ev04_02200.cfg.bin` gibi dosyalarda çakışır | 4 parametreli `TEXT_INFO`'da 4. alan (`vals[3]`) karakter/varyant kimliğidir | Anahtar `T:{crc:08x}:{sub}:{v3}` (v3 != 0 ise) olarak kurulur |
| `skill_text.cfg.bin` içinde `[C]` eşleşmiyor uyarısı | `<PASSIVE_COLOR>` açılış rengi, `[C]` kapanış kodudur | `paired_code` hem `[C*]` hem `<PASSIVE_COLOR>` için `("color", "open")` döner |
