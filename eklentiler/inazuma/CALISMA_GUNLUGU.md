# inazuma — Çalışma Günlüğü

## Şimdiki durum
Final **`Mod_v7.3.0_Mini`** oluşturuldu (**58 dosya, 1.112,91 MB / 1,09 GB**, `cpk_list` uyuşmazlığı **0**):
- Güncel `.nxproj` metinleri (**95.834** satır, **3.511** değişen dosya, 0 hata)
- 4 taşan grafik (`soccer08_03__02` `GERİLİM`, `soccer10_28__03` `Yorgunluk`, `vsroute00_03__01` `INAZUMA TARİH KASABASI`, `soccer00_14__01` `ÇATIŞMA BÖLGESİ`) + `soccer00_14__00` / `soccer00_15` düzeltildi
- `yeni/` klasöründeki 2 görsel (`vsroute03_01__04` `TARİHÇE HATASI`, `vsroute03_02__07` `TARİHÇE BAŞARILI!`) eklendi
- `KAZANDIN` / `MAĞLUBİYET` / `BERABERLİK` + `6030...cpk` animasyonları ve **14.292** dil + dil-siz kök kopya ortak bağlandı.
- Not: `vsroute01_02.g4tx` ve `vsroute01_02b.g4tx` (`0x25` sıkıştırılmamış RGBA biçimi) desteklenmediği için olduğu gibi bırakıldı. **Bu son çıktı henüz cihazda denenmedi.**

