# RH-007 PostgreSQL raporlama görünümleri

`0013_reporting_views`, `public` şemasında sekiz yerel PostgreSQL görünümü kurar. Sonuçlar sorgunun MVCC görünümünden okunur. Başka bir işlem commit ettiğinde yeni READ COMMITTED sorgusu değişikliği görür. İşlemin geri alınması önceki rapor sonucunu korur. [Rutin ve görünüm tutarlılığı](evidence/RH-007.md)

## Çıktı sözleşmeleri

Sütunlar katalogdaki sırayla verilmiştir. Tüm kimlikler ve sayımlar `bigint`. Tablo, boş çocuk koleksiyonlarının ve filtrelenmiş satırların beklenen karşılığını gösterir. [Ölçülen PostgreSQL kataloğu](evidence/RH-007/catalog.txt)

| Görünüm | Satır anahtarı ve kapsanan küme | Sıralı sütunlar ve türleri | Boş küme ve kapsam |
|---|---|---|---|
| `v_project_progress` | Proje başına bir satır | `project_id bigint`, `eligible_count bigint`, `done_count bigint`, `progress_pct numeric(5,2)` | Uygun görev yoksa `0, 0, 0.00`. |
| `v_student_skills` | Aktif öğrenci ve beceri başına bir satır | `user_id bigint`, `skill_id bigint`, `skill_label text`, `proficiency integer` | Beceri yoksa aynı öğrenci için beceri sütunları NULL olan tek satır. |
| `v_team_workload` | Aktif proje üyeliğinin `(project_id, user_id)` çifti | `project_id bigint`, `user_id bigint`, `open_count bigint`, `done_count bigint` | Atanmış uygun görev yoksa iki sayaç sıfır. Biten üyelik kapsam dışı. |
| `v_active_opportunities` | Sorgu anında başvuruya açık fırsat başına bir satır | `opportunity_id bigint`, `title text`, `organizer text`, `category text`, `closes_at timestamp with time zone`, `max_team_size integer` | Taslak, kapalı, gelecekte açılacak ve süresi geçmiş fırsatlar kapsam dışı. |
| `v_mentor_workload` | En az bir aktif ataması olan danışman başına bir satır | `advisor_id bigint`, `active_project_count bigint`, `upcoming_session_count bigint` | Aktif ataması var ve nitelikli görüşmesi yoksa sıfır görüşme. Yalnız geçmiş ataması olan danışman kapsam dışı. |
| `v_project_budget_summary` | Bütçesi olan proje başına bir satır | `project_id bigint`, `currency text`, `allocated_amount numeric(14,2)`, `approved_amount numeric(14,2)`, `pending_amount numeric`, `remaining_amount numeric(14,2)`, `utilization_pct numeric(5,2)` | Boş bütçede iki gider toplamı sıfır ve bakiye tahsis. Sıfır tahsiste kullanım `0.00`. |
| `v_project_success_stats` | Proje başına bir satır | `project_id bigint`, `application_count bigint`, `accepted_count bigint`, `published_avg_score numeric(5,2)` | Başvuru yoksa iki sayaç sıfır. Yayımlanmış puan yoksa ortalama NULL. |
| `v_masked_student_profiles` | Aktif öğrenci başına bir satır | `user_id bigint`, `display_name text`, `masked_email text`, `masked_phone text` | RH-008 e-posta için `fn_mask_email` kullanır. Telefon doluysa `***`, NULL ise NULL. |

## Hesaplar ve zaman

