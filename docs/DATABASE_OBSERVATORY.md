# RH-022 · Veritabanı Gözlemevi

Gözlemevi, canlı PostgreSQL uygulama kataloğunu ve doğrulanmış RH-011 deney arşivini ayrı kaynaklar olarak sunar. Arayüz `/observatory` rotasındadır. SQL nesnesi ve ölçüm açıklamaları akademik bağlam sağlar. [İlişkisel tasarım](DATABASE_DESIGN.md) · [Normalizasyon](NORMALIZATION.md) · [Deney protokolü](PERFORMANCE_BENCHMARKS.md)

## İzinler ve veri akışı

| Aktör | Katalog | Deney ve plan |
| --- | --- | --- |
| Etkin uygulama yöneticisi | Okuma | Okuma |
| Öğrenci, danışman, koordinatör ve değerlendirici | 403 | 403 |
| Oturumsuz, etkinliği kaldırılmış veya süresi geçmiş oturum | 401 | 401 |

Uygulama rolleri, mevcut Bearer oturumundan ve işlem içindeki güncel kullanıcı kaydından doğrulanır. `rh_app` ve `rh_credential_reader` kısıtlı LOGIN kimlikleriyle çalışır. Sahiplik NOLOGIN rollerinde kalır. Her okuma yetkiyi denetler ve `Cache-Control: no-store` döndürür. Arayüzün geçici sorgu önbelleği oturum nesline bağlıdır. [Kimlik doğrulama](AUTHENTICATION.md) · [RLS](AUTHORIZATION.md)

| GET yolu | Kaynak ve kapsam |
| --- | --- |
| `/api/v1/observatory/catalog` | Canlı public uygulama tablosu, sütun, kısıt, sıralı FK, indeks, kanonik SQL nesnesi, politika komutu ve yönetilen rol metadata’sı |
| `/api/v1/observatory/benchmarks` | Arşiv, ortam/ölçek/dağılım/iş yükü/yapılandırma filtresi, en çok 100 sonuç ve ofset |
| `/api/v1/observatory/plans/{scenario_id}` | Seçili arşiv senaryosunun sınırlı plan ağacı. Bilinmeyen geçerli anahtar 404, geçersiz filtre 422 |

Katalog, 20 alan tablosunun izin listesini ve public `sp_`, `v_`, `fn_` nesne sınıflarını kullanır. Tablo, alan ve ilişki sırası katalogdan okunur. NOT NULL, PostgreSQL 18’in `attnotnull` sütun işaretinden tek kez sayılır. Kısmi UNIQUE bir indeks özelliğidir. Bir ifade indeksi için ifade yerine boş sütun konumu döner. Boyut, ilişkili indeksin fiziksel bayt sayısıdır. FK uçları izinli tablolara bağlanır. ER görünümü seçilen tabloya komşu ilişkileri gösterir. FK sütun sırası metinsel bağlantıda korunur.

İç şemalar, satır verileri, gövdeler, varsayılan değerler, RLS ifadeleri, ACL metinleri ve indeks ifadeleri HTTP modelinin dışında kalır. Alembic `0031_observatory_revision_read`, `rh_app` için yalnız `public.alembic_version.version_num` sütununa SELECT ekler. Downgrade aynı sütun yetkisini iptal eder. [OpenAPI](evidence/RH-022/openapi.json)

## Arşiv ve plan

Paketleme, bulut ve Windows RH-011 özetlerini deney sonuçları, eşdeğerlik verisi, manifest ve sıkıştırılmış örnek sayımlarıyla karşılaştırır. Bulut manifestindeki daha sonra güncellenmiş `progress.md` anlatı dosyası ölçüm girdisi kapsamının dışındadır. Ölçüm dosyalarının hash’leri korunur. Her ortamda 6 veri kümesi, 240 okuma ve 12 yazma bloğu bulunur. Her blok 2 ısınma ve 7 ölçüm içerir. 14 okuma iş yükü, 11 indeks adayı ve 4 kalıcı indeks kaydedilmiştir. Ürün 480 okuma yapılandırmasını sunar. Yazma blokları deney envanterinde yer alır. [Bulut özeti](evidence/RH-011/observatory-summary.json) · [Windows özeti](evidence/RH-011/windows/full/observatory-summary.json)

Ekrandaki medyan, planın ilgili olduğu yapılandırmanın `statistics.median_ms` değeridir. Özetin `optimized_median_ms` alanı birleşik optimize konfigürasyona aittir. Hızlanma baseline medyanının seçili medyana oranıdır. Süre azalması farkın baseline medyanına oranının yüzdesidir. Sonuç negatif olabilir. Min, maksimum, IQR, planlama medyanı, tampon sayaçları ve varsa indeks kurulum bilgisi ölçüm bağlamını açıklar. Ölçümler sentetik ve sıcak önbelleklidir. Süre karşılaştırması her ortamın kendi baseline değeriyle yapılır.

Plan izdüşümü bilinen düğüm türleri, izinli ilişki ve indeks adları, satır, döngü, maliyet ve tampon sayaçlarını içerir. Paketleme sınırlı sayısal değerleri, en fazla 80 düğümü ve 15 bağlantı derinliğini denetler. SQL, `Filter`, `Index Cond`, `Output` ve diğer ifadeler bütün derinliklerde çıkarılır. Plan ağacı arşivi okur. İstemcinin seçimi bir PostgreSQL komutu çalıştırmaz. PostgreSQL maliyeti süre birimi değildir.

## Doğrulama

AC-02–05 şema ve bütünlük, AC-06 gerçek prosedür kataloğu, AC-07 görünümler, AC-08 UDF, AC-09 güvenlik ve performans, AC-10 ürün akışı için izlenebilirlik sağlar. Akademik kabul durumları mevcut matriste korunur. [Akademik kabul matrisi](ACCEPTANCE_MATRIX.md)

Kilitli backend ortamında paketleme denetimi `PYTHONPATH=backend python backend/tools/package_observatory.py --check` ile yapılır. İzole koşucuda `RH022_FOCUS=1` dört Gözlemevi senaryosunu, `RH022_ACCEPTANCE=1` tam tarayıcı grubunu çalıştırır. `RH022_VERIFY_BACKEND=1` izole PostgreSQL üzerinde odaklı backend testini de çalıştırır. [Kabul kanıtı](evidence/RH-022.md) · [Windows PowerShell 5.1](evidence/RH-022-windows.md)

Bağımsız Windows koşusunda katalog, kısıt, FK, indeks, SQL nesnesi ve rol metadata’sı bulutla eşleşti. Gösterilen RH-011 değerleri kaynak deney arşivine aittir. [Karşılaştırma](evidence/RH-022/windows/comparison.md)

Alembic 0032 sonrasında canlı Gözlemevi envanteri yeni yönetim prosedürleri ve hesap projeksiyonunu kapsar. RH-011 katalogları ve arşiv paketinin SHA-256 değeri tarihsel kanıt olarak korunur. [Yönetim sözleşmesi](ADMINISTRATION.md)
