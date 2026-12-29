# Kopya Temizleyici

Windows 10 ve 11 için, birebir aynı fotoğraf ve videoları bulan ve seçilen kopyaları Geri Dönüşüm Kutusu'na gönderen çevrimdışı program. Tek dosyadır: `KopyaTemizleyici.exe`. Kurulum gerektirmez.

**[KopyaTemizleyici.zip indir](https://github.com/recaikas/readene/releases/download/kopya-temizleyici-1.0.0/KopyaTemizleyici.zip)**

## Kullanım

1. `KopyaTemizleyici.exe` dosyasına çift tıklayın. Tek dosya her açılışta geçici klasöre açıldığı için pencere birkaç saniye sonra gelir.
2. **Klasör Seç…** ile taranacak klasörü ekleyin. Birden çok klasör eklenebilir (örneğin bilgisayar ve harici disk). Alt klasörler kendiliğinden taranır.
3. Gerekirse **Hariç Tut…** ile taranmayacak klasörleri ekleyin.
4. **Taramayı Başlat**'a basın. **Taramayı Durdur** o ana kadar doğrulanan kopyaları gösterir.
5. **Fotoğraflar** ve **Videolar** sekmelerinde soldan bir grup seçin; kopyalar sağda yan yana görünür.
6. Silinecekleri **Silinecek olarak işaretle** ile seçin. **Yalnızca bunu koru** gruptaki diğer kopyaları, **Toplu İşaretle** sekmedeki bütün grupları işaretler. İşaretlemek dosyayı silmez.
7. **Seçilenleri Sil…** tam yolları, dosya sayısını ve açılacak alanı gösterir; onay kutusu işaretlenmeden silme başlamaz.
8. **Raporu Kaydet…** sonuçları CSV veya TXT olarak kaydeder.

## Silme güvenliği

- Hiçbir dosya kendiliğinden seçilmez. Bir gruptaki son kopya işaretlenemez.
- Silmeden hemen önce hem silinecek hem korunacak dosya yeniden denetlenir. Tarama sonrasında değişen dosyaya dokunulmaz.
- Geri Dönüşüm Kutusu olmayan yerlerde (USB bellek, ağ sürücüsü), kutu kapalıysa veya dosya kutuya sığmıyorsa dosya silinmez, nedeni gösterilir. Harici sabit disklerde kutu vardır.
- Disk alanı, Geri Dönüşüm Kutusu boşaltılınca açılır.
- Kısayollar, bağlantı klasörleri ve aynı fiziksel dosyanın ikinci adı (sabit bağlantı) kopya sayılmaz.
- OneDrive gibi hizmetlerde yalnızca bulutta duran dosyalar indirilmez, hata raporunda gösterilir.

## Kopya tespiti

Aynı boyuttaki dosyalar SHA-256 ile karşılaştırılır; ad dikkate alınmaz. 4 MB'tan büyük dosyalarda önce üç küçük parça karşılaştırılır, farklıysa dosya elenir; aynıysa tamamı okunur. Kopya kararı yalnızca dosyanın tamamının SHA-256 değeriyle verilir. Benzer, yeniden boyutlandırılmış veya yeniden sıkıştırılmış dosyalar kopya sayılmaz.

Önbellek `%LOCALAPPDATA%\KopyaTemizleyici` klasöründedir ve dosyanın boyutu, tarihleri ve disk kimliği değişmemişse kullanılır.

## EXE'yi yeniden oluşturma

GitHub'da (Windows bilgisayar gerekmez):

1. Depoda **Actions → Kopya Temizleyici EXE** sayfasını açın. `kopya-temizleyici` dalındaki her kod değişikliğinde derleme kendiliğinden başlar.
2. Tamamlanan çalışmaya girin, sayfanın altındaki **Artifacts** bölümünden **KopyaTemizleyici** paketini indirin.
3. ZIP'in içindeki `KopyaTemizleyici.exe` kullanıma hazırdır.

Windows bilgisayarda (Python 3.12 ile, bu klasörde):

```
python -m pip install -r requirements-dev.txt
python -m pytest -n 2 tests
python -m PyInstaller --noconfirm KopyaTemizleyici.spec
```

Sonuç `dist\KopyaTemizleyici.exe` dosyasıdır.

## Antivirüs ve SmartScreen

EXE imzasızdır. Windows ilk açılışta "Windows kişisel bilgisayarınızı korudu" uyarısı gösterebilir: **Ek bilgi → Yine de çalıştır**.

Uyarıyı azaltmak için pakette UPX sıkıştırması kullanılmaz ve sürüm bilgisi eklenir. Kalıcı çözüm kod imzalamadır:

- **Azure Artifact Signing** (eski adı Trusted Signing) veya bir sertifika kuruluşundan OV/EV kod imzalama sertifikası alınır.
- İmzalama: `signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /a dist\KopyaTemizleyici.exe`
- İmzalı dosyanın SmartScreen itibarı indirildikçe oluşur; uyarı ilk günlerde yine görülebilir.
- Yanlış virüs bildirimi olursa dosya <https://www.microsoft.com/wdsi/filesubmission> adresinden incelemeye gönderilebilir.

## Kaynak yapısı

| Dosya | Görev |
|---|---|
| `kopya/scanner.py` | Klasör tarama, SHA-256, gruplama |
| `kopya/cache.py` | Hash önbelleği |
| `kopya/selection.py` | İşaretleme ve "en az bir kopya kalır" kuralı |
| `kopya/deleter.py`, `trash.py`, `winapi.py` | Doğrulama ve Geri Dönüşüm Kutusu |
| `kopya/preview.py` | Ayrı süreçte küçük resim, süre, çözünürlük |
| `kopya/ui/` | Arayüz ve video oynatıcı |
| `kopya/selftest.py` | Derlenmiş EXE'nin kendini sınaması (`--self-test`) |

## Pakete dahil bileşenler

Python (PSF), Qt ve PySide6 (LGPL-3.0), FFmpeg (LGPL-3.0), x264 ve x265 (GPL-2.0 veya sonrası), PyAV ve pillow-heif (BSD-3-Clause), Pillow (MIT-CMU).
