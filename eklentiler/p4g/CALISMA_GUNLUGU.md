# p4g — çalışma günlüğü

## Şimdiki durum

- **Son güncelleme:** 2026-12-23, Antigravity (Gemini)
- **Aşama:** Mod üretildi ve doğrulandı — `<oyun klasörü>/Persona 4 Golden TR Mod` (`387,5 MB` `data_e.cpk`).
- **Çalışan / çalışmayan:** 169.107 satır Türkçe metin, `font0.fnt` Türkçe harf yaması (`ı İ ş Ş ğ Ğ`), 104 TMX0/SPR0 dokusu (27 dosyada 71 + `init_free.bin` 33) ve 6 DXT1 DDS dokusu tek `data_e.cpk` içinde birleştirilip doğrulandı. Yalnızca 2 BC7 (`DXGI 98`) DDS dosyası ve sabit alan sınırını aşan 48 tablo satırı orijinal bırakıldı. Cihazda/emülatörde henüz denenmedi.

## Sıradaki adım

1. Kullanıcı `Persona 4 Golden TR Mod\atmosphere` klasörünü Switch SD kartına (veya emülatör mod klasörüne) kopyalayıp oyunu cihazda/emülatörde test edecek.

## Yapılanlar

- **Tam mod üretimi (`<oyun klasörü>/Persona 4 Golden TR Mod`):**
  - 51 yeni Türkçe görsel `grafik_temizleme/turkce/` klasörüne birleştirildi (toplam 120 PNG).
  - 5 satırdaki tipografik noktalama (`—` vb.) `.nxproj` içinde uyarlandı (169.155 satırda 0 desteklenmeyen karakter).
  - NXTR resmi `export_mod` çalıştırıldı (`yazılan=169.107`, `hatalı=0`, `reddedilen=48` sabit alan sınırı aşımı; `font0.fnt` yamalandı; 27 dosyada 71 doku güncellendi).
  - Ortak metin+grafik PAK'lar (`init_free.bin` 33 doku + 13 ortak PAK metin/grafik birleştirme) ve 6 DXT1 `.dds` dosyası `data_e.cpk` içine birleştirildi (`387,5 MB`, 1.915/1.915 üye).
  - Doğrulama: `font0.fnt` 6 Türkçe glif OK; `shuffle.arc` (195/218), `weapon.arc` (200/227), `init_free.bin` (3.392/5.187), `msg_POEM.bmd` (52/63) Türkçe harfli olarak geri okundu.

