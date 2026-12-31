# NOT.md — Professor Layton and the New World of Steam (Switch)

## Oyun ve Sürüm Bilgisi
- **Oyun:** Professor Layton and the New World of Steam (`L5LT_UE`)
- **Motor:** Unreal Engine 5 (PAK v12 + IoStore v8, Oodle Kraken sıkıştırmalı, şifresiz)
- **TitleID:** `01007E301AA90000` (Base v0), `01007E301AA90800` (Update v131072 / v1.0.2)
- **Kaynak dil:** İngilizce (`en_US` — dışa aktarmada hem `en_US` hem `en_GB` sütunlarına Türkçe yazılır)
- **Mod çıktısı:** `atmosphere/contents/01007E301AA90000/romfs/L5LT_UE/Content/Paks/L5LT_UE-Switch_NXCeviri_P.{pak,utoc,ucas}`
  - UE5 yerel `_P` yama katmanı kullanılır; orijinal 8.6 GB `.ucas` ve 1.09 GB `.pak` kopyalanmaz, `.sig` dosyası yoktur, Skyline/`subsdk9` delta kancası gerekmez.

## Arşiv Yerleşimi
- `L5LT_UE/Content/Paks/L5LT_UE-Switch.pak` (1.09 GB, PAK v12, Oodle, 2.714 üye; `L5LT_UE/*`: 502 üye — `.ufont`, `.lua`, `.usm`, `.awbdelta`, `.ini`)
- `L5LT_UE/Content/Paks/L5LT_UE-Switch.utoc` (12.2 MB, v8) + `.ucas` (9.22 GB, Oodle, 75.226 entry, 72.222 dosya — tüm `.uasset`/`.ubulk`/`.umap` varlıkları)
- `L5LT_UE/Content/Paks/global.utoc` (974 B) + `global.ucas` (4.23 MB)

