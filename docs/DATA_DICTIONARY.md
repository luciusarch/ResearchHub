# Uygulanan veri sözlüğü

PostgreSQL 18.6 ve Alembic `0008_currency_codes` çıktısıyla karşılaştırılan RH-003 sözleşmesi. `GENERATED ALWAYS` hücreleri `GENERATED ALWAYS AS IDENTITY` davranışını gösterir. Diğer alanların veritabanı varsayılanı yoktur. Zamanlar `timestamp with time zone` olarak saklanır. Tüm FK’ler silmede RESTRICT, güncellemede NO ACTION kullanır. Bileşik FK’ler MATCH SIMPLE davranışını izler. 30 FK, 6 UNIQUE ve 29 CHECK’in adları ve SQL tanımları [katalog çıktısında](evidence/RH-003/catalog.txt) yer alır.

| Tablo | İş amacı |
|---|---|
| roles | Küresel rol kataloğu. |
| users | Kullanıcı hesabı ve özel iletişim bilgileri. Parola özetine erişim kimlik doğrulama kapsamında kısıtlanacaktır. |
| user_roles | Hesap ile küresel rol arasındaki çoktan çoğa bağlantı. |
| skills | Kontrollü beceri kataloğu. |
| user_skills | Hesabın beceri düzeyi. |
| opportunities | Koordinatörün çağrısı, başvuru penceresi ve ekip kapasitesi. |
| projects | Tek fırsata bağlı veya bağımsız proje. |
| project_members | Üyelik ve proje rolü. Aktif satırda bitiş zamanı NULL olur. |
| project_skills | Projenin beceri düzeyi ve kişi sayısı gereksinimi. |
| project_advisors | Danışmanın proje kapsamı. Aktif atamada bitiş zamanı NULL olur. |
| milestones | Proje kilometre taşları. |
| tasks | Proje görevi, isteğe bağlı proje içi kilometre taşı ve atanan üye. |
| research_resources | Projede kullanılan DOI veya URL tabanlı kaynak. |
| mentor_sessions | Mevcut proje danışmanı atamasına bağlı görüşme ve isteğe bağlı geri bildirim. |
| budgets | Proje başına isteğe bağlı tek bütçe tahsisi ve para birimi. |
| expenses | Bir bütçeye bağlı talep ve karar kaydı. Para birimi bütçeden okunur. |
| applications | Projenin kendi fırsatına tekil başvurusu. |
| application_evaluations | Değerlendirici başına taslak veya yayımlanmış değerlendirme. |
| audit_logs | Sistem veya kullanıcı olayı. Varlık türü ve kimliği polimorfiktir. |
| recommendation_profiles | Açık rızaya dayalı 1:0..1 profil temeli. RH-003 kurulumunda boştur. |

E-posta ve DOI tekilliği `lower(btrim(değer))` ifadesini kullanır. Uçlardaki U+0020 boşluklar kaldırılır ve veritabanı karşılaştırma düzenine göre küçük harfe dönüştürülür. Özgün değer saklanır. DOI alanına DOI kimliği, URL alanına bağlantı yazılır. Normalizasyon DOI URL önekini dönüştürmez. Bir projede birden fazla NULL DOI ve farklı projelerde aynı DOI geçerlidir.

## `roles`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `code` | `text` | Hayır | — |

- `pk_roles`. `PRIMARY KEY (id)`.
- `uq_roles_code`. `UNIQUE (code)`.

## `users`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `email` | `text` | Hayır | — |
| `phone` | `text` | Evet | — |
| `display_name` | `text` | Hayır | — |
| `password_hash` | `text` | Hayır | — |
| `is_active` | `boolean` | Hayır | — |
| `created_at` | `timestamp with time zone` | Hayır | — |

- CHECK `ck_users_email_nonblank`. Boş veya yalnız U+0020 boşluk içeren e-posta reddedilir.
- `pk_users`. `PRIMARY KEY (id)`.
- Tekil ifade indeksi `ux_users_email_normalized`. `(lower(btrim(email)))`.

