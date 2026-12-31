# FINAL FANTASY IX — Oyun Haritası (`NOT.md`)

## Kimlik ve Motor
- **Oyun:** FINAL FANTASY IX (USA)
- **TitleID:** `01007EF00B094000` (Base v0), `01007EF00B094800` (Update v131072)
- **Motor:** Unity 2018.1.2f1 (IL2CPP — `Data/Managed/Metadata/global-metadata.dat` v24)
- **Kaynak dil:** İngilizce (`US` = `embeddedasset/text/us/` ve `Localization.txt` `English(US)` sütunu). Oyunda ayrıca `UK` (`embeddedasset/text/uk/`, 649 dosya, 153'ü US'den farklı yazımlı) ve `Localization.txt` `English(UK)` sütunu bulunur; dışa aktarmada Switch konsol dili UK seçili olsa bile Türkçe görünmesi için `us` çevirisi `uk` karşılığına da yansıtılır.

## 1. Metinler Nerede? (RomFS)
Tüm oyun metinleri **`Data/resources.assets`** (195.8 MB, 5.329 `TextAsset`) içinde durur; yol eşleştirmesi `Data/globalgamemanagers` içindeki `ResourceManager` (`m_Container`) üzerinden yapılır:

| Kategori / Yol | Dosya | Satır | Biçim | Kapsam |
|---|---:|---:|---|---|
| `embeddedasset/text/us/ability/*.mes` | 4 | 511 | `[ENDN]` ayraçlı FF9 metin | Kapsanır |
| `embeddedasset/text/us/battle/*.mes` | 562 | 9.993 | `[ENDN]` ayraçlı FF9 metin | Kapsanır (`battle/file.list` hariç — dosya listesi) |
| `embeddedasset/text/us/command/*.mes` | 2 | 96 | `[ENDN]` ayraçlı FF9 metin | Kapsanır |
| `embeddedasset/text/us/etc/*.mes` | 8 | 401 | `[ENDN]` ayraçlı FF9 metin | Kapsanır |
| `embeddedasset/text/us/field/*.mes` | 65 | 19.598 | `[ENDN]` ayraçlı FF9 metin | Kapsanır |
| `embeddedasset/text/us/item/*.mes` | 3 | 768 | `[ENDN]` ayraçlı FF9 metin | Kapsanır |
| `embeddedasset/text/us/keyitem/*.mes` | 3 | 766 | `[ENDN]` ayraçlı FF9 metin | Kapsanır |
| `embeddedasset/text/us/location/loc_name.mes` | 1 | 818 | `ID:[STRT=...]Ad[ENDN]\r\n` | Kapsanır |
| `embeddedasset/text/us/title/warning` | 1 | 1 | Düz UTF-8 uyarı metni | Kapsanır |
| `embeddedasset/manifest/text/localization.txt` | 1 | 460 | 7 dilli CSV (menü, ayar, Booster, kayıt, kontrolcü) | Kapsanır (yalnızca metin satırları; doku/ikon adları atlanır) |
| `embeddedasset/text/{uk,jp,es,fr,gr,it}/*` | 3.899 | — | Diğer diller / UK kopyası | UK'ye US çevirisi yansıtılır; diğer diller atlanır |
| `embeddedasset/manifest/text/license_*.txt` | 8 | — | Platform lisans metinleri | Kapsanmaz (hukuki metin) |
| `embeddedasset/manifest/text/staffcredits_*.txt` | 8 | — | Jenerik isimleri | Kapsanmaz |
| `Data/StreamingAssets/s1data7.bin` (`*.eb`) | 10.571 | 0 | Olay betikleri (metin içermez, `.mes` indeksler) | Kapsanmaz |

- **Kontrol kodları:** `[STRT=...]`, `[ENDN]`, `[WAIT=...]`, `[SPED=...]`, `[WDTH=...]`, `[TBLE=...]`, `[ZDNE]`, `[DGGR]`, `[VIVI]`, `[STNR]`, `[FRYA]`, `[QUIN]`, `[EIKO]`, `[AMRT]`, `[A85038]`, `[383838]`, `[HSHD]`, `[IMME]`, `[TIME=...]`, `[TAIL=...]`, `[ICON=...]`, `[DBTN=...]`, `[CBTN=...]`, `[YADD=...]`, `[YSUB=...]`, `[FEED=...]`, `[XTAB=...]`, `[LOADMES=...]`, `{0}`, `{1}` vb.
- Tüm köşeli parantezli `[...]` FF9 etiketleri ve `{0}` yer tutucuları `⟦n⟧` olarak korunur.

## 2. Program Kodu (`exefs/main`) ve IL2CPP (`global-metadata.dat`)
- `exefs/main` (42.8 MB, IL2CPP): Doğrudan kullanıcıya görünen Switch sistem/Joy-Con/TV/kayıt dizgisi **0** (yalnızca C++/Unity/IL2CPP hata ve debug dizgileri).
- `Data/Managed/Metadata/global-metadata.dat` (5.5 MB, IL2CPP v24, 18.877 string literal): Oyun içi kullanıcı arayüzü metinlerinin tamamı `Localization.txt`'tedir; `global-metadata.dat` içinde yalnızca karakter varsayılan adları (`Zidane`, `Vivi`, `Dagger`, `Steiner`, `Freya`, `Quina`, `Eiko`, `Amarant`) ve birkaç iç debug/biçim şablonu vardır.

