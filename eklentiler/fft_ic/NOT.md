# FINAL FANTASY TACTICS - The Ivalice Chronicles (`fft_ic`)

## Oyun ve sürümler
- **TitleID (Base):** `010038B015560000` (v0)
- **Update:** `010038B015560800` (v524288 / v1.5.1)
- **DLC:** `010038B015561001` (Deluxe Edition Bonuses — yalnızca 0 B `aoc.txt`), `010038B015561002` (Pre-Order Bonuses — yalnızca 0 B `aoc.txt`)
- **Motor / Biçim:** Square Enix Creative Business Unit III (Faith motoru) — `PZDF`, `NXDF`, `FNT `, `TEX ` (NVN block-linear), `UIB `, CRI `.sab`/`.usm`
- **Kaynak dil:** İngilizce (`en`). Dil dosyaları dosya adı son ekiyle ayrılır (`.en.`, `.ja.`, `.fr.`, `.de.`, `.cs.`, `.ct.`, `.ko.`). Tek İngilizce izi vardır (ayrı US/EU yoktur).

## Dosya yerleşimi ve 4+1 katman haritası
1. **Enhanced RomFS metinleri (gevşek dosya, sıkıştırmasız):**
   - `resources/release/master/nxd/text/**/*.en.pzd` — **631** `PZDF` dosyası (**14.208** diyalog/senaryo/savaş satırı)
   - `resources/release/master/nxd/*.en.nxd` — **53** `NXDF` veritabanı/UI tablosu (45 SingleKey + 8 DoubleKey; `ui.en.nxd` içinde Switch/TV/kayıt uyarıları dahil)
   - Toplam `.en.pzd` + `.en.nxd`: **684** dosya, **27.908** metin hücresi.
   - Dil-etiketsiz `.nxd` (193 dosya): yalnızca `uicreditrow.nxd` ve `uiopcredit.nxd` jenerik/özel ad içerir (çevrilmez), `uifonttype.nxd` font yollarını tutar, `debugsceneselectcategory.nxd` hata ayıklama tablosudur.
   - `.uib` (252 dosya): gömülü İngilizce metin yok.
   - **Classic sürümü (ayrı oyun modu, PC yamasında yok):** `resources/release/master/fftpack/text/*.en.mes` + `text_sys/*.en.mes` (447 dosya, PS1 özel harf kodlaması), `text_sys/*.en.lzw` (8 dosya) ve `resources/release/master/system/ffto/fftpack.en.bin` (203.3 MB).
2. **ExeFS `main` (10.1 MB açılmış NSO):**
   - Kullanıcıya görünen İngilizce sistem/ayar/onay/uyarı dizgisi **0** adet. Tüm Nintendo Switch / TV / kayıt uyarıları `resources/release/master/nxd/ui.en.nxd` içindedir.
3. **Grafikler (`.tex` / `.tim`):**
   - Enhanced UI: `resources_nx/release/master/ui/ffto/**/*.en.tex` — **148** İngilizce doku (`TEX ` başlığı + 0x48 bayt header, BC7_UNORM / Tegra block-linear swizzle).
   - Classic UI: `resources/release/master/fftpack/tex/**/*.en.tex`/`.en.tim` — **216** doku.
   - PC yamasında çevrilmiş doku yok (yalnızca `data/enhanced/0004.en.pac` metin paketi var).
   - Tek düz PNG çıkarım klasörü: `<oyun klasörü>/grafik_temizleme/orijinal/` (Türkçe düzenlenmiş resimler `<oyun klasörü>/grafik_temizleme/turkce/` içine konur).
4. **Fontlar (`FNT ` + `TEX `):**
   - `uifonttype.nxd` ile tanımlı 5 ana Latin font (+ 1 ek `bunyanpro-regular.fnt`) ve 9 CJK font.
   - 5 ana Latin font (`FFTO_BunyanPro-Regular`, `Jupiter Pro Bold`, `FFTO_Zilvertype Pro Bold`, `Jura-SemiBold_FFTO_Custom`, `FFTO_BouwsmaText-Master`): **18 Türkçe harfin tamamı (`ç Ç ğ Ğ ı İ ö Ö ş Ş ü Ü â î û Â Î Û`) yerleşik ve özgün SDF glifler olarak mevcut!** Yerel piksel önizlemesiyle doğrulandı. Font yaması gerekmez (`unsupported_letters = ""`).