## `user_roles`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `user_id` | `bigint` | Hayır | — |
| `role_id` | `bigint` | Hayır | — |

- `fk_user_roles_role_id_roles`. `FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE RESTRICT`.
- `fk_user_roles_user_id_users`. `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_user_roles`. `PRIMARY KEY (user_id, role_id)`.

## `skills`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `code` | `text` | Hayır | — |
| `label` | `text` | Hayır | — |

- `pk_skills`. `PRIMARY KEY (id)`.
- `uq_skills_code`. `UNIQUE (code)`.

## `user_skills`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `user_id` | `bigint` | Hayır | — |
| `skill_id` | `bigint` | Hayır | — |
| `proficiency` | `integer` | Hayır | — |

- CHECK `ck_user_skills_proficiency`. `CHECK (((proficiency >= 1) AND (proficiency <= 5)))`.
- `fk_user_skills_skill_id_skills`. `FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE RESTRICT`.
- `fk_user_skills_user_id_users`. `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_user_skills`. `PRIMARY KEY (user_id, skill_id)`.

## `opportunities`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `coordinator_id` | `bigint` | Hayır | — |
| `title` | `text` | Hayır | — |
| `organizer` | `text` | Hayır | — |
| `category` | `text` | Hayır | — |
| `eligibility_text` | `text` | Hayır | — |
| `opens_at` | `timestamp with time zone` | Hayır | — |
| `closes_at` | `timestamp with time zone` | Hayır | — |
| `status` | `text` | Hayır | — |
| `max_team_size` | `integer` | Hayır | — |

- CHECK `ck_opportunities_max_team_size`. `CHECK ((max_team_size > 0))`.
- CHECK `ck_opportunities_status`. `status` değerleri `draft`, `open`, `closed`.
- CHECK `ck_opportunities_window`. Kapanış açılıştan sonra olmalıdır.
- `fk_opportunities_coordinator_id_users`. `FOREIGN KEY (coordinator_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_opportunities`. `PRIMARY KEY (id)`.

## `projects`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `opportunity_id` | `bigint` | Evet | — |
| `created_by` | `bigint` | Hayır | — |
| `title` | `text` | Hayır | — |
| `summary` | `text` | Hayır | — |
| `starts_at` | `timestamp with time zone` | Hayır | — |
| `target_end_at` | `timestamp with time zone` | Evet | — |
| `status` | `text` | Hayır | — |
| `independent_team_limit` | `integer` | Evet | — |
| `created_at` | `timestamp with time zone` | Hayır | — |

- CHECK `ck_projects_date_order`. Hedef bitiş verildiyse başlangıca eşit veya sonradır.
- CHECK `ck_projects_status`. `status` değerleri `planning`, `active`, `completed`, `archived`.
- CHECK `ck_projects_team_limit`. Bağımsız proje için limit zorunlu ve pozitiftir. Fırsata bağlı projede limit NULL olur.
- `fk_projects_created_by_users`. `FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT`.
- `fk_projects_opportunity_id_opportunities`. `FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) ON DELETE RESTRICT`.
- `pk_projects`. `PRIMARY KEY (id)`.
- `uq_projects_id_opportunity_id`. `UNIQUE (id, opportunity_id)`.

## `project_members`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `project_id` | `bigint` | Hayır | — |
| `user_id` | `bigint` | Hayır | — |
| `member_role` | `text` | Hayır | — |
| `joined_at` | `timestamp with time zone` | Hayır | — |
| `ended_at` | `timestamp with time zone` | Evet | — |

- CHECK `ck_project_members_member_role`. `member_role` değerleri `leader`, `member`.
- `fk_project_members_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `fk_project_members_user_id_users`. `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_project_members`. `PRIMARY KEY (project_id, user_id)`.

## `project_skills`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `project_id` | `bigint` | Hayır | — |
| `skill_id` | `bigint` | Hayır | — |
| `required_level` | `integer` | Hayır | — |
| `required_count` | `integer` | Hayır | — |

- CHECK `ck_project_skills_required_count`. `CHECK ((required_count > 0))`.
- CHECK `ck_project_skills_required_level`. `CHECK (((required_level >= 1) AND (required_level <= 5)))`.
- `fk_project_skills_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `fk_project_skills_skill_id_skills`. `FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE RESTRICT`.
- `pk_project_skills`. `PRIMARY KEY (project_id, skill_id)`.

