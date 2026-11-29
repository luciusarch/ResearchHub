# Önerilen veri sözlüğü

Aksi belirtilmedikçe tekli `id` ve ilişkisel kimlikler bigint, zaman damgaları timestamptz, para değerleri numeric(14,2), metinler text, durumlar CHECK ile sınırlı metin, bayraklar boolean, puanlar numeric(5,2) olarak tasarlanır. `?` NULL kabulünü gösterir. Aşağıdaki PK bileşenleri ve diğer alanlar NOT NULL'dır. Para birimi ISO 4217 kodu olarak doğrulanır.

| Tablo | Alanlar | Anahtarlar, kurallar ve veri kapsamı |
|---|---|---|
| roles | id, code | PK id, UNIQUE code. Küresel rol kataloğu |
| users | id, email, phone?, display_name, password_hash, is_active, created_at | PK id, normalize e-posta UNIQUE. İletişim özel, hash yalnız kimlik doğrulama sınırında |
| user_roles | user_id, role_id | PK çift, FK users ve roles |
| skills | id, code, label | PK id, UNIQUE code. Kontrollü beceri sözlüğü |
| user_skills | user_id, skill_id, proficiency | PK çift, FK users ve skills, 1–5 |
| opportunities | id, coordinator_id, title, organizer, category, eligibility_text, opens_at, closes_at, status, max_team_size | PK id, FK users, zaman CHECK, kapasite pozitif. draft/open/closed |
| projects | id, opportunity_id?, created_by, title, summary, starts_at, target_end_at?, status, independent_team_limit?, created_at | PK id, FK opportunities ve users, UNIQUE (id, opportunity_id). Bağımsız projede pozitif yerel limit zorunlu, bağlı projede NULL. planning/active/completed/archived, target_end_at >= starts_at |
| project_members | project_id, user_id, member_role, joined_at, ended_at? | PK çift, FK projects ve users. leader/member, aktiflik ended_at IS NULL, tekrar katılım aynı satırı etkinleştirir ve olay kaydedilir |
| project_skills | project_id, skill_id, required_level, required_count | PK çift, FK projects ve skills, 1–5 ve pozitif kişi sayısı |
| project_advisors | project_id, advisor_id, assigned_at, ended_at? | PK çift, FK projects ve users, aktif atama için ended_at NULL |
| milestones | id, project_id, title, due_at, status | PK id, FK projects, UNIQUE (project_id,id). open/done/cancelled |
| tasks | id, project_id, milestone_id?, assignee_id?, title, priority, status, due_at?, completed_at?, updated_at | PK id, FK projects, çift FK (project_id,milestone_id) ve (project_id,assignee_id). todo/in_progress/review/done/cancelled/archived, low/normal/high |
| research_resources | id, project_id, title, doi?, url?, notes?, created_by | PK id, FK projects ve users, proje içinde normalize DOI UNIQUE, DOI veya URL zorunlu |
| mentor_sessions | id, project_id, advisor_id, scheduled_at, status, feedback? | PK id, FK (project_id,advisor_id) project_advisors, scheduled/completed/cancelled, geri bildirim görünürlük kapsamında |
| budgets | id, project_id, allocated_amount, currency | PK id, UNIQUE project_id, FK projects, negatif tahsis engellenir |
| expenses | id, budget_id, requester_id, decided_by?, category, amount, status, submitted_at, decided_at? | PK id, FK budgets ve users, pozitif tutar ve karar alanları tutarlılık CHECK. pending/approved/rejected/cancelled, bütçe para birimini devralır |
| applications | id, project_id, opportunity_id, submitted_by, submitted_at, status | PK id, FK proje/fırsat çifti ve users, UNIQUE (project_id,opportunity_id). submitted/under_review/accepted/rejected/withdrawn |
| application_evaluations | application_id, evaluator_id, score?, feedback?, published_at? | PK çift, FK applications ve users, 0–100 puan, yayımlama için puan zorunlu |
| audit_logs | id, actor_id?, action, entity_type, entity_id, occurred_at, old_data?, new_data? | PK id, FK users, JSONB old/new alanları izin listesine tabi, NULL aktör sistem olayı |
| recommendation_profiles | user_id, availability_hours?, interest_category?, experience_count? | PK/FK users, satır açık rıza ile var olur, sayılar negatif olamaz, kategori kontrollü |

Profil deneyim sayısı kullanıcının sistem dışı deneyimine ilişkin beyanıdır. Uygulama doğrulaması bu alanı ResearchHub projelerinin sayısı olarak yorumlamaz.
