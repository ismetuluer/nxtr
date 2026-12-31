# FINAL FANTASY RESONANCE (FFRS) — Oyun Haritası

## Oyun ve Sürüm Bilgisi
- **Başlık:** FINAL FANTASY RESONANCE
- **Motor:** Unreal Engine 5 (Switch, IoStore v8 + PAK v11, şifresiz, Oodle Kraken `0x06` sıkıştırmalı)
- **Ana TitleID:** `0100606026F12000` (Base v0, Güncelleme v1.0.2 = `v131072` / `0100606026F12800`)
- **DLC TitleID'leri:** `0100606026F13001`, `0100606026F13002`, `0100606026F13003` (her biri yalnızca 322 B kilit açıcı `VENOM` içerir; DLC metinleri ana oyunun `Game.locres` dosyasındadır)
- **Kaynak dil:** Tek İngilizce izi (`en`). `Game.locmeta` dilleri: `de, en, es, fr, is, ja, ko, zh-Hans, zh-Hant` (yerel dil `ja`).
- **Cihazda / emülatörde deneme:** Cihazda denenmedi.

## Arşiv Yerleşimi ve Boyut Küçültme
- `FFRS/Content/Paks/FFRS-Switch.pak` (2.8 GB, PAK v11, `mount_point = '../../../'`, şifresiz, 2.363 üye: 703 Oodle Kraken + 1.660 sıkıştırmasız; `.sig` imza dosyası yok).
- `FFRS/Content/Paks/FFRS-Switch.utoc` (11.8 MB) + `FFRS-Switch.ucas` (5.6 GB): IoStore v8 (58.062 dosya, Oodle Kraken, şifresiz).
- `FFRS/Content/Paks/global.utoc` (818 B) + `global.ucas` (3.2 MB).
- **Boyut küçültme:** Unreal Engine'in yerel yama arşivi (`_P.pak`) mekanizması kullanılır. Değişen `.locres` ve yamalanmış `.ufont` dosyaları sıkıştırmasız küçük bir `FFRS/Content/Paks/FFRS-Switch_NXCeviri_P.pak` (~4–6 MB) arşivine yazılır; 2.8 GB `.pak` ve 5.6 GB `.ucas` kopyalanmaz. Skyline / `subsdk9` kancası gerekmez.

## Metinler (Katman 1)
Tüm oyun metinleri `FFRS/Content/Paks/FFRS-Switch.pak` içinde Oodle Kraken sıkıştırmalı `.locres` dosyalarındadır:
- `FFRS/Content/Localization/Game/en/Game.locres` (3.11 MB, 26.730 satır): Ana hikâye, diyaloglar, menüler, eşyalar, yetenekler, öğreticiler, sistem/kayıt/ayar/uyarı mesajları ve DLC metinleri (304+ DLC satırı, 741+ sistem/ayar/menü satırı). **Eklenti yalnızca `/Localization/Game/` yolunu kapsar.**
- Kapsam dışı bırakılanlar (oyun dışı motor/debug dizgileri):
  - `FFRS/Content/Localization/DebugMenu/en/DebugMenu.locres` (63 KB, 742 satır — geliştirici menüsü)
  - `Engine/Content/Localization/Engine/en/Engine.locres` (4.44 MB, 54.314 satır — UE5 motor/editör dizgileri)
  - `Engine/Plugins/Online/…/en/*.locres` (44 satır — UE5 çevrimiçi eklenti dizgileri)
- **Kontrol kodları:** `{Değişken}`, `{Effect1Turn}|plural(...)`, UMG zengin metin `<text>`…`</>`, `<IA>`…`</>`. `%…%` belirteci yok.

## ExeFS `main` (Katman 2)
- Base `main` build ID: `7966353132D22528F242BAE2FCE02339`
- Update v1.0.2 `main` build ID: `54DAC9BA1D9EF3A66F2C2931BCC5463D`
- 125.6 MB açılmış UE5 yürütülebilir dosyası. Taranan ASCII/UTF-16LE dizgileri UE5 motor CVar/log/editor/CRI SDK mesajlarıdır; oyuncu yüzlü sistem, onay, kayıt ve ayar mesajları UE5 `LOCTEXT` üzerinden `Game.locres` ve `Engine.locres` dosyalarından okunur. ExeFS IPS yaması gerekmez.

