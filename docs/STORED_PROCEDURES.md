# RH-006 PostgreSQL iş prosedürleri

`0012_business_procedures` revizyonu `public` şemasına beş PL/pgSQL iş prosedürü kurar. `CALL` tek satır OUT sonucu döndürür. SQL çağrısında her OUT konumu için `NULL` yer tutucusu verilir. Aşağıdaki `$n` ifadeleri sürücüye bağlanan girişleri gösterir. [Katalog çıktısı](evidence/RH-006/catalog.txt)

| Parametreli SQL | IN türleri, sırayla | OUT sütunları |
|---|---|---|
| `CALL public.sp_create_project($1, $2, $3, $4, $5, $6, NULL)` | `text, text, timestamptz, timestamptz, bigint, integer` | `project_id bigint` |
| `CALL public.sp_submit_application($1, NULL)` | `bigint` | `application_id bigint` |
| `CALL public.sp_add_project_member($1, $2, NULL)` | `bigint, bigint` | `member_user_id bigint` |
| `CALL public.sp_update_task_status($1, $2, $3, NULL)` | `bigint, text, text` | `applied_status text` |
| `CALL public.sp_approve_expense($1, NULL, NULL)` | `bigint` | `expense_status text, remaining_amount numeric(14,2)` |

PostgreSQL rutin kataloğu son OUT türünü `numeric` olarak gösterir. Prosedür tahsis eksi güncel onaylı toplamdan elde edilen bakiyeyi `numeric(14,2)` türüne dönüştürür. Örneğin tam tahsis kullanıldığında istemci `0.00` alır. [Bütçe kararı](architecture/ADR-001.md)

## İş kuralları ve kapsam

| Komut | Yetki | Başarılı işlem |
|---|---|---|
| Proje oluştur | Aktif öğrenci veya koordinatör. Öğrenci yayımlanmış fırsatı, koordinatör kendi fırsatını kullanabilir. | Başlık ve özet boşluk dışı içerik ister. Başlangıç ve isteğe bağlı hedef tarih sonlu olmalı, hedef başlangıçtan önce olamaz. Bağlı projede açık zaman penceresi ve fırsat kapasitesi geçerlidir. Bağımsız proje pozitif yerel limit ister. `planning` proje ve aktif lider aynı SQL ifadesinde eklenir. |
| Başvur | Projenin aktif lideri. | Bağlı proje `planning` veya `active` durumunda olmalı. Kilitten sonra `clock_timestamp()` ile `opens_at ≤ şimdi < closes_at` ve `open` durumu denetlenir. RH-004 kapasiteyi, lideri ve başvuru zamanını INSERT sırasında tekrar denetler. Tek proje ve fırsat çifti için bir `submitted` başvuru oluşur. |
| Üye ekle | Aktif projede aktif lider ve aktif öğrenci rolündeki aday. | Aktif üyelik mükerrer sayılır. Tarihsel ilişki, ilk `joined_at` korunarak `member` rolüyle yeniden etkinleşebilir. RH-004 fırsattan veya bağımsız projeden alınan otoritatif kapasiteyi denetler. |
| Görev durumunu değiştir | Aktif projede aktif lider ya da göreve atanmış aktif üye. Yalnız lider iptal edebilir ve arşivleyebilir. | Beklenen ve kilit sonrası güncel durum eşleşmeli. Değişiklik RH-004 geçiş matrisine uymalı. `done` tamamlama anını yazar, yeniden açma temizler, arşivleme önceki değeri korur. |
| Masrafı onayla | Fırsatın güncel ve aktif koordinatörü. Kendi gider isteği ve bağımsız proje onayı `42501` ile reddedilir. | `pending` isteğe karar verilir. Bütçe kilidinden sonra onaylı tüm masraflar toplanır ve yeterli bakiye kontrol edilir. Gider `approved` durumuna geçer ve karar zamanı, karar veren, yeni bakiye üretilir. |

Fırsatın `eligibility_text` alanı insan incelemesine yönelik serbest metindir. Otomatik kabul kararında yayımlanma, zaman penceresi ve yetki kapsamı kullanılır. Bağımsız proje için yönetici onay politikası açık mimari karardır. [Veri sözlüğü](DATA_DICTIONARY.md) · [Bütünlük kuralları](DATA_INTEGRITY.md)

## Aktör bağlamı ve veritabanı yetkileri

İşlem sahibi, doğrulanmış sunucu kimliğini `set_config('researchhub.actor_id', aktor_kimligi, true)` ile aynı bağlantı ve işlemde kurar. Geçersiz veya aktif hesaba karşılık gelmeyen değer `42501` üretir. Rol, üyelik ve fırsat sahipliği PostgreSQL kayıtlarından çözülür. Adayın uygunluğu yalnız yetkili proje kapsamında sorgulanır. İstemciye yalnız güvenli hata eşlemesi sunulur. [Aktör güven sınırı](architecture/ADR-003.md)

