# STEINS;GATE RE:BOOT — Çalışma Günlüğü (CALISMA_GUNLUGU.md)

## Şimdiki durum
- **Durum:** Tam Atmosphère modu (`mod_atmosphere\`, **1,95 GB**) ve M2 gevşek dosya (`index_without`) küçültülmüş modu (`mod_atmosphere_kucuk\`, **442,0 MB** / videosuz **81,4 MB**) ayrı klasörlerde üretildi (**ikisi de cihazda/emülatörde denenmedi**).
- **Sıradaki adım:** Önce `mod_atmosphere_kucuk\` klasörünü cihazda/emülatörde denemek; gevşek dosya çalışırsa 442 MB sürümle devam etmek, çalışmazsa tam `mod_atmosphere\` (1,95 GB) ya da `delta.py` + `exefs/subsdk9` yoluna geçmek.

## `/swarm` Düzeltme Turu 1 & 2× Kıyas Yenileme Sonuçları (2026-12-29)
- **`gfx-ai-stylist` (#37 `[done]`):** 11 `image_hd__ibg_006/009` (sıkı LCD maskesi, `frame_diff=0`, `alpha_diff=0`) + 10 `motion` atlasındaki 46 stilli/metalik/devre/neon/piksel-sanat UV (etiketsiz beyaz parlama maskeleri dahil) temiz `orijinal/` tabanından üretildi (`OUTSIDE_UV_DIFF=0`).
- **`gfx-pillow-fixer` (#38 & #40 `[done]`):** 10 salt-Pillow dosya (Tur 1A) + 10 hibrit atlas (Tur 1B, 46/46 AI UV ve tüm JP/SC/TC/dişli/rakam komşuları bayt düzeyinde korunarak, 302 UV) düzeltildi (`outside_uv_px=0`, `broken_neighbors=0`, `ai_damaged=0`, `meta=[]`).
- **`video-editor` (#42 `[done]`) & `denetmen-9` (#44 `[OY: ONAY]`):** `denetmen-9` (#35) 4 video kusuru kök nedeninden düzeltildi ve **5/5 Türkçe MP4 videosu (`ffprobe` + 21 adet 2× kıyas + tam kare kontrolü) `denetmen-9` tarafından `[OY: ONAY]` ile sıfır kusurla onaylandı** (`fake_end_en` 10/10 kart, `sgreboot_worldlinechange_pt01_en` `f=14/f=15` sıfır sızıntı, `prologue01..03_en` sıfır hayalet; cihazda/emülatörde denenmedi).
- **`kiyas-builder` (#43 `[done]`):** `D:\Nintendo\STEINS;GATE RE-BOOT\grafik_temizleme\kıyas\` altında **40 PNG + `indeks.txt` (692 kart)** sıfırdan yenilendi:
  - `outside_uv_px = 0` (21/21 `motion` atlası)
  - **`[UV-TASMA]`:** **208 → 0** (`TAMAM`: 665/682; `[UV-SINIR]`: 13; `[TASMA]`: 4)
  - **32 dosya içi kalan çevrilmemiş EN ikon:** **0** (yalnızca 23 dokunulmamış eski/JP/SC-TC/telif orijinal referansı).

## `/swarm` 1. Tur Bulguları (2026-12-29)
- **2× Kıyas Paketi (`kiyas-builder` #19):** `D:\Nintendo\STEINS;GATE RE-BOOT\grafik_temizleme\kıyas\` altında 34 PNG + `indeks.txt` (745 kart: `Grup_A..N`, `Grup_EKSIK_1..2`), çift zemin (`#141418` + `#FFFFFF`) ve PSB v4 UV kutularıyla sıfırdan üretildi (`scratch/build_kiyas.py`, `scratch/motion_uv_boxes.json`).
- **9/9 Grafik Denetmeni 1. Tur Oyları (hepsi `[OY: RET]`):**
  - `denetmen-1` (#22 — UV/Kırpılma): 11 atlasta 210 UV taşması/kırpılması.
  - `denetmen-2` (#27 — Arka Plan/Hayalet): 8 dosyada hayalet hale/komşu artığı (`L17` 193 px hale, `D28` `YA/Y/KA`, `J29` `TIŞ`, `F24` `AÇIK<`, `G22/G39/G46/G52/G59`, `I22/I25`, `K25..30`, `K44`, `L9/L11/L16`); `Grup_A/B/C/E/H/N/M` arka plan temiz.
  - `denetmen-3` (#24 — Tipografi/Oran): Gereksiz küçültme (boy düşüşü), `off/on` uyumsuzluğu, `get_tips` 180+ küçük rozet.
  - `denetmen-4` (#30 — Eksik EN): `saveload` 3 unutulmuş EN rehber çubuğu (`0016/0020/0059`) + 13 bölüm başlığı (`0102..0150`) + `NO DATA/PAGE/PLAY TIME/SAVE DATE`; `cellphone` `0113 MENU`; `observer` `WORLD LINE` + alt slogan; `dialog` 2× `OK`; `help` 5× `Back`; `backlog` 99× `atchan_name_en`; `cgmode_000` 2× `NO DATA`; `tips` `NEW`; `get_tips` N80 `Maid Cafe` → `Maid Kafe`; 11 atlasta `OPERATION GUIDE`; 8 ekranda stilli dev başlık/dişli/sloganlar. Çevrilmeyen 23 dosya temiz doğrulandı.
  - `denetmen-5` (#28 — Türkçe İmla/Sözlük): `help` `IPUCLARI/IPTAL/SEC/GEÇMIŞ`; `config` F20 `YAVAS`; `menu` diyakritik kırpılmaları; `tips` `Okunmamış` vs `Okunmadı`; `main`/`backlog` 3 konuşmacı adı çelişkisi (`40/46/48`); `kâğıt` (nxproj 14/14) vs `kağıt`; `Ön İzleme` (TDK); `L1 WORLD LINE`.
  - `denetmen-6` (#25 — Stil/Efekt): Tek-maske ihlalleri, metalik/turuncu/cyan efekt kayıpları, `gfx-ai-stylist` gerektiren stilli öğeler.
  - `denetmen-7` (#29 — Hizalama/Komşu Koruma): `D32` devre 10 px kesik, `J35` dişli 5 px kesik, `F28` dişli kesik, `subwindow` 4 dijital saat rakamı hasarlı, `cellphone` 12 + `main` 20 + `saveload` 9 JP/SC/TC komşu hasarlı; `config`/`help`/`backlog`/`main`/`get_tips`/`loading`/`title` hizalama yönü hataları; rehber çubuğu ikon sıkışması.
  - `denetmen-8` (#26 — Teknik Doku/Alfa): 32/32 W×H/RGBA/mod4 TAMAM; `observer`/`cgmode_000`/`ibg_006-009`/`logo_002` dokunulmayan piksellerde küresel kayma; `menu`/`get_tips` opaklık delinmesi (`alpha<255`); `loading` dış parlama kaybı (%89); `help` `alpha=204/128` kutu bozulması; UV dışı alfa sızıntısı.
  - `denetmen-10` (#23 — Bütünsel UX): Ekranlar arası tutarsızlıklar, okunaksız koyu cyan (`cgmode_000`, `subwindow`), eksik EN öğeler, videolar henüz hazır değil.
- **Videolar (`video-editor` #31 `[done]`):** `videolar_turkce/` içinde **5/5 İngilizce hikâye videosu tamamlandı** (`prologue01_en.mp4` 108,0 MB, `prologue02_en.mp4` 35,9 MB, `prologue03_en.mp4` 117,4 MB, `fake_end_en.mp4` 101,2 MB, `sgreboot_worldlinechange_pt01_en.mp4` 15,2 MB; hepsi `1280x720`, `30 fps`, orijinal kare sayısı/süre/ses birebir korundu) + **16 adet 2× kıyas karesi** (`videolar_turkce/kiyas/`) üretildi; diğer 82 RomFS videosunda gömülü konuşma altyazısı olmadığı doğrulandı. `denetmen-9` incelemesine hazır.
- **Not (Kota durumu):** 2026-12-29 14:21 (UTC+3) itibarıyla Gemini kotası %1'e düştü (yenilenme `13:59:38Z` / `16:59:38 TRT`), 3. parti Claude kotası 429 limitinde. Tüm bulgular bu günlüğe kaydedildi; kota sıfırlanırsa kalan adım doğrudan buradan devam edebilir.

## Doğrulama sonuçları
- `python -m nxceviri.arac dogrula steinsgate_reboot <base> <update>`: **191 dosya sınandı, 191 geçti, 0 kaldı** (`İçe aktarma:` bulgusu yok).
- `python -m nxceviri.arac eklentiler`: `[TAMAM] steinsgate_reboot 0.1.0`, `İçe aktarma:` bulgusu yok.
- `python -m pytest -q eklentiler/steinsgate_reboot/tests/test_steinsgate_reboot.py`: **6 passed in 0.99s**.
- `python -m ruff check eklentiler/steinsgate_reboot`: **All checks passed!**
- `nxceviri/` altında hiçbir dosya oluşturulmadı veya değiştirilmedi.
- `plugin.py` `detect` öneksiz `config_info.psb.m` üyelerini tanıyacak şekilde düzeltildi (test eklendi, 6/6 yeşil); eksik 7 `config` dosyası (2.083 satır) `STEINSGATE REBOOT.nxproj`'a mevcut 24.112 çeviri korunarak aktarıldı (toplam 26.195 satır).

## Yapılanlar
1. **Teşhis (`arac teshis` & `arac font`):** TitleID `01008BC024FDE000` (v0) + `01008BC024FDE800` (v1.0.4 / v196608), 108 RomFS dosyası (5.8 GB), M2 `mzs\0` + PSB v3/v4 yapısı tespit edildi.
2. **`mzs\0` çözümü:** `mzs\0` = u32 açık boyut + Zstd + 131 bayt MT19937(MD5(tohum + basename.lower())) XOR. Tüm 9 `*_info.psb.m` / `*_body.bin` arşivi eksiksiz açıldı.
3. **4+1 katman bağımsız tarama:**
   - RomFS metinleri: `scenario_body.bin` (179 `.ks` dosyası, ~24.739 EN diyalog), `config_body.bin` (`text`, `flowdata`, `maildata`, `maildoc`, `mailex`, `phone_master`, `tips`). `script_body.bin` (72 `.nut.m`) yalnızca debug logları içeriyor.
   - ExeFS `main`: 12 kullanıcıya dönük İngilizce sistem/kayıt/yükleme/silme dizgisi bulundu (`config_info.psb.m>_EXEFS_MAIN` + dinamik IPS32).
   - Grafikler: `image_hd` (13 yazılı üye) + `motion` (31 UI üye, 40 doku) + 2 gevşek PNG = 55 PNG `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı (`turkce/` hazırlandı). Doku biçimi: lineer `ASTC_8BPP` (ASTC 4×4, swizzle yok), `L8`, `A8`.
   - Fontlar: `sarasamonoj/sc/tc` ve `sarasauij` 18/18 tam; `hiragino_pro_w6.otf.m` (+ğ Ğ İ) ve `sourcehansansjp-medium.otf.m` (+ğ Ğ ı İ ş Ş) CFF-CID yamasıyla 18/18 tam yapıldı ve `<oyun klasörü>/font_onizleme/` PNG önizlemeleri üretilip görsel olarak doğrulandı.
   - Videolar: 5 `_en.mp4` video tespit edildi (`fake_end_en`, `prologue01..03_en`, `sgreboot_worldlinechange_pt01_en`).
4. **Eklenti ve TDD testleri:** `eklentiler/steinsgate_reboot/` altında `arsiv.py`, `metin.py`, `exefs.py`, `font.py`, `resim.py`, `delta.py`, `plugin.py` ve `tests/test_steinsgate_reboot.py` yazıldı; 6/6 sentetik test geçti (`python -m pytest -q`).
5. **`arac eklentiler`:** `[TAMAM] steinsgate_reboot 0.1.0`, sıfır `İçe aktarma:` bulgusu.

## Karşılaşılan engeller ve çözümleri
- `mzs\0` 64 bayt akışla `Data corruption detected` verdi → 1..2496 aralığında taramayla `klen = 131` bulundu.
- `psb.replace_root` yeni dizge ekleyemiyor → `metin.py` `Psb.string_refs()` + `psb.replace_strings()` tabanlı yeniden yazıldı.
- `motion` PSB v4 `0x22` `ExtraChunk` desteklenmiyordu → `resim.PsbV4` alt sınıfı eklendi.
- Standart CFF sentetik fontta `charStrings[gname] = cs` `KeyError` verdi → `charStringsAreIndexed` kontrolüyle `charStringsIndex.append` kullanıldı.

## Denenip işe yaramayanlar
- `mzs\0` için 64 baytlık standart `mdf` akış uzunluğu (yalnızca ilk 4 bayt Zstd imzası tuttu, gövde bozuldu).
- `psb.replace_root` ile metin değişikliği (yeni dizge eklemeye izin vermiyor).

## Cihaz sonuçları
- **1. cihaz denemesi (27 ekran görüntüsü):** Oyun açıldı; diyaloglar, Türkçe harfler (`ğ Ğ ı İ ş Ş ç Ç ö Ö ü Ü â`), telefon/e-posta, onay kutuları ve `<tips>` bağlantıları düzgün çalıştı.
- Tespit edilip giderilenler:
  - 9 motion atlasında **124 UV sınırı taşan/kesilen ikon** (`menu`, `config`, `tips`, `main`, `cellphone`, `subwindow`, `cgmode`, `dialog`, `title`) piksel hassasiyetinde kendi PSB UV kutularına sığdırıldı; 4 pasif yan menü butonu (`KAYDET`, `YÜKLE`, `YARDIM`, `MENÜYÜ KAPAT`), `config` pasif `AÇIK`/`KAPALI` çifti ve `tips` `Okunmadı` sıfırdan temizlendi.
  - `motion__get_tips__tex.png`: Sağ üst bildirimdeki **290/290 TIPS başlığı** (`The Organization` → `Örgüt`, `True Name` → `Gerçek Ad`, `EM Wave` → `EM Dalgası`, `Capsule Toy` → `Kapsül Oyuncak`…) yamalanmış `hiragino_pro_w6.otf` ile Türkçeleştirildi.
  - `motion__backlog__tex.png`: **35 rol/ünvan konuşmacı adı** (`Young Girl` → `Genç Kız`, `Policeman` → `Polis`, `Butler` → `Uşak`, `Lady` → `Kadın`…) Türkçeleştirildi.
  - `grafik_temizleme/kıyas/` (`Grup_A..D.png`) görsel olarak doğrulandı ve güncel Atmosphère modu (`mod_atmosphere/`) yeniden üretildi.
  - 2. cihaz denemesi kullanıcıdan bekleniyor.
