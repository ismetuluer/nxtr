# Çalışma Günlüğü — FINAL FANTASY IX (`ff9`)

## Şimdiki durum
- **Tam PC Türkçe yaması aktarımı + kalan 215/215 satırın tamamlanması + 12 eksik Switch görselinin gruplandırılması TAMAMLANDI.**
- Temiz `<oyun klasörü>/Final_Fantasy_IX_Switch.nxproj` (32.767 Switch satırı): **28.996 onaylı/kayıpsız aktarıldı (`approved`), 3.771 kaynakla birebir aynı (özel ad/sayı/ortak ifade), 0 kod uyuşmazlığı, 0 eşleşmeyen, 0 hatalı**.
- **30/30** benzersiz PC Türkçe doku `<oyun klasörü>/grafik_temizleme/turkce/` klasörüne kaydedildi.
- Kalan **12 Switch görseli** görsel olarak incelenip `<oyun klasörü>/grafik_temizleme/pc_olmayan/` altında 3 gruba ayrıldı (`A_cevrilecek`: 5, `B_ikon_ve_mobil`: 5, `C_logo`: 2).

## Sıradaki adım
1. İsteğe bağlı: reddedilen **209 satırı** (`keyitem/imp_skin.mes`: 41, `field/22.mes`: 10, `field/694.mes`: 6, `localization.txt`: 5 vb.) ve kalan **12 yazılı görseli** gözden geçirip tamamlamak.
2. NXTR uygulamasından `Final_Fantasy_IX_Switch.nxproj` dosyasını açıp Dışa Aktar ile modu üretmek ve Switch/emülatörde denemek (`cihazda denenmedi`).

## Yapılanlar
- `teshis` ve `font` taramaları + 4 katmanlı bağımsız tarama tamamlandı.
- `eklentiler/ff9/` modülleri yazıldı: `mes.py`, `font.py`, `resim.py`, `delta.py`, `plugin.py`, `tests/test_ff9.py` (`nxceviri/` altına dokunulmadı).
- `pytest` (9/9), `ruff check` (temiz), `arac eklentiler` (`[TAMAM] ff9`, 0 içe aktarma bulgusu), `arac dogrula ff9` (**2/2 GEÇTİ**, `Data/resources.assets`: **32.767 girdi**).
- `s_fa.mpc` (`TBUDGoStd-Bold`) yamalandı (`+ğ Ğ İ ş Ş`), 18/18 Türkçe+şapkalı harf yeniden okunarak doğrulandı, `<oyun klasörü>/font_onizleme.png` üretildi.
- `innounp` ile çıkarılan `pc yama/{app}/TR` (682 `.mes`: 648 ortak + 34 `[LOADMES]`, `LocalizationPatch.txt`, 30 benzersiz Türkçe PNG) tarandı ve aktarıldı:
  - UTF-8 BOM temizleme, `[LOADMES=...]` özyinelemeli genişletme, `field/485.mes` (`+100` satır başlık), `field/71m.mes` (`field/71.mes` ile kontrol kodu doğrulamalı eşleşme) ve `location/loc_name.mes` (Switch'in özgün `⟦1⟧` öneki korunarak) eklendi.
  - Sonuç: **28.781 kayıpsız aktarıldı**, **209 kod uyuşmazlığından reddedildi**, **3.771 kaynakla aynı**, **6 eşleşmeyen**.
  - 30/30 benzersiz PC Türkçe doku `grafik_temizleme/turkce/` altına kaydedildi (`11` birebir boyut, `19` `LANCZOS` ile Switch boyutuna indirildi).

## Denenip işe yaramayanlar
- `s_fa.mpc` düz 1024 bayt rotasyon → UnityPy access violation; ilk 1024 ↔ son 1024 takası (`swap_mpc_ends`) kesin çözüm.
- `7z.exe` (26.02) Inno Setup 6.6.1 `.exe` dosyasını açamadı; `innounp` ile çıkarıldı.
- Memoria Mod `.mes` dosyalarında düz indeks eşleştirmesi `[LOADMES=...]` ve `loc_name.mes` etiketsiz biçimi nedeniyle satır kayması / kod uyuşmazlığı verdi; `[LOADMES]` genişletme + `+shift` hizalama + Switch `⟦1⟧` önek koruma ile çözüldü.

## Eklenti dışındaki betikler ve dosyalar
- `<oyun klasörü>/pc_yama_aktar.py`: Temiz Switch `.nxproj` oluşturur ve çıkarılmış PC yamasından kontrol kodu doğrulamalı tam aktarım yapar.
- `<oyun klasörü>/Final_Fantasy_IX_Switch.nxproj`: Temiz Switch projesi (32.767 satır, 28.781 onaylı/aktarılmış).
- `<oyun klasörü>/font_onizleme.png`: Yamalanmış `TBUDGoStd-Bold` yerel piksel önizlemesi.
- `<oyun klasörü>/grafik_temizleme/orijinal/` (42 PNG) ve `turkce/` (30 eşleşmiş PNG).

## Cihaz sonuçları
- Henüz cihazda/emülatörde denenmedi.
