# kh1525 eklentisi — oyunun haritası

## Oyun ve dosyalar

- **Oyun:** `KINGDOM HEARTS - HD 1.5+2.5 ReMIX -` (US, Base v0, güncelleme/DLC yok).
- **Çoklu Program NSP yapısı (6 PROGRAM NCA):** Tek NSP içinde 6 ayrı oyun/uygulama programı yer alır; her birinin kendi ExeFS `main`'i ve RomFS'i vardır. NXTR çekirdeği NSP açılışında varsayılan olarak `id_offset=0` (`010090C022978000`) programını açar.

| idx | TitleID | İçerik / Oyun | RomFS Arşivleri (`.hed/.pkg`) | MP4 | ExeFS `main` Build ID |
|---|---|---|---|---:|---|
| 0 | `010090C022978000` | Launcher, SettingMenu, 358/2 Days, Re:coded | `Mare`, `SettingMenu` (2) | 215 | `95CB70F6AC62647258336DFEBDEA37427F933995` |
| 1 | `010090C022978001` | KH1 Final Mix | `kh1_first`..`kh1_fifth` (5) | 5 | `BADF2FAF580B712464365C4D529D92C9D9511A9B` |
| 2 | `010090C022978002` | KH Re:Chain of Memories | `Recom` (1) | 104 | `8764655788A16EEA7B9FD296EA57EBED50B5D243` |
| 3 | `010090C022978003` | KH2 Final Mix | `kh2_first`..`kh2_sixth` (6) | 12 | `E1BCED80FFD14436980F7490B1D3C3E7EAF06E7A` |
| 4 | `010090C022978004` | KH Birth by Sleep Final Mix | `bbs_first`..`bbs_fourth` (4) | 10 | `F6716B59006BE88B0C55874FBF83DC3B24AB4D93` |
| 5 | `010090C022978005` | Theater | `Theater` (1) | 143 | `419EB80DB414F3BE641343AE47247BDD9653563C` |

- **Dil ayrımı:** `Mare`, `SettingMenu` ve `Theater` içinde klasör önekiyle 6 dil ayrılır (`uk/` = İngilizce, `fr/`, `gr/` = Almanca, `it/`, `sp/`, `jp/`). `kh1_*`, `Recom`, `kh2_*`, `bbs_*` içinde remastered alt dosya önekleri `US_`/`UK_` (İngilizce), `FR_`, `GR_`, `IT_`, `SP_` şeklindedir.

## Metinler nerede (Program 0 doğrulandı; Program 1–5 envanteri çıkarıldı)

