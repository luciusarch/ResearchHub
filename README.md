# ResearchHub

**From Ideas to Impact.**

ResearchHub, üniversite öğrencileri ve akademisyenler için gerçek PostgreSQL `18.6` (`0032_secure_administration`), FastAPI ve React 19 / TypeScript üzerine kurulu araştırma, ekip oluşturma ve proje yönetimi platformudur.

## Kabul testleri

36 kabul senaryosunun sonucu **33 PASS, 1 FAIL, 2 BLOCKED**.

- [Kabul testi raporu (PDF)](docs/testing/ResearchHub_Test_Sonuclari%20%281%29.pdf)
- [Kabul testi videosu (MP4)](docs/testing/ResearchHub_Test_Videosu%20%281%29.mp4)

## Nihai Akademik Teslim Giriş Noktası (RH-027)

Bağımsız Windows kabulü PASS (308 tekrar, 660 kanonik test, 52/52 referans); [kanıt özeti](docs/evidence/RH-027/windows-acceptance-summary.json). Akademik kapanış PR/son Main CI yayın kapısıdır. PDF/PPTX ve nihai paket henüz üretilmedi.

- **Nihai Rapor:** [docs/delivery/FINAL_REPORT.md](docs/delivery/FINAL_REPORT.md) (`38` bölüm · PDF: `NOT_GENERATED`)
- **Jüri Sunumu:** [docs/delivery/PRESENTATION.md](docs/delivery/PRESENTATION.md) (`20` slayt · PPTX: `NOT_GENERATED`)
- **Diyagramlar ve ER Kardinalite:** [docs/delivery/diagrams/README.md](docs/delivery/diagrams/README.md) (`20` `public` tablo + `30` FK + `03b` `rh_private` ayrı + `04a`–`04d` alt modül ER + [ER_CARDINALITY.md](docs/delivery/diagrams/ER_CARDINALITY.md))
- **Canlı Demo Senaryosu ve Tekrar Üretilebilir Prova:** [docs/delivery/DEMO_SCRIPT.md](docs/delivery/DEMO_SCRIPT.md) · [run-rh027-rehearsal.ps1](docs/evidence/run-rh027-rehearsal.ps1)
- **Temiz Kurulum (Windows PowerShell 5.1):** [docs/delivery/INSTALLATION_GUIDE.md](docs/delivery/INSTALLATION_GUIDE.md)
- **Kullanıcı Kılavuzu:** [docs/delivery/USER_GUIDE.md](docs/delivery/USER_GUIDE.md) · **Savunma Rehberi:** [docs/delivery/DEFENSE_GUIDE.md](docs/delivery/DEFENSE_GUIDE.md)
- **Performans Özeti ve RH-011 Tablosu:** [docs/delivery/PERFORMANCE_SUMMARY.md](docs/delivery/PERFORMANCE_SUMMARY.md) · [docs/delivery/RH011_PERFORMANCE_TABLE.md](docs/delivery/RH011_PERFORMANCE_TABLE.md)
- **Ekran Kataloğu (`13` Tam SHA-256):** [docs/delivery/SCREENSHOT_CATALOG.md](docs/delivery/SCREENSHOT_CATALOG.md) · [extract_presentation_screenshots.ps1](docs/tools/extract_presentation_screenshots.ps1)
- **Teslim Manifestosu, Paketleme ve Kontrol Listesi:** [docs/delivery/DELIVERY_MANIFEST.md](docs/delivery/DELIVERY_MANIFEST.md) · [docs/delivery/DELIVERY_CHECKLIST.md](docs/delivery/DELIVERY_CHECKLIST.md)

## Hızlı İzole Kurulum ve Doğrulama (Windows PowerShell 5.1)

Sabit proje adı veya varsayılan parola kullanmadan benzersiz rastgele Compose projesi, CSPRNG secret'ları, kısıtlı `rh_app` / `rh_credential_reader` rolleri ve gerçek Argon2id demo hazırlığı ile temiz kurulum adımları [INSTALLATION_GUIDE.md](docs/delivery/INSTALLATION_GUIDE.md) belgesindedir. Tek komutla izole HTTP + native Playwright UI demo provası için:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File docs\evidence\run-rh027-rehearsal.ps1
if ($LASTEXITCODE -ne 0) { throw "Demo provası başarısız ($LASTEXITCODE)" }
```

Tam bağımsız Windows kabul runner'ı (`-ExpectedCommit <40-hex-commit>` ile immutable commit doğrulaması) için bkz. [RH-027-windows.md](docs/evidence/RH-027-windows.md).

## Teknik Envanter ve Akademik İzlenebilirlik

- **Veritabanı (`0032_secure_administration`):** `20` alan tablosu (`120` sütun), `20` PK, `30` FK (`5` nullable, `3` `1:0..1`), `34` CHECK, `91` NOT NULL, `6` UNIQUE, `33` indeks (`1` kısmi UNIQUE: `doi IS NOT NULL`), `4` constraint trigger, `14` `CREATE PROCEDURE`, `9` `public` + `1` `rh_observation` `CREATE VIEW`, `9` `CREATE FUNCTION`, `20` `FORCE RLS`, `98` politika, `10` rol (`2` kısıtlı LOGIN), `1` özel `rh_private.recommendation_consent_events`.
- **API ve Testler:** `63` OpenAPI operasyonu (`58` ürün, `60` üretilmiş istemci, `0` semantic drift) · `660` kanonik test kimliği (`395` pytest, `173` Vitest, `42` Node, `50` Chromium; `52/52` kriter referansı, `unresolved_test_ids=0`; [verify_academic_test_ids.py](docs/tools/verify_academic_test_ids.py)).
- **Yönetişim ve Kanıtlar:** [Akademik Denetim](docs/ACADEMIC_AUDIT.md) · [Kabul Matrisi](docs/ACCEPTANCE_MATRIX.md) · [Yol Haritası](ROADMAP.md) · [Proje Durumu](docs/PROJECT_STATUS.md) · [Açık Riskler](docs/evidence/RH-026/open-risks.md) · [RH-027 Kanıtları](docs/evidence/RH-027.md) · [Lisans](LICENSE)
