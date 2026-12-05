# RH-025 · Performans ve Bağımlılık Kabul Raporu

## 1. Tarihsel RH-011 Paketinin Korunması

RH-011/RH-022 tarihsel benchmark arşivi (`273` Git blob, `480` okuma senaryosu, paket SHA-256 `304773745bd1a35da9682d0e7854532ebd8b5a623c7226cda0a237368adac54c`) bayt düzeyinde korunmuştur ve yeniden yazılmamıştır. Aşağıdaki ölçümler ayrı RH-025 deneyleri olarak kaydedilmiştir.

## 2. Tarihsel İlk SQL Ölçümü (Bootstrap / Owner Bağlantısı)

- **Ortam:** İzole Docker PostgreSQL `18.6 (Debian 18.6-1.pgdg12+2)`, Alembic `0032_secure_administration`, tam sentetik `demo` veri kümesi (`seed=42`: `310` kullanıcı, `100` proje, `1000` görev, `40` fırsat, `500` gider, `300` kaynak, `180` mentor görüşmesi; toplam `public` indeks boyutu `1.155.072` bayt).
- **Metodoloji:** `backend/tools/rh025_perf_probe.py` — sorgu başına `2` ısınma + `7` `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` ölçümü. Bu koşu bootstrap/owner bağlantısıyla alınmış tarihsel referans ölçümdür ve korunmuştur: [performance-probe.json](performance-probe.json).

## 3. Tarihsel İkinci Ölçüm (İlk Kısıtlı `rh_app` Deneyi)

- İlk kısıtlı `rh_app` + eşzamanlılık `1`/`4` HTTP deneyi tarihsel kayıt olarak dokunulmadan korunmuştur: [runtime-performance.json](runtime-performance.json).

## 4. Tekrar Üretilebilir Kısıtlı `rh_app` SQL ve Kontrollü HTTP API Ölçümü (Güncel v2)

- **Koşucu:** `node frontend/scripts/rh025-runtime-perf.mjs <out-json> [--image <backend-image>] [--demo-seed-out <seed-log>]` (`backend/tools/rh025_runtime_perf.py`)
- **Doğrulayıcı:** `node frontend/scripts/runtime-performance-evidence.mjs <out-json> [--evidence-dir <dir>] [--commit <sha>]`
- **Kaynak commit:** `e8fa73727fca40d55e2b68d03b230b8a500c17a2`
- **Ortam:** Rastgele adlandırılmış izole Compose projesi (`rh025perf-*`), PostgreSQL `18.6 (Debian 18.6-1.pgdg12+2)`, Alembic `0032_secure_administration`, tam `demo` veri kümesi (`seed=42`), rastgele geçici parolalar ve base64url imzalama anahtarı (kanıt/log dosyalarına yazılmaz), tamamlandığında kendi kaynaklarını `down --volumes --remove-orphans` ile temizler.
- **P95 ve Medyan Notu:** Önceden tanımlanan eşikler (`100.0 ms` / `150.0 ms` SQL, `500.0 ms` HTTP) **medyan** değerine uygulanır; `n=7` (SQL) ve `n=8` (HTTP) küçük örneklemler için nearest-rank P95 ayrıca raporlanır ve medyan eşiğinden bağımsızdır.
- **Ham kanıt:** [runtime-performance-v2.json](runtime-performance-v2.json) (`all_thresholds_passed=true`)

### 4.1 Kısıtlı Çalışma Zamanı SQL (Canlı `session_user`, `current_user`, `current_setting('researchhub.actor_id', true)`)

| Sorgu | Kategori | `session_user` | Gözlenen `actor_id` | Satır | Medyan (ms) | P95 (ms) | Min–Maks (ms) | Shared Hit | Eşik (Medyan) | Sonuç |
| --- | --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| `P01_dashboard_projects` | `restricted_runtime_rh_app` | `rh_app` | `2` | 3 | 7.655 | 8.708 | 7.189–8.708 | 1672 | 100.0 | PASS |
| `P02_project_progress_view` | `restricted_runtime_rh_app` | `rh_app` | `2` | 3 | 71.855 | 87.451 | 62.880–87.451 | 13320 | 100.0 | PASS |
| `P03_budget_balance_view` | `restricted_runtime_rh_app` | `rh_app` | `2` | 1 | 27.675 | 33.903 | 23.473–33.903 | 4599 | 100.0 | PASS |
| `P04_opportunity_search` | `restricted_runtime_rh_app` (boş kapsam) | `rh_app` | `2` | 0 | 0.596 | 0.761 | 0.550–0.761 | 158 | 100.0 | PASS |
| `P04b_opportunity_search_coordinator` | `restricted_runtime_rh_app_nonempty` | `rh_app` | `286` | 3 | 0.650 | 0.708 | 0.632–0.708 | 288 | 100.0 | PASS |
| `P05_research_resources` | `restricted_runtime_rh_app` | `rh_app` | `2` | 12 | 28.765 | 30.793 | 26.676–30.793 | 4857 | 100.0 | PASS |
| `P06_mentor_workload` | `restricted_runtime_rh_app` (boş kapsam) | `rh_app` | `2` | 0 | 4.649 | 5.224 | 4.336–5.224 | 768 | 100.0 | PASS |
| `P06b_mentor_workload_advisor` | `restricted_runtime_rh_app_nonempty` | `rh_app` | `251` | 1 | 6.995 | 7.278 | 6.576–7.278 | 772 | 100.0 | PASS |
| `P07_observatory_catalog` | `owner_catalog` | `researchhub` | `null` | 21 | 0.073 | 0.103 | 0.064–0.103 | 22 | 150.0 | PASS |
| `P08_admin_accounts` | `owner_catalog` | `researchhub` | `null` | 50 | 0.019 | 0.020 | 0.017–0.020 | 2 | 100.0 | PASS |

