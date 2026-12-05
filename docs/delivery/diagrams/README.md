# ResearchHub · Mimari ve ER Diyagramları (RH-027)

Bu klasör, PostgreSQL `18.6` (`0032_secure_administration`) canlı kataloğu ve doğrulanmış kaynak koddan üretilen `10` tekrar üretilebilir Mermaid diyagram kaynağını içerir:

1. [01-system-context.mmd](01-system-context.mmd) — Sistem bağlam diyagramı
2. [02-architecture.mmd](02-architecture.mmd) — Frontend–API–PostgreSQL mimarisi
3. [03-er-full-20-tables.mmd](03-er-full-20-tables.mmd) — `20` `public` alan tablosu + `30` FK + ayrı `rh_private.recommendation_consent_events`
4. [04-er-submodules.mmd](04-er-submodules.mmd) — Okunabilir 4 alt modül ER gruplaması
5. [05-auth-jwt-flow.mmd](05-auth-jwt-flow.mmd) — Kimlik doğrulama ve HS256 JWT akışı
6. [06-rls-actor-context.mmd](06-rls-actor-context.mmd) — İşlem-yerel aktör bağlamı ve `FORCE RLS` akışı
7. [07-project-creation-tx.mmd](07-project-creation-tx.mmd) — Atomik proje + lider oluşturma işlemi (`sp_create_project`)
8. [08-budget-approval-lock.mmd](08-budget-approval-lock.mmd) — Bütçe gider onayı ve `FOR UPDATE` satır kilidi (`sp_approve_expense`)
9. [09-team-recommendation-flow.mmd](09-team-recommendation-flow.mmd) — Açıklanabilir ekip öneri puanlama akışı (`fn_recommend_team_members`)
10. [10-ci-acceptance-flow.mmd](10-ci-acceptance-flow.mmd) — CI/CD, 660 test ve bağımsız Windows kabul akışı
