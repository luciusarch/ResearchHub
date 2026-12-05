# RH-025 · Güvenlik Tehdit Modeli ve Kabul Sözleşmesi

Bu belge, ResearchHub mimarisi (PostgreSQL 18.6, Alembic `0032_secure_administration`, FastAPI, React/TypeScript) üzerinde yürütülen RH-025 güvenlik, yetkilendirme, girdi hijyeni, bağlantı havuzu ve audit kabul testlerinin tehdit modelini ve kanıt eşleştirmesini tanımlar.

## 1. PostgreSQL Güvenlik Envanteri (`0032_secure_administration`)

- `20` ana tablo, `20` FORCE RLS tablo, `98` RLS politikası, `14` saklı yordam, `9` rapor görünümü, `9` kanonik işlev, `10` yönetilen rol, `1` korumalı rıza geçmişi tablosu.
- `2` kısıtlı çalışma zamanı LOGIN rolü (`rh_app`, `rh_credential_reader`): her ikisinde `rolsuper=false`, `rolbypassrls=false`, `rolcreaterole=false`, `rolcreatedb=false`.
- Yönetilen şemalardaki tüm `SECURITY DEFINER` rutinlerinde `search_path=pg_catalog...` sabitliği (`proconfig`), yönetilen sahip rolü ve `PUBLIC EXECUTE` yetkisinin kaldırıldığı `test_rh025_catalog_security_definer_and_restricted_logins` ile doğrulanır.
- Kısıtlı bağlantılar üzerinde yetkisiz erişimler kesin `SQLSTATE 42501` (`insufficient_privilege`) ile reddedilir:
  - `rh_app`: `SET ROLE rh_owner`, `SELECT password_hash FROM public.users LIMIT 1`, `UPDATE public.audit_logs`, `DELETE FROM public.audit_logs`.
  - `rh_credential_reader`: `SELECT id FROM public.projects LIMIT 1`, `SELECT id FROM public.users LIMIT 1`.

## 2. Tehdit Modeli ve Kabul Matrisi

| Alan | Risk | Etkilenen Yüzey | Mevcut Koruma | Pozitif / Negatif Kanıt | Kalan Risk / Karar |
| --- | --- | --- | --- | --- | --- |
| Kimlik doğrulama & JWT | Yüksek | `/api/v1/auth/*` | HS256 imza, `iss`/`aud`/`exp`/`token_use`, Argon2id | `test_rh025_jwt_and_authentication_negative_matrix` (eksik, bozuk, süresi dolmuş, yanlış imza, değişmiş `sub`, `alg=none`, pasif hesap → kesin `401`) | Durumsuz (stateless) token politikası: parola değişikliği/yeniden etkinleştirme eski süresi dolmamış token'ı iptal etmez (RH-023 sözleşmesi). Kabul edildi. |
| RBAC & Nesne Erişimi | Yüksek | `58` ürün / `63` OpenAPI işlemi | FastAPI rol denetimi + PostgreSQL FORCE RLS (`98` politika) | `test_rh025_rbac_and_object_level_negative_matrix` (`outsider`, `advisor`, `coordinator`, `evaluator`, `auditor` → admin/gözlemevi `403`, kapsam dışı proje `404`, kaynak yazımı `403`, `audit_delta=0`) | Yeni uç noktalarda RLS ve OpenAPI kontrat testi zorunluluğu sürer. Kabul edildi. |
| SQL Injection & XSS | Yüksek | `POST /projects`, metin alanları | Parametrik SQLAlchemy/Psycopg + React otomatik kaçış + JSON content-type | `test_rh025_input_safety_mass_assignment_and_error_hygiene` + `security-acceptance.spec.ts` (`RH025_CACHE_ISOLATION detail_loaded=true xss_executed=0`) | İleride `dangerouslySetInnerHTML` veya serbest SQL yasaktır. Kabul edildi. |
| Mass Assignment & Girdi Sınırları | Orta | Tüm `POST`/`PATCH` ve sayfalama sorguları | Pydantic `extra='forbid'` + sınır doğrulamaları | `actor_id`/`owner_id` enjeksiyonu `422`, geçersiz `limit`/`offset`/ID `422`, yanıtlarda traceback/DSN yok | Kabul edildi. |
| Bağlantı Havuzu & Transaction | Yüksek | `rh_app` havuzu, `bind_actor` | `SET LOCAL` / `set_config(..., true)` işlem-yerel aktör bağlamı | `test_rh025_connection_pool_pid_reuse_and_append_only_audit` (aynı `pg_backend_pid()` üzerinde commit/rollback/hata sonrası sıfırlanma, rollback sonrası `audit_logs` ve iş satırı değişmezliği, eşzamanlı 4 thread yalıtımı) | Kabul edildi. |
| Audit Bütünlüğü | Yüksek | `public.audit_logs` | Append-only tetikleyici + kısıtlı `rh_app` ACL | `UPDATE`/`DELETE` → `SQLSTATE 42501`, başarısız mutasyonlarda `audit_delta=0`, eşzamanlı DOI ve UI kayıp-yanıt mutasyonlarında kesin `1` `research_resource_created` olayı | Veritabanı bootstrap yöneticisi ayrı güven sınırındadır. Kabul edildi. |
| Oturum & Önbellek Yalıtımı | Orta | React Query + bellek içi JWT | Sayfa yenilemede temizlenen bellek içi token, çıkışta cache temizliği | `security-acceptance.spec.ts` (`RH025_CACHE_ISOLATION detail_loaded=true leaked_project_ui=0 direct_read=404 user_b_own_loaded=true`) | Kabul edildi. |
| Bağımlılık Güvenliği | Orta | `frontend/package-lock.json`, `backend/requirements.txt` | Kilitli bağımlılıklar, `npm ci`, `pip --require-hashes --only-binary=:all:` | `npm audit --omit=dev`: `0` üretim açığı; tam `npm audit`: dev-only `vitest`/`tinypool` zincirinde `3` bulgu (bkz. Bölüm 4); Python imajında `pip-audit`/`safety` kurulu değil | Dev-only kritik bulgular risksiz ilan edilmez; yalnızca geliştirici/CI test yürütücüsü yüzeyindedir ve kırıcı `vitest@5.1.2` yükseltmesi gerektirir. RH-026'da izlenir. |

