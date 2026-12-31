---
name: nxtr-yeni-oyun
description: NXTR'de yeni bir Switch oyununun metinlerine erişmek, çeviri tablosuna aktarmak ya da tanınmayan bir metin biçimi için eklenti yazmak gerektiğinde kullan (örn. "şu oyunu çevirmek istiyorum", "taramada 0 metin çıkıyor", "desteklenmeyen biçim", "eklenti yaz").
---

# NXTR: yeni oyun

1. `AGENTS.md`'yi baştan sona oku; anahtar, oyun dosyası, orijinal dosya ve **ana koda yazma yasağı** kuralları
   bağlayıcıdır.
1b. **Devir:** eklenti klasörü zaten varsa önce `NOT.md`'yi (oyunun haritası), sonra `CALISMA_GUNLUGU.md`'yi baştan
   sona oku ve kaldığı yerden devam et; orada yazan incelemeleri baştan yapma. Yoksa iskeleti teşhisten hemen sonra
   kur. Bir şey bulduğun anda `NOT.md`'ye (metinler, fontlar, resimler, video/program kodu nerede; belirti → neden →
   çözüm), her adımdan sonra günlüğe (durum, sıradaki adım, denenip olmayanlar, eklenti dışındaki betiklerin yolu,
   cihaz sonuçları) yaz. Kota/oturum her an bitebilir; başka sağlayıcının ajanı bu iki dosyadan devam edebilmeli.
   Yalnızca kendi belleğine yazdığın bilgi ona geçmez. Anahtar içeriği, uzun oyun metni, kişisel yol yazma.
   Başka oyunda da işe yarayacak dersi oyun adı vermeden `docs/rehber/sorun-giderme.md` G tablosuna ya da ilgili
   rehbere ekle (`yeni-oyun.md` kural 9).
2. `docs/rehber/yeni-oyun.md` rehberini baştan sona oku ("Bağlayıcı kurallar" dahil). Eklenti yazılacaksa
   `docs/rehber/eklenti-yazma.md`'yi de oku (izinli çekirdek modülleri, çok dosyalı eklenti, font/resim kancaları).
3. Bütün kod (metin, font, resim) **tek bir eklenti klasöründe** durur; `nxceviri/` altında dosya oluşturma ya da
   değiştirme. Gereken yardımcı yoksa ya da izinli değilse eklentinin içine ayrı modül olarak yaz (`from . import x`).
   "Eklenti oluşturamıyorum" kabul edilmez: yapabildiğin her parçayı teslim et, imkânsız olanı komut çıktısıyla kanıtla.
4. Rehberin adımlarını sırayla izle: `python -m nxceviri.arac teshis …` (her metin adayı dosya için kapsam tablosu) →
   `ara` → motora göre yol → `eklenti-olustur` (önce test) → `dogrula` → `python -m nxceviri.arac font …` (eksik
   harfleri önce yamayla kapat; `unsupported_letters` son çare) → resimdeki yazıları say ve bildir (istenirse
   `grafik_temizleme/orijinal` + `turkce`; grafik düzenleme/kıyas için `grafik-temizleme.md` zorunludur) → uygulamada
   Tara/Çevir/Dışa Aktar. Kullanıcı başka dil demedikçe yalnızca
   İngilizce. Çözülmüş biçimler için `docs/formats/README.md`'ye bak; çözülmüşse yeni kod yazma.
4b. **5 katmanlı tam envanter ve referans mod kuralı (ilk turda):** Çeviriye geçmeden önce yalnızca ana diyalogları
   değil, şu 5 katmanın tamamını bağımsız tara ve tek bir kapsam tablosunda bildir:
   1) Ana ve yan RomFS metin arşivleri (DLC, kılavuz, `common`/`all` ikili sistem/i18n tabloları, `%…%`/`{…}` tuş belirteçleri; tek İngilizce mi yoksa ayrı US/EU izi mi doğrulayıp `NOT.md`'ye yaz);
   2) **ExeFS `main`** içindeki tüm İngilizce sistem/ayar/onay/uyarı dizgileri (kapsanıp çeviri tablosuna alınır);
   3) **Tüm grafik arşivleri** (kılavuz ve ikincil paketler dahil; numaralı görsel serilerinde boşluk/atlama kontrolü yapılır);
   4) **Fontlar** (yerel piksel önizlemesiyle);
   5) **Videolar** (açılış/ara sahnelerde gömülü İngilizce altyazı/yazı ve varsa temiz başka dil kopyası).
   Kullanıcı referans mod (başka dil yaması) verdiyse yalnızca teknik ipucu olarak kullan; referans modun dosya/dizgi
   listesini körü körüne kopyalama, oyunun kendi tüm dosyalarını bağımsız tarayarak referans modun atladığı metin ve
   görselleri de yakala.
4c. **Büyük yamalarda boyut küçültme (Skyline / `subsdk9` delta kancası):** LayeredFS modunda birkaç üyesi değişen
   büyük arşivler yüzünden boyut yüzlerce MB / GB düzeyine çıkıyorsa **her zaman** boyut küçültme yolunu değerlendir:
   önce oyunun yerel güncelleme/yama arşivi desteğine bak; yoksa Skyline kancası veya `main.npdm` gerektirmeyen hafif
   bağımsız `exefs/subsdk9` (`nn::fs::OpenFile/GetFileSize/ReadFile/CloseFile` üzerinden yalnızca değişen segmentleri
   `.delta` dosyasından okuyup kalanını orijinal RomFS'ten birleştiren ve SHA-256 ile birebir doğrulanan kanca) ile
   içerik eksiltmeden boyutu düşür.
5. Bitti demeden: `dogrula` geçti ve `İçe aktarma:` bulgusu yok, `python -m nxceviri.arac eklentiler` temiz,
   `git status --porcelain nxceviri/` boş, font durumu raporda, `NOT.md` haritası dolu ve `CALISMA_GUNLUGU.md` güncel; komut çıktılarını göster. Cihazda denenmeyen işi öyle
   raporla.
6. Kullanıcıya kısa Türkçe rapor ver (rehberin "Kullanıcıya rapor" bölümü). Kurulum eksikse önce `docs/rehber/baslarken.md`.