## Fontlar (Katman 4)
- `Engine/Content/SlateDebug/Fonts/LastResort.ttf`: yalnızca hata ayıklama yedek fontu (`arac font` bunu görür).
- `Engine/Content/EngineFonts/Faces/Roboto*.ufont` (6 font): Türkçe harflerin tümü (`çğıİöşüÇĞÖŞÜâîû`) mevcut.
- **Oyun Latin fontları (`FFRS/Content/UI/Font/FontFace/SE/*.ufont`, 10 dosya, PAK içinde Oodle Kraken):**
  - Zarf biçimi: `<I` (4 bayt TTF boyutu) + ham TrueType (`00 01 00 00`, `glyf` tablosu) + `\x00\x00\x00\x00` (4 bayt).
  - `SE-ALPSB`, `SE-ALPSCB`, `SE-ALPSI`, `SE-ALPSN`, `SE-GARRITHR`, `SE-VOGEB___`, `SE-VOGEI___`, `SE-VOGEN` (8 font): `ğ ı İ ş Ğ Ş` eksik (`ç ö ü Ç Ö Ü â î û` var).
  - `SE-MLSDS`, `SE-MLSDT` (2 font): `ğ İ ş Ğ Ş` eksik (`ı ç ö ü Ç Ö Ü â î û` var).
  - **Çözüm:** `eklentiler/ffrs/font.py` 10 fontun tamamına eksik harfleri kendi çiziminden (bileşik/türetilmiş TrueType glifleriyle) ekler, `TTFont` ile yeniden açıp doğrular ve `FFRS-Switch_NXCeviri_P.pak` içine yerleştirir. `unsupported_letters = ""`.

## Görseller (Katman 3)
`FFRS-Switch.utoc` + `FFRS-Switch.ucas` (IoStore v8, Oodle Kraken) içinde:
- **`FFRS/Content/L10N/en/UI/Textures/` (52 adet yerelleştirilmiş İngilizce doku):**
  - `Menu/T_Btl_Logo_Break` (`512×128`, `PF_B8G8R8A8`)
  - `Menu/T_Btl_Logo_FullBreak` (`1024×128`, `PF_B8G8R8A8`)
  - `Skill_2Dtex/T_404031_message_01` (`134×24`, `PF_B8G8R8A8`)
  - `Tutorial/T_Tutorial_*` (49 adet, `1180×336`, `PF_BC7` linear inline mip)
- **Numaralı seri kontrolü:** `UI/Textures/Tutorial/T_Tutorial_01`..`T_Tutorial_43` toplam 63 görsel, 1–43 arası boşluk/atlama yok (49'u `L10N/en` içinde yazılı, 14'ü dil bağımsız ekran görüntüsü). `UI/Textures/Title/T_Splash001`..`T_Splash005` 5 görsel, boşluk yok.
- `eklentiler/ffrs/grafik.py` bu 52 yerelleştirilmiş görseli tek düz `grafik_temizleme/orijinal/` klasörüne PNG olarak çıkarır.

## Videolar (Katman 5)
- `FFRS/Content/Streams/Movies/Event/.../*.usm` (154 dosya, 2.17 GB, CRI Sofdec2 VP9, PAK içinde Oodle Kraken).
- `FFRS/Content/L10N/en/Movies/Skill/MV_Skill408130_vp9.uasset`: 1 adet yerelleştirilmiş yetenek videosu referansı.

## Belirti → Neden → Çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| Yerleşik `unreal` `.pak` okuyucusu `.locres` okuyamıyor | `FFRS-Switch.pak` Oodle Kraken (`0x06`) sıkıştırmalı | Eklenti içindeki saf Python `oodle.py` + `pak_oodle.py` (`archive_formats()`) Oodle Kraken'i açar ve sıkıştırmasız `_NXCeviri_P.pak` üretir |
| `arac font` yalnızca `LastResort.ttf` görüyor ve "okunabilen font bulunamadı" diyor | Oyun fontları `FFRS-Switch.pak` içinde Oodle sıkıştırmalı `.ufont` (4B boyut + TTF + 4B sıfır) zarfında | `font.py` 10 `SE-*.ufont` dosyasını açıp `ğ Ğ ı İ ş Ş` gliflerini ekler ve `_NXCeviri_P.pak`'a koyar |
| Oyunda `.ufont` veya `.locres` yama pak'ı büyüklüğü | 2.8 GB `FFRS-Switch.pak` tamamını kopyalamak gereksiz | Unreal `_P.pak` önceliğiyle yalnızca değişen üyeler ~4–6 MB'lık `FFRS-Switch_NXCeviri_P.pak` olarak yazılır |
