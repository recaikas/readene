# Test sonuçları

29.12.2026, GitHub Actions: Windows Server 2022 ve Windows Server 2025. İki sistemde de 77 testin 77'si geçti, atlanan test yok.

| # | Senaryo | Sonuç | Test |
|---|---|---|---|
| 1 | Aynı fotoğraf farklı klasörlerde | Geçti | `test_same_photo_in_two_folders` |
| 2 | Aynı fotoğraf farklı adlarla | Geçti | `test_same_photo_with_different_names` |
| 3 | Aynı ad ve boyut, farklı içerik (tek bayt fark) | Geçti | `test_same_name_and_size_but_different_content` |
| 4 | Aynı video farklı klasörlerde | Geçti | `test_same_video_in_different_folders` |
| 5 | Büyük videolar: 300 MB'ta bellek sınırı, 4,3 GB'lık dosyalar | Geçti | `test_large_videos_use_little_memory`, `test_files_over_4_gb` |
| 6 | Farklı boyut ve çözünürlükte fotoğraflar | Geçti | `test_resized_and_recompressed_are_not_duplicates` |
| 7 | Bozuk, boş ve okunamayan dosyalar | Geçti | `test_corrupt_empty_and_unreadable_files_are_reported` |
| 8 | Ayrı disk: NTFS ve exFAT sanal diskler | Geçti | `test_external_drive` |
| 9 | Taramanın durdurulması | Geçti | `test_cancel_stops_quickly_and_keeps_verified_groups`, `test_stop_button` |
| 10 | Geri Dönüşüm Kutusu, dosya kutuda içeriğiyle doğrulandı | Geçti | `test_real_recycle_bin`, `test_external_drive`, `test_recycle_bin_quota` |

## Derlenmiş EXE

Python'a erişimi olmayan bir ortamda `--self-test` ile çalıştırıldı. Bütün fotoğraf ve video türlerinde tarama ve önizleme, bütün video türlerinde uygulama içi oynatma, arayüz ve Geri Dönüşüm Kutusu geçti.

## Ölçümler (Linux, SSD)

- 60.000 fotoğraf (1,2 GB): ilk tarama 15 sn, önbellekle 5 sn; en yüksek bellek 94 MB.
- Tarama, önizleme ve oynatma sırasında açılan internet bağlantısı: 0.

## Sınanmayanlar

- Windows 10 ve 11 masaüstü sürümleri (aynı çekirdeği kullanan sunucu sürümlerinde sınandı).
- Fiziksel USB disk (sanal disklerle sınandı).
- Kod imzalama (sertifika yok).
