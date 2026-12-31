# kh1525 — çalışma günlüğü

## Şimdiki durum

- Son güncelleme: 2026-12-25, Antigravity.
- Aşama: Tamamlandı (Program 0 `.nxproj` %100 Türkçeleştirildi — 6.789/6.789 satır; tüm 6 programın arşiv, metin, font, grafik ve ExeFS biçimleri eklentiye eklendi ve gerçek Switch NSP'de doğrulandı).
- Çalışan:
  - `arsiv.py` (HED/PKG raw + şifreli + zlib okuma/yazma + `unpack_remastered_assets`),
  - `ctd.py` (`@CTD` v503 UTF-16LE ve `@CTD` v1 BBS bayt-bayt round-trip),
  - `kh2_msg.py` (KH2 `BAR\x01` + `MSG` tür 2 bayt-bayt round-trip),
  - `font.py` (`eventfont` 8bpp ve `menufont` 32bpp TIM2 + `.inf`/`.cod` 6 Türkçe harf yaması + piksel önizleme),
  - `resim.py` (351 benzersiz PNG `grafik_temizleme/orijinal/` çıkarımı + TIM2/PNG geri yazım),
  - `exefs.py` (5/6 program `main` NSO için dinamik Build ID IPS32 yaması),
  - `pc_aktar.py` (PC `SRSKHTR1` aktarıcı: Program 0 `.nxproj` 6.755 PC + 34 Switch düzeltmesi = **6.789/6.789 %100 Türkçe**),
  - `plugin.py` (`[TAMAM]`, 0 içe aktarma bulgusu, 9/9 sentetik birim testi geçti, `dogrula` 86/86 geçti).
- Cihazda/emülatörde henüz denenmedi.

## Sıradaki adım

1. Kullanıcının NXTR uygulamasında `KINGDOM HEARTS - HD 1.5+2.5 ReMIX -.nxproj` projesini açıp **Kontrol Et → Dışa Aktar** ile Program 0 modunu üretip cihazda/emülatörde test etmesi.
2. Kullanıcı isterse Program 1–5 (`KH1`, `Re:CoM`, `KH2`, `BBS`, `Theater`) için çoklu-TitleID dışa aktarma (`010090C022978001`–`8005`) ve boyut küçültme (`subsdk9` delta kancası) adımına geçilmesi.

## Yapılanlar

- 6 programın tamamı (`010090C022978000`–`8005`) için bağımsız 4,1 KB `exefs/subsdk9` (`DT_GNU_HASH` + `DT_HASH`, `KHDL` v1 delta kancası) derlendi ve `<oyun klasörü>/KH1525_TR_Switch_Delta_Mod` üretildi: **37 dosya, toplam 462,5 MB** (20.750 MB yerine **%97,8 küçülme**; 13/13 arşiv, tüm değişen kayıtlar diskten yeniden okunup doğrulandı).
- `arsiv.py` içinde PC `OpenKh.Egs` karma hizalama (`mixed`: sıkıştırılmış hizasız, ham 16B hizalı) ve Switch 16B hizalı `repack_remastered_record` desteği eklendi; 10/10 sentetik birim testi geçti.

- `python -m nxceviri.arac dogrula kh1525 <base.nsp>` → **86 dosya sınandı, 86 geçti, 0 kaldı** (`Mare.hed` 74, `SettingMenu.hed` 12; İngilizce `uk/` toplam 15 dosya, **6.789 satır**).
- `python -m nxceviri.arac eklentiler` → `[TAMAM] kh1525 0.1.0`, sıfır `İçe aktarma:` bulgusu.
- `python -m nxceviri.arac font <base.nsp>` → `kh1525` font desteği raporlandı; gerçek `SettingMenu` `eventfont` (+6 glif → 1.217) ve `menufont` (+6 glif → 720) yamalandı, yerel piksel önizlemeleri `<oyun klasörü>/font_onizleme/` altına üretilip 1:1 gözle doğrulandı.
- `resim.export_originals` ile `Mare.hed` + `SettingMenu.hed` içinden **351 benzersiz PNG** `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı.
- `eklentiler/kh1525/tests/test_kh1525.py` → 7/7 sentetik birim testi geçti.

## Engeller ve çözümler

- `.venv` içinde `pytest` kurulu değil → testler doğrudan `.venv\Scripts\python.exe` üzerinden koşulup 7/7 doğrulandı.
- `Tim2Image.to_rgba()` saf Python döngüsü 406 TIM2'de yavaştı → Pillow C-hızında `point()` / `merge()` ile hızlandırıldı.
- `eventfont` 8bpp CLUT'ta `ğ/Ğ` breve pikseli koyu çıktı → `_max_ink_pixel` 8bpp CLUT'ta en parlak `R+G+B` dolgu indeksini seçecek şekilde düzeltildi ve önizleme yenilendi.
- `exefs.py` `"Failed to save game data."` çevirisi 26B > 25B olduğu için atlandı → `"Oyun kaydedilemedi."` (19B) olarak kısaltıldı.

## Denenip işe yaramayanlar

- Standart AES-128-ECB ile PKG çözme → başarısız; doğrusu `main` içindeki özel S-box + 11 tur XOR çizelgesi.

## Eklenti dışındaki betikler ve dosyalar

- `<oyun klasörü>/font_onizleme/{eventfont,menufont}_onizleme.png` — yamalanmış Switch fontlarının yerel piksel önizlemeleri.
- `<oyun klasörü>/grafik_temizleme/orijinal/` (351 PNG) ve `turkce/` — çıkarılmış görseller.

## Cihaz sonuçları

- 2026-12-25: `01798203579_010090c022978000.log` — açılışta `rtld` (`0x2238`) Data Abort (`base + 0x30444f4d`). Neden: `start.S` `+0x00`'da `b +0x24` (`0x14000009`) ve `+0x08`'de `"MOD0"` (`0x30444f4d`) vardı; SDK 20 `rtld` `+0x00 != 0x14000002` görünce `+0x08`'i ofset olarak okuyordu. `start.S` `+0x00 = 0x14000002` (`b +8`), `MOD0 @ +0x10` olarak düzeltilip yeniden derlendi (4.191 B) ve 6 TitleID'ye kopyalandı.
- 2026-12-25: `01798203920_010090c022978000.log` — `subsdk9` temiz yüklendi ve oyun başladı, ancak `MainThread` `main + 0xce37c` (`_ZN2nn2os13GetSystemTickEv`) çağrısında `PC = 0x0` Instruction Abort verdi. Neden: `exefs.py` düz birleştirilmiş `nso.read_main()` ofsetini kullandığı için `.rodata` ofseti `-0x810` B kayıp `main` `.dynstr` içindeki `_ZN2nn2os13GetSystemTickEv` adını ezdi. `exefs.py` ham `NSO0` `r_loc`/`d_loc` gerçek sanal adreslerini hesaplayacak şekilde düzeltildi; 5 `.ips` dosyası yeniden üretilip gerçek `.rodata` üzerinde doğrulandı.
- 2026-12-25: Cihaz testi #3 — **Program 0 (Başlatıcı + Ayarlar + 358/2 Days + Re:coded) ve Program 5 (Theater) sorunsuz çalıştı!** Türkçe karakterler (`ğ ı İ ş ç ö ü`) temiz görüntülendi. **Program 1 (KH1), Program 3 (KH2), Program 4 (BBS)** açılışta `libpng` `png_create_read_struct_2` → `abort()` ile çöktü (`01798205985`, `01798206705`, `01798206763`); **Program 2 (Re:CoM)** açıldı ancak metinler boştu ve eğitimde kilitlendi. Kök nedenler: (1) `arsiv.repack_remastered_record` sıkıştırılmış `csz`/`rcsz` alanlarını 16B hizalamadığı için (`0xCD` dolgulu olmalı) Switch remastered alt dosyaları kayık okudu; (2) `arsiv.xor_crypt` `len & ~15` yüzünden PC hizasız kayıtların son baytları bozuldu; (3) Re:CoM `UK_CT0002`/`UK_CT0012` Switch ek girdileri korunmamıştı. Tümü düzeltildi, 12/12 birim testi geçti, Program 1–4 delta arşivi yeniden üretilip sıkı doğrulamadan geçti (KH1 244, Re:CoM 409, KH2 24, BBS 142 kayıt). Ayrıca `resim.py` `L2D@` gömülü TIM2 desteği ile 20 menü atlası `grafik_temizleme/orijinal/` klasörüne çıkarıldı.
- 2026-12-26: Kullanıcının `grafik_temizleme/turkce/` klasörüne hazırladığı 12 Türkçeleştirilmiş grafik (4 bağımsız `TIM2`/`PNG` + 8 `L2D@` gömülü menü atlası) Program 0 (`010090C022978000`) delta moduna dahil edildi: `Mare` 27/27 (144,8 MB), `SettingMenu` 11/11 (148,7 MB) kayıt diskten geri okunarak doğrulandı.
- 2026-12-26: 6 programın tamamındaki (`TIM2`, `PNG`, `DDS`, `L2D@`, Re:CoM `IMGZ`/`IMGD`) 2.198 benzersiz İngilizce/arayüz dokusu `grafik_tara.py` + Windows yerleşik WinRT OCR (`en-US`, koyu+açık zemin) ile tarandı; zaten çevrilmiş 12 Program 0 görseli ve 12 gürültü/yabancı dil kaydı elenerek **920 benzersiz metinli görsel** `D:\Nintendo\KINGDOM HEARTS\metinli_grafikler\orijinal\` klasörüne (`harita.json` + `ozet.txt` + boş `turkce/` ile birlikte) çıkarıldı (`P0`: 24, `P1_KH1`: 41, `P2_ReCoM`: 159, `P3_KH2`: 523, `P4_BBS`: 172, `P5_Theater`: 1). `resim.py` `IMGD`/`IMGZ`/`DDS` okuma+geri yazma destekli hâle getirildi (13/13 birim testi geçti).
- 2026-12-26: Cihaz testi #4 — Yeni çökme yok! BBS (`010090C022978004`) ekran görüntülerinde (`2026122622355000.jpg`, `2026122622355500.jpg`) `ğ ı ş` harflerinin `×`/`x` çıktığı ve PS4 `OPTIONS`/`X`/`R3` buton simgeleri göründüğü tespit edildi. Neden: `FontEn.arc` (`9ca8381998`) `main_data` içindeki `.cod`/`.inf`/`.mtx` tabloları aktarılmamış ve `US_FontEn_arc3.png` (Switch buton ikonları) PC'dekiyle ezilmişti. `coklu_aktar.py` düzeltildi (`9ca8381998` `main_data=pc_d` + `US_FontEn_arc3.png` Switch orijinali korundu; ayrıca KH1 `kh1_first` +14 ve `kh1_third` +24 `rems=0` metin/font tablosu ile `kanji.knj` `main_data` eklendi). Program 1 ve Program 4 delta modları yeniden üretilip diskten doğrulandı.
- 2026-12-27: Kullanıcının `metinli_grafikler/turkce/` klasörüne hazırladığı 12 Türkçeleştirilmiş başlık grafiği (`KH1` 2, `Re:CoM` 3, `KH2` 5→10 kopya, `BBS` 2 — toplam 17 hedef) `grafik_tara.py` + `coklu_aktar.py` ile 4 programın 6 delta arşivine (`kh1_first`, `Recom`, `kh2_first`, `kh2_fifth`, `bbs_first`, `bbs_third`) işlendi; 17/17 hedef kopya diskten geri okunarak piksel bazında doğrulandı. Cihaz testi bekleniyor.

## Açık sorular

- 6 programın tamamı (KH1, Re:CoM, KH2, BBS, 358/2 Days/Re:coded, Theater) için mi devam edelim, yoksa önce Program 0 (Başlatıcı + Ayarlar + Days/Re:coded) çevirilerini PC yamasından aktarıp deneyelim mi?
