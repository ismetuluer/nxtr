# Sorun giderme — yama sonrası belirtiden nedene

## Ne zaman okunur
Kullanıcı modu üretti (ya da hazır yamayı kullanıyor) ve oyunda bir şey yanlış: oyun açılmıyor/çöküyor, metin kutudan
taşıyor, harfler kutucuk, bazı satırlar İngilizce kalmış, mod hiç görünmüyor. Önce **neyin sorun olduğunu kullanıcıdan
ekranda gördüğü haliyle** al ("şu menüde, şu cümle", mümkünse fotoğraf). `AGENTS.md` kurallarını unutma:
anahtar, oyun dosyası, orijinal dosyalara dokunma yok.

Oyunun eklentisi varsa önce klasöründeki `NOT.md`'yi (oyunun haritası, "Belirti → neden → çözüm" tablosu) ve
`CALISMA_GUNLUGU.md`'yi ("Cihaz sonuçları", "Denenip işe yaramayanlar") oku: aynı sorun bu oyunda daha önce
yaşanmış olabilir. Sonra aşağıdaki G bölümüne bak: başka oyunlarda yaşananlar. Nedeni bulunca oyunun `NOT.md`
tablosuna, cihaz sonucunu günlüğe yaz; başka oyunda da işe yarayacak dersi oyun adı vermeden G tablosuna ekle.

## Başlamadan önce üç soru
1. **Mod hangi yapıyla üretildi ve nereye kondu?** Atmosphère (`atmosphere/contents/<TitleID>/romfs/…`) ya da emülatör
   (`<TitleID>/<Mod Adı>/romfs/…`). Yol hataları en sık sebeptir.
2. **Oyunun dili ve sürümü ne?** Uygulama Türkçeyi seçilen kaynak dilin yerine yazar (ör. İngilizce). Oyun başka dilde
   çalışıyorsa Türkçe hiç görünmez. Ayrıca metinler aktarıldığı sürümle şu anki oyun sürümü farklıysa uygulama
   Dışa Aktar'da uyarır.
3. **Küçük modla mı deniyor?** Tüm metinler tek seferde denendiyse sorunu bulmak zordur; önce yalnızca ana menü
   etiketlerini çevirip küçük bir mod üret (`docs/test-emulator.md`). Çöküyorsa hata bir dosyadadır; modu bölerek
   hangisi olduğunu bul.

## Karar ağacı

### A. Mod hiç görünmüyor / hiçbir şey değişmedi
1. **Klasör yolu:** mod `…/<TitleID>/<Mod Adı>/romfs/` biçiminde olmalı; `romfs` bir seviye fazla ya da eksik olmamalı.
   Atmosphère'de `atmosphere` klasörü SD kartın köküne kopyalanır. Ryujinx: `mods/contents/<TitleID>/`; Yuzu
   türevleri: `load/<TitleID>/` (`docs/test-emulator.md`).
