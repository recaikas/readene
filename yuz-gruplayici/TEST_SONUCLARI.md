# Test sonuçları

## Gerçek Windows (GitHub Actions, Windows Server 2022 ve 2025)

Her gönderimde iki sistemde de çalışır; EXE ancak bunlar geçince pakete girer.

- 42 otomatik test: gruplama, kullanıcı düzeltmeleri, tarama, duraklatma, video, arayüz, raporlar.
- Paketlenmiş EXE'nin 26 adımlık kendi sınaması, **internet erişimi güvenlik duvarıyla engelliyken**. Sınama boyunca EXE'nin dış bağlantıları izlenir; tek bağlantı bile testi düşürür.

EXE sınamasının kapsadıkları:

| Konu | Denetim |
|---|---|
| Biçimler | JPG, JPEG, PNG, BMP, TIFF, WEBP, MP4, MOV, AVI, MKV, M4V, WMV, MPEG dosyalarının hepsinde yüz bulunması |
| Kalabalık fotoğraf | Aynı fotoğraftaki 3 ve 4 yüzün hepsinin bulunması |
| Gruplama | Kişilerin karışmaması, aynı kişinin tek grupta toplanması |
| Video | Zaman damgaları, aynı yüzün bir kez kaydı, bulunan ana atlayıp oynatma |
| Tarama akışı | Başlatma, duraklatma, devam, durdurma |
| Kalıcılık | Program kapatılıp açılınca kayıtların ve düzeltmelerin korunması |
| Düzeltme | Bölme, birleştirme, adlandırma, gruptan çıkarma |
| Bozuk dosya | Taramayı durdurmadan listelenmesi |
| Raporlar | CSV, XLSX, JSON, HTML |
| Dosya güvenliği | Sınama sonunda bütün özgün dosyaların SHA-256, boyut ve tarihinin aynı kalması |

## Gruplama doğruluğu

- 13 astronotun aramalarından gelen 149 kamu malı fotoğraf (kasklı, profilden, siyah beyaz, onlarca yıl arayla): 418 yüz, 19 grup. Gruplar gözle tek tek incelendi, iki kişiyi karıştıran grup görülmedi. Kalan yüzlerin çoğu arka plandaki, yalnızca bir kez görünen kişilerdir ve belirsiz bölümündedir.
- 30.000 yapay yüz özelliği, 1.500 kişi: karışan veya bölünen kişi yok.
- Bilinen sınır: aynı kişinin yaklaşık 15 yıl arayla çekilmiş fotoğrafı kendiliğinden birleşmedi, belirsizde doğru gruba önerildi.

## Hız (4 çekirdekli sunucu, yalnızca işlemci)

| İş | Süre |
|---|---|
| 12 megapiksel fotoğraf, 4 yüz | 0,4 sn |
| 3 dakikalık 1080p video, 2 saniye aralık, 4 yüz | 20 sn |
| 30.000 yüzü gruplama | 19 sn |

## Denenmeyenler

- Windows 10 ve 11 masaüstü sürümleri (testler Windows Server üzerindedir)
- Ekran kartı: test makinelerinde GPU yoktur. Seçim ve sorun çıkınca işlemciye dönme kodu vardır, gerçek kartla çalıştırılmadı.
