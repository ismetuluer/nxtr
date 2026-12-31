# Değişiklik Günlüğü

Biçim [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/), sürümleme [SemVer](https://semver.org/lang/tr/).

## [Yayınlanmamış]

## [0.79.6] — 2026-12-31 — Dış dosya bağlam sütunları, rehberler ve depo eklentileri

### Eklendi
- **Dış dosya tablolarına `anahtar` ve `durum` sütunları:** dış redaksiyon ve dış çeviri (TXT/XLSX) dosyaları artık
  altı sütunludur (`orijinal`, `çeviri`, `düzeltme`/`yeni çeviri`, `grup`, `anahtar`, `durum`); Kontrol Et bulgu
  dosyaları yedi sütunludur (`+ bulgu`). İçe aktarmada `anahtar` sütunu eşleştirme ipucu olarak kullanılır; aynı
  `(orijinal, çeviri, grup)` taşıyan satırlar anahtarla doğru satıra oturur ve başka anahtarlı kardeşlere yayılmaz
  (eski 3 ve 4 sütunlu dosyalarla uyumludur).
- **Grafik temizleme kılavuzu ve güncellenmiş rehberler:** `grafik-temizleme.md` kılavuzu eklendi; `AGENTS.md`,
  `docs/rehber/font.md`, `docs/rehber/grafik.md`, `docs/rehber/sorun-giderme.md`, `docs/formats/unreal.md`,
  `docs/istemler.md` ve ajan becerileri güncel saha tecrübeleriyle genişletildi.
- **Depo eklentileri (`eklentiler/`):** 18 oyun eklentisi kaynak depoya dahil edildi.

### Değişti
- **Dış redaksiyon ve dış çeviri `Dosya Oluştur…`:** her seferinde ayarlar penceresi (son seçimleri hatırlayarak) ve
  kaydetme konumu sorulur; çeviri tablosunda sağ tıkla açıldığında “Seçili satırlar” seçeneği ön seçili gelir.

## [0.79.5] — 2026-11-29 — Switch yazı tipi yaması ve bölge ikizi düzeltmeleri

Rhythm Paradise Groove'un cihaz denemesinde (albüm görüntüleri) bulunan üç yazı tipi sorunu ve bir eksik çeviri.

### Düzeltildi
- **ş, ğ, Ş, Ğ, İ harflerinin ardında boşluk kalıyordu:** Switch CFF fontlarına eklenen harfin şekil verisinin ilk sayısı
  `nominalWidthX`'e göre fark olmalıyken mutlak genişlik yazılıyordu (oyunun yazı motoru tablo ölçüsünü değil bu sayıyı
  okur). Genişlik artık Private sözlüğüne göre kodlanır.
- **Kalın menü yazısında ş yanındaki harfle çakışıyordu:** Switch CFF fontlarına harf eklenince `CIDCount`
  güncellenmiyordu (yeni CID sayının dışında kalıyordu); oyunun yazı motoru bu sayıyla dizi boyutladığı için yeni harfler
  yanlış ölçülebiliyordu. Artık en büyük CID'den büyük tutulur.
- **Bazı başlıklar bütün harfleriyle kare görünüyordu (Frizbi Köpeği):** Switch fontlarına eklenen harflere artık kerning
  (harf arası ince ayar) kopyalanmaz. Kerning'li bir oyun fontunda (`FOT-CaratStd-UB`) kopyalanan çiftlerle yamalı font
  oyunda bütün yazıyı kare çiziyordu; aynı yama kerning'siz çalıştı (cihazda doğrulandı). `ttf.patch_font`'a
  `inherit_kerning` seçeneği eklendi; Switch yolu kapatır, Unity/TTF yolu eskisi gibi devralır.
- **Bölge ikizinde İngilizce kalan satırlar:** `EU/EUen` kopyasında kaynağı ABD metninden farklı satırlar (Rhythm Heaven
  → Rhythm Paradise, Soccer → Football) çevrilmeden kalıyordu. Çeviri ikizin sözcüklerine uyarlanarak yazılır; uyarlanan
  satırların sayısı bilgi dosyasına eklenir.

## [0.79.4] — 2026-11-28 — İçe aktarma kararlı, öneriler daha isabetli

### Eklendi
- **Kontrol Et sağ tık menüsüne “Satırları yeniden böl”:** satır sınırını aşan, sayfaya sığmayan, kötü bölünmüş
  ya da satır sonu içeren seçili satırlar yeniden bölünür ve liste yeniden denetlenir.

### Düzeltildi
- **Dış içe aktarma tek seferde bitmiyordu:** orijinali aynı olan satırlar (aynı cümlenin birkaç yerde geçmesi) her
  içe aktarmada farklı satıra yazılıyor, her turda yeni düzeltmeler çıkıyordu. Artık eşleştirme üç aşamalıdır
  (orijinal + çeviri + grup, orijinal + çeviri, orijinal + grup); aynı orijinalli satırlar grupla kararlı eşleşir ve
  ikinci turda değişiklik çıkmaz. İçeriği birebir aynı kopya dosya (`… (1).xlsx`) artık listeye eklenmez, pencerede
  bildirilir; eklenseydi yüzlerce sahte “eşleşmedi” satırı üretiyordu.
- **Yanlış “Türkçe harf eksik” önerileri:** özel adlar ve kaynaktaki sözcükten türeyen kelimeler (Barıştanın,
  Biş, Böb, Glüteni, Kıhı gibi uydurma adaylar), kaynaktan ekli alıntılar, zaten Türkçe harf içeren satırlardaki
  kelimeler ve tekrarlanan kahkaha/ünlemler artık düzeltme olarak önerilmez.
- Mod, aynı dilin başka bölge klasörüne de yazılır (`US/USen` → `EU/EUen`). Bu davranış 0.31.16'da vardı ama depo
  taşınırken kaybolmuştu: konsolu "English (UK)" olan kullanıcıda oyun `EU/EUen` okuduğu için mod hiç görünmüyordu.
  İkiz dosya kendi orijinali üzerine yazılır; etiketleri uyuşmayan ikiz yazılmaz, uyarı verilir.

## [0.79.3] — 2026-11-26 — Ajandan ajana tecrübe aktarımı

### Değişti
- **Eklenti iskeletinin `NOT.md`'si artık oyunun haritası:** arşiv yerleşimi ve kaynak dil, metinler nerede (gömülü
  ve taramanın bulmadığı metinler dahil), biçim, fontlar, resimdeki yazılar ve kopyaları, video ve program kodu, mod
  çıktısı, "belirti → neden → çözüm" tablosu. Bulunduğu anda yazılır; işi devralan ajan dosyaları baştan
  incelemez. `CALISMA_GUNLUGU.md`'ye "Eklenti dışındaki betikler ve dosyalar" ve "Cihaz sonuçları" bölümleri eklendi.
  Haritayı güncellemek, günlük gibi, eklentiyi yeniden onaylatmaz (kökteki `NOT.md` onay parmak izine girmez).
  Daha önce onaylanmış eklentiler güncellemeden sonra yeniden sorulmaz: eski izle verilen onay, kod aynıysa ilk
  yüklemede kendiliğinden yeni ize taşınır. Eklentisi olmayan (yerleşik biçimle çevrilen) oyunda iki dosya oyun
  klasöründe durur.
- **Rehberler ve skill'ler:** yeni oyun, font, grafik ve sorun giderme yolları önce eklentinin haritasını ve günlüğünü
  okutur, bulguyu anında yazdırır; iskelet teşhisten hemen sonra kurulur. Başka oyunlarda yaşananlar oyun adı
  vermeden rehberlere işlendi: sorun gidermede yeni "G. Başka oyunlarda yaşananlar" tablosu (gömülü arayüz metinleri,
  dil son ekleri, oyunda kullanılan resim kopyası, aynı resmin birden çok konumu, video ve program kodundaki yazılar,
  IPS dosya adı = yapı kimliğinin tamamı, oyunun kendi harf kodlaması, mod boyutu), grafik rehberinde "Önceki
  oyunlardan tuzaklar", font rehberinde yeni tuzaklar. `docs/istemler.md`'ye "Yarım kalan işi başka ajanla sürdür"
  kartı.

### Düzeltildi
- `docs/formats/fsd-msg.md` `.nbz` arşivini "çözülmedi" diyordu; sıradan zip olduğu ve modun yalnızca değişen
  üyeleri taşıyan güncelleme arşivi olduğu yazıldı.

## [0.79.2] — 2026-11-25 — İçe aktarma tek seferde tamam

### Düzeltildi
- **Dış çeviri / redaksiyon içe aktarma her seferinde başka bir kısmı yazıyordu:** orijinal sütunu değişmiş tek bir
  dosya satırı, “çevirisi aynı (ör. boş) ilk satırı” kapıyor, o satırın asıl sahibi de kendi satırını bulamayıp bir
  sonrakini kapıyordu; kayma zincirleme büyüyor, düzeltmelerin bir kısmı hiç yazılmıyordu. İlk içe aktarma çevirileri
  değiştirdiği için ikinci seferde başka satırlar kayıyordu. Artık önce bütün satırlar tam eşleşmeyle (orijinal +
  çeviri) yerine oturur; tutmayanlar ancak sonra ve yalnızca orijinali uyan satırla eşleşir. Aynı dosyayı ikinci kez
  içe aktarmak yeni değişiklik üretmez.

## [0.79.1] — 2026-11-25 — Açılış çökmesi düzeltildi

### Düzeltildi
- **0.79.0 açılmıyordu:** paket, BC7 kodlayıcının (etcpak) açılışta okuduğu işlemci veri dosyasını (archspec) taşımıyordu;
  program açılırken `microarchitectures.json` bulunamadı hatasıyla kapanıyordu. 0.79.0 kullananlar güncellemeyi
  program içinden yapamaz; 0.79.1'i Sürümler sayfasından indirip eski klasörün yerine koymaları gerekir.