| Dosya / iç yol | Ne var | Satır | Durum |
|---|---|---:|---|
| `Mare.hed>uk/ctd/ct00100.ctd`, `ctmn000.ctd` | Başlatıcı, menü, sistem uyarıları | 591 | Kapsandı (`dogrula` geçti) |
| `Mare.hed>uk/message/diary/ctmn200.ctd`, `ctmn300.ctd` | Roxas'ın Günlüğü ve karakter kayıtları | 354 | Kapsandı (`dogrula` geçti) |
| `Mare.hed>uk/message/en/event/hd/bin/cthd{000,050,100,300,400,500,550,600,800}.ctd` | 358/2 Days & Re:coded ara sahne/olay metinleri (9 dosya) | 5.359 | Kapsandı (`dogrula` geçti) |
| `SettingMenu.hed>uk/ctd/ct00100.ctd`, `ctmn000.ctd` | Ayarlar menüsü ve kayıt/sistem iletileri | 485 | Kapsandı (`dogrula` geçti) |
| `Mare.hed` / `SettingMenu.hed` diğer 5 dil (71 `.ctd`) | FR/DE/IT/ES/JA kopyaları | 29.882 | Kapsanmadı (İngilizce değil; `path_language` ile filtrelenir) |
| `Mare.hed` `EXUSIA2_XML` (1.284 XML) | Zaman çizelgesi (ara sahne metinleri `.ctd` kimliklerine bağlı) | — | Metin tablosu değil |
| `Theater.hed` (Program 5, 18 `.ctd`, 3 EN) | Theater `@CTD` v503 | 2.054 | Kapsandı (18/18 bayt-bayt RT doğrulandı; PC eşleşme %100) |
| `bbs_first` / `bbs_fourth` (Program 4, 113 EN `.ctd` v1) | BBS `@CTD` v1 (`ctd.py`) | 8.491 | Kapsandı (113/113 bayt-bayt RT doğrulandı; PC eşleşme 9.678/9.682) |
| `kh2_first` / `kh2_fifth` (Program 3, 22 `BAR\x01` + `MSG`) | KH2 `BAR\x01` mesajları (`kh2_msg.py`) | 15.921 | Kapsandı (22/22 bayt-bayt RT doğrulandı; PC eşleşme 16.258/16.262) |
| `Recom` (Program 2, 415 dosya, 529 `UK_`/`US_` remastered) | Remastered `UK_*.ctdl` (`arsiv.unpack_remastered_assets`) | — | Arşiv + remastered çıkarım çözüldü; PC ile 415/415 aynı `rcnt` |
| `kh1_first..fourth` (Program 1, 282 dosya, 4.363 `UK_`/`US_` remastered) | Remastered `UK_*.evdl`/`.binl`/`.bin` | — | Arşiv + remastered çıkarım çözüldü; PC ile 280/282 aynı `rcnt` |

## Biçim

- **HED/PKG (`arsiv.py`):** `.hed` 32 bayt kayıt (`<16sQII`: md5, offset, data_len, orig_len). `.pkg` 16 bayt başlık (`<IIII`: dsz, rcnt, csz, cdate) + `rcnt*48` bayt remastered tablo + gövde. `csz=0xFFFFFFFE` ham, `0xFFFFFFFF` şifreli ham, diğerleri şifreli zlib. Şifreleme ilk `0x100` baytta özel S-box tabanlı 10 turlu anahtar çizelgesinin 11 tur XOR'udur.
- **`@CTD` v503 (`ctd.py`):** 32 bayt başlık (`@CTD`, ver=503, base_id, n_lay, n_msg, o_msg=0x20, o_lay, o_str, 0). Mesaj girişi 8 bayt `(msg_id: u32, packed: u32)`; **`str_off = packed & 0xFFFFF`** (alt 20 bit), **`layout_idx = packed >> 20`** (üst 12 bit). Dizgiler UTF-16LE `\x00\x00` sonlandırmalı, dosya sonu 16 bayt hizalı.
- **Kontrol kodları:** `[BGTRANS:...]`, `[VOICE:...]`, `[WAIT:...]` ve PUA düğme simgeleri (`\uE000..\uF8FF`) `⟦n⟧` yer tutucusu olarak korunur; `\n` gerçek satır sonu olarak kalır.

## Fontlar

- `arac font`: Genel taramada okunabilir serbest font yok; `kh1525` eklentisi `font_support` ile yönetir (`unsupported_letters = ""`).
- `uk/font/eventfont.{inf,cod,tm2}` (2048×2048, 8bpp CLUT TIM2, 32×32 hücre, 1.211 glif) ve `uk/font/menufont.{inf,cod,tm2}` (2048×2048, 32bpp PS2 0..128 alfa TIM2, 32×32 hücre, 714 glif).
- `ç Ç ö Ö ü Ü â î û Â Î Û` yerleşik; eksik 6 harf (`ı İ ş Ş ğ Ğ`) `font.py` ile kendi `i I s S ç Ç g G` gliflerinden türetilip boş 32×32 hücrelere eklenir, `.inf` ve `.cod` güncellenir.
- Yerel piksel önizlemeleri `<oyun klasörü>/font_onizleme/eventfont_onizleme.png` ve `menufont_onizleme.png` olarak üretilip gözle doğrulandı.

