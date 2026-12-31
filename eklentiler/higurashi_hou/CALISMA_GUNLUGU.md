# Çalışma Günlüğü — `higurashi_hou`

## Şimdiki durum
- **Durum:** İlk canlı test modu **`HigurashiTR_TestMod`** üretildi ve diskten geri okuma doğrulamasından **sıfır hatayla** geçti!
  - Konum: `D:\Nintendo\Higurashi When They Cry Hou\HigurashiTR_TestMod\`
  - `atmosphere\contents\0100F6A00A684000\romfs\patch.rom` (**128,494,407 bayt**, 193 üye; `data.rom`'a dokunulmadı)
    - `main.snr`: `ch1` (`output-scripts/ch1/`, 66 dosya) içinden **5.230 Türkçe satır** enjekte edildi (`+205.200` bayt, `5.230/5.230` birebir geri okuma, `1.758.146` talimat, `108.233` `CodeAddress`, **`0` geçersiz hedef**).
    - `newrodin.fnt`: `FNT4` +18 Türkçe glif (`16.300.877 → 16.328.592` bayt).
    - **68/68** doğrulanmış `turkce/*.png` görseli `PIC4` olarak paketlendi (`errors=0`); 4 örnek diskten geri okunup görsel doğrulandı.
  - `atmosphere\exefs_patches\HigurashiTR\255F1313E400E1315AF9B4B4DDC73F4EC7AFCE62.ips` (**142 bayt**, 6 kayıt: `0x8540..0x8551` Shift-JIS→UCS-2 tablosu + 5 kısa Türkçe UI dizgisi).
  - İkili `main_upd.bin` üzerinden `0x8140..0x8144` (`VA 0x1538E4`), `0x8540..0x8551` (`VA 0x153EC4`, 18×`0x30FB`) ve `0x889F` (`0x4E9C 亜`) kesin olarak yeniden doğrulandı.
- **Sıradaki adım:**
  1. Kullanıcı `.nxproj` içinde aktarılan **105.555** satırı inceleyip isterse bu hâliyle güncel `patch.rom` + `IPS32` + 68 `PIC4` modunu dışa aktarabilir ve Switch/emülatörde deneyebilir.
  2. Kalan **87.952** `patch.rom>main.snr` satırı (ağırlıklı olarak 9 konsol özel bölümü) NXTR içinden çevrilebilir; ayrıca `oni_usoda.png` beyazlaştırma ve `mea_note7.png` düzeltmesi yapılabilir.

## Yapılanlar (güncelleme)
12. `Remilya/Higurashi` `output-scripts/ch2..ch10/` (**595 dosya**, 16s, `fail=0`) indirildi; toplam **661 dosya / 139.568 `OutputLine` çifti** indekslendi.
13. `remilya_import.py` 4 katmanlı eşleyiciye yükseltildi: birebir + gevşek (`!/?` korumalı) + noktalama/tilda (`len>=6`) + ardışık 2–4 PC satırı birleştirme + konuşmacı öneki + `@-` ham motor kodu koruması + `si:`/`sv:`/`st:` güvenlik koruması. Birim testleri: **10/10 geçti**.
14. `Higurashi When They Cry Hou.nxproj` (`patch.rom>main.snr`) içine 1. turda **79.894**, 2. turda **+25.661** olmak üzere toplam **105.555 `redacted` satır (%54,5)** ve **100.743** çeviri belleği kaydı aktarıldı (`skipped_enc=2`, `skipped_u8_len=0`, sıfır yer tutucu hatası, `source_language = 'ja'`).

## Yapılanlar
1. Teşhis çalıştırıldı (`arac teshis`): `0100F6A00A684000` (v0 + v262144 + DLC `0100F6A00A685001`), 3 adet `ROM2` arşivi.
2. Referans İngilizce mod incelendi (`patch.rmm` 245 dosya + eski sürüm build ID'li `IPS32`).
3. 4 katmanlı bağımsız envanter tamamlandı; İngilizce modun atladığı `manual.txa`, `quiz/*.txa`, 4 `picture/t/` ve 9 `picture/c/` tespit edildi.
4. `ROM2` biçimi (`rom2.py`), `FNT4` + 4-mipmap LZSS biçimi (`font_fnt4.py`), `exefs/main` v262144 Shift-JIS→UCS-2 tablosu (`exefs_patch.py`), `SNR ` VM `relocator` (`snr_vm.py` + `snr.py`), `remilya_import.py`, `txa_pic.py` ve `plugin.py` eklentisi yazıldı.
5. `newrodin.fnt` 18 Türkçe harf ile yamandı (+27.7 KB); önizleme PNG gözle doğrulandı (`î`/`Î` şapka genişliği düzeltildi).
6. `PIC4 type=2` (sparse-rect, ayrı indeks + 8-bit alfa düzlemi) çözüldü ve `txa_pic.py` içine eklendi; 17 boş `orijinal/` PNG'si çözülmüş hâlleriyle yenilendi.
7. Tüm 113 `Remilya/Higurashi` aday görseli (71 doğrudan + 39 alias + 3 DLC) yan yana temas sayfalarıyla gözle doğrulandı: 68 `picture/t/` PNG'si `turkce/` klasörüne (4:3 `day_*` ve `omo*` en-boy oranı korunarak kenar rengiyle dolduruldu), 1 DLC PNG'si (`si_saikorosi_long`) `turkce_dlc/` klasörüne kopyalandı; 44 uyumsuz/hatalı/bekletilen aday dışlandı (ayrıntı `NOT.md`).
8. Birim testleri (`tests/test_plugin.py`): **10/10 geçti**.
9. `arac eklentiler`: `[TAMAM] higurashi_hou 0.2.0`, `İçe aktarma:` uyarısı yok.
10. `arac dogrula`: **2 geçti, 0 kaldı** (`data.rom>main.snr`: 159.354 girdi, `patch.rom>main.snr`: 193.507 girdi).
11. `Remilya/Higurashi` `output-scripts/ch1/` (66 `.txt`) indirildi; `scratch/build_test_mod.py` ile `HigurashiTR_TestMod` üretildi ve `patch.rom` diskten geri okunup doğrulandı (`mod_patch_rom_roundtrip.png`).

## Engeller ve çözümleri
- `.venv` içinde `pytest` yüklü değil; `tests/test_plugin.py` doğrudan Python ile de koşulabilir hâle getirildi.
- `main_upd.bin` NSO segmentleri bellekte `0xEE000`/`0x1AA000` hizalı olduğu için `nso.decompress` çıktısı segment ofsetlerine göre yeniden eşlendi.
- Çift-bayt Shift-JIS karakterlerinin ikinci baytı `0x40` (`@`) olduğunda regex kontrol kodu sanıyordu → `_tokenize` Shift-JIS farkındalıklı tek-geçişli tarayıcıya çevrildi.
- `PIC4` `flags` alanının üst baytlarında (`0x10003`) veri bulunduğu için `flags == 3` boş PNG üretiyordu → `(flags & 0xFF) == 3` olarak düzeltildi.
- `PIC4 type=2` boş PNG üretiyordu → 20 baytlık başlık + `1024B BGRA palet + indeks + alfa` düzlemleri çözülerek `txa_pic.py` içine eklendi.
- `Remilya/Higurashi` PC dosya adlarıyla yapılan otomatik eşleşmede `maturi_txt1..13`, `oni_gomen1..3`, `si_maturi1/2`, `ta_3a1..4d`, `wagabu`, `txa__kakera__54` gibi sahte eşleşmeler tespit edildi → tamamı gözle ayıklanarak `turkce/` dışına alındı.

## Cihaz / emülatör sonuçları
- Henüz cihazda/emülatörde denenmedi.
