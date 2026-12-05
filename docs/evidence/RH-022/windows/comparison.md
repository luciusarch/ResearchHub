# Bulut ve Windows kanıt karşılaştırması

Windows tarayıcı kaydındaki 362 RH satırı, aynı kabul commit’ine ait özgün hotfix bulut koşusundaki 362 satırla, gözlem adı ve o adın koşudaki sırası üzerinden karşılaştırıldı. RH-022’ye ait 28 satır ayrıca saklanan bulut gözlem listesine karşı doğrulandı.

| Kategori | Adet |
| --- | ---: |
| IDENTICAL | 356 |
| EXPECTED_ENVIRONMENT_DIFFERENCE | 6 |
| UNEXPECTED_DIFFERENCE | 0 |
| NOT_COMPARABLE | 0 |

Beş fark Chromium sürümüne, bir fark PostgreSQL kilit deneyi süreç kimliklerine ait. Bu alanlar çıkarıldığında ilgili satırların kalan bölümleri eşleşti. RH-022’nin **28/28** gözlemi birebir eşleşti. [362 gözlemin satır bazında karşılaştırması](observation-comparison.json)

Canlı katalog JSON’u bulutla semantik olarak aynı. Bu karşılaştırma tablo ve sütunları, kısıtları, FK uçlarını ve sütun sıralarını, indeks ve SQL nesnesi envanterini, RLS politikalarını ve rol metadata’sını kapsar. 20 tablo, 30 FK, 33 indeks, 20 PK, 6 UNIQUE, 91 NOT NULL, 34 CHECK, 4 kısıt tetikleyicisi, 1 kısmi tekil indeks, 11 prosedür, 9 görünüm, 8 UDF ve 20 RLS/20 FORCE RLS tablo kaydı eşleşti. Katalog metni de bayt düzeyinde aynıydı. Fiziksel indeks boyutları bu koşuda eşleşti ve ortamdan etkilenebilir. Süreler ve ekran görüntüsü piksel değerleri eşitlik ölçütü olarak kullanılmadı. Canlı OpenAPI, arşivlenmiş benchmark kaydı ve temiz plan ağacı semantik olarak eşleşti. [Canlı katalog](rh022-catalog.json) · [Benchmark](rh022-benchmark.json) · [Plan](rh022-plan.json)