## `project_advisors`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `project_id` | `bigint` | Hayır | — |
| `advisor_id` | `bigint` | Hayır | — |
| `assigned_at` | `timestamp with time zone` | Hayır | — |
| `ended_at` | `timestamp with time zone` | Evet | — |

- `fk_project_advisors_advisor_id_users`. `FOREIGN KEY (advisor_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `fk_project_advisors_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `pk_project_advisors`. `PRIMARY KEY (project_id, advisor_id)`.

## `milestones`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `project_id` | `bigint` | Hayır | — |
| `title` | `text` | Hayır | — |
| `due_at` | `timestamp with time zone` | Hayır | — |
| `status` | `text` | Hayır | — |

- CHECK `ck_milestones_status`. `status` değerleri `open`, `done`, `cancelled`.
- `fk_milestones_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `pk_milestones`. `PRIMARY KEY (id)`.
- `uq_milestones_project_id_id`. `UNIQUE (project_id, id)`.

## `tasks`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `project_id` | `bigint` | Hayır | — |
| `milestone_id` | `bigint` | Evet | — |
| `assignee_id` | `bigint` | Evet | — |
| `title` | `text` | Hayır | — |
| `priority` | `text` | Hayır | — |
| `status` | `text` | Hayır | — |
| `due_at` | `timestamp with time zone` | Evet | — |
| `completed_at` | `timestamp with time zone` | Evet | — |
| `updated_at` | `timestamp with time zone` | Hayır | — |

- CHECK `ck_tasks_priority`. `priority` değerleri `low`, `normal`, `high`.
- CHECK `ck_tasks_status`. `status` değerleri `todo`, `in_progress`, `review`, `done`, `cancelled`, `archived`.
- `fk_tasks_project_id_assignee_id_project_members`. `FOREIGN KEY (project_id, assignee_id) REFERENCES project_members(project_id, user_id) ON DELETE RESTRICT`.
- `fk_tasks_project_id_milestone_id_milestones`. `FOREIGN KEY (project_id, milestone_id) REFERENCES milestones(project_id, id) ON DELETE RESTRICT`.
- `fk_tasks_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `pk_tasks`. `PRIMARY KEY (id)`.

## `research_resources`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `project_id` | `bigint` | Hayır | — |
| `title` | `text` | Hayır | — |
| `doi` | `text` | Evet | — |
| `url` | `text` | Evet | — |
| `notes` | `text` | Evet | — |
| `created_by` | `bigint` | Hayır | — |
| `edit_version` | `bigint` | Hayır | 1 (RH-020 L1) |

