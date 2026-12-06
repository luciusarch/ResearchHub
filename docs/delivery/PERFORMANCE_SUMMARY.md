# ResearchHub — Performans Deneyleri Özeti (RH-011 ve RH-025)

Bu belge, tarihsel indeks kıyaslama deneyini (**RH-011**) ve tekrar üretilebilir kısıtlı çalışma zamanı deneyini (**RH-025**) birbirine karıştırmadan ayrı raporlar. Üretim yük veya ölçek garantisi verilmez.

## 1. Tarihsel İndeks Kıyaslama Deneyi (RH-011)

- **Arşiv bütünlüğü:** `273` Git blob · **`480` toplam tarihsel okuma senaryosu** (`3` ölçek × `2` dağılım, bulut Linux ve Windows ortamları dahil) · Paket SHA-256: `304773745bd1a35da9682d0e7854532ebd8b5a623c7226cda0a237368adac54c` (`observatory-integrity.mjs` ile doğrulanmış).
- **Katalog:** `29` zorunlu + `4` isteğe bağlı indeks (`0021_performance_indexes`) = `33` indeks.
- **Eşdeğerlik ve Dürüst Yorum:** Birleştirilmiş (`optimized`, `84` satır) ve tekil aday (`72` satır) kıyaslamaları ile tüm `240/240` paketli senaryoda sonuç eşdeğerliği **`equivalent=true`** (`%100`) doğrulanmıştır. İndekslerin **her sorguyu hızlandırmadığı** gözlemlenmiştir: birleştirilmiş 84 senaryoda **`58` daha hızlı (`FASTER`)**, **`12` nötr (`NEUTRAL`)**, **`14` daha yavaş (`SLOWER`)** sonuç elde edilmiştir (tekil 72 aday senaryosunda `43` `FASTER`, `14` `NEUTRAL`, `15` `SLOWER`).
- **Tam 84+72 Satırlık Öncesi/Sonrası Tablo:** [RH011_PERFORMANCE_TABLE.md](RH011_PERFORMANCE_TABLE.md) (üretici: [build_rh011_table.py](../tools/build_rh011_table.py), ham kaynak: `docs/evidence/RH-022/observatory-summary.json` ve `plans-*-baseline.json.gz`).
- **Diğer kayıtlı kaynaklar:** [PERFORMANCE_BENCHMARKS.md](../PERFORMANCE_BENCHMARKS.md), [RH-011 Windows karşılaştırması](../evidence/RH-011/windows-comparison.md).

### 1.1 RH-011 Seçilmiş Öncesi/Sonrası Temsili Örnekler (Hızlanan, Nötr ve Yavaşlayan Dahil)

| Ortam | Ölçek | Dağılım | Sorgu | İndekssiz Medyan (ms) | İndeksli Medyan (ms) | Süre Değişimi (%) | Sonuç | EXPLAIN Plan Farkı | Eşdeğer |
| --- | --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| `cloud` | `large` | `balanced` | `Q02` | 35.932 | 1.981 | +94.49% | `FASTER` | `Seq Scan -> Index Scan` | `true` |
| `cloud` | `large` | `skewed` | `Q03` | 15.106 | 1.388 | +90.81% | `FASTER` | `Seq Scan -> Index Scan` | `true` |
| `windows` | `large` | `skewed` | `Q01` | 15.656 | 2.660 | +83.01% | `FASTER` | `Seq Scan -> Index Scan` | `true` |
| `cloud` | `small` | `balanced` | `Q07` (`application`) | 0.177 | 0.183 | -3.39% | `SLOWER` | `Nested Loop / Sort` (küçük tabloda ek maliyet) | `true` |
| `windows` | `small` | `balanced` | `Q07` (`application`) | 0.117 | 0.120 | -2.56% | `SLOWER` | Küçük veri kümesinde indeks bakışı ek maliyeti | `true` |
| `cloud` | `medium` | `balanced` | `Q05` (`optimized`) | 0.049 | 0.049 | +0.00% | `NEUTRAL` | Plan değişmedi | `true` |

> Tüm `84` birleştirilmiş (`optimized`) ve `72` tekil aday satırının eksiksiz dökümü için [RH011_PERFORMANCE_TABLE.md](RH011_PERFORMANCE_TABLE.md) dosyasına bakın.

## 2. Kısıtlı Çalışma Zamanı SQL ve HTTP Deneyi (RH-025 v2)

- **Koşucu & Doğrulayıcı:** `node frontend/scripts/rh025-runtime-perf.mjs` · `node frontend/scripts/runtime-performance-evidence.mjs`
- **Kaynak kanıt:** [runtime-performance-v2.json](../evidence/RH-025/runtime-performance-v2.json) (`e8fa73727fca40d55e2b68d03b230b8a500c17a2`, PostgreSQL `18.6`, Alembic `0032_secure_administration`, tam demo seed `42`).
- **Örneklem ve Eşik Notu:** SQL için `2` ısınma + `7` ölçüm (`n=7`), HTTP için `8` istek (`n=8`). Önceden tanımlanan eşikler (`100,0 ms` / `150,0 ms` SQL, `500,0 ms` HTTP) **medyan** değerine uygulanır; nearest-rank P95 ayrı raporlanır (`R-06`).

