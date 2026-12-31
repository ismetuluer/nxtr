# STEINS;GATE RE:BOOT — Oyun Haritası (NOT.md)

## Genel
- **Oyun:** STEINS;GATE RE:BOOT (Nintendo Switch)
- **TitleID:** `01008BC024FDE000` (Base v0), `01008BC024FDE800` (Update v196608 / v1.0.4)
- **Motor / Biçim:** M2 Emote / AdvEngine — `mzs\0` (Zstd + 131 bayt MT19937 XOR) + PSB v3/v4 (`*_info.psb.m` + `*_body.bin`)
- **Kaynak dil:** Tek İngilizce izi (`en`; `language.psb` sırası: `0=jp, 1=en, 2=tc, 3=sc`; `flowdata.lang` sırası: `0=en, 1=tc, 2=sc`). Ayrı US/EU izi yoktur.
- **Cihaz / Emülatör durumu:** **Cihazda denenmedi** (yerel `dogrula`, birim testleri ve yerel font piksel önizlemesi ile doğrulandı).

## Arşiv Yerleşimi (RomFS — 108 dosya, 5.8 GB)

| Arşiv | Boyut | Üye | `expire_suffix_list` | İçerik |
|---|---:|---:|---|---|
| `config_info.psb.m` / `config_body.bin` | 423.5 KB | 21 | `.psb.m` | Sistem metinleri, e-posta, TIPS, akış şeması, telefon, ayarlar |
| `scenario_info.psb.m` / `scenario_body.bin` | 24.7 MB | 188 | `.scn.m` | 183 `.ks` senaryo (179'unda EN) + 5 kayıt/liste PSB |
| `script_info.psb.m` / `script_body.bin` | 614.7 KB | 72 | `.nut.m` | Squirrel bayt-kodu (`RIQS`); yalnızca hata ayıklama logları (UI metni yok) |
| `font_info.psb.m` / `font_body.bin` | 91.9 MB | 12 | `.psb.m` | 4 Sarasa TTF, 3 Hiragino OTF, 3 SourceHanSans OTF, 2 PSB bitmap debug font |
| `image_hd_info.psb.m` / `image_hd_body.bin` | 1.07 GB | 768 | `.psb.m` | Arka plan, CG, harita, `ibg_006a..c_en`, `ibg_009a..h_en`, `attention`, `rule事件概要` |
| `motion_info.psb.m` / `motion_body.bin` | 520.9 MB | 137 | `.psb.m` | 31 UI/menü/kılavuz/telefon/diyalog motion PSB + karakter/sahne animasyonları |
| `sound_info.psb.m` / `sound_body.bin` | 159.0 MB | 672 | `.psb` | Ham PSB ses/müzik (şifresiz `PSB\0`) |
| `voice_info.psb.m` / `voice_body.bin` | 415.2 MB | 14.475 | `.psb` | Ham PSB seslendirme (şifresiz `PSB\0`) |
| `map_info.psb.m` / `map_body.bin` | 0 B | 0 | `.psb.m` | Boş arşiv |
| `movie/*.mp4` | 3.6 GB | 87 | — | Ara videolar (`fake_end_en`, `prologue01..03_en`, `sgreboot_worldlinechange_pt01_en`) |
| `overlay.png`, `overlaysd.png` | 24.5 KB | 2 | — | Ekran görüntüsü filigranı |

## `mzs\0` Biçimi
```
0x00: "mzs\0"
0x04: açık boyut (u32 LE)
0x08: zstd(veri) XOR MT19937(init_by_array(MD5(tohum + küçük_harf_dosya_adı)))[:131]
```
Üye adları dizinde uzantısız olabilir (`text`, `resg01_01.ks`); mzs anahtar akışı türetilirken
arşivin `expire_suffix_list` son eki eklenir (`text.psb.m`, `resg01_01.ks.scn.m`, `action.nut.m`).

## Metinler ve Kontrol Kodları
1. **Senaryo (`scenario_info.psb.m>resg*.ks`, 179 dosya):**
   - `scenes[si].texts[ti][1][1][1]` (İngilizce diyalog; ~24.739 satır).
   - **Kritik kural:** `texts[ti][1][1][0]` (konuşmacı adı) orijinalde Japonca (`倫太郎`, `紅莉栖`…) tutulur ve
     `script/message` bunu `config/chrname_list.psb` ile eşleştirir. **Asla değiştirilmez.**
   - Kontrol kodları: `<tips,ID,` (açılış) + `>` (kapanış) `paired_code("tips")` çifti (ortadaki kelime çevrilir), `%p` (katı).
   - 4 `.ks` dosyasında İngilizce yoktur (`_regist_bgm.ks`, `_regist_eventcg.ks`, `_regist_ibg.ks`, `_sample_sg.ks`, `sgre_test_*.ks`).
2. **Yapılandırma (`config_info.psb.m`, 7 dosya):**
   - `text`: 80 sistem/iletişim kutusu dizgisi (`%C`, `${dialog}`, `${needspace}`, `${result}`, `${error}` — `${…}` serbest `movable_code`).
   - `flowdata`: `lang[i].labels[0]` (342 düğüm etiketi).
   - `maildata`: 448 konu + 522 gövde (`</d>`, `</e>` kontrol kodları).
   - `maildoc`: 230 belge satırı (`RaiNet_Kakeru` vb.).
   - `mailex`: 1 İngilizce ek e-posta gövdesi (`</e>`).
   - `phone_master`: 28 kişi adı + 20 duvar kâğıdı adı.
   - `tips`: 290 TIPS (`name`, `ruby`, `ctgr`, `note` — 7 kategori: `Other`, `Internet`, `Otaku`, `Science`, `Chuunibyou`, `Akihabara`, `Future Gadget`).
3. **ExeFS `main` (`config_info.psb.m>_EXEFS_MAIN`):**
   - 12 kullanıcıya dönük İngilizce sistem/kayıt/yükleme/silme dizgisi (`Save Complated.`, `Load Complated.`,
     `Delete Complated.`, `Save Failed.`, `Load Failed.`, `Delete Failed.`, `Cancel this menu?`,
     `Overwrite a file?`, `Overwrite a broken file?`, `Delete a file?`, `No enough space on disk.`,
     `Load this critical file?`).
   - Dışa aktarmada `exefs_patches(code)` ile dinamik IPS32 (`<build_id>.ips`) üretilir (yerinde UTF-8 bayt sınırı).

## Fontlar (`font_body.bin`)
- **Yerleşik tam (18/18 Türkçe + şapkalı harf var):** `sarasamonoj-semibold.ttf.m`, `sarasamonosc-semibold.ttf.m`,
  `sarasamonotc-semibold.ttf.m`, `sarasauij-regular.ttf.m`.
- **Yamalanan CFF-CID OpenType fontlar (`font.py`):**
  - `hiragino_pro_w6.otf.m` (ana diyalog ve `ruby` fontu): eksik **3 harf (`ğ Ğ İ`)** eklendi → 18/18 tam.
  - `sourcehansansjp-medium.otf.m`: eksik **6 harf (`ğ Ğ ı İ ş Ş`)** eklendi → 18/18 tam.
- **Kapsam dışı:** `*_sc.otf.m`, `*_tc.otf.m` (Çince fontlar), `textfont12`/`textfont24` (PSB bitmap debug fontları).
- Yerel piksel önizlemeleri `<oyun klasörü>/font_onizleme/` altında üretildi ve görsel olarak doğrulandı.

## Grafikler (`image_hd_body.bin`, `motion_body.bin`, `overlay*.png`)
- Doku biçimleri: lineer `ASTC_8BPP` (ASTC 4×4, swizzle yok), `L8`, `A8`. `motion` PSB v4 dosyaları `0x22`–`0x25`
  `ExtraChunk` başvurusu içerir (`resim.PsbV4`).
- Tüm 55 yazılı görsel PNG olarak `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne çıkarıldı:
  - 2 gevşek PNG (`loose__overlay.png`, `loose__overlaysd.png`)
  - 13 `image_hd` görseli (`attention`, `ibg_006a..c_en`, `ibg_009a..h_en`, `rule事件概要`)
  - 40 `motion` UI dokusu (31 UI motion üyesi: `title`, `main`, `menu`, `help`, `config`, `cellphone*`, `dialog`, `saveload`, `tips`, `get_tips`, `backlog`, `cgmode`, `cgview`, `clearlist`, `command`, `gamemode`, `loading`, `logo`, `observer`, `old_config`, `quicksave_info`, `select`, `subwindow`, `textviewer`, `button`, `charaselect`, `envselect`)
- Numaralı seri kontrolü: `ibg_006a..c_en` (kesintisiz), `ibg_009a..h_en` (kesintisiz), `sgreboot_worldlinechange_pt01..17`
  (kesintisiz), `prologue01..03` (kesintisiz); `map` (00–31, 501–510, 601–605 blokları), `mask03..19_re` ve `resg_bg*`
  oyunun kendi sahne numaralandırmasıdır.

## Videolar (`movie/*.mp4`, 87 dosya, 3.6 GB)
- İngilizce kopyası olan videolar: `fake_end_en.mp4`, `prologue01_en.mp4`, `prologue02_en.mp4`, `prologue03_en.mp4`,
  `sgreboot_worldlinechange_pt01_en.mp4`. Gömülü İngilizce yazı/altyazı varsa video bindirme ayrı adım olarak yapılır.

## Boyut Küçültme / Delta Planı
- **Yalnızca metin + font yaması:** `config_body.bin` (423 KB) + `scenario_body.bin` (24.7 MB) + `font_body.bin` (91.9 MB) = **~117 MB** (ek kanca gerektirmez, doğrudan Atmosphère/emülatörde çalışır).
- **Grafik yaması eklendiğinde (`image_hd_body.bin` 1.07 GB + `motion_body.bin` 520.9 MB = 1.6 GB):**
  1. **Öncelikli yol (M2 Gevşek Dosya):** `*_info.psb.m` dizininden değişen görsel üyesini çıkarıp (`index_without`) üyeyi RomFS'te gevşek dosya olarak vermek (`image/<ad>.psb.m`, `motion/<ad>.psb.m`) — cihazda doğrulanmalı.
  2. **Garantili yol (`exefs/subsdk9` + `AADL` v1 `.delta`, `delta.py`):** Gevşek dosya çalışmazsa `delta.py` yalnızca değişen üye baytlarını `.delta` dosyasına yazar ve `apply_aadl_delta` ile SHA-256 birebir doğrular; 1.6 GB mod birkaç MB'a iner.

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| `mzs\0` 64-bayt XOR ile `Data corruption detected` | Bu oyunda MT19937 XOR akışı 64 değil **131 bayt**tır | `arsiv.py` içinde `MZS_KEY_STREAM_LEN = 131` kullan |
| `motion` PSB okurken `PSB değer türü 0x22 desteklenmiyor` | Çekirdek `psb.py` v4 `ExtraChunk` (`0x22`–`0x25`) okumuyor | `resim.PsbV4` alt sınıfında `0x22`–`0x25` işle |
| `psb.replace_root` yeni dizge eklerken hata veriyor | `replace_root` dizge tablosunu genişletmez | Metin yazımında `Psb.string_refs()` + `psb.replace_strings()` kullan |
| `font.py` standart CFF'te `KeyError` | `charStringsAreIndexed=True` iken doğrudan atama çalışmaz | `charStringsIndex.append(cs)` + `charStrings[gname] = idx` kullan |
| `config_info.psb.m` üyeleri `dogrula`'da geçip uygulamada taranmadı | `scanner.py` `detect`'e arşiv öneki olmadan yalnızca üye adını (`text`, `tips`…) geçirir | `plugin.py` `detect` öneksiz `CONFIG_TEXT_MEMBERS` adlarını da tanır |
