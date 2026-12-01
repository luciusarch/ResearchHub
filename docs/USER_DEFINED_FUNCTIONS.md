# RH-008 PostgreSQL işlevleri

`0014_business_functions`, `public` şemasına dört skaler PostgreSQL işlevi ekler. Üç hesap işlevi RH-007 görünümlerindeki kanonik değerleri okur. Maskeli öğrenci görünümü e-posta için `public.fn_mask_email(text)` kullanır. [PostgreSQL kataloğu](evidence/RH-008/catalog.txt)

## İmzalar ve sonuç sözleşmesi

| İmza | Sonuç | Kaynak ve davranış |
|---|---|---|
| `public.fn_calculate_project_progress(project_id bigint)` | `numeric` | `v_project_progress.progress_pct`. Uygun görev yoksa `0.00`. Proje görünmüyorsa veya görev kapsamı doğrulanamıyorsa NULL. |
| `public.fn_get_remaining_budget(project_id bigint)` | `numeric` | `v_project_budget_summary.remaining_amount`. Masrafsız bütçede tahsis, tam kullanım veya sıfır tahsiste `0.00`. Bütçe görünmüyorsa NULL. |
| `public.fn_calculate_project_eval_score(project_id bigint)` | `numeric` | `v_project_success_stats.published_avg_score`. Yayımlanmış puan veya görünür kapsam yoksa NULL. |
| `public.fn_mask_email(email text)` | `text` | Desteklenen biçimde ilk yerel karakter ve `***`. Diğer metinlerde `****`. |

Dördü de `STRICT` ve `SECURITY INVOKER`. NULL girdi NULL döndürür. Arama yolu `pg_catalog, pg_temp`. Üç rapor okuyucusu `STABLE PARALLEL RESTRICTED`. Saf metin işlevi `IMMUTABLE PARALLEL SAFE`. SQL gövdeleri oluşturma anında çözümlenir. PostgreSQL katalog bağımlılıkları üç görünüm okumasını ve maskeli görünümün işlev çağrısını kaydeder. [SQL nesnesi güvenliği](architecture/ADR-011.md)

Katalog üç sayısal dönüş türünü `numeric` olarak kaydeder. Görünümlerde ilerleme ve değerlendirme `numeric(5,2)`, bakiye `numeric(14,2)`. İşlevler bu iki ondalıklı değerleri doğrudan döndürür. [Görünüm sütunları](DATABASE_VIEWS.md)

## Kanonik hesaplar ve işlem anı

- **İlerleme.** Uygun durumlar `todo`, `in_progress`, `review` ve `done`. Görünüm `100 × tamamlanan / uygun` oranını hesaplar. `cancelled` ve `archived` dışlanır. [ADR-002](architecture/ADR-002.md)
- **Bakiye.** Görünüm, tahsisten yalnız onaylanmış masrafları düşer. Bekleyen ve reddedilen masraflar ile iptal edilmiş onaylar bakiyeyi azaltmaz. Her tutar kendi bütçesinin para biriminde kalır. [ADR-001](architecture/ADR-001.md)
- **Değerlendirme.** Yayımlanmış puanlar önce başvuru başına ortalanır, sonra proje başvuru ortalamalarının ortalaması alınır. Son yuvarlama görünümde yapılır. `100.00` ve `0.01` puanlarının ortalaması `50.005`, gözlenen iki haneli sonuç `50.01`. [Rapor formülleri](DATABASE_VIEWS.md)

READ COMMITTED altında işlev ve görünüm, erişim kapsamı tamken aynı değerleri verir. Yazıcı kendi işlemindeki değişikliği görür. Ayrı bağlantı, commit sonrasındaki yeni komutta güncellenmiş ilerleme ve bakiyeyi okur. Ayrı rollback koşusunda ilk sonuçlar korunur. [Gerçek işlem kayıtları](evidence/RH-008/function-results.txt)

## E-posta maskeleme grameri

