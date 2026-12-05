# RH-025 · Performans ve Bağımlılık Kabul Raporu

## 1. Tarihsel RH-011 Paketinin Korunması

RH-011/RH-022 tarihsel benchmark arşivi (`273` Git blob, `480` okuma senaryosu, paket SHA-256 `304773745bd1a35da9682d0e7854532ebd8b5a623c7226cda0a237368adac54c`) bayt düzeyinde korunmuştur ve yeniden yazılmamıştır. Aşağıdaki ölçümler ayrı RH-025 deneyleri olarak kaydedilmiştir.

## 2. Tarihsel İlk SQL Ölçümü (Bootstrap / Owner Bağlantısı)

- **Ortam:** İzole Docker PostgreSQL `18.6 (Debian 18.6-1.pgdg12+2)`, Alembic `0032_secure_administration`, tam sentetik `demo` veri kümesi (`seed=42`: `310` kullanıcı, `100` proje, `1000` görev, `40` fırsat, `500` gider, `300` kaynak, `180` mentor görüşmesi; toplam `public` indeks boyutu `1.155.072` bayt).
- **Metodoloji:** `backend/tools/rh025_perf_probe.py` — sorgu başına `2` ısınma + `7` `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` ölçümü; P95 değeri `n=7` üzerinde nearest-rank ile hesaplanmıştır. Bu koşu bootstrap/owner bağlantısıyla alınmış ilk referans ölçümdür ve tarihsel kayıt olarak korunmuştur.
- **Ham kanıt:** [performance-probe.json](performance-probe.json)

| Sorgu | Satır | Medyan (ms) | P95 (ms) | Min–Maks (ms) | Shared Hit | Eşik (ms) | Sonuç |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| `P01_dashboard_projects` | 20 | 0.014 | 0.017 | 0.011–0.017 | 11 | 100.0 | PASS |
| `P02_project_progress_view` | 50 | 50.483 | 54.485 | 46.532–54.485 | 2354 | 100.0 | PASS |
| `P03_budget_balance_view` | 50 | 18.927 | 19.347 | 18.098–19.347 | 1598 | 100.0 | PASS |
| `P04_opportunity_search` | 20 | 0.019 | 0.019 | 0.017–0.019 | 2 | 100.0 | PASS |
| `P05_research_resources` | 50 | 0.017 | 0.053 | 0.017–0.053 | 3 | 100.0 | PASS |
| `P06_mentor_workload` | 34 | 3.936 | 4.361 | 3.794–4.361 | 242 | 100.0 | PASS |
| `P07_observatory_catalog` | 21 | 0.065 | 0.319 | 0.064–0.319 | 22 | 150.0 | PASS |
| `P08_admin_accounts` | 50 | 0.018 | 0.019 | 0.016–0.019 | 2 | 100.0 | PASS |

## 3. Kısıtlı `rh_app` Rolüyle SQL ve Kontrollü HTTP API Ölçümleri

- **Ortam:** İzole Docker Compose (`compose.yaml` + `compose.runtime.yaml`), PostgreSQL `18.6 (Debian 18.6-1.pgdg12+2)`, Alembic `0032_secure_administration`, tam `demo` veri kümesi (`seed=42`). Ürün sorguları gerçek kısıtlı `rh_app` LOGIN + `SET LOCAL researchhub.actor_id = '2'` (aktif proje lideri, `project_id=2`) altında; katalog sorguları ayrı `owner_catalog` kategorisinde çalıştırılmıştır.
- **Metodoloji:** `backend/tools/rh025_runtime_perf.py` — SQL için `2` ısınma + `7` ölçüm (ham örnekler, SHA-256 normalize satır özeti, nearest-rank P95 on `n=7`, güvenli `EXPLAIN ANALYZE BUFFERS` düğüm listesi); HTTP için `5` kritik okuma uç noktasında eşzamanlılık `1` ve `4` (`8` istek/koşu, medyan eşik `500.0 ms`, SHA-256 yanıt tutarlılığı).
- **Ham kanıt:** [runtime-performance.json](runtime-performance.json) (`all_thresholds_passed=true`)

### 3.1 Kısıtlı Çalışma Zamanı SQL (`session_user = rh_app`, `actor_id = 2`)

| Sorgu | Kategori | Satır | Medyan (ms) | P95 (ms) | Min–Maks (ms) | Shared Hit | SHA-256 Tutarlı | Eşik (ms) | Sonuç |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- | ---: | --- |
| `P01_dashboard_projects` | `restricted_runtime_rh_app` | 3 | 8.001 | 8.278 | 7.668–8.278 | 1672 | Evet | 100.0 | PASS |
| `P02_project_progress_view` | `restricted_runtime_rh_app` | 3 | 70.906 | 153.478 | 63.464–153.478 | 13320 | Evet | 100.0 | PASS |
| `P03_budget_balance_view` | `restricted_runtime_rh_app` | 1 | 25.137 | 28.381 | 23.261–28.381 | 4599 | Evet | 100.0 | PASS |
| `P04_opportunity_search` | `restricted_runtime_rh_app` | 0 | 0.595 | 1.221 | 0.479–1.221 | 158 | Evet | 100.0 | PASS |
| `P05_research_resources` | `restricted_runtime_rh_app` | 12 | 23.574 | 26.795 | 22.706–26.795 | 4857 | Evet | 100.0 | PASS |
| `P06_mentor_workload` | `restricted_runtime_rh_app` | 0 | 6.489 | 6.872 | 6.285–6.872 | 768 | Evet | 100.0 | PASS |
| `P07_observatory_catalog` | `owner_catalog` (`researchhub`) | 21 | 0.066 | 0.107 | 0.063–0.107 | 22 | Evet | 150.0 | PASS |
| `P08_admin_accounts` | `owner_catalog` (`researchhub`) | 50 | 0.017 | 0.025 | 0.016–0.025 | 2 | Evet | 100.0 | PASS |