- CHECK `ck_research_resources_doi_nonblank`. DOI verildiyse boş veya yalnız U+0020 boşluk içeremez.
- CHECK `ck_research_resources_locator`. DOI veya kırpılınca boş kalmayan URL gerekir.
- `fk_research_resources_created_by_users`. `FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE RESTRICT`.
- `fk_research_resources_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `pk_research_resources`. `PRIMARY KEY (id)`.
- Tekil ifade indeksi `ux_research_resources_project_doi_normalized`. `(project_id, lower(btrim(doi)))`.
- RH-020 L1 kaynak kimliğini, proje kimliğini, oluşturucuyu ve özgün DOI değerini korur. Başarılı düzenleme `edit_version` değerini bir artırır. [Komut sözleşmesi](LIBRARY_MENTOR.md)

## `mentor_sessions`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `project_id` | `bigint` | Hayır | — |
| `advisor_id` | `bigint` | Hayır | — |
| `scheduled_at` | `timestamp with time zone` | Hayır | — |
| `status` | `text` | Hayır | — |
| `feedback` | `text` | Evet | — |
| `session_version` | `bigint` | Hayır | 1 (RH-020 L2) |
| `changed_at` | `timestamp with time zone` | Evet | Tetikleyici (RH-020 L2) |

- CHECK `ck_mentor_sessions_status`. `status` değerleri `scheduled`, `completed`, `cancelled`.
- `fk_mentor_sessions_project_id_advisor_id_project_advisors`. `FOREIGN KEY (project_id, advisor_id) REFERENCES project_advisors(project_id, advisor_id) ON DELETE RESTRICT`.
- `pk_mentor_sessions`. `PRIMARY KEY (id)`.
- L2 komutları planlanmış oturumun mevcut sürümünü doğrular. `changed_at` son yazımın sunucu zamanıdır. [Komut sözleşmesi](LIBRARY_MENTOR.md)

## `budgets`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `project_id` | `bigint` | Hayır | — |
| `allocated_amount` | `numeric(14,2)` | Hayır | — |
| `currency` | `text` | Hayır | — |

- CHECK `ck_budgets_allocated_amount`. Tahsis sonlu ve sıfıra eşit veya büyüktür.
- CHECK `ck_budgets_currency_iso4217`. 2026-01-01 tarihli ISO 4217 List One anlık görüntüsündeki 178 büyük harfli koda izin verir.
- `fk_budgets_project_id_projects`. `FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT`.
- `pk_budgets`. `PRIMARY KEY (id)`.
- `uq_budgets_project_id`. `UNIQUE (project_id)`.

## `expenses`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `budget_id` | `bigint` | Hayır | — |
| `requester_id` | `bigint` | Hayır | — |
| `decided_by` | `bigint` | Evet | — |
| `category` | `text` | Hayır | — |
| `amount` | `numeric(14,2)` | Hayır | — |
| `status` | `text` | Hayır | — |
| `submitted_at` | `timestamp with time zone` | Hayır | — |
| `decided_at` | `timestamp with time zone` | Evet | — |

- CHECK `ck_expenses_amount`. Tutar sonlu ve pozitiftir.
- CHECK `ck_expenses_decision_pair`. Karar aktörü ve zamanı birlikte NULL veya birlikte doludur.
- CHECK `ck_expenses_decision_status`. Bekleyen giderin karar alanları boştur. Onay ve ret karar gerektirir. İptalde iki seçenek de geçerlidir.
- CHECK `ck_expenses_decision_time`. Karar verildiyse zamanı gönderimden önce olamaz.
- CHECK `ck_expenses_status`. `status` değerleri `pending`, `approved`, `rejected`, `cancelled`.
- `fk_expenses_budget_id_budgets`. `FOREIGN KEY (budget_id) REFERENCES budgets(id) ON DELETE RESTRICT`.
- `fk_expenses_decided_by_users`. `FOREIGN KEY (decided_by) REFERENCES users(id) ON DELETE RESTRICT`.
- `fk_expenses_requester_id_users`. `FOREIGN KEY (requester_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_expenses`. `PRIMARY KEY (id)`.

## `applications`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `project_id` | `bigint` | Hayır | — |
| `opportunity_id` | `bigint` | Hayır | — |
| `submitted_by` | `bigint` | Hayır | — |
| `submitted_at` | `timestamp with time zone` | Hayır | — |
| `status` | `text` | Hayır | — |

- CHECK `ck_applications_status`. `status` değerleri `submitted`, `under_review`, `accepted`, `rejected`, `withdrawn`.
- `fk_applications_project_id_opportunity_id_projects`. `FOREIGN KEY (project_id, opportunity_id) REFERENCES projects(id, opportunity_id) ON DELETE RESTRICT`.
- `fk_applications_submitted_by_users`. `FOREIGN KEY (submitted_by) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_applications`. `PRIMARY KEY (id)`.
- `uq_applications_project_id_opportunity_id`. `UNIQUE (project_id, opportunity_id)`.

## `application_evaluations`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `application_id` | `bigint` | Hayır | — |
| `evaluator_id` | `bigint` | Hayır | — |
| `score` | `numeric(5,2)` | Evet | — |
| `feedback` | `text` | Evet | — |
| `published_at` | `timestamp with time zone` | Evet | — |

- CHECK `ck_application_evaluations_publication`. Yayımlama zamanı verilmişse puan zorunludur. Geri bildirim isteğe bağlıdır.
- CHECK `ck_application_evaluations_score`. Puan verildiyse 0–100 aralığındadır.
- `fk_application_evaluations_application_id_applications`. `FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE RESTRICT`.
- `fk_application_evaluations_evaluator_id_users`. `FOREIGN KEY (evaluator_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_application_evaluations`. `PRIMARY KEY (application_id, evaluator_id)`.

## `audit_logs`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `id` | `bigint` | Hayır | GENERATED ALWAYS |
| `actor_id` | `bigint` | Evet | — |
| `action` | `text` | Hayır | — |
| `entity_type` | `text` | Hayır | — |
| `entity_id` | `bigint` | Hayır | — |
| `occurred_at` | `timestamp with time zone` | Hayır | — |
| `old_data` | `jsonb` | Evet | — |
| `new_data` | `jsonb` | Evet | — |

- `fk_audit_logs_actor_id_users`. `FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_audit_logs`. `PRIMARY KEY (id)`.

## `recommendation_profiles`

| Alan | PostgreSQL tipi | NULL | Varsayılan veya identity |
|---|---|---|---|
| `user_id` | `bigint` | Hayır | — |
| `availability_hours` | `numeric` | Evet | — |
| `interest_category` | `text` | Evet | — |
| `experience_count` | `integer` | Evet | — |

- CHECK `ck_recommendation_profiles_availability_hours`. Beyan edilen süre verilmişse sonlu ve negatif değildir.
- CHECK `ck_recommendation_profiles_experience_count`. Beyan edilen deneyim sayısı verilmişse negatif değildir.
- `fk_recommendation_profiles_user_id_users`. `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT`.
- `pk_recommendation_profiles`. `PRIMARY KEY (user_id)`.

## Uygulama kararları

Para birimi listesi [iso4217 1.16.20260101 kaynak arşivindeki](https://pypi.org/project/iso4217/1.16.20260101/) SIX List One XML kopyasından alındı. Alembic revizyonu kodları sabitler. Gelecekteki liste değişiklikleri mevcut kayıtlar dikkate alınarak yeni migration ile uygulanır.

Üyelik FK’si, görev atamasını aynı projedeki üyelik satırına bağlar. RH-004, devam eden görev için aktif üyelik ve planlı görüşme için aktif danışman ataması arar. Dört ek CHECK, üyelik ve danışmanlık tarih aralıklarını, görev tamamlanma alanını ve onaylayan ile masraf sahibinin ayrılmasını denetler. `ux_project_members_active_leader` kısmi UNIQUE indeksi proje başına en fazla bir aktif lideri destekler. [Yaşam döngüsü ve işlem kuralları](DATA_INTEGRITY.md)

Profilde saat kesirli olabilir, deneyim adedi tam sayıdır. Deneyim, sistem dışına ilişkin beyandır. İlgi kategorisinin onaylı değer listesi ve rıza iş akışı Katman 2’ye bırakılmıştır. Denetim aktörü NULL olduğunda sistem olayı anlaşılır. JSONB alan izin listesi ve denetim yazma yetkisi RH-010 kapsamındadır.

## RH-019 açık rıza uzantısı

`recommendation_profiles` 0023 sonrasında `consent_granted_at` ve `consent_withdrawn_at` (`timestamptz`) ile `consent_version` (`integer`) alanlarını taşır. Alanlar nullable ve varsayılansızdır. `ck_recommendation_profiles_consent_state` üç NULL veya sonlu veriliş, pozitif sürüm ve verilişten önce olmayan isteğe bağlı sonlu geri çekilme ister. Özel `rh_private.recommendation_consent_events` erişimi ürün alan tablolarından ayrıdır. Beş sütunlu olay geçmişi sürümü ve anı saklar. [Rıza ve skorlama](TEAM_RECOMMENDATION.md)
