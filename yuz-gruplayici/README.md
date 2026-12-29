# Yüz Gruplayıcı

Fotoğraf ve videolardaki yüzleri bulup aynı kişiye ait olanları gruplayan, tamamen yerel çalışan Windows programı. Yüz tespiti YuNet, yüz karşılaştırması SFace ile OpenCV DNN üzerinden yapılır.

Kullanım: [KULLANIM_KILAVUZU.txt](KULLANIM_KILAVUZU.txt)

## EXE üretme

- **GitHub Actions:** `Yüz Gruplayıcı EXE` iş akışı her gönderimde testleri çalıştırır, EXE'yi üretir, internet erişimi güvenlik duvarıyla kapalıyken sınar ve `YuzGruplayici` paketini oluşturur.
- **Kendi bilgisayarınızda:** Python 3.12 (64 bit) kurup `derle.bat` dosyasını çalıştırın. Sonuç `dist\YuzGruplayici.exe` olur. Derleme internet ister, program istemez.

Model dosyaları depoda tutulmaz; `modelleri_indir.py` bunları OpenCV Model Zoo'dan alıp SHA-256 ile doğrular ve EXE'nin içine konur. Teslim paketindeki kaynak kod ZIP'inde modeller de vardır.

## Yapı

| Dosya | Görev |
|---|---|
| `yuz/analyze.py` | Yüz tespiti, hizalama, 128 boyutlu özellik, kalite ölçümü |
| `yuz/video.py` | Kare örnekleme, videodaki aynı kişiyi tek kayıtta toplama, kaldığı yerden sürdürme |
| `yuz/cluster.py` | Gruplama algoritması |
| `yuz/db.py` | SQLite kayıtları, kullanıcı düzeltmeleri |
| `yuz/scan.py`, `yuz/worker.py` | Tarama akışı, ayrı analiz süreçleri |
| `yuz/hardware.py` | GPU denemesi, bellek ve çekirdeğe göre iş sayısı |
| `yuz/report.py` | CSV, XLSX, JSON, HTML |
| `yuz/ui/` | Arayüz (PySide6) |
| `yuz/selftest.py` | EXE'nin kendini sınaması: `YuzGruplayici.exe --self-test <medya> <sonuç.json>` |

## Gruplama

1. Yeterli kalitedeki yüzler ortalama bağlantılı kümelemeyle birleştirilir: iki kümenin bütün yüz çiftlerinin ortalama kosinüs benzerliği eşiği (varsayılan 0,45) geçmelidir. Tek bir benzer çift iki kişiyi birleştiremez.
2. Aynı fotoğrafta veya videonun aynı anında görünen iki yüz aynı kişi sayılmaz.
3. Düşük kaliteli yüzler gruplara temel olmaz; her grubun birbirinden farklı, en kaliteli örnekleriyle karşılaştırılır ve daha yüksek benzerlik ister.
4. İki gruba yakın veya eşiğin altında kalan yüz belirsiz bırakılır.
5. Kullanıcının düzeltmeleri kesindir ve sonraki gruplamalarda korunur.

## Lisanslar

| Bileşen | Lisans |
|---|---|
| YuNet modeli | MIT (`models/YuNet-LICENSE.txt`) |
| SFace modeli | Apache 2.0 (`models/SFace-LICENSE.txt`) |
| OpenCV | Apache 2.0 |
| Qt / PySide6 | LGPL 3.0 |
| PyAV, FFmpeg | BSD, LGPL 3.0; Windows paketindeki x264 ve x265 GPL 2.0 |
| NumPy, Pillow, openpyxl | BSD, MIT-CMU, MIT |

SFace, akademik veri kümeleriyle eğitilmiştir (CASIA-WebFace, VGGFace2, MS-Celeb-1M). Model dosyası Apache 2.0 ile yayımlanır; ticari kullanımda veri kümelerinin koşulları ayrıca değerlendirilmelidir.

Sınama fotoğrafları kamu malı NASA görüntüleridir: [tests/foto/KAYNAKLAR.md](tests/foto/KAYNAKLAR.md)