Notlar:
- RLS etkisi doğrudan gözlenmiştir: `P01_dashboard_projects` 100 proje yerine yalnız aktör `2`'nin yetkili olduğu `3` projeyi döndürmüş (`8.001 ms`), `P06_mentor_workload` öğrenci lider için diğer danışmanların iş yükünü gizleyerek `0` satır döndürmüştür (`6.489 ms`).
- `P04_opportunity_search` sorgusu `status = 'open'` koşuluyla demo veri kümesinde `0` satır döndürmüştür (fırsat API okumaları aşağıda HTTP ölçümünde ayrıca doğrulanmıştır).
- `P02_project_progress_view` medyanı `70.906 ms` ile `100.0 ms` eşiğinin altındadır; ancak 7 ölçümlük küçük örneklemde son iki örnekte gözlenen `137.829 ms` ve `153.478 ms` kuyruk gecikmeleri (P95 `153.478 ms`) dürüst biçimde kaydedilmiştir.

### 3.2 Kontrollü Compose HTTP API Okuma Gecikmeleri (`authenticated_leader`, `n=8`)

| Uç Nokta | Eşzamanlılık | Başarılı / Toplam | Medyan (ms) | P95 (ms) | Min–Maks (ms) | SHA-256 Tutarlı | Eşik (ms) | Sonuç |
| --- | ---: | --- | ---: | ---: | --- | --- | ---: | --- |
| `/api/v1/dashboard/summary` | 1 | 8 / 8 | 152.792 | 246.136 | 144.858–246.136 | Evet | 500.0 | PASS |
| `/api/v1/dashboard/summary` | 4 | 8 / 8 | 207.625 | 235.346 | 184.457–235.346 | Evet | 500.0 | PASS |
| `/api/v1/opportunities?limit=20` | 1 | 8 / 8 | 5.641 | 9.916 | 4.623–9.916 | Evet | 500.0 | PASS |
| `/api/v1/opportunities?limit=20` | 4 | 8 / 8 | 18.847 | 25.047 | 15.958–25.047 | Evet | 500.0 | PASS |
| `/api/v1/projects?limit=20` | 1 | 8 / 8 | 13.648 | 16.678 | 12.382–16.678 | Evet | 500.0 | PASS |
| `/api/v1/projects?limit=20` | 4 | 8 / 8 | 27.408 | 32.227 | 21.770–32.227 | Evet | 500.0 | PASS |
| `/api/v1/analytics/summary` | 1 | 8 / 8 | 119.831 | 126.747 | 116.755–126.747 | Evet | 500.0 | PASS |
| `/api/v1/analytics/summary` | 4 | 8 / 8 | 144.623 | 176.237 | 135.817–176.237 | Evet | 500.0 | PASS |
| `/api/v1/projects/2/resources` | 1 | 8 / 8 | 5.702 | 7.420 | 3.684–7.420 | Evet | 500.0 | PASS |
| `/api/v1/projects/2/resources` | 4 | 8 / 8 | 20.252 | 24.828 | 16.884–24.828 | Evet | 500.0 | PASS |

## 4. Frontend Üretim Derleme Boyutları (`vite build`)

- Ana giriş JS (`index-*.js`): `377.71 kB` (`gzip: 115.90 kB`)
- Grafik paketi (`BarChart-*.js`): `373.55 kB` (`gzip: 110.40 kB`, tembel yüklenen rota parçası)
- Proje çalışma alanı (`ProjectCenter-*.js`): `34.65 kB` (`gzip: 10.12 kB`)
- Ana stil dosyası (`index-*.css`): `26.17 kB` (`gzip: 6.79 kB`)
- Lighthouse / Core Web Vitals ölçümü bu aşamada çalıştırılmamıştır ve tahmin edilmemektedir.

## 5. Bağımlılık Denetimi

- **Frontend üretim çalışma zamanı (`npm audit --omit=dev`):** `0` güvenlik açığı.
- **Frontend tam denetim (`npm audit --json`):** dev-only `vitest@3.2.7` / `tinypool` / `@vitest/mocker` zincirinde `3` bulgu (`1` orta, `2` kritik): `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`, `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`. Düzeltme kırıcı `vitest@5.1.2` yükseltmesi gerektirir; son kullanıcı üretim paketine dahil değildir ancak risksiz ilan edilmez.
- **Backend Python bağımlılıkları:** `backend/requirements.txt` karma doğrulamalıdır (`--require-hashes --only-binary=:all:`); izole konteyner imajında `pip-audit` ve `safety` bulunmadığından otomatik Python CVE taraması RH-026'ya aktarılmıştır.
