---
name: nxtr-grafik
description: NXTR'de oyundaki menü, düğme, başlık veya hikâye kartı gibi resimlerin içindeki yazıları çevirmek gerektiğinde kullan (yazı çeviri tablosunda yok, "ara" bulamıyor, metin resimde).
---

# NXTR: grafik (resimlerdeki yazılar)

1. `AGENTS.md`'yi baştan sona oku (oyun resimleri telifli: depoya konmaz, paylaşılmaz; ana koda yazma yasağı).
1b. Oyunun eklentisi varsa önce klasöründeki (eklenti yoksa oyun klasöründeki) `NOT.md` ("Resimdeki yazılar") ve `CALISMA_GUNLUGU.md`'yi oku;
   resimleri yeniden arama. Hangi arşivde hangi resim, kopyaları, oyunda kullanılan kopya ve kullanıcının resim
   koyduğu klasör bulduğun anda bu iki dosyaya yazılır. Rehberdeki "Önceki oyunlardan tuzaklar" bölümünü atlama;
   yeni tuzağı oyun adı vermeden oraya ekle.
2. `docs/rehber/grafik.md` rehberini baştan sona oku; örnekler için `docs/formats/nni.md` ("Grafikler") ve
   `docs/formats/fsd-msg.md`.
2b. **Grafik temizleme, Türkçeleştirme ve kıyas üretimi için zorunlu kılavuz:** Depo kökündeki
   `grafik-temizleme.md` dosyasını baştan sona oku ve her görselde eksiksiz uygula (1:1 RGB/Alfa analizi,
   büyük harf gövde yüksekliği normalizasyonu, orijinal font/stil/efekt sadakati, karmaşık arka planlarda
   `image-generator` + Chroma Key kuralı, Bölüm 7 üst/alt XY-kesim `G×Y px` kıyas standardı). Grafik işini alt ajana
   devrediyorsan görev tanımında `grafik-temizleme.md` dosyasını okumayı zorunlu kıl.
3. **İlk seferde tam envanter (parça parça tarama yapma):** Yalnızca gevşek dosyalar veya ana `sharedassets` ile
   yetinme; RomFS'teki **tüm** doku katmanlarını (iç içe özel arşivler, AssetBundle'lar, hem dil/bölge paketleri hem
   dilden bağımsız `all`/`common` paketleri) tek turda tara. Yazılı görselleri kategoriye ayır (menü/düğme, HUD/afiş,
   bölüm/karakter kartı, hikâye CG, ek modlar), yinelenen kopyaları içerik özeti/ad ile eşle ve oyunun bulmaca/kanıt
   görsellerini **dokunulmaz** olarak `NOT.md`'ye işle. Sayıyı, örnek adları ve resim biçimini kullanıcıya bildir;
   yazının gerçekten resimde olduğunu `python -m nxceviri.arac ara "<yazı>" …` ile kanıtla. `WIN`/`Critical`/`Now Loading`
   gibi HUD kelimeleri tek parça PNG olarak çıkmıyorsa doku atlasında tekil harf sprite'ları + eşlik eden animasyon/yerleşim
   betiği olup olmadığını kontrol et.
3b. **Yama (delta) arşivi ve bölge kontrolü:** Büyük taban arşivini doğrudan kopyalamadan önce RomFS'te boş veya küçük
   bir `*-patch` / geçersiz kılma arşivi olup olmadığını ve İngilizce dokuların tüm bölgeleri (US + EU) kapsayıp
   kapsamadığını doğrula. Yeniden paketlenen AssetBundle'larda LZ4 sıkıştırma kullan.
4. Kullanıcı isterse `grafik_temizleme/orijinal` (eklenti çıkarır) ve `grafik_temizleme/turkce` (kullanıcı
   veya istenirse ajan `grafik-temizleme.md` kurallarıyla Türkçeleştirir, aynı ad; eski `temiz` adı hâlâ okunur)
   düzenini kur. Ajan çizim/temizleme yapıyorsa `grafik-temizleme.md` kurallarına uyar; kullanıcı elle yapacaksa
   yönlendir. Hazırlanan resimleri uygulamada **Kontrol Et → Grafik** sekmesinde denetlet
   (boyut, saydamlık, eksik, değişmemiş; onay); eklentisiz oyunda klasör orada **Klasör Seç…** ile seçilir.
5. **Görsel & terminoloji kalite kapısı (moddan önce):**
   - Eşli düğmeler (`EVET`/`HAYIR`/`TAMAM`, sekmeler, zorluk seçenekleri) aynı punto, ağırlık ve yükseklikte olmalı;
     eğik/döndürülmüş başlıklarda özgün açı korunmalı.
   - Grafik metinleri projenin çeviri sözlüğüyle (özel terimler) birebir uyumlu olmalı; aynı dokunun tüm yinelenen
     kopyalarına aynı güncel çeviri yazılmalı.
   - Mod üretmeden önce `grafik-temizleme.md` Bölüm 7'ye göre `#141418` zeminli, üstte orijinal / altta Türkçe,
     XY-kesim piksel ölçülü (`G×Y px`) ve renkli sınır kutulu (camgöbeği/turuncu/kırmızı) kıyas tabloları üretip
     tüm sayfaları görsel olarak doğrula.
6. Resim kodu (çıkarma, çözme/kodlama, geri yazma) oyunun eklentisinin içinde yazılır, `nxceviri/` altına yazılmaz.
   Geri yazmayı testle (aynı biçim, boyut, mip), moda yerleştir. Cihazda görsel doğrulamayı kullanıcıdan iste; BC7
   gibi kayıplı kodlama sınırlarını raporla.
