# Bulut ve Windows kanıt karşılaştırması

Windows tarayıcı kaydındaki (`browser-results.txt`) 391 RH gözlem satırı, `37399fa0c574a7e49a7704609d798300d39aa59b` tarihli tam bulut kabul kaydındaki (`../final/browser-results.txt`) 391 RH satırıyla, gözlem etiketi ve o etiketin koşudaki sırası üzerinden karşılaştırıldı. RH-023'e özgü 29 gözlem satırı ayrıca `../final/observations.txt` dosyasına karşı birebir doğrulandı.

Normalleştirme kuralları:
- `chromium=<sürüm>` alanı platformdaki Chromium derleme sürümü farkı için normalleştirilir (`chromium_version`).
- PostgreSQL kilit yarışı gözlemindeki süreç kimlikleri (`pids=<pid1>,<pid2>`) çalışma zamanı PID farkı için normalleştirilir (`postgresql_pid`).
- Diğer tüm alanlar (HTTP durum kodları, erişilebilirlik ihlal/eksik sayıları, yerleşim ölçümleri, audit sayıları, yetki kararları) normalleştirilmeden birebir karşılaştırılır.

| Kategori | Adet |
| --- | ---: |
| IDENTICAL | 385 |
| EXPECTED_ENVIRONMENT_DIFFERENCE | 6 |
| UNEXPECTED_DIFFERENCE | 0 |
| NOT_COMPARABLE | 0 |

Beklenen altı ortam farkının beşi Chromium sürümüne (`156.0.8078.79` → `159.0.8154.6`: `RH014_BROWSER`, `RH015_BROWSER`, `RH016_BROWSER`, `RH017_BROWSER`, `RH018_BROWSER`), biri PostgreSQL kilit deneyi süreç kimliklerine (`pids=1219,1379` → `pids=1189,1342`: `RH018_CONCURRENCY`) aittir. Bu alanlar çıkarıldığında satırların kalan bölümleri birebir eşleşti. Açıklanamayan davranış farkı sıfırdır. RH-023'ün **29/29** gözlemi birebir eşleşti. [391 gözlemin satır bazında karşılaştırması](observation-comparison.json)

Canlı katalog JSON'u (`rh022-catalog.json`) bulutla semantik olarak birebir aynıdır: 20 ana tablo, 20 PK, 30 FK, 34 CHECK, 91 NOT NULL, 6 UNIQUE, 33 indeks, 1 kısmi tekil indeks, 4 kısıt tetikleyicisi, 14 saklı yordam, 9 rapor görünümü, 9 kanonik işlev, 20 RLS/20 FORCE RLS tablo, 98 politika ve 10 yönetilen rol eşleşti. Katalog metni (`catalog.txt`) satır sonu farkı (Windows CRLF / Linux LF) normalleştirildiğinde birebir aynıdır. Canlı OpenAPI (`openapi-live.json`), arşivlenmiş benchmark özeti (`rh022-benchmark.json`) ve temiz plan ağacı (`rh022-plan.json`) bulutla semantik olarak eşleşti. Süreler ve ekran görüntüsü piksel değerleri eşitlik ölçütü olarak kullanılmadı. [Canlı katalog](rh022-catalog.json) · [Benchmark](rh022-benchmark.json) · [Plan](rh022-plan.json)
