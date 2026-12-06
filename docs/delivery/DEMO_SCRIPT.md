# ResearchHub — Canlı Jüri Demo Senaryosu (5–7 Dakika)

Bu senaryo, izole demo ortamında ([INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)) gerçek PostgreSQL 18.6, FastAPI ve React arayüzü üzerinden yürütülen canlı demo adımlarını, **RH-027 yeni prova gözlemleri ile tarihsel RH-025/RH-020 kanıtlarının ayrımını** ve yedek planlarını tanımlar.

- **Tekrar Üretilebilir Prova Scripti:** [run-rh027-rehearsal.ps1](../evidence/run-rh027-rehearsal.ps1) + [rh027_provision_rehearsal.py](../tools/rh027_provision_rehearsal.py) + [rh027_ui_rehearsal.mjs](../tools/rh027_ui_rehearsal.mjs)
- **Kayıtlı RH-027 Prova Sonuç JSON'u:** [demo-rehearsal-result.json](../evidence/RH-027/demo-rehearsal-result.json) (`2026-12-06T07:40:21Z`, rastgele `rh027reh_<8hex>` izole Compose, CSPRNG secret'lar, Argon2id geçici parolalar, kısıtlı `rh_app` başlangıcı, `11/11` HTTP + **`10` native Playwright Chromium UI adımı `PASS`**, `2` ek modül yazımı açıkça `NOT_REHEARSED`).

- **Bağımsız Windows tekrar provası:** 2026-12-06T09:16:57Z, `a5c18c1ed82dd8be2bc6fb6d249fd30257159d51`, 11 HTTP + 10 native UI PASS; 2 NOT_REHEARSED. [Kanıt özeti](../evidence/RH-027/windows-acceptance-summary.json).

## Çekirdek Demo Akışı ve Prova Durumu Ayrımı

| # | Rol | UI İşlemi ve Sentetik Girdi | API / SQL Nesnesi | RH-027 Yeni Prova Gözlemi | Tarihsel Kanıt (Ayrı) | Yedek Plan |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `student` | `/login` → `E-posta adresi` + `Parola` → `Oturum aç` | `POST /api/v1/auth/login` (`rh_credential_reader`) | `PASS` (`ui_login`, `200`, `/projects`) | RH-014/RH-025 E2E | `/health/ready` göster |
| 2 | `student` | Yan menü `Fırsat Merkezi` → fırsat listesi ve detay | `GET /api/v1/opportunities` (`v_active_opportunities`) | `PASS` (HTTP `200` + UI detay akışı) | RH-016 `opportunities.spec.ts` | Sayfayı yenile |
| 3 | `student` | `Projelerim` → `Yeni proje` → `Oluşturmaya hazırlan` → `Projeyi oluştur` | `POST /api/v1/projects` (`CALL sp_create_project`) | `PASS` (`ui_create_project`, `201`, `project_id=102`) | RH-017 `workspace.spec.ts` | Mevcut kurgu projeyi aç |
| 4 | `student` | `page.reload()` → yeniden `/login` → `/projects/102` kalıcılık okuması | `GET /api/v1/projects/{id}` | `PASS` (`ui_reread_project_persistence`, `persisted_in_dom=true`) | RH-024 `core-e2e.spec.ts` | `psql` ile satırı göster |
| 5 | `student` | Etkin proje → `Kanban` sekmesi → `Yeni görev durumu` → `Değişikliğe hazırlan` → `Durumu değiştir` | `PATCH /api/v1/tasks/{id}/status` (`CALL sp_update_task_status`) | `PASS` (`ui_kanban_task_status_change`, `200`, `in_progress -> done`) | RH-017 `workspace.spec.ts` | `Görevleri yenile` tıkla |
| 6 | `student` | Bağlı proje + açık fırsat → `Başvuruya hazırlan` → `Başvuruyu gönder` → `Başvuruyu görüntüle` | `POST /api/v1/projects/{id}/applications` (`CALL sp_submit_application`) | `PASS` (`ui_application_flow`, `201`, `application_id=61`) | RH-016 `opportunities.spec.ts` | Başvuru detayını aç |
| 7 | `coordinator` | `/budgets/{id}` → `... giderini onaya hazırla` → `Gideri onayla` | `POST /api/v1/expenses/{id}/approve` (`CALL sp_approve_expense`) | `PASS` (`ui_expense_approval`, `200`, `15.00 TRY`, `42.25 -> 27.25`) | RH-018 / RH-025 `RH025_FINANCE_UI` | `rh025-finance-consistency-desktop.png` |
| 8 | `student` | Aday rızası (`/settings`) + lider `/team-builder/{id}` öneri listesi | `GET /api/v1/projects/{id}/recommendations` (`fn_recommend_team_members`) | `PASS` (`ui_nonempty_team_recommendation`, `200`, `count=1`, `score=19.06`) | RH-019 `team-builder.spec.ts` | `rh019-ranking-desktop.png` |
| 9 | `student` | Yan menü `Analitik` → özet ve para birimi kırılımı | `GET /api/v1/analytics/summary` | `PASS` (`ui_analytics`, `200`, `TRY`) | RH-021 `analytics.spec.ts` | Ana Panel özetini göster |
| 10 | `student` | Doğrudan `/observatory` erişimi | `GET /api/v1/observatory/catalog` | `PASS` (`ui_unauthorized_access_denial`, `Erişim kısıtlı`, HTTP `403`) | RH-022 `observatory.spec.ts` | DevTools `403` göster |
| 11 | `admin` | `/observatory` canlı PostgreSQL `18.6` kataloğu | `GET /api/v1/observatory/catalog` | `PASS` (`ui_admin_observatory`, `200`, `20` tablo, `14` proc, `9` view, `9` fn, `20` FORCE RLS, `98` politika) | RH-022 `observatory.spec.ts` | `rh022-overview.png` |
| 12 | `student` / `advisor` | Kütüphane ve Mentor yazma akışları | `sp_create_research_resource`, `sp_schedule_mentor_session` | `NOT_REHEARSED` (RH-027 izole provasında yürütülmedi) | RH-020 `library-mentor.spec.ts`, RH-024/RH-025 E2E | `rh025-library-security-desktop.png`, `rh020-mentor-desktop.png` |

## Tek Komutla Tekrar Üretilebilir Demo Provası ve Otomatik Temizlik

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File docs\evidence\run-rh027-rehearsal.ps1
if ($LASTEXITCODE -ne 0) { throw "RH-027 demo provası başarısız ($LASTEXITCODE)" }
```

Script her koşuda benzersiz `rh027reh_<8hex>` Compose projesi oluşturur ve `finally` bloğunda **yalnız kendi izole ortamını** (`down --volumes --remove-orphans`) temizler; mevcut geliştirme veritabanlarına dokunmaz.
