# ResearchHub — Nihai Teslim Kontrol Listesi (RH-027)

- **Durum:** `CANDIDATE` / RH-027 akademik kabulü doğrulandı; kapanış PR CI, birleşim ve son Main CI yayın kapısıdır. PDF/PPTX ve nihai paket/release açık.
- **Akademik Son Teslim:** 27 Aralık 2026 `23:59 Europe/Istanbul`

| # | Teslim Bileşeni | Dosya / Konum | Durum |
| ---: | --- | --- | --- |
| 1 | Nihai Akademik Rapor (`38` bölüm) | [FINAL_REPORT.md](FINAL_REPORT.md) (`PDF: NOT_GENERATED`) | Doğrulandı |
| 2 | Mimari, ER Diyagramları ve Kardinalite Matrisi | [diagrams/README.md](diagrams/README.md) · [ER_CARDINALITY.md](diagrams/ER_CARDINALITY.md) (`20` tablo, `120` sütun, `30` FK, `5` nullable, `3` `1:0..1`, `rh_private` ayrı) | Doğrulandı |
| 3 | Teknik Jüri Sunumu (`20` slayt, `10–12` dk) | [PRESENTATION.md](PRESENTATION.md) (`PPTX: NOT_GENERATED`) | Doğrulandı |
| 4 | Sunum Ekran Görüntüsü Kataloğu (`13/13` tam 64-hex SHA-256) | [SCREENSHOT_CATALOG.md](SCREENSHOT_CATALOG.md) · [extract_presentation_screenshots.ps1](../tools/extract_presentation_screenshots.ps1) (`15/96` incelendi, `81/96` `NOT_INSPECTED`, `rh025-private-project-desktop.png` hariç) | Doğrulandı |
| 5 | Tekrar Üretilebilir Demo Scripti ve Gerçek Prova | [DEMO_SCRIPT.md](DEMO_SCRIPT.md) · [run-rh027-rehearsal.ps1](../evidence/run-rh027-rehearsal.ps1) · [demo-rehearsal-result.json](../evidence/RH-027/demo-rehearsal-result.json) (`11/11` HTTP + `10` native UI `PASS`, `2` `NOT_REHEARSED`) | Doğrulandı |
| 6 | Temiz Kurulum Kılavuzu (Windows PowerShell 5.1) | [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) · [README.md](../../README.md) | Doğrulandı |
| 7 | Rol Bazlı Kullanıcı Kılavuzu (`6` rol) | [USER_GUIDE.md](USER_GUIDE.md) | Hazır |
| 8 | Jüri Teknik Savunma Rehberi (`42` soru) | [DEFENSE_GUIDE.md](DEFENSE_GUIDE.md) | Doğrulandı |
| 9 | Performans Özeti (RH-011 `84+72` Tablo + RH-025) | [PERFORMANCE_SUMMARY.md](PERFORMANCE_SUMMARY.md) · [RH011_PERFORMANCE_TABLE.md](RH011_PERFORMANCE_TABLE.md) | Doğrulandı |
| 10 | Fail-Closed Teslim Manifestosu + `14` Self-Test | [DELIVERY_MANIFEST.md](DELIVERY_MANIFEST.md) · [verify_delivery_manifest.py](../tools/verify_delivery_manifest.py) · [manifest-selftest.json](../evidence/RH-027/manifest-selftest.json) | Doğrulandı |
| 11 | Deterministik `CANDIDATE` Tam Kaynak Paketi Üreticisi | [build_delivery_package.py](../tools/build_delivery_package.py) (`git ls-tree` izli dosyalar + yeniden açma bütünlük doğrulaması + `.sha256` sidecar) | Doğrulandı |
| 12 | Akademik Test Kimliği Kapısı (`660` ID, `52/52` ref, `0` çözülmemiş) | [verify_academic_test_ids.py](../tools/verify_academic_test_ids.py) (CI ve Windows runner'da zorunlu) | Doğrulandı |
| 13 | Bağımsız Windows PowerShell 5.1 Teslim Koşucusu | [run-rh027-windows.ps1](../evidence/run-rh027-windows.ps1) (`-ExpectedCommit <40-hex>`) · [RH-027-windows.md](../evidence/RH-027-windows.md) | PASS — [Windows kanıt özeti](../evidence/RH-027/windows-acceptance-summary.json) |

| 14 | Profesyonel PDF dosyası | FINAL_REPORT.md kaynak | NOT_GENERATED |
| 15 | Düzenlenebilir PPTX dosyası | PRESENTATION.md kaynak | NOT_GENERATED |
| 16 | Nihai kaynak ZIP ve GitHub Release | Kapanış sonrası ayrı üretim | CANDIDATE / NOT_PUBLISHED |
