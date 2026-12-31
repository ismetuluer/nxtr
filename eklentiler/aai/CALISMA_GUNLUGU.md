# aai — çalışma günlüğü

Kalıcı bilgi `NOT.md`'dedir; önce onu oku.

## Şimdiki durum

- Son güncelleme: 2026-12-26, Antigravity.
- Aşama: Cihazda çalışan kompakt `AADL` delta tam modu (`<oyun klasörü>/Mod_Kucuk`, `378.16 MB`) tüm sorunlar giderilerek güncellendi.
- Çalışan:
  - Cihaz testi (albüm): `exefs/subsdk9` + `AADL` delta çalıştı; fontlar (`ğ ı ş ç ö ü`) ve delta grafikler temiz.
  - Sondaki ardışık kontrol kodu kurtarma eklendi (`gk1.py` / `gk2.py`): **66.363 / 66.363 satır** (`0` atlanan, `0` hata).
  - `SousaPart_Title_StEd_eng` SpriteAtlas'taki `"Soruş tur a"` kesilmesi (`#12`/`#7` dilimleri) piksel-hassas düzeltilip güncellendi.
  - `cap_logo` (`1920×1080`) açılış splash ekranına `01_YamaNX_mechastyler_Yatay_KoyuZemin.png` eklendi (`gk_common_title` + `gk_common_title_trial`).
  - Tüm güncellenen `.delta` dosyaları `apply_aadl_delta` ile %100 doğrulandı. Sentetik testler: `11/11` geçti. `nxceviri/` altında değişiklik yok.
- Çalışmayan / denenmeyen: Son güncelleme (`2.131` kurtarılan satır + düzeltilen `"Soruşturma"` + `cap_logo`) cihazda henüz yeniden denenmedi.

## Sıradaki adım

1. Kullanıcı güncel `<oyun klasörü>/Mod_Kucuk/atmosphere` klasörünü SD karta/emülatöre kopyalayıp son düzeltmeleri oyunda doğrular.

## Yapılanlar

- 5 katman bağımsız tarandı (NOT.md). 615 İngilizce görsel `grafik_temizleme/orijinal/` + `OKU.md` (boşluk raporu dahil).
- 4 CFF-CID fonta `ğ İ ş Ğ Ş` eklendi; `font_onizleme.png` üretildi ve görsel doğrulandı.

## Engeller ve çözümler

- UnityPy `TextAsset.m_Script` bytes → hata: `surrogateescape` str ata.
- `dogrula` işaret kodları sona yazar: sondan yalnızca saf sonlandırıcı opkodlar kırpılır.
- `markup.tag_pair` bytes bekler.
- Test fontunda `ü Ü` eksikti; eklendi. CFF (CID olmayan) yolunda `CharStrings[...]=` KeyError → index'e ekleme.

## Denenip işe yaramayanlar

- `arac font` bu oyunda yanlış negatif verir (CID fontlar atlanıyor).

## Eklenti dışındaki betikler ve dosyalar

- Ajan scratch betikleri: konuşma `scratch/` klasörü (`run_font_preview.py`, `run_export_graphics.py`, tarama betikleri). Kalıcı değil.
- `<oyun klasörü>/grafik_temizleme/`, `<oyun klasörü>/font_onizleme.png`.

## Cihaz sonuçları

- Henüz yok.

## Açık sorular

- Mod boyutu: tam grafik modu ~4.9 GB; delta (subsdk9) mı, yalnız metin+font mu?