2. **Oyun kimliği (TitleID):** mod klasörünün adı oyunun (güncelleme ya da DLC'nin değil) oyun kimliğiyle eşleşmeli. `NXTR - Bilgi.txt`
   doğru oyun kimliğini yazar.
3. **Emülatörde mod etkin mi?** Bazılarında oyun özellikleri → mod listesinde işaretlenir.
4. **Dil:** oyunun/sistem dili uygulamanın aktardığı kaynak dil olmalı (adım 2 yukarıda). Hâlâ yoksa:
5. **Metin farklı yerden okunuyor:** oyun, değiştirdiğimiz dosyayı değil bir önbelleği ya da başka kopyayı okuyor
   olabilir. Örnekler: bir düz metin oyunu metni `Locoliser` nesnesinden okur (TSV/SRT değiştirmek yetmedi); `Localization` nesneli bir Unity oyununda aynı dil
   iki yuvadadır (0 ve 7) ve eklenti ikisine de yazar. `ara "<ekrandaki cümle>"` ile cümlenin hâlâ nerede olduğuna bak:
   değiştirdiğimiz dosyada **Türkçesi** ve başka bir yerde **İngilizcesi** varsa oyun diğer yeri okuyor.

### B. Oyun açılmıyor veya çöküyor (özellikle modla)
1. **Önce bölme:** modu küçült (yalnızca birkaç dosya) ve çökmenin hangi dosyayla başladığını bul. İkili bölme:
   dosyaların yarısını çıkar, çöküyor mu bak.
2. **Kontrol kodu bozulmuş olabilir** (en yaygın sebep): Kontrol Et'te kırmızı kontrol kodu hatası kalan satır var mı?
   "Hatalı" satırlar varsayılan olarak yazılmaz; ama "Hatalı satırları da aktar" seçeneği açıksa yazılmış olabilir.
   Kapat ve yeniden üret.
3. **Dosya boyutu ya da hizalama:** metin uzayınca kapsayıcının dizini/ofsetleri güncellenmemiş olabilir. Eklenti
   `inject`'inin değişiklikli round-trip testi ve `dogrula` bunu yakalar; yoksa `ARCHITECTURE.md` ve ilgili
   `docs/formats/*.md` notundaki "yazma" bölümüne bak.
4. **Unity Addressables CRC:** katalog o bundle için CRC denetimi istiyorsa değiştirilmiş bundle yüklenmez ve
   çeviri görünmez (ya da oyun hata verir). Uygulama `catalog.json`'daki CRC'yi sıfırlar (`docs/formats/unity.md`
   "Addressables katalog CRC'si"). `catalog.bin` (ikili) kullanan oyunlarda bu doğrulanamadı: kesin sonuç cihaz testidir.
5. **Font yaması:** yamalanmış font bundle'ından sonra çöküyorsa yamasız dene (`font.md`).
6. **Özel yamalar:** `.fsd`/`.msg` biçimli oyunda ana doku ve yazı dokusu hatalıysa oyun açılışta çöker ("Hata oluştu, kapatılıyor");
   `fsd-msg.md`'ye bak. Her oyunun notu böyle tuzakları listeler.
7. Çökme günlüğü (emülatör logu) varsa özetle; ham logu paylaşmaya özenme (yol ve kullanıcı adı içerebilir).

### C. Metin kutudan taşıyor / satır kaydı bozuk
1. **Kontrol Et → Sığdırma:** "Sığdırmayı aç", satırda en çok karakter ve sayfada en çok satır değerleri (bilmiyorsa
   "Orijinalden öğren"). Kod türlerini kontrol et: *satır sonu*, *sayfa sonu*, *değişken* (birkaç karakter),
   *sembol* (bir karakter). Yanlış tahmin edilen tür taşmanın sebebidir. Denetle → soldan ilgili türü seç →
   düzeltme çubuğundaki düğme → Değişiklikler penceresinde bak (`docs/translation.md` "Metin sığdırma").
2. Türkçe çeviri İngilizceden %20-40 uzundur; sınırı aşan satırlar için modele kısaltma yaptır.
3. Sınır karakter sayısıdır, piksel değildir. Geniş harfli fontta (`W`, `M`) taşma olursa sınırı biraz düşür.
   Menü/düğme gibi kısa metinlerde taşan dosya ya da grup için kapsamı seçip **"Genişliği fontla denetle"**yi aç:
   çeviri oyunun fontuyla (fontlar taranmadıysa yaklaşık tabloyla) ölçülür ve kapsamdaki en geniş orijinal kutuyla
   karşılaştırılır; payı aşan satır "Geniş satır" uyarısıdır (dışa aktarılır). Önce **Font ve harfler → Fontları
   Tara** ile ölçüm fontunu kaydet. Tüm projede açma: diyalogda satır başına oran çok gürültülüdür.
4. Taşma yalnızca bir yerde oluyorsa o dosyaya ayrı sınır ver ("Kapsam").

### D. Harfler kutucuk / boşluk / yanlış harf
`font.md`'ye geç. Hızlı kontrol: Kontrol Et → Fontları Tara. Eksik harf var ve font yaması kapalıysa aç ya da harf
dönüştürmeyi seç; açıksa ve hâlâ kutucuk varsa tabloda o fontun "Yamayla eklenir" sütununa bak.

### E. Bazı satırlar İngilizce kalmış
1. **Çevrilmemiş / hatalı / onaysız satırlar mı?** Çeviri tablosunda durum süzgeci: *Çevrilmedi*, *Hatalı*. "Hatalı"
   satırlar dışa aktarılmaz (orijinal kalır): nedeni durum sütununda (kontrol kodu sayı/tür/sıra).
2. **Metin resimde mi?** Satır tabloda hiç yoksa ve yazı bir düğme/başlıksa resimdir: `grafik.md`.
3. **Başka dosyada mı?** Tabloda yok ama metin başka bir dosyada ya da kod içinde: `python -m nxceviri.arac ara
   "<cümle>" <oyun dosyaları>` (`.fsd`/`.msg` biçimli oyunda düşman açıklamaları program kodunda, `.atm` dosyalarında, kayıt mesajları
   `memicon.dat`'ta idi).
4. **Başka bir dil yuvası mı?** Oyun kaynak dilden başka bir yuvayı okuyor olabilir (ör. `Localization` nesneli oyunda ikinci İngilizce yuva).
5. **Güncelleme paketi:** metin update'te değiştiyse ve yalnızca base eklendiyse eski/eksik metin görünür.
   `docs/formats/` notları ve tarama raporundaki sürüm uyarıları. Base + update birlikte eklenmeli.
6. **Kasıtlı bırakılanlar:** özel adlar bazı oyunlarda İngilizce bırakılır (`.fsd`/`.msg` biçimli oyunda: silah ve düşman adları).

### F. Bazı satırlar bozuk görünüyor (`⟦3⟧`, `{0}`, fazla `<b>`)
1. `⟦n⟧` ekranda görünüyorsa dışa aktarma kodu geri çevirmemiş demektir; bu olmamalı. Satırın durumuna bak ve
   tabloda ham çeviriyi gör. Bozuk satırı Kontrol Et'te düzelt, yeniden üret.
2. `{input_0}` gibi değişkenler yerinde değilse çeviri kodu yanlış yere taşımıştır (kod sırası). Yalnızca değer
   taşımayan kodlarda (renk/biçim, satır/sayfa sonu) sıra otomatik düzeltilir; değişkenler elle düzeltilir.
3. Fazla `<div>` gibi etiketler yerel modelden gelir: Kontrol Et'te soldan *Fazla etiket* türünü seçip düzeltme çubuğundaki düğmeye bas.

### G. Başka oyunlarda yaşananlar (belirti → neden → çözüm)
Ajandan ajana aktarılan dersler. Yeni bir ders eklerken oyun ya da firma adı yazma; motor ya da biçim adını yaz.

| Belirti | Asıl neden | Çözüm |
|---|---|---|
| Ana metinler Türkçe ama menü, onay penceresi, öğretici yazıları İngilizce | Bu yazılar başka dosyaların içine gömülü (paket içindeki betik / mesaj bölümü); tarama o dosya ailesini açmamıştı | Ekrandaki cümleyi `ara` ile bütün iç arşivlerde ara; bulunan ailenin İngilizce kopyalarının hepsini (son ekler dahil) projeye ekle |
| Aynı yazı hem metin dosyasında hem oyunda, ama oyunda İngilizce | Dil kopyası yanlış seçildi: dosya adının son eki dili verir ve İngilizce birden çok son ekte olabilir | Her son ekin hangi dil olduğunu bir örnek cümleyle belirle, `NOT.md`'ye tablo olarak yaz |
| Türkçe resim hazırlandı ama oyunda hâlâ İngilizce | Oyunda görünen resim başka bir kopyadır (yüksek çözünürlüklü yeniden yapım paketi, ayrı dil paketi); ya da aynı resim arşivde birden çok konumda durur ve yalnızca biri değişti | Ekran görüntüsünü çıkarılan adaylarla karşılaştır, kullanılan kopyayı bul; resmi içerik özetiyle (hash) tanı ve **bütün** konumlarına yaz (`grafik.md` "Önceki oyunlardan tuzaklar") |
| Grafik yamasından sonra çevrilmiş metinler geri İngilizce oldu | Metin ve resim aynı dosyadaydı; resim adımı orijinal dosyadan başlayıp metin yamasını ezdi | Resim adımı, metin yazılmış baytlardan başlar (aynı dosyayı iki adım ayrı ayrı yazmaz) |
| Açılış uyarısı / jenerik İngilizce, `ara` da resim taraması da bulamıyor | Yazı videonun içinde | Oyunda aynı videonun altyazısız başka dil kopyası varsa iki videoyu farklayıp zamanlamaları çıkar ve Türkçe altyazıyı doğrudan temiz videoya bas (`-c:a copy`); yoksa kareyi çıkarıp bindir (`yeni-oyun.md` "video ve program kodu") |
| Evet/Hayır, kayıt uyarısı gibi kısa yazılar İngilizce, hiçbir RomFS dosyasında yok | Yazı program kodunda (exefs `main`) | `ara`'yı çözülmüş `main` üzerinde çalıştır; IPS yaması yaz |
| IPS yaması SD kartta ama hiçbir şey değişmiyor | Dosya adı yanlış: Atmosphère yapı kimliğinin **tamamını** (sondaki sıfır baytlar kırpılmış onaltılık) ister; kimlik 16 değil 20 bayt olabilir. Ya da güncelleme yüklüyken base'in kimliği kullanıldı | Kimliği NSO başlığından oku (0x40'tan 32 bayt), sondaki sıfırları kırp; base ve güncelleme için ayrı dosya üret. Ofset = bellek adresi + 0x100 |
| Program kodundaki Türkçe yazı başka alfabeden harfler (ör. Japonca) gibi görünüyor | Program kodundaki yazı UTF-8 değil, oyunun kendi harf kodlamasıyla bayt bayt çiziliyor | Türkçe harfleri oyunun harf tablosuyla kodla (o oyunun font/harf notu) |
| Uzatılan program kodu yazısı oyun açılınca bozuluyor / boşalıyor veya IPS ile açılışta çöküyor | Yazı sıfırlarla dolu "boş" alana konmuştu; o alan çalışma anında kullanılıyor ya da 16-bit karakter dönüşüm tablosu (açılışta ters tablo kurulurken tek uzunluklu ASCII/UTF-8 sonundaki `(harf, 0x00)` = `0x00XX` veya UTF-16LE ASCII harfleri ezerek dosya/shader yüklemesini bozuyor) | Önce kanıtla boş salt okunur bölgeye/yerinde yaz; 16-bit tabloya yazmak zorunluysa UTF-8 dizgilerini `\0` bitiricisi **çift** adrese gelecek şekilde hizala (`len % 2 == 1` ise tek adresten başlat, `< 0x0250` taşma = 0), UTF-16LE dizgilerini `.ro` içinde özgün yerine yaz |
| Makine çevirisinden sonra bazı harfler kutucuk | Çeviri, fontta olmayan bir harf üretti (ör. şapkalı `â`) | Kontrol Et'te font denetimi; harfi fontta olanla değiştir, sözlüğe kural ekle |
| Mod çok büyük (GB düzeyinde) | LayeredFS dosyanın tamamını değiştirir; birkaç üyesi değişen dev arşivler de bütün olarak moda girer | Önce oyunun yerel yama arşivi desteğine bak; yoksa **Skyline** veya `main.npdm` gerektirmeyen bağımsız **`exefs/subsdk9` `nn::fs` delta kancası** (`OpenFile`/`GetFileSize`/`ReadFile`/`CloseFile` + `.delta` segment tablosu, `svcQueryMemory` ayrı assembly işlevinde) ile yalnızca değişen baytları saklayıp kalanını orijinal RomFS'ten oku (SHA-256 ile doğrula) |
| Mod uzun süren üretimden sonra eksik çıktı, kullanıcı bir girdiyi daha bekliyordu | Kullanıcıdan gelecek resim / kare beklenmeden üretime başlandı | Uzun üretimden önce bekleyen kullanıcı girdilerini sor ve günlüğe yaz |
| Türkçe harfler kutucuk değil ama anormal geniş boşlukla (full-width) basılıyor | Oyun kodu (`main` NSO) yerel metin motoruna glif genişliğini yalnızca `< 0x80` aralığında aktarıyor; üstü tam genişlikli yedek hücreye düşüyor | `main` NSO'da `0x80` döngü üst sınırını bulup `0x180`'e çıkaran dinamik Build ID'li IPS32 yaması (`exefs_patches`) yaz |
| SDF/TMP yamalanan `ö ü ç ş ı` harfleri taban çizgisinden 1–2 px aşağıda veya kayık görünüyor | Yeni glifin metrikleri ekran-uzayı ölçeği (`mw/rw`, `mh/rh`) ve SDF iç payı yerine ham atlas pikseline göre hesaplandı | Glifi taban harfin ekran-uzayı `ink_left` / `ink_bot` / `advance` değerine 0,00 px kilitle; cihaza atmadan piksel önizlemesiyle doğrula |
| Ana diyalog %100 Türkçe ama tuş adları (`%CTRL_*%`) ve kayıt/zorluk pencereleri İngilizce | Çalışma zamanı belirteçleri ve sistem mesajları ana metin arşivinin dışındaki ikili sözlükte (`common`/`all` içi Protobuf vb.) tutuluyor | Metindeki `%…%` / `{…}` belirteçlerini ve `common`/`all` içindeki ikili mesaj tablolarını bulup `derived_files` ile yama arşivine yaz |
| Menü/HUD görsellerinin bir kısmı Türkçe, aynı veya benzer ekranlarda kalanı İngilizce | Yazılı dokular hem dil paketinde hem dilden bağımsız `all` paketinde ya da birden çok AssetBundle kopyasında duruyor | İlk taramada tüm arşiv katmanlarını (`all` + dil paketleri + iç içe bundle'lar) tara; kopyaların tamamına yaz ve varsa `*-patch` arşivi + LZ4 kullan |
| Üst katman CPK'sına yeni font/grafik üyesi eklenince yeni üyeler yüklenmiyor, mevcut metinler de boşalıyor | Oyun CPK TOC tablosunda `(DirName, FileName)` üzerinde ASCII (büyük/küçük harf duyarlı) ikili arama yapıyor; sona eklenen yeni satırlar sıralamayı bozuyor | CPK TOC satırlarını `(DirName, FileName)` ASCII alfabetik sıraya dizip `ID`'leri `0..N-1` olarak yeniden numarala |
| CPK yeniden kurulunca dosya gereksiz büyüyor ya da yeni adla oluşturulan yama CPK'sı Switch'te reddediliyor | Yinelenen ortak `(offset, size)` blokları ayrılıyor; bazı motorlar yalnızca orijinal hash/MD5 CPK adlarını ve paralel boyut listesini kabul ediyor | Değişmeyen ortak blokları ve `ITOC`/`ETOC` yapısını koruyarak orijinal adıyla yeniden kur; paralel boyut indeksini (`cpk_list` vb.) orijinal dosya boyutu değişmeden yerinde güncelle |
| Gevşek metin dosyaları ek paket/DLC metinlerini ezmiyor ya da yama arşivindeki font çalışmıyor | Ek paket arşivleri en sonda yüklenip öncekileri ezer; arayüz fontları ise açılışta eklenti listesinden önce ana arşivden okunur | En sona küçük bir yama eklentisi + tek yama arşivi ekle (yükleme listesi sonuna); erken yüklenen fontları gevşek dosya + geçersiz kılma ayarıyla ver |
| `derived_files` ile font yamalanınca aynı paketteki çevrilmiş metinler kayboluyor | Dışa aktarıcı `derived_files` çıktısını aynı yoldaki metin paketinin üstüne yazar | İç paketin üyelerini ayrı yollarla (`paket/üye`) sunup `rebuild` aşamasında metin ve fontu tek pakette birleştir |
| `WIN`, `Critical`, `Now Loading` gibi HUD yazıları ne `ara`'da ne tek parça PNG'lerde görünüyor | Kelimeler tek resim değil; doku atlasındaki tekil harf sprite'larından eşlik eden animasyon/yerleşim betiğiyle diziliyor | Doku atlasında tekil harf blokları görülüyorsa kelimeleri değiştirmek için animasyon/yerleşim betiğini de çöz; yalnızca PNG düzenlemek yetmez |
| Unity oyununda `I2Languages` olduğu hâlde yerleşik okuyucu 0 metin döndürüyor | Bazı sürümlerde `TermData` içinde `Flags` alanı `Languages_Touch`'tan önce geliyor veya `mLanguages` içinde dil kodu boş sütunlar (`Description` vb.) bulunuyor | Eklentide bu `TermData` alan dizilimini ve boş dil kodlu sütunları destekleyen özel okuyucu yaz |
| Yüzde ifadeleri (`10% chance`, `25% Fire`, `% daha`, `%X`) dışa aktarmada bozuluyor veya "doğrulanamadı" hatası veriyor | Kontrol kodu regex'i C `printf` bayraklarına boşluk (` `) ve büyük harf (`A–Z`) eklediği için `% Fire` / `% daha` / `%X` dizelerini sahte yer tutucu (`⟦n⟧`) sanıp kelimeleri bölüyor | `printf` kontrol kodu regex'inde boşluk bayrağını (` `) asla kullanma; yalnızca oyunda gerçekten geçen küçük harfli belirteçleri (`%d`, `%i`, `%u`, `%f`, `%.0f`, `%s`) yakala ve yüzde ifadeli regresyon testi ekle |
| İkili bitmap atlas font yaması açılışta `Data Abort` ile çöküyor | Motor başlık ve sayfa/boyut/glif tablolarını dosya başındaki sabit/küçük meta tamponla okuyor; yeni tablolar dosya sonuna (`append`) eklenince gösterici ayrılmamış belleğe düşüyor | Sayfa, boyut, kerning ve glif tablolarını dosya başında orijinal sırasında (doku/XTX verilerinden önce) tut; orijinal doku bloğunu topluca kaydırıp yeni atlas sayfasını sona ekle |
| Depodaki eklenti düzeltildiği hâlde dışa aktarmada eski davranış/hata sürüyor | `%LOCALAPPDATA%\NXCeviri\eklentiler\<ad>\` altında eklentinin eski kopyası var ve kullanıcı klasörü depo klasörünü gölgeliyor (`arac eklentiler` bunu `[GÖLGE]` olarak gösterir) | Düzeltilen eklenti dosyalarını kullanıcı eklenti klasörüne de kopyala (veya tek kopya bırak) ve `arac eklentiler` ile gölgeleme olmadığını doğrula |

### H. Tüm bunlardan sonra hâlâ belirsiz
Sorunu **küçült**: tek dosya, tek satır, tek harf. Elle üretilmiş küçük örnekle (yani gerçek oyun dosyası olmadan)
tekrarlanabiliyorsa test yaz; tekrarlanmıyorsa gerçek dosyada `dogrula`'yı çalıştır. Çözemezsen kullanıcıya hangi
bilgiyi toplayıp (TitleID, sürüm, `teshis-raporu.md` özeti, yapılan adımlar, hata ekranı) bir konu açabileceğini söyle;
oyun dosyası ya da oyun metni gönderme.

## Karar noktaları
- Hatayı yeniden üretemiyorsan çözüm önerme; önce "ne gördüm / ne bekliyorum" yaz.
- Düzeltme sonrası aynı yoldan tekrar dene (yeni, boş bir mod klasörüne üretilir: hedef klasör boş olmalı).
- Cihazda deneme kullanıcıdadır.

## Bitti ölçütü
Kullanıcı aynı ekranda sorunun gittiğini söyledi **ya da** neden bulundu, kalıcı çözümü yazıldı (test + belge) ve
kullanıcının yapacağı deneme açıkça belirtildi.

## Kullanıcıya rapor
Belirti → bulunan neden → yapılan düzeltme → kullanıcının deneyeceği şey. Tahmini neden ile kanıtlanan nedeni ayır.