0014’e kadar CALL tanımları `SECURITY INVOKER` ve `row_security=off` kullandı. RH-009 aynı imza ve OUT değerlerini `rh_command` sahipli `SECURITY DEFINER` ve `row_security=on` ile `rh_app` rolüne açar. Komutların ve işlem sonu tetikleyicilerinin ayrı politikası, kilitli kapasite ve finans kümelerini eksiksiz görür. `PUBLIC` ve gözlemcide EXECUTE kapalıdır. Kısıtlı uygulama rolü komut sahibine geçemez. [Komut matrisi ve ACL](AUTHORIZATION.md#komutlar-ve-raporlar)

Öğrencinin yeni projeye bağlayacağı fırsat başlangıçta açık kabul penceresinde görünür olmalı. Kapsam dışı veya bilinmeyen fırsat `42501`. Sahibi olan koordinatör için kapalı fırsat ve ilk kontrolden sonra kilit beklerken kapanan fırsat önceki `P2001` sözleşmesini sürdürür. RH-012 doğrulanmış oturumu kurar. İşlem ve denetim yazısı birlikte commit veya rollback olur. [Güvenlik ve işlem testleri](evidence/RH-009.md)

## Kilit, işlem ve hata sözleşmesi

- `READ COMMITTED` kullanılır. Bağlı proje oluşturma fırsatı önce kilitler. Başvuru ve üye ekleme fırsat → proje → ilgili üyelik sırasını kullanır. Görev değişikliği proje → görev sırasını kullanır. Masraf onayı önce fırsat sahipliğini paylaşım kilidiyle sabitler, ardından bütçe → masraf sırasını izler.
- Komutlar beklemeden sonra aktör ve değişebilen yetkileri yeniden denetler. Başvuru güncel sunucu saatini, görev değişikliği güncel durumu, onay güncel tutar ve toplamı kullanır. RH-004 kısıtları her yazma yolunda geçerlidir.
- Çağıran `BEGIN`, `COMMIT` ve `ROLLBACK` işlemlerini yönetir. Denetim ve iş yazımları aynı işlemde kalır. Sonuç satırını nihai kabul etmek için COMMIT başarısı gerekir. Bir hata işlem veya uygun SAVEPOINT geri alımı gerektirir.

| SQLSTATE | Sözleşme |
|---|---|
| `42501` | Aktör veya kapsam yetkisi yok. Yetkisiz masraf için durum ve bakiye açıklanmaz. |
| `P0002` | Yetkili kapsamda uygun kayıt bulunamadı. Üye ekleme bu sonucu uygun veya aktif aday yoksa verir. |
| `22023` | Pozitif kimlik, metin, tarih, limit veya durum girdisi geçersiz. |
| `23505` | Aynı proje-fırsat başvurusu veya aktif üyelik zaten var. |
| `P2001` | Zaman penceresi, durum, eski görev durumu, kapasite veya bütçe kuralıyla çatışma. RH-004’ün kural adı yeri geldiğinde olduğu gibi iletilir. |
| `40001`, `40P01` | PostgreSQL işlem serileştirme hatası veya kilitlenme. Tam rollback sonrasında aynı yetki ve girdiyle, yalnız güvenli işlemi baştan ve sınırlı sayıda yeniden dene. |

Üst satırları doğrudan değiştiren araçlar da RH-004 kilit sırasına uymalıdır. Hatalar istemciye SQLSTATE üzerinden eşlenir. Sistem, bilinen bir çatışmayı tekrar denemek yerine güncel durumu kullanıcıya sunar. [Kilit ve SQLSTATE matrisi](DATA_INTEGRITY.md)

## Denetim olayları

| Olay | `entity_type` | `old_data` anahtarları | `new_data` anahtarları |
|---|---|---|---|
| `project_created` | `project` | — | `status, opportunity_id` |
| `application_submitted` | `application` | — | `project_id, opportunity_id, status` |
| `member_added` | `project` | — | `member_user_id, reactivated` |
| `task_status_changed` | `task` | `status` | `status` |
| `expense_approved` | `expense` | `status` | `status, budget_id` |

Her olay aktör kimliği, etkilenen varlık kimliği ve sunucu zamanı taşır. JSONB yükü tabloda belirtilen alanlarla sınırlıdır. Denetim eklemesi başarısız olursa komutun satır yazımları da geri alınır. [Gerçek CALL ve denetim çıktıları](evidence/RH-006/call-results.txt)

## PostgreSQL üzerinde tekrar üretme

Depo kökünden, güncel Compose backend imajı ve migration uygulanmış geliştirme veritabanıyla çalıştırın. Test komutu ayrı ve geçici PostgreSQL veritabanı kurar. RH-005 smoke fixture’larını doğal anahtarlarıyla çözer, beş gerçek CALL çalıştırır ve commit sonrası kayıtları okur.

```bash
docker compose exec -T db sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_procedures.sql
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/procedures/test_commands.py::test_five_call_outputs_and_committed_audit_payloads
```

Önceden smoke verisi yüklenmiş, ayrı sentetik veritabanında örnek SQL. ROLLBACK örneğin yazımlarını geri alır.

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT pg_catalog.set_config('researchhub.actor_id', id::text, true)
FROM public.users WHERE email = 'seed-student-0001@researchhub.example';
CALL public.sp_create_project(
    'RH-006 SQL demonstration', 'Synthetic project',
    clock_timestamp(), NULL, NULL, 3, NULL
);
ROLLBACK;
```

Katalog ve test komutlarının PowerShell karşılıkları da hazırdır. [Windows doğrulaması](evidence/RH-006-windows.md)

RH-010, beş olay sözleşmesine ortak JSONB doğrulayıcısı, aktör ve hedef bağlamı, salt ekleme ve yönetici metadata raporu ekledi. Başarılı iş değişikliği ve audit olayı aynı çağıran işlemindedir. Doğrulayıcı reddi iş değişikliğini de geri alır. Bu denetim önceki kilit sırasına yeni satır kilidi eklemez. [Olay ve hata sözleşmesi](MASKING_AND_AUDIT.md)