- **İlerleme ve ekip yükü.** İlerleme `100 × done / eligible`. `todo`, `in_progress`, `review` ve `done` uygun durumlardır. Açık görev sayaçları ilk üç durumu kapsar. Ekip yükü görevleri proje ve atanan kişiye göre önceden toplar. Üyelik aktifliği `ended_at IS NULL` ile tanımlanır. [ADR-002](architecture/ADR-002.md) · [Üyelik sözleşmesi](DATA_INTEGRITY.md)
- **Öğrenci kapsamı.** İki görünüm de `users.is_active` ve `student` rolünün varlığını arar. Rol sorgusu bir varlık denetimi olduğundan ek roller satırları çoğaltmaz. [Rol modeli](SECURITY.md)
- **Fırsatlar ve danışmanlık.** `statement_timestamp()` çağıran SQL komutunun başlangıç zamanını verir. `open` fırsatın penceresi `opens_at ≤ sorgu zamanı < closes_at`. Danışman ataması `ended_at IS NULL` iken aktiftir. Yalnız aynı proje ve danışman çiftine ait, `scheduled` ve sorgu zamanından sonra planlanan görüşmeler sayılır. Atama ve görüşme toplamları danışman başına ayrı hesaplanır. [Danışmanlık bütünlüğü](DATA_INTEGRITY.md)
- **Bütçe.** Giderler bütçe anahtarında toplanır. Yalnız `approved` bakiye ve kullanım hesabına girer. `pending` ayrı gösterilir. Her tutar bütçenin kendi ISO para birimindedir. Bekleyen toplam tek bir `numeric(14,2)` giderin üst sınırını aşabildiğinden `pending_amount` kısıtsız `numeric` kullanır. Tahsis, onay ve bakiye `numeric(14,2)` kalır. [ADR-001](architecture/ADR-001.md)
- **Başvuru başarısı.** Bütün başvurular ve `accepted` alt kümesi sayılır. `published_at` dolu değerlendirmeler önce başvuru başına ortalanır. Proje, mevcut başvuru ortalamalarının eşit ağırlıklı ortalamasını döndürür. Yuvarlama son aşamada iki haneye uygulanır. [Değerlendirme sütunları](DATA_DICTIONARY.md#application_evaluations)

## Yetkilendirme sınırı

Sekiz görünüm `security_invoker=true` kullanır ve `PUBLIC` ayrıcalıkları kapalıdır. Maskeli görünüm ayrıca `security_barrier=true` kullanır. E-posta sütunu RH-008’de kanonik `fn_mask_email` çağrısına bağlandı. Uygulama rolü erişimi ve dar `rh_mask` owner-context yapılandırması RH-010 kapsamında. [İşlev sözleşmesi](USER_DEFINED_FUNCTIONS.md) · [ADR-004](architecture/ADR-004.md)

`v_project_budget_summary`, çağıran için gider RLS’si etkin olduğunda satır döndürmez. RH-009 yetkili bütçenin bütün giderlerinin görünür olduğunu doğrulayıp bu korumayı değerlendirecek. İlerleme ve iş yükü için proje, görev ve üyelik politikaları ilgili kayıtların tamamını görünür kılmalı. RH-009 bu kapsama, en dar sütun izinlerine ve yetkisiz erişim testlerine dayanarak rapor erişimini açacak. Bugünkü katalog ve testler geliştirme sahibinin sorgu doğruluğunu, `PUBLIC` reddini ve dar test rolü sınırını gösterir. [Güvenlik planı](SECURITY.md)

RH-008 skaler ilerleme ve değerlendirme okuyucuları, ilgili görev veya değerlendirme girdilerinde çağırana RLS etkin olduğunda NULL verir. Doğrudan görünüm erişiminde yetkili toplam kapsamının eksiksizliği RH-009 kapsamında doğrulanacak. [İşlev yetkileri](USER_DEFINED_FUNCTIONS.md#yetki-ve-görünürlük)

## Tekrar üretme

Depo kökünde, Alembic head uygulanmış Compose ortamında katalog ve sentetik smoke sonuçlarını alın. İkinci komut kendi geçici veritabanını kurar.

```bash
docker compose exec -T db sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_views.sql
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/views/test_reporting.py::test_smoke_row_grains_and_fan_out
```

PowerShell kılavuzu katalog, test, örnek satır ve servis sağlığı dosyalarını arşivler. [Windows doğrulaması](evidence/RH-007-windows.md)
