# ER Kardinalite ve Zorunluluk Tablosu (Canlı Katalogdan Üretilmiş)

`docs/tools/build_er_diagrams.py` tarafından PostgreSQL `18.6` (`0032_secure_administration`) kataloğundan üretilmiştir. Üst taraf: FK sütunlarının tamamı `NOT NULL` ise zorunlu (`1`), herhangi biri `NULL` kabul ediyorsa isteğe bağlı (`0..1`; PostgreSQL `MATCH SIMPLE` ile bileşik FK'de bir sütun `NULL` ise kısıt denetlenmez). Alt taraf: FK sütun kümesi PK veya `UNIQUE` ile aynıysa en çok bir (`0..1`), değilse çok (`0..N`). Kısmi UNIQUE indeksler (ör. DOI) burada bire-bir sınırı sayılmaz.

| # | Alt tablo | FK sütunları | Üst tablo | Üst sütunlar | Üst kardinalite | Alt kardinalite | FK `NULL` kabul eder | PK/UNIQUE ile bire-bir |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `application_evaluations` | `application_id` | `applications` | `id` | 1 | 0..N | Hayır | Hayır |
| 2 | `application_evaluations` | `evaluator_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 3 | `applications` | `project_id, opportunity_id` | `projects` | `id, opportunity_id` | 1 | 0..1 | Hayır | Evet |
| 4 | `applications` | `submitted_by` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 5 | `audit_logs` | `actor_id` | `users` | `id` | 0..1 | 0..N | Evet | Hayır |
| 6 | `budgets` | `project_id` | `projects` | `id` | 1 | 0..1 | Hayır | Evet |
| 7 | `expenses` | `budget_id` | `budgets` | `id` | 1 | 0..N | Hayır | Hayır |
| 8 | `expenses` | `decided_by` | `users` | `id` | 0..1 | 0..N | Evet | Hayır |
| 9 | `expenses` | `requester_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 10 | `mentor_sessions` | `project_id, advisor_id` | `project_advisors` | `project_id, advisor_id` | 1 | 0..N | Hayır | Hayır |
| 11 | `milestones` | `project_id` | `projects` | `id` | 1 | 0..N | Hayır | Hayır |
| 12 | `opportunities` | `coordinator_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 13 | `project_advisors` | `advisor_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 14 | `project_advisors` | `project_id` | `projects` | `id` | 1 | 0..N | Hayır | Hayır |
| 15 | `project_members` | `project_id` | `projects` | `id` | 1 | 0..N | Hayır | Hayır |
| 16 | `project_members` | `user_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 17 | `project_skills` | `project_id` | `projects` | `id` | 1 | 0..N | Hayır | Hayır |
| 18 | `project_skills` | `skill_id` | `skills` | `id` | 1 | 0..N | Hayır | Hayır |
| 19 | `projects` | `created_by` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 20 | `projects` | `opportunity_id` | `opportunities` | `id` | 0..1 | 0..N | Evet | Hayır |
| 21 | `recommendation_profiles` | `user_id` | `users` | `id` | 1 | 0..1 | Hayır | Evet |
| 22 | `research_resources` | `created_by` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 23 | `research_resources` | `project_id` | `projects` | `id` | 1 | 0..N | Hayır | Hayır |
| 24 | `tasks` | `project_id, assignee_id` | `project_members` | `project_id, user_id` | 0..1 | 0..N | Evet | Hayır |
| 25 | `tasks` | `project_id, milestone_id` | `milestones` | `project_id, id` | 0..1 | 0..N | Evet | Hayır |
| 26 | `tasks` | `project_id` | `projects` | `id` | 1 | 0..N | Hayır | Hayır |
| 27 | `user_roles` | `role_id` | `roles` | `id` | 1 | 0..N | Hayır | Hayır |
| 28 | `user_roles` | `user_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |
| 29 | `user_skills` | `skill_id` | `skills` | `id` | 1 | 0..N | Hayır | Hayır |
| 30 | `user_skills` | `user_id` | `users` | `id` | 1 | 0..N | Hayır | Hayır |

## Özel şema (20 `public` alan tablosuna dahil değildir)

| Tablo | FK sütunları | Üst tablo | Üst kardinalite | Alt kardinalite |
| --- | --- | --- | --- | --- |
| `rh_private.recommendation_consent_events` | `user_id` | `users` | 1 | 0..N |
