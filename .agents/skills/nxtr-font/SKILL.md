---
name: nxtr-font
description: NXTR'de oyunda Türkçe harfler (ğ ş ı İ gibi) kutucuk ya da yanlış harf olarak görünüyorsa, font yaması veya harf dönüştürme gerekiyorsa ya da yeni bir font biçimi yamalanacaksa kullan.
---

# NXTR: font ve Türkçe harfler

1. `AGENTS.md`'yi baştan sona oku (ana koda yazma yasağı dahil).
1b. Oyunun eklentisi varsa önce klasöründeki (eklenti yoksa oyun klasöründeki) `NOT.md` ("Fontlar" bölümü) ve `CALISMA_GUNLUGU.md`'yi oku;
   orada yazan font incelemelerini baştan yapma. Bulduğun her şeyi (font dosyaları, biçim, harf kodlaması, yama
   sonucu) bulduğun anda `NOT.md`'ye, adımları günlüğe yaz; başka oyunda da geçerli tuzağı oyun adı vermeden
   `docs/rehber/font.md` "Bilinen tuzaklar"a ekle.
2. `docs/rehber/font.md` rehberini baştan sona oku; ayrıntı için `docs/formats/tmp-font.md`.
3. Önce `python -m nxceviri.arac font <oyun dosyaları>` çalıştır (sonuç a/b/c). Sonra uygulamada Kontrol Et → Fontları Tara çalıştır ve
   tablodaki sayıları (eksik harfler, "Yamayla eklenir") kullanıcıya aktar. Sırayla: fontta zaten var mı → yerleşik font
   yaması → yerleşik yama tanımıyorsa oyunun eklentisinde yazılan yama → harf dönüştürme (yalnızca yamanın kanıtla
   imkânsız olduğu harflerde).
4. Yeni font biçiminde yama kodu **oyunun eklentisinin içinde** yazılır (`eklentiler/<ad>/font.py`), `nxceviri/`
   altına yazılmaz; moda `derived_files` / `support_files` / `game_file_patches` ile girer. Önce biçimi çöz, elle
   üretilmiş örnek fontla test yaz, yazılan dosyayı yeniden okuyup harfin gerçekten var olduğunu doğrula.
4b. **SDF/TMP atlasında ilk seferde doğru hizalama (nokta atışı):**
   - Yalnızca 12 temel Türkçe harfi değil, çeviride geçebilecek 6 şapkalı harfi (`â î û Â Î Û`) de baştan ekle.
   - Yeni glifin `m_Metrics` değerlerini ham atlas pikseliyle değil, taban harfin ekran-uzayı ölçeği (`sx=mw/rw`,
     `sy=mh/rh`), `ink_left`, `ink_bot` ve `advance` değerine **0,00 px** kilitleyerek hesapla.
   - `ı` üretirken ikili eşik kullanma: `i` gövdesinin yumuşak SDF alanını bozmadan yalnızca nokta satırlarını sıfırla;
     `ğ`/`Ğ` kavisini ve şapkaları fontun `ö`/`ü` nokta yüksekliğine orantılı tut.
   - **Cihaza atmadan önce yerel piksel önizlemesi** (`aâ cç gğ ıiİ oö sş uü` + örnek kelimeler, taban çizgisi kılavuzlu)
     çizip görsel olarak denetle. Bitmap fontlarda tablodaki işaretli `y_off` kaydırmasını hem yeni `İ`/`Ğ` gliflerinde
     (oyunun kendi `Ü`/`Ö` glifleriyle aynı kuralda) hem de yerel önizleme çiziminde mutlaka uygula.
4c. **Geniş boşluk (full-width) tuzağı:** Harfler kutucuk değil ama `ç ğ ı İ ö ş ü` (ve diğer `≥ 0x80` harfler) anormal
   geniş aralıkla basılıyorsa atlas metriklerini rastgele kurcalama; oyun kodunda (`main` NSO) glif genişliği aktarım
   döngüsünün `< 0x80` sınırında kalıp kalmadığını kontrol et ve gerekiyorsa dinamik Build ID ile IPS32 yaması
   (`exefs_patches`) yaz.
5. Dışa aktar, `NXTR - Bilgi.txt`'teki eklenen/eklenemeyen harfleri raporla. Cihazda göz kontrolünü kullanıcıdan iste;
   denenmediyse "cihazda denenmedi" yaz.
