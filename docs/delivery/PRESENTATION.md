# ResearchHub — Teknik Jüri Sunumu (20 Slayt)

- **Varsayılan Hedef Süre:** `10–12 dakika` (varsayımdır; kullanıcı tarafından kesin süre bildirilmemiştir)
- **Görsel Kimlik:** ResearchHub tasarım sistemi (`--color-navy: #102745`, `--color-primary: #2563eb`, `--color-teal: #0d9488`, `--color-surface: #f4f7fb`)
- **PPTX Durumu:** `NOT_GENERATED` (`python-pptx` yerel ortamda kurulu değildir; bu Markdown kaynağı tekrar üretilebilir sunum metnidir)

---

### Slayt 1 · ResearchHub — From Ideas to Impact (0:30)
- **İçerik:** Akademik araştırma, ekip oluşturma ve proje yönetimi platformu · PostgreSQL 18.6 + FastAPI + React 19/TypeScript.
- **Görsel:** `screenshots/dashboard-desktop.png` (incelenmiş).
- **Konuşmacı Notu:** Projenin tüm iş kurallarını uygulama hilesi olmadan gerçek PostgreSQL 18.6 çekirdeğinde kanıtladığını vurgula.
- **AC / Kanıt:** AC-01–AC-10 · [FINAL_REPORT.md](FINAL_REPORT.md).

### Slayt 2 · Problem ve İhtiyaç (0:30)
- **İçerik:** Dağınık e-posta/tablo süreçleri, bütçe aşımı riski, mükerrer başvurular, zayıf yetki sınırları.
- **Görsel:** [01-system-context.mmd](diagrams/01-system-context.mmd).
- **Konuşmacı Notu:** Akademik projelerde veri tutarlılığı ve rol ayrımının neden zorunlu olduğunu özetle.
- **AC / Kanıt:** AC-01, AC-10 · [PROJECT_VISION.md](../PROJECT_VISION.md).

### Slayt 3 · Projenin Çözümü (0:30)
- **İçerik:** Tek ilişkisel veritabanı (`0032_secure_administration`), tek REST API (`63` OpenAPI), `12` Türkçe web modülü.
- **Görsel:** [02-architecture.mmd](diagrams/02-architecture.mmd).
- **Konuşmacı Notu:** Mimarinin sade, deterministik ve tek komutta ayağa kalkabilir olduğunu belirt.
- **AC / Kanıt:** AC-10 · [ARCHITECTURE.md](../ARCHITECTURE.md).

### Slayt 4 · Kullanıcı Rolleri (0:30)
- **İçerik:** `student`, `advisor`, `coordinator`, `evaluator`, `admin`, `auditor` — canlı rol denetimi + `FORCE RLS`.
- **Görsel:** `screenshots/rh023-users-desktop.png`.
- **Konuşmacı Notu:** Arayüzde menü gizlemek güvenlik değildir; asıl sınır PostgreSQL RLS ve API katmanındadır.
- **AC / Kanıt:** AC-09 · [USER_GUIDE.md](USER_GUIDE.md).

### Slayt 5 · Ürün Modülleri (0:30)
- **İçerik:** Ana Panel, Fırsatlar, Başvurular, Projeler/Kanban, Bütçe, Kütüphane, Mentor, Ekip Oluşturucu, Analitik, Gözlemevi, Yönetim.
- **Görsel:** `screenshots/dashboard-desktop.png`, `screenshots/rh022-overview.png`.
- **Konuşmacı Notu:** Tüm modüller gerçek PostgreSQL verisiyle canlı çalışır.
- **AC / Kanıt:** AC-10 · [SCREENSHOT_CATALOG.md](SCREENSHOT_CATALOG.md).

### Slayt 6 · Sistem Mimarisi (0:35)
- **İçerik:** React 19 (bellek içi JWT) → FastAPI (`rh_app` / `rh_credential_reader`) → PostgreSQL 18.6.
- **Görsel:** [02-architecture.mmd](diagrams/02-architecture.mmd).
- **Konuşmacı Notu:** Üretilmiş TypeScript OpenAPI istemcisinde `0` semantic drift olduğunu vurgula.
- **AC / Kanıt:** AC-09, AC-10 · [endpoint-security-matrix.json](../evidence/RH-026/endpoint-security-matrix.json).

### Slayt 7 · ER Modeli (0:40)
- **İçerik:** `20` `public` alan tablosu (`120` sütun), `20` PK, `30` FK (`5` nullable, `3` `1:0..1`: `budgets`, `recommendation_profiles`, `applications`) + ayrı `rh_private.recommendation_consent_events`.
- **Görsel:** [03-er-full-20-tables.mmd](diagrams/03-er-full-20-tables.mmd), [03b-er-private-consent.mmd](diagrams/03b-er-private-consent.mmd), [ER_CARDINALITY.md](diagrams/ER_CARDINALITY.md).
- **Konuşmacı Notu:** Minimum 6 varlık kriterinin 20 normalize tabloyla ve sütun-bazlı kardinalite doğrulamasıyla karşılandığını vurgula.
- **AC / Kanıt:** AC-01 · [schema-columns.json](../evidence/RH-027/schema-columns.json).

