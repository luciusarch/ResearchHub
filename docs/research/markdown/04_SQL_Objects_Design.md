Önemli Not: Bu belgede yer alan tüm PostgreSQL 18 CREATE PROCEDURE, CREATE VIEW ve CREATE FUNCTION taslakları ile test senaryoları henüz canlı bir PostgreSQL 18 sunucusunda çalıştırılmamış ve test edilmemiştir. Önceki adımlarda tasarlanan 16 tablolu ResearchHub veri modeli ve PostgreSQL 18 dokümantasyonu esas alınarak hazırlanmış mimari tasarım taslaklarıdır.
## 1. Mimari Temel: CREATE PROCEDURE, CREATE FUNCTION ve Uygulama Katmanı Ayrımı
ResearchHub projesinin akademik gereksinimleri en az 2 stored procedure, 5 view ve 2 kullanıcı tanımlı fonksiyon (UDF) kullanımını şart koşmaktadır 1, 2. Tasarımımızda bu sınırların üzerinde 5 Stored Procedure, 8 View ve 5 Kullanıcı Tanımlı Fonksiyon konumlandırılmıştır.
- CREATE PROCEDURE vs. CREATE FUNCTION Ayrımı:
- CREATE PROCEDURE: Doğrudan bir dönüş değeri üretmez (yalnızca OUT/INOUT parametreleri tanımlanabilir) ve CALL komutu ile çalıştırılır 3, 4. Çok adımlı veri değiştirme (DML) iş akışları için kullanılır. SECURITY INVOKER olarak tanımlandığında prosedür gövdesi içinde COMMIT ve ROLLBACK gibi işlem (transaction) kontrol ifadeleri yürütülebilir; ancak SECURITY DEFINER prosedürlerde işlem kontrol ifadeleri çalıştırılamaz 5.
- CREATE FUNCTION: Mutlaka bir dönüş tipi (RETURNS rettype veya RETURNS TABLE(...)) bildirir 6. SELECT, WHERE, ORDER BY gibi standart SQL ifadelerinin içinde veya VIEW sorgularında çağrılır 7-9. Sorgu eniyileyicinin (optimizer) doğru karar verebilmesi için IMMUTABLE (veri tabanına bakmaz, aynı girdiye her zaman aynı sonucu verir), STABLE (tek bir sorgu taraması boyunca aynı sonucu verir, veri tabanını değiştirmez) veya VOLATILE (varsayılandır, yan etkisi olan veya sonucu değişebilen fonksiyonlar) olarak sınıflandırılır 8, 10, 11. Fonksiyonların içinde COMMIT/ROLLBACK kullanılamaz.
- Python (FastAPI) Fonksiyonları vs. Akademik SQL Fonksiyonları: FastAPI uygulama katmanında yazılan Python iş mantığı veya Pydantic/SQLAlchemy yardımcı metotları veri tabanı motoru içinde çalışmadığından akademik SQL fonksiyonu veya stored procedure olarak değerlendirilmez. Tüm veri bütünlüğü, hesaplama ve maskeleme kuralları doğrudan PostgreSQL 18 içinde PL/pgSQL veya SQL diliyle tanımlanmalıdır 12, 13.
## 2. Stored Procedure Mimarisi (5 Adet — CALL ile Çağrılır)
### SP-1: sp_create_project (Proje Oluşturma)
- Amaç: Yeni bir proje oluşturmak, proje liderini otomatik olarak project_members tablosuna aktif üye olarak eklemek ve başlangıç bütçesi kaydını atomik biçimde açmak.
- Parametreler: IN p_leader_id BIGINT, IN p_title VARCHAR(200), IN p_summary TEXT, IN p_start_date DATE, IN p_target_end_date DATE, IN p_initial_budget NUMERIC(12,2), OUT p_project_id BIGINT.
- Dönüş Tipi: Yok (PROCEDURE); oluşturulan kimlik OUT p_project_id parametresiyle döner 3.
- İlişkili Tablolar: projects, project_members, budgets, users.
- İş Kuralları: Proje eklendiğinde lider project_members tablosuna 'Project Leader' rolüyle eklenir; başlangıç bütçesi >= 0 olmalıdır; target_end_date >= start_date olmalıdır.
- Güvenlik Gereksinimleri: SECURITY INVOKER 13 ile çağrılır; PUBLIC yürütme yetkisi kaldırılıp (REVOKE ALL ... FROM PUBLIC) yalnızca role_team_leader, role_student ve role_admin rollerine GRANT EXECUTE verilir 14, 15.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE PROCEDURE sp_create_project(
    IN  p_leader_id       BIGINT,
    IN  p_title           VARCHAR(200),
    IN  p_summary         TEXT,
    IN  p_start_date      DATE,
    IN  p_target_end_date DATE,
    IN  p_initial_budget  NUMERIC(12,2),
    OUT p_project_id      BIGINT
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    INSERT INTO projects (leader_id, title, summary, status, start_date, target_end_date)
    VALUES (p_leader_id, p_title, p_summary, 'planning', p_start_date, p_target_end_date)
    RETURNING project_id INTO p_project_id;

    INSERT INTO project_members (project_id, user_id, project_role, is_active)
    VALUES (p_project_id, p_leader_id, 'Project Leader', true);

    INSERT INTO budgets (project_id, allocated_amount, remaining_amount)
    VALUES (p_project_id, p_initial_budget, p_initial_budget);
END;
$$;

```

- Test Senaryosu:
- Başarılı: CALL sp_create_project(42, 'Akıllı Tarım', 'IoT projesi', '2026-12-01', '2027-05-01', 15000.00, NULL); → projects, project_members ve budgets tablolarına eşzamanlı 1'er satır eklenir.
- Başarısız: p_initial_budget = -100 verildiğinde budgets üzerindeki CHECK kısıtı hata verir ve projects/project_members eklemeleri de otomatik geri alınır (ROLLBACK).
### SP-2: sp_submit_application (Yarışma Başvurusu Gerçekleştirme)
- Amaç: Bir projenin aktif bir yarışma çağrısına başvurusunu doğrulayarak kaydetmek ve proje durumunu 'submitted' olarak güncellemek.
- Parametreler: IN p_project_id BIGINT, IN p_opportunity_id BIGINT, IN p_submitted_by BIGINT, OUT p_application_id BIGINT.
- Dönüş Tipi: Yok (PROCEDURE) 3.
- İlişkili Tablolar: applications, opportunities, projects.
- İş Kuralları: Çağrı durumu 'open' ve deadline_date >= CURRENT_DATE olmalıdır; yalnızca proje lideri başvurabilir; aynı (project_id, opportunity_id) için mükerrer başvuru yapılamaz.
- Güvenlik Gereksinimleri: SECURITY INVOKER 13; GRANT EXECUTE yalnızca role_team_leader ve role_admin.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE PROCEDURE sp_submit_application(
    IN  p_project_id     BIGINT,
    IN  p_opportunity_id BIGINT,
    IN  p_submitted_by   BIGINT,
    OUT p_application_id BIGINT
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_opp_status VARCHAR(20);
    v_deadline   DATE;
    v_leader_id  BIGINT;
BEGIN
    SELECT status, deadline_date INTO v_opp_status, v_deadline
    FROM opportunities WHERE opportunity_id = p_opportunity_id FOR SHARE;

    IF NOT FOUND OR v_opp_status <> 'open' OR v_deadline < CURRENT_DATE THEN
        RAISE EXCEPTION 'Çağrı (%) başvuruya kapalı veya süresi dolmuş.', p_opportunity_id;
    END IF;

    SELECT leader_id INTO v_leader_id FROM projects WHERE project_id = p_project_id FOR UPDATE;
    IF v_leader_id <> p_submitted_by THEN
        RAISE EXCEPTION 'Yalnızca proje lideri başvuru yapabilir.';
    END IF;

    INSERT INTO applications (project_id, opportunity_id, submitted_by, status, submitted_at)
    VALUES (p_project_id, p_opportunity_id, p_submitted_by, 'submitted', now())
    RETURNING application_id INTO p_application_id;

    UPDATE projects SET status = 'submitted', updated_at = now()
    WHERE project_id = p_project_id AND status IN ('planning', 'active');
END;
$$;

```

- Test Senaryosu:
- Başarılı: Açık bir çağrıya proje lideri tarafından CALL sp_submit_application(10, 3, 42, NULL); çağrısı başvuru kaydı açar.
- Başarısız: Süresi geçmiş bir çağrıya veya lider olmayan bir kullanıcı (p_submitted_by = 99) ile çağrıldığında işlem hata ile iptal edilir.
### SP-3: sp_add_project_member (Ekibe Üye Ekleme)
- Amaç: Ekip kapasitesini ve üye uygunluğunu eşzamanlı kilitlemeyle denetleyerek projeye yeni üye eklemek.
- Parametreler: IN p_project_id BIGINT, IN p_user_id BIGINT, IN p_project_role VARCHAR(60), IN p_max_capacity SMALLINT DEFAULT 5.
- Dönüş Tipi: Yok (PROCEDURE).
- İlişkili Tablolar: projects, project_members, users.
- İş Kuralları: Aktif üye sayısı p_max_capacity sınırını aşamaz; users.is_active = true olmalıdır; aynı kullanıcı aynı ekibe ikinci kez eklenemez.
- Güvenlik Gereksinimleri: SECURITY INVOKER; yalnızca role_team_leader ve role_admin çalıştırabilir.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE PROCEDURE sp_add_project_member(
    IN p_project_id   BIGINT,
    IN p_user_id      BIGINT,
    IN p_project_role VARCHAR(60),
    IN p_max_capacity SMALLINT DEFAULT 5
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_count     INTEGER;
    v_is_active BOOLEAN;
BEGIN
    PERFORM 1 FROM projects WHERE project_id = p_project_id FOR UPDATE; -- Satır kilidi

    SELECT is_active INTO v_is_active FROM users WHERE user_id = p_user_id;
    IF NOT FOUND OR NOT v_is_active THEN
        RAISE EXCEPTION 'Kullanıcı (%) aktif değil.', p_user_id;
    END IF;

    SELECT COUNT(*) INTO v_count
    FROM project_members WHERE project_id = p_project_id AND is_active = true;

    IF v_count >= p_max_capacity THEN
        RAISE EXCEPTION 'Ekip kapasitesi (%) dolu.', p_max_capacity;
    END IF;

    INSERT INTO project_members (project_id, user_id, project_role, is_active)
    VALUES (p_project_id, p_user_id, p_project_role, true);
END;
$$;

```

- Test Senaryosu:
- Başarılı: CALL sp_add_project_member(10, 55, 'Backend Developer', 5); → Üye eklenir.
- Başarısız: Aynı (10, 55) tekrar çağrıldığında PK ihlali; 6. üye eklendiğinde kapasite hatası oluşur.
### SP-4: sp_update_task_status (Görev Durumunu Güncelleme)
- Amaç: Kanban panosundaki görev durumunu güncellemek, 'done' durumuna geçişte completed_at zaman damgasını set etmek ve tüm görevler bittiğinde bağlı kilometre taşını otomatik tamamlamak.
- Parametreler: IN p_task_id BIGINT, IN p_new_status VARCHAR(20), IN p_actor_id BIGINT.
- Dönüş Tipi: Yok (PROCEDURE).
- İlişkili Tablolar: tasks, milestones, audit_logs.
- İş Kuralları: p_new_status geçerli Kanban değerlerinden biri olmalıdır; görev 'done' olunca completed_at = now(), geri alınınca NULL yapılır; kilometre taşındaki tüm görevler 'done' ise milestones.is_completed = true olur.
- Güvenlik Gereksinimleri: SECURITY INVOKER + RLS politikaları ile kullanıcının yalnızca üyesi olduğu projenin görevini güncellemesi sağlanır.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE PROCEDURE sp_update_task_status(
    IN p_task_id    BIGINT,
    IN p_new_status VARCHAR(20),
    IN p_actor_id   BIGINT
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_old_status   VARCHAR(20);
    v_milestone_id BIGINT;
    v_open_tasks   INTEGER;
BEGIN
    SELECT kanban_status, milestone_id INTO v_old_status, v_milestone_id
    FROM tasks WHERE task_id = p_task_id FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Görev (%) bulunamadı.', p_task_id;
    END IF;

    UPDATE tasks
    SET kanban_status = p_new_status,
        completed_at  = CASE WHEN p_new_status = 'done' THEN now() ELSE NULL END,
        updated_at    = now()
    WHERE task_id = p_task_id;

    IF v_milestone_id IS NOT NULL AND p_new_status = 'done' THEN
        SELECT COUNT(*) INTO v_open_tasks
        FROM tasks WHERE milestone_id = v_milestone_id AND kanban_status <> 'done';
        IF v_open_tasks = 0 THEN
            UPDATE milestones SET is_completed = true WHERE milestone_id = v_milestone_id;
        END IF;
    END IF;

    INSERT INTO audit_logs (actor_id, table_name, record_id, action_type, old_data, new_data)
    VALUES (p_actor_id, 'tasks', p_task_id::text, 'UPDATE',
            jsonb_build_object('kanban_status', v_old_status),
            jsonb_build_object('kanban_status', p_new_status));
END;
$$;

```

- Test Senaryosu:
- Başarılı: CALL sp_update_task_status(201, 'done', 42); → Görev 'done' olur, completed_at dolar ve denetim kaydı yazılır.
- Başarısız: 'invalid_status' gönderildiğinde tasks tablosundaki CHECK kısıtı işlemi reddeder.
### SP-5: sp_approve_expense (Harcama Onaylama)
- Amaç: Bekleyen bir harcama talebini onaylamak, kalan bütçeden atomik olarak düşmek ve denetim kaydı oluşturmak.
- Parametreler: IN p_expense_id BIGINT, IN p_approver_id BIGINT.
- Dönüş Tipi: Yok (PROCEDURE).
- İlişkili Tablolar: expenses, budgets, audit_logs.
- İş Kuralları: Harcama 'pending' durumunda olmalıdır; remaining_amount >= expense.amount olmalıdır; onaylayan kişi harcamayı talep eden kişi olmamalıdır (görevler ayrılığı).
- Güvenlik Gereksinimleri: SECURITY INVOKER; yalnızca role_mentor, role_team_leader veya role_admin çalıştırabilir.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE PROCEDURE sp_approve_expense(
    IN p_expense_id  BIGINT,
    IN p_approver_id BIGINT
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_budget_id    BIGINT;
    v_amount       NUMERIC(12,2);
    v_requester_id BIGINT;
    v_remaining    NUMERIC(12,2);
BEGIN
    SELECT budget_id, amount, requested_by INTO v_budget_id, v_amount, v_requester_id
    FROM expenses WHERE expense_id = p_expense_id AND approval_status = 'pending' FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Bekleyen harcama (%) bulunamadı.', p_expense_id;
    END IF;

    IF v_requester_id = p_approver_id THEN
        RAISE EXCEPTION 'Kullanıcı kendi harcama talebini onaylayamaz.';
    END IF;

    SELECT remaining_amount INTO v_remaining FROM budgets WHERE budget_id = v_budget_id FOR UPDATE;
    IF v_remaining < v_amount THEN
        RAISE EXCEPTION 'Yetersiz bütçe (Kalan: %, Talep: %).', v_remaining, v_amount;
    END IF;

    UPDATE budgets SET remaining_amount = remaining_amount - v_amount, updated_at = now()
    WHERE budget_id = v_budget_id;

    UPDATE expenses SET approval_status = 'approved', approved_by = p_approver_id, approved_at = now()
    WHERE expense_id = p_expense_id;

    INSERT INTO audit_logs (actor_id, table_name, record_id, action_type, new_data)
    VALUES (p_approver_id, 'expenses', p_expense_id::text, 'UPDATE',
            jsonb_build_object('approval_status', 'approved', 'amount', v_amount));
END;
$$;

```

- Test Senaryosu:
- Başarılı: CALL sp_approve_expense(101, 5); → Kalan bütçe azalır ve harcama 'approved' olur.
- Başarısız: Kalan bütçeyi aşan tutarda veya requested_by = p_approver_id durumunda hata fırlatılır ve ROLLBACK yapılır.
## 3. View Mimarisi (8 Adet — Salt-Okunur Raporlama ve Maskeleme)
PostgreSQL 18'de CREATE VIEW ile tanımlanan görünümler fiziksel olarak depolanmaz, her sorguda çalışır 16. Görünümlerin alt tablolardaki Row-Level Security (RLS) politikalarını ve çağıran kullanıcının yetkilerini ihlal etmemesi için WITH (security_invoker = true) (ve satır güvenliği bariyeri gereken durumlarda security_barrier = true) seçeneği kullanılmalıdır 9, 17-19.
### V-1: v_project_progress (Proje İlerleme Oranı)
- Amaç: Her projenin toplam görev, tamamlanan görev ve yüzde ilerleme oranını Dashboard ve Project Workspace için sunmak.
- Parametreler: Yok (View).
- Dönüş Tipi (Çıktı Şeması): (project_id BIGINT, title VARCHAR, status VARCHAR, total_tasks BIGINT, completed_tasks BIGINT, progress_pct NUMERIC(5,2)).
- İlişkili Tablolar: projects, tasks.
- İş Kuralları: Görevi olmayan projelerde sıfıra bölme hatasını önlemek için progress_pct = 0.00 döner.
- Güvenlik Gereksinimleri: WITH (security_invoker = true) 19; RLS aktif projects tablosunu çağıran kullanıcının yetkisiyle filtreler 9.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_project_progress
WITH (security_invoker = true) AS
SELECT
    p.project_id,
    p.title,
    p.status,
    COUNT(t.task_id) AS total_tasks,
    COUNT(t.task_id) FILTER (WHERE t.kanban_status = 'done') AS completed_tasks,
    COALESCE(
        ROUND(COUNT(t.task_id) FILTER (WHERE t.kanban_status = 'done')::numeric * 100.0
              / NULLIF(COUNT(t.task_id), 0), 2),
        0.00
    ) AS progress_pct
FROM projects p
LEFT JOIN tasks t ON t.project_id = p.project_id
GROUP BY p.project_id, p.title, p.status;

```

- Test Senaryosu: SELECT * FROM v_project_progress WHERE project_id = 10; → 4 görevden 2'si 'done' ise 50.00 döner; 0 görevli projede 0.00 döner.
### V-2: v_student_skills (Öğrenci Yetkinlikleri)
- Amaç: Smart Team Builder ve Analytics Center için aktif öğrencilerin yetkinlik matrisini düzleştirilmiş biçimde sunmak.
- Parametreler: Yok.
- Dönüş Tipi: (user_id BIGINT, full_name VARCHAR, department VARCHAR, skill_name VARCHAR, category VARCHAR, proficiency_level SMALLINT, years_experience NUMERIC).
- İlişkili Tablolar: users, user_skills, skills.
- İş Kuralları: Yalnızca users.is_active = true olan kullanıcılar listelenir.
- Güvenlik Gereksinimleri: WITH (security_invoker = true); e-posta/telefon gibi hassas sütunlar bu view'a alınmaz.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_student_skills
WITH (security_invoker = true) AS
SELECT u.user_id, u.full_name, u.department, s.skill_name, s.category,
       us.proficiency_level, us.years_experience
FROM users u
JOIN user_skills us ON us.user_id = u.user_id
JOIN skills s ON s.skill_id = us.skill_id
WHERE u.is_active = true;

```

- Test Senaryosu: SELECT * FROM v_student_skills WHERE skill_name = 'PostgreSQL' AND proficiency_level >= 4; → Yalnızca aktif ve yetkin öğrenciler döner.
### V-3: v_team_workload (Ekip İş Yükü)
- Amaç: Ekip üyelerinin aktif proje sayısı, açık görev sayısı ve haftalık müsaitlik saatlerini karşılaştırmak.
- Parametreler: Yok.
- Dönüş Tipi: (user_id BIGINT, full_name VARCHAR, weekly_availability_hours SMALLINT, active_projects BIGINT, open_tasks BIGINT).
- İlişkili Tablolar: users, project_members, tasks.
- İş Kuralları: Yalnızca aktif üyelikler (pm.is_active = true) ve tamamlanmamış görevler (kanban_status <> 'done') sayılır.
- Güvenlik Gereksinimleri: WITH (security_invoker = true).
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_team_workload
WITH (security_invoker = true) AS
SELECT
    u.user_id,
    u.full_name,
    u.weekly_availability_hours,
    COUNT(DISTINCT pm.project_id) FILTER (WHERE pm.is_active) AS active_projects,
    COUNT(DISTINCT t.task_id) FILTER (WHERE t.kanban_status <> 'done') AS open_tasks
FROM users u
LEFT JOIN project_members pm ON pm.user_id = u.user_id
LEFT JOIN tasks t ON t.assignee_id = u.user_id
WHERE u.is_active = true
GROUP BY u.user_id, u.full_name, u.weekly_availability_hours;

```

- Test Senaryosu: SELECT * FROM v_team_workload ORDER BY open_tasks DESC; → Aşırı yüklenmiş üyeler tespit edilir.
### V-4: v_active_opportunities (Aktif Yarışma Çağrıları)
- Amaç: Opportunity Center'da yalnızca başvuruya açık ve son başvuru tarihi geçmemiş yarışmaları ve kalan gün sayısını göstermek.
- Parametreler: Yok.
- Dönüş Tipi: (opportunity_id BIGINT, title VARCHAR, organizer VARCHAR, category VARCHAR, deadline_date DATE, days_remaining INTEGER, max_team_size SMALLINT).
- İlişkili Tablolar: opportunities.
- İş Kuralları: status = 'open' ve deadline_date >= CURRENT_DATE.
- Güvenlik Gereksinimleri: WITH (security_invoker = true); tüm oturum açmış rollere GRANT SELECT.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_active_opportunities
WITH (security_invoker = true) AS
SELECT
    opportunity_id, title, organizer, category, deadline_date,
    (deadline_date - CURRENT_DATE) AS days_remaining,
    max_team_size
FROM opportunities
WHERE status = 'open' AND deadline_date >= CURRENT_DATE;

```

- Test Senaryosu: Son tarihi dünkü tarih olan bir çağrı v_active_opportunities sorgusunda görünmez; açık çağrılar days_remaining >= 0 ile listelenir.
### V-5: v_mentor_workload (Danışman İş Yükü)
- Amaç: Akademik danışmanların yönettiği aktif proje sayısını ve yaklaşan/tamamlanan mentörlük oturumu sayılarını izlemek.
- Parametreler: Yok.
- Dönüş Tipi: (mentor_id BIGINT, full_name VARCHAR, department VARCHAR, mentored_projects BIGINT, scheduled_sessions BIGINT, completed_sessions BIGINT).
- İlişkili Tablolar: users, roles, projects, mentor_sessions.
- İş Kuralları: Yalnızca role_name = 'mentor' olan aktif kullanıcılar listelenir.
- Güvenlik Gereksinimleri: WITH (security_invoker = true).
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_mentor_workload
WITH (security_invoker = true) AS
SELECT
    u.user_id AS mentor_id,
    u.full_name,
    u.department,
    COUNT(DISTINCT p.project_id) FILTER (WHERE p.status IN ('planning', 'active')) AS mentored_projects,
    COUNT(DISTINCT ms.session_id) FILTER (WHERE ms.status = 'scheduled') AS scheduled_sessions,
    COUNT(DISTINCT ms.session_id) FILTER (WHERE ms.status = 'completed') AS completed_sessions
FROM users u
JOIN roles r ON r.role_id = u.role_id
LEFT JOIN projects p ON p.mentor_id = u.user_id
LEFT JOIN mentor_sessions ms ON ms.mentor_id = u.user_id
WHERE r.role_name = 'mentor' AND u.is_active = true
GROUP BY u.user_id, u.full_name, u.department;

```

- Test Senaryosu: SELECT * FROM v_mentor_workload WHERE mentored_projects < 3; → Yeni proje alabilecek danışmanlar listelenir.
### V-6: v_project_budget_summary (Proje Bütçe Özeti)
- Amaç: Projelerin ayrılan, harcanan, bekleyen ve kalan bütçe tutarlarını ve kullanım yüzdesini sunmak.
- Parametreler: Yok.
- Dönüş Tipi: (project_id BIGINT, title VARCHAR, currency CHAR(3), allocated_amount NUMERIC, approved_spent NUMERIC, pending_amount NUMERIC, remaining_amount NUMERIC, utilization_pct NUMERIC).
- İlişkili Tablolar: projects, budgets, expenses.
- İş Kuralları: Onaylı ve bekleyen harcamalar ayrı toplamlarla gösterilir; sıfır bütçede bölme hatası önlenir.
- Güvenlik Gereksinimleri: WITH (security_invoker = true) 19; bütçe verisi yalnızca ilgili proje üyeleri, danışman ve yöneticiye RLS ile açılır 9.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_project_budget_summary
WITH (security_invoker = true) AS
SELECT
    p.project_id,
    p.title,
    b.currency,
    b.allocated_amount,
    COALESCE(SUM(e.amount) FILTER (WHERE e.approval_status = 'approved'), 0.00) AS approved_spent,
    COALESCE(SUM(e.amount) FILTER (WHERE e.approval_status = 'pending'), 0.00) AS pending_amount,
    b.remaining_amount,
    COALESCE(ROUND((b.allocated_amount - b.remaining_amount) * 100.0 / NULLIF(b.allocated_amount, 0), 2), 0.00) AS utilization_pct
FROM projects p
JOIN budgets b ON b.project_id = p.project_id
LEFT JOIN expenses e ON e.budget_id = b.budget_id
GROUP BY p.project_id, p.title, b.currency, b.allocated_amount, b.remaining_amount;

```

- Test Senaryosu: SELECT * FROM v_project_budget_summary WHERE utilization_pct > 80; → Bütçesi %80'i aşan projeler raporlanır.
### V-7: v_project_success_stats (Proje Başarı İstatistikleri)
- Amaç: Analytics Center için yarışma kategorilerine göre başvuru sayıları, kabul oranları ve ortalama değerlendirme puanlarını toplulaştırmak.
- Parametreler: Yok.
- Dönüş Tipi: (category VARCHAR, total_applications BIGINT, accepted_count BIGINT, rejected_count BIGINT, acceptance_rate_pct NUMERIC, avg_score NUMERIC).
- İlişkili Tablolar: opportunities, applications.
- İş Kuralları: Kabul oranı sonuçlanmış veya toplam başvurular üzerinden hesaplanır; puan ortalaması yalnızca puanlanmış başvuruları kapsar.
- Güvenlik Gereksinimleri: WITH (security_invoker = true); toplulaştırılmış anonim istatistik sunduğundan tüm rollere GRANT SELECT verilebilir.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_project_success_stats
WITH (security_invoker = true) AS
SELECT
    o.category,
    COUNT(a.application_id) AS total_applications,
    COUNT(a.application_id) FILTER (WHERE a.status = 'accepted') AS accepted_count,
    COUNT(a.application_id) FILTER (WHERE a.status = 'rejected') AS rejected_count,
    COALESCE(ROUND(COUNT(a.application_id) FILTER (WHERE a.status = 'accepted')::numeric * 100.0
                   / NULLIF(COUNT(a.application_id), 0), 2), 0.00) AS acceptance_rate_pct,
    ROUND(AVG(a.score), 2) AS avg_score
FROM opportunities o
LEFT JOIN applications a ON a.opportunity_id = o.opportunity_id
GROUP BY o.category;

```

- Test Senaryosu: SELECT * FROM v_project_success_stats; → Kategori bazında kabul oranları döner.
### V-8: v_masked_student_profiles (Maskelenmiş Öğrenci Profilleri)
- Amaç: Yetkisiz rollerin (diğer öğrenciler, topluluk temsilcileri vb.) öğrenci dizinini görüntülerken gerçek e-posta ve telefon bilgilerine erişmesini engellemek 20.
- Parametreler: Yok.
- Dönüş Tipi: (user_id BIGINT, full_name VARCHAR, department VARCHAR, masked_email TEXT, masked_phone TEXT, weekly_availability_hours SMALLINT).
- İlişkili Tablolar: users, roles.
- İş Kuralları: fn_mask_email() fonksiyonu çağrılarak e-posta maskelenir; telefon son 4 hane hariç maskelenir; users tablosuna doğrudan SELECT izni kısıtlanıp bu view üzerinden erişim sağlanır 21.
- Güvenlik Gereksinimleri: WITH (security_barrier = true) 17 kullanılır; böylece kötü niyetli kullanıcı sorgularındaki WHERE koşullarının maskelenmemiş veriyi sızdırması önlenir 17, 22. Burada security_invoker yerine görünüm sahibinin (SECURITY DEFINER benzeri) tablo okuma yetkisiyle yalnızca maskelenmiş sütunların dışarı açılması amaçlanır 21.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE VIEW v_masked_student_profiles
WITH (security_barrier = true) AS
SELECT
    u.user_id,
    u.full_name,
    u.department,
    fn_mask_email(u.email) AS masked_email,
    CASE
        WHEN u.phone IS NULL THEN NULL
        ELSE '***-***-' || RIGHT(u.phone, 4)
    END AS masked_phone,
    u.weekly_availability_hours
FROM users u
JOIN roles r ON r.role_id = u.role_id
WHERE r.role_name = 'student_researcher' AND u.is_active = true;

```

- Test Senaryosu:
- Başarılı: SELECT masked_email, masked_phone FROM v_masked_student_profiles WHERE user_id = 42; → 'a***@mcbu.edu.tr' ve '***-***-4567' döner.
- Başarısız/Güvenlik: role_student rolü doğrudan SELECT email FROM users çalıştırdığında permission denied hatası alır.
## 4. Kullanıcı Tanımlı Fonksiyon (UDF) Mimarisi (5 Adet — SQL İfadelerinde Kullanılır)
### UDF-1: fn_calculate_project_progress (Proje İlerleme Hesaplama)
- Amaç: Tek bir proje kimliği için görev tamamlanma yüzdesini skaler değer olarak hesaplamak.
- Parametreler: p_project_id BIGINT.
- Dönüş Tipi: NUMERIC(5,2).
- İlişkili Tablolar: tasks.
- İş Kuralları: Görev yoksa 0.00 döner; tamamlanan görev oranı (done / total) * 100 olarak yuvarlanır.
- Güvenlik Gereksinimleri: STABLE 8, 10, SECURITY INVOKER 22, PARALLEL SAFE 23.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE FUNCTION fn_calculate_project_progress(p_project_id BIGINT)
RETURNS NUMERIC(5,2)
LANGUAGE sql
STABLE
SECURITY INVOKER
PARALLEL SAFE
AS $$
    SELECT COALESCE(
        ROUND(COUNT(*) FILTER (WHERE kanban_status = 'done')::numeric * 100.0
              / NULLIF(COUNT(*), 0), 2),
        0.00
    )
    FROM tasks
    WHERE project_id = p_project_id;
$$;

```

- Test Senaryosu: SELECT title, fn_calculate_project_progress(project_id) FROM projects; → Her proje için yüzde döner.
### UDF-2: fn_calculate_team_compatibility (Ekip Uyumluluğu Hesaplama)
- Amaç: Smart Team Builder modülünde bir adayın becerilerinin ve yeterlilik düzeylerinin bir projenin gereksinimleriyle yüzde uyumunu hesaplamak.
- Parametreler: p_user_id BIGINT, p_project_id BIGINT.
- Dönüş Tipi: NUMERIC(5,2).
- İlişkili Tablolar: project_skills, user_skills.
- İş Kuralları: Projenin aradığı her beceri için adayın düzeyi >= min_proficiency ise tam puan, altındaysa orantılı kısmi puan verilir; proje beceri tanımlamamışsa 0.00 döner.
- Güvenlik Gereksinimleri: STABLE 8, 10, SECURITY INVOKER 22.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE FUNCTION fn_calculate_team_compatibility(
    p_user_id    BIGINT,
    p_project_id BIGINT
)
RETURNS NUMERIC(5,2)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT COALESCE(
        ROUND(
            SUM(
                CASE
                    WHEN us.proficiency_level IS NULL THEN 0.0
                    WHEN us.proficiency_level >= ps.min_proficiency THEN 1.0
                    ELSE us.proficiency_level::numeric / ps.min_proficiency
                END
            ) * 100.0 / NULLIF(COUNT(ps.skill_id), 0),
            2
        ),
        0.00
    )
    FROM project_skills ps
    LEFT JOIN user_skills us
        ON us.skill_id = ps.skill_id AND us.user_id = p_user_id
    WHERE ps.project_id = p_project_id;
$$;

```

- Test Senaryosu: SELECT user_id, fn_calculate_team_compatibility(user_id, 10) AS match_score FROM users ORDER BY match_score DESC LIMIT 5; → En uyumlu 5 aday sıralanır.
### UDF-3: fn_get_remaining_budget (Kalan Bütçe Hesaplama / Doğrulama)
- Amaç: Bir projenin ayrılan bütçesinden onaylanmış harcamaların toplamını düşerek güncel kalan bütçeyi dinamik olarak hesaplamak (denetim ve tutarlılık doğrulaması).
- Parametreler: p_project_id BIGINT.
- Dönüş Tipi: NUMERIC(12,2).
- İlişkili Tablolar: budgets, expenses.
- İş Kuralları: Yalnızca approval_status = 'approved' olan harcamalar düşülür; bütçe yoksa 0.00 döner.
- Güvenlik Gereksinimleri: STABLE 8, 10, SECURITY INVOKER 22.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE FUNCTION fn_get_remaining_budget(p_project_id BIGINT)
RETURNS NUMERIC(12,2)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
    SELECT COALESCE(
        b.allocated_amount - COALESCE(SUM(e.amount) FILTER (WHERE e.approval_status = 'approved'), 0.00),
        0.00
    )
    FROM budgets b
    LEFT JOIN expenses e ON e.budget_id = b.budget_id
    WHERE b.project_id = p_project_id
    GROUP BY b.budget_id, b.allocated_amount;
$$;

```

- Test Senaryosu: SELECT project_id, remaining_amount, fn_get_remaining_budget(project_id) AS verified_balance FROM budgets; → Fiziksel bakiye ile hesaplanan bakiye karşılaştırılır.
### UDF-4: fn_calculate_project_eval_score (Proje Değerlendirme Puanı Hesaplama)
- Amaç: Bir projenin görev tamamlama oranı (%40), bütçe disiplin puanı (%20) ve yarışma değerlendirme puanı (%40) bileşenlerinden ağırlıklı genel performans puanı hesaplamak.
- Parametreler: p_project_id BIGINT.
- Dönüş Tipi: NUMERIC(5,2).
- İlişkili Tablolar: tasks, budgets, applications.
- İş Kuralları: Bileşen ağırlıkları toplamı 1.00'dır; değerlendirme puanı yoksa 0 kabul edilir.
- Güvenlik Gereksinimleri: STABLE 8, 10, SECURITY INVOKER 22.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE FUNCTION fn_calculate_project_eval_score(p_project_id BIGINT)
RETURNS NUMERIC(5,2)
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
AS $$
DECLARE
    v_progress    NUMERIC(5,2);
    v_app_score   NUMERIC(5,2);
    v_budget_ok   NUMERIC(5,2);
BEGIN
    v_progress := fn_calculate_project_progress(p_project_id);

    SELECT COALESCE(AVG(score), 0.00) INTO v_app_score
    FROM applications WHERE project_id = p_project_id AND score IS NOT NULL;

    SELECT CASE WHEN remaining_amount >= 0 THEN 100.00 ELSE 0.00 END INTO v_budget_ok
    FROM budgets WHERE project_id = p_project_id;

    RETURN ROUND((v_progress * 0.40) + (COALESCE(v_budget_ok, 0.00) * 0.20) + (v_app_score * 0.40), 2);
END;
$$;

```

- Test Senaryosu: SELECT project_id, fn_calculate_project_eval_score(project_id) FROM projects; → 0.00–100.00 aralığında bileşik skor üretir.
### UDF-5: fn_mask_email (E-posta Maskeleme)
- Amaç: E-posta adresinin yerel kısmının ilk karakterini koruyup kalanını *** ile maskeleyerek alan adını (domain) açık bırakmak.
- Parametreler: p_email TEXT.
- Dönüş Tipi: TEXT.
- İlişkili Tablolar: Yok (saf metin işleme fonksiyonu).
- İş Kuralları: NULL girdi için NULL döner (STRICT / RETURNS NULL ON NULL INPUT); @ içermeyen hatalı metinlerde tüm metni '***' döndürür.
- Güvenlik Gereksinimleri: IMMUTABLE 8, 10, RETURNS NULL ON NULL INPUT (STRICT) 22, 24, PARALLEL SAFE 23. Veri tabanı sorgusu yapmadığı için en yüksek optimizasyon sınıfındadır 8, 10.
- Örnek SQL Taslağı:

```sql

CREATE OR REPLACE FUNCTION fn_mask_email(p_email TEXT)
RETURNS TEXT
LANGUAGE sql
IMMUTABLE
RETURNS NULL ON NULL INPUT
PARALLEL SAFE
AS $$
    SELECT CASE
        WHEN position('@' IN p_email) > 1 THEN
            left(p_email, 1) || '***@' || split_part(p_email, '@', 2)
        ELSE '***'
    END;
$$;

```

- Test Senaryosu:
- Başarılı: SELECT fn_mask_email('ahmet.yilmaz@ogr.cbu.edu.tr'); → 'a***@ogr.cbu.edu.tr'.
- Sınır Durum: SELECT fn_mask_email(NULL); → NULL (fonksiyon gövdesi çalıştırılmadan doğrudan NULL döner 22).
## 5. Gereksiz veya Yedekli SQL Nesneleri Analizi ve İyileştirme Önerileri
Mimari tutarlılık ve sorgu performansı açısından yukarıdaki 18 nesne incelendiğinde şu 3 optimizasyon ve sadeleştirme önerisi ortaya çıkmaktadır:
- fn_get_remaining_budget vs. budgets.remaining_amount + v_project_budget_summary:
- Gerekçe: budgets tablosunda sp_approve_expense tarafından güncellenen remaining_amount sütunu zaten fiziksel olarak tutulmaktadır. Sadece bu değeri okumak için ayrıca fn_get_remaining_budget yazmak yedekli olacaktır.
- Öneri: Fonksiyonun yalnızca budgets.remaining_amount değerini döndürmek yerine, yukarıdaki taslakta olduğu gibi allocated_amount - SUM(approved expenses) hesabını yapan bir denetim/doğrulama fonksiyonu olarak konumlandırılması veya tamamen kaldırılıp yalnızca v_project_budget_summary view'ının kullanılması daha doğrudur.
- v_project_progress View'ı İçinde UDF Çağrısı Yapılmaması:
- Gerekçe: Eğer v_project_progress view'ı içinde satır başına fn_calculate_project_progress(p.project_id) çağrılsaydı, her proje satırı için tasks tablosuna ayrı bir alt sorgu çalıştırılacaktı 7, 10.
- Öneri: v_project_progress doğrudan LEFT JOIN + GROUP BY kümelemesiyle tanımlanmalı, fn_calculate_project_progress ise yalnızca tekil proje kartlarında veya fn_calculate_project_eval_score içinde kullanılmalıdır.
- sp_update_task_status Prosedürünün Kapsam Gerekliliği:
- Gerekçe: Sadece UPDATE tasks SET kanban_status = ... yapan bir prosedür gereksiz katman oluşturur.
- Öneri: Taslakta yapıldığı gibi prosedürün içinde kilometre taşı otomatik tamamlama ve denetim kaydı (audit_logs) iş mantığı birleştirilmelidir; aksi halde basit bir UPDATE + TRIGGER daha yalın olurdu.
⚙️ İsterseniz bir sonraki adımda bu 16 tablo, 5 stored procedure, 8 view ve 5 UDF'yi tek bir çalıştırılabilir schema.sql kurulum dosyası haline getirip, üzerine RBAC + RLS politikaları ve EXPLAIN ANALYZE indeksleme stratejilerini ekleyebiliriz.