- **Yanlış “Türkçe harf eksik” önerileri:** sözlük süzgecinin rastlantıyla “bilinen” saydığı anlamsız biçimler
  önerilmez: ses uyumuna aykırı adaylar (ironikselfie → ırönıkselfıe, Kukuyu → Kuküyu), camelCase etiketler
  (#ileriDönüşüm) ve uzatılmış sözcükler (istiyoruuuum) artık onarılmaz.

### Eklendi
- Sürüm derlemesi paketi yayımlamadan önce `NXTR.exe --paket-denetimi` ile her modülün yüklendiğini denetler; açılışta
  çöken bir paket artık derlemede yakalanır.

## [0.79.0] — 2026-11-24 — Dış redaksiyon tek tık

### Değişti
- **Dosya Oluştur tek tık:** dış redaksiyon ve dış çeviri dosyası ilk seferden sonra pencere açmadan, aynı klasöre,
  son ayarlarla ve tarihli yeni bir adla yazılır (eski dosyanın üzerine yazılmaz); talimat panoya kopyalanır.
  Sağ tık yalnızca seçili satırları yazar. Bildirimde **Klasörü Aç** ve **Ayarlar** var.
- **Sürükle bırak ile geri yükleme:** dönen TXT/XLSX/CSV dosyasını pencereye bırakmak yeter; dış çeviri mi
  redaksiyon mu olduğu dosyanın başlığından anlaşılır ve karşılaştırma penceresi doğrudan açılır.
- Ayarlar penceresi son seçimleri (biçim, gruplama, parça sayısı) hatırlar.

## [0.78.0] — 2026-11-23 — Kayıt ekranı çökmesi ve program kodu ek yaması

### Düzeltildi
- **Oyun, kayıt yüklerken çöküyordu:** bazı dosyalarda gerçek bir resim olmayan, başlığı olup verisi bir sonraki
  sayfanın başlığına binen sahte sayfa girdileri var. Dışa aktarma bunları 256×256 resim sanıp yazıyor ve gerçek
  sayfanın başlığını eziyordu. Artık verisi başka bir sayfanın başlığına binen girdilere yazılmaz.
- Değişmeyen sayfa (hazır resim özgünle aynıysa) yeniden kodlanmaz; baytları olduğu gibi kalır.

### Eklendi
- **"Mission Clear" başlık animasyonları:** 90 karelik 448×128 başlık bantları (altın, şimşek, ateş, kırmızı; BC1 ve
  BC7) artık Türkçeleştirilebilir. Kullanıcının hazırladığı son kare ile özgün son kare arasındaki fark her kareye
  eklenir; arka plan (alev, şimşek) oynamaya devam eder, yazı her karede Türkçedir. Görev girişi animasyonları
  eskisi gibi çalışır.
- **Program kodu ek yaması (`kod_yamasi.json`, isteğe bağlı):** kullanıcı klasöründeki hazır baytlar (koddaki eşya
  adları, kayıt/yükleme sistem mesajları) düşman açıklamaları yamasının yanına eklenir. Uygulamaya oyun verisi
  gömülmez. Kayıtlar üst üste binerse dışa aktarma durur. Biçim: `docs/formats/fsd-msg.md`.

## [0.77.1] — 2026-11-22 — BC7 kodlama etcpak ile

### Düzeltildi
- **Grafik yamalarında BC7 çapakları:** yazı kenarlarındaki çapaklı pikseller giderildi. BC7 sayfalar artık etcpak
  (bc7enc) ile kodlanır; opak bloklarda alfa tam 255 kalır, değişmeyen bloklar özgün baytlarıyla durur. Gerçek bir
  sayfada ölçüm: 42,8 dB (eski kodlayıcı 31,9 dB), sayfa başına 0,2 sn (eski 4,1 sn).
- `etcpak` artık `pyproject.toml`'da açıkça listelenir (UnityPy zaten getiriyordu; yeni bağımlılık değil).

## [0.77.0] — 2026-11-22 — Tara ve Aktar tek tık

### Değişti
- **Tara ve Aktar:** boş projede tarama düğmesi (ve Oyunu Ekle'deki Metinleri Tara) tarama bitince metinleri
  kendiliğinden aktarır, Çevir açılır. Bildirimdeki **Dosyaları Seç** seçimi değiştirmek için rapora döndürür.
- Birden çok dil varken dili anlaşılamayan dosya varsa aktarma kendiliğinden başlamaz; rapor açılır, siz seçersiniz.
  Yeniden Tara ve dolu projede aktarma yine elle yapılır.

## [0.76.0] — 2026-11-22 — Modu Oluştur tek tık

### Değişti
- **Üzerine Yaz sorusu kalktı:** hedefte NXTR'nin önceki modu varsa yenisi sorulmadan yerine geçer; eskisi
  “(eski)” adıyla Geri Dönüşüm Kutusu'na gider, oradan geri alınabilir. Kutu kullanılamazsa eski mod yanında kalır ve
  uyarılır. NXTR'nin üretmediği dolu bir klasör yine hiç silinmez.
- **İlerleme düğmede:** mod oluşurken Modu Oluştur düğmesi ilerlemeyi gösterir (%54 · İptal); basmak işi durdurur.
  Sayfa artık ayrı bir ilerleme ekranına geçmez.
- **Sessiz sonuç:** sorunsuz biten mod bildirim açmaz; sayfada “Mod hazır” ve Mod Klasörünü Aç çıkar. Hatalı satır,
  uyarı ya da font yaması varsa ya da başka adıma geçtiyseniz bildirim yine gelir.

## [0.75.0] — 2026-11-22 — Tek tıkla güncelleme

### Değişti
- **Güncelleme tek tık:** yeni sürüm varsa durum çubuğunda “Güncelle · sürüm” düğmesi çıkar. Basınca düğme
  indirmeyi gösterir (%54 · 47 / 87 MB); bitince uygulama soru sormadan yeni sürümle yeniden açılır. Kaydedilmemiş
  yeni proje varsa yalnızca kaydetme sorulur; süren bir iş varsa düğme “Yeniden başlat” olur ve bekler.
- Yeni sürümle açılınca kısa bir “kuruldu” bildirimi ve **Yenilikler** bağlantısı çıkar.
- Yardım → Güncellemeleri Denetle penceresi açılınca kendisi denetler; Güncelle düğmesi aynı tek tık akışını
  başlatır (pencerede ayrıca indirme ve “kapatılsın mı?” sorusu yok).

## [0.74.0] — 2026-11-22 — İçe aktarmada orijinal ve semboller, Çevir'de sağ tıkla düzeltme

### Eklendi
- **Çevir → sağ tık → Düzelt:** Kontrol Et'in önerdiği düzeltme (çift boşluk, kod sırası, terim…) çeviri
  tablosundan da uygulanır; belirsiz sözcükler için “Şununla düzelt” seçenekleri de buradadır. Biçimi değiştiren
  düzeltmeler tek satır seçiliyken sunulur. Sonuç Çevir sayfasında bildirilir.
- **İçe aktarma penceresi** (dış çeviri / dış redaksiyon): ORİJİNAL sütunu geri geldi. Kodlar çeviri tablosundaki
  gibi renkli çip (↵ satır sonu, § sayfa sonu, ◆ değişken…) ve yeni satır ¶ olarak görünür; başlıkta tek satırlık
  açıklama var.

### Değişti
- Arayüz metinleri kısaldı: Metinleri Tara'daki düğme “Aktar”; diyalog başlıkları, ayar açıklamaları, bildirimler
  ve uyarılar tek kısa cümle.

### Düzeltildi
- Dışa Aktar: fontları eklenti yamalıyorsa “Fontlar taranmadı” uyarısı çıkmaz.
- Metinleri Tara: projedeki metin dosyalarını içermeyen eski rapor “Desteklenmeyen biçim” yerine “Tarama eski” der.

## [0.73.1] — 2026-11-21 — Grafik denetiminde alt klasörler

### Düzeltildi
- **Kontrol Et → Grafik** alt klasörleri de okur. Oyunun klasör düzenini koruyan grafik klasöründe (`orijinal/images/…`)
  sekme “Orijinal resim yok” diyordu. Türkçe resim, özgünüyle aynı alt klasörde ve aynı adla eşlenir; listede adı bu
  göreli yoldur. Alt klasöre kaydedilen resim de izlenir. Düz klasörlerde davranış ve önceki onaylar değişmedi.

## [0.73.0] — 2026-11-21 — Konsol temaları

### Eklendi
- **Beş konsol teması:** Görünüm → Tema (ve Ayarlar) listesinde Varsayılan ve Neon Gün Batımı'nın ardından
  “Çift Kumanda”, “Mor Küp”, “Yeşil Işık”, “Gece Mavisi” ve “Piksel Gri”. Her tema yalnızca renkleri değil köşe
  yuvarlaklığını, çizgi kalınlığını, düğme biçimini (kabarık, hap, sert gölgeli…) ve yazı tiplerini de değiştirir;
  hepsi okunabilirlik (WCAG AA) testinden geçer.
- Aşama çubuğu temaya göre çizilir: yuvarlak numaralar, küpler, birbirine bağlı devre düğümleri ya da ▶/✓ imleci.
  “Gece Mavisi”nde aşamalar sol çubuk yerine üstte ortada hap biçimli bir şeritte durur (sol/sağ ok tuşlarıyla geçilir).
- Dokuz açık lisanslı (SIL OFL 1.1) yazı tipi uygulamayla gelir (Rubik, Baloo 2, Nunito, Chakra Petch, JetBrains
  Mono, Fraunces, Manrope, Pixelify Sans, IBM Plex Mono; toplam ~3 MB); hepsinde Türkçe harfler testle denetlenir.

### Değişti
- Görünüm menüsünde “Tema” (Sistem/Açık/Koyu) adı “Açık / Koyu”, “Renk paleti” adı “Tema” oldu.
- Konsol teması kendi açık ya da koyu renklerini kullanır; seçiliyken Açık / Koyu seçenekleri soluk ve kilitlidir,
  Varsayılan'a dönünce önceki ayar geri gelir. Varsayılan görünüm değişmedi.

## [0.72.0] — 2026-11-21 — Oyun kartı, tek pencerede içe aktarma, önizlemeli dışa aktarma

### Değişti
- **Oyunu Ekle yeni "oyun kartı" düzeninde:** kaynak dosya tablosu yerine oyunun simgesi, adı, yayıncısı, sürüm ve
  çeviri durumu rozetleri ve ek içerik (DLC) kartı görünür; dosya ayrıntıları rozetlerin ipucunda, "Kaldır" ve "Yeni
  Yerini Göster…" kartın "…" menüsünde ve sağ tık menüsünde. Başlıktaki "Dosya Ekle…" düğmesi dosya seçer.
- Oyun simgesi ve yayıncı proje dosyasına kaydedilir (proje şeması 8); eski projeler açılır ve simgeleri anahtar
  yüklüyken arka planda bir kez okunur. Simge yoksa oyun adının baş harfleri gösterilir.
- **İçe aktarma tek pencerede:** Dış redaksiyondan/çeviriden içe aktarırken bilgi metni ve ayrı önizleme penceresi
  birleşti. Solda dosyalar (dosya başına satır/düzeltme sayısı, projeyle eşleşmeyen dosya uyarısı, “Dosya ekle”,
  kaldırma) ve sonuç sayıları; sağda Değişecek / Onaylıydı / Kod uymuyor süzgeçleriyle binlerce satırda akıcı liste.
  Kodu uymayan satırlar gerekçesiyle listelenir ama yazılamaz; yazılmayanların nedenleri “Nedenleri göster”de.
  Yazılacak değişiklik yoksa da pencere açılır ve nedenleri gösterir.
- **Dışa aktarma penceresi önizlemeli:** sol panelde biçim, satırlar ve dosya ayarları; sağda çıkacak dosyalar kart
  olarak (kaydedilecek ad şablonuyla) ve seçili dosyanın gerçek sütunlarıyla ilk 20 satırı; ayar değiştikçe anında
  güncellenir. Model talimatı açılır bölümdedir. Çeviri, redaksiyon ve bulgu kipleri aynı düzeni kullanır.
  Orijinali boş satırlar dış dosyaya yazılmaz (çevrilecek bir şey yok); kaç satırın atlandığı pencerede yazar.

## [0.71.0] — 2026-11-21 — Renk paletleri, Kontrol Et karo sekmeleri, donma düzeltmesi

### Eklendi
- **Renk paletleri:** Görünüm → Renk paleti ve Ayarlar'dan “Varsayılan” ya da “Neon Gün Batımı” (kobalt-pembe-turuncu
  gün batımı esintili) seçilir; açık ve koyu temada çalışır, her palet okunabilirlik (WCAG AA) testinden geçer. Yeni
  palet tek tablo satırıyla eklenir.
- **Kontrol Et'te gruptan dışa aktarma:** sol listede bir gruba sağ tıklayıp “Bu gruptaki bulguları dışa aktar…”,
  “Tüm bulgular”da “Tüm bulguları dışa aktar…”.

### Değişti
- **Kontrol Et sekmeleri araç çubuğu oldu:** her sekme simge üstte, ad altta bir karodur; köşedeki rozet durumu söyler
  (Sorunlar: hata + uyarı sayısı, Sığdırma: taşan satır, Font: yeşil onay ya da kırmızı “!”, Grafik: yeşil ya da
  kırmızı fırça). Denetim sürerken “Denetleniyor…” yalnızca maskotta görünür.
- **Sol panel:** tamamlanan aşama genel onay işareti yerine kendi simgesini yeşil gösterir; daraltılmış panelde
  aşamalar ayırt edilir.
- **Çevir'de durum rozetleri:** seçili rozete yeniden basmak süzgeci kaldırır (arama metni korunur).
- **Dışa aktarma penceresi:** varsayılan Excel (XLSX) ve tüm satırlar; gruplama ve bölme isteğe bağlı ve kapalı.
  Bölme satır sayısıyla değil parça sayısıyla seçilir; kaç dosya çıkacağı anında yazılır (ör. “3 dosya, her biri en
  çok 661 satır”), parçalar dengeli bölünür, boş dosya çıkmaz.

### Düzeltildi
- **Çevir'den Kontrol Et'e geçişte donma:** Sığdırma'daki kod türü tablosu her geçişte (görünmese de) satır başına
  açılır listeyle baştan kuruluyordu; 57 bin satırlı projede geçiş 2,3 sn'den 0,3 sn'ye (sonrakiler 0,01 sn) indi.
- **“Yok sayılanlar”a basınca liste boş kalıyordu:** bilgi düzeyindeki yok sayılan bulgular gizleniyordu.
- **İngilizce işlev sözcükleri bulgu üretmiyor:** “you, the, vs.” gibi sözcükler artık “çevrilmemiş sözcük” ya da
  otomatik terim sayılmaz (sözlüğe elle girilen terimler etkilenmez); örnek projede terim bulguları %15 azaldı.

## [0.70.0] — 2026-11-20 — Eklentinin font bildirimi

### Değişti
- **Fontları eklenti yöneten oyunlarda Font sekmesi yanıltmaz:** oyunun fontları eklentinin açtığı arşivdeyse
  “Oyunda okunabilen font bulunamadı” uyarısı yerine “Bu oyunun fontları “…” eklentisinde: …” bilgisi görünür ve harf
  dönüştürme önerilmez. Eklentiler için yeni isteğe bağlı `font_support` cümlesi (`docs/rehber/eklenti-yazma.md`).
  Komut satırı `arac font` aynı bilgiyi yazar.

## [0.69.0] — 2026-11-20 — Taşınan oyun dosyaları, tek geçişte içe aktarma

### Eklendi
- **Taşınan oyun dosyaları kendiliğinden bulunur:** oyun klasörünü taşıyınca proje artık "dosya bulunamadı" deyip
  tek tek kaldırıp eklemenizi istemez. Proje açılırken proje klasöründe ve hâlâ duran dosyaların klasörlerinde (bir alt
  düzey dahil) adı ve boyutu aynı olan dosyalar aranır, bulunanlar sessizce bağlanır ve eklenen sayfada bildirilir.
  Bulunamayanlar için bandda ve **Dosya → Oyun Dosyalarının Yeni Yerini Göster…** menüsünde yeni klasörü bir adımda
  gösterebilirsiniz; o klasörde bulunan tüm dosyalar birden bağlanır. Yalnızca yollar değişir: çeviriler, metinler ve
  tarama raporu korunur.

### Düzeltildi
- **Redaksiyon/çeviri dosyası içe aktarılırken aynı içerikli satırlar tek geçişte düzeliyor:** dosyada tek satırı olan
  ama projede aynı orijinal ve çeviriyle birkaç kez geçen satırlar (ör. kardeş dil paketlerindeki aynı metin) artık
  hepsi aynı düzeltmeyi alır; dosyayı ikinci kez içe aktarmak gerekmez. Çevirisi boş olan ve orijinali aynı olan satırlar
  artık "eşleşmedi" sayılmaz, proje sırasıyla doldurulur. Adayların çevirileri farklıysa hâlâ tahmin edilmez. Önizlemede
  bu yoldan değişen satır sayısı gösterilir.

## [0.68.1] — 2026-11-20 — Kontrol Et bulgu listesi düzeltmelerle güncellenir

### Düzeltildi
- **Kontrol Et bulgu listesi düzeltmelerle azalmıyordu:** liste yalnızca Kontrol Et'te yerinde düzenleme ya da
  "Düzelt" ile yenileniyordu; Çevir tablosunda düzenleme, Geri Al, bul-değiştir, makine çevirisi/redaksiyon ve
  içe aktarmadan sonra eski bulgular kalıyordu. Artık çeviri tablosunda değişen her satır (ve aynı orijinali
  paylaşan satırlar) Kontrol Et listesinde arka planda yeniden denetlenir; düzelen bulgu listeden ve sayaçtan
  düşer, Geri Al ile geri gelir.

## [0.68.0] — 2026-11-19 — Zamanlayıcı, yeni çeviri hizmetleri, küfür denetimi, bulgu dışa aktarma

### Eklendi
- **Eklenti çalışma günlüğü:** `eklenti-olustur` iskeletine `CALISMA_GUNLUGU.md` eklendi (şimdiki durum, sıradaki adım,
  yapılanlar, engeller ve çözümler, denenip işe yaramayanlar, açık sorular). Rehber, skill ve `AGENTS.md` ajanın bu
  dosyayı her adımdan sonra güncellemesini, işi devralan ajanın da önce onu okuyup kaldığı yerden sürdürmesini ister;
  kotası biten ajanın yerine geçen ajan işi baştan yapmaz. Günlük eklentinin onay parmak izine girmez: güncellemek
  eklentiyi yeniden onaylatmaz.
- **Zamanlayıcı:** Çeviri → "Zamanlayıcı…" (kısayol atanmamıştır) haftalık takvimde (günler × saatler; tıkla ya da
  sürükleyerek seç) belirlenen saatlerde **otomatik çeviri** ya da **redaksiyon** yaptırır. Yalnızca program ve proje
  açıkken, proje bir dosyaya kaydedilmişse çalışır. Çeviri yalnızca çevrilmemiş satırlara, redaksiyon yalnızca henüz
  redakte edilmemiş makine çevirilerine uygulanır. Zaman dilimi bitince iş güvenle durur (yapılanlar kaydedilir);
  başka iş sürüyorsa bitince başlar; bağlantı sorununda 15 dakika arayla dilim başına en çok 3 kez yeniden dener;
  anahtar yoksa bildirir. Hizmet, model ve adres zamanlayıcıda ayrı seçilir (varsayılan: Otomatik Çeviri'de son
  kullanılan); ayar projede saklanır, anahtar saklanmaz. Durum çubuğunda sonraki çalışma ("Zamanlayıcı: sonraki Pzt
  01:00") görünür; iş başlayınca ve bitince bildirim gelir.
- **Küfür / argo denetimi (Kontrol Et):** çocuklara yönelik oyunlarda çeviride Türkçe ağır küfür ve kaba argo çıkmasın
  diye **Araçlar → Küfür / Argo Denetimi** (projeye özgü; Kapalı, Yalnızca ağır küfür, Ağır küfür ve argo; varsayılan
  kapalı). Bulgu türü "Küfür / argo" bir uyarıdır, dışa aktarmayı engellemez, anlık denetim türlerinde açıksa orada da çalışır ve "Bulguyu
  yok say" ile susturulur. Elle yazılmış sözlük (`nxceviri/core/qa/data/kufur.txt`) sözcük kökü ve ek eşleşmesi yapar;
  masum sözcükler (sikke, götürmek, boks…) elenir. Yanlış işaretlenen sözcük için sağ tık → "Bu kelime argo değil"
  projenin izin listesine yazar. Orijinalde de kaba İngilizce ifade varsa ileti bunu söyler.
- **Kontrol Et bulgularını dışa aktarma:** Kontrol Et'te görünen (ya da seçili) bulgular satırlarıyla birlikte
  dış redaksiyon dosyası biçiminde (TXT ya da XLSX) dışa aktarılır; sütunlar `orijinal, çeviri, düzeltme, grup` ve en
  sonda salt okunur `bulgu` (satırın bütün bulguları tek hücrede). Bulgu listesinin sağ tık menüsünde
  "Bulguları dışa aktar…" ve Çeviri → Dış Redaksiyon altında "Kontrol Bulgularını Dosyaya Yaz…" (kısayol atanmamıştır).
  Düzeltilen dosya Çeviri → Dış Redaksiyon → "İçe Aktar" ile geri yüklenir;
  içe aktarma `bulgu` (ya da `bulgular`, `finding`, `issue`, `sorun`) sütununu okumaz, model sütunu korusa da
  bulgu metni düzeltmeye karışmaz. Bulgusu olmayan satırlar dosyaya girmez; hiç bulgu yoksa dosya yazılmaz, bunu
  söyleyen bir bildirim çıkar. Hazır model talimatı `bulgu` sütununun yalnızca bilgi olduğunu söyler.

- **Yeni çeviri hizmetleri:** Otomatik Çeviri penceresinde Ollama ve DeepL'in yanında **Claude** (Anthropic),
  **Gemini** (Google), **OpenAI uyumlu** hizmetler (OpenAI, OpenRouter, Groq, Mistral, DeepSeek, LM Studio ve özel
  sunucu adresi) ve **Google Translate** seçilebilir. Anahtar pencerede kaydedilir, her hizmet için ayrı olarak Windows
  Kimlik Bilgisi Yöneticisi'nde saklanır. **Modelleri Listele** hizmetin modellerini getirir; son adres ve model hizmet
  başına hatırlanır. Redaksiyon ve iş talimatı yapay zekâ hizmetlerinin hepsinde çalışır; Google Translate (DeepL gibi)
  talimat izleyemez. Terim önerisi de seçili yapay zekâ hizmetiyle yapılabilir.
- Hizmet `retry-after` ile beklemek istediğini bildirirse yeniden denemeden önce o kadar beklenir.

### Değişti
- **Font yaması: Türkçe harflerin işareti fontun kendisinden, her font türünde aynı sırayla alınır.** İ'nin noktası
  `i` → `ż ċ ė` → `ö` → nokta işaretinden; ş/Ş'nin çengeli `ç`/`Ç`'den (önceden TTF ve Switch fontlarında virgülden) →
  virgülden; ğ/Ğ'nin kavisi `ă`/`Ă` → `˘` → `ŭ`/`ŏ`'dan alınır, hiçbiri yoksa önceki gibi çizilir. TextMeshPro ve
  BMFont fontlarında kaynak harf hiç yoksa nokta ve çengel artık çizilerek eklenir (önceden eklenmiyordu).
- **Bilgi dosyası** her yamalanan font için işaretin nereden alındığını yazar: `bigtext (resources.assets): ı İ ş Ş ğ
  Ğ — ı: i'den nokta silindi, İ: i'nin noktası, ş: ç'nin çengeli, …, ğ: çizildi`. "çizildi" görülen harfe cihazda
  özellikle bakın.
- **TTF/OTF ve Switch sistem fontları:** eklenen harfler taban harfin harf aralığı (kerning) çiftlerini devralır
  (ş ← s, İ ← I, ğ ← g …); `kern` tablosu ve GPOS çift konumlandırması (glif ve sınıf çiftleri). İşaret fontun üst
  sınırını aşıyorsa bilgi dosyasında "oyunda kesilebilir" notu çıkar.
- Bağımlılık: `anthropic` (Claude için resmî Python kitaplığı, Apache-2.0); yalnızca Claude seçilince yüklenir.
- "Terim önerisi için Ollama gerekli" bildirimi "Terim önerisi için yapay zekâ modeli gerekli" oldu.

## [0.67.0] — 2026-11-18 — Fontla genişlik denetimi, Switch sistem fontları

### Eklendi
- **Sığdırma → Genişliği fontla denetle:** seçili kapsam (dosya, grup ya da tüm proje) için çevirinin ekrandaki
  genişliği oyunun fontuyla ölçülür ve kapsamdaki en geniş orijinalle (ya da satırın kendi orijinaliyle)
  karşılaştırılır; payı (varsayılan %15) aşan satır "Geniş satır" uyarısı alır, dışa aktarma engellenmez. Varsayılan
  kapalıdır ve karakter sınırı gerektirmez. Ölçüm fontu **Fontları Tara** ile kaydedilir (yalnızca harf
  genişlikleri); taranmadıysa yaklaşık tablo kullanılır ve sekmede bu söylenir. Çeviri panelinde sayacın yanında
  "Genişlik %112" göstergesi görünür.
- **Switch sistem fontları:** Kontrol Et → Fontları Tara ve `python -m nxceviri.arac font` artık oyunun
  `mesg/Font/*.bfttf.zs` / `*.bfotf.zs` fontlarını (SARC içindekiler dahil) "Switch sistem fontu" türüyle listeler;
  her font bir kez, modun değiştireceği dosyanın yoluyla görünür. Eksik harfler, yamayla eklenebilecekler ve
  genişlik ölçümü fontun kendisinden okunur. Font yaması açıksa dışa aktarma bu fontlara `ı İ ş Ş ğ Ğ` harflerini
  ekler, aynı başlık ve anahtarla yeniden paketleyip modda aynı yola yazar ve harflerin gerçekten eklendiğini yeniden
  açarak doğrular. Yalnızca ASCII taşıyan Çince/Korece fontlar dile özgü sayılır ve yamalanmaz. Bu oyunlarda daha önce
  "okunabilen font bulunamadı" görüldüyse fontları yeniden tarayın. (0.31.17'de anlatılan bağlantı kodda yoktu.)

### Düzeltildi
- **Font ve harfler** tablosunda font yamasının harf ekleyebildiği her font (ör. paket içindeki TTF) artık
  "Font yaması … harflerini ekler" önerisini gösterir. Önceden yalnızca TextMeshPro statik fontlarında böyleydi; paket
  içindeki TTF'ler, genel sonuç "font yamasıyla eklenebilir" derken "harf dönüştürme kullanın" diyordu.

## [0.66.0] — 2026-11-18 — Kontrol Et'te Grafik sekmesi, ana pencere bölündü

### Eklendi
- **Kontrol Et → Grafik sekmesi:** `orijinal/` ve `turkce/` klasörlerindeki resimler arka planda denetlenir (eksik,
  özgünle aynı, boyutu farklı, saydamlığı kaybolmuş, kenara değen yazı, adı yanlış ya da bozuk dosya) ve gözle
  karşılaştırılır: yan yana, üst üste (sürgüyle geçiş) ya da gidip gel (tıklama/Boşluk); Kılavuz özgün yazının alanını
  gösterir. Bakılan resim **Onayla** (`Ctrl+Enter`) ile işaretlenir; dosya değişince onay kendiliğinden kalkar. Sekme
  başlığı sorunlu resim sayısını gösterir. Klasöre resim kaydedilince liste kendiliğinden yenilenir. Resim çevirisini
  bilmeyen oyunlarda **Klasör Seç…** ile herhangi bir grafik klasörü karşılaştırılabilir (moda yerleşmez).

### Değişti
- **Ana pencere kodu bölündü (iç düzen):** güncelleme, yazım denetimi, terimler, font ve görseller, dış redaksiyon,
  geçmiş ve geri al, tarama ve arayüz kurulumu ayrı dosyalarda; ana pencere ~3.370 satırdan 1.798 satıra indi.
  Kullanıcının göreceği bir davranış değişmedi (TECH_DEBT 69 kapandı).

## [0.65.1] — 2026-11-18 — Açılışta titreme düzeltmesi

### Düzeltildi
- **Açılışta ekran titremesi:** ana pencere kurulurken kart başlıkları ve kenar çubuğu başlığı ebeveyne bağlanmadan
  görünür yapıldığı için 9-10 küçük boş pencere bir anlığına açılıp kapanıyordu. Artık yalnızca ana pencere açılır.

## [0.65.0] — 2026-11-17 — Eklenti arşiv kancası, dosya adından dil

### Eklendi
- **Eklenti arşiv kancası (`archive_formats`):** kullanıcı eklentisi oyunun kendi arşiv biçimini (okuma, üye listesi,
  dışa aktarmada yeniden kurma) kendi klasöründe taşıyabilir; tarama, okuma ve dışa aktarma yerleşik arşivlerle aynı
  noktalardan bunu kullanır. Dönen arşiv yeniden okunarak doğrulanır; doğrulanmazsa mod üretilmez. Eklentinin arşiv
  kodundaki beklenmeyen hata eklentinin adıyla bildirilir, tanıma hatası taramayı durdurmaz.
- **Dosya adından dil (`path_language`):** dili yalnızca dosya adında (ör. `_text_en`) taşıyan biçimlerde eklenti dili
  bildirir; kaynak dil listesi ve aktarma buna uyar.
- `dogrula` eklenti arşivlerinin üyelerini de sınar; `eklentiler` eklentinin arşiv biçimlerini listeler.

### Düzeltildi
- Güncelleme paketinin TitleID'siyle kayıtlı dosyalar dışa aktarmada "oyunda bulunamadı" hatası veriyordu; ana oyunun
  ağacına yazılır.

## [0.64.1] — 2026-11-17 — Eklenti kuralları, içe aktarma denetimi, turkce/ klasörü

### Eklendi
- **Eklenti içe aktarma denetimi:** kullanıcı eklentisinin ana koddan kullandığı modüller izin listesine göre
  denetlenir (kod çalıştırılmadan). İzinsiz ya da bu sürümde olmayan modül `dogrula`'da başarısızlıktır, `eklentiler`
  çıktısında ve yükleme hatasında açıklanır. Eklenti birden çok dosyadan oluşabilir (kendi modülleri).

### Değişti
- **Grafik klasörü:** Türkçe resimler `grafik_temizleme/turkce/` klasörüne konur; eski `temiz/` klasörü `turkce/`
  yokken okunmaya devam eder.
- **Ajan kuralları:** yeni oyunda bütün kod tek eklentide durur, ana koda yazılmaz; teslim mazeretsizdir; bütün metin
  dosyaları kapsanır ya da gerekçelendirilir; varsayılan yalnızca İngilizce; font önce yamalanır, harf dönüştürme son
  çare; resimdeki yazılar her oyunda bildirilir. Rehberler, skill'ler ve hazır istemler buna göre güncellendi.
- Uygulama içi yardım ve belgeler 0.64.0 özellikleriyle güncellendi.

### Düzeltildi
- `dogrula` kullanıcı eklentilerini yüklemiyordu; yalnızca yerleşik eklentileri sınıyordu.

## [0.64.0] — 2026-11-17 — Kalan işler: kod çiftleri, sağlayıcı kaydı, pano eksikleri, görsel cila

### Eklendi
- **Aç/kapa kod çiftleri taşınabilir:** biçim eklentisi bildirdiğinde (`paired_code`) kalın, renk gibi etiket
  çiftleri iç içelik bozulmadan cümlede bütün olarak yer değiştirebilir; satır hatalı değil uyarıdır ve dışa
  aktarılır. Çaprazlama, eksik/fazla kod her zaman hatadır. Unity, Unreal, MSBT ve birkaç oyun biçimi bildirir.
- **Unreal çoğul ifadeleri:** `{N}|plural(one=…,other=…)` ifadesinin dalları çevrilebilir; Unity Smart String çoğul
  ifadesinin (`{0:plural:…|…}`) dalları da.
- **Satırı kim çevirdi:** makine çevirisi sağlayıcı ve modeli kaydeder (proje şeması 7, eski projeler yedek alınarak
  kendiliğinden geçer); Çevir'de Durum ipucunda "Çeviren: …" görünür.
- **I2 dilleri** Metinleri Tara'daki kaynak dil listesinde görünür.
- **Beş adımda çeviri** kartı boş Oyunu Ekle ekranında; adım listesinde klavye odak halkası; bildirim kartı ve
  düzenleme paneli kısa solmayla açılır.
- Riskli düzeltme türleri birden çok satıra uygulanmadan önce onay istenir.
- **Satır sonu yasak kuralı:** satır sonu kabul etmeyen biçimde (Unity dil sütunlu TSV) çeviriye satır sonu girerse
  Kontrol Et hata verir, satır dışa aktarılmaz.

### Değişti
- **Dışa aktarma satır bazlı:** biçimin kabul etmediği bir satır artık bütün dosyanın yazılmasını engellemez; o satır
  orijinal kalır, bildirimde ve bilgi dosyasında listelenir. Saklı kaynağı oyun dosyasıyla uyuşmayan (eski sürümde
  taranmış) satırlar da yazılmaz, "Metinleri Tara ile yeniden tarayın" denir.
- "Hata veya uyarılı" süzgeci büyük projede arayüzü dondurmaz (denetim arka planda).
- Yazım penceresi tarama sürerken bekleme ekranı gösterir.
- Kontrol Et'te yok sayılan bulgu Çevir'den de hemen kalkar; Durdur değişen satırların eski bulgularını getirmez;
  "Tüm bulgular" bilgi önerilerinin sayılmadığını söyler.
- Türkçe harf onarımı yaygın yazım hatalarını (simdi → şimdi gibi) sözlükte geçse de onarır; terim denetimi uzun ek
  zincirlerini tanır; Ollama belirteç tahmini Japonca/Çince/Korece için daha doğru; CRILAYLA açma ~3 kat hızlı.
- Arayüz aralık ve köşe ölçüsü tek ölçekte toplandı. Ana pencere kodu Kontrol Et, Dışa Aktar, proje ve makine
  işleri denetleyicilerine bölündü (davranış aynı).
- Proje şeması 7: bu sürümde açılan proje eski sürümlerde açılmaz (yanında `.bak` yedeği kalır).

### Düzeltildi
- Sorunlar'da iş sürerken yerinde düzenlenen metin kaybolmaz; iş bitince yazılır.
- Yazım taraması sürerken proje değişirse eski projenin sözcükleri yeni projeye karışıyordu.
- Küçük pencerede bekleme ekranının alt yazısı ortalanır.

## [0.63.0] — 2026-11-17 — Kontrol Et: bekleme ekranı, doğru yazımı seçme, bulguyu yok sayma

### Eklendi
- **Denetim sürerken bekleme ekranı:** liste alanında maskot, gerçek ilerleme yüzdesi ve kaç satırın denetlendiği
  görünür; sayaçlar denetim bitene dek "—" gösterir. Denetle düğmesi denetim sürerken **Durdur** olur; durdurulunca
  önceki bulgular geri gelir. Düzelt sonrası yeniden denetim de aynı ekranı kullanır.
- **Doğru yazımı seçme:** "Türkçe harf eksik" bulgusunda sözlük birden çok yazım bulduğunda (ör. hasarın / haşarın)
  sağ tık → **Şununla düzelt** seçenekleri sunar; seçilen yazım sözcüğün geçtiği bütün satırlara tek işte uygulanır
  (Geri Al tek adım, onaylı satır onaylı kalır).
- **Bulguyu yok say:** hata olmayan bulgu sağ tıkla listeden çıkarılır; kalıcıdır, çeviri değişirse yeniden
  denetlenir. Sol listenin sonundaki **Yok sayılanlar** girişinden geri alınır. Oyunu bozabilecek hatalar
  yok sayılamaz.

### Değişti
- "Bu türdeki tümünü düzelt" artık türü ve satır sayısını söyler: Tüm "Türkçe harf eksik" bulgularını düzelt
  (N satır). Kendiliğinden düzeltilemeyen bulguda düzelt seçenekleri çıkmaz.
- Tireli sözcüklerde Türkçe harf denetimi parçalara ayrı bakar (orijinalde geçen parçaya dokunulmaz).

### Düzeltildi
- Düzelt hiçbir satırı düzeltemediğinde bildirim kendisiyle çelişiyordu; artık ne yapmanız gerektiğini söyler.

## [0.62.0] — 2026-11-17 — Düzelt gerçekten düzeltir, yazım önerisi, kod sırası uyarısı

### Değişti
- **Kontrol Et → Düzelt onaylı satırları da düzeltir; satır onaylı kalır.** Önceden onaylı satırlar atlanıyordu;
  bütün satırları onaylı bir projede düğme neredeyse hiçbir şey yapmıyordu. Makine çevirisi onaylı satıra yine
  yazmaz.
- **Düzeltme çubuğundaki sayı gerçektir:** düğmenin değiştireceği satır sayısını gösterir; düzeltilemeyen satır
  varsa ayrıca söyler, hiçbiri düzelmiyorsa düğme görünmez. Sonuç iletisi kaç satırın düzeldiğini ve kaçına elle
  bakmanız gerektiğini yazar.
- **Düzelt artık donmuyor:** tüm projeyi yeniden denetlemek yerine yalnızca bulgulu satırlara bakar; çok satırda
  iş arka planda sürer. Büyük bir projede tek düzeltme 20 saniyeden 0,3 saniyeye indi.
- **Kod sırası:** biçim izin veriyorsa tek başına duran simge ve adlı değişkenler (`{0}`, `{name}`) cümlede yer
  değiştirebilir; satır hatalı sayılmaz, "Kod sırası" uyarısı verilir ve dışa aktarılır. Eksik, fazla ya da yeri
  değişen öteki kodlar (konumsal `%s`, aç/kapa çiftleri, satır sonları) hata olmaya devam eder.

### Eklendi
- **Yazım Denetimi doğru yazımı önerir** (çevrimdışı): önce Türkçe harf hataları (ı/i, ş/s, ğ/g, ü/u, ö/o, ç/c),
  yoksa çift basılmış ya da ters yazılmış harf. Yeni Öneri sütunu; seçili sözcükte öneri düğmeleri; tek önerisi
  olan sözcükte değiştirme kutusu dolu gelir.
- **Tek önerisi olanları düzelt:** harf hatasıyla tek önerisi olan sözcükleri, listeyi gösterip onayınızı aldıktan
  sonra tek işte düzeltir (Geri Al hepsini geri alır). Öneriler sözlükte olmayan ek ve özel adlarda yanılabilir;
  önce listeye bakın.

### Düzeltildi
- Yazım penceresinde "Hepsini Şununla Değiştir" birkaç saniye donuyordu; artık yalnızca sözcüğün geçtiği satırlara
  bakar (0,3 saniye).

## [0.61.0] — 2026-11-16 — Yinele, kontrol kodlarını klavyeden ekleme

### Eklendi
- **Yinele (Ctrl+Y):** Düzen menüsünde Geri Al'ın altında. Geri alınan son işlemi metni, durumu ve açıklamasıyla
  aynen geri getirir; çok partili makine çevirisi gibi toplu işler tek adımda döner. Yeni bir düzenleme yinele
  listesini boşaltır. Liste oturumluktur: uygulama kapanınca ya da yeniden taramada sıfırlanır.
- **Kontrol kodunu klavyeden ekleme (Ctrl+1 … Ctrl+9):** satırın o numaralı kodunu imlecin olduğu yere ekler;
  seçili metin varsa onun yerine geçer. Düzenleme panelinin çeviri kutusunda ve hücre yerinde düzenlenirken
  çalışır. Tabloda tek satır seçiliyken (düzenleme kapalı) panele odaklanıp kodu oraya ekler; panel gizliyse,
  çoklu seçimde ve grup başlığında hiçbir şey eklemez. Satırda o numaralı kod yoksa metin değişmez, durum
  çubuğunda bildirilir. Kod düğmelerinin ipucu kısayolu gösterir. Tuşlar Ayarlar'dan değiştirilebilir
  ("Kod 1 Ekle" … "Kod 9 Ekle").

### Değişti
- **Sayfa geçişi kısayolları Alt+1 … Alt+5 oldu** (önceden Ctrl+1 … Ctrl+5). Ayarlar'da kendi atadığınız tuşlar
  korunur; başka bir komuta elle Ctrl+1…9 atadıysanız Ayarlar çakışmayı gösterir.

## [0.60.0] — 2026-11-16 — Adlar biçim adlarına geçti; ek çeviri verisi paketten çıktı

### Değişti
- **Oyun ve firma adları kaldırıldı.** Arayüzde, yardımda, belgelerde ve kodda biçimler artık oyun adıyla değil
  dosya biçimi ve motor adıyla anılır: Metinleri Tara'daki tür ve motor etiketleri ("PSB metni", "NNI metni
  (XSO/XML)", "LIN/PAK metni", "LMS (MSBT)" gibi), eklenti adları ve hata iletileri değişti.
- **Eski projeler aynen açılır.** Proje dosyası dönüştürülmez; eski biçim kimlikleri okunurken tanınır. Proje eski
  sürümle de açılabilir (yeni sürümde yeniden taranırsa eski sürüm tür adlarını ham hâliyle gösterir).
- **Uyumluluk belgesi** oyun listesi yerine motor ve biçim tablosudur (`docs/uyumluluk.md`); oyun adı taşıyan biçim
  notları biçim adıyla yeniden adlandırıldı.
- **Gruplama düğmesi (Çevir)** süzgeç şeridinden ayrıldı; sağda, Otomatik Çeviri'nin solunda durur.
- **Ortam değişkenleri:** `NXCEVIRI_FSD_GRAFIK` ve `NXCEVIRI_NNI_GRAFIK`; eski adlar da okunmaya devam eder.
- **Anahtar desenli kurallar** (sığdırma sınırları ve makine çevirisinin "grup ya da anahtar deseni" kapsamı):
  bağlamın son parçası yalnızca koleksiyonlu biçimlerde (Unity, Unreal) anahtar adı sayılır; diğer biçimlerde
  desen yalnızca satır anahtarına ve gruba bakar.

### Kaldırıldı
- **Paketle gelen hazır çeviri verisi** (`.fsd`/`.msg` biçimli oyunun resim üzeri yazıları, program içi
  açıklamaları ve menü sözcükleri). Özellik duruyor ama veriyi sizin grafik klasörünüzdeki iki isteğe bağlı
  dosyadan okur: `resim_yazilari.json` ve `aciklamalar.json` (biçim: `docs/formats/fsd-msg.md`). Dosya yoksa o
  yazılar çevrilmeden kalır ve mod klasöründeki bilgi dosyasına not düşülür; dosya bozuksa dışa aktarma hiçbir
  şey yazmadan, neyin bozuk olduğunu söyleyerek durur.
- Belgeler arasındaki oyuna ait ek çeviri dosyaları.

### Düzeltildi
- Çeviri tablosunda arama vurgusu ile durum hücresi aynı iç numarayı paylaşıyordu (görünür bir hata yoktu).

### Geliştiriciler için
- Yeniden adlandırılan modüller: `core/formats/{wadlin,fsdmsg,pakyc,nnitext,psbtext}`, `core/archives/psb_archive.py`,
  `core/fontpatch/{fsdmsg*,nni_*}.py`, `core/formats/unity/serializeref.py`. Bu modülleri içe aktaran kullanıcı
  eklentileri yeni adları kullanmalıdır (uyumluluk katmanı yok).
- Süre testleri en iyi ölçüme bakar (`tests/perf.py`); sıraya bağlı bir test hatası giderildi.

## [0.59.0] — 2026-11-16 — Çevir: gruplu görünüm, simgeli durum süzgeci

### Eklendi
- **Gruplu görünüm (Çevir):** araç çubuğundaki simgeyle ya da Görünüm → Gruplu Görünüm ile açılır. Satırlar dosya
  ya da koleksiyon başlıkları altında toplanır; başlıkta satır sayısı, bilinen sorun varsa uyarı simgesi ve ilerleme
  çubuğu görünür. Başlığa tıklayınca grup katlanır. Varsayılan kapalıdır, tercih hatırlanır; tek gruplu projede
  düğme görünmez.
- **Durum süzgeci simge düğmeleri (Çevir):** açılır kutu yerine tek tıklık simgeler (çevrilmedi, makine, redakte,
  onaylandı, hatalı, uyarılı); her birinde satır sayısı, açıklama ipucunda.

### Değişti
- **"Tümü" düğmesi** arama ya da süzgeç varken "görünen / toplam" yazar; basınca arama ve bütün süzgeçler kalkar.
  Ayrı "Süzgeç etkin · Temizle" yazısı kaldırıldı.
- **Arama** Türkçe harflerde büyük/küçük ayırmaz (I, ı, İ, i birbirini bulur).
- **Gruplar:** koleksiyon adı yalnızca Unity ve Unreal oyunlarında grup sayılır; diğer biçimlerde grup dosya adıdır.
  Bazı projelerde (örneğin tek "grup" görünen ya da yüzlerce anlamsız gruba bölünenlerde) grup listesi değişir.
  Bu projelerde eski grup adıyla kaydedilmiş gruba özel sığdırma sınırları artık uymaz; yeniden tanımlanmalıdır.
  TXT/XLSX dışa aktarımındaki grup sütunu da dosya adını yazar.

### Düzeltildi
- Makine ya da Redakte süzgeci seçiliyken son satır düzenlenince süzgecin kendiliğinden "Tümü"ne dönmesi.

## [0.58.3] — 2026-11-15 — Eklenti onayı, yeni kaydetme sorusu, son projeler kartı

### Eklendi
- **Eklenti onayı:** eklenti klasörüne yeni konmuş ya da içeriği değişmiş bir eklenti, siz onaylamadan çalıştırılmaz.
  Uygulama açılışta sorar ("Yükle" / "Şimdi Değil"); bekleyenler Eklentiler penceresinde "Onay bekliyor" olarak
  görünür ve oradan "Onayla ve Yükle" ile açılır. Eklentiler penceresinden kurulan eklenti onaylı sayılır.
  Güncellemeden sonraki ilk açılışta mevcut eklentileriniz bir kez sorulur.
- **Oyunu Ekle:** ekran boşken "Son projeler" kartı; tıklayınca proje açılır.

### Değişti
- **Kaydedilmemiş değişiklik sorusu** artık "Çıkmadan önce kaydedilsin mi?" diye sorar: Evet (varsayılan, kaydeder),
  Hayır (kaydetmeden devam eder), İptal (projeye döner).

### Kaldırıldı
- Tek oyuna özel SD kart denetim betiği (`sd_kontrol.py`, `SD Kontrol.bat`).

### Güvenlik
- Eklentiyle birlikte gelen derlenmiş önbellek (`__pycache__`) yüklemeden önce silinir; onaylanan kaynak kod dışında
  bir dosya çalışamaz.

## [0.58.2] — 2026-11-15 — Görsel düzenlemeler: sekmeler, başlık hizası, durum çubuğu etiketleri

### Değişti
- **Kontrol Et sekmeleri** Windows sekmesi yerine düz, yuvarlak köşeli; seçili sekme dolgulu.
- **Tablo başlıkları** içerikle aynı hizada: metin sütunlarında sola, sayı sütunlarında sağa.
- **Durum çubuğu** simgelerinin yanında kısa yazılar: "Anahtarlar", "12.345 satır", "%40 çevrildi", "3 hatalı".
  Çubuk darsa bu ekler birlikte düşer; yarım sözcük kalmaz.
- **Metinleri Tara:** dar pencerede Tür, Ayrıntı ve Dil sütunları kırpılmaz, dosya yolu ortadan kısalır (tam yol
  ipucunda). Motor tahmininin teknik kanıtları varsayılan olarak gizli; "Ayrıntılar" ile açılır.
- **Dışa Aktar:** hedef satırı klasör yapısı yerine ne yapılacağını söyler ("atmosphere klasörünü SD kartın köküne
  kopyalayın"); klasör yapısı ipucunda.

### Düzeltildi
- Koyu temada tabloların dönüşümlü satır zemini neredeyse ayırt edilmiyordu; belirginleştirildi.

## [0.58.1] — 2026-11-14 — Sorunlar'da sıralama ve kod çipleri; Türkçe terim karşılaştırması

### Eklendi
- **Sorunlar listesinde sıralama:** sağ tık → "Sırala": önem sırası (varsayılan), satır numarası, bulguya göre (aynı
  terimin bulguları yan yana), dosyaya göre. Seçim hatırlanır.
- **Açıklama ipuçları (Dışa Aktar, Kontrol Et):** hedef seçenekleri modun nereye kopyalanacağını söyler; mod adı,
  konum, `<TitleID>`, font tarama, harf dönüştürme seçenekleri, Denetle ve sığdırma alanları üzerine gelince açıklanır.

### Değişti
- Sorunlar satırında kontrol kodları düz `⟦n⟧` yerine çeviri tablosundaki gibi renkli çip olarak çizilir.

### Düzeltildi
- **Terim denetimi Türkçe büyük/küçük harfi yanlış karşılaştırıyordu:** sözlükte "Fırlatma" varken çeviride
  "FIRLATMA" yazınca (I → i) terim bulunamıyor ve haksız "Terminolojide … çeviride yok" bulgusu çıkıyordu. Denetim ve
  otomatik düzeltme artık Türkçe kurallarıyla karşılaştırır.

## [0.58.0] — 2026-11-14 — Sorunlar ekranı yeniden kuruldu; Metinleri Tara'da dosya seçimi

### Eklendi
- **Metinleri Tara'da dosya seçimi:** tabloda "Aktar" onay kutusu ve "Dil" sütunu; yalnızca işaretli dosyalar çeviri
  tablosuna aktarılır. Seçili kaynak dilde olmayan dosyaların kutusu devre dışıdır. "Görünenleri seç" ve "Görünenlerin
  seçimini kaldır" bağlantıları; alttaki sayaç kaç dosyanın aktarılacağını söyler.
- **Dili anlaşılamayan dosyalar için uyarı:** birden çok dosyanın dili anlaşılamazsa uyarı şeridi çıkar ve "Yalnızca
  bunları göster" ile süzülür; istenmeyenlerin işareti kaldırılır (çok dilli, ağır projelerin önüne geçer).
- **Kaldırma onayı:** zaten aktarılmış projede seçim dışında kalan dosyalar kaldırılmadan önce, silinecek çevrilmiş
  satır sayısıyla sorulur; varsayılan "Vazgeç". Yeniden taramada varsayılan seçim projedeki dosyalardır.
- **Açıklama ipuçları (Metinleri Tara):** "güven: Yüksek", "Kanıtlar", sayı kartları ve tablo başlıkları üzerine
  gelince ne anlama geldiğini söyler.

### Değişti
- **Kontrol Et → Sorunlar yeniden kuruldu.** Çip bulutu yerine solda önem sırasına göre gruplu tür listesi (Oyunu
  bozabilir, Ekrana sığmayabilir, Dil ve tutarlılık, Küçük düzeltmeler). Bulgular tablo yerine üç satırlık liste:
  açıklama ve satır numarası, soluk orijinal, çeviri; sütun ve kırpılma yok.
- **Düzeltme çubuğu:** sağdaki "Düzeltmeler" paneli kalktı. Listenin üstünde, yalnızca düzeltilebilir bulgu varken
  görünen tek satır: solda seçilen tür ya da listede seçilen satırlar neyin düzeltileceğini belirler. "Tüm bulgular"da
  yalnızca güvenli türler düzeltilir; riskli türler ("Türkçe harf eksik" gibi) türü ya da satırı açıkça seçilince ve
  uyarıyla düzeltilir.
- Denetimden sonra "Denetle" düğmesi ikincil "Yeniden Denetle" olur; ekranda tek ana eylem kalır.

### Düzeltildi
- Sorunlar'da seçili satırda önem simgesinin yanında çizilen boş kutu.

### Kaldırıldı
- Sorunlar'da başlığa tıklayarak sıralama ve sütun genişliğini hatırlama (liste artık önem, tür, satır numarası
  sırasındadır); düzeltme türlerinin onay kutuları ve "işaretli tür" tercihinin saklanması.

Yeni ekranlar örnek veriyle, uygulama ekrana gösterilmeden görüntülendi; gerçek pencerede ve gerçek oyunla ürün
sahibinin denetimi bekleniyor.

## [0.57.2] — 2026-11-14 — Görsel düzeltmeler: oklar, kırpılan sütunlar, tek kaydırma, kenar çubuğu

### Düzeltildi
- **Sayı kutuları ve açılır listeler:** ok düğmeleri boş kutu olarak görünüyordu; artık ince oklarla çiziliyor.
- **Seçenek düğmeleri:** seçili seçenek gri kalıyordu (ör. Dışa Aktar → Hedef); artık onay kutuları gibi vurgu renginde.
- **Kontrol Et → Sığdırma:** "Grup ve anahtar sınırları" tablosunun başlıkları kırpılmıyor, tablo kalan yüksekliği
  dolduruyor; "Sığdırma kapalı" bilgisi iki satırda yinelenmiyor.
- **Kontrol Et → Sorunlar:** "Önem" sütunu yalnızca simge (adı ipucunda); "Tür" sütunu artık kırpılmadan okunuyor.
- **Kontrol Et → Font ve harfler:** "Ne yapılabilir" sütunu kalan genişliği alıyor; uzun dosya adı ortadan kısalıyor,
  tam metin ipucunda.
- **Metinleri Tara:** sayfa ve tablo ayrı ayrı kayıyordu (iki kaydırma çubuğu); artık yalnızca tablo kayar ve tablo
  kartı pencereye tam sığar.
- Bu üç tabloda sütun başlıkları içerikle aynı hizada (metin sola, sayı sağa).

### Değişti
- **Kenar çubuğu:** adım listesinin çevresindeki mavi odak çerçevesi kaldırıldı; seçili adımın vurgusu yeterli.

Görüntüler uygulama ekrana gösterilmeden betikle alındı; Sorunlar ve Font tablolarının dolu hâli örnek veriyle
görüntülendi. Gerçek pencerede ürün sahibinin denetimi bekleniyor.

## [0.57.1] — 2026-11-14 — Denetim düzeltmeleri, anlaşılır metinler, font adımı, anında sığdırma denetimi

### Eklendi
- **Sığdırma ayarı anında denetlenir:** Kontrol Et → Sığdırma'da bir ayar değişince (proje daha önce denetlendiyse)
  denetim kendiliğinden yenilenir; sekmede "Bu ayarla N satır taşıyor — Göster" özeti görünür. Sorunlar sekmesine
  dönüp denetimi elle yeniden çalıştırmak gerekmez.
- **`font` aracı:** `python -m nxceviri.arac font <oyun…>` oyunun fontlarındaki eksik Türkçe harfleri ve ne
  yapılabileceğini (hepsi var / font yaması / harf dönüştürme) söyler; arayüzdeki Fontları Tara ile aynı sonucu verir.
- **Rehberlerde zorunlu font adımı:** yeni oyun ve eklenti rehberleri, skill'ler ve istem kartları metin ayıklamanın
  ardından font durumunu belirlemeyi ve raporlamayı ister; ajan fontu ayrıca istenmeden çözer.

### Düzeltildi
- **Kurtarma kopyası:** kaydedilmemiş proje kurtarılırken yeni kurtarma kopyası yazılamazsa (disk dolu) eski kopya
  artık silinmez; diskte her zaman bir kopya kalır.
- **Panelde yazılan metin kaybolmaz:** proje dosyasına yazılamayan metin varken pencere kapanmaz ve başka projeye
  geçilmez; metin ve hata panelde kalır.
- **Farklı Kaydet:** yeni dosya yazılıp açılamazsa proje eski dosyasıyla çalışmayı sürdürür (önceden proje
  kullanılamaz hâle geliyordu).
- Açılamayan (bozuk ya da yabancı) proje dosyası artık kilitli kalmaz; yazım hatasında asıl hata iletisi örtülmez.
- **Dışa aktarma:** eski modun üzerine yazma yarıda kesilirse (çökme, elektrik kesintisi) eski mod gizli bir yedek
  klasöründe kalıyordu; bir sonraki dışa aktarmada kendiliğinden geri konur, artık yedekler temizlenir.
- **Kapatma:** arka plan işleri artık "kaydet / vazgeç" sorularından sonra iptal edilir ve pencere beklemeden önce
  gizlenir; güncelleme denetimi sürerken pencere "yanıt vermiyor" görünmez. Vazgeçilirse hiçbir iş iptal edilmez.
- Bildirim kartı açıkken tema değişince kart eski renklerde kalıyordu.
- **Oyun simgesi karakterleri:** oyuna özel simge karakterleri (ör. düğme simgeleri) tabloda ve düzenleme panelinde
  ilgisiz şekillerle çizilip yandaki harfleri örtüyordu; artık tabloda nötr bir ★ işareti, panelde nötr bir kutu
  olarak görünür. Metnin kendisi değişmez.
- Eski sürümle kaydedilmiş proje açılırken yedek alınamazsa anlaşılır bir hata verilir ve proje değiştirilmez; var
  olan `.nxproj.bak` yedeğinin üzerine yazılmaz.
- Onay kutusundaki tik simgesinin geçici dosyası bozulursa kendiliğinden onarılır.

### Değişti
- **Klavye odağı görünür:** düğmeler, giriş alanları, onay kutuları ve adım listesi Tab ile gezerken kenarlık
  rengiyle belli olur.
- **Kontrast:** açık temada vurgu mavisi ve başarı yeşili hafifçe koyulaştı; bilgi rozetinin metni olağan metin
  renginde (WCAG AA 4,5:1).
- **Ekran okuyucu:** yalnızca simgeden oluşan düğmeler (kenar çubuğu, önceki/sonraki satır, Bul ve Değiştir araçları,
  bildirim zili, kapat) artık adlarıyla okunur.
- **Anlaşılır metinler:** menülerde ve iletilerde teknik terimler sadeleşti: "Log" → "hata kaydı", "Önbellek" →
  "geçici dosyalar", "istem" → "talimat", "TitleID" → "Oyun kimliği (TitleID)", "Tüm RomFS'i Çıkar…" → "Oyunun Tüm
  Dosyalarını Çıkar…", "Metin Adaylarını Çıkar…" → "Olası Metin Dosyalarını Çıkar…"; hata iletilerinde iç biçim adları
  (NCA, RomFS, SARC…) yerine "oyun dosyası", "güncelleme dosyası", "arşiv".

### Kaldırıldı
- Depo kökündeki kullanılmayan `blocks.json`.

Gerçek pencerede odak, kontrast ve oyun simgesi karakterleri denendi; kapatma, bildirim kartı, ekran okuyucu adları,
anında sığdırma denetimi ve yeni metinler ekranda denenmedi. `font` aracı gerçek bir oyunda çalıştırıldı.

## [0.57.0] — 2026-11-13 — Toplu düzeltmeler: bildirimler, Ollama, kontrol kodu ve Türkçe harf onarımı

### Eklendi
- **Kontrol kodu zarfı onarımı.** Orijinal baştan sona tek bir renk/biçim çiftiyse (`⟦1⟧metin⟦2⟧`) ve çeviride bu
  kodlar yoksa, Düzeltmeler çeviriyi aynı çiftle sarar; yalnızca kapanış eksikse sona ekler. Yarım yazılmış yer
  tutucular (`[1]`, `{{1}}`, `⟨ 1 ⟩`) de düzelir. Hatalı satırlarda da çalışır. Kod metnin yalnızca bir bölümünü
  kaplıyorsa hangi sözcüklerin kapsanacağını yalnızca insan bilebilir: bu satırlar "Elle düzeltilmeli" diye bildirilir.
- **"Türkçe harf eksik" denetimi.** ASCII'ye çevrilmiş sözcükler (`Iste`, `tesekkur`) yazım sözlüğüyle onarılır
  (`İşte`, `teşekkür`); büyük/küçük harf korunur, soru eki ünlü uyumuna sokulur. Sözlükte birden çok karşılığı olan
  sözcüklere (`cok` → çok/çök) dokunulmaz, "İnceleme gerekli" diye bildirilir. Riskli düzeltme olduğu için varsayılan
  olarak seçili gelmez; yalnızca Kontrol Et'ten sonra görünür.
- **Kopyalanan sözcükleri işaretleme ayarı:** orijinalden aynen kopyalanan sözcükler isteğe bağlı olarak yazım
  denetiminde işaretlenir.
- **Bildirim kartları kendiliğinden kaybolur;** süre Ayarlar → Bildirimler'den ayarlanır.

### Değişti
- **Ollama takılan satırda durmaz:** yanıtı kesilen, sürekli tekrar eden ya da okunamayan satır atlanır, iş sürer;
  atlanan satırlar iş sonunda raporlanır. `repeat_penalty` 1,1.
- "Denetim bitti" bildirimi hata değil bilgi düzeyinde.
- Menülerde kısayollar Ctrl/Shift ile gösterilir.

### Düzeltildi
- Proje değişince Kontrol Et sayfası eski projenin sonuçlarını göstermeye devam ediyordu; artık sıfırlanır.
- Satıra git, satırı tam görünür olacak şekilde kaydırır.
- 60 bin satırlık tabloda arama yazarken donma (arama artık yazmayı bitirince çalışır).

## [0.56.0] — 2026-11-12 — Kenar çubuğu: yay animasyonu ve görünür düğme

### Eklendi
- **Kenar çubuğunda görünür daralt/genişlet düğmesi** (sol altta). Yalnızca menüden (Görünüm → Kenar Çubuğu) ve
  `Ctrl+Alt+S`'den yapılabiliyordu. Düğme daralmış hâlde de görünür; ipucu o an ne yapacağını ve kısayolunu söyler.
- **Yay animasyonu** (designbookmark.com "Sidebar collapse"): daralma/açılma artık sabit süreli doğrusal geçiş yerine
  yayla yapılıyor. Çözücü sitenin `motion.js`indeki yarı örtük Euler çözücüsünün birebir taşınmasıdır (kütle 1, 4 alt adım,
  kare başına en çok 1/30 s); yay değerleri `tokens.css`ten (`--spring-soft`: sertlik 260, sönüm 24). Açılırken hedefi
  hafif aşıp döner; daralırken simge genişliğinin altına inilmez. Windows "animasyonları azalt" açıksa anında olur.
- Sitenin kenar çubuğuna özel dosyaları (genişlikler, etiket solması) okunamadığı için yalnızca genişlik yayla
  hareket eder; etiket/simge sırası ve gecikmeleri bu sürümde yok.

## [0.55.5] — 2026-11-12 — Çeviri başlarken çökme (asıl neden)

### Düzeltildi
- **Çeviri başlarken program kapanıyordu (DeepL ve Ollama).** 0.55.4'te eklenen çökme günlüğü nedeni gösterdi: her
  iki çökmede de uygulama Python'un **çöp toplayıcısı** çalışırken sonlanmış ("Garbage-collecting", ardından abort ve
  erişim ihlali); toplayıcı rastgele bir satırda (ör. satırlar okunurken) tetiklenip içindeki Qt nesnelerini o anda
  yok ediyordu. Artık otomatik toplama kapalı; aynı kurallarla, ana olay döngüsünden güvenli bir noktada yapılıyor.
- Biten arka plan işleri (iş parçacıkları) durmaları beklenmeden bırakılıyordu; artık önce bekleniyor.
- **Otomatik Çeviri penceresi** her açılışta silinmeyip bellekte kalıyordu; artık kapanınca siliniyor.

## [0.55.4] — 2026-11-10 — Çeviri sırasında çökme

### Düzeltildi
- **Ollama ile çevirirken program kapanıyordu** (Windows hata kaydı: `ucrtbase.dll`, `abort`, 0xC0000409). Dump'ta
  çöken iş parçacığı Qt olay dağıtımı ve Python yuvası içindeydi. 0.55.0'da eklenen, uygulamadaki her tuş/fare olayında
  Python'a giren olay süzgeci (maskotun uyuması için) kaldırıldı; uyku artık sistemin boşta süresine (`GetLastInputInfo`)
  5 saniyede bir bakılarak yapılıyor. **Kesin neden henüz doğrulanmadı**: aşağıdaki çökme günlüğü bir sonraki çökmede
  hangi kodda olduğunu gösterecek.

### Eklendi
- **Çökme günlüğü** (`%LOCALAPPDATA%/NXCeviri/logs/cokme.log`): uygulama sert çökerse tüm iş parçacıklarının Python
  yığını bu dosyaya yazılır (`faulthandler`). Pencereli `.exe`de başka hiçbir çıktı yoktur; dosya olmadan çökmenin
  nerede olduğu bilinemiyordu. Normal kapanışta dosya kapatılır.

## [0.55.3] — 2026-11-10 — Yardım konuları pakete girdi

### Düzeltildi
- **Yardım (F1) konuları sürüm paketinde yoktu:** konu dosyaları paket verisi olarak bildirilmediği için `.exe`de yalnızca Kısayollar konusu görünüyordu (kaynak koddan çalışırken sorun yoktu). `pyproject.toml` paket verisine eklendi; her veri dosyasının bildirildiğini denetleyen test eklendi.

## [0.55.2] — 2026-11-10 — Çevir sayfa başlığı geri geldi

### Düzeltildi
- 0.55.1'de istenmediği hâlde kaldırılan **Çevir sayfa başlığı** (ikon ve açıklama) geri kondu. Yalnızca "Çeviri tablosu" kart başlığı kaldırılmış kalır.

## [0.55.1] — 2026-11-09 — Çeviriye karışan kod, arama, uyarılar

### Düzeltildi
- **Modelin çeviriye anahtar adı eklemesi** (ör. çevirinin sonuna `/(ursa_desc)`): oyunun CSV dosyasında satırı ikiye
  bölüyor, oyun yerelleştirme dosyasını okuyamayınca bütün metinleri bırakıp ham anahtarları gösteriyordu. Üç katmanlı
  savunma: (1) model artık anahtar adını kod olarak değil sözcük ipucu olarak alıyor ("ursa_desc" → "ursa desc");
  (2) orijinalde olmayan anahtar benzeri ifade ya da fazladan satır sonu içeren çeviri **Şüpheli çeviri** sayılır ve
  toplu çeviride model bu sorun söylenerek yeniden istenir; (3) **dışa aktarırken yazılan dosya eklentinin kendi
  okuyucusuyla geri okunur**: satır kümesi orijinalinden farklıysa mod üretilmez, fazladan/eksik satırların adı söylenir.
- **Arama kutusu** anahtarda ve dosya adında da arıyordu ("/(" yazınca tüm satırlar geliyordu). Artık yalnızca
  Orijinal ve Çeviri sütunlarında arar.
- **Dışa aktarma uyarısı** "1 satır orijinal bırakıldı" derken hangi satır olduğunu söylemiyordu. Artık bildirimde
  tablodaki **No**, orijinal ve çeviri metniyle listelenir (en çok 12 satır, fazlası sayıyla).

### Değişti
- **Çevir sayfasında başlık yok:** sayfa başlığı ve "Çeviri tablosu" kart başlığı kaldırıldı; tabloya daha çok yer
  kalır (kenar çubuğu hangi adımda olduğunuzu zaten gösterir).
- **"Satır sığdırırken ayrıca" bloğu kalktı:** üç temizlik seçeneği ayrı birer onay kutusu olmak yerine ilgili
  denetim/düzeltme türüne bağlandı: **Çift boşluk**, **Tekrarlı noktalama** (eski "Fazla nokta"; artık `!!!!` ve `,,`
  da) ve yeni **Noktalama öncesi boşluk** ("Merhaba !"). Hepsi Sorunlar listesinde bulgu olarak çıkar, Düzeltmeler
  panelinde seçilir, Ayarlar → Anlık Denetimler'de açılıp kapanır. Eski projelerdeki seçenekler yok sayılır.

## [0.55.0] — 2026-11-09 — Maskot, Yardım, katkı rehberi

### Eklendi
- **Maskot:** logodaki iki Joy-Con; çubukları göz olur. Dururken gözler logodaki yerindedir; bir şey olunca sol göz
  yerden, sağ göz tavandan sekerek ortada buluşur ve yüz kurarlar. Hâller: **çalışıyor** (bakınır), **bitti** (sevinip
  hoplar, 4 sn sonra dinlenir), **bir sorun var** (kaşlar endişeyle kalkar), **uyuyor** (5 dk dokunulmazsa; bir tuşla
  uyanır), boşta arada göz kırpar. Durum çubuğunda (zilin yanında), başarı/uyarı/hata bildirim kartlarında, boş
  ekranlarda ve Oyunu Ekle'deki dosya kutusunda (dosya sürüklenince bakar). **Ayarlar → Görünüm → Maskotu göster** ile
  kapanır; Windows'ta animasyonlar kapalıysa zıplamadan geçer.
- **Yardım (F1):** aranabilir yardım penceresi; 13 Türkçe konu (Başlarken, her ekran, Otomatik Çeviri, Terminoloji,
  Font ve harfler, Bildirimler ve maskot, Kısayollar, Sorun giderme, Katkı). `F1` açık ekranın konusunu açar; arama
  Türkçe büyük/küçük harf farkını gözetmez, eşleşmeleri boyar. Kısayollar konusu o anki tuşlardan üretilir.
- **Katkı rehberi** (`docs/rehber/katki.md`): fork → dal → eklenti → `dogrula` → çekme isteği adımları komutlarıyla;
  birden çok yerel kopya (`git worktree`) ve farklı ajanlarla çalışma; aynı oyun için iki eklenti olduğunda uygulamanın
  davranışı ve ne yapılacağı.

### Düzeltildi
- Eklentiler penceresine yönlendiren mesajlar ve belgeler eski menüyü ("Yardım → Eklentiler") gösteriyordu; artık
  **Araçlar → Eklentiler**.

## [0.54.0] — 2026-11-09 — Dışa aktarma, font, görseller

### Eklendi
- **Dolu klasöre dışa aktarma:** hedefte daha önce NXTR'nin ürettiği bir mod varsa **Üzerine Yaz / Başka Klasör… /
  Vazgeç** sorulur. Üzerine yazma güvenlidir: yeni mod önce geçici klasöre yazılır, eski mod yedeğe alınır, sorun
  çıkarsa geri konur. NXTR'nin üretmediği dolu bir klasör güvenlik için **hiç silinmez** (yalnızca Başka Klasör).
- **Kontrol Et → Font ve harfler → "Ne yapılabilir" sütunu:** her font için kısa açıklama (font yaması, dinamik yedek
  font, harf dönüştürme ya da dışarıda düzenleme).
- **Fontu Dışa Aktar / Düzenlenmiş Fontu İçe Al / Özgün Fonta Dön:** oyunda serbest duran TTF/OTF fontları kaydedip
  FontForge gibi bir araçta düzenleyebilir, düzenlenmiş hâlini geri alabilirsiniz; dışa aktarılan modda özgün fontun
  yerine konur. Tabloda "İçe alındı: dosya" görünür; dosya taşınırsa dışa aktarırken bildirim çıkar.
- **Dışa Aktar → Görseller** (NNI arşivi): yazı içeren resimleri **Orijinalleri Çıkar** ile PNG olarak oyun dosyalarının
  yanındaki klasöre çıkarır; Türkçesini `temiz/` klasörüne aynı adla koyduğunuzda mod oluşturulurken kendiliğinden
  yerleşir. Kartta "Türkçe resim: 12 / 148" ilerlemesi ve **Klasörü Aç**.

### Düzeltildi
- **Bul ve Değiştir penceresi kareye yakın ve küçük** (360 piksel; önceden en az 520): üstte bul kutusu ve
  oklar, altında seçenekler ve sayaç, en altta değiştir. Sayaç artık bul kutusunun temizle düğmesinin üstüne binmiyor.
  Pencere bir kez yeni boyutuyla açılır, sonra yine bıraktığınız yerde ve boyutta açılır.
- Koyu temada işaretsiz onay kutuları görünmüyordu; artık çerçeveli, işaretlenince vurgu renginde tik.
- Otomatik Çeviri ve Terminoloji'deki **Kitaplık** düğmeleri öteki düğmelerle aynı görünür.

## [0.53.0] — 2026-11-09 — Terminoloji

### Değişti
- **"Sözlük" artık Terminoloji** (oyunun adları ve sabit karşılıkları; Çeviri → Terminoloji…, `Ctrl+Alt+G`).
  Türkçe yazım listesi **Yazım sözlüğü** adıyla ayrı kalır; denetim türü de "Terminoloji".
- **Sade pencere:** sütunlar Terim · Karşılık · Not (ayrıntı başlık ipuçlarında); "Daha Fazla" kalktı, İçe Aktar,
  Dışa Aktar, Terim Öner ve Kitaplık ayrı küçük düğmeler.
- **Kısa hatalar:** Terim Öner'de Ollama yoksa ya da kapalıysa uzun paragraf yerine kısa bildirim ve tek tıkla çözüm
  (Otomatik Çeviri… / Ayarları Aç).

### Eklendi
- **Seçili satırları terminolojiye ekle** (sağ tık ve Çeviri menüsü, `Ctrl+Shift+G`): orijinal ve çeviri kontrol
  kodu, satır sonu, sayı ve sembollerden ayıklanır; onay listesinde işaretlenenler eklenir; terminolojide başka
  karşılıkla olan terim turuncu ve işaretsiz gelir (işaretlenirse güncellenir).
- **Terminoloji kitaplığı:** terminolojiyi adlandırılmış liste olarak kaydedin ("bir oyun serisi"), başka projede
  *Kitaplıktan Ekle* ile katın (birden çok liste birleştirilebilir; projede olan terimin karşılığı korunur).
- **Örtük terimler Ollama'ya:** oyunda kendi başına satır olan kısa adların (mekân, eşya, bölüm) en sık çevirisi,
  terminolojide olmasalar da Otomatik Çeviri'de modele terim olarak verilir; cümle içinde de aynı çevrilir.

## [0.52.1] — 2026-11-09 — Eksiklerin tamamlanması (D ve önceki aşamalar)

### Değişti
- **Kontrol Et → Denetle arka planda çalışır:** büyük projede arayüz donmaz; iş sürerken düğme pasif, bitince
  bildirim ("Denetim bitti · 12 hata · 340 uyarı" + Sorunları Gör).
- **Düzeltme ve dışa aktarma sonuçları da bildirimde:** Sorunlar panosundaki sonuç bandı kalktı (kartta "Raporu Gör");
  dışa aktarma bitince kart + **Klasörü Aç**, kurulum ayrıntıları "Ayrıntılar"da, sayfada yalnızca kısa durum.
- **Otomatik Çeviri sadeleşti:** iş türü yan yana düğmeler (Çevir · Yeniden çevir · Redaksiyon), **Bağlantıyı Test
  Et** sağlayıcının yanında (Gelişmiş'te değil), "Oyun notları" → **Oyun hakkında** (projede kalıcı, her işte modele
  gider), talimat kutusunun başlığı **Bu iş için talimat**. Oyun hakkındaki notlar da **kitaplığa** kaydedilebilir.
- **"Düzeltirken temizle" tek yerde:** Sığdırma sekmesinden Sorunlar → Düzeltmeler paneline taşındı ("Satır
  sığdırırken ayrıca"); Çift boşluk / Fazla nokta düzeltmeleriyle karışmıyor.

### Eklendi
- Sığdırma sekmesinde **kod türü uyarısı:** "Diğer" sayılan ama sözcüklerin arasına boşluksuz giren kod (büyük
  olasılıkla satır sonu) için uyarı; tıklayınca Gelişmiş → Kod türleri açılır.

## [0.52.0] — 2026-11-09 — Bildirimler, değişiklikler penceresi, talimat kitaplığı

### Eklendi
- **Bildirim merkezi:** bir iş bittiğinde, durduğunda ya da hata olduğunda program haber verir — çeviri, redaksiyon,
  tarama, metin aktarma, font tarama, denetim, düzeltme, içe/dışa aktarma, sözlük önerisi, güncelleme. Pencerenin sağ
  altında kısa bir **kart** (tek satır başlık, kısa özet, bağlama göre düğmeler: Değişiklikleri Gör, Tekrar Dene,
  Ayrıntılar, Şimdi Güncelle …). Uygulama arkadayken ya da iş uzun sürdüyse ayrıca **Windows bildirimi**, **ses**
  (başarı/uyarı/hata farklı) ve **görev çubuğunda yanıp sönme**. Durum çubuğundaki **zil**: son bildirimler.
- **Ayarlar → Bildirimler:** Windows bildirimi, ses ve yanıp sönme ayrı ayrı açılıp kapatılır; **Deneme Bildirimi
  Gönder**.
- **Güncelleme bildirimi:** yeni sürüm bulununca kart ve Windows bildirimi ([Şimdi Güncelle] [Sonra]); güncelleme
  kurulamadıysa açılışta hata bildirimi ve Tekrar Dene.
- **Talimat kitaplığı** (Otomatik Çeviri → Kitaplık): kendi talimatlarınızı adlandırıp kaydedin, başka projelerde de
  seçin (`%LOCALAPPDATA%\NXCeviri\talimatlar.json`).
- Otomatik Çeviri kapsamında **grup ya da anahtar deseni** (`menu_*`, `*Chapter1*`).
- Değişiklikler penceresinde **"Yeni" hücresi yerinde düzenlenir** (yazılır, Geri Al ile geri alınır) ve isteğe bağlı
  **"Bağlamı göster"**: satırın üzerinde bekleyince önceki ve sonraki satırların orijinali ve çevirisi (hatırlanır).

### Değişti
- İş sonunda Çevir sayfasında çıkan **uzun sarı bilgi kutusu kalktı**; yerine kısa özet kartı ("Yeniden çeviri bitti ·
  3.938 satır yenilendi · 6 satır denetimden geçmedi"), ayrıntılar "Ayrıntılar" düğmesinde. İş sonunda değişiklikler
  penceresi kendiliğinden açılmaz; karttaki **Değişiklikleri Gör** ile açılır.
- Ana penceredeki uyarı/bilgi pencereleri (kaydetme hatası, içe aktarma özeti …) bildirime dönüştü; karar isteyen
  sorular soru olarak kaldı.
- Değişiklikler penceresinde metin **binlerce satırda da** sözcük sınırında satıra kayar (eskiden 1.500 satırdan sonra
  tek satırda kalıyordu).
- Ollama'nın yanıtı uzunluk sınırında **yarım kalırsa** parti ikiye bölünüp yeniden istenir (satır kaybolmaz).
- Ad birliği: "Makine çevirisi" → **Otomatik çeviri**, "Talimatla düzeltme" → **Redaksiyon**.

## [0.51.0] — 2026-11-10 — Anlık denetim, Sorunlar panosu, Yazım Denetimi

### Düzeltildi
- **Uygulama içi güncelleme kurulmuyordu:** paket iniyor, uygulama kapanıyor ama yeni sürüm yerine konmuyor ve uygulama
  yeniden açılmıyordu (yardımcı PowerShell betiği hiç çalışmıyordu). Gerçek PowerShell'le uçtan uca test eklendi.
  **0.48–0.50 kullananlar bu sürümü bir kez elle indirip açmalı**; sonraki güncellemeler uygulama içinden kurulur.
  Masaüstünde kalmış `.nxtr-guncelleme` klasörü silinebilir.
- **Ollama: şablonu sistem mesajını yok sayan modeller** (ör. `{{ .Prompt }}` şablonuyla oluşturulmuş GGUF modelleri)
  kuralları, oyun notlarını ve talimatı hiç almıyordu. Artık şablon okunur; böyle bir modelde uyarı gösterilir ve
  talimatlar kullanıcı mesajına eklenir. Jinja ve Go şablonları tanınır.

### Eklendi
- **Anlık denetim:** satır kaydedilince (ve çizilirken) o satır hemen denetlenir: kontrol kodu, uzunluk, sığdırma, satır
  sonu, boşluk, noktalama, eksik harf, sözlük, yazım, tutarsız çeviri … Durum simgesi ve ipucu anında güncellenir.
  Hangi denetimlerin anlık çalışacağı **Ayarlar → Anlık Denetimler**'de seçilir.
- **Sorunlar panosu** (Kontrol Et → Sorunlar): türler sayılarıyla çip olarak (boş türler gizli, çoklu seçim);
  daraltılabilir **Düzeltmeler** paneli (yalnızca bulgusu olan türler, her birinde örnekli ipucu; metni yeniden
  biçimleyen riskli düzeltmeler ilk açılışta kapalı); kapsam açık seçim ("Listede seçili N bulgu" / "Tüm bulgular");
  **çeviri bu tabloda yerinde düzenlenir** ve satır hemen yeniden denetlenir; sağ tık: Bu satırı düzelt · Bu türdeki
  tümünü düzelt · Çevir'de göster · Sözlüğe ekle · Terim değil.
- **Yazım Denetimi penceresi** (Araçlar, `F7`): sözlükte olmayan sözcükler ve kaç satırda geçtikleri; Yoksay (proje),
  Sözlüğe Ekle, **Hepsini şununla değiştir** (yalnızca listelenen satırlarda, tek iş, Geri Al). Yoksayılanların altı
  editörde ve tabloda da çizilmez.
- **Terim tutarsızlığı** denetimi: kendi başına satır olan kısa özel adlar (en az iki satırda geçen) ve sözlük terimleri
  kanonik çeviri sayılır; cümle içinde farklı çevrildiyse bulgu verir ("‘<terim>’ burada farklı çevrilmiş; 14
  satırda ‘<karşılık>’"). Türkçe ekler, ünsüz yumuşaması (Kılıç → Kılıcı), büyük/küçük harf ve satır sonları yok
  sayılır. "Terim değil" ile işaretlenen ifade bir daha denetlenmez.
- **Grup ve anahtar sınırları tablosu** (Sığdırma): grup ve **anahtar deseni** (`menu_*`, `*_title`) başına satır
  sayısı, en uzun orijinal satır, öğrenilen ve elle sınır; "Hepsini Öğren". Öncelik: anahtar deseni > grup > dosya > proje.

### Değişti
- **Ollama bağlam boyutu** sabit 8192 değil: iş başında en uzun partiye göre bir kez seçilir (en çok modelin sınırı ve
  32768; iş boyunca sabit kalır, önbellek korunur). Oyun notları/talimat sığmayacak kadar uzunsa iş başlamadan uyarır.
- Sığdırma sekmesinde "Kod türleri" Gelişmiş altına indi.
- 50.000 satırlık projede Yazım Denetimi penceresi, Kontrol Et sayfası ve toplu güncellemeler artık donmuyor.

## [0.50.0] — 2026-11-09 — Menüler, Ayarlar ve kısayollar

### Eklendi
- **Ayarlar penceresi** (Dosya → Ayarlar…, `Ctrl+,`): Görünüm (tema, yazı boyutu, semboller, hiza, panel, metin
  kaydırma, sorun renkleri), **Kısayollar**, Çeviri (DeepL API anahtarı, Ollama adresi ve bağlantı testi), Güncelleme.
  Değişiklikler anında uygulanır.
- **Kısayol düzenleyici:** her komutun tuşu değiştirilebilir, kaldırılabilir, varsayılana döndürülebilir; çakışmada
  uyarı ve "Yine de ata". Uygulamanın ayrılmış tuşları (Ctrl+C/V/X/A, Alt+↑/↓, Esc, Enter, Tab, Delete …) atanamaz.
- **Git menüsü:** beş adım `Ctrl+1…5`.
- **Hatalı Satırları Vurgula** (Görünüm, isteğe bağlı): hatası olan satırın bütün hücreleri hata rengine boyanır.

### Değişti
- **Bul ve Değiştir artık ayrı, taşınabilir bir pencere** (Word'deki gibi): tablonun üstünde yer kaplamaz, istediğiniz
  yere sürüklenir, konumu ve boyutu hatırlanır. Çevir sayfasından çıkınca gizlenir, dönünce geri gelir. Pencere öndeyken
  de F3 / Shift+F3 çalışır; arama kapalıyken F3 sonraki, Shift+F3 önceki bakılacak satıra gider.
- **Menü çubuğu yeniden düzenlendi ve simgelendi:** Dosya, Düzen, Görünüm, Çeviri, Git, Araçlar, Yardım. Çevir
  sayfasındaki "Daha Fazla" ve "Görünüm" düğmeleri ile Metinleri Tara'daki "Daha Fazla" kalktı; işleri menülerde.
  Sayfada tek birincil düğme kaldı: **Otomatik Çeviri** (`Ctrl+T`; eski adı Makine Çevirisi).
- **Sağ tık menüsü gruplu ve simgeli:** Çevir ▸, Onayla / Onayı kaldır, Düzenle ▸, Kopyala ▸, Dışa aktar ▸, Büyük harf ▸,
  Geçmiş, Yerinde göster; kısayollar menüde görünür.
- Yeni kısayollar: Redaksiyon `Ctrl+R`, Seçili satırları yeniden çevir `Ctrl+Shift+T`, Onayla `Ctrl+Shift+A`, Sözlük
  `Ctrl+Shift+G`, Satırları yeniden böl `Ctrl+Shift+B`, Orijinali çeviri olarak yaz `Ctrl+Shift+O`. Hizalama
  `Ctrl+Shift+L/E/R`'ye taşındı.
- Çok satır seçiliyken (50.000) seçim ve menü işlemleri artık donmuyor.
- Ollama adresi kaydedilmeden önce doğrulanır (geçersiz port reddedilir, bağlantı testi hatayı Türkçe söyler).

### Kaldırıldı
- Araçlar → Çeviri Ayarları penceresi (yerine Dosya → Ayarlar → Çeviri).

## [0.49.0] — 2026-11-09 — Çevir ekranı: küçük ekran, sütunlar, Bul ve Değiştir

### Eklendi
- **Bul ve Değiştir çubuğu** (tablonun üstünde; `Ctrl+F` bul, `Ctrl+H` değiştir, `F3` / `Shift+F3`): eşleşmeler hücrede
  boyanır, sayaç "3 / 41", **Önizle** açıkken değişiklik tabloda görünür ama yazılmaz, Değiştir / Tümünü Değiştir (tek
  adımda geri alınır). Büyük/küçük harf, tam sözcük, düzenli ifade (kilitleyecek desenler engellenir), kapsam ve alan
  seçimi. Kontrol kodunu bozacak değişiklik uygulanmaz. Süzgeç etkinken yalnızca görünen satırlarda arar; süzgeci
  kendiliğinden temizlemez. Tablo arama kutusu `Ctrl+Shift+F`.
- **No sütunu** (aktarım sırası; aramada `#120` o satıra gider) ve **doğal sıralama** (1, 2, 10, 100).
- **Çoklu süzgeç:** Dosya (grup) ve Anahtar başlığındaki huniden aramalı, onay kutulu seçim; proje başına hatırlanır.
  Süzgeç etkinken "Süzgeç etkin · Temizle" çipi görünür.
- Panelde **canlı karakter sınırı**: "En uzun satır 23 / 28"; sınır sığdırma kuralından, biçim sınırından ya da
  orijinalin en uzun satırından gelir; projeye özel **Elle sınır** girilebilir (oyunun gerçek sınırı aşılırsa yine uyarır).
- Tabloda yazım hataları kırmızı dalgalı çizgiyle; Orijinal hücresine çift tıklayınca seçilip kopyalanabilir.

### Değişti
- **Kenar çubuğu daraltılabilir** (`Ctrl+Alt+S`, Görünüm → Kenar Çubuğu); dar pencerede daralmış başlar.
- **Durum çubuğu simgelerle:** anahtar, satır, ilerleme, sorunlar, sağlayıcı, kayıt; ayrıntı ipucunda. Ollama ipucunda
  model, GPU/CPU payı ve bellekte kalma süresi; DeepL ipucunda kalan kota. Tekrarlanan satır sayıları kalktı.
- **Durum sütunu simge:** çevrilmedi, makine, redakte, onaylı; sorunlu satırda sarı/kırmızı üçgen.
- **Sütunlar:** Orijinal ve Çeviri pencereye sığar, diğerleri daralır; başlığa sağ tıkla gizle/göster (hatırlanır);
  tıklayınca tablo yana kaymaz; kaydırma piksel piksel (satır atlamaz). Kontrol Et tablosunda da.
- **Semboller tabloda da** (· boşluk, ¶ satır sonu, → sekme, kod çipleri); sözcükler ortadan bölünmez.
- **Çeviri paneli** `Ctrl+J` ile açılıp kapanır ve yer yetmeyince sağa kaçmaz; başlıkta "No 120 · grup"; Orijinal alanı
  kopyalanabilir.

### Kaldırıldı
- Ayrı Bul ve Değiştir penceresi (yerine çubuk).

## [0.48.1] — 2026-11-06 — Yeni depo

### Değişti
- Proje temiz bir geçmişle yeni depoya (`ismetuluer/nxtr`) taşındı; güncelleme denetimi artık o depoya bakar. Eski depodaki
  (`nx-ceviri-studyosu`) 0.48.0 ve öncesi kurulu kopyalar yeni sürümü bir kez elle indirmelidir: sürümler sayfasından
  `NXTR-<sürüm>-windows.zip` dosyasını indirip eskisinin yerine açın (projeleriniz ve ayarlarınız etkilenmez).

## [0.48.0] — 2026-11-06 — Ajan destekli yerelleştirme

### Eklendi
- **Yapay zekâ ajanıyla yeni oyun desteği:** `AGENTS.md` (her ajanın okuduğu kurallar ve görev yönlendirmesi; `CLAUDE.md`
  ve `GEMINI.md` onu içe aktarır), `docs/rehber/` (başlarken, yeni oyun, eklenti yazma, font, grafik, sorun giderme,
  katkı), `docs/istemler.md` (ajana yapıştırılacak hazır talimatlar), `docs/formats/README.md` (motor → biçim → oyun
  dizini) ve skill'ler (`.claude/skills/`, `.agents/skills/`: `nxtr-yeni-oyun`, `nxtr-sorun-giderme`, `nxtr-font`,
  `nxtr-grafik`, `nxtr-katki`). Proje sahibinin yol haritası `docs/yol-haritasi.md`'ye taşındı.
- **Araçlar** (`python -m nxceviri.arac <komut>`): `teshis` (oyunu açıp `teshis-raporu.md`: TitleID/sürüm, dosya türleri,
  imzalar, motor tahmini, tanınan dosyalar, metin adayları), `ara` (ekranda görülen cümleyi UTF-8/UTF-16/Shift-JIS olarak
  arşivlerin içinde de arar), `dogrula` (eklentiyi gerçek oyun dosyasında bayt bayt geri yazım ve işaret metniyle
  sınar), `eklenti-olustur` (çalışan iskelet + testler), `eklentiler`. Metinleri Tara → Daha Fazla → Teşhis Raporu
  Oluştur… (çıkarma eylemleri de bu menüde).
- **Kullanıcı eklentileri:** `%LOCALAPPDATA%\NXCeviri\eklentiler\` (ve kaynak kurulumda depodaki `eklentiler/`) altındaki
  eklentiler açılışta yüklenir, yerleşiklerden önce denenir; hatalı eklenti uygulamayı durdurmaz. Yardım → Eklentiler…
  (liste, hata ayrıntısı, Eklenti Ekle… zip/klasör, güvenli açma). Proje, metinlerin hangi eklenti ve sürümle
  çıkarıldığını kaydeder ve eksikse uyarır.
- `LICENSE` (MIT) ve `THIRD_PARTY_NOTICES.md`; paket bunları ve bağımlılık lisanslarını (`lisanslar/`) içerir.

### Değişti
- **Güncelleme:** GitHub'a önce anahtarsız sorulur (anahtar yalnızca gizli depoda gerekir). Hazır pakette yeni sürüm
  indirilir, SHA-256 ile doğrulanır ve uygulama kapanınca kendiliğinden kurulur; başarısızsa eski sürüm geri konur.
  "Açılışta güncellemeleri denetle" güncelleme penceresinde. Git ile kurulan kopya `git pull` ile güncellenir.
- FSD/MSG düşman açıklamaları özgün İngilizce metin yerine metnin SHA-256 özetiyle eşleştirilir (depoda telifli metin
  kalmadı; gerçek oyunda üretilen yama öncekiyle bayt bayt aynı).

## [0.47.0] — 2026-11-02 — NXTR: yeni ad ve logo, seçmeli düzeltme, grup sınırları

### Değişti
- **Uygulamanın adı NXTR** (NX + TR) ve yeni logo: iki Joy-Con'dan esinlenen kare simge (ortada NX/TR) ve yatay logo
  (`docs/tasarim/logo/`). Paket `NXTR-<sürüm>-windows.zip`, program `NXTR.exe`. Ayarlar, projeler (`.nxproj`), kayıtlı
  anahtarlar ve `%LOCALAPPDATA%\NXCeviri` klasörü aynı kalır; güncellemede hiçbir şey kaybolmaz.
- **Kontrol Et → Satır denetimi, Subtitle Workshop gibi:** bulguların altında düzeltilebilir türler onay kutularıyla ve
  sayılarıyla listelenir; **Seçilenleri Düzelt** yalnızca işaretli türleri (tabloda satır seçiliyse yalnızca o satırlarda)
  yerinde düzeltir. Ardından “N satır düzeltildi — Raporu Gör” (önceki/yeni ve uygulanan düzeltme), denetim kendiliğinden
  yenilenir; Ctrl+Z hepsini geri alır. Yazım sözlüğü eylemleri bulgu tablosunun sağ tık menüsünde.
- **Makine Çevirisi penceresi sade:** sağlayıcı/model, iş türü ve kapsam önde; adres, kaynak dil, oyun notları, talimat
  ve “onaylılara da uygula” kapalı başlayan **Gelişmiş** bölümünde (doluysa başlıkta görünür). Sözlük penceresinde İçe/Dışa
  Aktar ve Terim Öner **Daha Fazla** menüsünde. Çevir sayfasının alt düğme satırı kalktı (sağ tık menüsü ve Ctrl+H).
- Çeviri paneli başlığı dar panelde sıkışmıyor; uzun açıklamalar kısaltıldı.

### Eklendi
- **Yeni denetimler:** Eksik etiket (ham `<i>`, `[color=…]`, `{ad}`), Korunan ifade (cümle içindeki alt çizgili kod adları,
  ör. Unity SerializeReference biçimi), Çift boşluk, Tekrarlı sözcük (“ve ve”; “güle güle” gibi ikilemelere dokunmaz), Fazla nokta. Kaynakta aynı
  desen varsa uyarı yok.
- **Kod sırası düzeltmesi:** biçim kodları (renk aç/kapa, satır/sayfa sonu) kaynaktaki sıraya dizilir; değer taşıyan kodlara
  (oyuncu adı, sayı) dokunulmaz.
- **Grup başına satır sınırı:** sığdırma kuralı grup (tablo) için de verilebilir (grup > dosya > proje); “Her grup ayrı”
  her grubun sınırını orijinal metinlerden ayrı öğrenir.
- **Satırları yeniden böl** (Çevir → sağ tık → Daha fazla): çevirideki satır sonlarını silip satırı kurala, kural yoksa
  orijinalin satır sayısına göre yeniden böler; kodlar korunur, geri alınabilir.
- **Hatalı satırları da aktar** (Dışa Aktar, varsayılan kapalı, proje başına): oyunun kabul ettiği hatalı satırlar
  çevirisiyle yazılır; CPK/FMSB biçiminde yalnızca değişken kodlarının yeri değişmiş satırlar da yazılır. Kontrol
  kodu bozuk satırlar orijinal bırakılır ve sonuçta sayılır.

### Kaldırıldı
- Kontrol Et'teki Ollama ile **Otomatik Düzelt** (yerine seçmeli program düzeltmesi).

## [0.46.0] — 2026-11-02 — Sadeleştirme turu

### Değişti
- **Çevir sayfası:** üstte tek birincil düğme (**Makine Çevirisi…**) ve **Daha Fazla** menüsü (Sözlük, Son İşin
  Değişiklikleri, dış redaksiyon/çeviri dosyaları). Tablo araç çubuğundaki hizalama, panel yeri ve simge düğmeleri
  kalktı (Görünüm menüsünde ve durum çubuğunda zaten var). Sağ tık menüsü 12 öğeden 6'ya indi; gerisi **Daha fazla**
  alt menüsünde.
- **Kontrol Et sayfası:** üst çubukta yalnızca **Düzelt** menüsü (Programla/Otomatik Düzelt, yazım sözlüğü) ve
  **Denetle**. Özet tek cümle: “N satır denetlendi — X hata, Y uyarı.” Türlere süzgeçle ulaşılır.
- Uzun ipuçları ve pencere açıklamaları kısaltıldı.

### Kaldırıldı
- “Fazla noktalama” uyarısı: metin içindeki ünlem/soru Türkçede doğaldır, yüzlerce yanlış uyarı üretiyordu. Sona
  eklenen noktalama uyarısı ve yerel düzeltmesi durur.

### Düzeltildi
- **Yazım** bulguları artık bilgi düzeyinde: varsayılan listeyi ve kenar çubuğu sayacını şişirmez, “Yazım” süzgeciyle
  görülür. Ses efektleri (hihihi, ehehehe, ahhh) yazım hatası sayılmaz.

## [0.45.0] — 2026-11-02 — Unity SerializeReference biçimi metinleri

### Eklendi
- **Unity SerializeReference `Localization` desteği** (`formats/unity/serializeref.py`, Unity eklentisine bağlı): oyunun tüm metni `resources.assets`
  içindeki tek bir `[SerializeReference]` kayıt defterindedir (14 dil, dil başına 1.321 metin). Ayrıştırıcı hem v0 hem güncelleme
  düzenini okur ve her ikisinde ile Rusça topluluk yamasında değişiklik yokken bayt bayt aynı yazar. İngilizce yuvadan
  1.199 metin aktarılır (ses kimlikleri, boş ve harfsiz satırlar atlanır); `<scale=…>`/`<space=…>` etiketleri kontrol kodudur.
  Türkçe aynı yuvaya yazılır, özdeş satırlar ikinci İngilizce yuvaya yansıtılır. Gerçek oyunda aktarma ve dışa aktarma
  (tek dosya: `Data/resources.assets`) doğrulandı. Belge: `docs/formats/unity-serializereference.md`.

### Bilinen sınırlar
- Mod cihazda denenmedi; `ğ ş ı İ` gliflerinin oyun yazı tipinde olup olmadığı denetlenemiyor (TECH_DEBT 81–82). Metin aktarma
  ≈3 dk sürer (TECH_DEBT 83).
## [0.44.0] — 2026-11-02 — WAD/LIN biçimi metinleri

### Eklendi
- **WAD arşivi** (`archives/wad.py`, `AGAR`): `<oyun>_data.wad` dizini okunur, üyeler büyük dosya tamamen
  okunmadan açılır, değişenlerle arşiv yeniden kurulur (değişiklik yoksa bayt bayt aynı; gerçek dosyayla doğrulandı).
- **WAD/LIN eklentisi** (`formats/wadlin`): `.lin` betik metinleri (UTF-16LE, `<CLT n>` renk etiketleri kontrol
  kodu), `.pak` metin tabloları (eşya, harita, menü, ipucu…) ve `.lin` içeren betik paketleri. Dil klasöründen
  okunur (`us` → en, `jp` → ja, `ch` → zh-hant). Gerçek oyunda İngilizce kaynakta 6.048 dosya, 176.393 satır; hepsinde
  değişiklik yapılmadan geri yazım bayt bayt aynı.
- Dışa aktarma WAD arşivini yeniden kurar ve doğrular. Belge: `docs/formats/wad-lin.md`.

### Düzeltildi
- **Hiç metin çıkmayan oyunda "0 satır aktarıldı" başarısı gösteriliyordu** (WAD/LIN ve Unity SerializeReference biçimleri
  bu yüzden "metin çıkmadı" diye boş geçiyordu). Artık açık bir hata verilir: kaç dosyanın açıldığı, tahmin edilen motor ve
  kaynak dilde metin yoksa oyundaki diller söylenir.

### Bilinen sınırlar
- Mod cihazda denenmedi; `ğ ş ı İ` gliflerinin oyun yazı tipinde olup olmadığı denetlenmedi (`docs/formats/wad-lin.md`).

## [0.43.0] — 2026-11-02 — Türkçe yazım denetimi

### Eklendi
- **Türkçe yazım denetimi:** çevirideki sözlükte olmayan sözcükler Çevir sayfasında çeviri kutusunda kırmızı dalgalı
  çizgiyle işaretlenir; sağ tık menüsünden **yazım sözlüğüne eklenir**. Kontrol Et → Denetle bunları **Yazım** uyarısı
  olarak da listeler; seçilen bulgulardaki sözcükler **Yazım Sözlüğüne Ekle…** ile toplu eklenir. Eklenenler kalıcı
  **kullanıcı sözlüğüne** (`%LOCALAPPDATA%\NXCeviri\yazim-sozlugu.txt`) yazılır, bütün projelerde geçerlidir ve
  **Yazım Sözlüğü…** penceresinden silinebilir. Özel adlar (kaynakta geçenler, cümle ortasında büyük harfli olanlar,
  kesme işaretlilerin kökü), kısaltmalar, kontrol kodları ve oyun sözlüğündeki terimler denetlenmez.
- Sözlük: hunspell-tr (TDD, MPL-2.0). 6,1 milyon sözcük biçimi 11 MB'lık bir Bloom süzgecine indirildi (`assets/spell`,
  lisans metni yanında); süzgeç anında yüklenir ve ek bellek istemez. hunspell-tr'nin ölçütünde (trspell-10) hata
  yakalama kesinliği %99,9, duyarlılığı %97,3. Yeni bağımlılık eklenmedi.

## [0.42.0] — 2026-11-02 — Çeviri talimatı ve hazır talimatlar

### Eklendi
- **Çeviri talimatı:** Makine Çevirisi penceresinde çevir ve yeniden çevir için isteğe bağlı talimat kutusu (yalnızca
  Ollama). Beş hazır talimat: arayüz ve menü metinleri, diyalog ve altyazı, eşya/yetenek açıklamaları, eğitim ve
  ipucu, resmî/eski dil. Talimat oyun notlarının ardından sistem istemine eklenir, projede saklanır ve redaksiyon
  talimatından ayrıdır. Bir grubu (ör. menüler) kendi talimatıyla çevirmek için kapsam olarak "Seçili satırların
  grubu" seçilir. Oyun notları zaten vardı; talimat o işe özel yönlendirmedir.

## [0.41.0] — 2026-11-02 — Sözlük: XLSX, bilgi notları, terim önerisi; noktalama denetimi

### Eklendi
- **Sözlük XLSX olarak içe ve dışa aktarılır** (Sözlük penceresi): iki sütun, `terim` ve `çeviri`. İçe aktarılan
  terimler sözlüğe katılır (büyük/küçük harf duyarsız); var olan terimin yazımı ve notu korunur. Başlıksız dosya
  ve not için üçüncü sütun da okunur.
- **Bilgi notları (lore):** Türkçe karşılığı boş, notu dolu sözlük maddesi. Ad metinde geçtiğinde not modele bilgi
  olarak gider (kim olduğu, nasıl konuştuğu); çeviri zorlanmaz.
- **Terim Öner (Ollama):** metinlerde sık geçen özel adlar programla bulunur, Ollama yalnızca bunlara örnek
  cümlelerle karşılık ve not önerir. Öneriler bir onay penceresinde işaretlenip düzeltilir; onaylanmadan sözlüğe
  bir şey yazılmaz. İş arka planda çalışır, ilerleme gösterir ve iptal edilebilir.
- **Noktalama denetimi:** Kontrol Et, orijinal noktalamasız biterken çevirinin sonuna eklenen işareti ("Start Game"
  → "Oyunu Başlat.") **Sondaki noktalama** olarak bildirir; otomatik düzeltme bunu modele gitmeden atar. Çeviride
  orijinalde hiç olmayan `! ? ; : …` **Fazla noktalama** uyarısı verir. İkisi de Çevir ekranında durum sütununda
  hemen görünür.

## [0.40.0] — 2026-11-01 — Arayüz düzeltmeleri, uydurma koruması ve tutarlılık

### Eklendi
- **Uydurma (halüsinasyon) koruması yeni çevirilerde de:** daha önce yalnızca var olan çevirinin yerine yazılan
  sonuçlar denetleniyordu. Artık ilk çeviride de şu belirtiler aranır: satır çevrilmeden aynen dönmüş, İngilizce
  kalmış, orijinalde olmayan yabancı alfabe harfi (Çince, Kiril…), tekrar döngüsü, orijinalden çok uzun veya çok
  kısa. Belirti varsa satır sorun yazılarak bir kez yeniden istenir; sürerse çeviri yazılır ama **Şüpheli çeviri**
  uyarısı alır (Kontrol Et'te ve Çevir ekranındaki durum sütununda). İş sonu iletisi kaç satır olduğunu söyler.
- **Tutarsız çeviri denetimi:** aynı kaynak metin projede farklı biçimlerde çevrilmişse Kontrol Et → Denetle uyarı
  verir ve biçimleri satır sayılarıyla listeler. Farklı biçimlerin hepsi onaylıysa uyarı verilmez.

### Değişti
- **Ollama daha tutarlı çevirir:** sıcaklık 0,3'ten 0,2'ye indi ve sabit tohum (`seed`) eklendi; aynı istem aynı
  çeviriyi verir. **Oyun notları sistem istemine taşındı:** her partide aynı oldukları için model onlara daha sıkı
  uyar ve Ollama istemin bu bölümünü her partide yeniden işlemez.
- **Anahtarlar ana ekrandan kalktı:** prod.keys ve title.keys artık **Dosya → Anahtarlar** menüsünden seçilir veya
  kaldırılır. Anahtar durumu durum çubuğunun solunda her zaman görünür ("Anahtarlar doğrulandı", "Anahtar
  geçersiz", "Anahtar seçilmedi"); ipucunda dosya yolları ve title.keys bilgisi var, tıklayınca prod.keys seçme
  penceresi açılır. Oyunu Ekle sayfasında anahtar kartı yalnızca geçerli anahtar yokken görünür.
- **"Metinleri Tara →" taramayı hemen başlatır:** tarama sayfasında ikinci kez "Taramayı Başlat"a basmak gerekmez.
  Güncel bir tarama raporu varsa yeniden taranmaz, rapor gösterilir.
- **Çeviri tablosunda sorunlar durumun altında:** Durum sütunu satırın hata ve uyarı sayısını gösterir
  ("✖ 1 hata · ⚠ 2 uyarı"), ipucu her birini açıklar. Etiket, kod ve uzunluk sorunları hemen; sözlük, font ve
  sığdırma uyarıları Kontrol Et → Denetle'den sonra görünür ve çeviri değişince düşer. Onaylı satırların sorunları
  da gösterilir. Durum süzgecindeki seçenek "Hata veya uyarısı olan satırlar" oldu ve aynı listeyi kullanır.

### Düzeltildi
- Alt çeviri panelinde orijinal ve çeviri kutuları çok basıktı; üç satırlık metin kaydırma çubuğu olmadan
  okunamıyordu. Kutular artık yazı boyutuna göre en az üç satırı gösterir.
- Tekrar döngüsü denetimi iç içe geçen tekrarı ("çok çok çok") iki kez sayıyordu; doğal vurgu artık döngü sayılmaz.
- Alt panelin yüksekliği ilk açılışta sabitleniyordu; satır seçince kod çipleri veya uyarı satırı belirdiğinde
  panel büyümüyor, "Çeviri" etiketi ve çipler kutuların üstüne biniyordu. Panel artık içeriğine göre büyür.

## [0.39.0] — 2026-11-01 — NNI arşivi: altyazı, yazı tipi yaması, grafik klasörü

### Eklendi
- **SubRip (`.srt`) altyazı eklentisi** (`formats/srt`): NNI oyununun giriş videosu (`<video>.mp4`) yazısızdır; altyazıyı
  oyun `extension/movies/<video>_<dil>.srt` dosyasından çizer. Altyazı blokları çeviri tablosuna girer (anahtar sıra
  numarası, bağlam zaman aralığı), zaman damgalarına dokunulmaz, LF/CRLF ve BOM korunur. Dil dosya adından okunur
  (`<video>_sp.srt` → es). Gerçek oyunda 8 dosya tanındı, İngilizce kaynakla 18 satır aktarılıyor.
- **NNI yazı tipi yaması** (`fontpatch/bmfont.py`, `nni_fonts.py`): oyunun beş Latin BMFont yazı tipine
  eksik `ğ Ğ ş Ş ı İ` harfleri yazı tipinin kendi
  glifleriyle türetilip eklenir; dış çizgi ve gölge korunur. Dışa aktarma bu dosyaları moda koyar ve harfleri artık
  g/s/i'ye çevirmez. Atlas doluysa yüksekliği ikiye katlanır.
- **NNI grafik klasörü** (`fontpatch/nni_graphics.py`): menü düğmeleri, onay kutuları, harita/patron adları, hikâye
  ve rehber sayfaları gibi İngilizce yazı içeren 150 resim `<oyun klasörü>/grafik_temizleme/orijinal` içine PNG olarak
  çıkarılır; kullanıcı yazıyı Türkçe yapıp `temiz` klasörüne aynı adla kaydeder, dışa aktarma değişenleri DDS
  başlığını, biçimini ve mip zincirini koruyarak yerleştirir (`data-en` arşivi yeniden kurulur, serbest dosyalar moda
  eklenir). Klasör `NXCEVIRI_NNI_GRAFIK` ortam değişkeniyle değiştirilebilir.
- Dışa aktarmada eklentiler için yeni kanca: `derived_files(read, files, game_dir)` (`formats/derived.py`,
  `export/extras.py`): metinden bağımsız dosya ve arşiv üyeleri üretir; `ExportResult.extra_notes` bilgi dosyasına yazılır.

### Düzeltildi
- **NNI arayüz XML'inde satır sonu `\n` olarak yazılıyordu** ve oyunda "¥n" görünüyordu. XML'deki satır sonu
  gerçek satır sonudur (gerçek dosyada hiç `\n` yok); artık gerçek satır sonu yazılır. XSO dizgeleri etkilenmedi.

### Bilinen sınırlar
- Mod cihazda denenmedi (TECH_DEBT 71). Ana arşivdeki resimler henüz
  çevrilemez (TECH_DEBT 74). Grafik klasörünü üretmek ve seçmek için arayüz yok (TECH_DEBT 75).

## [0.38.0] — 2026-11-01 — Uygulama simgesi

### Eklendi
- **Uygulama simgesi:** mavi zemin üzerinde iki konuşma balonu ("A" → "Ç"). `NXCeviri.exe`'nin kendisinde,
  pencere başlığında ve görev çubuğunda görünür. Kaynak `nxceviri/gui/appicon/nxceviri.svg`; .ico (16–256 piksel)
  ve .png `packaging/make_icon.py` ile üretilir.

### Doğrulandı
- Taşınabilir paket Windows 11'de derlendi; ürün sahibi oyun ekleme → tarama → çeviri → dışa aktarma akışını
  paketle denedi, çalışıyor.

### Düzeltildi
- CI denetimleri yeniden yeşil: testlerdeki tip hataları (yeni PySide6 tip tanımları, `TranslationRow`'a yanlış
  sütuna verilen grup) giderildi; pytest-qt'nin tipsiz `QtBot` yöntemleri mypy'de muaf tutuldu.
- CI'daki ekransız (offscreen) testler Windows yazı tiplerini görmüyordu; metinler yedek yazı tipiyle iki kat geniş
  ölçüldüğü için düzen testleri yanlış başarısız oluyordu (`QT_QPA_FONTDIR`).

## [0.37.0] — 2026-11-01 — Diğer sayfalar: başlık eylemleri ve durum çipi

### Değişti
- **Oyunu Ekle, Metinleri Tara, Kontrol Et, Dışa Aktar** çeviri sayfasıyla aynı dile geçti: ana eylem başlığın sağında
  (vurgulu), yardımcı eylemler yanında. "Metinleri Tara →", "Taramayı Başlat", "Çeviri Tablosuna Aktar →" ve
  "Modu Oluştur" artık sayfanın üstünde.
- **Durum çipi:** uzun uyarı şeritleri başlıkta kısa bir çipe dönüştü ("2 sorun · 1 uyarı", "3 uyarı",
  "Desteklenmeyen biçim"); ayrıntılar çipe tıklayınca açılan küçük pencerede okunur (seçilip kopyalanabilir).
  Tarama uyarıları artık kırpılmaz (önceden en çok 6 tanesi gösteriliyordu).
- **Metinleri Tara:** başlıkta her an yalnızca o duruma ait eylemler görünür (başlat / tekrar dene / yeniden tara,
  kaynak dil, aktar); boş durumda ikinci düğme kalktı.
- **Kontrol Et:** her sekmenin kendi eylem satırı var (Denetle, Programla Düzelt, Otomatik Düzelt…; Sığdırmayı aç,
  Orijinalden öğren; Fontları Tara); sekme adını tekrarlayan kart başlıkları kalktı. "Çift tıklayın…" açıklaması
  tablonun ipucuna taşındı.
- **Dışa Aktar:** özet tek satır ("21 yazılacak · 0 hatalı · 10 çevrilmemiş · Harf dönüştürme: yok"); mod oluşturulurken
  "Modu Oluştur" pasif.
- **Oyunu Ekle:** devam edilemiyorsa nedeni başlıktaki çipte ve düğmenin ipucunda; anahtar kartı "Anahtarlar",
  bırakma alanı metni kısaldı.

### Eklendi
- Ortak parçalar: `PageHeader`, `ActionBar`, `StatusChip` (`nxceviri/gui/widgets.py`).

## [0.36.0] — 2026-11-01 — NNI arşivi ve CPK/FMSB biçimi

### Eklendi
- **NNI arşivi:** NNI arşivleri (`<oyun>_data/archives/data-<dil>.ni` + `.na`) okunup yazılıyor
  (`core/archives/nni.py`). Harita betiklerindeki (`LOC/<DİL>/…/*.XSO`) diyalog ve eşya/menü yazıları ile arayüz
  dizgeleri (`loc/strings/english.xml`) çeviri tablosuna aktarılıyor (`formats/nnitext`). Betik kimlikleri
  (`V_180`, `OPEN`, `@Flag_Inv`) aynı betiğin Japonca kopyasıyla karşılaştırılarak ayıklanır. Gerçek oyunda
  İngilizce kaynakla 10.787 satır. Mod: `data-en.ni`, `data-en.na` (değişen betikler sona eklenir) ve `english.xml`.
- **CPK/FMSB biçimi:** CRI CPK arşivleri okunuyor ve değişen dosyalarla yeniden kuruluyor; CRILAYLA sıkıştırması
  açılıyor (`core/archives/cpk.py`). MsgSheet (`MsgSheet/*.fms`) eklentisi (`formats/fmsb`): renk,
  eğik yazı, ad değişkeni, vurgu gibi kodlar `⟦n⟧` olur. Gerçek oyunda İngilizce kaynakla 49.242 satır. Mod yalnızca
  `<oyun>_US.CPK`; ana arşivdeki Japonca sayfalar otomatik atlanır.
- İki oyunun fontunda olmayan `ğ Ğ ş Ş ı İ` dışa aktarmada g, s, i, I'ya dönüştürülür (`ç ö ü` korunur).
- Motor tahmini: "NNI" ve "CPK / CRI".

### Bilinen sınırlar
- İki oyunda da mod henüz cihazda denenmedi (TECH_DEBT 71). CPK/FMSB biçiminde metin aktarma ~27 sn sürer
  (saf Python CRILAYLA, TECH_DEBT 72). NNI açılış videosu altyazısı (`.srt`) ve CPK/FMSB yardım resimleri
  aktarılmıyor (TECH_DEBT 73).

## [0.35.0] — 2026-11-01 — Çeviri sayfası: düzenleme paneli ve semboller

### Eklendi
- **Düzenleme paneli:** seçili satırın özgün ve çeviri metni ayrı bir panelde düzenlenir. Panel **altta**, **sağda** ya
  da **kapalı** olabilir (üç durumlu düğmeler, Ctrl+Alt+B / Ctrl+Alt+R); seçim ve bölme oranları hatırlanır. Pencere
  küçükse panel kendiliğinden uyum sağlar (dar pencerede "sağda" yerine altta, altta sığmıyorsa sağda, ikisi de
  yetmiyorsa gizli); seçiminiz değişmez.
  Enter kaydeder, Shift+Enter yeni satır açar, Esc kayıtlı hâle döndürür; Alt+↑/↓ önceki/sonraki satır. Panel kaydı
  tablo düzenlemesiyle aynı yoldan geçer (geçmiş ve geri alma aynen çalışır); bekleyen metin satır değişince, panel
  kapanınca, makine çevirisi başlayınca, proje değişince ve pencere kapanırken kaydedilir.
- **Sembolleri göster/gizle** (Ctrl+Shift+8; araç çubuğu, Görünüm menüsü ve durum çubuğu): boşluk `·`, satır sonu `¶`,
  sekme `→`, bölünmez boşluk `°`; satır sonundaki boşluklar uyarı zeminiyle işaretlenir. Tabloda ve panelde çalışır.
- **Metin hizası** (sola/ortaya/sağa; Ctrl+L / Ctrl+E / Ctrl+R): tablo ve panelde, yalnızca görünüm; metne boşluk eklenmez.
- **Kontrol kodu çipleri:** tabloda `⟦1⟧` yerine koda göre renkli ve simgeli çip (satır sonu ↵, sayfa sonu §, değişken ◆,
  sembol ★, biçim ●, diğer ◇); türler Kontrol Et → Sığdırma tablosundan gelir. Paneldeki çipe tıklamak kodu imlece ekler.
- **Panel sayacı:** Sığdırma sınırı varsa "Satır 23/40 · Sayfa 3/4" (aşılınca renkli), yalnızca `max_length` varsa "N/sınır",
  yoksa karakter sayısı; orijinalde olmayan satır sonu boşluğu için uyarı.
- **Durum çubuğu:** panelin imleç konumu ("Satır 3 · Sütun 14", yalnızca panel odaktayken) ve ¶ düğmesi.
- 7 yeni simge (Lucide 1.66.0): `pilcrow`, `align-left/center/right`, `panel-bottom`, `panel-right`, `chevron-up`.

### Değişti
- Çeviri tablosunun Özgün ve Çeviri hücreleri çipli/sembollü çizilir (hücre düzenleyicisi aynı); çizilen HTML sınırlı bir
  ön bellekte tutulur, 5.000 satırda ölçüm akıcıdır.
- `fit.split_lines` herkese açık yapıldı (önceden `_split_lines` başka modülden içe aktarılıyordu).

## [0.34.0] — 2026-10-31 — Arayüz altyapısı

### Eklendi
- **Simge sistemi** (`gui/icons.py`): Lucide simgeleri (ISC lisansı, `gui/icons/` altında SVG dosyaları, sürüm
  `icons/README.md`'de) temaya uyan renkte ve yüksek DPI'da keskin çizilir; açık/koyu tema değişince yenilenir. Yeni
  bağımlılık yok, çalışma sırasında hiçbir şey indirilmez. Eksik ya da bozuk SVG uygulamayı durdurmaz.
- **Kenar çubuğu:** her adımın simgesi ve sağında rozeti var (eklenen dosya sayısı, bulunan metin dosyası sayısı, çevrilen
  yüzde, denetimdeki hata+uyarı sayısı); tamamlanan adımın simgesi onay işaretine döner. Üstte proje adı ve
  oyun · TitleID · sürüm bilgisi görünür (uzunsa kısaltılır, tamamı ipucunda).
- **Durum çubuğu bölmeleri:** satır sayısı, ilerleme çubuğu, hatalı satır sayısı (tıklayınca Kontrol Et açılır),
  çeviri sağlayıcısı (Ollama · model / DeepL) ve kayıt durumu. Bölmeler yalnızca anlamlıyken görünür; geçici
  iletiler ve “Yeni sürüm” rozeti eskisi gibi çalışır.
- **Windows vurgu rengi:** “Sistem” temasında Windows'un vurgu rengi kullanılır (kontrast yetersizse sabit renge
  dönülür); Açık/Koyu elle seçilince sabit renkler kullanılır.
- Düğmelere simge eklendi (metinler aynı); sayfa başlıklarının yanında adım simgesi var.

### Değişti
- “i” bilgi düğmeleri kalktı; bilgi metni kaybolmadan başlığın üstüne gelince ipucu olarak görünür.
- Sayfa başlıkları numarasız (“Çevir”, “Kontrol Et” …); başlığı tekrarlayan kısa açıklama satırları silindi.
- Çeviri tablosundan yapılan her düzenlemeden sonra kenar çubuğu rozeti ve durum çubuğu anında güncellenir.
- Tema: alan çerçevesi `QSpinBox`'a da uygulandı; devre dışı alanlar soluk gösterilir.

## [0.33.0] — 2026-10-31 — MSBT oyunu: derece resimleri Türkçe

### Eklendi
- **Resimdeki yazıların çevirisi (MSBT oyunu):** Sonuç ekranındaki derece yazıları
  metin değil, bir dokuya çizilmiş resimdir. Dışa aktarma
  bu yazıları, projedeki derece satırlarının çevirisinden, oyunun kendi fontuyla ve
  özgün renklerle yeniden çizer; redakte edilen derece adı resme de yansır. Çevrilmemiş derecenin resmine dokunulmaz.
- `core/fontpatch/switchtex.py`: Switch GPU dokularının block-linear düzenini çözen/geri yazan kodlayıcı (Tegra X1 GOB
  düzeni; dolgu ve dosya sonu baytları korunur) ve oyunun zstd çerçeve ayarlarıyla (2 MB pencere, sağlama toplamı)
  yeniden paketleme. Biçim notları: ayrı belge (depoda artık yok).
- Atlas SHA-1 özetiyle tanınır; oyunun başka sürümünde resim farklıysa dosyaya dokunulmaz ve uyarı verilir.

## [0.32.0] — 2026-10-31 — Metin sığdırma

### Eklendi
- **Satır ve sayfa sınırı denetimi** (Kontrol Et → yeni **Sığdırma** sekmesi): "Satırda en çok karakter" ve "Sayfada en çok satır"
  girilince Denetle üç yeni uyarı bulur: `Satır uzun`, `Sayfa uzun`, `Kötü bölünme` (gereksiz kısa kesilmiş satır). Sınır
  karakterle ölçülür (piksel değil, font gerekmez). Proje sınırı ve dosya başına ayrı sınır vardır; **Orijinalden öğren**
  orijinal metinlerden öneri üretir. Sınır yokken (veya Sığdırmayı aç kapalıyken) hiçbir şey yapılmaz.
- **Otomatik bölme:** Programla Düzelt, sorunlu sayfayı noktalamadan, yoksa kelime bitiminden dengeli böler; kelime ortasından
  bölmez, sorunsuz sayfaya dokunmaz, sayfa sonu kodlarının sayısını ve yerini değiştirmez, satır sonu kodlu sayfalarda kod
  sayısını ve sırasını sabit tutar. Orijinalde de olan kısa bölünme (menü, liste) sorun sayılmaz; içinde boş satır ya da
  sekme olan sayfa birleştirilmez, olduğu gibi kalır.
- **Kontrol kodu türleri** (satır sonu, sayfa sonu, değişken, sembol, biçim, diğer): kodun etiketinden tahmin edilir, sekmedeki
  tablodan düzeltilir; uzunluk hesabı türe göre yapılır (değişken birkaç, sembol bir karakter, biçim sıfır).
- **Temizlik seçenekleri** (yalnızca orijinalde olmayan kalıba dokunur): gereksiz boşluk, noktalama öncesi boşluk, tekrarlı noktalama.
- **Sığmayanlar:** Sınıra sığdırılamayan satırlar (tek kelime sınırdan uzun, sayfa çok kalabalık) yerelde değişmeden bırakılır ve
  Otomatik Düzelt ile kısaltılmak üzere modele gider; dönen sonuç sınıra sığmazsa eski çeviri korunur. Başka bir sorun için
  düzeltilen satır, sınır yüzünden reddedilmez.

### Değişti
- Bir satıra satır/sayfa sınırı uygulanıyorsa eski **Satır sonu** denetimi (satır sayısı özgünle aynı olmalı) o satır için
  kapanır; satır sayısını sınırlar belirler. Sınır yoksa eski davranış aynen sürer.
- Tema: sayı kutuları (QSpinBox) koyu/açık temada diğer alanlarla uyumlu çizilir.

## [0.31.18] — 2026-10-31 — FSD/MSG biçimi: terminoloji ve Hareket listesi

### Eklendi
- Ek terim dosyası: grafik ve metin çevirilerinin ortak terim listesi (onaylandı).
- FSD/MSG oyununun Hareket ekranının sol listesi (`status_u/act_init.dat`, `status/act_init.dat`) Türkçeleştirildi;
  hareket adları açıklama sayfalarının başlıklarıyla aynıdır (adlar oyundan alınmıştır).

- Kullanıcı grafikleri (`temiz`) dosya özellikleri değişse de yüklenir: boyutu farklıysa özgün boya ölçeklenir,
  saydamlık kaydedilmemişse özgünün alfa kanalı korunur (önceden boyutu farklı sayfa sessizce atlanıyordu).
- Ek çeviri dosyası: görev, gizli görev ve dükkân sayfalarının metinleri ve Türkçeleri.
  Proje metinleri ve terminolojiyle karşılaştırılarak gözden geçirildi: tırnaksız özel adlar, çevrilmeyen özel adlar,
  eşya ve mekân terimleri, "yaşam gücü" tutarlılığı.

### Düzeltildi
- "görev başla" → "göreve başla"; grafiklerde Devil Trigger → Şeytan Tetiği, UnderWorld → Yeraltı Dünyası.
- Çeviri tablosunda ekrandan uzun bir satırın (uzun paragraf) sonuna inilemiyordu; dikey kaydırma artık piksel
  piksel.

## [0.31.17] — 2026-10-31 — Switch oyun fontlarına Türkçe harf ekleme

### Eklendi
- **Kontrol Et → Fontları Tara** artık Switch oyunlarının gömülü fontlarını (`mesg/Font/*.bfttf.zs`,
  `*.bfotf.zs`) da bulur ve eksik Türkçe harfleri raporlar. Font yaması açıksa dışa aktarma bu fontlara
  `ı İ ş Ş ğ Ğ` harflerini kendi çizimlerinden türeterek ekler (`core/fontpatch/switchfont.py` artık
  dışa aktarmaya bağlı). Yalnızca ASCII taşıyan Çince/Korece fontlar Latin metin fontu sayılmaz, yamalanmaz.
  Bir MSBT oyununda menüdeki `ş` kutu olarak çiziliyordu ve `İ` başka bir fonttan geliyordu; oyunun 12 Latin
  fontu yamalandı.

### Değişti
- **5. Dışa Aktar** ekranı, fontlarda eksik Türkçe harf olduğu ve font yaması kapalı olduğu hâlde harfler
  dönüştürülmüyorsa uyarır. Daha önce yama kutusu varsayılan olarak kapalıydı ve dışa aktarma sessizce
  yamasız mod üretiyordu (bir MSBT oyununda kullanıcı fontlu modu yeniden üretince harfler yine kutu çıktı).

## [0.31.16] — 2026-10-30 — Mod, aynı dilin diğer bölge klasörlerine de yazılır

### Düzeltildi
- LMS düzenindeki oyunlarda (`mesg/US/USen/…`) mod yalnızca kaynak dilin klasörünü değiştiriyordu. Switch
  oyunu dil klasörünü konsolun dilinden seçtiği için "English (UK)" seçili konsolda oyun `EU/EUen` klasörünü okuyor
  ve mod hiç görünmüyordu (bir MSBT oyunu). Dışa aktarma artık çeviriyi aynı dilin diğer bölge kopyalarına
  (`EU/EUen`, `US/USfr` → `EU/EUfr` …) da yazar. İkiz dosyanın kendi orijinali temel alınır; çevrilmeyen satırlar
  o bölgenin metninde kalır. Etiketleri kaynak dosyayla uyuşmayan ikiz dosya yazılmaz ve uyarı verilir.

## [0.31.15] — 2026-10-30 — Kopya (0.31.7–0.31.14) ile GitHub (0.31.7) birleştirildi

0.31.6'dan sonra iki yapay zekâ ayrı yönlerde ilerlemişti: GitHub'daki sürüm CSV'yi iki sütuna indirmiş, ayrı bir kopya
ise TXT/XLSX dış redaksiyonunu geliştirmişti. Bu sürüm ikisini tek yerde toplar.

### Eklendi (kopyadan)
- Dış redaksiyon/çeviri: TXT (varsayılan, üç sütun: orijinal, çeviri, düzeltme + grup), XLSX; "Redakte" durumu
  (şema 6); yazmadan önce önizleme; dış çeviri istemleri. Bul ve Değiştir: tek tek, kapsam, düzenli ifade.
- Addressables katalog CRC düzeltmesi (`core/export/addressables.py`); Switch yazı tipi yaması
  (`core/fontpatch/switchfont.py`); `sd_kontrol.py` / `SD Kontrol.bat` (SD kart denetimi).
- Daha ayrıntılısı aşağıdaki 0.31.14 … 0.31.7 girişlerinde.

### Değişti
- GitHub 0.31.7'nin iki sütunlu CSV'si (orijinal | ceviri) kopyanın TXT/XLSX tasarımıyla aynı amacı karşıladığı için kodu
  kopyanınkine bırakıldı; CSV hâlâ okunur. Bunun sonucu: içe aktarınca değişiklikler penceresinin otomatik açılması
  yerini yazmadan önce önizlemeye bıraktı.

## [0.31.14] — 2026-10-28 — Toplu bul ve değiştirmede kapsam, düzenli ifade ve önizleme

### Eklendi
- **Bul ve Değiştir** penceresinde **tek tek değiştirme**: “Sonrakini Bul” (F3) eşleşmeler arasında gezer,
  “Sonrakini Değiştir” yalnızca gösterilen satırı yazar ve sonraki eşleşmeye geçer. “Tümünü Değiştir”
  kalanların hepsini yazar. Tek tek yazımlar aynı iş kimliğini kullanır: **Ctrl+Z hepsini tek işlem** olarak
  geri alır.
- Pencerede geçerli eşleşmenin **dosya · anahtar**, **orijinal**, **şu anki** ve **yeni** metni gösterilir;
  altta “Eşleşme 3 / 12” sayacı ve ilk üç satırın önizlemesi bulunur.
- Pencere içinde **Ctrl+F** “Aranan” alanına gelir; “Aranan” alanında **Enter**, “Yerine” alanında **Enter**
  sırasıyla sonraki eşleşmeye geçer / sonrakini değiştirir.
- **Kapsam** seçimi eklendi: tüm satırlar, tabloda görünenler (süzgeç uygulanmış liste) veya seçili satırlar.
  Kullanılamayan kapsam (süzgeç yokken “görünenler”, seçim yokken “seçili satırlar”) listede pasif görünür.
- **Düzenli ifade (regex)** seçeneği: grup kullanılabilir, yerine yazılan metinde `\1`, `\2` … grup
  başvuruları çalışır. Geçersiz ifade pencere içinde anlaşılır bir hata olarak gösterilir ve değiştirme
  düğmeleri kapalı kalır.
- Çeviri tablosundaki toplu işlem düğmelerinin yanına **"Bul ve Değiştir…"** düğmesi eklendi.
- Çeviri tablosunun sağ tık menüsüne **"Satırı yerinde göster"** eklendi: aramada tek başına görünen satırın
  çevresini görebilmek için arama metni ve süzgeçler temizlenir, satır gerçek yerinde komşularıyla birlikte
  ekranın ortasına getirilir.

### Değişti
- Düz metin aramasında “Yerine” metni olduğu gibi yazılır (`\1` grup başvurusu sayılmaz); düzenli ifade
  kapalıyken `.` ve `[` gibi karakterler özel anlam taşımaz.
- Kontrol kodu (⟦1⟧ …) koruması düzenli ifadede de geçerlidir: kontrol kodunu bozacak satır değiştirilmez,
  atlanan satır sayısı özet satırında bildirilir.
- Arama metni silindiğinde veya süzgeçler değiştiğinde tablo artık başa dönmüyor: seçili satır görünür
  kalıyorsa görünüm o satırın olduğu yerde kalır.

### Düzeltildi
- **Bir Unity oyununda bazı fontlara Türkçe harfler eklenmiyordu.** TMP fontları `m_AtlasTextures` dizisini 4/8
  yuvalı yazar; kullanılmayan yuvaların `m_PathID` değeri `0`’dır. Yama bu boş yuvaları “birden çok
  atlas” sayıp fontu atlıyordu (`BAIJAMJUREE-LIGHT`, `BAIJAMJUREE-MEDIUM`, `KumbhSans-Medium`). Artık
  yalnızca gerçek doku başvuruları sayılır; boş yuvalar yok sayılır (`core/fontpatch/unity.py`).
- Fontta büyük harfli donor yoksa (`Ç`, `Ü`) `Ş`/`Ğ` artık üretilemiyordu. Aynı büyüklükteki donor
  bulunamazsa diğer büyüklükteki donor (`ç`, `ü`) kullanılır; çengel/breve büyük harfte büyütülmez,
  yalnızca taban harfin boyuna göre konumlandırılır (`core/fontpatch/tmp.py`).

## [0.31.13] — 2026-10-27 — Addressables katalog CRC düzeltmesi (Unity oyunu modu oyunda açılmıyordu)

### Düzeltildi
- Değiştirilen bir Unity Addressables paketi oyunda **hiç yüklenmiyordu**: katalogdaki
  `AssetBundleRequestOptions.m_Crc` sıfırdan farklıysa Addressables paketi
  `AssetBundle.LoadFromFileAsync(yol, crc)` ile açar ve yeniden yazılan paketin CRC'si
  tutmadığı için yükleme başarısız olur. Artık dışa aktarma, değiştirilen paketlerin
  katalog kayıtlarının CRC'sini sıfırlar ve düzeltilmiş `catalog.json`'ı moda ekler
  (`core/export/addressables.py`). Kayıt uzunlukları korunur (giriş verisi kayıtlara bayt
  ofsetiyle bağlıdır); yalnızca boyutu değişen dosyaların özgün boyutuyla eşleşen, CRC'si
  sıfırdan farklı kayıtlar düzeltilir.
- Bilgi dosyasına “Addressables katalog CRC düzeltmesi” satırı eklendi; katalog bulunamazsa
  veya düzeltilemezse dışa aktarma uyarı verir. Katalog yoksa/CRC gerekmiyorsa davranış eskisi gibidir.

## [0.31.12] — 2026-10-27 — Dış çeviri dosyaları (TXT/XLSX)

### Eklendi
- **Dış çeviri dosyası:** çeviriler TXT veya XLSX olarak dört sütunla dışa aktarılabilir: `orijinal`, `çeviri`,
  `yeni çeviri`, `grup`. Çevirmen ya da model yalnızca `yeni çeviri` sütununu doldurur; boş bıraktığı satırın
  mevcut çevirisi olduğu gibi kalır. `grup` salt okunur bağlamdır. Dosya adı varsayılan olarak `…_ceviri.txt` /
  `…_ceviri.xlsx` olur; parçalama ve gruba göre ayırma redaksiyonla aynıdır.
- Araçlar menüsüne **“Dış Çeviri Dosyası Oluştur (TXT/XLSX)…”** ve **“Dış Çeviriden İçe Aktar…”** eklendi.
  Çevir sayfasındaki düğme artık **“Dışa/İçe Aktar”**; menüsünde redaksiyon ve çeviri eylemleri birlikte durur.
  Sağ tık menüsünden de seçili satırlarla dış çeviri dosyası oluşturulabilir.
- Dış çeviriden içe aktarma, redaksiyonla aynı önizleme akışını kullanır: “Yaz” işareti, satır satır ret,
  “Yeni” hücresini düzenleme, “Tümünü Yaz / Hiçbirini Yazma”. Yazılan satırlar **Makine** durumu ve
  `translation-…` iş kimliğiyle kaydedilir; “Son İşin Değişiklikleri” veya Ctrl+Z ile geri alınabilir.

### Değişti
- `yeni çeviri` / `yeni ceviri` başlığı düzeltme sütunu olarak tanınır; başlık varsa sütun sırası oradan çözülür.
  Eski üç sütunlu TXT/XLSX dosyaları ve mevcut dış redaksiyon biçimi değişmeden okunmaya devam eder.
- İş etiketlerine “Dış çeviriden içe aktarma”, durum işaretlerine “dış çeviri” eklendi.

## [0.31.11] — 2026-10-27 — Redaksiyon önizlemesinde satır satır kabul, ret ve düzenleme

### Eklendi
- Dış redaksiyondan içe aktarma önizlemesine **“Yaz”** sütunu geldi: her satır varsayılan olarak işaretlidir;
  işareti kaldırılan satırın mevcut çevirisi ve durumu değişmez.
- **“Yeni”** hücresi artık düzenlenebilir (çift tıklama veya F2). Öneri beğenilmezse satır atlanmadan metin
  düzeltilebilir; hücredeki renkli sözcük farkı düzenlemeden sonra tazelenir.
- “Tümünü Yaz” ve “Hiçbirini Yazma” düğmeleriyle çok satırlı dosyalarda işaretler topluca değiştirilebilir.
- “Çevirilere Yaz (n)” düğmesindeki sayı gerçekten değişecek satırları gösterir; boş ya da önceki çeviriyle aynı
  kalan satırlar sayılmaz.

### Değişti
- Düzenlenen düzeltme, içe aktarmadaki model çıktısıyla aynı onarım/temizlikten geçer (`csvio.prepare_correction`:
  `repair_codes`, `clean_output`, `match_edges`). Boş bırakılan veya kontrol kodları uymayan satırlar yazılmadan
  önce uyarıyla durdurulur; kullanıcı satırı düzeltir ya da işaretini kaldırır.
- Yalnızca kabul edilen ve gerçekten değişen satırlar `Redakte` durumuyla yazılır.

## [0.31.10] — 2026-10-27 — Satır sonları tabloda gerçek satır olarak görünür

### Değişti
- Çeviri tablosunda ve “Kontrol Et” bulgu listesinde satır sonları artık “⏎” simgesiyle değil, ipucu
  önizlemesindeki gibi gerçek satır sonu olarak gösterilir. Hücre yüksekliği metnin satır sayısına göre ölçülür.
- “Metni kaydır” kapatıldığında satırlar tek satır yüksekliğinde kalır ve satır sonları boşluğa döner; böylece
  metnin ilk satırdan sonrası kaybolmaz.

## [0.31.9] — 2026-10-27 — Dış redaksiyonda grup bağlamı

### Eklendi
- **`grup` sütunu:** Dışa aktarılan TXT/XLSX dosyaları artık dördüncü sütun olarak satırın grubunu taşır
  (`UI`, `Dialogue`, dosya adı…). Redaksiyon modeli metnin menü/düğme mi, konuşma cümlesi mi olduğunu görüp
  üslubu buna göre seçer; “UI” satırları kısa etiket gibi, “Dialogue” satırları cümle gibi redakte edilir.
  Sütun salt okunurdur; içe aktarmada hiçbir zaman çeviriye yazılmaz.
- Aynı `(orijinal, çeviri)` çifti birden çok kez geçtiğinde `grup` sütunu doğru satırı seçer.

### Değişti
- TXT/XLSX başlığı `orijinal, çeviri, düzeltme, grup` oldu; hazır istemler grup bağlamını ve salt okunur sütun
  kuralını açıklar. Eski üç sütunlu dosyalar ve eski CSV dosyaları değişmeden okunur; grup adı tanınmasa bile
  düzeltmeden sonraki son sütun bağlam sayılır.

## [0.31.8] — 2026-10-27 — Redakte durumu ve XLSX ile dış redaksiyon

### Eklendi
- **“Redakte” durumu:** dış redaksiyondan içe aktarılan düzeltmeler artık makine çevirisi sayılmaz; yeni
  `Status.REDACTED` durumuyla yazılır. Redakte satırlar ilerlemede çevrilmiş sayılır, oyuna aktarılır ve
  onaylanabilir. Durum süzgecinde yalnızca o durumda satır varsa görünür.
- Onaylı satırlar da redakte edilebilir; içe aktarmayı onayladığınızda durumları “Redakte” olur. Redakte metin
  çeviri belleğine `human` kaynağıyla yazılır, böylece makine çevirisi onu ezmez.
- **XLSX dışa aktarma:** Dışa aktarma penceresinde CSV'nin yerini Excel'de açılan XLSX aldı. TXT'deki gibi üç
  sütun (`orijinal`, `çeviri`, `düzeltme`); hücrelerdeki gerçek satır sonları korunur, başlık kalın ve
  dondurulmuştur. TXT varsayılan biçim olarak kaldı.
- XLSX dosyaları yeniden içe aktarılabilir (Excel'de elle doldurup geri yükleme). Biçim uzantıya değil ZIP
  imzasına bakılarak tanınır.
- Proje şeması 6. sürüme yükseltildi (`text_entries` CHECK kısıtına `redacted` eklendi); göç eski projeleri ve
  çeviri geçmişini korur.

### Değişti
- Eski CSV biçimi artık dışa aktarma seçeneği değil; yalnızca eski dosyalar için içe aktarmada okunur.

## [0.31.7] — 2026-10-27 — TXT ile üç sütunlu dış redaksiyon

### Eklendi
- **TXT dış redaksiyon (varsayılan):** Dışa aktarma penceresi artık TXT/CSV seçtirir; TXT, sekme ayraçlı üç
  sütundur: `orijinal`, `çeviri`, `düzeltme`. Model yalnızca `düzeltme` sütununu doldurur; boş bıraktığı satırın
  mevcut çevirisi korunur. Böylece modelin `id`/`anahtar` sütunlarını ve çeviri metnindeki tırnakları yeniden
  yazması gerekmez; içerikteki yoğun kontrol kodları daha az bozulur.
- TXT içe aktarmada satırlar `(orijinal, çeviri)` çiftiyle, çift tutmazsa benzersiz orijinal veya çeviri metniyle
  eşleşir. Aynı metin birden çok kez geçiyorsa dosya sırasıyla eşleştirilir; belirsiz eşleşme yazılmaz ve
  özetlenir. Hücrelerdeki `\n`, `\t`, `\\` kaçışları korunur; ``` çiti, öndeki açıklama ve İngilizceye çevrilmiş
  sütun adları tanınır.
- Dolu `düzeltme` mevcut çevirinin yerine geçer; boş düzeltme “değişmeyecek” olarak sayılır (hata değildir).
  Kontrol kodu uymayan satır yazılmaz, eski çeviri korunur.
- **Yazmadan önce önizleme:** İçe aktarma, değişiklikleri “Satır / Orijinal / Önceki / Yeni” sütunlarıyla, sözcük
  farkları renkli olarak gösteren bir pencerede onaya sunar (özet: eşleşmeyen, kodu uymayan, onaylı satırlar).
  “Çevirilere Yaz” demeden hiçbir şey değişmez; yazıldıktan sonra aynı karşılaştırma “Son İşin Değişiklikleri”
  ve satır geçmişinde durur.
- Biçim, dosya uzantısına değil içeriğe bakılarak tanınır: `.txt` uzantılı eski CSV dosyaları da okunur.

### Değişti
- Çevir sayfasındaki **CSV** düğmesi **Redaksiyon** oldu; menü ve Araçlar menüsü “dış redaksiyon” olarak
  adlandırıldı. CSV biçimi (`id, anahtar, orijinal, ceviri`) seçenek olarak korunur.

## [0.31.7 · GitHub kolu] — 2026-10-30 — Sade iki sütunlu CSV (kopyadaki TXT/XLSX tasarımıyla birleştirilirken kodu kopyanınkine bırakıldı)

### Değişti
- **CSV artık iki sütunlu:** `orijinal` | `ceviri`. Satır kimliği, anahtar ve dosya adı yazılmaz; sohbet modelleri
  bunları sık sık bozuyordu. İçe aktarırken satırlar orijinal metne göre eşleşir (boşluk, noktalama, büyük/küçük
  harf ve `[1]` gibi kod yazımı farkları tolere edilir). Aynı orijinal birden çok satırda geçiyorsa dosyadaki
  sırayla ve çevirisi en çok benzeyen satıra bağlanır. 0.31.6'dan kalma `id` sütunlu dosyalar yine okunur.
- Hazır istem yeni biçime göre güncellendi.

### Eklendi
- CSV içe aktarılır aktarılmaz **değişiklikler penceresi kendiliğinden açılır**: redaksiyonda hangi satırların
  ne olarak değiştiği (sözcük sözcük) görünür, istenenler orada geri alınır (Ctrl+Z hepsini birden alır).
- Eşleşmeyen satırlar (orijinali projede bulunmayan) özetlenir.

## [0.31.6] — 2026-10-26 — CSV ile dış redaksiyon, Ctrl+Z

### Eklendi
- **CSV dışa/içe aktarma:** Çevir sayfasındaki **CSV** düğmesi, Araçlar menüsü ve sağ tık → “Seçili satırları
  CSV olarak dışa aktar”. Seçili, tabloda görünen veya tüm satırlar `id, anahtar, orijinal, ceviri` sütunlarıyla
  yazılır; istenirse her grup ayrı dosyaya (`ad_Dialogue.csv`, `ad_UI.csv` …) yazılır ve/veya 150 satırlık
  parçalara bölünür. Dosyayla birlikte bir sohbet modeline verilecek hazır istem
  pencerede gösterilir ve kaydedince panoya kopyalanır (projedeki redaksiyon talimatı da eklenir).
- İçe aktarmada birden çok parça birlikte seçilebilir. Satırlar kimlikle eşleşir; modelin eklediği ```csv çiti,
  açıklama, noktalı virgül ayraç, “Çeviri”/“translation” sütun adı ve Excel'in Türkçe kodlaması tanınır. Fazla
  etiket ve `[1]` gibi bozuk kod yazımları programca düzeltilir; kontrol kodu uymayan, orijinali farklı veya boş
  satırlar yazılmaz ve yazmadan önce özetlenir. Değişiklikler “Son İşin Değişiklikleri”nden görülüp geri alınabilir.
- **Ctrl+Z (Düzen → Geri Al):** son işlemi geri alır: elle düzenleme, onaylama, onay kaldırma, makine çevirisi /
  redaksiyon (parçaları tek işlem), bul ve değiştir, otomatik düzeltme, CSV içe aktarma, geri alma. Menüde neyin
  geri alınacağı yazar. Oturumdaki son 100 işlem tutulur.

### Kaldırıldı
- Çeviri tablosunun altındaki düzenleme paneli; tablo artık bütün alanı kullanır. Çeviri hücreye çift tıklayarak
  (veya F2) yazılır.

## [0.31.5] — 2026-10-26 — Gemma 4'ün düşünme işaretleri

### Düzeltildi
- Hugging Face'ten içe aktarılan Gemma 4 sürümlerinde Ollama "thinking" yeteneğini tanımadığı için düşünme modu
  kapatılamıyor ve model düşüncesini yanıtın içine yazabiliyordu. Gemma 4'ün kanal işaretleri
  (`<|channel>thought … <channel|>`) de atlanır; yanıttaki her JSON nesnesi denenir, düşünürken yazılmış taslak
  varsa son geçerli nesne alınır (taslaktaki süslü parantezler artık okumayı bozmaz).

## [0.31.4] — 2026-10-26 — Hugging Face'ten indirilen modellerle çalışma

### Düzeltildi
- Hugging Face'ten indirilen modeller (ör. `hf.co/unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q3_K_M`) Ollama sohbetinde
  çalıştığı hâlde uygulamada "Model istenen biçimde (JSON) yanıt vermedi" hatası veriyordu. Yanıt artık daha
  hoşgörülü okunur: JSON'un önündeki düşünme bölümü (`<think>…</think>`), kod çiti (```json) ve kısa açıklamalar
  atlanır.
- Yanıt yine okunamazsa modelin ne yazdığının başı günlüğe yazılır (Yardım → Log Klasörünü Aç); yanıt uzunluk
  sınırında kesildiyse (uzun düşünme bölümü) bu ayrıca söylenir.

## [0.31.3] — 2026-10-25 — Değişiklikler penceresi, Kontrol Et listesi, onayı kaldırma

### Düzeltildi
- **Değişiklikler penceresi** ("Son İşin Değişiklikleri"): uzun satır adı (ör. bağlam ya da yol biçimli anahtar)
  "Satır" sütununu binlerce piksele genişletiyor, Orijinal/Önceki/Yeni sütunları birkaç piksele sıkışıp harf harf
  alt alta yazılıyordu. "Satır" sütunu artık en çok 240 px, tek satır, baştan kısaltılır (tamamı ipucunda);
  satır yükseklikleri sütunlar son genişliğini aldıktan sonra ölçülür.
- **Kontrol Et listesi**: açıklama, orijinal ve çeviri hücreye sığmayınca kesiliyordu; artık alt satıra kayar,
  satır yüksekliği metne göre ayarlanır (pencere boyutu değişince de). "Kod yeri" ve "Fazla etiket" açıklamaları
  kısaldı.
- **Onaylı satırlara redaksiyon**: sağ tık menüsü onaylı satırları saymadığı için "Seçili satırları talimatla
  düzelt…" (0) ve pasif kalıyordu. Artık sayılır; pencere açılınca seçilenlerin hepsi onaylıysa "Onayladığım
  satırlara da uygula" kendiliğinden işaretlenir.

### Eklendi
- Sağ tık → **Onayı kaldır**: yanlışlıkla düzenlenip onaylanmış satırları metnine dokunmadan "Makine" durumuna
  döndürür.

### Değişti
- Düzenleme panelindeki "Önceki / Sonraki" satırları kaldırıldı (bağlam tabloda zaten görünüyor; panel sadeleşti).

### Doğrulandı
- Yeni testler: değişiklikler penceresinde uzun satır adıyla metin sütunları ≥ 150 px (eski kodda "Satır" 3.629 px,
  diğerleri 100 px çıkıyordu), Kontrol Et listesinde uzun metin alt satıra kayar, onaylı satıra redaksiyon ve onayı
  kaldırma.

## [0.31.2] — 2026-10-25 — Çeviri ekranında hizalama, boşluk ve sadelik

Kullanıcının 1920×990 ekran görüntüsünde görülen düzen hataları. Testler işlevi doğruluyordu ama düzeni
ölçmüyordu; ekran görüntüleri de kısa anahtarlı küçük örnekle alınmıştı.

### Düzeltildi
- **Düzenleme paneli:** "Orijinal" ve "Çeviri" kutuları farklı yükseklikte duruyor, aralarında ve üstlerinde
  büyük boş alanlar açılıyordu. Artık tek ızgarada, aynı hizada; panel büyüyünce yalnızca kutular uzar.
- Bölme, panelin içeriği sığacak kadar yer ayırır (tabloya en az 120 px kalır); kullanıcı bölme çubuğunu
  sürüklerse onun ayarı korunur.
- **Uzun anahtarlar** (ör. `<ad>/<bölüm>\Conversations\…`) "Metni kaydır" açıkken satırı dört
  satır yüksekliğe çıkarıyordu. Anahtar ve Dosya sütunları artık hep tek satır, baştan kısaltılır; tamamı ipucunda.
- Paneldeki satır bilgisi anahtarın yalnızca sonunu gösterir ("…/<kimlik>_01/conversation/2"); tamamı ipucunda.
- Üstteki ilerleme çubuğu "Çevrilen" yazısının yanına taşındı (sağda düğme gibi duruyordu); yüzde yazılır.
- "Görünüm" düğmesinde açılır ok yazının üstüne biniyordu.
- Uzunluk açıklaması kısaldı: "71 karakter · orijinal 51 · belirgin uzun, kutuya sığmayabilir".

### Doğrulandı
- Yeni düzen testleri (`tests/test_layout.py`, 1920×990 ve 1180×780, uzun anahtarlarla): kutular aynı hizada, panelde
  boş alan yok, panel kaydırmasız sığıyor, uzun anahtar satırı uzatmıyor, ilerleme çubuğu yazısının yanında. Eski
  kodda bu testlerin çoğu başarısız oluyordu. Testler iki yazı boyutunda (10 ve 12 punto) çalışır: Windows CI'da
  daha iri yazı tipiyle panelin yine kaydırma çubuğu çıkardığı yakalandı; panelin gereken yüksekliği her düzen
  değişikliğinde yeniden hesaplanarak düzeltildi.

## [0.31.1] — 2026-10-25 — İptal anında çalışır, takılan Ollama anlaşılır, yanlış yerdeki satır sonu kodu

Uzun bir redaksiyonda Ollama 52 dakika yanıt vermedi ve "İptal" 10 dakikadan uzun sürdü; gemma4:26b'nin
redaksiyon çıktısında (60 satır) 11 satırda satır sonu kodu sona taşınmış, 5 satıra `</div>` eklenmişti. Bu sürüm
bunları ele alır.

### Düzeltildi
- **İptal anında çalışır:** Ollama'ya istek akış (stream) olarak gönderilir; iptal istenince süren istek
  beklenmeden kesilir (eskiden yanıtın bitmesi, takılmada 10 dakika × 3 deneme beklenebiliyordu). Düğme
  "Durduruluyor…" der.
- **Takılan Ollama anlaşılır:** Ollama 5 dakika boyunca hiç parça üretmezse iş durur ve ne yapılacağı söylenir
  (Ollama'yı yeniden başlatın, `ollama ps` ile modelin ekran kartına sığdığına bakın). Uzun ama ilerleyen
  yanıtlar kesilmez. Biten partiler kayıtlı kalır, iş kaldığı yerden sürer.
- **Satır sonu kodlarından biri ortada, biri sonda kalmışsa** artık "Kod yeri" uyarısı verilir (tabloda
  camgöbeği). Program bunu oranla bölerek düzeltmez (cümleyi bozardı); "Otomatik Düzelt…" modele açık talimatla
  düzelttirir.
- **Halüsinasyon önlemi (redaksiyon ve yeniden çeviri):** satırın zaten çevirisi varken modelin sonucu şu
  belirtilerden biri varsa yazılmaz: Türkçe yerine İngilizce yazılmış ("You're crazy! Don't you think it's a bit
  risky?"), orijinalden ve eski çeviriden çok uzun (uydurma ekleme, komşu satırın metni), çok kısa (cümlenin yarısı
  başka satıra kaçmış), aynı sözcük çifti tekrar tekrar ("türlü türlü … türlü türlü"). Model bir kez sorunu
  söylenerek yeniden istenir; yine olmazsa eski çeviri korunur ("denetimden geçmedi" örneklerinde nedeni görünür).
  Örnekler gemma4:12b'nin gerçek redaksiyon çıktılarından; eşikler doğal kısaltma ve uzatmaları reddetmeyecek
  kadar gevşek (`core/translate/guards.py`).
- **Redaksiyon ve yeniden çeviride**, iyi bir çevirinin yerine satır sonu kodu sona taşınmış bir sonuç
  yazılmaz: model bir kez açık talimatla yeniden istenir, yine olmazsa eski çeviri korunur ("denetimden geçmedi"
  sayısında görünür).

## [0.31.0] — 2026-10-25 — Çeviri editörü, programla düzeltme, kurtarma kopyası, CI ve taşınabilir paket

Programın baştan sona denetimi yapıldı; bulgular ve yol haritası `docs/DENETIM.md`'de. Bu sürüm yol haritasının
A–E aşamalarının tamamıdır. Çeviri ekranında Subtitle Workshop ve Aegisub'daki "ızgara + düzenleme kutusu +
klavyeyle ilerleme" akışı örnek alındı.

### Eklendi — Kontrol Et (B)
- **Programla Düzelt:** model kullanmadan, programın kesin yapabildiği düzeltmeler: baştaki/sondaki boşluk;
  satır sonu sayısı özgünle tutmuyorsa çeviri sözcük sınırlarından dengeli satırlara yeniden bölünür; aynı türden
  kontrol kodlarının (ör. iki "Satır sonu") karışmış sırası düzeltilir; çeviride İngilizce kalmış sözlük terimi
  karşılığıyla değiştirilir ("Sheriff'e" → "Şerif'e", ek korunur). Anlam gerektiren sorunlar olduğu gibi kalır ve
  kaç satır olduğu söylenir.
- **Otomatik Düzelt** önce aynı program düzeltmelerini yapar, satırı yeniden denetler; modele yalnızca hâlâ kalan
  sorunlar gider (daha az satır, daha hızlı).
- Bulgu listesinde **Orijinal** ve **Çeviri** sütunları; çift tıklama (veya Enter) **tam o satırı** çeviri
  ekranında açar ve düzenleme kutusuna odaklanır (filtre gizliyorsa temizlenir; eskiden anahtarla arama yapılıyordu
  ve aynı anahtar başka dosyada da olabiliyordu).
- Kontrol Et iki sekmede: **Satır denetimi** ve **Font ve harfler**.

### Eklendi — Model çıktısı temizliği ve sorun renkleri
- **Temizlik katmanı:** her model sonucu yazılmadan önce özgünde olmayan HTML/XML etiketleri (`<div>`, `<p>`,
  `<br>` …) ve `&nbsp;` gibi varlıklar, özgünde olmayan veya fazladan tekrarlanan `⟦n⟧` kodları atılır; özgünde
  cümlenin ortasında duran satır sonu kodları çeviride en sona yığılmışsa metin sözcük sınırlarından özgündeki
  oranlarla bölünüp kodlar araya yerleştirilir. İş bitince kaç satırın temizlendiği söylenir.
- Ollama istemine "etiket ekleme, satır sonu kodunu sona taşıma" kuralı eklendi.
- Kontrol Et'e iki yeni bulgu: **Fazla etiket** (hata) ve **Kod yeri** (uyarı); ikisi de "Programla Düzelt" ile
  düzelir. Düzenleme panelinde aynı sorunlar yazarken gösterilir ve **Temizle** düğmesi çıkar.
- **Sorunları renkle göster:** çeviri tablosunda çeviri metni sorun türüne göre renklenir (kod hatası kırmızı,
  fazla etiket mor, uzunluk sınırı turuncu, satır sonu/kod yeri camgöbeği, olası taşma sarı-kahve); ayrıntı
  satırın ipucunda. Durum süzgecine **Sorunlu (renkli) satırlar** eklendi. Görünüm menüsünden kapatılabilir.

### Eklendi — Proje güvenliği (C)
- **Kurtarma kopyası:** henüz kaydedilmemiş yeni projede değişiklik varsa her dakika bir kopya
  `%LOCALAPPDATA%\NXCeviri\kurtarma`'ya yazılır. Program çöker veya elektrik kesilirse sonraki açılışta
  "Kaydedilmemiş proje bulundu" sorusu gelir: Kurtar / Sil / Sonra. Proje kaydedilince veya bilerek kapatılınca
  kopya silinir. Aynı anda açık iki pencere birbirinin kopyasını önermez.
- **Dosya → Son Projeler** (son 8 proje; diskte olmayanlar gösterilmez; listeyi temizleme).

### Eklendi — Mimari ve paket (D, E)
- **Testler GitHub Actions'ta Windows'ta** çalışır (ruff, mypy, pytest) — her pull request'te ve sürüm
  yayımlanmadan önce; testler geçmezse release oluşmaz.
- **Taşınabilir Windows paketi** (PyInstaller, `packaging/NXCeviri.spec`): her release'e
  `NXCeviri-<sürüm>-windows.zip` eklenir; açıp `NXCeviri.exe`'yi çalıştırmak yeterli, Python gerekmez. Paket
  sürümünde "Güncellemeleri Denetle" sürüm sayfasını açar; açılışta yeni sürüm varsa "— İndir" düğmesi çıkar.
- `ARCHITECTURE.md`: ayarların nerede durduğu tablosu (QSettings / proje / keyring) ve 0.31.0 kararları.

### Değişti — mimari
- `main_window.py` bölünmeye başladı: makine işi iletileri `gui/jobs.py`'ye, son projeler `gui/recent.py`'ye
  taşındı; kurtarma `gui/recovery.py`'de. Davranış değişmedi; kalan bölme TECH_DEBT 69'da.

### Eklendi — Çeviri editörü (A)
- **Satır düzenleme paneli** (çeviri tablosunun altında, bölme çubuğuyla boyutlanır; Görünüm menüsünden açılıp
  kapanır): özgün metin, sahnede önceki ve sonraki satır (çevirileriyle), çeviri kutusu, kontrol kodu düğmeleri
  (tıklayınca imlecin yerine eklenir, anlamı ipucunda), yazarken anlık denetim (eksik/fazla/sırası bozuk kod,
  toplam ve satır satır uzunluk, sınır ve özgüne göre uzunluk uyarısı).
- **Klavyeyle çalışma:** Ctrl+Enter kaydet, onayla ve sonraki satır · Alt+↑/↓ önceki/sonraki satır (değişiklik
  satırdan çıkarken kaydedilir) · F3 sonraki bakılacak (onaylanmamış) satır · Esc kaydedilmemiş değişikliği geri al
  · Ctrl+F ara · Ctrl+H bul ve değiştir. Komutlar yeni **Düzen** menüsünde de var.
- **Onayla:** makine çevirisini değiştirmeden onaylama; sağ tık menüsünden seçili satırlar topluca onaylanır.
- **Bul ve değiştir** (Ctrl+H): yalnızca çevirilerde; büyük/küçük harf, tam sözcük, yalnızca görünen satırlar;
  yazdıkça kaç satırın değişeceği görünür; kontrol kodunu bozacak değişiklik atlanır; onaylı satırlar onaylı kalır;
  değişiklik geçmişe yazılır, "Son İşin Değişiklikleri"nden geri alınır.
- `docs/DENETIM.md`: bulgular (önem dereceli) ve yol haritası.

### Değişti
- Bilgi bandı kapatılabilir; gereksiz açıklama satırı kaldırıldı; tablo/panel alanı büyüdü.
- Görünüm seçenekleri (düzenleme paneli, önceki çeviri sütunu, metni kaydır) tek "Görünüm" menü düğmesinde.
- Tarama özetinde yalnızca bulunan dosya türleri gösterilir (onlarca "0" kutusu kalktı).

### Düzeltildi
- En küçük pencere boyutunda (820×560) çeviri ekranındaki düğmeler tablonun üstüne biniyordu.
- Dar pencerede düzenleme panelinin kaydet düğmeleri kesiliyordu; artık ikinci satıra iner. Tablonun altındaki
  toplu işlem düğmelerinin adları kısaldı ("Seçilenlere Orijinal", "Seçilenleri Temizle").
- Çevirideki `<div>` gibi metinler ipuçlarında ve bilgi bantlarında biçim olarak yorumlanıp görünmez oluyordu;
  artık yazı olarak görünür.
- Güncelleyici, `pyproject.toml` baytları değişti diye (yalnızca sürüm numarası veya Windows satır sonları farklı
  olsa bile) her güncellemede paketleri yeniden kuruyordu; artık yalnızca bağımlılık listesi değişince kurar
  (Windows CI'da yakalandı).
- Sayfa kapandıktan sonra canlı izleme vurgusunun zamanlayıcısı silinmiş tabloya erişmeye çalışabiliyordu.

### Doğrulandı
- 646 testin tamamı Windows'ta (GitHub Actions) geçiyor (32 yeni); ruff ve mypy temiz. Çeviri ve Kontrol Et ekranları normal ve en küçük boyutta,
  açık ve koyu temada ekran görüntüsüyle denetlendi. Taşınabilir paket Linux'ta derlenip açıldı; Windows paketi
  release iş akışında derlenir (gerçek Windows'ta deneme TECH_DEBT 70).

## [0.30.0] — 2026-10-25 — Tabloda önceki çeviri ve redaksiyon işareti, canlı izleme, değişiklikleri dışa aktarma

### Eklendi
- **Önceki çeviri** sütunu (çeviri tablosunda “Önceki çeviri” kutusuyla açılır/kapanır): son yeniden çeviri, düzeltme
  veya otomatik düzeltmede değişen satırların önceki hâli, Çeviri sütununun yanında; çıkarılan sözcükler kırmızı ve
  üstü çizili. Durum süzgecinde **“Son işte değişenler”** seçeneği yalnızca bu satırları gösterir.
- **Durum sütununda işaret:** satırın son değişikliği bir işle yapıldıysa “Makine · redaksiyon”, “· otomatik
  düzeltme”, “· yeniden çeviri” yazar. Elle düzenleyince işaret kalkar.
- **Canlı izleme:** makine işi sürerken her parti tabloya yazıldığı anda o satırlar kısa süre sarı vurgulanır;
  ilerleme şeridindeki “Canlı izle” açıksa tablo yazılan satırlara kayar (tercih hatırlanır).
- Değişiklikler penceresinde **Dışa Aktar…**: Excel'de doğrudan açılan CSV (noktalı virgül ayraçlı, UTF-8) veya
  tarayıcıda açılan renkli karşılaştırma sayfası (HTML).

### Değişti
- Durum sütunu varsayılan genişliği arttı (işaretler kesilmeden okunsun); kayıtlı sütun genişlikleri korunur.

### Doğrulandı
- 614 test geçiyor (3 yeni); ruff ve mypy temiz. Tablo açık ve koyu temada ekran görüntüsüyle denetlendi.

## [0.29.0] — 2026-10-25 — Değişiklikleri görme ve geri alma, çeviri geçmişi, hazır talimatlar

### Eklendi
- **Çeviri geçmişi:** bir satırın çevirisi her değiştiğinde önceki metni, durumu ve açıklaması projeye kaydedilir
  (makine işleri, otomatik düzeltme, elle düzenleme, hazır çeviri aktarma; proje şeması 5). Eski projeler açılırken
  kendiliğinden güncellenir (öncesinde `.nxproj.bak` yedeği alınır).
- **Son İşin Değişiklikleri** penceresi: yeniden çeviri, talimatla düzeltme veya otomatik düzeltme bitince
  kendiliğinden açılır (çeviri işinde 3. Çevir sayfasındaki düğmeyle). Orijinal / Önceki / Yeni yan yana; çıkarılan
  sözcükler kırmızı ve üstü çizili, eklenenler yeşil. İşaretlenen satırlar önceki çevirisine ve durumuna döner.
- **Çeviri geçmişi…** (satıra sağ tık): satırın bütün değişiklikleri, hangi işle ve ne zaman yapıldığı; seçilen
  değişiklikten önceki hâle dönülür. Geri alma da geçmişe yazılır, yani geri alma da geri alınabilir.
- Talimatla düzeltmede **hazır talimatlar**: “Doğal konuşma dili (makine çevirisi izlerini temizle)”, “Kısalt”,
  “Hitap tutarlılığı (sen / siz)”. Seçilen talimat kutuya yazılır, sonra düzenlenebilir.

### Doğrulandı
- 611 test geçiyor (8 yeni: geçmiş, işe göre değişiklikler, geri alma, şema göçü, sözcük farkı, pencere akışı);
  ruff ve mypy temiz. Pencere açık/koyu temada ekran görüntüsüyle denetlendi.

## [0.28.1] — 2026-10-25 — Kontrol kodları: modele anlamı söylenir, sık bozulmalar onarılır, reddedilen öneri gösterilir

Bir Unity oyununda altyazı satırı (iki satır sonu kodlu) yeniden çevrilirken
model satır sonu kodlarını koruyamadı; yazılım öneriyi doğru biçimde reddetti, ama ne olduğunu göstermedi.

### Eklendi
- Modele her kontrol kodunun anlamı gider (`"codes": {"⟦1⟧": "Satır sonu"}`); istem satır sonunun Türkçe cümlede
  doğal bir kırılma yerine konmasını söyler.
- Sık bozulmalar denetimden önce onarılır: `[1]`, `【1】`, `{1}`, `⟦ 1 ⟧` → `⟦1⟧`; satır sonu kodu yerine yazılmış
  gerçek satır sonu veya `\n` yazısı (sayısı eksik kod sayısıyla tutuyorsa, sırayla) koda çevrilir. Onarılan
  sonuç yine aynı denetimden geçer.
- Yeniden istekte modele beklenen kod dizisi açıkça yazılır ("⟦1⟧ ⟦2⟧ bu sırayla ve birer kez").
- Öneri reddedilince mesajda satırın adı, nedeni ve modelin önerisi görünür (en çok 3 örnek); öneri elle
  düzeltilip kullanılabilir.

### Doğrulandı
- 4 yeni test; ruff ve mypy temiz. Gerçek modelde denenmedi.

## [0.28.0] — 2026-10-25 — Bağlamlı çeviri, yeniden çeviri, talimatla düzeltme, otomatik düzeltme, GitHub'dan güncelleme

Makine çevirileri "it, that, they, and" gibi her sözcüğü birebir çevirdiği için makine çevirisi gibi duruyordu; kısa
cevaplar ("Not me.") neye cevap olduğu bilinmeden çevriliyordu. Bir satırı yeniden çevirmek için çeviriyi silmek bile
yetmiyordu: çeviri belleği aynı çeviriyi geri getiriyordu.

### Eklendi
- **Bağlamlı çeviri:** her parti, sahnede hemen önceki 8 ve sonraki 3 satırla (varsa çevirileriyle) birlikte
  gönderilir. Partiler yalnızca aynı dosyada art arda gelen satırlardan kurulur. Önceki partide çevrilen satırlar
  sonraki partinin bağlamında yeni çevirileriyle görünür.
- **Türkçe üslup kuralları** (hedef Türkçe olduğunda istemde): özne zamirlerini düşür; "it/this/that/they"i her
  yerde bu/şu/o/onlar diye çevirme; cümleye "Ve" ile başlama; "Yes/No/Well"i duruma göre karşıla; deyimleri ve
  konuşma dilini kullan; kısa cevabı önceki satıra göre çevir ("Have a drink." → "Not me." → "Ben içmem.").
- **Yeniden çevir:** seçili satırlar, seçili satırların grubu, tabloda filtrelenen satırlar veya tüm proje,
  çeviriler silinmeden yeniden çevrilir. Çeviri belleği atlanır, her satır kendi sahnesinde ayrı çevrilir. Sonucu
  bozuk gelen satırın eski çevirisi korunur.
- **Talimatla düzelt (redaksiyon):** mevcut çeviriler, yazdığınız talimata göre (ör. "zamirleri at, doğal konuş")
  düzeltilir. Model özgün metni, mevcut çeviriyi ve sahnenin bağlamını birlikte görür; zaten iyi olanı aynen bırakır.
  Son talimat projede hatırlanır. Yalnızca Ollama ile (DeepL talimat izleyemez; pencere bunu önler).
- Makine Çevirisi penceresinde iş türü (Çevir / Yeniden çevir / Talimatla düzelt), kapsam ve “Onayladığım satırlara
  da uygula” seçeneği; her kapsamın satır sayısı. Çeviri tablosunun sağ tık menüsünde üç iş için ayrı komut.
- **Otomatik düzelt** (4. Kontrol Et → Satır denetimi): baştaki/sondaki boşluk ve özgünde olmayan satır sonları
  hemen düzeltilir; kontrol kodu, uzunluk sınırı, satır sonu ve sözlük sorunları sorunun açıklamasıyla Ollama'ya
  düzelttirilir. Dönen sonuç aynı denetimlerden yeniden geçer; sorun sürüyorsa eski çeviri korunur. Olası taşma,
  eksik harf ve kod adı uyarıları otomatik düzeltilmez; onaylı satırlara dokunulmaz.
- **GitHub'dan güncelleme** (Yardım → Güncellemeleri Denetle…): yalnızca yayımlanmış **sürümlere (GitHub Releases,
  `v0.28.0` gibi etiketler)** bakılır, master'daki ara değişiklikler kullanıcıya gelmez. Sürüm notları, tek tıkla
  güncelleme ve yeniden başlatma. Uygulama klasörü bir git deposuysa git ile (kayıtlı GitHub oturumu, ayrı anahtar
  gerekmez, yerel değişiklik varsa durur), değilse zip arşiviyle (salt okunur erişim anahtarı, yedekli ve geri
  alınabilir yazım). Güncelleme yeniden başlarken, dosyalar henüz açılmadan uygulanır; paketler değiştiyse başlatıcı
  yenilerini kurar. Açılışta arka planda denetlenir; yeni sürüm varsa durum çubuğunda düğme çıkar.

- **Otomatik sürüm yayımlama** (`.github/workflows/release.yml`): master'a sürüm numarası değişmiş bir commit
  gelince GitHub Actions `v<sürüm>` etiketini ve release'i CHANGELOG'daki bölümle oluşturur.

### Değişti
- Makine çevirisi yer tutucusu bozuk dönen satırı yeniden isterken sorunu açıkça yazar (`fix`).
- Dönen çevirilerin baştaki/sondaki boşlukları özgünle eşlenir.
- "Çevir" işi artık hatalı satırları da kapsar; Ollama istemindeki sıcaklık 0,2 → 0,3.
- Çeviri belleğinden dolan ama yeni çeviri gelmeyen işte mesaj, “Seçili satırları yeniden çevir”i önerir.

### Düzeltildi
- Testlerdeki üç eski mypy hatası (tip açıklamaları).

### Doğrulandı
- 601 test geçiyor (54 yeni: bağlamlı partiler, yeniden çeviri, redaksiyon, otomatik düzeltme, release, zip ve git
  güncellemesi, arayüz akışları); ruff ve mypy temiz. Linux test ortamında 8 eski test, ortama özgü nedenlerle
  (Windows yazı tipleri, keyring, Windows yol hatası) geçmiyor; bu sürümle ilgisi yok.
- Pencereler açık ve koyu temada ekran görüntüsüyle denetlendi.
- **Denenmedi:** gerçek bir Ollama modeliyle çeviri kalitesi (gemma4 ile denemeniz gerekiyor) ve Windows'ta
  güncelleme sonrası yeniden başlatma.

## [0.27.0] — 2026-10-24 — Unity oyunu: ı İ ş Ş ğ Ğ harfleri oyunun kendi fontuyla; Türkçe yalnızca kaynak dil yuvasına

0.26.0 modu cihazda Türkçe gösterdi. İki sorun çıktı: bazı yazılarda `ı ş ğ` harfleri başka bir yazı tipiyle
görünüyordu ve oyundaki tüm dil seçenekleri Türkçe olmuştu.

### Düzeltildi
- **Harfler farklı yazı tipiyle görünüyordu:** Oyunun fontları (Regular, Fill,
  Outline …) `ı İ ş Ş ğ Ğ` harflerini içermiyor; oyun eksik harfi yedek fonta (LiberationSans) düşürüyordu.
  Fontlar dinamik TextMeshPro olduğu için çalışma anında gömülü TTF/OTF dosyasından harf üretir: bu dosyalara harfler
  eklendi (aşağıda). Font taraması ise yalnızca adında "font" geçen paketlere baktığı için "okunabilen font bulunamadı"
  diyordu; artık boyutu makul tüm Unity dosyalarını açar (bu oyunda ~20 sn).
- **Tüm diller Türkçe olmuştu:** 0.25.0'daki "çeviriyi 6 dil yuvasının hepsine yaz" davranışı yanlış bir varsayıma
  dayanıyordu (asıl neden `Locoliser` önbelleğiydi). Kaldırıldı: Türkçe yalnızca kaynak dil yuvasına (İngilizce)
  yazılır, diğer diller özgün kalır.
- Birden çok serileştirilmiş dosyası olan Addressables paketlerinde (ör. ana sahne paketi) path_id'ler
  dosyalar arasında çakışıyordu; font yaması ve taraması nesneleri yanlış dosyadan okuyabiliyordu
  (`LiberationSans SDF` atlası "okunamadı" hatası buradandı). Artık (dosya, path_id) ile eşleniyor.

### Eklendi
- `core/fontpatch/ttf.py`: TrueType (glyf) ve CFF fontlarına `ı İ ş Ş ğ Ğ` ekler. Harfler fontun kendi şekillerinden
  türetilir: `ı` = `i`'nin noktasız hâli (nokta gövdeye kaynamışsa `I` x-yüksekliğine ölçeklenir), `İ` = `I` + fontun
  nokta şekli, `ş Ş` = `s S` + fontun virgül şekli, `ğ Ğ` = `g G` + fontun nokta ölçüsüne göre çizilmiş kuşak.
  Yeni glifler sona eklenir (mevcut glif numaraları değişmez). Çince/Japonca/Korece fontlar atlanır.
- `fontpatch/unity.py`: `Font` nesnelerinin içindeki fontlar yamalanır; yazılan paket yeniden okunup doğrulanır.
- Dışa aktarma `font_files`: yamalanacak dosyalar font taramasından gelir (proje ayarı `font_files`); adında "font"
  geçmeyen paketler de yamalanır.
- 23 yeni test (elle üretilmiş glyf ve CFF fontlarla); Locoliser/altyazı testleri yeni davranışa güncellendi.

### Doğrulandı
- Gerçek oyunda üretilen modda: 3 Font nesnesi (ana sahne paketi) + 2 (`resources.assets`) + 1 ek font
  yamalandı, ana sahne paketindeki diğer 42.894 nesne bayt bayt aynı; Locoliser'da yalnızca İngilizce sütunu değişti
  (6.004 diyalog, 154 menü satırı), es/fr/de/br/chs özgün. Pillow ile çizilen örneklerde harfler fontun üslubuna uyuyor.
  555 test, ruff ve mypy temiz. Cihazda denenmedi.

### Bilinen sınırlar
- CID anahtarlı CFF fontları (Çince olmayanlar) yamalanmaz (TECH_DEBT 66).
- Yalnızca anahatlı (Outline) fontta `ğ Ğ` işareti dolu çizilir; okunaklı ama özgün üsluptan biraz farklı.

## [0.26.0] — 2026-10-24 — Unity oyunu: Türkçe, oyunun gerçekten okuduğu `Locoliser` önbelleğine yazılır

0.25.0 modu cihazda yine her dilde özgün metni gösterdi. Nedeni bulundu: oyun metinleri TSV TextAsset'lerinden değil,
`resources.assets` içindeki **`Locoliser` MonoBehaviour'undan** okuyor. Bu nesne, TSV'lerin editörde ayrıştırılıp oyuna
gömülmüş kopyası (1,8 MB, tip ağacı silinmiş). Tüm oyun dosyaları, sıkıştırılmış Unity paketlerinin içi dahil tarandı;
diyalog ve menü metinlerinin TSV'ler dışındaki tek kopyası bu nesne.

### Eklendi
- `core/formats/unity/locoliser.py`: `Locoliser` yapısının ham bayt okuyucu/yazıcısı (1.013 anahtar, 6.042 altyazı ×
  6 dil, 164 menü satırı × 6 dil; zaman bilgileri ve bilinmeyen alanlar aynen korunur). Yapı kesin doğrulanır;
  gerçek dosyadaki 103 MonoBehaviour'dan yalnızca doğru nesne tanınıyor, değişiklik yokken bayt bayt aynı yazılıyor.
- Dışa aktarmada TSV satırlarına yazılan Türkçe, önbellekteki karşılığının **6 dil yuvasının hepsine** taşınır:
  diyalog satırları anahtar + altyazı sırasıyla eşlenir (önbellekte metin satırlara bölünmüş olabilir, 6.042/6.042
  eşleşiyor); menü satırları sırayla ve yalnızca özgün metin TSV'dekiyle aynıysa yazılır. Projeye yeni satır eklenmez,
  var olan çeviriler aynen kullanılır.
- 7 yeni test (elle üretilmiş `Locoliser` ve tip ağacı olmayan dosyada TextAsset).

### Düzeltildi
- 0.24.0'daki "oyunun altyazıyı SRT'den mi TSV'den mi okuduğu bilinmiyor" belirsizliği giderildi: ikisi de değil.

### Doğrulandı
- Kullanıcının projesinden üretilen modda `Locoliser`: 6.042 altyazının 6.004'ü, 164 menü satırının 154'ü Türkçe
  (değişmeyenler çevirisi özgünüyle aynı satırlar). 532 test, ruff ve mypy temiz. Cihazda denenmedi.

## [0.25.0] — 2026-10-24 — Unity oyunu: Türkçe tüm dil yuvalarına yazılır; çeviri tablosunda panoya kopyalama

Cihazda bu oyunda çeviriler görünmüyordu. Çıktı dosyası doğruydu (İngilizce sütunundaki ve altyazılardaki
15.826 satır Türkçe), ama oyunun Türkçe dil yuvası yok: konsolun sistem dili Türkçe olunca oyun desteklemediği
bu dil yerine başka bir dile (büyük olasılıkla İspanyolca) düşüyor ve Türkçe yazılan İngilizce sütununa hiç bakmıyor.

### Değişti
- **TSV tablolarında çeviri satırın tüm dil sütunlarına yazılır** (es, en, fr, de, br, chs): oyun hangi dili seçerse
  seçsin Türkçe görünür. Aynı ada ve birebir aynı zaman satırlarına sahip altyazının diğer dildeki kopyası
  (ör. `<ad>[en]` → `<ad>[es]`) da aynı çeviriyi alır; eşleşme belirsizse (aynı dilde birden çok aday) dokunulmaz.
  Gerçek oyunda 1.411 İngilizce altyazının 1.369'u eşleşiyor. Açıkça çeviri verilen hücre aynalamayı ezer.
- Çeviri tablosunda **panoya kopyalama**: satırlara sağ tık → Panoya kopyala → "Orijinal ve çeviri" / "Yalnızca
  orijinal" / "Yalnızca çeviri"; tablo odaktayken **Ctrl+C** orijinal ve çeviriyi birlikte kopyalar (tablodaki sırayla).

### Doğrulandı
- Kullanıcının projesinden yeniden üretilen çıktıda altı TSV dil sütununun hepsinde 6.285 satır Türkçe;
  İspanyolca altyazıların 8.810 bloğu Türkçe. 522 test, ruff ve mypy temiz.
- Cihazda denenmedi (TECH_DEBT 65).

## [0.24.0] — 2026-10-24 — Unity: TextAsset altyazı (SRT) ve TSV dil tabloları (bir Unity oyunu)

**Bir Unity oyununda "metinler ayıklanmıyor" sorunu giderildi.** Oyun metinlerini Unity Localization ya da I2 ile
değil, `Data/resources.assets` içindeki düz metin varlıklarında (TextAsset) tutuyor; eklenti bunları tanımıyordu,
tarama "Unity" diyor ama hiçbir satır çıkmıyordu. Gerçek oyunda artık 15.978 İngilizce satır çıkıyor.

### Eklendi
- **SRT altyazı desteği:** `<ad>[en]`, `[es]<ad>` gibi adlı TextAsset'ler; dil, adındaki `[xx]` etiketinden
  anlaşılır. Her altyazı bloğu ayrı satırdır; zaman damgaları, numaralar, BOM ve satır sonları değişmeden kalır
  (1-3 haneli milisaniye ve blok içindeki boş satır dahil).
- **Dil sütunlu TSV desteği:** `<oyun>_loc_<dosya>` (6.042 diyalog satırı) ve `<oyun>_loc_UI` (menü).
  Başlıkta `es`, `en`, `fr`… ya da `[es]`, `[en]` sütunları aranır; seçilen kaynak dilin (yoksa İngilizce)
  sütunu aktarılır, Türkçe aynı sütuna yazılır. Hücre içindeki düz `\n` yazısı ve `{}` değişkenleri
  ⟦n⟧ yer tutucusu olur.
- Yazılan dosya yeniden okunup tüm metinler doğrulanır; çeviri TSV'de sekme/satır sonu, altyazıda yeni boş satır
  eklerse (biçimi bozacağı için) yazılmaz ve açık bir hata verilir.
- `core/formats/unity/loctext.py` (ayrıştırıcı), `markup.tokenize(literals=…)`, 13 yeni test.

### Düzeltildi
- Oyun verisindeki bozuk UTF-8 baytları (6 altyazıda kesilmiş `’`) metinleri projeye yazarken tüm aktarmayı
  çökertiyordu (`surrogates not allowed`). Bu satırlar artık `�` ile gösterilir; çevrilmedikçe dosyadaki
  orijinal baytlara dokunulmaz. Gerçek oyunda projeye 15.978 satır eklendiği doğrulandı.

### Doğrulandı (gerçek oyunun `resources.assets`, 47,5 MB)
- Çıkarma 1,2 sn; değişiklik yokken geri yazım bayt bayt aynı; seçili satırlar Türkçe harflerle (ğüşıöçİ)
  yazılıp yeniden okununca birebir geliyor; diğer diller ve diğer TextAsset'ler değişmiyor.

### Bilinen sınırlar
- Mod cihazda denenmedi; oyunun altyazıyı SRT'den mi TSV'den mi okuduğu bilinmiyor, ikisi de yazılır (TECH_DEBT 65).
- `credits[es]`, resim/sahne içindeki yazılar ve ses (FMOD) çevrilmez.

## [0.23.0] — 2026-10-24 — PSB arşivi: metin çevirisi

**PSB arşivli oyunun (Switch) menü, onay penceresi ve rehber metinleri artık tarama → çeviri tablosu → dışa aktarma
akışında.** Dışa aktarma, cihazda doğrulanan "dizinden çıkar + gevşek dosya" yöntemini kullanır (8 GB'lık
`alldata.bin` değişmez). Aracın ürettiği modun cihaz testi bekleniyor.

### Eklendi
- **PSB metin eklentisi** (`core/formats/psbtext`): dil tablolarındaki (`eng` yuvası: menü, onay, rehber,
  kayıt metinleri) ve rehber sayfalarındaki (`087/config/*_EN`) metinleri çıkarır. Satırlar dizge
  başına tekilleştirilir (aynı yazı tek satır, bağlamda kullanıldığı anahtarlar yazılır); çeviri dizgeyi yerinde
  değiştirir, dosyanın geri kalanı bayt bayt aynı kalır. Kimlik olarak da kullanılan dizgeler çıkarılmaz.
  Kontrol kodları (`<br>`, `<size=…>`, `#{color,…}`, `%s`, `{…}`) ⟦n⟧ yer tutucusu olur.
- **Tarama:** PSB arşivi (mdf kodlu `.psb.m` dizini) tanınır; anahtar oyunun kendi kodundan bulunur,
  yalnızca çevrilebilir metin içeren üyeler listelenir (gerçek dökümde 22 dosya, 3.353 satır, tarama ~6 sn).
- **Dışa aktarma:** değişen üyeler dizinden çıkarılmış `alldata.psb.m` ile birlikte, kendileri gevşek dosya olarak
  yazılır; her dosya yazmadan önce yeniden okunup doğrulanır.
- `PSB` okuyucuda dizge başvuruları (`Psb.string_refs`); oyun kodu erişimi `ContentTree.code`.
- 17 yeni test.

### Doğrulandı
- Menü yazı tiplerinin (21 PSB bitmap fontu) hepsinde `ç ğ ı İ ö ş ü Ç Ğ Ö Ş Ü` glifleri var: harf dönüştürmeye
  gerek yok.
- Gerçek dökümle uçtan uca: çıkarma → çeviri → `export_mod` → yeni dizin özgün `.bin` ile açılıyor, 4.943 girdi aynı konumda.

### Bilinen sınırlar
- Ana menü etiketleri metin değil, büyük olasılıkla resim; çevrilmez (TECH_DEBT).
- Rehber sayfalarında sayfa düzeni etiketlerle sabitlenmiş (`<voffset>`, `<width>`): uzun Türkçe metin taşabilir.

## [0.22.0] — 2026-10-23 — FSD/MSG biçimi: yazma

**Cihazda doğrulandı:** açılış sahnesi ve sistem mesajları Türkçe göründü (46 satırlık deneme modu).

### Eklendi
- **FSD/MSG biçimine çeviri yazma** (`.fsd` ve `etc_e/*.msg`): İngilizce tablo dizindeki 23. bölümde sabit olduğundan
  bulunuyor; tablo büyüyebilir, sonraki fsd bölümleri kaydırılıp dizin güncelleniyor. Değişiklik yapmadan yazmak
  75 gerçek dosyada birebir aynı sonucu veriyor. Ayrıntı: `docs/formats/fsd-msg.md`.
- **Oyun fontunda olmayan harflerin otomatik dönüştürülmesi:** dışa aktarırken eklenti `unsupported_letters` bildirirse
  o dosyalarda yalnızca bu harfler dönüşür (FSD/MSG: ğ ş ı İ Ç; ç ö ü Ö Ü korunur) ve rapora uyarı düşer.
- 13 yeni test.

## [0.21.0] — 2026-10-23 — PSB arşivleri: dizin düzenleme (mod yazımı araştırması)

**Cihazda henüz denenmedi; arayüzde yok.**

### Eklendi
- `psb.replace_root`: kök değer ağacını yeniden kodlar; ad ve dizge tabloları aynen kalır, sonraki bölümler
  hizalamayı koruyarak kayar. Gerçek `alldata`/`dlc_usa` dizinlerinde değişmeden yeniden kodlama orijinal
  baytları birebir veriyor.
- `PsbArchive.index_without`: verilen üyelerin girdisi çıkarılmış yeni `.psb.m` dizini.
- Bu oyun için iki deneme modu (`<oyun klasörü>/deneme_modlari/`): 8 GB'lık `alldata.bin`'e
  dokunmadan, değişen menü dosyasını gevşek dosya olarak vermeyi dener. Ayrıntı ve sonuç yorumu:
  `docs/formats/psb.md` "Mod yazımı".
- 9 yeni test.

### Değişti
- PSB okuyucu tamsayı dizilerini `IntArray` olarak döndürür (tamsayı listesinden ayrı); `[ofset, boy]`
  girdileri liste olarak kalır.
- Test PSB üreticisi kök ağacı uygulamanın kodlayıcısıyla üretir (tek kural seti).

## [0.20.0] — 2026-10-23 — FSD/MSG biçimi: güvenli okuma

**Yalnızca okuma.** Oyun dosyalarına yazılmaz; FSD/MSG için "Dışa Aktar" açık bir hata verir (TECH_DEBT 61).

### Eklendi
- **FSD/MSG (Switch) okuma eklentisi:** `fsd` sahne dosyalarındaki İngilizce diyalog tabloları ve
  `etc_e/*.msg` sistem mesajları çeviri tablosuna aktarılır (gerçek oyunda 410 satır). Oyunun kendi
  tek baytlık harf tablosu çözüldü; kontrol kodları (boşluk/satır sonu hariç) ⟦n⟧ yer tutucusu olur,
  tanınmayan her bayt kayıpsız korunur. Kodlama gidiş-dönüş testi gerçek verinin tüm dizgilerinde
  bozulmadan geçti. Ayrıntı: `docs/formats/fsd-msg.md`.
- Dil kümesinden İngilizce tablo, içeriğe bakılarak seçilir; rastgele ikili veriler gürültü oranıyla elenir.
- 11 yeni test.

## [0.19.0] — 2026-10-23 — PSB arşivleri: okuma

Çekirdek katman; arayüzde henüz görünmez (tarama ve çeviri tablosu bağlantısı sonraki adım).

### Eklendi
- **mdf açma/kodlama** (`core/archives/psb_archive.py`): zlib + 64 baytlık XOR akışı (MD5 → MT19937). Değişmeyen
  dosya orijinal baytlarıyla kalır.
- **Oyun anahtarı kullanıcının kendi dökümünden bulunur:** uygulama anahtar içermez; oyunun ExeFS `main`
  kodundaki dizgeler denenir, gerçek bir `.psb.m`'yi açan seçilir. Anahtar yalnızca bellekte tutulur.
- **NSO açma** (`core/container/nso.py`): ExeFS kodunu yalnızca dizge aramak için okur.
- **PSB okuyucu (sürüm 2–4)** ve dizge tablosunu yerinde yeniden yazma (`core/archives/psb.py`): kök ağaç
  bayt bayt korunur, sonraki bölümler hizalamayı koruyarak kayar, sağlama toplamı yeniden hesaplanır.
- **PSB arşivi** (`.psb.m` dizini + `.bin` verisi): üyeleri listeleme, büyük üyeleri (disk kalıpları) dilim
  olarak açma, `.m` üyeleri çözerek okuma.
- Gerçek Switch dökümüyle doğrulandı: anahtar bulundu; 4.945 + 3 üye; 4.903 mdf üyesinin tamamı
  açıldı ve değişmeden geri yazımda aynı baytlar çıktı; 620 PSB okundu, 578'inde metin değiştirilip yeniden
  okundu. Ayrıntı: `docs/formats/psb.md`.
- 19 yeni test (elle üretilmiş PSB/mdf/NSO; gerçek oyun verisi yok).

## [0.18.0] — 2026-10-23 — Büyük harfle gösterilen metinler (i → İ)

Oyun menü ve başlıklarda küçük büyük harf (smallcaps) / hepsi büyük harf stilini kullanıyorsa Unity
Türkçe `i`'yi `I` yapıyordu (`İ` olmalı). Bu stilde çizilen satırlar artık işaretlenebilir.

### Eklendi
- **Çeviri tablosu sağ tık menüsü:** “Büyük harfle gösterilir (i → İ)” (seçili satırlar) ve
  “<tablo> tablosunun tamamı büyük harfle gösterilir” (ör. `World_Sign`, `UI_Settings`). İşaretli
  satırların anahtar sütununda `⇧` görünür. İşaretler projeye kaydedilir.
- **Dışa aktarma:** yalnızca işaretli satırlarda çevirideki `i` harfleri `İ` yazılır (büyük harf
  olduğu için oyun onu olduğu gibi çizer). Çeviri tablosundaki metin değişmez. Bilgi dosyasına
  dönüştürülen satır sayısı yazılır. Harf dönüştürme (İ → I) açıksa önce `İ` yazılır, sonra dönüştürülür.
- **Satır istisnası:** tablo işaretliyken tek bir satırın işaretini kaldırmak o satırı istisna yapar
  (tablonun geri kalanı işaretli kalır); işareti yeniden koymak istisnayı siler. İstisnalar projeye kaydedilir.
- 10 yeni test.

## [0.17.0] — 2026-10-23 — YCD paketi: yazma (deneysel)

**Cihazda henüz denenmedi.** Dosya yeniden düzenlenmez: boyut, dizin ve işaretçiler aynı kalır.

### Eklendi
- **YCD çevirisini mod olarak yazma:** çevrilen satırların 11 dil sütunu Türkçe metni gösterir; metin,
  satırın kendi dizgilerinin boşalttığı yere (sığmazsa diğer satırların artığına) yazılır. Gerçek
  dosyalarla: 3.521 satırlık yama çevirisi yazıldı, hepsi sığdı, yeniden okumada doğrulandı; çevirisiz
  satırlar özgün kaldı. Ayrıntı: `docs/formats/pak-yc.md`.
- Dışa aktarırken "Tüm Türkçe harfleri dönüştür" seçin: oyunun fontunda ğ ş ı İ glifleri henüz doğrulanmadı.
- 4 yeni test.

## [0.16.0] — 2026-10-23 — Satır bağlam menüsü ve Türkçe Qt metinleri

### Eklendi
- **Çeviri tablosunda sağ tık menüsü:** istediğiniz satıra (ya da seçtiğiniz birden çok satıra) sağ
  tıklayıp **“Seçili satırları çevir”** diyebilirsiniz. Makine çevirisi penceresi “yalnızca seçili
  satırlar” seçili olarak açılır; onaylanmış satırlara dokunulmaz. Menüde ayrıca “Orijinali çeviri
  olarak kopyala” ve “Çevirisini temizle” vardır. Sağ tıklanan satır seçili değilse yalnızca o satır seçilir.

### Düzeltildi
- **İngilizce kalan metinler:** Qt'nin kendi metinleri (çeviri hücresindeki düzenleme menüsü: Undo/Copy/Paste,
  Evet/Hayır/Tamam/İptal düğmeleri, dosya seçme penceresi) İngilizce görünüyordu. Başlangıçta PySide6'nın
  Türkçe çeviri dosyası (`qtbase_tr.qm`) yükleniyor. Dosya bulunamazsa uygulama çalışır, günlüğe yazılır.
- 2 yeni test.

## [0.15.1] — 2026-10-22 — Font yaması uyarısı düzeltildi

### Düzeltildi
- **Yanlış font uyarısı:** Bir oyunda "BaseFont (ı İ ş Ş ğ Ğ) eklenemedi" uyarısı
  çıkıyordu. Bu font yalnızca "¤" karakterini içeren bir yer tutucudur; harflerin türetileceği temel
  harfler (i, s, g …) yoktur ve hiçbir metin onunla çizilmez. Böyle fontlar artık uyarı üretmez,
  bilgi dosyasına "metin fontu değil; atlandı" notu düşülür.
- **Bilgi dosyası:** uyarı "ayrıntı bilgi dosyasında" diyordu ama hiç harf eklenemeyen fontların nedeni
  dosyaya yazılmıyordu. Gerçek bir metin fontuna harf eklenemezse neden (ör. "atlasta yer yok") artık
  "Font yaması (eklenemeyen / atlanan fontlar)" bölümünde listelenir.
- 2 yeni test.

## [0.15.0] — 2026-10-22 — YCD paketi: güvenli okuma

**Yalnızca okuma.** Oyun dosyalarına hiçbir şey yazılmaz; mod üretme (yazma) henüz yok ve YCD için
"Dışa Aktar" bu yüzden açık bir hata verir (TECH_DEBT 58). Switch dosyası bozulursa oyun çöker; yazma
aşaması ayrıca, adım adım ve cihazda denenerek yapılacak.

### Eklendi
- **YCD paketi (`.yc`) okuma eklentisi:** `global.pak.yc` ve
  `global_startup.pak.yc` içindeki arayüz, konuşmacı adı ve diyalog tabloları çeviri tablosuna
  aktarılır (Switch sürümü 327680'de 3.974 İngilizce satır). Tablo yapısı `docs/formats/pak-yc.md`.
- **Hazır Çeviriyi İçe Aktar** artık YCD yamasını da tanır (klasörde `.yc` varsa): PC yamasının
  Türkçe tablolarını okur ve **yalnızca yamanın dayandığı İngilizce metin oyunun şimdiki metniyle
  aynıysa** yazar. Kimlikler sürümler arasında kaydığı için bu denetim yanlış satıra çeviri
  yazılmasını önler. Gerçek veride 3.521 satır yazıldı; 366 satırın metni güncellemede değişmiş
  (atlandı, çevrilmeleri gerekir), 86 satır yamada yoktu, 1 satır kontrol kodu uyuşmadığı için atlandı.
- Özet penceresinde "özgün metni oyunun bu sürümünde değişmiş" satır sayısı gösterilir.
- 12 yeni test (elle üretilmiş YCD dosyalarıyla).

## [0.14.0] — 2026-10-22 — Hazır çeviriyi içe aktarma

**Cihazda doğrulandı:** Bir Unity oyununun aktarılmış çevirisiyle üretilen mod, ürün sahibinin Switch cihazında başarıyla çalıştı (M5'in bitme ölçütü). Font yaması (M8) da cihazda doğrulandı: Türkçe harfler sorunsuz görünüyor.

### Eklendi
- **Araçlar → Hazır Çeviriyi İçe Aktar…:** oyunun topluluk Türkçe yamasındaki (Unity metin tabloları
  paketleri) çeviriler projeye aktarılır. Satırlar anahtarla eşleşir (tablo adındaki dil soneki
  `_en`/`_tr` yok sayılır); önce özet gösterilir ve onay istenir.
- Güvenlik: onayladığınız satırlara dokunulmaz; çeviriler "Makine" durumuyla yazılır; yamadaki kontrol
  kodları özgün kodlarla uyuşmayan satırlar yazılmaz ve mevcut çeviri korunur (oyunun özgün kodları
  dışa aktarırken yine geri konur). Font ve metin dışı paketler atlanır.
- **Unity oyunu:** yamadaki 3.468 metnin 3.466'sı projeyle eşleşti; 3.459 satırın 3.455'i yazıldı
  (4 satır kontrol kodu uyuşmadığı için atlandı). DeepL çevirisine göre bağlam gerektiren etiketler düzeldi.
- 4 yeni test.

## [0.13.0] — 2026-10-21 — Arayüz iyileştirmeleri ve çeviri denetimi

Bir Unity oyununun DeepL ile çevrilmiş projesi gerçek veriyle incelendi (3.466 satır).

### Eklendi
- **Yazı boyutu:** Görünüm → Yazı boyutu (9–18 punto), Ctrl+= / Ctrl+- / Ctrl+0; tercih hatırlanır.
- **Çeviri tablosu:** sütun başlığına tıklayınca sıralama (artan → azalan → özgün sıra; Türkçe alfabe
  sırası: ç c'den sonra, ş s'den sonra), "Metni kaydır" (varsayılan açık: metnin tamamı görünür),
  her sütunun genişliği sürüklenerek ayarlanır ve hatırlanır. Kontrol Et'teki font ve satır tabloları
  da sıralanır.
- **Satır denetimleri:** "Sözlük" (sözlükteki terim kaynakta var, karşılığı çeviride yok) ve "Kod adı"
  (`Misc_Church_Medallion` gibi kaynaklar çevrilmiş; oyun bu adı arıyor olabilir).
- Oyun notları kutusu DeepL için bağlam olduğunu açıklıyor (talimat değil, İngilizce kısa tarif).
- `docs/test-emulator.md`: modu Switch olmadan emülatörde deneme.

### Değişti
- Uzun açıklamalar ipucuna taşındı: başlıkların yanındaki "i" simgesi (üzerine gelince veya tıklayınca
  açılır). Sayfalarda yalnızca kısa bir cümle görünür; metinler sadeleştirildi.
- Sıralama proxy'de değil modelde yapılır: 34.000 satırda 0,3 sn (önce 5 sn). Satır yükseklikleri yalnızca
  ekrandaki satırlar için ölçülür (3.466 satırda 2,3 sn yerine 0,01 sn).

### Düzeltildi
- Tablo sütunları (Orijinal/Çeviri) elle genişletilemiyordu.

## [0.12.0] — 2026-10-21 — M8: font yaması (TextMeshPro)

### Eklendi
- **Font yaması:** Unity TextMeshPro statik fontlarına eksik Türkçe harfler ekleniyor. Harfler
  aynı fontun kendi harflerinden üretiliyor: ı (i'nin noktası kaldırılarak), İ (I + nokta),
  ş/Ş (s/S + ç'nin çengeli), ğ/Ğ (g/G + kısa çizgi). Atlasta yer yoksa atlas büyütülüyor; var olan
  harfler yerinde kalıyor.
- **Kontrol Et ekranı:** font tablosunda "Yamayla eklenir" sütunu ve "Eksik Türkçe harfleri fontlara
  ekle" seçeneği. Seçenek açıkken harf dönüştürme yalnızca yamanın ekleyemediği harflere uygulanıyor.
- **Dışa aktarma:** değişen font bundle'ları moda yazılıyor; eklenen ve eklenemeyen harfler bilgi
  dosyasında, özet uyarı sonuç ekranında.
- **Unity oyunu:** bir metin fontunun 3 stili, ek başlık fontları ve tuş fontlarına altı harfin hepsi eklendi;
  yazılan dosya yeniden okunup metin çizilerek kontrol edildi.
- 12 yeni test (uzaklık dönüşümü, glif tarifleri, atlas büyütme, büyük harf fontu, ortak atlas,
  bundle yazımı, sahte oyunla tarama → dışa aktarma).

### Düzeltildi
- Kontrol Et ekranındaki öneri metinleri font yamasını hesaba katıyor.

### Doğrulanmadı
- Yamalı fontların oyunda (cihaz/emülatör) görünmesi (TECH_DEBT 48).

## [0.11.0] — 2026-10-21 — GFMSG mesajları

### Eklendi
- **GFMSG mesaj eklentisi** (`.dat` + `.tbl`): şifreli UTF-16 satırlar çözülüp yeniden
  şifreleniyor; değişkenler, renk/sayfa kodları ve özel simgeler `⟦n⟧` olarak korunuyor; satır
  adları yan `.tbl` dosyasından bağlam olarak gösteriliyor.
- **Cinsiyet ve tekil/çoğul seçimleri** (`my ⟦1⟧boy⟦2⟧girl⟦3⟧`) çevrilebiliyor; seçenek
  uzunlukları yazarken yeniden hesaplanıyor (Türkçede seçenekler boş bırakılabilir).
- **İki GFMSG oyunu** (32.026 ve 32.558 satır): tüm mesaj dosyaları
  değişiklik yapılmadan bayt bayt aynı geri yazılıyor; gerçek dışa aktarma denendi.
- Dil klasörleri: `English`, `French`, `JPN`, `JPN_KANJI` (ayrı dil), `Simp_Chinese`…
- Motor tahmini: "GFMSG".
- Format eklentisi sözleşmesi: `collect_context(data, path)`; aktarma bağlamında `SOURCE_PATH`.
- 12 yeni test (bağımsız yazıcıyla üretilmiş dosyalar, seçimler, vekil çiftler, 5000 satır, sahte
  Pokémon oyunuyla tarama → aktarma → dışa aktarma).

### Doğrulanmadı
- Modun oyunda açılması; Türkçe harflerin (ğ ı İ ş) oyunun fontunda olup olmadığı (TECH_DEBT 45).

## [0.10.0] — 2026-10-21 — Unity I2 Localization

### Eklendi
- **I2 Localization desteği** (Unity oyunlarında yaygın yerelleştirme eklentisi): tüm dilleri tek
  nesnede tutan `LanguageSource` kaynakları okunur ve geri yazılır. Oyun derlemelerinde tip bilgisi
  silindiği için nesne ham bayttan çözülür; yapı sıkı denetlenir, değişiklik yoksa dosya bayt bayt
  aynı kalır, yalnızca değişen terimler yeniden yazılır.
- **Bir I2 oyunu:** 1.925 İngilizce satır (arayüz, eşyalar, diyaloglar) aktarılıyor; Türkçe İngilizce
  sütununa yazılıyor. Gerçek `resources.assets` ile dışa aktarma denendi: 10.942 nesneden yalnızca
  metin nesnesi değişti.
- Kaynak dil seçimi format eklentilerine iletiliyor (`SOURCE_LANGUAGE`); seçim yoksa İngilizce.
- 22 yeni test (iki I2 düzeni, dil sütunu seçimi, kontrol kodları, 3000 terimlik kaynak, sahte
  I2 oyunuyla tarama → aktarma → dışa aktarma).

### Değişti
- Unity eklentisi artık `.assets` serileştirilmiş dosyalarını da açıyor (önceden yalnızca bundle).
- Dil karşılaştırması `core/languages.py`'ye taşındı.

### Doğrulanmadı
- Değiştirilmiş `resources.assets` ile oyunun gerçek cihazda/emülatörde açılması.
- Bu oyunun fontlarında Türkçe harfler (TECH_DEBT 44).

## [0.9.0] — 2026-10-21 — Gerçek oyun uyumluluğu

Oyun klasöründeki 14 oyunla tanılama yapıldı; tarama aşamasında duran oyunlar düzeltildi.
Sonuçlar: `docs/uyumluluk.md`.

### Düzeltildi
- **Binlerce bölümlü NCZ dosyaları** reddediliyordu ("bölüm sayısı mantıksız"): dört oyunda
  (biri güncelleme paketi). Sabit 64 sınırı kaldırıldı.
- **Dil kodu eşleşmesi:** dosya adında "en-us", tabloda "en" yazan oyunlarda (bir Unity oyunu) hiçbir metin
  aktarılmıyordu. Bölgesiz kod artık o dilin bölgeleriyle eşleşir.
- Disk dolduğunda Türkçe olmayan bir hata çıkıyordu; artık önbelleğe açmadan önce boş alan
  denetleniyor ve "Önbelleği Temizle" öneriliyor.

### Eklendi
- **Sıkıştırılmış NCA (LZ4) desteği:** yeni SDK'lı oyunlar; base ve güncellemeli.
- **Seyrek (sparse) NCA desteği:** verisinin bir kısmını güncellemeye bırakan ana oyunlar.
  Seyrek base tek başına eklenirse güncellemeyi ister.
- **Dil klasörlerinin tanınması:** LMS "USen/EUfr…" ve Unreal "Localization/<hedef>/<dil>/"
  klasörleri; dil listesinde "İngilizce (ABD)", "İngilizce (Avrupa)" gibi adlar. Önceden bu
  oyunlarda tüm dillerin metinleri birlikte aktarılıyordu (bir oyunda 13 dil).
- "RomFS yok" uyarısı açıklandı (verinin program içinde olduğu, metinlerin çıkarılamayacağı).
- `lz4` doğrudan bağımlılık olarak listelendi.
- 29 yeni test (sıkıştırılmış ve seyrek NCA, binlerce bölümlü NCZ, dil kodları, disk dolu).

## [0.8.0] — 2026-10-21 — M7: Unreal Engine (.locres)

### Eklendi
- **.locres eklentisi:** sürüm 0–3; ad alanı/anahtar/özetler korunur, yalnızca metinler değişir;
  paylaşılan metinler doğru ayrılır; değişiklik yoksa dosya bayt bayt aynı kalır.
  `{Değişken}` ve UMG zengin metin etiketleri (`<Bold>`, `</>`, `<img …/>`) `⟦n⟧` olarak korunur.
- **.pak okuyucu:** sürüm 1–11 (eski ve yeni/kodlanmış dizin), Zlib/Gzip. Tarama yalnızca dizini
  okuyup metin adaylarını listeler; aktarma pak'ın tamamını değil yalnızca ilgili girdiyi okur.
  Şifreli pak ve Oodle için Türkçe ve açık hata.
- **Yama pak'ı ile dışa aktarma:** değişen .locres dosyaları orijinalin yanına `<ad>_NXCeviri_P.pak`
  olarak yazılır (orijinal pak'a dokunulmaz); yazılan pak yeniden okunarak doğrulanır; pak imzalıysa uyarı.
- Ortak etiket ayrıştırıcısı (`translate/markup.py`): Unity ve Unreal aynı kodu kullanır.
- Format eklentisi sözleşmesine `path_suffixes` (büyük dosyaları boşuna okumamak için) eklendi.
- 24 yeni test (tüm .locres sürümleri, pak v3/v7/v8/v9/v11, sıkıştırmalı/sıkıştırmasız, sahte Unreal
  oyunuyla tarama → aktarma → yama pak'ı).

### Doğrulanmadı
- Gerçek bir Unreal oyunu (geliştirme makinesinde yok). Yama pak'ının motorca kabulü oyunda denenmeli.

## [0.7.0] — 2026-10-21 — M5: kontrol ve dışa aktarma

### Eklendi
- **Font glif denetimi:** TextMeshPro font varlıkları (statik atlas karakter tabloları; dinamik
  fontlarda kaynak TTF), Unity `Font` nesneleri ve RomFS'teki TTF/OTF dosyaları (fontTools). Harf
  başına "kaç Latin fontta var" raporu; dile özgü fontlar ayrı tutulur; dinamik yedek fontta bulunan
  harfler ayrıca bildirilir.
- **Harf dönüştürme:** yok / yalnızca eksik harfler / tümü. Yalnızca üretilen moda uygulanır.
- **Satır denetimleri:** kontrol kodu, uzunluk sınırı, eksik harf, olası taşma, satır sonu, boşluk,
  çevrilmedi. Bulgudan çeviri tablosundaki satıra çift tıklayarak gidilir.
- **LayeredFS dışa aktarma:** Atmosphère (`atmosphere/contents/<TitleID>/romfs`) ve emülatör
  (`<TitleID>/<Mod Adı>/romfs`) yapıları. Yalnızca değişen dosyalar; iç içe arşivler yeniden
  kapatılır; her dosya yazılmadan önce yeniden okunup doğrulanır; geçici klasörden atomik taşıma;
  dolu klasörün üzerine yazmaz; iptalde iz bırakmaz; `NX Ceviri - Bilgi.txt` kurulum ve sürüm bilgisi.
- Metinlerin aktarıldığı oyun sürümü ile şu anki dosyalar farklıysa uyarı.
- **Arayüz:** "4. Kontrol Et" ve "5. Dışa Aktar" adımları.
- 22 yeni test (font raporu, dönüştürme, denetimler, MSBT/iç içe arşiv ve Unity dışa aktarma, arayüz akışı).

### Doğrulandı (gerçek oyun: bir Unity oyunu)
- Font taraması: 27 font, 13 Latin statik; `ğ ı İ ş Ğ Ş` eksik, dinamik yedek fontta (LiberationSans) var.
- Mod üretildi (`atmosphere/contents/<TitleID>/romfs/.../localization-string-tables-english(en)_assets_all.bundle`),
  yeniden okunarak doğrulandı. Katalogda bu bundle'ın CRC alanı 0 görünüyor.

### Doğrulanmadı
- Modun gerçek cihazda/emülatörde açılması (M5'in bitme ölçütü) — ürün sahibi deneyecek.

### Bağımlılık
- `fonttools` (MIT) eklendi.

## [0.6.0] — 2026-10-21 — M4: DeepL ve sağlayıcı seçimi

### Eklendi
- **DeepL sağlayıcısı:** Free/Pro uç noktası anahtardan otomatik seçilir (":fx"); kontrol kodları
  XML etiketi (`<x id="n"/>`, `tag_handling=xml`) olarak gönderilip geri çevrilir; oyun notları
  `context` alanıyla iletilir; terimler DeepL sözlüğüne (v2 glossaries) yüklenir, yeni terim gelince
  birleşimle yeniden kurulur, iş bitince silinir (dil çifti desteklenmezse sözlüksüz devam ve uyarı);
  kota `/v2/usage` ile okunur ve gösterilir. Hata kodları (403, 456, 429, 413, 5xx) Türkçe ve
  ne yapılacağını söyleyen mesajlara çevrilir; geçici olanlar yeniden denenir.
- **API anahtarı saklama:** Windows Kimlik Bilgisi Yöneticisi (`keyring`); proje dosyasına, ayarlara
  veya log'a yazılmaz (testle kanıtlı).
- **Arayüz:** Makine Çevirisi penceresinde sağlayıcı seçimi (Ollama / DeepL), DeepL için kota ve
  tahmini karakter kullanımı; **Araçlar → Çeviri Ayarları…** penceresi (anahtarı kaydet / sil / test et).
- Aynı projede sağlayıcılar arasında geçiş: ör. DeepL kotası dolunca Ollama ile kalanlar çevrilir.
- Sahte DeepL sunucusu (`tests/fake_deepl.py`) ve 25 yeni test.

### Doğrulanmadı
- Gerçek bir DeepL hesabıyla istek (geliştirmede API anahtarı yok); API biçimleri resmi belgelerden.

### Bağımlılık
- `keyring` (MIT) eklendi.

## [0.5.0] — 2026-10-21 — M3 altyapısı (makine çevirisi)

### Eklendi
- **Çeviri sağlayıcısı sözleşmesi** (`translate/providers/base.py`, CLAUDE.md §4.2) ve
  **Ollama sağlayıcısı**: model listeleme (gömme modelleri elenir), bağlantı testi, JSON şemalı
  toplu çeviri, Türkçe hata mesajları (Ollama kapalı, model yok, bellek yetmedi, zaman aşımı).
- **Toplu çeviri yürütücüsü:** aynı cümle bir kez çevrilir; çeviri belleği; partiye özel sözlük
  terimleri; bozuk yer tutuculu satır tek başına yeniden istenir, düzelmezse "Hatalı" işaretlenir;
  geçici hatalarda yeniden deneme; her parti hemen kaydedilir → iptal/çökme sonrası kaldığı yerden
  devam.
- **Proje şeması v4:** çeviri belleği, terim sözlüğü ve proje ayarları (oyun notları, kaynak dil).
- **Arayüz:** "Makine Çevirisi…" penceresi (Ollama adresi, model listesi, bağlantı testi, oyun
  notları, kapsam: çevrilmemişler / seçililer), çalışırken ilerleme şeridi ve iptal, "Sözlük…"
  penceresi, "Makine" durum filtresi.
- Makine çevirisi **onaylanmış satırların üzerine asla yazmaz**; bellekteki insan çevirisini ezmez.
- Sahte Ollama sunucusu (`tests/fake_ollama.py`) ve 22 yeni test.

### Doğrulanmadı
- Gerçek bir modelle çeviri kalitesi ve hızı (geliştirme makinesinde uygun ekran kartı yok).
  Gerçek Ollama 0.34.4 sunucusuna karşı API biçimleri doğrulandı.

### Bağımlılık
- `httpx` (BSD-3) eklendi: Ollama (ve M4'te DeepL) HTTP istekleri, zaman aşımı yönetimi ve
  testlerde ağsız sahte sunucu (`MockTransport`).

## [0.4.0] — 2026-10-21 — M6 tamamlandı (Unity)

Yol haritası ürün sahibinin kararıyla değişti: M2 → **M6** → M3 (bkz. CLAUDE.md §8).

### Eklendi
- **Unity format eklentisi:** Unity Localization paketinin AssetBundle'lardaki `StringTable`'ları
  tip ağacı üzerinden okunup yazılıyor (UnityPy). TextMeshPro etiketleri ve Smart String
  değişkenleri `⟦n⟧` olarak korunuyor. Değişmeyen tablolara dokunulmuyor; değişen bundle orijinal
  sıkıştırma ayarlarıyla kaydedilip yeniden okunarak doğrulanıyor. AssetTable'lar (font/görsel
  başvuruları) metin sayılmıyor.
- **Okunur anahtar adları:** başka bundle'daki `SharedTableData`'dan anahtar adları
  (ör. `Dialogue/Jade_Intro_01`) toplanıyor; projede saklanıyor (şema v3, otomatik göç).
- **Kaynak dil seçimi:** oyunda birden çok dil varsa tarama raporunda "Kaynak dil" seçilir
  (varsayılan İngilizce); yalnızca o dildeki tablolar aktarılır, atlananlar bildirilir.
- **Çeviri tablosu:** "Grup" filtresi (Unity'de tablo koleksiyonu: Dialogue, Items…, diğerlerinde
  dosya), Anahtar sütununda okunur ad, yol ve anahtarlar baştan kısaltılıyor.
- Format eklentisi sözleşmesine `collect_context`, `language` ve `candidates_only` eklendi.
- Testler için sahte Unity bundle üreticisi (`tests/unitybuild.py`); 33 yeni test.

### Doğrulandı (gerçek oyun: bir Unity oyunu, base v0 + update v65536)
- 3.466 metin, 24 tablo, 1 bundle aktarıldı; 9 diğer dil atlandı; tüm satırların anahtar adı var.
- Değişikliksiz geri yazım orijinal bundle'la bayt bayt aynı; Türkçe çeviri yazılıp geri okundu.

### Bağımlılık
- `UnityPy` (MIT) eklendi; gerekçesi ve paket boyutuna etkisi ARCHITECTURE.md'de.

## [0.3.0] — 2026-10-21 — M2 tamamlandı

### Eklendi
- **Arşivleri açma-kapama:** SARC yeniden kurma (dosya sırası, hizalama, hash anahtarı ve
  adlar korunur; değişiklik yoksa bayt bayt aynı), Yaz0 sıkıştırıcı (başlıktaki hizalama
  alanı korunur), ZSTD sıkıştırıcı, iç içe yolları (`dış.sarc.zs>…>Msg/a.msbt`) açan ve
  değiştirip tüm üst arşivleri yeniden kapatan `archives/nested.py`. Değişmeyen arşivler
  yeniden sıkıştırılmaz.
- **Format eklentisi sözleşmesi** (`formats/base.py`: `detect` / `extract` / `inject`) ve
  eklenti kaydı (`formats/registry.py`).
- **MSBT eklentisi:** UTF-16 (LE/BE) ve UTF-8; LBL1 etiketleri girdi kimliği olur; kontrol
  etiketleri ham baytlarıyla `⟦1⟧`, `⟦2⟧`… yer tutucularına çevrilir; geri yazarken yalnızca
  TXT2 yeniden kurulur. Zorunlu round-trip testi 6 varyantta ve 5.000 satırlık dosyada geçiyor.
- **Yer tutucu denetimi:** eksik, fazla, tekrarlanan, yer değiştiren veya yarım kalmış
  yer tutucular Türkçe açıklamayla "Hatalı" işaretlenir; hatalı satır dosyaya yazılmaz.
- **Proje şeması v2:** `text_files` ve `text_entries` tabloları (orijinal, çeviri, durum,
  açıklama, kontrol kodları). v1 projeler açılırken otomatik göç edilir (`.bak` yedeğiyle).
- **Metin aktarma:** tarama raporundaki MSBT dosyaları (iç içe arşivlerin içindekiler dahil)
  çıkarılıp projeye aktarılır; bozuk dosya işlemi durdurmaz, uyarı olarak raporlanır.
  Yeniden aktarmada çeviriler korunur; orijinali değişen çevrilmiş satır "Hatalı" (gözden
  geçir) işaretlenir; oyundan kalkan satırlar silinir.
- **Arayüz — "3. Çevir":** sanal model üzerinde çeviri tablosu (Orijinal / Çeviri / Durum /
  Dosya / Anahtar), çift tıklayarak çok satırlı düzenleme (Enter kaydeder, Shift+Enter yeni
  satır), arama, durum ve dosya filtresi, çoklu seçim ve toplu işlemler (orijinali kopyala,
  çeviriyi temizle), ilerleme göstergesi, kontrol kodlarını açıklayan ipuçları. Her
  düzenleme projeye hemen (işlem içinde) yazılır.
- Tarama raporunda "Metinleri Çeviri Tablosuna Aktar" düğmesi ve hangi metin türlerinin
  desteklendiğini/desteklenmediğini söyleyen bilgi bandı.
- Başlatıcı: `NX Ceviri Studyosu.bat`.

### Değişti
- Lisans kararı: `oead` (GPL) kullanılmadı; SARC/Yaz0 yazıcılar kendimiz yazıldı. Uygulamanın
  lisansı serbest kalır.

## [0.2.0] — 2026-10-21 — M1 tamamlandı

### Eklendi
- **Anahtarlar:** `prod.keys` ve isteğe bağlı `title.keys` okuma; `header_key`,
  `key_area_key_application_XX` ve `titlekek_XX` varlığı ve uzunlukları doğrulanır. Eksik,
  boş, bozuk, çok büyük veya metin olmayan dosyalarda Türkçe, satır numaralı hata. Anahtar
  değerleri hiçbir yere yazılmaz (testle kanıtlı).
- **Konteyner:** NSP/NSZ (PFS0) okuma; NCZ blok kipinde rastgele erişim, akış kipinde
  önbelleğe açma; NSZ → NSP dönüştürme (SHA-256 doğrulamalı, atomik yazım); NCA3 başlığı ve
  bölümleri (AES-XTS/CTR), içerik anahtarı (anahtar alanı veya bilet/title.keys); CNMT'den
  TitleID/sürüm, NACP'den oyun adı ve görünen sürüm; RomFS okuma.
- **Base + update birleştirme:** BKTR yamaları (Indirect + AesCtrEx bucket tree'leri) ile
  güncel RomFS; tam RomFS taşıyan güncellemeler için dosya düzeyinde katmanlama; DLC ayrı
  ağaç. Yanlış oyunun güncellemesi, base'siz güncelleme ve çift base açıkça reddedilir.
- **Çıkarma:** RomFS'i (tamamı veya yalnızca metin adayları) klasöre çıkarma; geçici klasöre
  yazıp yerine taşır, iptal edilince iz bırakmaz, dolu klasörün üzerine yazmaz, klasör dışına
  çıkan dosya adlarını reddeder.
- **Format tarama:** SARC/Yaz0/ZSTD iç içe arşivlerin içine bakan tarayıcı; MSBT, Unity,
  Unreal, düz metin/JSON/CSV ve diğer türlerin tespiti; metin olasılığı (Yüksek/Olası);
  kanıtlarıyla motor tahmini (Unity, Unreal, LMS, Godot, GameMaker, Ren'Py).
- **Proje dosyası (.nxproj):** SQLite şeması v1 (oyun, kaynak dosyalar, tarama sonucu),
  göç altyapısı (`user_version`, göç öncesi `.bak` yedeği, başarısız göçte geri alma),
  atomik "Farklı kaydet", bozuk/yabancı/yeni sürüm dosya kontrolü.
- **Arayüz:** "1. Oyunu Ekle" ve "2. Metinleri Tara" adımları; anahtar seçimi ve doğrulama
  rozeti; sürükle-bırak ve dosya seçici ile NSP/NSZ ekleme; arka planda ilerleme ve iptal;
  özet kartları, motor tahmini, filtrelenebilir/aranabilir sanal tablo; boş, yükleniyor ve
  hata durumları; açık/koyu/sistem teması; proje yeni/aç/kaydet/farklı kaydet; önbellek
  boyutu ve temizleme; kaydedilmemiş değişiklik uyarısı; log klasörü.
- **Testler:** 113 test (anahtar doğrulama ve sızdırmama, bozuk/eksik dosyalar, NCA/NCZ/BKTR,
  birleştirme, çıkarma, arşivler, format tespiti, proje kaydet/aç/göç, Türkçe karakterli
  yollar, 50.000 satırlık tablo, arayüz akışı). Testler sahte anahtarlarla sıfırdan üretilen
  içerikler kullanır; depoda gerçek oyun dosyası yoktur.

## [0.1.0] — 2026-10-21 — Proje iskeleti

### Eklendi
- Klasör yapısı, `pyproject.toml`, ruff/mypy/pytest yapılandırması, `.gitignore`
  (anahtarlar, oyun dosyaları, önbellek ve `.nxproj` dışarıda), `ARCHITECTURE.md`,
  `TECH_DEBT.md`, `CHANGELOG.md`.