### 4.2 Kontrollü Compose HTTP API Okuma Gecikmeleri (`authenticated_leader`, `actor_id=2`, `n=8`)

| Uç Nokta | Eşzamanlılık | Başarılı / Toplam | Medyan (ms) | P95 (ms) | Min–Maks (ms) | c=1 ≡ c=4 SHA-256 | Eşik (Medyan) | Sonuç |
| --- | ---: | --- | ---: | ---: | --- | --- | ---: | --- |
| `/api/v1/dashboard/summary` | 1 | 8 / 8 | 150.679 | 261.381 | 145.307–261.381 | Evet | 500.0 | PASS |
| `/api/v1/dashboard/summary` | 4 | 8 / 8 | 187.412 | 198.625 | 168.380–198.625 | Evet | 500.0 | PASS |
| `/api/v1/opportunities?limit=20` | 1 | 8 / 8 | 6.502 | 10.385 | 5.237–10.385 | Evet | 500.0 | PASS |
| `/api/v1/opportunities?limit=20` | 4 | 8 / 8 | 17.902 | 21.520 | 13.373–21.520 | Evet | 500.0 | PASS |
| `/api/v1/projects?limit=20` | 1 | 8 / 8 | 12.337 | 15.259 | 11.421–15.259 | Evet | 500.0 | PASS |
| `/api/v1/projects?limit=20` | 4 | 8 / 8 | 22.845 | 26.091 | 19.590–26.091 | Evet | 500.0 | PASS |
| `/api/v1/analytics/summary` | 1 | 8 / 8 | 123.126 | 127.805 | 115.963–127.805 | Evet | 500.0 | PASS |
| `/api/v1/analytics/summary` | 4 | 8 / 8 | 154.402 | 200.290 | 132.956–200.290 | Evet | 500.0 | PASS |
| `/api/v1/projects/2/resources` | 1 | 8 / 8 | 5.615 | 7.603 | 4.864–7.603 | Evet | 500.0 | PASS |
| `/api/v1/projects/2/resources` | 4 | 8 / 8 | 17.474 | 22.148 | 12.586–22.148 | Evet | 500.0 | PASS |

- **Kanonik SQL ↔ HTTP Tutarlılığı:** `http_actor_id = 2 === sql_actor_id = 2` (`/api/v1/auth/me`), `projects_sql_rows = 3 === projects_http_items = 3`, `project_resources_sql_rows = 3 === project_resources_http_items = 3` (`project_id = 2`). Tüm 5 uç noktada concurrency `1` ve `4` yanıt SHA-256 özetleri birebir eşittir.

## 5. Frontend Üretim Derleme Boyutları (`vite build`)

- Ana giriş JS (`index-*.js`): `377.71 kB` (`gzip: 115.90 kB`)
- Grafik paketi (`BarChart-*.js`): `373.55 kB` (`gzip: 110.40 kB`, tembel yüklenen rota parçası)
- Proje çalışma alanı (`ProjectCenter-*.js`): `34.65 kB` (`gzip: 10.12 kB`)
- Ana stil dosyası (`index-*.css`): `26.17 kB` (`gzip: 6.79 kB`)
- Lighthouse / Core Web Vitals ölçümü bu aşamada çalıştırılmamıştır ve tahmin edilmemektedir.

## 6. Bağımlılık Denetimi

- **Frontend üretim çalışma zamanı (`npm audit --omit=dev`):** `0` güvenlik açığı.
- **Frontend tam denetim (`npm audit --json`):** dev-only `vitest@3.2.7` / `tinypool` / `@vitest/mocker` zincirinde `3` bulgu (`1` orta, `2` kritik): `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`, `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`. Düzeltme kırıcı `vitest@5.1.2` yükseltmesi gerektirir; son kullanıcı üretim paketine dahil değildir ancak risksiz ilan edilmez.
- **Backend Python bağımlılıkları:** `backend/requirements.txt` karma doğrulamalıdır (`--require-hashes --only-binary=:all:`); izole konteyner imajında `pip-audit` ve `safety` bulunmadığından otomatik Python CVE taraması RH-026'ya aktarılmıştır.