## 3. Uç Nokta Güvenlik Kapsam Matrisi (`58` Ürün / `63` OpenAPI İşlemi)

Aşağıdaki tablo tüm OpenAPI işlemlerini alanlara göre gruplar ve doğrudan doğrulanmış HTTP method/path + test kimliklerini eşleştirir. Modül düzeyinde gruplama tek başına 58 ürün işleminin tamamında bireysel negatif güvenlik testi koşulduğu iddiası taşımaz; doğrudan negatif matriste sınanan uç noktalar ve kapsam dışındaki kalan uç noktalar açıkça ayırt edilmiştir.

| Alan | İşlem | Doğrudan Sınanan Örnek HTTP Method / Path | Yetkili Roller | Pozitif / Negatif Test Kimlikleri |
| --- | ---: | --- | --- | --- |
| Sistem sağlığı (`health`, `ready`) | 5 | `GET /health`, `GET /health/ready` | Sağlık uç noktası (kimliksiz) | `tests/core_api/test_health.py` |
| Kimlik doğrulama | 4 | `POST /api/v1/auth/login`, `GET /api/v1/auth/me` | Kimliği doğrulanmış / giriş | `test_authentication.py`, `test_rh025_jwt_and_authentication_negative_matrix` (eksik/bozuk/süresi dolmuş/imza/pasif → `401`) |
| Projeler, üyeler, kilometre taşları, görevler | 14 | `GET/POST /api/v1/projects`, `GET /api/v1/projects/{id}`, `PATCH /api/v1/tasks/{id}/status` | Proje lideri, üye, danışman | `test_projects.py`, `test_workspace.py`, `test_rh025_rbac_and_object_level_negative_matrix` (kapsam dışı proje → `404`), `test_rh025_input_safety_mass_assignment_and_error_hygiene` (`actor_id` → `422`), `security-acceptance.spec.ts` |
| Fırsatlar, başvurular, değerlendirmeler | 9 | `GET /api/v1/opportunities`, `POST /api/v1/projects/{id}/applications` | Koordinatör, proje lideri, değerlendirici | `test_opportunities.py`, `test_applications.py`, `test_rh025_input_safety_mass_assignment_and_error_hygiene` (`limit=9999` → `422`), `core-e2e.spec.ts` |
| Bütçeler & giderler | 6 | `GET /api/v1/projects/{id}/budget`, `POST /api/v1/expenses/{id}/approve` | Koordinatör, proje lideri, danışman | `test_budgets.py`, `budgets.spec.ts` (üye → `404`), `security-acceptance.spec.ts` (`RH025_FINANCE_UI`) |
| Ekip kurucu & öneri rızası | 5 | `POST /api/v1/team-builder/consent`, `POST /api/v1/team-builder/withdrawal`, `GET /api/v1/projects/{id}/recommendations` | Proje lideri, rıza veren öğrenci | `test_recommendations.py`, `team-builder.spec.ts`, `security-acceptance.spec.ts` (`withdraw_excluded=true`) |
| Kaynak kütüphanesi | 3 | `GET/POST /api/v1/projects/{id}/resources`, `PATCH /api/v1/projects/{id}/resources/{rid}` | Proje üyesi, lider, danışman | `test_library.py`, `test_rh025_rbac_and_object_level_negative_matrix` (yetkisiz yazım → `403`, `audit_delta=0`), `security-acceptance.spec.ts` (`doi_race=201,409`, `doi_audit=1`, `lost_ui_reconciled=true`) |
| Mentorluk görüşmeleri | 4 | `GET/POST /api/v1/projects/{id}/mentor-sessions` | Danışman, proje lideri | `test_mentor_sessions.py`, `library-mentor.spec.ts` |
| Raporlar, analitik, pano | 5 | `GET /api/v1/dashboard/summary`, `GET /api/v1/analytics/summary`, `GET /api/v1/analytics/projects` | Kimliği doğrulanmış proje/rol kapsamı | `test_reports.py`, `test_analytics.py`, `analytics.spec.ts`, `rh025_runtime_perf.py` |
| Gözlemevi | 3 | `GET /api/v1/observatory/catalog`, `GET /api/v1/observatory/benchmarks` | `admin`, `auditor` | `test_observatory.py`, `observatory.spec.ts`, `test_rh025_rbac_and_object_level_negative_matrix` (5 rol negatif matris → `403`) |
| Yönetim Merkezi | 5 | `GET /api/v1/admin/accounts`, `POST /api/v1/admin/accounts/{id}/roles`, `PATCH /api/v1/admin/accounts/{id}/status` | `admin` (okuma/yazma), `auditor` (salt okunur) | `test_administration.py`, `administration.spec.ts`, `test_rh025_rbac_and_object_level_negative_matrix` (5 rol negatif matris → `403`, `audit_delta=0`) |