## Resimdeki yazılar

- `resim.py` (`GraphicsSupport("grafik_temizleme", export_originals)` + `derived_files`): `Mare.hed` ve `SettingMenu.hed` içindeki İngilizce/ortak `TIM2` ve `PNG` dokularından **351 benzersiz PNG** tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı (`turkce/` klasörü hazır).
- `uk/tim2/title/title_{khfm,recom,days,kh2,bbs,recoded}.tm2` başlık görselleri dahildir.

## Video ve program kodu

- **ExeFS `main` (`exefs.py`):** 6 programın `main` NSO dosyalarındaki 4 İngilizce kayıt/sistem uyarısı (`Save data is corrupt...`, `Failed to save/delete game data.`) dinamik Build ID ile IPS32 yamasına çevrilir.
- **Videolar:** 6 programda toplam 489 `.mp4` (Days 142, Re:coded 73, KH1 5, Re:CoM 104, KH2 12, BBS 10, Theater 143).

## Mod çıktısı

- **Delta mod (`coklu_aktar.py` + `subsdk9/subsdk9`, 4.177 B):** 6 programın tamamı (`010090C022978000`–`8005`) için 13 `.hed` + 13 `tr_delta/*.pkg.delta` (`KHDL` v1) + 6 `exefs/subsdk9` + 5 `exefs_patches/KH1525_TR/*.ips` = **37 dosya, toplam 462,5 MB** (20.750 MB yerine **%97,8 küçülme**).
- `subsdk9` bağımsızdır (Skyline/`main.npdm` gerektirmez); Nintendo SDK 20+ `DT_GNU_HASH` ve SysV `DT_HASH` destekli `svcQueryMemory` çözümleyicisi ile `nn::fs::OpenFile/GetFileSize/ReadFile/CloseFile` çağrılarını yakalar.
- Cihazda/emülatörde henüz denenmedi.

## Belirti → neden → çözüm

