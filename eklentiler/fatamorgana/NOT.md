# NOT — The House in Fata Morgana: Dreams of the Revenants Edition

## 1. Oyun kimliği ve sürüm
- **TitleID:** `010016101100A000` (Base v0; update yok)
- **Motor:** Unity (IL2CPP, `global-metadata.dat` v24) + gömülü KiriKiri/KAG3 (`.ks`) senaryo betikleri
- **Kaynak dil:** İngilizce (`ks_en` klasörleri ve CSV tablolarında 3. kolon; JP kopyaları `ks_jp` ve 2. kolondadır)

## 2. Dosya ve arşiv yerleşimi
- `Data/resources.assets` (28.3 MB) + `Data/resources.assets.resS` (155.8 MB):
  - 111 adet `TextAsset`: 52 `ks_en` (senaryo/SS/FD/append/macro), 52 `ks_jp`, 7 sistem/yapılandırma tablosu (`SystemMessageData`, `mess_win_data`, `bgimage_size_info`, `fgimage_size_info`, `yoffset_data`, `LineBreaking Leading Characters`, `LineBreaking Following Characters`)
  - 16 adet `TMP_FontAsset` (`MonoBehaviour`, tip ağacı silinmiş ham bayt)
  - 132 adet `Texture2D` (arayüz, düğmeler, Save/Load/Config ekranları, font atlasları)
- `Data/sharedassets0.assets` (175 KB) + `.resS` (7.5 MB): `NotoSerif-Regular/Bold/Italic/BoldItalic SDF` (4 ana diyalog/UI fontu) ve `select_YN_*`, `Password_bg`
- `Data/sharedassets1..12.assets`: Menü görselleri ve CSV tabloları (`sharedassets8`: `ArtGalleryData`, `sharedassets9`: `ConcertHallData`, `ConcertHallData_FD`, `ConcertHallData_honpen`, `sharedassets10`: `ChapterMenuData`)
- `Data/StreamingAssets/AssetBundles/Switch/`:
  - `bgimage` (653.8 MB, 983 Texture2D)
  - `bgimage_en` (4 KB, 1 placeholder 21x32 Texture2D)
  - `ui_images` (356.0 MB, 303 Texture2D: `UnityArt_Illustrations_1..29`, `thumb_*`, `*_art`, `FataLogoSample`, `*_mess_win*`, geçiş maskeleri)
  - `lyrics_en` (25.7 MB, 30 Texture2D: şarkı sözü görselleri)
  - `lyrics_jp` (4 KB, 1 placeholder 21x32 Texture2D)
  - `fgimage_pack` (61.5 MB, 184 Crunch DXT5 sprite atlası)
  - `bgm` (340.6 MB), `sound` (64.7 MB), `voice` (320.7 MB) — ses paketleri
- `Data/StreamingAssets/movie_fullHD/` (1.1 GB, 33 `.mp4` dosyası: `MOV_intro.mp4`, `MOV_introFD.mp4`, `MOV_staffroll_*.mp4`, `MOV_DeadEndRoll.mp4`, `Chapter/mov/*.mp4`, `Chapter/mov_reverse/*.mp4`)

## 3. Metinler nerede ve biçim
- **KiriKiri `.ks` (`data/*/ks_en/*`):**
  - `ks_en` toplam 52 dosya: `scenario/` (21), `scenario_append/` (5), `scenario_ss/` (19), `scenariofd/` (7).
  - Not: `data/scenario_ss/ks_en/title` dosyası Japonca içerir (başlık görsel/efekt sahnesi).
  - Diyalog/anlatı satırları, `[SetSpeaker name="..."]`, `[draw_name name="..."]`, `[title name="..."]`, seçim/etiket komutları ve KiriKiri etiketleri (`[l]`, `[r]`, `[p]`, `[cm]`, `[resetfont]`, `[i]`, `[ruby ...]`, vb.).
- **CSV Tabloları:**
  - `SystemMessageData` (150 satır): `ID, JP, EN` — tüm sistem/onay/uyarı/menü dizgileri.
  - `ChapterMenuData` (25 satır): `ID, flag, script1, script2, label, JP_title, EN_title, JP_desc` (EN açıklama alanı yok veya `ks`/başka yerde; kontrol edilecek).
  - `ConcertHallData` (116 satır), `ConcertHallData_FD` (39 satır), `ConcertHallData_honpen` (65 satır): `dosya, şarkı_sözü_görseli, JP/EN_ad, EN_ad`.
  - `ArtGalleryData` (102 satır): yalnızca görsel dosya adları (çevrilecek metin yok).
- **ExeFS `main` ve `global-metadata.dat`:**
  - `main` (51.8 MB açılmış) içinde oyuna ait kullanıcıya dönük İngilizce sistem/uyarı dizgisi yok; sistem mesajları `SystemMessageData` içindedir.