## Katman 1 — RomFS Metinleri
- **Ana metin tablosu:** `L5LT_UE/Content/Paks/L5LT_UE-Switch.utoc>L5LT_UE/Content/svn_data/Data/Master/DataAsset/DA_TextMaster.uasset` (11.470.498 B)
  - Biçim: UE5 ZenPackage (`header_size = 0x138`, `0xD0`'da `<Q cooked_serial_size = len(data) - header_size - 4`), tek export (`0x00003167` = 12.647 kayıt), her kayıt `00 17` + `<Q` TextID + 10× FString (`ja_JP`, `en_US`, `en_GB`, `fr_FR`, `it_IT`, `de_DE`, `es_ES`, `zh_TW`, `zh_CN`, `ko_KR`), son 8 bayt `00 00 00 00 c1 83 2a 9e`.
  - Dolu `en_US`: **11.580 satır** (`en_GB`: 11.401). Switch ve PC'de TextID kümesi %100 aynı (12.647/12.647).
  - PC TR yamasından aktarım: **11.575 satır** kayıpsız aktarıldı, **5 satır** kontrol kodu uyuşmazlığından reddedildi (`2363`, `2366` Switch demo kayıt uyarıları PC'de yalnızca sayı olarak bırakılmış; `11123`, `12123`, `15126` PC'de tek `<color_red_01>...</>` çifti iki satıra bölündüğü için 2 kod yerine 4 kod içeriyor), **0** yeni Switch-özel satır.
  - Kontrol kodları: `<color_red_01>`/`<color_green_01>` … `</>` (`paired_code`), `<img .../>`/`<keyicon .../>` ve `{0}`/`{ITEM}`/`{PAGES}`/`{FreeNazoNum1}` vb. (`movable_code`).
- **Klavyeli bulmaca harf kutusu yaması:** `L5LT_UE/Content/LT_Content/Quiz/QuizMain/Stage/n1920/BP_Quiz1920Stage.uasset` (2.226 B; `0x07cf` ve `0x07db`: `0x05 -> 0x06`, Türkçe 6 harfli cevap için).
- **Kapsam dışı bırakılanlar:**
  - 6 `.locres` dosyası (hepsi `Engine/` altında; motor/editör/OnlineSubsystem iç dizgileri).
  - 102 diğer `/Data/Master/DataAsset/*.uasset` ve `/L5LT/Guides/Tutorials/DA/*.uasset`: 0 İngilizce kullanıcı cümlesi.
  - 389 `.lua` dosyası (`L5LT_UE/Content/svn_data/Script/Lua/`): akış kodu, yalnızca 6 hata ayıklama log dizgisi.

## Katman 2 — Program Kodu (ExeFS `main`)
- `exefs/main` açılmış boyutu: 162.179.241 B.
- ASCII ve UTF-16LE anahtar sözcük taramasında yalnızca UE5 motoru CVar/Log/ağ hata ayıklama dizgileri bulundu; oyun içi tüm sistem, kayıt, kontrolcü ve uyarı dizgileri `DA_TextMaster.uasset` içinde yer alıyor. IPS yaması gerekmedi.

## Katman 3 — Resimdeki Yazılar (Grafikler)
- Switch dokuları **linear** (Tegra swizzle yok): `PF_DXT5`, `PF_BC7`, `PF_B8G8R8A8`.
- 13/33 PC UI dokusu Switch'te yarı çözünürlüktedir (`UI_LangSelect_Text_*`: 236×56 vs 472×112, `Nazo_ResultFrame_*`: 2652×532 vs 5304×1064 vb.). Eklenti her Türkçe PNG'yi Switch'in kendi orijinal boyutuna (`LANCZOS`) ve piksel biçimine yeniden kodlayıp `.uasset` içine yazar.
- `grafik_temizleme/orijinal/`: **124** Switch orijinal yazılı UI/eğitim dokusu çıkarıldı (33 temel arayüz/telop/etkinlik + 91 ek eğitim/ENDCard/OpeningTitle/MiniGameSelect görseli).
- `grafik_temizleme/turkce/`: **124** dosya mevcut; **122** düzenlenmiş Türkçe görsel Switch boyut ve piksel biçimlerine yeniden kodlanarak moda yazıldı (2 görsel orijinalle aynı kaldığı için atlandı).
- **Dokunulmaz (çeviri dışı):** Bulmaca ipucu/çözüm çizimleri (`UI/Images/QuizHint/`, `UI/Images/Nazo_CorrectImage/`, `LT_Content/Quiz/QuizMain/Texture/`), ana oyun logosu (`Logo_Image/`), anket QR (`Survey/`).

## Katman 4 — Fontlar
- `L5LT_UE/Content/Data/Fonts/` altında 28 `.ufont` (9 Latin/oyun + 19 CJK) ve `UI/Fonts/Num_Pika.ufont` (rakam):
  - `BO-CetraDisplayPro-Medium.ufont`: 18 Türkçe harfin tamamı yerleşik.
  - **Yamalanan 8 CFF/OTF oyun fontu:** `BO-GSanSrfStd-Bd-Sdf-Stream`, `BO-GSanSrfStd-Bd-Stream`, `BO-GSanSrfStd-Bd`, `BO-GSanSrfStd-UB`, `BO-HarucraftStd-Heavy`, `BO-KakuminPro-Medium-Stream`, `BO-KakuminPro-Medium`, `BO-TBUDMinStd-Heavy`.
  - Hepsinde `ç ı ö ü Ç Ö Ü â î û Â Î Û` (13/18) yerleşik; eksik 5 harf (`ğ İ ş Ğ Ş`) eklenti tarafından her fontun kendi konturlarından türetilip eklendi, yeniden okunarak doğrulandı ve yerel piksel önizlemesi (`font_onizleme.png`) gözle kontrol edildi.

## Katman 5 — Videolar
- `L5LT_UE/Content/svn_data/resources_svn/Movie/` altında 21 `.usm` (CriWare Sofdec2) video dosyası var (2'si `L5VI_*_en.usm` marka girişi, kalanı ara sahneler — altyazılar `DA_TextMaster` üzerinden çizilir).

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| Yerleşik PAK okuyucu `L5LT_UE-Switch.pak` için "geçerli değil" diyor | PAK sürümü v12 (`FPakInfo` sondan 204 B) ve Oodle Kraken sıkıştırmalı | Eklenti içinde `PakV12Reader` + `LaytonPakArchive` (`_P.pak` v7 çıktı) yazıldı |
| 13 PC UI dokusu Switch'te yarı çözünürlükte (`236x56` vs `472x112`) | Switch sürümü bazı UI dokularını 1/2 çözünürlükte paketlemiş | PC dokuları doğrudan kopyalanmaz; PNG'ye çözülüp Switch boyutuna ölçeklenir ve Switch'in kendi PF biçimine yeniden kodlanır |
| `2363` ve `2366` satırları PC aktarımında reddedildi | PC yamasında Switch demo kayıt uyarıları yerine ham sayı (`2363`/`2366`) bırakılmış | Kontrol kodu denetimi satırları reddetti; Switch'in özgün İngilizcesi korundu |

## Cihazda Deneme Durumu
- Henüz cihazda/emülatörde denenmedi.
