# RH-025 · Güvenlik Tehdit Modeli ve Kabul Sözleşmesi

Bu belge, ResearchHub mimarisi (PostgreSQL 18.6, Alembic `0032_secure_administration`, FastAPI, React/TypeScript) üzerinde yürütülen RH-025 güvenlik, yetkilendirme, girdi hijyeni, bağlantı havuzu ve audit kabul testlerinin tehdit modelini ve kanıt eşleştirmesini tanımlar.

## 1. PostgreSQL Güvenlik Envanteri (`0032_secure_administration`)

- `20` ana tablo, `20` FORCE RLS tablo, `98` RLS politikası, `14` saklı yordam, `9` rapor görünümü, `9` kanonik işlev, `10` yönetilen rol, `1` korumalı rıza geçmişi tablosu.
- `2` kısıtlı çalışma zamanı LOGIN rolü (`rh_app`, `rh_credential_reader`): her ikisinde `rolsuper=false`, `rolbypassrls=false`, `rolcreaterole=false`, `rolcreatedb=false`.
- Yönetilen şemalardaki tüm `SECURITY DEFINER` rutinlerinde sabit `search_path` (`proconfig`) tanımlıdır ve `PUBLIC EXECUTE` yetkisi kaldırılmıştır (`test_rh025_catalog_security_definer_and_restricted_logins`).
- `rh_app` doğrudan `SET ROLE rh_owner`, `SELECT password_hash FROM public.users` ve `DELETE FROM public.audit_logs` işlemlerini yapamaz; `rh_credential_reader` doğrudan `public.projects` ve `public.users` okuyamaz.

## 2. Tehdit Modeli ve Kabul Matrisi

| Alan | Risk | Etkilenen Yüzey | Mevcut Koruma | Pozitif / Negatif Kanıt | Kalan Risk / Karar |
| --- | --- | --- | --- | --- | --- |
| Kimlik doğrulama & JWT | Yüksek | `/api/v1/auth/*` | HS256 imza, `iss`/`aud`/`exp`/`token_use`, Argon2id | `test_rh025_jwt_and_authentication_negative_matrix` (eksik, bozuk, süresi dolmuş, yanlış imza, değişmiş `sub`, `alg=none`, pasif hesap → kesin `401`) | Durumsuz (stateless) token politikası: parola değişikliği/yeniden etkinleştirme eski süresi dolmamış token'ı iptal etmez (RH-023 sözleşmesi). Kabul edildi. |
| RBAC & Nesne Erişimi | Yüksek | `58` ürün / `63` OpenAPI işlemi | FastAPI rol denetimi + PostgreSQL FORCE RLS (`98` politika) | `test_rh025_rbac_and_object_level_negative_matrix` (`outsider`, `advisor`, `coordinator`, `evaluator`, `auditor` → admin/gözlemevi `403`, kapsam dışı proje `404`, kaynak yazımı `403`, `audit_delta=0`) | Yeni uç noktalarda RLS ve OpenAPI kontrat testi zorunluluğu sürer. Kabul edildi. |
| SQL Injection & XSS | Yüksek | `POST /projects`, metin alanları | Parametrik SQLAlchemy/Psycopg + React otomatik kaçış + JSON content-type | `test_rh025_input_safety_mass_assignment_and_error_hygiene` + `security-acceptance.spec.ts` (`RH025_CACHE_ISOLATION xss_executed=0`) | İleride `dangerouslySetInnerHTML` veya serbest SQL yasaktır. Kabul edildi. |
| Mass Assignment & Girdi Sınırları | Orta | Tüm `POST`/`PATCH` ve sayfalama sorguları | Pydantic `extra='forbid'` + sınır doğrulamaları | `actor_id`/`owner_id` enjeksiyonu `422`, geçersiz `limit`/`offset`/ID `422`, yanıtlarda traceback/DSN yok | Kabul edildi. |
| Bağlantı Havuzu & Transaction | Yüksek | `rh_app` havuzu, `bind_actor` | `SET LOCAL` / `set_config(..., true)` işlem-yerel aktör bağlamı | `test_rh025_connection_pool_pid_reuse_and_append_only_audit` (aynı `pg_backend_pid()` üzerinde commit/rollback/hata sonrası sıfırlanma + eşzamanlı 4 thread yalıtımı) | Kabul edildi. |
| Audit Bütünlüğü | Yüksek | `public.audit_logs` | Append-only tetikleyici + kısıtlı `rh_app` ACL | Yetkisiz `DELETE` reddi, başarısız mutasyonlarda `audit_delta=0`, başarılı yazımlarda kesin `1` olay | Veritabanı bootstrap yöneticisi ayrı güven sınırındadır. Kabul edildi. |
| Oturum & Önbellek Yalıtımı | Orta | React Query + bellek içi JWT | Sayfa yenilemede temizlenen bellek içi token, çıkışta cache temizliği | `security-acceptance.spec.ts` (`RH025_CACHE_ISOLATION leaked_project_ui=0 direct_read=404`) | Kabul edildi. |
| Bağımlılık Güvenliği | Orta | `frontend/package-lock.json` | Kilitli bağımlılıklar, `npm ci` | `npm audit --omit=dev`: `0` üretim açığı; tam `npm audit`: dev-only `vitest`/`tinypool` zincirinde `3` bulgu (`1` orta, `2` kritik; çalışma zamanı paketine girmez) | Dev-only bulgular major `vitest@5` yükseltmesi gerektirdiği için toplu yükseltme yapılmadı; RH-026'da izlenir. |

Bu denetim üretim güvenlik sertifikası veya sıfır güvenlik açığı garantisi değildir; yalnızca izole sentetik test ortamında doğrulanan kapsamı belgeler.