- **PC TR Yama eşleştirmesi (`<oyun klasörü>/Persona 4 Golden.nxproj`):** 173.899 satırdan **145.608 satır** kontrol kodları (`placeholders.problems`) ve sabit alan sınırları doğrulanarak `redacted` durumuyla projeye aktarıldı (PC yamasındaki `0x9C 0xF4` = `Ş` kodu temiz Unicode `Ş`'ye çevrildi). 13.403 satır kaynakla birebir aynı, 4.973 satır kontrol kodu uyumsuzluğu nedeniyle güvenle atlandı, 9.915 satır PC yamasında yoktu.
- **Grafik desteği (`resim.py` + `plugin.py`):** `TMX0` (`PSMCT32`, `PSMT8`, `PSMT4`), `SPR0`, `.dds`, `.png` çözücü/kodlayıcı eklendi; `GraphicsSupport` ve `derived_files` bağlandı. **437 benzersiz görsel** tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı (`turkce/` + `OKUBENI.txt` oluşturuldu). `pytest` 8/8 geçti, `ruff` temiz.

- **Gerçek NSP doğrulaması (`arac dogrula p4g`):** **1.671 dosya sınandı, 1.671 geçti, 0 kaldı** (1.666 metinli dosya, **173.899 satır**), içe aktarma bulgusu yok. Süre: 1 dk 37 sn.
- **Font yaması doğrulaması (`font.patch_font0`):** Gerçek Switch `init.bin/system/font/font0.fnt` üzerinde 1,41 saniyede 6 eksik Türkçe harf (`ı İ ş Ş ğ Ğ`) eklendi ve geri okunarak doğrulandı (`2.418.552 B -> 2.418.960 B`).
- **Birim testleri & lint:** `pytest eklentiler/p4g/tests/test_p4g.py` → 7/7 geçti; `ruff check eklentiler/p4g` → temiz; `arac eklentiler` → `[TAMAM] p4g 0.1.0`.

- **Teşhis (`arac teshis`):** TitleID `010062B01525C000` (v0) + `010062B01525C800` (v131072). RomFS 12 dosya (11 `.cpk`, 1 `.acf`). `data_e.cpk` (118,6 MB, 1.915 üye) İngilizce üst katman.
- **İskelet (`arac eklenti-olustur p4g`):** `eklentiler/p4g/` oluşturuldu, `eklenti.toml` TitleID'lerle güncellendi.
- **Derin tarama (`data_e.cpk`):** 1.027 `PMD1`, 671 `FLW0`, 62 `MSG1`, 4 `BVP`, 177 metinli `PAK` (`v1_252` / `v2_32`), 106 `.ftd`, 39 `.ctd`, 59 `.dat`, 26 `.tbl`, 1 `.fnt` (`init.bin > system/font/font0.fnt`). `OTHER WITH MSG1 = 0`.
- **Font analizi (`font0.fnt`):** Atlus `FNT0` (3.709 glif, 64×64 4bpp, 454 düğümlü Huffman ağacı, bit ofset tablosu). `ç Ç ö Ö ü Ü â Â î Î û Û` yerleşik; eksik `ı İ ş Ş ğ Ğ` için kullanılmayan `0x9C` yuvaları (`F1/F2/F3/F8/F6/F7`) doğrulandı.

## Engeller ve çözümler

- `init.bin` hem metin (`init/datMsg.pak`, `event/cmm.bin`) hem `font0.fnt` taşıyor → `P4GCpkArchive` iç üyeleri `init.bin/<üye>` olarak ayrı sunup `rebuild` sırasında birleştirecek.

## Denenip işe yaramayanlar

- (yok)

## Eklenti dışındaki betikler ve dosyalar

- (yok)

## Cihaz sonuçları

- **2026-12-23 (12 ekran görüntüsü, Switch):** `font0.fnt` (`ğ ş ı İ ç ö ü`) ve ana grafikler sorunsuz çalıştı.
- **2026-12-23 (yeni 18 ekran görüntüsü + Rusça yama analizi):**
  - Rusça yamanın `exefs/main` analizinde `.rela.dyn` (`R_AARCH64_RELATIVE = 0x403`) işaretçi yönlendirmesiyle kullanılmayan diğer dil dizgi havuzuna (`0x60857E..0x618000`) uzun satırların taşındığı doğrulandı.
- **2026-12-23 (giriş animasyonunda takılma):** `0x60857E..0x609200` ardışık havuzu içinde CRI video/CPK SDK dizgileri (`mpeg_codec`, `mpeg_dcprec`, `app0:/data/`, `GtocCrc`) bulunduğu için video çözücü takıldı. Havuz yalnızca Rusça yamanın Switch'te doğruladığı 6 saf yabancı dil altyazı bloğuyla (`4.193 B`) sınırlandı; **328 yerinde + 144 yönlendirmeli = 472 satır** (`634` IPS32 kaydı, `19,6 KB`), tüm CRI/MPEG/SDK dizgilerinin `%100` dokunulmadığı bellekte doğrulandı. Cihazda yeniden denenecek.
  - `resim.py`'ye `title/lesson.pack`, `title/musicCh.arc`, `title/animCh.arc` eklendi; **67 yeni eksik görsel** (Bay Edogawa TV Dersi dahil) `grafik_temizleme/yeni_eksik_grafikler/` (ve `orijinal/` + `cevrilmesi_gerekenler/`) klasörüne çıkarıldı. `pytest` 8/8 geçti, `ruff` temiz. Cihazda yeniden denenecek.

## Açık sorular

- ExeFS `main` içindeki kısa arayüz/ara sahne dizgileri gerekirse ikinci aşamada `exefs_patches` ile eklenebilir.


## 2026-12-23 — Tur 2: ExeFS IPS32 (.rela.dyn + sabit tablo) ve kalan metin/grafikler

- **Durum:** Mod güncellendi (`data_e.cpk` + `66B2B6D53549A6364A43F69E282E3882F4D7028E.ips`); cihazda/emülatörde henüz yeniden denenmedi.
- **Yapılanlar:**
  - `build_exefs_ips32.py` (scratch): Yalnızca Rusça yamanın Switch'te doğruladığı 6 yabancı dil altyazı bloğu (`4.193 B`) içine `.rela.dyn` yönlendirmesi (144 kayıt) + sabit genişlikli metin tabloları için güvenli sıfır-dolgu alanı desteği (359 yerinde kayıt, toplam 665 IPS32 kaydı, `20.568 B`). İnternet açılış uyarısı gerçek Türkçe harflerle (`ö ş ı ç ğ`) sığdırıldı; `arasahne isimleri.expatch` (örn. `"It All Started Here"` → `"Her Şey Burada Başladı"`) uygulandı. Bellek doğrulamasında `mpeg_codec`, `app0:/data/`, `GtocCrc` dokunulmamış olarak doğrulandı.
  - `apply_round2_updates.py` (scratch): Kullanıcının `yeni_eksik_grafikler/turkce/` klasörüne eklediği **26 yeni PNG** ana `turkce/` klasörüne kopyalanıp `title/animCh.arc` (2 doku), `title/lesson.pack` (21 doku) ve `title/musicCh.arc` (4 doku) içine gömüldü.
  - PC TR Yama'daki eksik kalan metin dosyaları (`0x9C F4 → 0x9C F8` `Ş` dönüşümüyle) `data_e.cpk` içine eklendi: `title/mode_init.arc` (`mode_init_help.bmd`, `modeTable.bin`), `init_free.bin` (`title/mode_custom.arc/modeTable.bin`) ve `title/animCh.arc` (`animCh.bmd`).
  - `verify_round2.py` (scratch): `data_e.cpk` (`462.555.040 B`, `1915/1915` üye) ve IPS32 bellek doğrulaması geçti.
- **Sıradaki adım:** Kullanıcının güncellenen `data_e.cpk` ve `66B2B6D53549A6364A43F69E282E3882F4D7028E.ips` dosyalarını SD karta kopyalayıp cihazda/emülatörde denemesi; Kontrolcü ekranında kırpılan `"Ara Sa"` etiketi için `turkce/` içindeki `init_free.bin__init__camp.arc__c_main01x2.spr__t*.png` görselinde `"Ara Sahne"` yazısını kısaltması.


## 2026-12-24 — Tur 3: Tam PC TR Yama denetimi, 69 ders başlığı, savaş MSG1 + M_NAME_MSG_CONF, Kuma→Teddie

- **Durum:** Tüm bilinen eksik metinler, harf dönüşümleri ve `Kuma→Teddie` kalıntıları temizlendi; `data_e.cpk` (`462.608.288 B`) ve `66B2B6D53549A6364A43F69E282E3882F4D7028E.ips` (`31.846 B`, 737 kayıt) güncel. Son `.ips` cihazda/emülatörde henüz denenmedi.
- **Yapılanlar:**
  - `translate_lesson_pack.py` (scratch): `title/lesson.pack` içindeki 69 benzersiz Jung psikolojisi ders başlığı (10 arc = 690 girdi) Türkçeye çevrilip mevcut grafikler korunarak `data_e.cpk` içine gömüldü.
  - `apply_2pngs_and_verify.py` (scratch): Kullanıcının güncellediği `c_main01x2.spr__t04_v2.png` ve `userCommunity.arc__ch_common.spr__t00.png` görselleri `init_free.bin` içine gömüldü.
  - `build_exefs_ips32.py` (scratch): `RODATA_SAFE_MIN_MEM = 0x5D2D20` (.dynstr sonu `0x5D2D15`); tüm 37 ASCII-dönüşmüş `.expatch` satırı gerçek Türkçe harflere çevrildi; tüm ilerleyen ara sahneler ve kayıt/ağ pencereleri (`Now saving...`, `Save complete.`, `Save failed.`, `Now loading...`, `Load this file?`, `Vox Populi`, `Rescue Request` vb.) eklendi; tüm `Kuma` kalıntıları `Teddie` yapıldı (`0` Kuma).
  - Gömülü Switch `MSG1` bloklarının tamamı yamalandı: `exe_retry` (`0x71EC9D`, `361/361 B`, 5/5), `exe_savas_ici` (`0x723CE3`, `8.123/8.123 B`, 89/89) ve `M_NAME_MSG_CONF` (`0x791D14 → 0x792608` Fransızca `198 B` yuvası, `.rela.dyn` `0x569CA0` yönlendirmesiyle `Evet` / `Hayır` / `> Devam?`).
  - `audit_pc_yama_full.py` (scratch): 575 `.expatch` kuralı ve 262 `PAK` metin dosyası doğrulandı; 0 eşleşmeyen `PAK`, 0 kalan İngilizce `MSG1` bloğu.
  - `font_onizleme.png` (artifact dir): `font0.fnt` Türkçe glif önizlemesi üretildi.
