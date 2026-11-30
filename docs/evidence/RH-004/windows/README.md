# RH-004 Windows doğrulaması

30 Kasım 2026 tarihli Windows Docker Desktop ve PowerShell kanıtı. Tarih, görüntülerdeki kanıt klasörü zaman damgasıyla desteklenir. ZIP’teki altı özgün PNG’nin imzası, okunabilirliği ve arşiv girdileriyle bayt eşitliği doğrulandı. Kaynak ZIP olduğu gibi korundu.

| Yayımlanan görüntü | Piksel | Gözlem |
|---|---:|---|
| [01-migration-success.png](01-migration-success.png) | 956 × 1015 | Üç sağlıklı servis ve `0008_currency_codes` → `0011_finance_applications (head)` yükseltmesi. Head denetimi ve `alembic check` başarılı. |
| [02-integrity-catalog-redacted.png](02-integrity-catalog-redacted.png) | 957 × 1015 | PostgreSQL 18.6, Alembic revizyonu ve bütünlük nesnesi sayımları. |
| [03-new-constraints-redacted.png](03-new-constraints-redacted.png) | 958 × 1012 | Dört CHECK ve kısmi UNIQUE indeksin yerel PostgreSQL tanımları. |
| [04-integrity-tests-redacted.png](04-integrity-tests-redacted.png) | 956 × 1016 | 7 şema testi 1,10 saniyede, 28 yarış dışı bütünlük testi 5,60 saniyede geçti. |
| [05-concurrency-tests.png](05-concurrency-tests.png) | 951 × 791 | 19 yarış testi 4,23 saniyede geçti. Son üç yarışın sonuçları okunabiliyor. |
| [06-system-health.png](06-system-health.png) | 957 × 1011 | Backend, PostgreSQL ve frontend sağlıklı. Backend canlılık yanıtı `alive`. Backend ve frontend proxy hazırlık yanıtları `ready`. |

02, 03 ve 04 numaralı yayımlanan kopyalarda yalnızca geçici dizin yollarındaki yerel Windows hesap adı maskelendi. Maske dışındaki pikseller kaynakla karşılaştırıldı. Bu kopyaların boyutları özgün dosyalarla aynıdır ve baytları redaksiyon nedeniyle farklıdır. 01, 05 ve 06 numaralı yayımlanan dosyalar ZIP’teki girdilerle bayt düzeyinde aynıdır. Görseller parola, belirteç ve hassas kişisel veri açısından incelendi.

İlk görüntüde `0008_currency_codes` revizyon adı yanlışlıkla PowerShell komutu olarak girildiği için `CommandNotFoundException` oluştu. Ardından `upgrade head`, `current --check-heads` ve `alembic check` başarıyla çalıştı. Son kontrol `No new upgrade operations detected.` döndürdü.

## PostgreSQL kataloğu

Görüntüdeki bütün sayımlar ve revizyon bulut kataloğuyla eşleşti.

| Ölçüt | Windows ve bulut |
|---|---:|
| PostgreSQL / Alembic | 18.6 / `0011_finance_applications` |
| Alan tablosu / kolon | 20 / 114 |
| NOT NULL / identity kolon | 89 / 13 |
| PK / FK / UNIQUE / CHECK | 20 / 30 / 6 / 33 |
| Bileşik anahtar | 13 |
| Alan indeksi / tekil ifade indeksi / kısmi tekil indeks | 29 / 2 / 1 |
| Normal / kısıt tetikleyicisi | 22 / 4 |
| Ertelenebilir / başlangıçta ertelenen kısıt tetikleyicisi | 4 / 4 |
| İç bütünlük fonksiyonu / tetikleyici döndüren fonksiyon | 21 / 15 |

RH-008 iş fonksiyonu teslimi ayrı kapsamdır. [Bulut kataloğu](../catalog.txt)

### Windows görüntüsünde görülen PostgreSQL ifadeleri

- `ck_project_members_interval` — `CHECK ((ended_at >= joined_at))`. Bitiş girildiğinde üyelik başlangıcından önce olamaz.
- `ck_project_advisors_interval` — `CHECK (((ended_at IS NULL) OR (ended_at >= assigned_at)))`. Atama açık kalabilir, bitiş verildiyse başlangıçtan önce olamaz.
- `ck_tasks_completion` — `CHECK ((((status = 'done'::text) AND (completed_at IS NOT NULL)) OR ((status <> ALL (ARRAY['done'::text, 'archived'::text])) AND (completed_at IS NULL)) OR (status = 'archived'::text)))`. Tamamlanmış görev zaman gerektirir. Arşivleme önceki tamamlanma zamanını koruyabilir.
- `ck_expenses_no_self_approval` — `CHECK (((status <> 'approved'::text) OR (decided_by <> requester_id)))`. Talep sahibi kendi giderini onaylayamaz.
- `ux_project_members_active_leader` — `CREATE UNIQUE INDEX ux_project_members_active_leader ON public.project_members USING btree (project_id) WHERE ((ended_at IS NULL) AND (member_role = 'leader'::text))`. Proje başına en çok bir aktif lider sağlar. Arşiv dışındaki projeler için tam bir lider şartı ayrıca işlem sonunda çalışan alt sınır kontrolüne dayanır.

## Test ve commit sonrası durum

Windows görüntülerinde **54** başarılı test var. Bulut Linux’ta **65** test geçti. Bulut toplamı 4 birim, 3 entegrasyon, 7 şema, 47 bütünlük ve 4 frontend testinden oluşur. İki koşumun kapsamları örtüşür. [Bulut doğrulaması](../../RH-004.md#nihai-test-sonuçları)

| Windows görüntüsünde görünen yarış | Gözlenen sonuç |
|---|---|
| İptal ve ardından bekleyen onay | İki işlem de commit oldu. İlk gider iptal, ikincisi onaylı. Onaylı toplam 60, tahsis 100. |
| Fırsat kapatma ile başvuru | Kapatma commit oldu. Başvuru `P2001 rh004_application_window` ile geri alındı. Fırsat kapalı ve başvuru sayısı sıfır. |
| Proje başlangıcını değiştirme ile kilometre taşı ekleme | Tarih değişikliği commit oldu. Erken kilometre taşı `P2001 ri_milestones_project_start` ile geri alındı. Kilometre taşı sayısı sıfır. |

Görüntüde yarış paketinin toplamı ve yalnızca son üç sonuç ayrıntılı görünüyor. ZIP altı PNG içeriyor. Ayrı Windows ham metin günlükleri veya commit çıktısı teslim edilmedi. Bulut yarış kanıtı ayrı kaynaktır. [Bulut yarış çıktısı](../concurrency-results.txt)

## GitHub Actions

PR #6 başı `78097ba7e40f74e9c0b522fcca9149fd6d196454` için **46469476449** koşusu başarılı. Backend, şema ve migration, RH-004 bütünlük ve yarış, frontend ve sağlık adımları başarılı. Birleştirme commit’i `8a7c141af90ec64e110d6b2e73b76545ef46aef9` için **46469811452** koşusu da başarılı. REST API isteğinde proxy `CONNECT tunnel failed, response 403` döndürdü. Sonuçlar GitHub web sayfalarından doğrulandı. [PR denetimleri](https://github.com/luciusarch/ResearchHub/pull/6/checks) · [PR koşusu](https://github.com/luciusarch/ResearchHub/actions/runs/46469476449) · [Main koşusu](https://github.com/luciusarch/ResearchHub/actions/runs/46469811452)
