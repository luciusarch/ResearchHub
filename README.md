# ResearchHub

**From Ideas to Impact.**

ResearchHub, üniversite öğrencileri ve akademisyenler için gerçek PostgreSQL `18.6` (`0032_secure_administration`), FastAPI ve React 19 / TypeScript üzerine kurulu araştırma, ekip oluşturma ve proje yönetimi platformudur.

## Nihai Akademik Teslim Giriş Noktası (RH-027)

- **Nihai Rapor:** [docs/delivery/FINAL_REPORT.md](docs/delivery/FINAL_REPORT.md) (`38` bölüm · PDF: `NOT_GENERATED`)
- **Jüri Sunumu:** [docs/delivery/PRESENTATION.md](docs/delivery/PRESENTATION.md) (`20` slayt · PPTX: `NOT_GENERATED`)
- **Diyagramlar:** [docs/delivery/diagrams/README.md](docs/delivery/diagrams/README.md) (`10` Mermaid diyagramı, `20` alan tablosu + `rh_private` ayrı)
- **Canlı Demo Senaryosu:** [docs/delivery/DEMO_SCRIPT.md](docs/delivery/DEMO_SCRIPT.md)
- **Temiz Kurulum (Windows PowerShell 5.1):** [docs/delivery/INSTALLATION_GUIDE.md](docs/delivery/INSTALLATION_GUIDE.md)
- **Kullanıcı Kılavuzu:** [docs/delivery/USER_GUIDE.md](docs/delivery/USER_GUIDE.md) · **Savunma Rehberi:** [docs/delivery/DEFENSE_GUIDE.md](docs/delivery/DEFENSE_GUIDE.md)
- **Performans Özeti:** [docs/delivery/PERFORMANCE_SUMMARY.md](docs/delivery/PERFORMANCE_SUMMARY.md) · **Ekran Kataloğu:** [docs/delivery/SCREENSHOT_CATALOG.md](docs/delivery/SCREENSHOT_CATALOG.md)
- **Teslim Manifestosu ve Kontrol Listesi:** [docs/delivery/DELIVERY_MANIFEST.md](docs/delivery/DELIVERY_MANIFEST.md) · [docs/delivery/DELIVERY_CHECKLIST.md](docs/delivery/DELIVERY_CHECKLIST.md)

## Hızlı İzole Başlangıç (Windows PowerShell 5.1)

Tam ve kısıtlı çalışma zamanı (`rh_app` / `rh_credential_reader` + demo seed `42`) kurulum adımları [INSTALLATION_GUIDE.md](docs/delivery/INSTALLATION_GUIDE.md) içindedir. Temel yerel geliştirme başlatması için:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
```

Web arayüzü `http://localhost:5173`, OpenAPI belgeleri `http://localhost:8000/docs` adresindedir.

## Teknik Envanter ve Akademik İzlenebilirlik

- **Veritabanı (`0032_secure_administration`):** `20` alan tablosu, `20` PK, `30` FK, `34` CHECK, `91` NOT NULL, `6` UNIQUE, `33` indeks (`1` kısmi UNIQUE), `4` constraint trigger, `14` `CREATE PROCEDURE`, `9` `public` + `1` `rh_observation` `CREATE VIEW`, `9` `CREATE FUNCTION`, `20` `FORCE RLS`, `98` politika, `10` rol (`2` kısıtlı LOGIN), `1` özel `rh_private.recommendation_consent_events`.
- **API ve Testler:** `63` OpenAPI operasyonu (`58` ürün, `60` üretilmiş istemci, `0` semantic drift) · `660` kanonik test kimliği (`395` pytest, `173` Vitest, `42` Node, `50` Chromium; `52/52` kriter referansı, `unresolved_test_ids=0`).
- **Yönetişim ve Kanıtlar:** [Akademik Denetim](docs/ACADEMIC_AUDIT.md) · [Kabul Matrisi](docs/ACCEPTANCE_MATRIX.md) · [Yol Haritası](ROADMAP.md) · [Proje Durumu](docs/PROJECT_STATUS.md) · [Açık Riskler](docs/evidence/RH-026/open-risks.md) · [RH-027 Kanıtları](docs/evidence/RH-027.md) · [Lisans](LICENSE)
