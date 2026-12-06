# ResearchHub — Nihai Akademik Proje Raporu

## 1. Kapak Bilgileri

- **Proje Adı:** ResearchHub — From Ideas to Impact
- **Üniversite / Fakülte / Bölüm:** `[Üniversite / Fakülte / Bölüm — Kullanıcı tarafından doldurulacak]`
- **Ders / Dönem:** `[Ders Kodu ve Adı — Kullanıcı tarafından doldurulacak]`
- **Öğrenci / Ekip:** `[Öğrenci Adı Soyadı ve Numarası — Kullanıcı tarafından doldurulacak]`
- **Danışman:** `[Danışman Unvanı ve Adı — Kullanıcı tarafından doldurulacak]`
- **Teslim Tarihi:** 27 Aralık 2026 (`23:59 Europe/Istanbul` akademik teslim hedefi)
- **Doğrulanmış Kaynak Tabanı:** `ce28f1f45103d447fb64075281a70138ad3452bd` (RH-026 kapanış Main CI [`47571314468`](https://github.com/luciusarch/ResearchHub/actions/runs/47571314468))
- **Güncel kabul tabanı:** `f2741c0941c303ec6b5a9ff1417ab0dc825b4649` (Main CI #128 SUCCESS); bağımsız Windows kabulü `a5c18c1ed82dd8be2bc6fb6d249fd30257159d51` üzerinde PASS. [Kanıt özeti](../evidence/RH-027/windows-acceptance-summary.json).
- **PDF Durumu:** `NOT_GENERATED` (yerel ortamda `weasyprint`, `reportlab`, `pandoc`, `wkhtmltopdf` kurulu değildir; kesin kaynak bu Markdown belgesidir)

## 2. Türkçe Özet

ResearchHub, üniversite öğrencileri ve akademisyenler için araştırma fırsatları, proje yaşam döngüsü, ekip kurma, bütçe/gider kontrolü, kaynak kütüphanesi, danışmanlık görüşmeleri, analitik raporlama, veritabanı gözlemevi ve yönetim süreçlerini tek ilişkisel veritabanı (PostgreSQL 18.6) üzerinde bütünleştiren bir web uygulamasıdır. Akademik ölçütler yalnızca uygulama koduna bırakılmamış; `20` alan tablosu, `30` yabancı anahtar, `14` yerel saklı yordam (`CREATE PROCEDURE`), `9` `public` + `1` gözlem görünümü (`CREATE VIEW`), `9` kanonik işlev (`CREATE FUNCTION`), `20` `FORCE RLS` tablosu, `98` RLS politikası ve salt eklemeli denetim günlüğü (`audit_logs`) ile doğrudan veritabanı çekirdeğinde uygulanmıştır. Sistem `660` kanonik test kimliği (`395` backend pytest, `173` Vitest, `42` Node, `50` Chromium) ve bağımsız Windows PowerShell 5.1 kabul arşiviyle doğrulanmıştır.

## 3. Abstract (English)

ResearchHub is a full-stack academic research and project management platform built on PostgreSQL 18.6, FastAPI, SQLAlchemy 2, Psycopg 3, React 19, and TypeScript. Rather than simulating relational guarantees in application code, the platform enforces domain integrity and authorization directly inside PostgreSQL across `20` domain tables (`30` foreign keys, `34` CHECK constraints, `4` deferred constraint triggers, `33` indexes), `14` stored procedures (`sp_*`), `9` public plus `1` observation views, `9` canonical functions (`fn_*`), `20` FORCE RLS tables (`98` policies), and an append-only audit log. Verification spans `660` canonical automated tests (`395` pytest, `173` Vitest, `42` Node, `50` Chromium E2E), reproducible restricted-role SQL/HTTP benchmarks, and independent Windows PowerShell 5.1 acceptance runs.

## 4. Anahtar Kelimeler

PostgreSQL 18.6, İlişkisel Veritabanı Tasarımı, 3NF Normalizasyon, FORCE Row Level Security (RLS), Saklı Yordamlar, Kanonik Görünümler, FastAPI, React, TypeScript, Uçtan Uca Doğrulama.

## 5. Problem Tanımı

Üniversite araştırma projeleri çoğunlukla dağınık e-posta zincirleri, elektronik tablolar ve kimlik doğrulaması zayıf araçlarla yönetilmektedir. Bu parçalı yapı bütçe aşımı, mükerrer başvuru, yetkisiz veri görünürlüğü, izlenemeyen görev/kaynak değişiklikleri ve açıklanamayan ekip eşleştirmelerine yol açar.

## 6. Projenin Amacı

Akademik araştırma yönetimini tek ilişkisel veritabanı, tek dağıtılabilir REST API ve modern Türkçe web arayüzü üzerinde birleştirerek on akademik veritabanı mühendisliği ölçütünü (`AC-01`–`AC-10`) gerçek PostgreSQL verisi ve tekrar üretilebilir kanıtlarla göstermektir.

## 7. Kullanıcı İhtiyaçları

- **Öğrenci / Proje Lideri:** Fırsat keşfi, proje/ekip/görev yönetimi, kaynak kütüphanesi, rıza tabanlı ekip önerisi ve başvuru takibi.
- **Danışman (`advisor`):** Atanan projelerde rehberlik, görüşme planlama/tamamlama, geri bildirim ve iş yükü takibi.
- **Koordinatör (`coordinator`):** Fırsat ve bağlı proje bütçe/gider onaylarının satır kilidi güvencesiyle yönetimi.
- **Değerlendirici (`evaluator`):** Başvuru değerlendirme ve yayımlanmış puan kayıtları.
- **Yönetici (`admin`) & Denetçi (`auditor`):** Hesap/rol yönetimi, salt okunur denetim kayıtları ve Veritabanı Gözlemevi.

## 8. Sistem Kapsamı

Sistem tek dağıtılabilir FastAPI API (`63` OpenAPI operasyonu: `58` ürün, `2` auth, `3` sağlık), tek PostgreSQL `18.6` veritabanı (`0032_secure_administration`) ve `12` modüllü React/TypeScript web istemcisinden oluşur. Çoklu mikroservis, üretim e-posta gönderimi, harici ödeme geçidi ve yapay zekâ/LLM eğitimi kapsam dışıdır.

## 9. Fonksiyonel Gereksinimler

1. Kimlik doğrulama (`/api/v1/auth/login`, `/api/v1/auth/me`, öz parola değişikliği).
2. Fırsat kataloğu, filtreleme, sayfalama ve tekil başvuru gönderimi.
3. Atomik proje + lider oluşturma, ekip üyeliği, kilometre taşı ve Kanban görev yönetimi.
4. Para birimi ayrıştırmalı bütçe özeti ve satır kilitli gider onayı.
5. Açık rızaya dayalı, deterministik ve açıklanabilir ekip öneri puanlaması.
6. Proje kapsamlı DOI tekilliğine sahip Araştırma Kütüphanesi ve sürümlü düzenleme.
7. Danışman görüşme yaşam döngüsü (`scheduled` → `completed`/`cancelled`) ve iş yükü görünümü.
8. Kanonik ağırlıklı Analitik ve Ana Panel özetleri.
9. Salt okunur Veritabanı Gözlemevi ve Yönetim Merkezi.

## 10. Fonksiyonel Olmayan Gereksinimler

- **Güvenlik:** En az yetki (`rh_app`, `rh_credential_reader`), `FORCE RLS`, parametrik sorgular, Argon2id, HS256 JWT, append-only audit.
- **Veri Bütünlüğü:** ACID işlemler, ertelenebilir kısıt tetikleyicileri, `FOR UPDATE` yarış koruması.
- **Tekrar Üretilebilirlik:** Sabit Docker imaj digest'leri, hash-locked `backend/requirements.txt`, kilitli `package-lock.json`, deterministik sentetik seed (`--seed 42`).
- **Erişilebilirlik & Duyarlılık:** `360px`–`1440px` yatay taşmasız düzen, klavye erişimi, otomatik `axe-core` taramaları (`0` ihlal; `8` `MANUAL_REVIEW_REQUIRED` kontrast işaretçisi açık).

## 11. Teknoloji Seçimleri ve Gerekçeleri

- **PostgreSQL 18.6:** `FORCE RLS`, `CREATE PROCEDURE / CALL`, `DEFERRABLE` constraint trigger, kısmi UNIQUE indeks ve `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`.
- **FastAPI + SQLAlchemy 2 + Psycopg 3 + Pydantic 2 + Alembic:** Tip güvenli OpenAPI şeması, tek şema kaynağı (`database/migrations/versions/0001..0032`), işlem-yerel `set_config('researchhub.actor_id', ..., true)`.
- **React 19 + TypeScript + Vite + TanStack Query + Recharts:** Üretilmiş OpenAPI istemci sözleşmesi (`0` semantic drift), bellek içi oturum ve duyarlı modüler arayüz.

## 12. Sistem Mimarisi

Ayrıntılı diyagramlar: [01-system-context.mmd](diagrams/01-system-context.mmd) ve [02-architecture.mmd](diagrams/02-architecture.mmd). Web istemcisi yalnızca JSON REST uç noktalarıyla konuşur; API her istekte `rh_app` havuz bağlantısında işlem-yerel aktör bağlamını (`SET LOCAL`) kurar ve yetkili PostgreSQL nesnelerini çağırır.

## 13. Veritabanı ER Modeli

Canlı PostgreSQL `18.6` kataloğundan (`0032_secure_administration`, [schema-columns.json](../evidence/RH-027/schema-columns.json)) üretilmiş tam ER diyagramı (`20` `public` tablo, `120` sütun, PK/FK/UK/NULL işaretlemeleri ve `30` gerçek FK): [03-er-full-20-tables.mmd](diagrams/03-er-full-20-tables.mmd). Ayrı özel şema diyagramı (`rh_private.recommendation_consent_events`, `1` şema-arası FK): [03b-er-private-consent.mmd](diagrams/03b-er-private-consent.mmd). Okunabilir alt modül ER diyagramları: [04a-er-identity-skills.mmd](diagrams/04a-er-identity-skills.mmd), [04b-er-projects-work.mmd](diagrams/04b-er-projects-work.mmd), [04c-er-applications-finance.mmd](diagrams/04c-er-applications-finance.mmd), [04d-er-library-mentoring-audit.mmd](diagrams/04d-er-library-mentoring-audit.mmd) ve tam kardinalite doğrulama matrisi: [ER_CARDINALITY.md](diagrams/ER_CARDINALITY.md) ([er-verification.json](../evidence/RH-027/er-verification.json)).

## 14. 20 Tablonun Veri Sözlüğü

Tam sütun sözlüğü [DATA_DICTIONARY.md](../DATA_DICTIONARY.md) ve makinece okunur [schema-inventory.json](../evidence/RH-026/schema-inventory.json) / [schema-columns.json](../evidence/RH-027/schema-columns.json) içindedir:
`users`, `roles`, `user_roles`, `skills`, `user_skills`, `recommendation_profiles`, `opportunities`, `projects`, `project_members`, `project_skills`, `project_advisors`, `milestones`, `tasks`, `applications`, `application_evaluations`, `budgets`, `expenses`, `research_resources`, `mentor_sessions`, `audit_logs` (`120` sütun; ek özel tablo: `rh_private.recommendation_consent_events`, `5` sütun).

## 15. Kardinaliteler ve İlişkiler

Toplam `30` `public` yabancı anahtar (`ON DELETE RESTRICT`) canlı katalogda sütun-bazlı nullability ve tekillik kısıtlarıyla doğrulanmıştır ([ER_CARDINALITY.md](diagrams/ER_CARDINALITY.md)):
- **`1:0..1` ilişkiler (`3` adet, `PK`/`UNIQUE` sınırı):** `projects 1:0..1 budgets` (`budgets.project_id` `UNIQUE`), `users 1:0..1 recommendation_profiles` (`recommendation_profiles.user_id` `PK`) ve `projects 1:0..1 applications` (`applications.project_id` `UNIQUE` + bileşik FK `(project_id, opportunity_id)`).
- **`NULL` kabul eden isteğe bağlı FK'ler (`5` adet):** `projects.opportunity_id` (bağımsız projeler için `NULL`), `tasks(project_id, milestone_id)` (kilometre taşına bağlı olmayan görevler için `milestone_id NULL`), `tasks(project_id, assignee_id)` (atanmamış görevler için `assignee_id NULL`), `expenses.decided_by` (bekleyen giderlerde `NULL`) ve `audit_logs.actor_id` (sistem/anonim olaylar için `NULL`).
- **Zorunlu `1:N` ve `N:M` ilişkiler:** `users 1:N projects (created_by)`, `budgets 1:N expenses`, `projects 1:N milestones/tasks/research_resources`, `project_advisors 1:N mentor_sessions`, `applications 1:N application_evaluations`, `projects N:M users` (`project_members`, `project_advisors`), `users N:M roles` (`user_roles`), `users N:M skills` (`user_skills`) ve `projects N:M skills` (`project_skills`).

## 16. Aday Anahtarlar, Süper Anahtarlar ve İşlevsel Bağımlılıklar

Her alan tablosunda yapay `id` veya doğal bileşik anahtar (`user_roles`, `user_skills`, `project_skills`, `project_members`, `project_advisors`, `application_evaluations`) birincil anahtardır.
- **Alternatif aday anahtarlar:** `roles.code`, `skills.code`, normalize edilmiş `users.email`, `budgets.project_id`.
- **Kısmi alternatif kimlik (DOI):** `research_resources` üzerindeki `(project_id, normalize(doi))` kısmi `UNIQUE` indeksi **yalnız `doi IS NOT NULL` alt kümesinde** geçerlidir; DOI taşımayan kaynaklar `NULL` olarak birden fazla kez eklenebilir.
- **Bileşik FK hedefleri olarak süper anahtarlar:** `projects(id, opportunity_id)` ve `milestones(project_id, id)` `UNIQUE` kısıtları minimal aday anahtar değildir (`id` tek başına birincil anahtardır); bunlar `applications(project_id, opportunity_id)` ve `tasks(project_id, milestone_id)` bileşik yabancı anahtarlarının üst düzey proje tutarlılığını zorunlu kılması için tanımlanmış **süper anahtarlardır**.

## 17. 1NF, 2NF ve 3NF

- **1NF:** Tüm alanlar atomiktir; çok değerli beceri/rol/üye listeleri ayrı satırlardadır.
- **2NF:** Tüm bağlantı tablolarında anahtar dışı öznitelikler bileşik anahtarın tamamına bağlıdır (örn. `(project_id, user_id) -> (member_role, joined_at, ended_at)`).
- **3NF ve Koşullu Geçişli Bağımlılık:** Harcama para birimi `expenses` içinde değil `budgets.currency` üzerinde tutularak genel geçişli bağımlılıklar ayrıştırılmıştır. Kilometre taşı atanmış görevlerde (`milestone_id IS NOT NULL`) `tasks.milestone_id -> milestones.project_id` ilişkisi nedeniyle `tasks.project_id` üzerinde **koşullu geçişli bağımlılık** oluşur; bu durum Bölüm 18'de belgelenmiş bilinçli bir kontrollü tekrardır ([NORMALIZATION.md](../NORMALIZATION.md)).

## 18. Kontrollü Tekrarların Gerekçeleri

- **`applications.opportunity_id`:** `projects(id, opportunity_id)` süper anahtarı üzerine bileşik FK ile kilitlenmiştir; projenin bağlı olduğu fırsatla çelişen başvuruyu ve aynı proje için ikinci başvuruyu veritabanı düzeyinde engeller.
- **`tasks.project_id`:** Kilometre taşı atanmamış görevleri (`milestone_id IS NULL`) kapsamak, hem `milestones(project_id, id)` hem `project_members(project_id, user_id)` bileşik FK'lerini proje sınırına sabitlemek ve `FORCE RLS` politikalarının ek `JOIN` maliyeti olmadan proje kapsamını denetleyebilmesi için bilinçli kontrollü tekrardır.

## 19. PostgreSQL Veri Bütünlüğü

Canlı PostgreSQL `18.6` katalog envanteri: `20` PK, `30` FK, `34` CHECK, `91` NOT NULL, `6` UNIQUE, `1` kısmi UNIQUE indeks (proje kapsamlı DOI), `4` ertelenebilir constraint trigger ve `33` toplam kullanıcı tetikleyicisi ([DATA_INTEGRITY.md](../DATA_INTEGRITY.md)).

## 20. Stored Procedure Envanteri ve İmza Örneği (`14` `public.sp_*` · AC-06 Minimum `>= 5`)

`sp_create_project`, `sp_add_project_member`, `sp_update_task_status`, `sp_submit_application`, `sp_approve_expense`, `sp_create_research_resource`, `sp_edit_research_resource`, `sp_schedule_mentor_session`, `sp_reschedule_mentor_session`, `sp_complete_mentor_session`, `sp_cancel_mentor_session`, `sp_change_own_password`, `sp_admin_set_role`, `sp_admin_set_account_status` ([sql-object-inventory.json](../evidence/RH-026/sql-object-inventory.json)).

Canlı katalogdaki doğrulanmış imza: `public.sp_approve_expense(IN expense_id bigint, OUT expense_status text, OUT remaining_amount numeric)` (`SECURITY DEFINER`, `owner=rh_command`, `search_path=pg_catalog, pg_temp`, `row_security=on`, `public_execute=false`). Yordam, `researchhub.actor_id` işlem-yerel bağlamındaki aktörün yetkili bir `coordinator` veya `admin` olmasını zorunlu kılar:

```sql
-- Şematik çağrı imzası (bu blok raporda çalıştırılmamıştır; gerçek yürütme kanıtları
-- backend/tests/procedures/ ve backend/tests/core_api/test_security_acceptance.py içindedir):
BEGIN;
SELECT set_config('researchhub.actor_id', '<authorized_coordinator_or_admin_user_id>', true);
CALL public.sp_approve_expense(<pending_expense_id>, NULL, NULL);
COMMIT;
```

## 21. View Envanteri (`9` `public` + `1` `rh_observation` · AC-07 Minimum `>= 8`)

`v_active_opportunities`, `v_audit_events`, `v_masked_student_profiles`, `v_mentor_workload`, `v_project_budget_summary`, `v_project_progress`, `v_project_success_stats`, `v_student_skills`, `v_team_workload` + `rh_observation.authorization_inventory` (`8` public görünümde `security_invoker=false, security_barrier=true`; `v_audit_events` ve `authorization_inventory` üzerinde `security_barrier=true`).

```sql
-- Şematik okuma örneği (gerçek yürütme kanıtı: backend/tests/views/):
SELECT project_id, currency, allocated_amount, approved_amount, remaining_amount
FROM public.v_project_budget_summary ORDER BY project_id LIMIT 5;
```

## 22. UDF Envanteri (`9` kanonik `public.fn_*` · AC-08 Minimum `>= 4`)

`fn_admin_accounts`, `fn_calculate_project_eval_score`, `fn_calculate_project_progress`, `fn_calculate_team_compatibility`, `fn_completed_mentor_feedback`, `fn_get_remaining_budget`, `fn_mask_email`, `fn_mask_phone`, `fn_recommend_team_members`. Python tarafındaki hesaplamalar UDF olarak sınıflandırılmaz.

```sql
-- Şematik çağrı örneği (gerçek yürütme kanıtı: backend/tests/recommendations/ ve frontend/e2e/team-builder.spec.ts):
SELECT user_id, total_score, explanation FROM public.fn_recommend_team_members(<active_project_id>, 5);
```

## 23. İndeks ve Sorgu Optimizasyonu

`33` indeks (`29` zorunlu + `4` isteğe bağlı `0021_performance_indexes`). Tarihsel RH-011 (`480` toplam okuma senaryosu, `273` blob) ve RH-025 kısıtlı `rh_app` deneyleri ayrıntılı olarak [PERFORMANCE_SUMMARY.md](PERFORMANCE_SUMMARY.md) içindedir.

## 24. Transaction ve Concurrency Yönetimi

- Atomik proje + lider oluşturma: [07-project-creation-tx.mmd](diagrams/07-project-creation-tx.mmd).
- Satır kilitli gider onayı (`FOR UPDATE`): [08-budget-approval-lock.mmd](diagrams/08-budget-approval-lock.mmd).
- DOI yarışı (`201` + `409`, kesin `1` satır ve `1` `research_resource_created` audit) ve kayıp HTTP yanıtı sonrası UI uzlaştırması doğrulanmıştır.

## 25. RBAC, RLS ve Audit Mimarisi

`10` yönetilen rol, `2` kısıtlı LOGIN (`rh_app`, `rh_credential_reader`), `20` `FORCE RLS` tablosu, `98` RLS politikası ([06-rls-actor-context.mmd](diagrams/06-rls-actor-context.mmd)). `rh_app` üzerinde `SET ROLE rh_owner`, `SELECT password_hash FROM public.users`, `UPDATE/DELETE public.audit_logs` kesin `SQLSTATE 42501` ile reddedilir.

## 26. JWT ve Kimlik Doğrulama

Argon2id parola doğrulaması ayrı `rh_credential_reader` rolüyle yapılır; başarılı girişte HS256 JWT bellek içinde tutulur ([05-auth-jwt-flow.mmd](diagrams/05-auth-jwt-flow.mmd)). Durumsuz (stateless) politika gereği parola değişikliği/yeniden etkinleştirme eski süresi dolmamış token'ı iptal etmez (`R-02`).

## 27. Ekip Öneri Algoritması

Eğitilmiş makine öğrenmesi modeli veya LLM değildir; açık rızalı (`rh_private.recommendation_consent_events`) adaylar için `public.fn_recommend_team_members` ve `public.fn_calculate_team_compatibility` (`0024_recommendation_scoring.py`) deterministik ve açıklanabilir formülle puan üretir ([09-team-recommendation-flow.mmd](diagrams/09-team-recommendation-flow.mmd)):
- **Beceri açığı kapsaması (azami `55,00`):** `55 * covered_slots / greatest(total_gap, 1)` (kuruş hassasiyetinde yarım-yukarı yuvarlama)
- **Haftalık uygunluk (azami `20,00`):** `2 * least(coalesce(availability_hours, 0), 10)`
- **İlgi alanı eşleşmesi (`15,00` veya `0,00`):** `interest_category = linked_category` (`C` collation) ise `15`, aksi hâlde `0`
- **Deneyim puanı (azami `10,00`):** `2 * least(coalesce(experience_count, 0), 5)`
- **Toplam puan (azami `100,00`):** Bileşenlerin `numeric(5,2)` toplamı (`ORDER BY total_score DESC, user_id ASC`).

## 28. Frontend Modülleri ve Kullanıcı Deneyimi

`12` Türkçe ekran (Giriş, Ana Panel, Fırsat Merkezi, Başvuru Merkezi, Projelerim/Kanban, Bütçe Yönetimi, Araştırma Kütüphanesi, Mentor Merkezi, Akıllı Ekip Oluşturucu, Analitik, Veritabanı Gözlemevi, Yönetim Merkezi). Ekran kataloğu: [SCREENSHOT_CATALOG.md](SCREENSHOT_CATALOG.md), rol rehberi: [USER_GUIDE.md](USER_GUIDE.md). RH-025 bütünleşik finansal kabulünde (`RH025_FINANCE_UI`) gerçek gider onayı Bütçe UI üzerinden yapılarak kanonik SQL ≡ Proje API ≡ **Ana Panel API (`/api/v1/dashboard/summary`)** ≡ **Bütçe API/UI** ≡ **Analitik API/UI** tutarlılığı doğrulanmıştır; Ana Panel UI para birimi metni ayrıca RH-018 (`budgets.spec.ts`) kapsamındadır ve RH-025'te doğrudan Ana Panel UI metni olarak iddia edilmez.

## 29. API Mimarisi

`63` OpenAPI operasyonu (`58` ürün + `2` auth = `60` üretilmiş TypeScript istemci + `3` sağlık; `0` semantic drift). Ayrıntılı uç nokta güvenlik matrisi: [endpoint-security-matrix.json](../evidence/RH-026/endpoint-security-matrix.json).

## 30. Test Stratejisi ve Gerçek Sonuçlar

`660` başarılı test geçişi / `660` kanonik kimlik (`659` benzersiz ham görüntüleme adı; `mentor.test.tsx:310-311` parametrik ayrımı): `395` backend pytest, `173` Vitest, `42` Node, `50` Chromium E2E (`52/52` kriter referansı, `unresolved_test_ids=0`).

## 31. CI/CD ve Windows Kabul Kanıtları

GitHub Actions (`ci.yml`) tüm 660 testi, tam demo seed'i ve tekrar üretilebilir runtime performans probe'unu çalıştırır ([10-ci-acceptance-flow.mmd](diagrams/10-ci-acceptance-flow.mmd)). RH-026 kapanış Main CI [`47571314468`](https://github.com/luciusarch/ResearchHub/actions/runs/47571314468) `SUCCESS`; bağımsız RH-025 Windows arşivi (`135` tekrar, `12` doğrulayıcı, SHA-256 `86ae35fd018071e3aae04902808490bf0f573aaf48d880c08fee281af520d532`) doğrulanmıştır.

RH-027 bağımsız Windows kabulünde 308 test tekrarı (42 Node, 173 Vitest, 50 Chromium, 43 hedefli backend), 153/153 arşiv manifest girdisi, 61 teslim manifest girdisi, 52/52 kriter referansı, 11 HTTP ve 10 native UI demo kontrolü geçti. Kanonik 660 toplamına tekrarlar eklenmez. Kapanış PR ve son Main CI yayın kapısıdır; PDF/PPTX ve nihai paket açık. [Kanıt özeti](../evidence/RH-027/windows-acceptance-summary.json).

## 32. Performans Deneyleri

Özet ve gerçek ölçüm tabloları [PERFORMANCE_SUMMARY.md](PERFORMANCE_SUMMARY.md) içindedir. Tarihsel RH-011 ve çalışma zamanı RH-025 sonuçları birbirine karıştırılmadan ayrı raporlanır.

## 33. AC-01–AC-10 Kanıt Matrisi

`AC-01`–`AC-10` akademik minimum ve sınanan kapsam için `VERIFIED` durumundadır ([ACCEPTANCE_MATRIX.md](../ACCEPTANCE_MATRIX.md), [criterion-traceability.json](../evidence/RH-026/criterion-traceability.json)). Kazanılmış 100/100 akademik puan iddia edilmez.

## 34. Güvenlik ve Erişilebilirlik Sınırlılıkları

`R-01`–`R-06` açık riskleri ([open-risks.md](../evidence/RH-026/open-risks.md)): dev-only `vitest@3.2.7`/`tinypool@1.1.1` (`4` resmi GHSA, üretim paketi `0`), stateless JWT (`R-02`), tarihsel incelenmeyen PNG'ler (`R-03`), `37/58` üründe dolaylı/yardımcı sarıcılı negatif kapsam (`R-04`), `8` `MANUAL_REVIEW_REQUIRED` kontrast işaretçisi (`R-05`), küçük performans örneklemi (`R-06`).

## 35. Gelecek Çalışmalar

`vitest@5` major yükseltmesi, isteğe bağlı JWT revocation/refresh token listesi, kapsamlı manuel ekran okuyucu testi ve yüksek ölçekli yük testi.

## 36. Sonuç

ResearchHub, akademik veritabanı mühendisliğinin tüm çekirdek kavramlarını gerçek PostgreSQL 18.6, FastAPI ve React/TypeScript bütünleşmesiyle tekrar üretilebilir ve kanıta dayalı biçimde teslim eder.

## 37. Doğrulanmış Kaynakça

- PostgreSQL 18 Documentation — Row Security Policies, `CREATE PROCEDURE`, `EXPLAIN`, `pg_catalog` (https://www.postgresql.org/docs/18/)
- FastAPI Documentation (https://fastapi.tiangolo.com/)
- SQLAlchemy 2.0 & Alembic Documentation (https://docs.sqlalchemy.org/, https://alembic.sqlalchemy.org/)
- React 19, TypeScript & Playwright Documentation (https://react.dev/, https://playwright.dev/)
- Proje içi doğrulanmış belgeler: [ACADEMIC_AUDIT.md](../ACADEMIC_AUDIT.md), [SECURITY_ACCEPTANCE.md](../SECURITY_ACCEPTANCE.md), [PERFORMANCE_BENCHMARKS.md](../PERFORMANCE_BENCHMARKS.md), [RESEARCH_AUDIT.md](../RESEARCH_AUDIT.md)

## 38. Ekler

- Ek A: [Diyagramlar](diagrams/README.md) · Ek B: [Sunum](PRESENTATION.md) · Ek C: [Canlı Demo Senaryosu](DEMO_SCRIPT.md) · Ek D: [Kurulum Kılavuzu](INSTALLATION_GUIDE.md) · Ek E: [Kullanıcı Kılavuzu](USER_GUIDE.md) · Ek F: [Jüri Savunma Rehberi](DEFENSE_GUIDE.md) · Ek G: [Teslim Manifestosu](DELIVERY_MANIFEST.md)