### 2.1 SQL Ölçümleri (`8` Kısıtlı `rh_app` + `2` Owner Katalog)

| Sorgu | Kategori | Rol / Aktör | Satır | Medyan (ms) | P95 (ms) | Eşik (Medyan) |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `P01_dashboard_projects` | `restricted_runtime_rh_app` | `rh_app` / `2` | 3 | 7.655 | 8.708 | 100.0 |
| `P02_project_progress_view` | `restricted_runtime_rh_app` | `rh_app` / `2` | 3 | 71.855 | 87.451 | 100.0 |
| `P03_budget_balance_view` | `restricted_runtime_rh_app` | `rh_app` / `2` | 1 | 27.675 | 33.903 | 100.0 |
| `P04_opportunity_search` | `restricted_runtime_rh_app` (boş) | `rh_app` / `2` | 0 | 0.596 | 0.761 | 100.0 |
| `P04b_opportunity_search_coordinator` | `restricted_runtime_rh_app_nonempty` | `rh_app` / `286` | 3 | 0.650 | 0.708 | 100.0 |
| `P05_research_resources` | `restricted_runtime_rh_app` | `rh_app` / `2` | 12 | 28.765 | 30.793 | 100.0 |
| `P06_mentor_workload` | `restricted_runtime_rh_app` (boş) | `rh_app` / `2` | 0 | 4.649 | 5.224 | 100.0 |
| `P06b_mentor_workload_advisor` | `restricted_runtime_rh_app_nonempty` | `rh_app` / `251` | 1 | 6.995 | 7.278 | 100.0 |
| `P07_observatory_catalog` | `owner_catalog` | `researchhub` | 21 | 0.073 | 0.103 | 150.0 |
| `P08_admin_accounts` | `owner_catalog` | `researchhub` | 50 | 0.019 | 0.020 | 100.0 |

```mermaid
xychart-beta
    title "RH-025 Kısıtlı rh_app SQL Medyan Gecikmeleri (ms, n=7)"
    x-axis ["P01", "P02", "P03", "P04", "P04b", "P05", "P06", "P06b"]
    y-axis "Medyan (ms)" 0 --> 80
    bar [7.655, 71.855, 27.675, 0.596, 0.650, 28.765, 4.649, 6.995]
```

### 2.2 Kontrollü Compose HTTP Okuma Gecikmeleri (`5` Uç Nokta × Concurrency `1` ve `4`, `80` İstek)

| Uç Nokta | c=1 Medyan (ms) | c=1 P95 (ms) | c=4 Medyan (ms) | c=4 P95 (ms) | c=1 ≡ c=4 SHA-256 |
| --- | ---: | ---: | ---: | ---: | --- |
| `/api/v1/dashboard/summary` | 150.679 | 261.381 | 187.412 | 198.625 | Evet (`8/8`) |
| `/api/v1/opportunities?limit=20` | 6.502 | 10.385 | 17.902 | 21.520 | Evet (`8/8`) |
| `/api/v1/projects?limit=20` | 12.337 | 15.259 | 22.845 | 26.091 | Evet (`8/8`) |
| `/api/v1/analytics/summary` | 123.126 | 127.805 | 154.402 | 200.290 | Evet (`8/8`) |
| `/api/v1/projects/2/resources` | 5.615 | 7.603 | 17.474 | 22.148 | Evet (`8/8`) |

```mermaid
xychart-beta
    title "RH-025 HTTP Medyan Gecikmeleri: Concurrency 1 vs 4 (ms, n=8)"
    x-axis ["dashboard", "opps", "projects", "analytics", "resources"]
    y-axis "Medyan (ms)" 0 --> 210
    bar [150.679, 6.502, 12.337, 123.126, 5.615]
    bar [187.412, 17.902, 22.845, 154.402, 17.474]
```

## 3. RH-027 bağımsız Windows tekrar ölçümü (6 Aralık 2026)

`a5c18c1ed82dd8be2bc6fb6d249fd30257159d51` üzerinde 10 SQL ve 80/80 HTTP isteği geçti. Ham örneklerden medyan ve nearest-rank P95 yeniden hesaplandı. En yüksek SQL medyanı 67.918 ms (P02), HTTP medyanı 214.507 ms (Dashboard c=4); bütün medyan eşikleri geçildi. Tarihsel RH-025 ve RH-011 sonuçları değiştirilmedi. Kontrollü demo örneklemi üretim yük garantisi değildir. [Sorgu ve HTTP ölçüm tablosu](../evidence/RH-027/windows-acceptance-summary.json).