| Belirti | Neden | Çözüm |
|---|---|---|
| `@CTD` v503 okurken 2. girdide ofset dosya dışına taşıyor | 8 baytlık girişteki ikinci `u32` saf ofset değil: alt 20 bit `str_off`, üst 12 bit `layout_idx` | `soff = packed & 0xFFFFF`, `lidx = packed >> 20` |
| `eventfont` 8bpp CLUT yaması sonrası `ğ/Ğ` kavisi siyah çıktı | `_max_ink_pixel` yalnızca alfa=255'e bakınca siyah kontur indeksini seçti | 8bpp CLUT'ta `A>=180` içinde en parlak `R+G+B` dolgu indeksi seçildi |
| `teshis` yalnızca Program 0'ı gördü | Tek NSP'de 6 PROGRAM NCA var (`010090C022978000`..`8005`) | `eklenti.toml` 6 TitleID'yi de tanır; Program 1–5 ayrı çıkarım veya çoklu-program dışa aktarımla işlenir |
| Açılışta `rtld` (`[8a10861c] + 0x2238`) Data Abort (`base + 0x30444f4d`) | SDK 20 `rtld` `+0x00` komutunun `0x14000002` (`b +8`) olup olmadığını denetler; değilse `+0x08` ofsetini okur (`_mod0_start` `+0x08`'de olduğundan `"MOD0"` = `0x30444F4D` ofset sanıldı) | `start.S` içinde `+0x00` = `b +8` (`0x14000002`), `+0x04` = `0x10`, `+0x08` = `ret`, `+0x10` = `MOD0` düzenine çekildi |
| `MainThread` açılışında `PC = 0x0` Instruction Abort (`main + 0xce37c` → `_ZN2nn2os13GetSystemTickEv`) | `exefs.py` düz birleştirilmiş `nso.read_main()` ofsetlerini IPS32'ye yazdı; `.text`–`.rodata` arasındaki sayfa hizalama boşluğu (`0x810` B) atlandığı için yama `.rodata` yerine `.dynstr` içindeki `_ZN2nn2os13GetSystemTickEv` sembol adını ezdi | `exefs.py` ham `NSO0` başlığından `r_loc`/`d_loc` gerçek sanal adreslerini okuyup `sec_va + idx + 0x100` ofsetiyle IPS32 üretecek şekilde düzeltildi; 5 `.ips` dosyası yeniden üretilip doğrulandı |
| KH1 (`8001`), KH2 (`8003`), BBS (`8004`) açılışta `libpng` `png_create_read_struct_2` → `abort()` çökmesi; Re:CoM (`8002`) tüm metinler boş ve eğitimde tuşlar kilitli | (1) Switch motoru sıkıştırılmış PKG kayıtlarında `csz`/`rcsz` başlık alanının 16 baytın katı (`0xCD` dolgulu) olmasını bekler; `repack_remastered_record` hizasız `len(comp)` yazdığı için Switch tüm remastered alt dosyaları 1–15 bayt kaydırıp bozuk okudu (DDS → libpng düşüşü → abort; Re:CoM `@CTD`/font açılamadı). (2) `xor_crypt` `len & ~15` yüzünden PC `OpenKh.Egs` hizasız akışlarının son 1–15 baytı şifreli kaldı (Re:CoM'da 45 kayıt atlandı, KH2'de 2 PNG bozuldu). (3) Re:CoM `UK_CT0002.ctdl` (10 vs 9) ve `UK_CT0012.ctdl` (39 vs 35) Switch'e özgü ek girdiler içeriyor | `arsiv.py` içinde `xor_crypt` `min(len, 0x100)` bayt-bayt yapıldı; `repack_remastered_record`/`pack_pkg_record` sıkıştırılmış `csz`/`rcsz`'yi `0xCD` ile 16B hizalı yazar; `coklu_aktar.py` tek-mip PC DDS başlıklarını Switch `0x1007`'ye uyarlar, Re:CoM `UK_CT0002`/`UK_CT0012` dosyalarını Switch ek girdilerini koruyarak birleştirir ve her kaydı diskten doğrular |
| Menü düğme/başlık grafikleri (`PLAY`, `CHAPTERS`, `EXTRAS`, `QUESTION`, `GAME SETTINGS` vb.) `grafik_temizleme/orijinal/` içinde yok | Bu grafikler bağımsız `.tm2` dosyalarında değil `Mare.pkg` ve `SettingMenu.pkg` içindeki `uk/l2d/*.l2d` (`L2D@`) dosyalarına gömülü 32-bit `TIM2` atlaslarındadır | `resim.py` `L2D@` içindeki gömülü `TIM2` atlaslarını (`*__texNN.png`) çıkarıp değişenleri aynı boyutta yerinde geri yazacak şekilde genişletildi (20 yeni menü atlası çıkarıldı) |
| BBS (`8004`) Türkçe `ğ ı ş` harfleri `×`/`x` olarak görünüyor ve ekranda PlayStation (`OPTIONS`/`X`/`R3`) simgeleri çıkıyor | `bbs_first.pkg` içindeki `FontEn.arc` (`9ca8381998`) kaydının yalnızca remastered PNG'leri aktarılmış, `.cod`/`.inf`/`.mtx` karakter tabloları (`main_data`) güncellenmemişti; ayrıca `US_FontEn_arc3.png` PC'nin PlayStation buton atlasını içeriyordu | `coklu_aktar.py` Program 4 bloğunda `9ca8381998` için `main_data=pc_d` (12 güncellenmiş font tablosu) aktarılıp `US_FontEn_arc3.png` Switch orijinalinde korundu; KH1'de atlanan `rems=0` (14+24) metin/font tabloları ile `f155ee56c9` (`kanji.knj`) `main_data`'sı da eklendi |