## Sıradaki adım
Kullanıcı [Mod_v7.3.0_Mini](file:///D:/Nintendo/INAZUMA%20ELEVEN%20Victory%20Road/Mod_v7.3.0_Mini) modunu Switch'te deneyip son kontrolleri yapacak.

## Yapılanlar
- `<oyun klasörü>` (Base v0 + Update v7.3.0 / `v1376256` + 2 DLC) üzerinde `teshis` ve `font` çalıştırıldı.
- `data/cpk_list.cfg.bin` (257.472 kayıt), `data/packs/ef8937b0b455c4978123aab7acccdf13.cpk` (44.243 üye, 4.068 EN T2B dosya, 95.838 satır) ve `data/packs/2a01eefecbc3c3d4a83b46c847e941c9.cpk` (`font_ja` tüm Türkçe harfleri yerleşik içeriyor) çözümlendi.
- `eklentiler/inazuma/` altında `t2b.py`, `cpk_list.py`, `arsiv.py`, `plugin.py`, `yama_aktar.py`, `resim.py` ve `tests/` (15 sentetik birim testi) yazıldı; `nxceviri/` altına tek dosya yazılmadı.
- Kullanıcının `.nxproj` projesine v2.0.0 Türkçe yamadan 50.943 çeviri aktarıldı (`yama_aktar.py`, 11 sn).
- `resim.py` (`G4TX` + `NXTCH000` Tegra X1 Block-Linear BC7 `0x4D` / BC3 `0x44` çözme, 4×4 blok korumalı geri yazma, `GraphicsSupport` + `derived_files`) eklendi ve 1.909 EN `.g4tx` dosyasından **3.033 PNG** `<oyun klasörü>/grafik_temizleme/orijinal/` altına çıkarıldı (209,1 sn).
- Doğrulamalar:
  - `python -m pytest -q eklentiler/inazuma/tests`: 12 passed (0.35s).
  - `python -m pytest -q tests/test_plugin_archives.py tests/test_plugin_imports.py`: 45 passed.
  - `python -m ruff check eklentiler/inazuma && python -m ruff format --check eklentiler/inazuma`: temiz.
  - `python -m mypy --explicit-package-bases --namespace-packages eklentiler/inazuma/{t2b,cpk_list,arsiv,plugin,yama_aktar}.py`: 0 hata.
  - `.venv\Scripts\python.exe -m nxceviri.arac eklentiler`: `[TAMAM] inazuma 0.1.0`, içe aktarma bulgusu yok.
  - `.venv\Scripts\python.exe -m nxceviri.arac dogrula inazuma <v7.3.0 NSP'ler>`: **4.068 dosya sınandı, 4.068 geçti, 0 kaldı**.
  - `.venv\Scripts\python.exe -m nxceviri.arac font <v7.3.0 NSP'ler>`: `inazuma` eklentisinin `font_support` bilgisi doğrulandı.
  - Uçtan uca geçici dışa aktarma (`scan_sources` → `extract_texts` → `yama_aktar.apply_to_project` → `export_mod`): 95.838 satır çıkarıldı, v2.0.0'dan 50.943 çeviri aktarıldı (586 sıra uyarılı serbest/çift kod), 37.328 kaynakla aynı, 939 kontrol kodu uyuşmazlığı, 6.628 yeni v7.3.0 satırı; `export_mod` 50.943 satırı 0 hata ve 0 uyarıyla yazdı (`data/cpk_list.cfg.bin` + `data/packs/ef8937b0b455c4978123aab7acccdf13.cpk`, 44.243/44.243 CPK üyesinde 0 boyut uyuşmazlığı). Geçici klasör temizlendi.

## Engeller ve çözümleri
- Yerleşik `CpkFile.rebuild` yinelenen `(offset, size)` bloklarını açtığı için CPK'yı 2,25 MB büyütüyor → `arsiv.py::rebuild_cpk_preserving_dedup` ile değişmeyen ortak bloklar ve `ITOC`/`ETOC` korundu.
- `ev04_02200.cfg.bin` gibi 20 olay dosyasında `(crc, sub)` çakışıyor → 4. parametre (`vals[3]`) anahtara eklenince 0 çakışma.
- `<PASSIVE_COLOR>+<VALUE>%[C]` satırlarında `<PASSIVE_COLOR>` renk açılışı → `paired_code` ile `("color", "open")` olarak eşlendi.
- v2.0.0 yama çevirilerinde yeri değişen serbest/çift kodlar → `yama_aktar.py::_remap_codes` ham kod baytlarını hedef v7.3.0 yer tutucu numaralarına birebir eşler.

## Denenip işe yaramayanlar
- Yerleşik `CpkFile.rebuild({})`: 4.413 paylaşılan yinelenen ofseti ayırdığı için bayt eşitliğini bozdu; yerine `rebuild_cpk_preserving_dedup` yazıldı.

## Eklenti dışındaki betikler ve dosyalar
- Yok — tüm kod `eklentiler/inazuma/` içindedir.

## Cihaz / emülatör sonuçları
- İlk 46 dosyalık (1,03 GB) test modu Switch'te çalıştı; Türkçe fontlar (`font_ja`) eksiksiz göründü.
- Başlık ekranındaki `title00_04.png` (`OYUNU BAŞLAT`, y=75..122 → y=109..153 ve x=1362..1755) düzeltildi; maç HUD'daki İngilizce öğelerin (`TENSION`, `1ST`, `Move Up!`, `Power Dash`, `Dash`, `Step`, `Lob Pass`, `Kick`, `Evade`, `Pass`) çevrilmemiş `menu/00_soccer/soccer08/` ve `soccer00/soccer00_01/` dokularında olduğu tespit edildi.
- `CpkMode=1` `tr_grafik.cpk` ile giriş ekranındaki `title00_04.g4tx` (beyaz şerit + `OYUNU BAŞLAT`) hiç çizilmedi (`2026121711412900.jpg`). `arsiv.py::build_simple_cpk` oyunun yerel `CpkMode=2` (`TOC ` + `ITOC` + `ETOC`, `Align=16`) yapısına yükseltildi.
- `D:\YandexDisk\Nintendo\grafik_temizleme\turkce\menu\00_soccer` içindeki 8 yeni `.../ok/*.png` dosyası (toplam 83) eşitlendi; `resim.py` tüm `.../ok/` klasörlerini öncelikli okuyup `_` ile başlayan çalışma klasörlerini atlayacak şekilde güncellendi.
- `tr_grafik.cpk` yönlendirmesi `CpkMode=2` ile de Switch'te yüklenmedi (kullanıcı cihazda doğruladı). `resim.py` orijinal MD5 CPK yeniden kurulumuna döndürüldü; `cpk_list.cfg.bin` orijinal bayt uzunluğu (13.020.048 B) korunarak yalnızca değişen metin boyutları yerinde güncellendi.
- Önceki 54 dosyalık (3,63 GB) orijinal MD5 modu Switch'te çalıştı (kullanıcı doğruladı).
- `ok_tr/` (73) + `ok_tr/EK/` (7, mevcut `ok/` kopyaları dahil) `turkce/` içine aktarıldı; tüm çevrilen grafikler için 121 kıyas sayfası + `indeks.txt` üretildi.
- Güncel mod üretildi: **57 dosya, 4,06 GB (4.159,62 MB)** (1.552 G4TX, 55 orijinal MD5 grafik CPK + metin CPK + `cpk_list.cfg.bin`, 95.834 satır, 0 hata); **cihazda denenmedi**.
- `layla.py` (`CRILAYLA` LZ77 sıkıştırıcı) eklendi; `Mod_v7.3.0_Kucuk` üretildi: **1.552 / 1.552** değişen G4TX sıkıştırılıp `decompress_layla` ile bit düzeyinde doğrulandı (**4.159,62 MB → 3.575,12 MB, -584,49 MB / %14,2 tasarruf**); **cihazda denenmedi**.
- `Mod_v7.3.0_Mini` güncellendi: `win_loss_variants` (`soccer08_30__00`, `soccer08_31`), `sonuc_sablonlari/tr` (**KAZANDIN** IT, **MAĞLUBİYET** DE, **BERABERLİK** DE) + `6030fdf20fb3de22b88fd22ed3ed556f.cpk` animasyon/layout dosyaları, güncel `.nxproj` (**95.834** satır) ve **14.292** dil + dil-siz kök kopya ortak bağlandı (**1.113,14 MB / 1,09 GB**, 58 dosya, `cpk_list` uyuşmazlığı **0**); **cihazda denenmedi**.