5. **Videolar (`.usm`):**
   - `resources/release/master/movie/half/enhanced/` altında 16 `.usm`; yalnızca `09_en.usm` ve `21_en.usm` dil ayrımlı (`_ja` kopyalarıyla).

## PC yamasından çeviri aktarımı (`.nxproj`)
- PC `data/enhanced/0004.en.pac`: `PACK` konteyneri, 684 üye (= 631 `.pzd` + 53 `.nxd`), 8 bayt XOR'lu ad tablosu (`e6 12 d6 54 9a 8f 4c 53`) ve 2 ayrı DirectStorage GDeflate (`04 FB`, 32-lane 2-cycle state machine + DEFLATE64 sym 285 = base 3, 16 extra) akışı (4.191.916 B + 88.645 B = 4.280.561 B).
- **2. blok sınırı tuzağı:** Giriş tablosunda `uistatuseffect.nxd` (679. üye) ile birlikte `off` değeri `0x000000`'a sıfırlanır; ofset düştüğünde ikinci GDeflate akışına geçilir.
- **Aktarım sonucu (`fft_ic_tr.nxproj`):**
  - Eşleşen dosya: **684 / 684** (0 PC okuma hatası)
  - Toplam Switch satırı: **27.908**
  - Kayıpsız aktarılan (`approved`): **25.264** (25.035 ilk aktarım + 2 reddedilen kontrol kodu düzeltmesi + 227 `jobcommand.en.nxd` `col+24`)
  - Kontrol kodu uyuşmazlığından reddedilen kalan: **0** (`collection.en.nxd:41:2` ve `profit.en.nxd:64:3` kontrol kodları korunarak düzeltildi)
  - Kalan çevrilmemiş (`untranslated`): **2.644** (tamamı PC yamasında da aynı/İngilizce bırakılan satırlar: 1.607 tek kelime/özel ad, 355 2 kelimelik özel ad, 284 sayı/sembol, 326 `<ennoun(...)>` şablon etiketi, 2 BGM adı, 70 diğer kısa/özel ad/geliştirici notu)
  - `PLUGIN.inject` doğrulama hatası: **0**

## Mod boyutu ve delta gereksinimi
- Switch'te tüm Enhanced metin dosyaları (631 `.en.pzd` + 53 `.en.nxd`) **gevşek RomFS dosyası** olarak durur (toplam ~4.2 MB).
- Büyük arşiv yeniden paketlenmediği için **Skyline / `exefs/subsdk9` delta küçültmesi gerekmez**; üretilen LayeredFS modu yalnızca birkaç MB olacaktır.

## Biçim notları
- `PZDF`: `0x00` sihirli sayı `PZDF`, `0x04` sürüm (`2`), `0x20` tablo ofseti (`0x30`), `0x24` kayıt sayısı. Her kayıt 32 bayt (`id`, `text_rel_off`, ...); metin UTF-8 NUL sonlandırmalı, `entry_off + text_rel_off` konumunda.
- `NXDF`: `0x00` sihirli sayı `NXDF`, `0x04` sürüm (`1`), `0x08..0x0b` indeks kipi (`(1,2,*,0)` SingleKey, `(2,4,*,0)` DoubleKey), `0x20` tablo ofseti (`0x30`), `0x24` kayıt sayısı. Satırlardaki metin alanları kendi alan konumlarına göreli `i32` ofsetle UTF-8 NUL sonlandırmalı dizge havuzuna işaret eder.

## Cihaz / emülatör durumu
- Henüz cihazda / emülatörde denenmedi.

## Belirti → neden → çözüm
- `GDeflate` `sym == 285` hatası (`bad backref`) → GDeflate DEFLATE64 uzunluk tablosu kullanır (`LEN_BASE[28]=3, LEN_EXTRA[28]=16`) → düzeltildi, 66/66 tile kayıpsız açıldı.
- Son 4 `.nxd` dosyasında bozuk başlık → `PACK` giriş ofseti 2. GDeflate akışına geçince `0x000000`'a sıfırlanır → `off < prev_off` kontrolüyle 2. bloğa geçildi, 684/684 dosya okundu.