## 3. Fontlar
- **Ana oyun fontu:** `Data/resources.assets` → `embeddedasset/fa/s_fa.mpc` (pid=6483, 3.65 MB).
  - **Biçim / gizleme:** İlk 1024 bayt ile son 1024 bayt yer değiştirmiş (`raw[-1024:] + raw[1024:-1024] + raw[:1024]`) standart UnityFS AssetBundle (`s0.bin`, Unity 2018.1.2f1).
  - İçindeki `Font` objesi: **`TBUDGoStd-Bold`** (TrueType `glyf`/`loca`, 3.64 MB).
  - **Türkçe harf durumu:** 18 harften 13'ü yerleşik (`ç Ç ı ö Ö ü Ü â Â î Î û Û`), **5'i eksik** (`ğ Ğ İ ş Ş`).
  - **Çözüm:** `font.py` içinde `TBUDGoStd-Bold`'un kendi gliflerinden (`g`, `G`, `I`, `s`, `S` + yerleşik `comb_breve` U+0306, `cedilla` U+00B8 ve `i` noktası) composite TrueType glifleriyle 5 eksik harf eklenir ve 1024 bayt swap ile `s_fa.mpc`'ye geri yazılır.
- `embeddedasset/fa/p_fa.mpc` (pid=7425, 1.84 MB): Eski PC/Unity 5 `UnityWeb` kopyası (Switch kullanmaz).
- `embeddedasset/quadmist/spritetableasset/font/*`: 6 adet Tetra Master sayı/skor `SpriteFont` (yalnızca rakam).
- `Data/Resources/unity default resources`: Yedek `Arial` (oyun kullanmaz).

## 4. Resimdeki Yazılar (Grafikler)
Tüm ana arayüz ve başlık dokuları `Data/resources.assets` (+ `.resS`) içindedir:
- `embeddedasset/ui/sprites/us/`: **24 doku** (16 `title_image_00..07_text0/1` + 8 `title_world_*_us`); `uk/` altında 16 `title_image_00..07_text0/1`.
- `embeddedasset/ui/sprites/` ortak: `gameover`, `splash_title`, `embeddedasset/ui/materials/title_logo`.
- `embeddedasset/ui/atlas/`: **12 yazılı atlas** (`Title Atlas`, `General Atlas`, `General Atlas2`, `CheetText`, `Tutorial WW Atlas`, `TutorialUI Atlas`, `Ending Text US JP GR Atlas`, `Movie Gallery Atlas`, `Screen Button Atlas`, `Icon Atlas`, `Android Atlas`, `Chocograph Atlas`).
- `embeddedasset/quadmist/atlas/`: `quadmist_text_us` (+ `quadmist_text_uk`).
- `embeddedasset/endgame/`: `card_text_us`, `EndGame Atlas`.
- `s1data11..19.bin` (`mapLocalizeAreaTitle.txt`): 40 haritada bölge giriş başlığı karoları (`atlas` içinde).

## 5. Mod Boyutu ve Delta Küçültme
- `Data/resources.assets` = 195.8 MB, `Data/resources.assets.resS` = 373.4 MB.
- Yalnızca metin + font yamalandığında `.resS` hiç değişmez; sadece `Data/resources.assets` (~196 MB) değişir.
- `AADL` v1 + `exefs/subsdk9` delta kancası ile `Data/resources.assets` boyutu ~196 MB'dan ~5–15 MB'a düşürülebilir.

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| `arac font` "okunabilen font yok" diyor | `TBUDGoStd-Bold` fontu `s_fa.mpc` içinde ilk/son 1024 bayt swap edilmiş UnityFS AssetBundle olarak saklı | `font.py` swap'ı açar, `TBUDGoStd-Bold` TTF'sine `ğ Ğ İ ş Ş` ekler, tekrar swap'layıp `s_fa.mpc`'ye yazar |
| `UnityPy.load(s_fa[-1024:] + s_fa[:-1024])` çöküyor | Saf rotasyon değil, ilk 1024 bayt ↔ son 1024 bayt takası (`swap`) var | `raw[-1024:] + raw[1024:-1024] + raw[:1024]` |
| PC (Memoria Mod) `.mes` satırları Switch satırlarıyla kayıyor | Memoria Mod ortak satırları `[LOADMES=...]` ile dışa taşıyıp dosya başından siler (ör. `field/485.mes`'te +100 satır kayma) | `[LOADMES=...]` genişletilip kontrol kodu imzalarıyla otomatik `+shift` ofseti bulunur (`pc_yama_aktar.py`) |
| PC `loc_name.mes` satırlarında `[STRT=22,1]` ve `[ENDN]` yok | Memoria Mod sade `100:Ad\n` biçimi kullanır | Switch'in özgün `⟦1⟧` (`[STRT=22,1]`) öneki ve `[ENDN]` sonu korunarak aktarılır |
| PC yamasındaki 30 yazılı dokunun 19'u Switch'ten 2 kat büyük | PC yaması Moguri/HD (2x) boyutlu PNG kullanır | Switch'in kendi boyutuna `LANCZOS` ile indirilip `grafik_temizleme/turkce/` altına kaydedilir |

## Cihaz Durumu
- Henüz cihazda/emülatörde denenmedi.
