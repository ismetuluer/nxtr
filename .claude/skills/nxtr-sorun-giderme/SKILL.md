---
name: nxtr-sorun-giderme
description: NXTR ile üretilen modda sorun olduğunda kullan: oyun açılmıyor veya çöküyor, metin kutudan taşıyor, harfler kutucuk, bazı satırlar İngilizce kalmış, mod görünmüyor, bozuk görünen kontrol kodu.
---

# NXTR: sorun giderme

1. `AGENTS.md`'yi baştan sona oku (anahtar, oyun dosyası, dürüst rapor kuralları).
1b. Oyunun eklentisi varsa önce klasöründeki (eklenti yoksa oyun klasöründeki) `NOT.md` ("Belirti → neden → çözüm") ve `CALISMA_GUNLUGU.md`'yi
   ("Cihaz sonuçları") oku. Bulunan nedeni oyunun `NOT.md` tablosuna, kullanıcının cihaz sonucunu günlüğe yaz;
   başka oyunda da geçerli dersi oyun adı vermeden rehberin G tablosuna ekle.
2. `docs/rehber/sorun-giderme.md` rehberini baştan sona oku.
3. Kullanıcıdan belirtiyi ekranda gördüğü haliyle al (hangi ekran, hangi cümle, modun yeri, TitleID/sürüm), sonra rehberdeki
   karar ağacını (A-H; G = başka oyunlarda yaşananlar) izle. Harf sorunuysa `docs/rehber/font.md`, resimdeki yazıysa `docs/rehber/grafik.md`.
   Özellikle: `≥ 0x80` harfler geniş boşlukluysa ExeFS `< 0x80` genişlik döngüsüne; diyalog içinde İngilizce tuş/sistem
   ifadeleri kaldıysa `common`/`all` içindeki ikili i18n tablolarına; Türkçe grafik oyuna yansımadıysa yinelenen kopya ve
   `all` arşivine; IPS32 sonrası açılış çökmesinde `.data` içindeki 16-bit karakter tablolarının tek uzunluklu dizgilerle
   ezilip ezilmediğine; mod boyutu GB düzeyindeyse Skyline / `exefs/subsdk9` `nn::fs` delta kancasına; yeni üye eklenen
   CPK'da TOC ASCII alfabetik sırası, paralel boyut indeksi ve aynı pakette metin+font (`derived_files`) çakışmasına bak.
4. Nedeni komut çıktısıyla kanıtla; tahmini tahmin olarak belirt. Sorunu küçült (tek dosya, tek satır) ve düzeltmeyi test
   ile sabitle.
5. Cihazda denemeyi kullanıcıdan iste ve ne deneyeceğini açıkça söyle. Kısa Türkçe rapor: belirti, neden, düzeltme,
   kullanıcının sıradaki adımı.