### Slayt 8 · Normalizasyon ve Veri Bütünlüğü (0:40)
- **İçerik:** 1NF–3NF, `34` CHECK, `91` NOT NULL, `6` UNIQUE, `1` kısmi UNIQUE (`doi IS NOT NULL`), `4` constraint trigger; süper anahtar bileşik FK hedefleri (`projects(id,opportunity_id)`, `milestones(project_id,id)`) ve görevlerde koşullu geçişli bağımlılık gerekçesi.
- **Görsel:** [04a-er-identity-skills.mmd](diagrams/04a-er-identity-skills.mmd) · [04b-er-projects-work.mmd](diagrams/04b-er-projects-work.mmd) · [04c-er-applications-finance.mmd](diagrams/04c-er-applications-finance.mmd) · [04d-er-library-mentoring-audit.mmd](diagrams/04d-er-library-mentoring-audit.mmd).
- **Konuşmacı Notu:** `applications.opportunity_id` ve `tasks.project_id` kontrollü tekrarlarını ve DOI kısmi tekilliğini açıkça gerekçelendir.
- **AC / Kanıt:** AC-02, AC-04 · [NORMALIZATION.md](../NORMALIZATION.md).

### Slayt 9 · Stored Procedure (`14` `public.sp_*`) (0:35)
- **İçerik:** Proje, üyelik, görev, başvuru, gider onayı, kütüphane, mentor ve yönetim yazımlarının tamamı gerçek `CALL` ile yürür.
- **Görsel:** [07-project-creation-tx.mmd](diagrams/07-project-creation-tx.mmd).
- **Konuşmacı Notu:** Atomik iş kuralı + satır kilidi + `audit_logs` tek işlemde commit edilir.
- **AC / Kanıt:** AC-06 · [sql-object-inventory.json](../evidence/RH-026/sql-object-inventory.json).

### Slayt 10 · View (`9` `public` + `1` `rh_observation`) (0:30)
- **İçerik:** `v_project_progress`, `v_project_budget_summary`, `v_mentor_workload`, `v_masked_student_profiles`, `v_audit_events` vd.
- **Görsel:** `screenshots/rh022-overview.png`.
- **Konuşmacı Notu:** Fan-out çift sayımını önler; `security_barrier=true` ile yetkili rapor sınırını korur.
- **AC / Kanıt:** AC-07 · [sql-object-inventory.json](../evidence/RH-026/sql-object-inventory.json).

### Slayt 11 · UDF (`9` kanonik `public.fn_*`) (0:30)
- **İçerik:** `fn_get_remaining_budget`, `fn_calculate_project_progress`, `fn_recommend_team_members`, `fn_calculate_team_compatibility`, `fn_mask_email/phone`.
- **Görsel:** [09-team-recommendation-flow.mmd](diagrams/09-team-recommendation-flow.mmd).
- **Konuşmacı Notu:** Python hesaplamaları UDF sayılmaz; tümü gerçek PostgreSQL fonksiyonudur.
- **AC / Kanıt:** AC-08 · [sql-object-inventory.json](../evidence/RH-026/sql-object-inventory.json).

### Slayt 12 · Transaction ve Eşzamanlılık (0:40)
- **İçerik:** Gider onayında `FOR UPDATE` bütçe kilidi (`200` + `409`), paralel DOI yarışında `201` + `409` + kesin `1` audit.
- **Görsel:** [08-budget-approval-lock.mmd](diagrams/08-budget-approval-lock.mmd).
- **Konuşmacı Notu:** Eşzamanlı onayda negatif bakiye oluşamayacağını gerçek yarış kanıtıyla anlat.
- **AC / Kanıt:** AC-03 · [DATA_INTEGRITY.md](../DATA_INTEGRITY.md).

### Slayt 13 · İndeks ve Performans Deneyleri (0:40)
- **İçerik:** `33` indeks; RH-011 (`480` senaryo, `273` blob; birleştirilmiş 84 satırda `58` hızlı / `12` nötr / `14` yavaş, `240/240` eşdeğer) + RH-025 (`8` kısıtlı `rh_app` SQL + `2` owner SQL + `80` HTTP).
- **Görsel:** [PERFORMANCE_SUMMARY.md](PERFORMANCE_SUMMARY.md) ve [RH011_PERFORMANCE_TABLE.md](RH011_PERFORMANCE_TABLE.md).
- **Konuşmacı Notu:** İndeksin her sorguyu hızlandırmadığını (`Q07` küçük ölçekte `-3,39%`), medyan/P95 ayrımını ve küçük örneklem sınırını dürüstçe belirt.
- **AC / Kanıt:** AC-05 · [PERFORMANCE_SUMMARY.md](PERFORMANCE_SUMMARY.md).

