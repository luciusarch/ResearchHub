Önemli Not: Bu raporda sunulan PostgreSQL 18 ilişkisel veri tabanı mimarisi, tablo tanımları, kısıt (constraint) önerileri ve Mermaid ER diyagramı taslağı henüz fiziksel veri tabanı ortamında uygulanmamış (DDL çalıştırılmamış) ve iş yükü/entegrasyon testlerinden geçirilmemiştir. Tasarım; proje vizyonu, akademik gereksinimler ve teknik dokümantasyondan elde edilen bulgulara dayanan bir kavramsal ve mantıksal mimari önerisidir.

---

## 1. Sistemde Bulunması Gereken Temel Varlıklar

* Kaynak Bulgusu: ResearchHub vizyon belgesi sistemin 11 temel modülden oluştuğunu (Dashboard, Opportunity Center, Smart Team Builder, Project Workspace, Research Library, Mentor Center, Budget Management, Application Center, Analytics Center, Database Observatory ve Administration) 1-10 ve ders yönergesinin en az 6 varlık ile Üçüncü Normal Form (3NF) uyumlu bir ER modeli gerektirdiğini belirtmektedir 11-13. İlişkisel modelleme kurallarına göre her varlık bir tabloya dönüşür ve çoktan-çoğa (M:N) ilişkiler ara bağlantı tabloları ile temsil edilir 14-16.

* Tasarım Önerisi: Gereksiz tablo oluşturmadan tüm 11 modülü 3NF düzeyinde destekleyen 16 temel varlık (tablo) önerilmektedir: 1. roles (Sistem rolleri) 2. users (Kullanıcı profilleri ve kimlik bilgileri) 3. skills (Teknik ve akademik yetkinlik sözlüğü) 4. user_skills (Kullanıcı–yetkinlik ara tablosu) 5. opportunities (Yarışma ve hibe çağrıları) 6. projects (Araştırma ve yarışma projeleri) 7. project_skills (Proje–gerekli yetkinlik ara tablosu) 8. project_members (Proje–ekip üyesi ara tablosu) 9. milestones (Proje kilometre taşları) 10. tasks (Kanban görevleri) 11. research_resources (Akademik makale, DOI ve araştırma notları) 12. mentor_sessions (Danışmanlık görüşmeleri ve geri bildirimler) 13. budgets (Proje bütçe tanımları) 14. expenses (Harcama kayıtları ve onay akışı) 15. applications (Proje–çağrı yarışma başvuruları ve değerlendirmeler) 16. audit_logs (Denetim ve değişiklik geçmişi kayıtları) (Not: Dashboard, Analytics Center ve Database Observatory modülleri yeni fiziksel tablolar yerine bu 16 tablo üzerine kurulan View, UDF ve pg_catalog sorgularıyla beslenir; böylece veri tekrarı önlenir.)

---

## 2. Varlıkların Alanları, PostgreSQL Veri Tipleri ve Tablo Spesifikasyonları

* Kaynak Bulgusu: PostgreSQL 18 dokümantasyonu; tam sayılar için integer/bigint/smallint, kesin parasal/ondalıklı değerler için numeric(p,s), değişken uzunluklu metinler için text ve varchar(n), mantıksal değerler için boolean, tarih/saat için date ve timestamptz (timestamp with time zone), evrensel tekil kimlikler için uuid ve ikili JSON verileri için jsonb tiplerini sunmaktadır 17.

* Tasarım Önerisi: Aşağıda her tablo için istenen tüm teknik özellikler (alanlar, veri tipleri, PK, FK, constraint önerileri, ilişkiler ve kullanıldığı modüller) tanımlanmıştır:

