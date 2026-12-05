# RH-025 · Performans ve Bağımlılık Kabul Raporu

## 1. Tarihsel RH-011 Paketinin Korunması

RH-011/RH-022 tarihsel benchmark arşivi (`273` Git blob, `480` okuma senaryosu, paket SHA-256 `304773745bd1a35da9682d0e7854532ebd8b5a623c7226cda0a237368adac54c`) bayt düzeyinde korunmuştur ve yeniden yazılmamıştır. Aşağıdaki ölçümler ayrı bir RH-025 deneyi olarak kaydedilmiştir.

## 2. Gerçek PostgreSQL 18.6 Sorgu Ölçümleri

- **Ortam:** İzole Docker PostgreSQL `18.6 (Debian 18.6-1.pgdg12+2)`, Alembic `0032_secure_administration`, tam sentetik `demo` veri kümesi (`seed=42`: `310` kullanıcı, `100` proje, `1000` görev, `40` fırsat, `500` gider, `300` kaynak, `180` mentor görüşmesi; toplam `public` indeks boyutu `1.155.072` bayt).
- **Metodoloji:** `backend/tools/rh025_perf_probe.py` — sorgu başına `2` ısınma + `7` `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` ölçümü; P95 değeri `n=7` üzerinde nearest-rank ile hesaplanmıştır (küçük örneklem sınırlılığı açıktır). Tüm eşikler ölçüm öncesinde tanımlanmıştır.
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

Tüm 8 kritik sorguda satır eşdeğerliği sağlandı ve önceden tanımlanan medyan eşikleri geçti (`all_thresholds_passed=true`).

## 3. Frontend Üretim Derleme Boyutları (`vite build`)

- Ana giriş JS (`index-*.js`): `377.71 kB` (`gzip: 115.90 kB`)
- Grafik paketi (`BarChart-*.js`): `373.55 kB` (`gzip: 110.40 kB`, tembel yüklenen rota parçası)
- Proje çalışma alanı (`ProjectCenter-*.js`): `34.65 kB` (`gzip: 10.12 kB`)
- Ana stil dosyası (`index-*.css`): `26.17 kB` (`gzip: 6.79 kB`)
- Lighthouse / Core Web Vitals ölçümü bu aşamada çalıştırılmamıştır ve tahmin edilmemektedir.

## 4. Bağımlılık Denetimi (`npm audit`)

- Üretim çalışma zamanı (`npm audit --omit=dev`): **0 güvenlik açığı**.
- Tüm bağımlılıklar (`npm audit`): dev-only `vitest` / `tinypool` zincirinde **3 bulgu** (`1` orta, `2` kritik; kırıcı `vitest@5.1.2` yükseltmesi gerektirir, son kullanıcı üretim paketine dahil değildir). Toplu sürüm güncellemesi yapılmamıştır.