### Slayt 14 · RBAC, FORCE RLS ve Audit (0:40)
- **İçerik:** `10` rol, `2` kısıtlı LOGIN, `20` FORCE RLS, `98` politika, `SQLSTATE 42501`, `pg_backend_pid()` havuz yalıtımı.
- **Görsel:** [06-rls-actor-context.mmd](diagrams/06-rls-actor-context.mmd).
- **Konuşmacı Notu:** Aynı fiziksel bağlantıda commit/rollback sonrası aktör bağlamının sıfırlandığını vurgula.
- **AC / Kanıt:** AC-09 · [SECURITY_ACCEPTANCE.md](../SECURITY_ACCEPTANCE.md).

### Slayt 15 · Açıklanabilir Ekip Öneri Algoritması (0:35)
- **İçerik:** Deterministik puanlama (`%55` beceri + `%20` uygunluk + `%15` ilgi + `%10` deneyim = `78,25`), açık rıza + anında dışlama (`withdraw_excluded=true`).
- **Görsel:** `screenshots/rh019-ranking-desktop.png`.
- **Konuşmacı Notu:** ML/LLM değildir; şeffaf, denetlenebilir ve otomatik üye eklemeyen bir karar destek işlevidir.
- **AC / Kanıt:** AC-08, AC-09 · [TEAM_RECOMMENDATION.md](../TEAM_RECOMMENDATION.md).

### Slayt 16 · Gerçek Ürün Ekranları (0:35)
- **İçerik:** Bütçe UI onayı (`$250 -> $235`; SQL ≡ Dashboard API ≡ Bütçe/Analitik UI), Kütüphane kayıp-yanıt uzlaşması, Gözlemevi canlı katalog, Yönetim Merkezi.
- **Görsel:** `screenshots/rh025-finance-consistency-desktop.png`, `screenshots/rh025-library-security-desktop.png`.
- **Konuşmacı Notu:** `13` sunum ekranının tamamı tam 64 karakter SHA-256 ile doğrulanmıştır; yükleme karesi olan `rh025-private-project-desktop.png` hariç tutulmuştur.
- **AC / Kanıt:** AC-10 · [SCREENSHOT_CATALOG.md](SCREENSHOT_CATALOG.md).

### Slayt 17 · 660 Kanonik Test ve CI/Windows Kanıtı (0:35)
- **İçerik:** `395` pytest + `173` Vitest + `42` Node + `50` Chromium = `660` (`unresolved_test_ids=0`, `308` RH-027 Windows tekrarı ayrı).
- **Görsel:** [10-ci-acceptance-flow.mmd](diagrams/10-ci-acceptance-flow.mmd).
- **Konuşmacı Notu:** Main CI #128 (`47630338751`) SUCCESS, RH-027 Windows 308 tekrar ve 153/153 arşiv manifest girdisini özetle; kapanış CI ayrı kapıdır. [Kanıt özeti](../evidence/RH-027/windows-acceptance-summary.json).
- **AC / Kanıt:** AC-01–AC-10 · [test-inventory.json](../evidence/RH-026/test-inventory.json).

### Slayt 18 · Akademik Kabul Kriterleri (AC-01–AC-10) (0:35)
- **İçerik:** `10/10` kriter akademik minimum ve sınanan kapsamda `VERIFIED` · `52/52` doğrulanmış test referansı.
- **Görsel:** [ACCEPTANCE_MATRIX.md](../ACCEPTANCE_MATRIX.md) özeti.
- **Konuşmacı Notu:** Kazanılmış 100/100 puan iddia etmeden her ölçütün kanıt zincirini vurgula.
- **AC / Kanıt:** AC-01–AC-10 · [criterion-traceability.json](../evidence/RH-026/criterion-traceability.json).

### Slayt 19 · Canlı Demo Geçişi (0:20)
- **İçerik:** 5–7 dakikalık canlı demo: Giriş → Fırsatlar → Proje → Görev → Bütçe Onayı → Ekip Önerisi → Analitik → Yetki Reddi → Gözlemevi.
- **Görsel:** [DEMO_SCRIPT.md](DEMO_SCRIPT.md).
- **Konuşmacı Notu:** İzole demo ortamına geç ve adım adım PostgreSQL kalıcılığını göster.
- **AC / Kanıt:** AC-10 · [DEMO_SCRIPT.md](DEMO_SCRIPT.md).

### Slayt 20 · Sınırlılıklar ve Sonuç (0:35)
- **İçerik:** Açık riskler (`R-01`–`R-06`: dev-only `vitest@3.2.7`, stateless JWT, `8` kontrast manuel inceleme, küçük perf örneklemi) ve sonuç.
- **Görsel:** [open-risks.md](../evidence/RH-026/open-risks.md).
- **Konuşmacı Notu:** Teknik dürüstlük ve tekrar üretilebilir teslimin akademik değerini vurgulayarak soruları al.
- **AC / Kanıt:** AC-09, AC-10 · [ACADEMIC_AUDIT.md](../ACADEMIC_AUDIT.md).