### 2.1. roles
* Açıklama: Sistem genelindeki RBAC rollerini (admin, coordinator, team_leader, mentor, student_researcher, community_rep) tutar.
* Alanlar ve Veri Tipleri: role_id (smallint, Zorunlu), role_name (varchar(50), Zorunlu), description (text, İsteğe Bağlı).
* Primary Key: PK (role_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: Yok.
* Constraint Önerileri: UNIQUE (role_name), CHECK (char_length(trim(role_name)) > 0).
* İlişkiler: users ile 1:N (Bir rol birden fazla kullanıcıya atanabilir).
* Kullanıldığı Modüller: Administration, Database Observatory.

### 2.2. users
* Açıklama: Öğrenciler, akademisyenler, mentörler, koordinatörler ve sistem yöneticilerinin temel kimlik ve profil bilgilerini saklar.
* Alanlar ve Veri Tipleri: user_id (bigint, Zorunlu), role_id (smallint, Zorunlu), full_name (varchar(120), Zorunlu), email (varchar(255), Zorunlu), password_hash (text, Zorunlu), phone (varchar(20), İsteğe Bağlı), department (varchar(120), İsteğe Bağlı), bio (text, İsteğe Bağlı), weekly_availability_hours (smallint, Zorunlu, varsayılan 10), is_active (boolean, Zorunlu, varsayılan true), created_at (timestamptz, Zorunlu), updated_at (timestamptz, Zorunlu).
* Primary Key: PK (user_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: role_id REFERENCES roles(role_id) ON UPDATE CASCADE ON DELETE RESTRICT.
* Constraint Önerileri: UNIQUE (email), CHECK (weekly_availability_hours BETWEEN 0 AND 80).
* İlişkiler: roles (N:1), user_skills (1:N), project_members (1:N), projects (lider/mentör olarak 1:N), tasks (1:N), audit_logs (1:N).
* Kullanıldığı Modüller: Administration, Smart Team Builder, Mentor Center, Project Workspace, Dashboard.

### 2.3. skills
* Açıklama: Smart Team Builder ve proje gereksinimleri için standartlaştırılmış teknik/akademik yetkinlik sözlüğüdür.
* Alanlar ve Veri Tipleri: skill_id (integer, Zorunlu), skill_name (varchar(80), Zorunlu), category (varchar(50), Zorunlu).
* Primary Key: PK (skill_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: Yok.
* Constraint Önerileri: UNIQUE (skill_name).
* İlişkiler: user_skills (1:N), project_skills (1:N).
* Kullanıldığı Modüller: Smart Team Builder, Analytics Center.

### 2.4. user_skills (Ara Bağlantı Tablosu)
* Açıklama: Kullanıcıların sahip olduğu becerileri, yeterlilik düzeylerini ve deneyim sürelerini tutar.
* Alanlar ve Veri Tipleri: user_id (bigint, Zorunlu), skill_id (integer, Zorunlu), proficiency_level (smallint, Zorunlu — 1–5 ölçeği), years_experience (numeric(4,1), İsteğe Bağlı, varsayılan 0).
* Primary Key: Bileşik PK (user_id, skill_id).
* Foreign Key: user_id REFERENCES users(user_id) ON DELETE CASCADE, skill_id REFERENCES skills(skill_id) ON DELETE RESTRICT.
* Constraint Önerileri: CHECK (proficiency_level BETWEEN 1 AND 5), CHECK (years_experience >= 0).
* İlişkiler: users ve skills arasındaki M:N ilişkiyi iki 1:N ilişkiye dönüştürür.
* Kullanıldığı Modüller: Smart Team Builder, Analytics Center.

### 2.5. opportunities
* Açıklama: TÜBİTAK, TEKNOFEST, hackathon, ideathon ve vaka analizi yarışma çağrılarını saklar.
* Alanlar ve Veri Tipleri: opportunity_id (bigint, Zorunlu), created_by (bigint, Zorunlu), title (varchar(200), Zorunlu), organizer (varchar(150), Zorunlu), category (varchar(50), Zorunlu), description (text, Zorunlu), start_date (date, Zorunlu), deadline_date (date, Zorunlu), max_team_size (smallint, İsteğe Bağlı), status (varchar(20), Zorunlu, varsayılan 'open'), created_at (timestamptz, Zorunlu).
* Primary Key: PK (opportunity_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: created_by REFERENCES users(user_id) ON DELETE RESTRICT.
* Constraint Önerileri: CHECK (deadline_date >= start_date), CHECK (status IN ('draft', 'open', 'closed', 'archived')), CHECK (max_team_size IS NULL OR max_team_size > 0).
* İlişkiler: users (N:1), applications (1:N).
* Kullanıldığı Modüller: Opportunity Center, Application Center, Dashboard.

### 2.6. projects
* Açıklama: Araştırma veya yarışma projelerinin ana varlığıdır.
* Alanlar ve Veri Tipleri: project_id (bigint, Zorunlu), leader_id (bigint, Zorunlu), mentor_id (bigint, İsteğe Bağlı), title (varchar(200), Zorunlu), summary (text, Zorunlu), status (varchar(20), Zorunlu, varsayılan 'planning'), start_date (date, Zorunlu), target_end_date (date, İsteğe Bağlı), created_at (timestamptz, Zorunlu), updated_at (timestamptz, Zorunlu).
* Primary Key: PK (project_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: leader_id REFERENCES users(user_id) ON DELETE RESTRICT, mentor_id REFERENCES users(user_id) ON DELETE SET NULL.
* Constraint Önerileri: CHECK (target_end_date IS NULL OR target_end_date >= start_date), CHECK (status IN ('planning', 'active', 'submitted', 'completed', 'archived')).
* İlişkiler: project_members (1:N), project_skills (1:N), milestones (1:N), tasks (1:N), research_resources (1:N), mentor_sessions (1:N), budgets (1:1), applications (1:N).
* Kullanıldığı Modüller: Project Workspace, Dashboard, Smart Team Builder, Analytics Center.

### 2.7. project_skills (Ara Bağlantı Tablosu)
* Açıklama: Projelerin ihtiyaç duyduğu teknik/akademik yetkinlikleri ve aranan minimum düzeyi tanımlar.
* Alanlar ve Veri Tipleri: project_id (bigint, Zorunlu), skill_id (integer, Zorunlu), min_proficiency (smallint, Zorunlu, varsayılan 3).
* Primary Key: Bileşik PK (project_id, skill_id).
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE CASCADE, skill_id REFERENCES skills(skill_id) ON DELETE RESTRICT.
* Constraint Önerileri: CHECK (min_proficiency BETWEEN 1 AND 5).
* İlişkiler: projects ve skills arasında M:N ilişki.
* Kullanıldığı Modüller: Smart Team Builder, Project Workspace.

### 2.8. project_members (Ara Bağlantı Tablosu)
* Açıklama: Projeler ile ekip üyeleri arasındaki katılım ilişkisini ve geçmiş üyelikleri tutar.
* Alanlar ve Veri Tipleri: project_id (bigint, Zorunlu), user_id (bigint, Zorunlu), project_role (varchar(60), Zorunlu), joined_at (timestamptz, Zorunlu), left_at (timestamptz, İsteğe Bağlı), is_active (boolean, Zorunlu, varsayılan true).
* Primary Key: Bileşik PK (project_id, user_id).
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE CASCADE, user_id REFERENCES users(user_id) ON DELETE RESTRICT.
* Constraint Önerileri: CHECK (left_at IS NULL OR left_at >= joined_at).
* İlişkiler: projects ve users arasında M:N ilişki.
* Kullanıldığı Modüller: Project Workspace, Smart Team Builder, Dashboard, Analytics Center.

### 2.9. milestones
* Açıklama: Projelerin ana fazlarını ve kritik teslim hedeflerini tanımlar.
* Alanlar ve Veri Tipleri: milestone_id (bigint, Zorunlu), project_id (bigint, Zorunlu), title (varchar(150), Zorunlu), due_date (date, Zorunlu), is_completed (boolean, Zorunlu, varsayılan false).
* Primary Key: PK (milestone_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE CASCADE.
* Constraint Önerileri: UNIQUE (project_id, title).
* İlişkiler: projects (N:1), tasks (1:N).
* Kullanıldığı Modüller: Project Workspace, Dashboard.

### 2.10. tasks
* Açıklama: Kanban panosu görevlerini, öncelikleri, atanan kişileri ve alt görev hiyerarşisini tutar.
* Alanlar ve Veri Tipleri: task_id (bigint, Zorunlu), project_id (bigint, Zorunlu), milestone_id (bigint, İsteğe Bağlı), assignee_id (bigint, İsteğe Bağlı), parent_task_id (bigint, İsteğe Bağlı — özyineli alt görev), title (varchar(200), Zorunlu), description (text, İsteğe Bağlı), kanban_status (varchar(20), Zorunlu, varsayılan 'todo'), priority (smallint, Zorunlu, varsayılan 2), due_date (date, İsteğe Bağlı), completed_at (timestamptz, İsteğe Bağlı), updated_at (timestamptz, Zorunlu).
* Primary Key: PK (task_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE CASCADE, milestone_id REFERENCES milestones(milestone_id) ON DELETE SET NULL, assignee_id REFERENCES users(user_id) ON DELETE SET NULL, parent_task_id REFERENCES tasks(task_id) ON DELETE SET NULL.
* Constraint Önerileri: CHECK (kanban_status IN ('backlog', 'todo', 'in_progress', 'review', 'done')), CHECK (priority BETWEEN 1 AND 4), CHECK (parent_task_id <> task_id).
* İlişkiler: projects (N:1), milestones (N:1), users (N:1), tasks (özyineli 1:N).
* Kullanıldığı Modüller: Project Workspace, Dashboard, Analytics Center.

### 2.11. research_resources
* Açıklama: Projelere eklenen akademik makaleleri, DOI bilgilerini, bağlantıları ve araştırma notlarını saklar.
* Alanlar ve Veri Tipleri: resource_id (bigint, Zorunlu), project_id (bigint, Zorunlu), added_by (bigint, Zorunlu), title (varchar(250), Zorunlu), doi (varchar(100), İsteğe Bağlı), url (text, İsteğe Bağlı), citation_text (text, İsteğe Bağlı), research_notes (text, İsteğe Bağlı), created_at (timestamptz, Zorunlu).
* Primary Key: PK (resource_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE CASCADE, added_by REFERENCES users(user_id) ON DELETE RESTRICT.
* Constraint Önerileri: UNIQUE NULLS NOT DISTINCT (project_id, doi) (veya kısmi unique index: WHERE doi IS NOT NULL), CHECK (doi IS NOT NULL OR url IS NOT NULL OR research_notes IS NOT NULL).
* İlişkiler: projects (N:1), users (N:1).
* Kullanıldığı Modüller: Research Library, Project Workspace.

### 2.12. mentor_sessions
* Açıklama: Akademik danışman/mentör görüşme kayıtlarını ve yapılandırılmış geri bildirimleri tutar.
* Alanlar ve Veri Tipleri: session_id (bigint, Zorunlu), project_id (bigint, Zorunlu), mentor_id (bigint, Zorunlu), session_date (timestamptz, Zorunlu), topic (varchar(200), Zorunlu), feedback_notes (text, İsteğe Bağlı), status (varchar(20), Zorunlu, varsayılan 'scheduled').
* Primary Key: PK (session_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE CASCADE, mentor_id REFERENCES users(user_id) ON DELETE RESTRICT.
* Constraint Önerileri: CHECK (status IN ('scheduled', 'completed', 'cancelled')).
* İlişkiler: projects (N:1), users (N:1).
* Kullanıldığı Modüller: Mentor Center, Project Workspace, Dashboard.

### 2.13. budgets
* Açıklama: Her projenin onaylı toplam bütçe sınırını ve para birimini tutar.
* Alanlar ve Veri Tipleri: budget_id (bigint, Zorunlu), project_id (bigint, Zorunlu), allocated_amount (numeric(12,2), Zorunlu), remaining_amount (numeric(12,2), Zorunlu), currency (char(3), Zorunlu, varsayılan 'TRY'), updated_at (timestamptz, Zorunlu).
* Primary Key: PK (budget_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE RESTRICT.
* Constraint Önerileri: UNIQUE (project_id) (1:1 ilişki sağlar), CHECK (allocated_amount >= 0), CHECK (remaining_amount >= 0 AND remaining_amount <= allocated_amount).
* İlişkiler: projects (1:1), expenses (1:N).
* Kullanıldığı Modüller: Budget Management, Analytics Center, Dashboard.

### 2.14. expenses
* Açıklama: Bütçe kalemleri altındaki harcama taleplerini, kategorilerini ve onay geçmişini yönetir.
* Alanlar ve Veri Tipleri: expense_id (bigint, Zorunlu), budget_id (bigint, Zorunlu), requested_by (bigint, Zorunlu), approved_by (bigint, İsteğe Bağlı), category (varchar(60), Zorunlu), description (text, Zorunlu), amount (numeric(12,2), Zorunlu), approval_status (varchar(20), Zorunlu, varsayılan 'pending'), incurred_at (date, Zorunlu), approved_at (timestamptz, İsteğe Bağlı).
* Primary Key: PK (expense_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: budget_id REFERENCES budgets(budget_id) ON DELETE RESTRICT, requested_by REFERENCES users(user_id) ON DELETE RESTRICT, approved_by REFERENCES users(user_id) ON DELETE SET NULL.
* Constraint Önerileri: CHECK (amount > 0), CHECK (approval_status IN ('pending', 'approved', 'rejected')).
* İlişkiler: budgets (N:1), users (N:1).
* Kullanıldığı Modüller: Budget Management, Analytics Center.

### 2.15. applications (Ara Bağlantı ve Süreç Tablosu)
* Açıklama: Projelerin yarışma çağrılarına yaptığı başvuruları ve koordinatör değerlendirme sonuçlarını tutar.
* Alanlar ve Veri Tipleri: application_id (bigint, Zorunlu), project_id (bigint, Zorunlu), opportunity_id (bigint, Zorunlu), submitted_by (bigint, Zorunlu), evaluator_id (bigint, İsteğe Bağlı), status (varchar(25), Zorunlu, varsayılan 'submitted'), score (numeric(5,2), İsteğe Bağlı), evaluation_notes (text, İsteğe Bağlı), submitted_at (timestamptz, Zorunlu), evaluated_at (timestamptz, İsteğe Bağlı).
* Primary Key: PK (application_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: project_id REFERENCES projects(project_id) ON DELETE RESTRICT, opportunity_id REFERENCES opportunities(opportunity_id) ON DELETE RESTRICT, submitted_by REFERENCES users(user_id) ON DELETE RESTRICT, evaluator_id REFERENCES users(user_id) ON DELETE SET NULL.
* Constraint Önerileri: UNIQUE (project_id, opportunity_id), CHECK (score IS NULL OR (score >= 0 AND score <= 100)), CHECK (status IN ('draft', 'submitted', 'under_review', 'accepted', 'rejected')).
* İlişkiler: projects ve opportunities arasında M:N ilişki.
* Kullanıldığı Modüller: Application Center, Opportunity Center, Analytics Center, Dashboard.

### 2.16. audit_logs
* Açıklama: Kritik tablolardaki INSERT, UPDATE, DELETE ve yetki değişikliklerinin değişmez (immutable) izini tutar.
* Alanlar ve Veri Tipleri: audit_id (bigint, Zorunlu), actor_id (bigint, İsteğe Bağlı), table_name (varchar(64), Zorunlu), record_id (varchar(64), Zorunlu), action_type (varchar(10), Zorunlu), old_data (jsonb, İsteğe Bağlı), new_data (jsonb, İsteğe Bağlı), changed_at (timestamptz, Zorunlu, varsayılan now()).
* Primary Key: PK (audit_id) — GENERATED ALWAYS AS IDENTITY.
* Foreign Key: actor_id REFERENCES users(user_id) ON DELETE SET NULL.
* Constraint Önerileri: CHECK (action_type IN ('INSERT', 'UPDATE', 'DELETE')).
* İlişkiler: users (N:1).
* Kullanıldığı Modüller: Administration, Database Observatory.

---

## 3. Primary Key Stratejileri

* Kaynak Bulgusu: İlişkisel kurama göre her tabloda satırları tekil tanımlayan ve NULL içermeyen bir Primary Key bulunmalıdır 14, 18-20. PostgreSQL'de Primary Key tanımlamak otomatik olarak tekil bir B-Tree indeksi oluşturur ve sütunu NOT NULL yapar 21. Ara bağlantı tablolarında ise katılımcı tabloların yabancı anahtarlarının birleşiminden oluşan bileşik anahtar (composite PK) kullanılabilir 15, 22.

* Tasarım Önerisi: * Ana Varlıklar İçin Yapay Anahtar (Surrogate Key): bigint GENERATED ALWAYS AS IDENTITY (roles gibi küçük sözlük tablolarında smallint) kullanılmalıdır. E-posta veya proje başlığı gibi iş alanları değişebileceği için doğal anahtar yerine 8 baytlık bigint kimlik sütunu B-Tree indeks boyutunu ve JOIN maliyetini optimize eder. * Ara Bağlantı Tabloları İçin Bileşik Anahtar: user_skills (user_id, skill_id), project_skills (project_id, skill_id) ve project_members (project_id, user_id) tablolarında doğrudan bileşik PK kullanılmalıdır. Bu sayede aynı kullanıcının aynı projeye/beceriye ikinci kez eklenmesi ek bir UNIQUE indeks gerektirmeden engellenir. * Süreç Ara Tabloları: applications tablosu dış sistem/API referanslarında tekil kimliğe ihtiyaç duyduğundan surrogate application_id PK + UNIQUE (project_id, opportunity_id) yaklaşımı tercih edilmelidir.

---

## 4. Foreign Key İlişkileri

* Kaynak Bulgusu: Foreign key kısıtları, bir tablodaki değerlerin başka bir tablodaki Primary Key veya Unique kısıtı altındaki geçerli değerlerle eşleşmesini zorunlu kılarak referans bütünlüğünü (referential integrity) korur 23-25. PostgreSQL foreign key oluştururken referans veren sütunda otomatik indeks oluşturmaz; bu nedenle DELETE/UPDATE ve JOIN performansı için referans veren sütunların indekslenmesi önerilir 24.

* Tasarım Önerisi: Tüm ilişkiler açıkça isimlendirilmiş CONSTRAINT fk__ biçiminde tanımlanmalı ve her FK sütunu üzerinde B-Tree indeks oluşturulmalıdır. Ayrıca tasks.parent_task_id alanında PostgreSQL'in desteklediği özyineli (self-referential) foreign key yapısı kullanılarak alt görev hiyerarşisi ek tablo açmadan kurulmalıdır 16, 26.

---

## 5. Bire Bir (1:1), Bire Çok (1:N) ve Çoka Çok (M:N) İlişkiler

* Kaynak Bulgusu: İlişkisel modellerde 1:1 ve 1:N ilişkiler yabancı anahtarlar aracılığıyla, M:N ilişkiler ise her iki varlığın anahtarlarını içeren yeni bir kesişim (junction) ilişkisi oluşturularak modellenir 15, 16.

* Tasarım Önerisi: ResearchHub şemasındaki kardinalite dağılımı şu şekildedir: * Bire Bir (1:1): projects ↔ budgets (budgets.project_id üzerinde UNIQUE NOT NULL kısıtı ile). Maliyet ve bütçe verilerinin ana proje tablosundan ayrılması hem RLS/maskeleme kurallarını sadeleştirir hem de 3NF'yi korur. * Bire Çok (1:N): * roles → users * users → projects (liderlik ve danışmanlık) * projects → milestones, tasks, research_resources, mentor_sessions * milestones → tasks * budgets → expenses * opportunities → applications * tasks → tasks (özyineli 1:N alt görev) * Çoka Çok (M:N): * users ↔ skills (user_skills üzerinden) * projects ↔ skills (project_skills üzerinden) * projects ↔ users (project_members üzerinden) * projects ↔ opportunities (applications üzerinden)

---

## 6. Ara Bağlantı Tablolarının Kullanıldığı Yerler

* Kaynak Bulgusu: Birincil Normal Form (1NF) her sütunun atomik tek bir değer taşımasını gerektirir; tekrarlayan gruplar veya virgülle ayrılmış listeler 1NF'yi bozar 27, 28. M:N ilişkilerin çözülmesi için ara bağlantı tabloları zorunludur 15, 22.

* Tasarım Önerisi: Şemada yalnızca dört noktada ara bağlantı tablosu kullanılmıştır: 1. user_skills: Kullanıcının birden fazla beceriye sahip olabilmesi ve her beceri için proficiency_level tutulabilmesi için. 2. project_skills: Projenin birden fazla yetkinlik araması ve Smart Team Builder eşleştirmesinin 3NF'de yapılabilmesi için. 3. project_members: Bir öğrencinin birden fazla projede, bir projenin birden fazla üyeye sahip olabilmesi ve project_role bilgisinin saklanması için. 4. applications: Bir projenin birden fazla yarışmaya başvurabilmesi ve bir yarışmanın birden fazla proje başvurusu alabilmesi için.

---

## 7. Zorunlu (NOT NULL) ve İsteğe Bağlı (NULL) Alanların Belirlenmesi

* Kaynak Bulgusu: PostgreSQL dokümantasyonu, çoğu veri tabanı tasarımında sütunların büyük çoğunluğunun NOT NULL olarak işaretlenmesini tavsiye eder ve NOT NULL kısıtının CHECK (col IS NOT NULL) yazımına göre daha verimli olduğunu belirtir 29, 30. İsteğe bağlı ilişkilerde ise foreign key sütunları NULL değer alabilir 18, 31.

* Tasarım Önerisi: * Zorunlu (NOT NULL) Alanlar: Tüm PK'lar, ilişkisel sahipliği belirleyen FK'lar (user_id, project_id, budget_id, role_id), durum/kategori bayrakları (status, kanban_status, approval_status), finansal tutarlar (allocated_amount, amount) ve denetim zaman damgaları (created_at). * İsteğe Bağlı (NULL) Alanlar: Henüz atanmamış opsiyonel ilişkiler (projects.mentor_id, tasks.assignee_id, tasks.milestone_id, tasks.parent_task_id, expenses.approved_by, applications.evaluator_id), süreç sonunda dolacak tarih/puan alanları (tasks.completed_at, applications.score, project_members.left_at) ve tamamlayıcı profil/kaynak alanları (users.phone, research_resources.doi).

---

## 8. Silme (ON DELETE) ve Güncelleme (ON UPDATE) Stratejileri

* Kaynak Bulgusu: PostgreSQL'de referans eylemleri beş seçenek sunar: CASCADE, RESTRICT, NO ACTION, SET NULL ve SET DEFAULT 31-33. Dokümantasyon; alt tablo üst varlığın ayrılmaz bir parçasıysa CASCADE, iki tablo bağımsız varlıkları temsil ediyorsa RESTRICT veya NO ACTION, ilişki isteğe bağlıysa SET NULL kullanılmasını önerir 31.

* Tasarım Önerisi: * ON DELETE RESTRICT (Korumacı Strateji): Finansal, hukuki veya akademik izlenebilirliği olan kayıtlarda uygulanır. Örn: Bütçesi/harcaması (budgets, expenses) veya yarışma başvurusu (applications) bulunan bir projects kaydı ya da aktif harcama/görev/başvuru sahibi users kaydı doğrudan silinemez (yerine is_active = false / status = 'archived' ile mantıksal arşivleme yapılır). * ON DELETE CASCADE (Bağımlı Bileşen Stratejisi): Yalnızca üst varlık olmadan anlamsız olan alt bileşenlerde (milestones, tasks, research_resources, mentor_sessions, project_skills, user_skills) kullanılır. * ON DELETE SET NULL (İsteğe Bağlı Referans Stratejisi): tasks.assignee_id, tasks.milestone_id, projects.mentor_id ve audit_logs.actor_id alanlarında uygulanır; böylece bir kullanıcı veya kilometre taşı kaldırılsa bile geçmiş görev/denetim kayıtları kaybolmaz. * ON UPDATE CASCADE: Kimlik (surrogate PK) sütunlarının güncellenmemesi esas olsa da roles.role_id gibi küçük referans tablolarında ON UPDATE CASCADE güvenli tutarlılık sağlar.

---

## 9. Geçmiş Kayıtların Korunması

* Kaynak Bulgusu: Veri bütünlüğü ve denetlenebilirlik gereksinimleri doğrultusunda kritik varlıkların silinmesi yerine tarihsel durumlarının izlenmesi ve değişikliklerin kayıt altına alınması gerekmektedir 12, 34.

* Tasarım Önerisi: ResearchHub'da geçmiş kayıtlar üç katmanlı bir stratejiyle korunur: 1. Yumuşak Silme / Arşivleme (Soft Delete & Archiving): users.is_active, project_members.is_active + left_at ve projects.status = 'archived' / opportunities.status = 'archived' alanları sayesinde projeden ayrılan üyeler veya kapanan çağrılar fiziksel olarak silinmez; geçmiş raporlarda ve Analytics Center'da görünür kalır. 2. Durum ve Zaman Damgası İzleme: tasks.completed_at, expenses.approved_at, applications.evaluated_at alanları süreç adımlarının ne zaman tamamlandığını korur. 3. Trigger Tabanlı Değişiklik Arşivi: Bütçe, harcama, başvuru ve rol değişiklikleri audit_logs tablosuna eski/yeni anlık görüntü (old_data, new_data) olarak yazılır.

---

## 10. Audit Log (Denetim Kaydı) Yapısı

* Kaynak Bulgusu: Veri tabanı güvenliği literatürü; kritik tablolardaki DML işlemlerinin (INSERT, UPDATE, DELETE), yetki değişikliklerinin (GRANT/REVOKE ve rol atamaları) ve hassas verilere erişimin denetim kayıtlarında tutulması gerektiğini vurgular 34. PostgreSQL'de bu işlem PL/pgSQL ile yazılmış AFTER INSERT OR UPDATE OR DELETE tetikleyicileri (triggers) ile gerçekleştirilir 35, 36.

* Tasarım Önerisi: audit_logs tablosu şu yapıda tasarlanmalıdır: * Kayıt Kapsamı: users (rol/aktiflik değişimi), budgets, expenses (harcama onayları), applications (başvuru ve puanlama) ve projects (lider/durum değişimi). * Mekanizma: Ortak bir PL/pgSQL trigger fonksiyonu (fn_write_audit_log()) TG_TABLE_NAME, TG_OP (INSERT/UPDATE/DELETE), to_jsonb(OLD) ve to_jsonb(NEW) değerlerini yakalar; uygulama katmanının oturum bağlamında set ettiği current_setting('app.current_user_id', true) bilgisini actor_id alanına yazar. * Güvenlik: audit_logs tablosunda normal uygulama rollerine UPDATE ve DELETE yetkisi REVOKE edilerek yalnızca INSERT (trigger üzerinden) ve admin rolü için SELECT izni bırakılır 37, 38.

---

## 11. Proje, Ekip, Görev ve Yarışma Başvurusu İlişkilerinin Modellenmesi

* Tasarım Önerisi: Bu dört çekirdek kavram arasındaki ilişki ağı yıldız/omurga biçiminde projects tablosu etrafında toplanır: * Proje ↔ Ekip (project_members): projects ile users arasında M:N ilişki kurar; ayrıca projects.leader_id ile projenin birincil sorumlusu doğrudan belirtilir. * Proje ↔ Kilometre Taşı ↔ Görev (milestones & tasks): Bir proje birden çok kilometre taşına (1:N), her kilometre taşı birden çok göreve (1:N) sahiptir. Görevler doğrudan projects tablosuna da bağlıdır; böylece kilometre taşına atanmamış serbest Kanban görevleri de (milestone_id IS NULL) desteklenir. tasks.assignee_id görevi ekip üyesine bağlar. * Proje ↔ Yarışma Başvurusu ↔ Çağrı (applications & opportunities): Bir proje birden fazla çağrıya başvurabilir, ancak UNIQUE (project_id, opportunity_id) kısıtı ile aynı çağrıya mükerrer başvuru önlenir. Başvuru kaydı hem gönderen lideri (submitted_by) hem de değerlendiren koordinatörü (evaluator_id) tutar.

---

## 12. Akademik Kaynaklar, Bütçeler ve Danışman Geri Bildirimlerinin Modellenmesi

* Tasarım Önerisi: * Akademik Kaynaklar (research_resources): Her kaynak project_id ile projeye ve added_by ile ekleyen kullanıcıya bağlanır. Aynı makalenin (DOI) aynı projeye iki kez eklenmesi kısmi tekil indeks (CREATE UNIQUE INDEX uq_project_doi ON research_resources(project_id, doi) WHERE doi IS NOT NULL) ile önlenir. * Bütçeler (budgets & expenses): budgets tablosu projects ile 1:1 ilişkilidir. Her harcama talebi expenses tablosunda budget_id altında tutulur. Harcama onaylandığında stored procedure (sp_approve_expense) atomik transaction içinde budgets.remaining_amount değerini düşer; kalan bütçe negatife düşecekse CHECK (remaining_amount >= 0) ihlali veya prosedür kontrolüyle ROLLBACK tetiklenir. * Danışman Geri Bildirimleri (mentor_sessions): Proje düzeyinde atanan ana danışman projects.mentor_id ile tutulurken, tüm görüşme oturumları ve yazılı geri bildirimler mentor_sessions tablosunda (project_id, mentor_id, session_date, feedback_notes) tarihsel olarak saklanır. Böylece bir projeye süreç içinde farklı mentörler geri bildirim verse dahi kayıt bütünlüğü korunur.

---

## 13. Mermaid ER Diyagramı (ERD) Taslağı

```mermaid
%% mermaid
erDiagram
ROLES ||--o{ USERS : "assigns"
USERS ||--o{ USER_SKILLS : "has"
SKILLS ||--o{ USER_SKILLS : "categorizes"
USERS ||--o{ PROJECTS : "leads / mentors"
PROJECTS ||--o{ PROJECT_SKILLS : "requires"
SKILLS ||--o{ PROJECT_SKILLS : "matched_in"
PROJECTS ||--o{ PROJECT_MEMBERS : "includes"
USERS ||--o{ PROJECT_MEMBERS : "participates_in"
PROJECTS ||--o{ MILESTONES : "defines"
MILESTONES ||--o{ TASKS : "groups"
PROJECTS ||--o{ TASKS : "contains"
USERS ||--o{ TASKS : "assigned_to"
TASKS ||--o{ TASKS : "subtask_of"
PROJECTS ||--o{ RESEARCH_RESOURCES : "cites"
USERS ||--o{ RESEARCH_RESOURCES : "adds"
PROJECTS ||--o{ MENTOR_SESSIONS : "receives"
USERS ||--o{ MENTOR_SESSIONS : "conducts"
PROJECTS ||--|| BUDGETS : "has_budget"
BUDGETS ||--o{ EXPENSES : "tracks"
USERS ||--o{ EXPENSES : "requests / approves"
USERS ||--o{ OPPORTUNITIES : "publishes"
PROJECTS ||--o{ APPLICATIONS : "submits"
OPPORTUNITIES ||--o{ APPLICATIONS : "receives"
USERS ||--o{ APPLICATIONS : "submits / evaluates"
USERS ||--o{ AUDIT_LOGS : "performs"
```

---

> Tekrar Hatırlatma: Yukarıdaki şema ve Mermaid ERD taslağı kavramsal/mantıksal tasarım aşamasındadır; henüz PostgreSQL 18 üzerinde oluşturulmamış, sentetik verilerle doldurulmamış, RLS politikaları veya EXPLAIN ANALYZE performans testleriyle doğrulanmamıştır. 🛠️ İsterseniz bir sonraki adımda bu mimarinin PostgreSQL 18 DDL betiklerini (CREATE TABLE, CHECK, INDEX), örnek Stored Procedure/UDF kodlarını ve RLS + Maskeleme View tanımlarını doğrudan üretebilirim.