PostgreSQL 18.6 UTF-8 ortamında yerel bölüm, `pg_catalog.pg_unicode_fast` altında `[:alnum:]` sınıfı ve `_`, `+`, `%`, `-` işaretlerinden oluşan bir veya daha çok parçadır. Tek noktalar dolu parçaları ayırır. Ardından tek `@` ve noktayla ayrılan en az iki ASCII alan adı etiketi gelir. Her etiket 1–63 karakterdir. İlk ve son karakter ASCII harf veya rakam, ara karakterler harf, rakam veya kısa çizgi olabilir. Yerel bölüm en çok 64, adresin tamamı en çok 254 UTF-8 baytı olabilir.

| Örnek | Çıktı |
|---|---|
| `First.Last+tag@sub-domain.example` | `F***` |
| `Şule@sample.example` | `Ş***` |
| `𐐀da@sample.example` | `𐐀***` |
| `a@@sample.example` | `****` |
| NULL | NULL |

Boşluk, kontrol karakteri, birden çok ayraç, boş parça, tırnaklı yerel bölüm, alan adresi literali ve kapsama alınmamış biçimler sabit redaksiyon döndürür. Bu gramer uygulamaya özgü bir alt kümedir. PostgreSQL `text` türü NUL karakteri kabul etmez. Her dolu çıktı dört Unicode kod noktasıdır. Desteklenen adres ilk yerel kod noktasını açığa çıkarır. İlk karakterin UTF-8 bayt genişliği ve biçimin desteklenme durumu gözlenebilir. [Maskeleme kararı](architecture/ADR-004.md)

## Yetki ve görünürlük

Migration dört işlev için `PUBLIC EXECUTE` yetkisini geri alır. İşlevi çağırma izni ve kaynak satırları okuma izni ayrı denetlenir. Yetkili rol için satırın kapsam dışında kalması NULL, nesne izninin eksikliği PostgreSQL `42501` sonucudur. [Aktör güven sınırı](architecture/ADR-003.md)

0014’te `row_security_active` koruması kısmi toplamı bastırdı. RH-009, eksiksiz satır kümelerini `rh_report` görünüm sahibi ve aktör kapsamı ile denetler. Üç kanonik işlev INVOKER olarak bu görünümleri okur. Yetkisiz veya destekleyici kaydı bulunmayan kapsamda ilgili işlev NULL üretir. `fn_mask_email` aynı saf dönüşümü korur. RH-010 görünüm değerlendirmesi için gerekli EXECUTE yetkisini verir. [Rapor yetki sınırı](DATABASE_VIEWS.md#yetkilendirme-sınırı)

RH-010 `fn_mask_phone(text) RETURNS text` işlevini ekler. 7–15 ASCII rakamı ve belgelenmiş ayırıcıları kabul eden saf IMMUTABLE STRICT INVOKER işlevi son iki rakamı, uygunsuz girdide sabit `****`, NULL girdide NULL döndürür. Maskeli görünüm `rh_mask` owner-context ve güvenlik bariyeriyle çalışır. `PUBLIC EXECUTE` kapalı. [Telefon grameri ve kapsam](MASKING_AND_AUDIT.md) [Güvenlik planı](SECURITY.md)

## Ekip önerisi kapsamı

`recommendation_profiles` kullanıcıya bağlı uygunluk saati, ilgi kategorisi ve deneyim verisini tutar. Açık rızanın hangi işlemle verildiğini, geçerliliğini ve geri çekilmesini doğrulayan uygulanabilir sözleşme eksik. İki öneri işlevi, açık rıza ve yetkili aday kapsamıyla birlikte Katman 2’de RH-019’a bırakıldı. ADR-007’nin beceri açığı, dört ağırlığı ve deterministik sıralaması bu kapsam için geçerli. [Nesne planı](SQL_OBJECTS_PLAN.md#fonksiyonlar) · [ADR-007](architecture/ADR-007.md)

## Tekrar üretme

```bash
docker compose exec -T db sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_functions.sql
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/functions
```

Test paketi PostgreSQL 18.6 üzerinde ayrı geçici veritabanları kullanır. PowerShell kılavuzu özgün çıktıları saklar ve Windows Masaüstü klasöründe kanıt ZIP’i oluşturur. [Windows doğrulaması](evidence/RH-008-windows.md)
