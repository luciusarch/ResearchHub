# ResearchHub · Mimari ve ER Diyagramları (RH-027)

Bu klasör, PostgreSQL `18.6` (`0032_secure_administration`) canlı kataloğundan ([schema-columns.json](../../evidence/RH-027/schema-columns.json)) ve doğrulanmış kaynak koddan üretilen tekrar üretilebilir Mermaid diyagram kaynaklarını ve kardinalite matrisini içerir:

1. [01-system-context.mmd](01-system-context.mmd) — Sistem bağlam diyagramı
2. [02-architecture.mmd](02-architecture.mmd) — Frontend–API–PostgreSQL mimarisi
3. [03-er-full-20-tables.mmd](03-er-full-20-tables.mmd) — `20` `public` alan tablosu (`120` sütun, PK/FK/UK/NULL işaretlemeleri) + `30` gerçek FK kardinalitesi
4. [03b-er-private-consent.mmd](03b-er-private-consent.mmd) — Ayrı `rh_private.recommendation_consent_events` rıza tarihçesi (`1` şema-arası FK)
5. [04a-er-identity-skills.mmd](04a-er-identity-skills.mmd) — Alt modül ER: Kimlik, roller ve beceriler
6. [04b-er-projects-work.mmd](04b-er-projects-work.mmd) — Alt modül ER: Projeler, ekip üyeliği, kilometre taşları ve görevler (nullable FK'ler dahil)
7. [04c-er-applications-finance.mmd](04c-er-applications-finance.mmd) — Alt modül ER: Fırsatlar, başvurular (`1:0..1`), bütçeler (`1:0..1`) ve giderler
8. [04d-er-library-mentoring-audit.mmd](04d-er-library-mentoring-audit.mmd) — Alt modül ER: Araştırma kütüphanesi (kısmi DOI benzersizliği), mentorluk, rıza ve denetim kayıtları
9. [ER_CARDINALITY.md](ER_CARDINALITY.md) — `30` `public` FK + `1` `rh_private` FK tam kardinalite ve nullability tablosu ([er-verification.json](../../evidence/RH-027/er-verification.json))
10. [05-auth-jwt-flow.mmd](05-auth-jwt-flow.mmd) — Kimlik doğrulama ve HS256 JWT akışı
11. [06-rls-actor-context.mmd](06-rls-actor-context.mmd) — İşlem-yerel aktör bağlamı ve `FORCE RLS` akışı
12. [07-project-creation-tx.mmd](07-project-creation-tx.mmd) — Atomik proje + lider oluşturma işlemi (`sp_create_project`)
13. [08-budget-approval-lock.mmd](08-budget-approval-lock.mmd) — Bütçe gider onayı ve `FOR UPDATE` satır kilidi (`sp_approve_expense`)
14. [09-team-recommendation-flow.mmd](09-team-recommendation-flow.mmd) — Açıklanabilir ekip öneri puanlama akışı (`fn_recommend_team_members`)
15. [10-ci-acceptance-flow.mmd](10-ci-acceptance-flow.mmd) — CI/CD, 660 kanonik test ve bağımsız Windows kabul akışı
