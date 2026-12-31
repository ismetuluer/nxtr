# American Fugitive — Oyun Haritası

## Kimlik ve Sürümler
- **TitleID:** `010002B00C534000` (ana oyun v0), `010002B00C534800` (güncelleme v589824 / 1.1.1)
- **Motor:** Unity (IL2CPP, tip ağacı silinmiş / stripped)
- **Kaynak dil:** Tek İngilizce izi (`en`, ayrı US/EU ayrımı yok)

## Arşiv ve Dosya Yerleşimi
- 571 dosya (~778 MB): `Data/resources.assets` (23.7 MB), `Data/StreamingAssets/AssetBundles/SD/*` (276 UnityFS paketi + 276 `.manifest`), `Data/Managed/Metadata/global-metadata.dat`, `Data/StreamingAssets/Combined_Logos.mp4`.
- Yerleşik `unity` eklentisi tüm dosyalarda 0 metin döndürdü (neden: aşağıdaki I2 biçim farkı).

## Metinler
- **Ana metin kaynağı:** `Data/resources.assets` içindeki `I2Languages` (`MonoBehaviour`, `path_id = 2889`, ~3.45 MB).
  - **Biçim:** I2 Localization `LanguageSourceAsset`, 5.120 terim (tümü `TermType = 0`, 5.095'i İngilizce dolu, 25'i İngilizce boş; yinelenen anahtar yok).
  - **Yerleşik I2 okuyucusunun neden tanımadığı:**
    1. `TermData` alan sırası `Term, TermType, Description, Languages, Flags, Languages_Touch` (yerleşik okuyucuda `Description` varken `Languages_Touch` önce, `Flags` sonra bekleniyor).
    2. `mLanguages` (12 sütun) içinde dil kodu boş olan iki sütun var: `[0] Description ("", flags=1)` ve `[11] 简体中文 ("", flags=0)`.
  - **Diller:** `[0] Description ("")`, `[1] English (en)`, `[2] French (fr)`, `[3] German (de)`, `[4] Spanish (es)`, `[5] Russian (ru)`, `[6] Japanese (ja)`, `[7] Portuguese (Brazil) (pt-BR)`, `[8] Polish (pl)`, `[9] Korean (ko)`, `[10] Chinese (Simplified) (zh-CN)`, `[11] 简体中文 ("")`.
  - **Kontrol kodları:**
    - TextMeshPro / zengin metin etiketleri: `<b>…</b>`, `<i>…</i>`, `<u>…</u>`, `<color=…>…</color>`, `<#RRGGBB>…</color>`, `<size=…>…</size>`, `<align=…>…</align>`, `<indent=…>`, `<smallcaps>`, `<br>`, `<sprite=…>`.
    - I2 parametreleri ve C# biçim belirteçleri: `{[ITEMS_REMAINING]}`, `{[CONTROLLER_UI_SELECT]}`, `{0}`, `{1}`, `{0:F0}`, `{0:F2}` vb.
- **Kapsanmayan diğer dosyalar:**
  - `*.manifest` (276 dosya): Unity AssetBundle derleme manifestleri (varlık yolları, oyun içi metin değil).
  - `Data/Managed/Resources/*.dat`: .NET / Newtonsoft.Json / System.Runtime.Serialization kaynakları.
  - `Data/StreamingAssets/AssetBundles/SD/game_prefabs` ve `frontend_prefabs`: UI prefab'larında tasarım zamanı örnek yazıları (aynı metinler `I2Languages`'ten yerelleştiriliyor) ve jenerik müzik listesi.

## Fontlar
- `python -m nxceviri.arac font` sonucu **(b)**: `Eksik harfler font yamasıyla eklenebilir: ğ ı İ ş Ğ Ş (uygulamada Kontrol Et > Fontları Tara, sonra font yamasını açın).`
- Latin fontlar `Data/StreamingAssets/AssetBundles/SD/latin` (ve birkaç tanesi `frontend_data`, `game_data`, `resources.assets`) içinde TrueType ve TextMeshPro (statik atlas) olarak duruyor.
- Eklentide `unsupported_letters = ""` bırakılır; harf dönüştürmeye gerek yoktur.

## Resimdeki Yazılar
- **Tek klasör envanteri:** `grafik_temizleme/orijinal/` (alt klasörsüz, düz yapıda) içine **29 yüksek öncelikli arayüz dokusu** (PNG) ve `OKU.md` indeksi çıkarıldı:
  - `store_brand_*.png` (22 adet, 512×256 / 256×256, `fmt=12` DXT5) — mağaza UI logoları (ör. `COUNTY GUNS`).
  - `Newspaper_masthead.png` (512×137, `Redrock Reporter`), `Newspaper_base.png`, `Newspaper_body.png`.
  - `game_logo.png`, `game_logo_alt.png` (1024×512).
  - `ui_gameover_captured.png` (128×128, yalnızca kelepçe simgesi — yazı yok), `ui_gameover_died.png` (128×128, ayakta `DOA` etiketi).
- Doku manifestlerinde ayrıca çevre/dünya tabelaları, yol işaretleri ve ilan panolarına ait ~100+ aday doku (`_Environment/Props/Ad_Hoarding`, `ABoards`, `Roadsigns`, `Shop_Sign_*`) mevcuttur; kullanıcı istemedikçe çıkarılmadı.
- **Not:** PC Türkçe yamasında hiçbir grafik/doku çevrilmemişti (yalnızca `resources_00001.-13` metni ve `HD/latin` font paketi vardı).

## Video ve Program Kodu
- `Data/StreamingAssets/Combined_Logos.mp4`: açılış logoları videosu (çeviri gerektirmiyor).
- `exefs`: özel yama gerekmiyor.

## Mod Çıktısı ve Cihaz Durumu
- Mod çıktısı: `romfs/Data/resources.assets` (+ uygulama font yaması açıldığında yamalanan font bundle'ları).
- **Cihazda / emülatörde denenmedi.**

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| Yerleşik `unity` eklentisi 0 metin çıkarıyor | `I2Languages` nesnesinde `Flags` alanı `Languages_Touch`'tan önce ve `mLanguages` içinde boş kodlu sütunlar (`Description`, `简体中文`) var | `american_fugitive` eklentisi bu `TermData` dizilimini ve boş kodlu sütunları destekler |