## 4. Bağımlılık Denetimi ve GHSA Kayıtları

- **Frontend üretim çalışma zamanı (`npm audit --omit=dev`):** `0` güvenlik açığı.
- **Frontend tam denetim (`npm audit --json`):** `3` geliştirme bağımlılığı bulgusu (`1` orta, `2` kritik; kurulu sürüm `vitest@3.2.7`; düzeltme kırıcı `vitest@5.1.2` major sürüm yükseltmesi gerektirir):

| Paket | Etkilenen Aralık | Önem | Advisory / GHSA | Kapsam ve Değerlendirme |
| --- | --- | --- | --- | --- |
| `tinypool` | `<=2.1.1` | Kritik | `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr` | Yalnız `devDependencies` (`vitest` worker havuzu); son kullanıcı tarayıcı paketine girmez. Risksiz ilan edilmez; yalnızca güvenilir CI/geliştirici test ortamında çalıştırılır, major yükseltme RH-026'da planlanır. |
| `vitest` | `0.0.95 - 4.1.10` | Kritik | `GHSA-82fw-gwwq-j7x9` | Yalnız `devDependencies` (test runner mock yönlendirmesi); üretim derlemesine dahil değildir. |
| `@vitest/mocker` | `<=4.1.11` | Orta | `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8` | Yalnız `devDependencies`; üretim derlemesine dahil değildir. |

- **Backend Python bağımlılıkları:** `backend/requirements.txt` sabit sürümlüdür ve konteyner derlemesinde `pip install --require-hashes --only-binary=:all:` ile kurulur. İzole backend imajında `pip-audit` ve `safety` kurulu değildir (`pip_audit=False`, `safety=False`); otomatik Python CVE taraması bu aşamada çalıştırılamamış olup RH-026'ya açık madde olarak aktarılmıştır.

Bu denetim üretim güvenlik sertifikası veya sıfır güvenlik açığı garantisi değildir; yalnızca izole sentetik test ortamında doğrulanan kapsamı belgeler.