## 4. Fontlar
- Tip ağacı silinmiş `MonoBehaviour` (`TMP_FontAsset`, `TMP_Glyph` stride=36 bayt, `A=65, B=66, C=67` ile doğrulanmış):
  - `Data/sharedassets0.assets`: `NotoSerif-Regular/Bold/Italic/BoldItalic SDF` (345-354 glif). `ç ö ü Ç Ö Ü â î û Â Î Û` var; eksik: `ğ Ğ ı İ ş Ş` (6 harf).
  - `Data/resources.assets`:
    - `LibreBaskerville-Regular/Bold/Italic/Italic-Bold SDF` (211 glif): `ç ö ü Ç Ö Ü â î û Â Î Û` var; eksik: `ğ Ğ ı İ ş Ş`.
    - `MotoyaMinchoPro-W3/W4/W5 SDF`, `MotoyaReisyoStd-W4 SDF`, `font_1_ant-kaku SDF` (7020-7087 glif): `ç ö ü Ç Ö Ü â î û Â Î Û` var; eksik: `ğ Ğ ı İ ş Ş`.
    - `OvertheRainbow SDF` (209 glif): `ç ö ü Ç Ö Ü â î û Â Î Û` var; eksik: `ğ Ğ ı İ ş Ş`.
    - `Anton SDF`, `Bangers SDF`, `Electronic Highway Sign SDF`, `Oswald Bold SDF`, `Roboto-Bold SDF` (95-98 glif, Unity TMP varsayılanları): 18 Türkçe harfin tamamı eksik.

## 5. Resimdeki yazılar
- `lyrics_en`: 30 adet şarkı sözü görseli (`歌詞_*`, 2048x1152).
- `resources.assets` + `sharedassets0..12.assets` + `ui_images`: 76 adet yazılı menü/başlık/düğme/logo görseli (`FataLogoSample`, `BG_mainmenu_*`, `Config_title`, `Config_Voice_*`, `Save_title`, `Load_title`, `Extra_title`, `Ex_*_title`, `EndingList_title`, `Password_title`, `SaveLoad_NoData*`, `SaveLoad_new`, `select_YN_*`, `select_choice_*` vb.).
- Toplam **106 yazılı görsel** tek düz `<oyun klasörü>/grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarıldı.
- `ui_images` numaralı seri kontrolü: `UnityArt_Illustrations_1..29` ve `thumb_UnityArt_Illustrations_1..29` eksiksiz (1-29 arası boşluk/atlama yok).

## 6. Mod çıktısı ve boyut küçültme
- `font.py` Alpha8 atlası doğrudan `.assets` içine gömerek `m_StreamData`'yı sıfırladığı için **155.8 MB'lık `Data/resources.assets.resS` kopyalanmaz**; yalnızca metin + font modunda çıktı `Data/resources.assets` (~29.3 MB) + `Data/sharedassets0.assets` (~1.2 MB) + `Data/sharedassets9/10.assets` (~64 KB) = **~31 MB** olur.
- Grafik modunda `lyrics_en` (25.7 MB) ve `sharedassets1..12.assets` değişirse ~60–100 MB, ancak `ui_images` (356 MB) veya `bgimage` (653.8 MB) içinden tek bir doku bile değişirse mod boyutu **~400 MB – 1 GB+** düzeyine çıkar; bu durumda `exefs/subsdk9` (`nn::fs` `.delta` kancası) ile değişen segmentler ayrılarak mod boyutu küçültülebilir.

## 7. Belirti → Neden → Çözüm
- *Teşhis `arac font` "okunabilen font yok" diyor* → Unity IL2CPP `MonoBehaviour` tip ağacı silinmiş → `TMP_FontAsset` ham baytları (`stride=36`) eklentinin `font.py` modülünde okunup yamalanır.
- *UnityPy `Alpha8` `tex.image` siyah/boş dönüyor* → UnityPy `Alpha8` dokusunu `RGBA` döndürür, SDF verisi `A` kanalındadır (`getchannel("A")`), koordinat ekseni ise `tex.image` üzerinde `y0 = g.y` top-down'dur.
- *Oyunda birkaç grafik dışında tüm metinler İngilizce kaldı* → `derived_files()` içinde metin taşıyan `Data/resources.assets` ve `Data/sharedassets9.assets` orijinalden okunup metin yamalı dosyaların üzerine yazılmıştı → Metin içeren `.assets` dosyalarının font ve grafik yaması `game_file_patches()` kancasına taşındı; `derived_files()` yalnızca metin içermeyen dosyaları döndürür.
- *Giriş videosu (`MOV_intro.mp4`) ve `bgimage` / `Ex_ArtGallery` yazılı kartları* → `MOV_intro.mp4` tek akışlı (h264) ve yazıları doğrudan videoya gömülüdür (dil kopyası yok); `Ex_ArtGallery` (`sharedassets8.assets`) ve `bgimage` içindeki 69 bölüm/uyarı/jenerik kartı `resim.py` kapsamına eklenip `grafik_temizleme/orijinal/`e çıkarıldı.
