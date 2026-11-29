Önemli Uyarı: Bu çalışmada sunulan tüm PostgreSQL 18 DDL/DML betikleri, tetikleyici (trigger) fonksiyonları, saklı yordamlar (stored procedures) ve test senaryoları henüz canlı bir PostgreSQL 18 sunucusunda çalıştırılmamış ve yürütülerek test edilmemiştir. Tüm örnekler, bir önceki adımda tasarlanan 16 tablolu ResearchHub mantıksal şeması ve PostgreSQL 18 teknik dokümantasyonu esas alınarak hazırlanmış tasarım örnekleridir.
## 1. Birinci Normal Form (1NF) Nedir ve ResearchHub'da Nasıl Uygulanır?
Bir tablo, tüm nitelik (sütun) değerleri atomik (bölünemez tek bir değer) olduğunda ve tekrarlayan gruplar (repeating groups) içermediğinde Birinci Normal Form (1NF) koşulunu sağlar 1, 2. Bir tek hücreye birden fazla mantıksal değeri (örneğin virgülle ayrılmış becerileri veya birden fazla telefon numarasını) sıkıştırmak 1NF'yi ihlal eder ve arama/güncelleme işlemlerini zorlaştırır 1, 2.
ResearchHub'da Uygulama: Öğrencilerin sahip olduğu yetkinlikleri users tablosunda tek bir skills_text sütununda ('Python, PostgreSQL, React') tutmak yerine atomik satırlara ayrılmış skills ve user_skills tabloları kullanılır. Benzer şekilde bir projenin görevleri de proje tablosunda dizi olarak değil, ayrı tasks tablosunda tutulur.

```sql

-- 1NF İHLALİ (Anti-pattern):
-- CREATE TABLE users_bad (user_id BIGINT PRIMARY KEY, skills_list TEXT); -- 'Python, SQL'

-- 1NF UYGUN TASARIM:
CREATE TABLE skills (
    skill_id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    skill_name VARCHAR(80) NOT NULL UNIQUE,
    category   VARCHAR(50) NOT NULL
);

CREATE TABLE user_skills (
    user_id           BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    skill_id          INTEGER NOT NULL REFERENCES skills(skill_id) ON DELETE RESTRICT,
    proficiency_level SMALLINT NOT NULL CHECK (proficiency_level BETWEEN 1 AND 5),
    PRIMARY KEY (user_id, skill_id)
);

```

- Başarılı Test Senaryosu: skills tablosuna 'PostgreSQL' ve 'FastAPI' ayrı satırlar olarak eklenir; user_skills tablosuna (1, 1, 5) ve (1, 2, 4) atomik kayıtları girilir. Sorgular doğrudan WHERE skill_name = 'PostgreSQL' ile indeksli çalışır.
- Başarısız Test Senaryosu (1NF İhlali): user_skills olmadan skills_list sütununa 'PostgreSQL, FastAPI' yazıldığında, tekil yetkinlik düzeyi (proficiency_level) atanamaz ve LIKE '%SQL%' gibi indeks verimliliğini bozan tam taramalara yol açar.
## 2. İkinci Normal Form (2NF) Nasıl Sağlanır?
Bir ilişki 1NF'de ise ve hiçbir anahtar olmayan (non-prime) nitelik, herhangi bir aday anahtarın (candidate key) yalnızca bir parçasına kısmi olarak bağımlı (partial functional dependency) değilse İkinci Normal Form (2NF) sağlanmış olur 3, 4. Tek sütunlu aday anahtara sahip 1NF tablolar zaten 2NF'dedir; 2NF kontrolü özellikle bileşik anahtarlı tablolarda kritik önem taşır 3, 4.
ResearchHub'da Uygulama: project_members (project_id, user_id, ...) bileşik anahtarlı tablosunda, kullanıcının adı (full_name) yalnızca user_id'ye, projenin başlığı (project_title) yalnızca project_id'ye bağımlıdır. Bu alanlar project_members içinde tutulursa kısmi bağımlılık oluşur ve 2NF bozulur 2, 3. Çözüm, full_name bilgisini users tablosunda, project_title bilgisini projects tablosunda tutup project_members içinde yalnızca (project_id, user_id) ikilisinin tamamına bağlı olan project_role, joined_at ve is_active alanlarını bırakmaktır.

```sql

CREATE TABLE project_members (
    project_id   BIGINT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    user_id      BIGINT NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    project_role VARCHAR(60) NOT NULL, -- (project_id, user_id) ikilisinin tamamına bağımlı
    joined_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active    BOOLEAN NOT NULL DEFAULT true,
    PRIMARY KEY (project_id, user_id)
);

```

- Başarılı Test Senaryosu: (10, 42, 'Backend Developer') satırı project_members tablosuna eklenir; kullanıcının adı güncellendiğinde yalnızca users tablosundaki tek satır değişir.
- Başarısız Test Senaryosu (2NF İhlali Senaryosu): Eğer student_email sütunu project_members tablosuna eklenirse ve (10, 42) ile (11, 42) satırlarında farklı e-postalar girilirse kısmi bağımlılık (user_id -> student_email) nedeniyle veri tutarsızlığı ortaya çıkar.
## 3. Üçüncü Normal Form (3NF) Nasıl Sağlanır?
Bir tablo 2NF'de ise ve hiçbir anahtar olmayan nitelik, aday anahtara geçişli olarak (transitive dependency) bağımlı değilse Üçüncü Normal Form (3NF) sağlanır 3, 5, 6. Zaniolo'nun eşdeğer tanımına göre, önemsiz olmayan her \\(X \to Y\\) fonksiyonel bağımlılığı için ya \\(X\\) bir süper anahtar (superkey) olmalı ya da \\(Y \setminus X\\) kümesindeki her nitelik bir asal (prime) nitelik olmalıdır 5, 7-9.
ResearchHub'da Uygulama: users tablosunda user_id -> role_id ve role_id -> role_description bağımlılıkları varsa, user_id -> role_description geçişli bağımlılığı oluşur 3, 10, 11. Bu nedenle role_name ve description alanları ayrı bir roles tablosuna ayrıştırılır; users tablosunda yalnızca role_id yabancı anahtarı tutulur. Aynı mantıkla budgets (budget_id -> project_id) ve expenses (expense_id -> budget_id) tablolarında da project_title gibi proje nitelikleri tekrarlanmaz.

```sql

CREATE TABLE roles (
    role_id     SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_name   VARCHAR(50) NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE users (
    user_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_id  SMALLINT NOT NULL REFERENCES roles(role_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    full_name VARCHAR(120) NOT NULL,
    email     VARCHAR(255) NOT NULL UNIQUE
    -- role_description burada tutulmaz -> 3NF korunur
);

```

- Başarılı Test Senaryosu: roles tablosunda role_id = 3 ('student_researcher') açıklamasının güncellenmesi tüm ilgili kullanıcılar için tek yerden geçerli olur.
- Başarısız Test Senaryosu (3NF İhlali): users tablosunda role_description tutulsaydı, aynı role sahip 500 kullanıcıdan birinin satırında açıklama güncellenip diğerlerinde unutulabilirdi 10, 12.
## 4. Fonksiyonel Bağımlılıklar Nasıl Belirlenir?
Fonksiyonel bağımlılıklar (\\(X \to Y\\)), iş kuralları analiz edilerek belirlenir ve resmi olarak Armstrong aksiyomları (Yansıma/Reflexivity, Genişletme/Augmentation, Geçişlilik/Transitivity) ile nitelik kapanışı (attribute closure, \\(X^+\\)) kullanılarak tüm türetilmiş bağımlılıklar ve aday anahtarlar sistematik biçimde çıkarılır 13-15. Ayrıca bağımlılık kümesinin gereksiz niteliklerden arındırılmış minimal örtüsü (minimal cover) elde edilerek ayrıştırma adımları uygulanır 16, 17.
ResearchHub İçin Örnek Bağımlılık Analizi (applications Tablosu):
- İş kuralı 1: Her başvurunun tekil bir kimliği vardır \\(\implies \text{application\_id} \to \{\text{project\_id}, \text{opportunity\_id}, \text{status}, \text{score}\}\\).
- İş kuralı 2: Bir proje aynı yarışmaya en fazla bir kez başvurabilir \\(\implies \{\text{project\_id}, \text{opportunity\_id}\} \to \{\text{application\_id}, \text{status}, \text{score}\}\\).
- Nitelik kapanışı: Hem \\((\text{application\_id})^+\\) hem de \\((\text{project\_id}, \text{opportunity\_id})^+\\) tüm nitelikleri belirlediği için ikisi de aday anahtardır; application_id PK, (project_id, opportunity_id) ise UNIQUE kısıtı olarak modellenir.
## 5. Ekleme, Silme ve Güncelleme Anomalileri Nasıl Önlenir?
Normalizasyon, her gerçeğin yalnızca tek bir yerde saklanmasını sağlayarak üç temel anomaliyi önler 18-20:
- Ekleme Anomalisi (Insertion Anomaly): İlgisiz başka bir veri girmeden yeni bir gerçeği ekleyememe sorunudur 12, 18. Önleme: opportunities tablosunu applications ve projects tablolarından ayırarak henüz hiçbir proje başvurusu olmasa bile yeni bir TEKNOFEST/TÜBİTAK çağrısı sisteme eklenebilir.
- Güncelleme Anomalisi (Update Anomaly): Aynı bilginin birden çok satırda tekrarlanması ve kısmi güncelleme sonucu tutarsızlık oluşmasıdır 12, 18. Önleme: Danışman e-posta/iletişim bilgisi yalnızca users tablosunda tutulur; mentor_sessions ve projects yalnızca mentor_id ile referans verir.
- Silme Anomalisi (Deletion Anomaly): Bir kaydı silerken korunması gereken başka bir bilginin kazara yok olmasıdır 12, 18. Önleme: Bir projenin tek harcama kaydı expenses tablosundan silinse veya reddedilse bile budgets ve projects kayıtları budgets/projects tablolarında bağımsız olarak varlığını sürdürür.

```sql

-- Anomalisiz yapı: Proje başvurusu olmadan çağrı eklenebilir (Ekleme Anomalisi yok)
INSERT INTO opportunities (created_by, title, organizer, category, description, start_date, deadline_date)
VALUES (1, 'TEKNOFEST 2027 Yapay Zeka', 'T3 Vakfı', 'AI', 'Yarışma çağrısı', '2026-12-01', '2027-03-15');

```

## 6. Hangi Tablolarda Bileşik Anahtar Kullanılmalıdır?
Bileşik birincil anahtar (composite primary key), birden fazla varlığın kesişimini temsil eden çoka-çok (M:N) ara bağlantı tablolarında kullanılmalıdır 3, 21, 22. Böylece hem tekillik sağlanır hem de yapay anahtar fazlalığı önlenir 21.
ResearchHub'da Bileşik PK Kullanılacak Tablolar:
- user_skills: PRIMARY KEY (user_id, skill_id)
- project_skills: PRIMARY KEY (project_id, skill_id)
- project_members: PRIMARY KEY (project_id, user_id)
(Not: applications tablosu dış referanslarda ve değerlendirme süreçlerinde tekil kimliğe ihtiyaç duyduğu için yapay application_id PK + UNIQUE (project_id, opportunity_id) yaklaşımı daha uygundur.)
## 7. PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL ve CHECK Kısıtları Nerelerde Kullanılmalıdır?
PostgreSQL 18 dokümantasyonuna göre kısıtların rolü ve kullanım yerleri şöyledir 23-28:
Kısıt Türü,İşlevi (PostgreSQL 18),ResearchHub'da Kullanım Yerleri
PRIMARY KEY,"UNIQUE + NOT NULL birleşimi olarak her satırı tekil tanımlar ve otomatik tekil B-tree indeks oluşturur 26, 28, 29.","Tüm 16 tablonun kimlik sütunları (user_id, project_id, (project_id, user_id) vb.)."
FOREIGN KEY,"Değerlerin hedef tablodaki PK veya UNIQUE sütunda var olmasını zorunlu kılarak referans bütünlüğünü korur 27, 30, 31.","users.role_id, tasks.project_id, expenses.budget_id, applications.opportunity_id vb. tüm ilişkiler."
UNIQUE,"Belirtilen sütun veya sütun grubundaki değerlerin tablo genelinde benzersiz olmasını sağlar 25, 32.","users(email), roles(role_name), skills(skill_name), budgets(project_id), applications(project_id, opportunity_id)."
NOT NULL,"Sütunun boş (NULL) değer almasını engeller; CHECK (col IS NOT NULL) yazımına göre PostgreSQL'de daha verimlidir 24, 33.","Zorunlu kimlik, ad, tutar, durum ve zaman damgası alanları."
CHECK,Yalnızca aynı satır içindeki değerleri sabitler veya deterministik ifadelerle doğrular 33-35.,"expenses(amount > 0), budgets(remaining_amount >= 0), tasks(priority BETWEEN 1 AND 4), opportunities(deadline_date >= start_date)."
Teknik Sınırlama: PostgreSQL CHECK kısıtları başka tablolardaki verilere veya alt sorgulara (subqueries) referans veremez; aksi takdirde veri tabanı tutarsız duruma düşebilir ve pg_dump/geri yükleme (restore) işlemleri başarısız olabilir 34, 36. Çapraz tablo doğrulamaları için FOREIGN KEY, UNIQUE veya özel Trigger / Stored Procedure kullanılmalıdır 34, 37.
## 8. Aynı Öğrencinin Bir Ekibe İki Defa Eklenmesi Nasıl Engellenir?
Bu kural tek bir tablo satırının tekilliği ile ilgili olduğundan, en güvenilir ve performanslı çözüm project_members tablosunda (project_id, user_id) üzerinde PRIMARY KEY (veya ayrı bir PK varsa UNIQUE (project_id, user_id)) tanımlamaktır 25, 28.

```sql

-- Bileşik PK otomatik olarak unique B-tree indeksi oluşturur
ALTER TABLE project_members
    ADD CONSTRAINT pk_project_members PRIMARY KEY (project_id, user_id);

```

- Başarılı Test Senaryosu:

```sql

INSERT INTO project_members (project_id, user_id, project_role)
VALUES (10, 42, 'Araştırmacı'); -- Başarılı (1 satır eklendi)

```

- Başarısız Test Senaryosu:

```sql

INSERT INTO project_members (project_id, user_id, project_role)
VALUES (10, 42, 'Analist');
-- Beklenen Hata: ERROR: duplicate key value violates unique constraint "pk_project_members"

```

## 9. Geçersiz Görev ve Proje Tarihleri Nasıl Engellenir?
- Aynı satır içi tarih kontrolleri (projects.target_end_date >= start_date veya opportunities.deadline_date >= start_date) doğrudan CHECK kısıtı ile çözülmelidir 35, 38.
- Çapraz tablo tarih kontrolleri (örneğin bir görevin tasks.due_date tarihinin bağlı olduğu projenin projects.start_date tarihinden önce olmaması) ise PostgreSQL CHECK kısıtı başka tabloya bakamadığı için BEFORE INSERT OR UPDATE Trigger ile uygulanmalıdır 34, 36, 37.

```sql

-- 1) Satır içi kontrol (CHECK)
ALTER TABLE projects
    ADD CONSTRAINT chk_project_dates
    CHECK (target_end_date IS NULL OR target_end_date >= start_date);

-- 2) Çapraz tablo kontrolü (Trigger - CHECK kullanılamaz)
CREATE OR REPLACE FUNCTION fn_validate_task_dates()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_proj_start DATE;
BEGIN
    IF NEW.due_date IS NOT NULL THEN
        SELECT start_date INTO v_proj_start
        FROM projects WHERE project_id = NEW.project_id;

        IF NEW.due_date < v_proj_start THEN
            RAISE EXCEPTION 'Görev teslim tarihi (%), proje başlangıç tarihinden (%) önce olamaz.',
                NEW.due_date, v_proj_start;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_task_dates
BEFORE INSERT OR UPDATE OF due_date, project_id ON tasks
FOR EACH ROW EXECUTE FUNCTION fn_validate_task_dates();

```

- Başarılı Test Senaryosu: Proje start_date = '2026-10-01', target_end_date = '2027-01-15' ve görev due_date = '2026-11-20' olarak eklenir.
- Başarısız Test Senaryosu: projects tablosuna target_end_date = '2026-09-01' eklenmeye çalışıldığında chk_project_dates reddeder; tasks tablosuna due_date = '2026-09-15' girildiğinde trg_validate_task_dates hata fırlatır.
## 10. Negatif Bütçe ve Harcama Değerleri Nasıl Engellenir?
Negatif değerlerin önlenmesi tamamen satır içi alan doğrulamasıdır; bu nedenle CHECK kısıtı en hızlı ve değişmez (immutable) korumayı sağlar 23, 37.

```sql

ALTER TABLE budgets
    ADD CONSTRAINT chk_budget_amounts
    CHECK (allocated_amount >= 0 AND remaining_amount >= 0 AND remaining_amount <= allocated_amount);

ALTER TABLE expenses
    ADD CONSTRAINT chk_expense_positive_amount
    CHECK (amount > 0);

```

- Başarılı Test Senaryosu: allocated_amount = 25000.00, remaining_amount = 25000.00 ile bütçe açılır; amount = 1250.50 ile harcama girilir.
- Başarısız Test Senaryosu: INSERT INTO expenses (..., amount) VALUES (..., -500.00); komutu chk_expense_positive_amount kısıtı tarafından reddedilir.
## 11. Ekip Kapasitesinin Aşılması Nasıl Engellenir?
Bir projedeki maksimum ekip üyesi sayısı (opportunities.max_team_size veya proje bazlı max_members limiti), mevcut üye sayısının (COUNT(*)) sayılmasını ve eşzamanlı eklemelerde yarış durumunun (race condition) önlenmesini gerektirir. PostgreSQL CHECK kısıtı COUNT(*) veya başka tablo sorgusu yapamadığı için 34, 36, BEFORE INSERT Trigger içinde ana proje satırını SELECT ... FOR UPDATE ile kilitleyip mevcut aktif üye sayısını kontrol etmek gerekir 39-41.

```sql

CREATE OR REPLACE FUNCTION fn_enforce_team_capacity()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_active_count INTEGER;
    v_max_capacity SMALLINT := 5; -- Örn. proje veya çağrıdan okunan kapasite
BEGIN
    -- Eşzamanlı eklemeleri sıraya sokmak için proje satırını kilitle
    PERFORM 1 FROM projects WHERE project_id = NEW.project_id FOR UPDATE;

    SELECT COUNT(*) INTO v_active_count
    FROM project_members
    WHERE project_id = NEW.project_id AND is_active = true;

    IF NEW.is_active AND v_active_count >= v_max_capacity THEN
        RAISE EXCEPTION 'Proje (%) ekip kapasitesi (%) dolmuştur.', NEW.project_id, v_max_capacity;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_enforce_team_capacity
BEFORE INSERT OR UPDATE OF is_active ON project_members
FOR EACH ROW EXECUTE FUNCTION fn_enforce_team_capacity();

```

- Başarılı Test Senaryosu: Kapasitesi 5 olan projeye 5. aktif üye sorunsuz eklenir.
- Başarısız Test Senaryosu: 6. aktif üye eklenmek istendiğinde trigger işlemi RAISE EXCEPTION ile iptal eder ve ROLLBACK gerçekleşir.
## 12. Aynı Yarışmaya Tekrar Başvuru Yapılması Nasıl Kontrol Edilir?
Bir projenin aynı yarışma çağrısına birden fazla kez başvurmasını engellemek için applications tablosunda UNIQUE (project_id, opportunity_id) kısıtı tanımlanır 25. Eğer geri çekilen (withdrawn) başvurulara yeniden başvuru izni verilecekse, kısmi tekil indeks (CREATE UNIQUE INDEX ... WHERE status <> 'withdrawn') tercih edilebilir. Ayrıca çağrının son başvuru tarihinin geçip geçmediği (opportunities.deadline_date) saklı yordam veya trigger ile kontrol edilir.

```sql

ALTER TABLE applications
    ADD CONSTRAINT uq_project_opportunity UNIQUE (project_id, opportunity_id);

```

- Başarılı Test Senaryosu: Proje 10, çağrı 3 için ilk başvurusunu yapar (submitted).
- Başarısız Test Senaryosu: Aynı proje 10, çağrı 3 için ikinci kez INSERT INTO applications çalıştırdığında uq_project_opportunity ihlal hatası alınır.
## 13. Birden Fazla Tabloyu Etkileyen İş Kuralları Nasıl Güvenli Biçimde Uygulanır?
Bütçe onayı gibi birden fazla tabloyu (expenses ve budgets) güncelleyen kurallar, PostgreSQL TRANSACTION blokları (BEGIN ... COMMIT / ROLLBACK) ve CREATE PROCEDURE (saklı yordam) içinde atomik olarak uygulanmalıdır 42-44. Böylece işlemler ya hep gerçekleşir ya da hata durumunda tamamen geri alınır 42, 43.

```sql

CREATE OR REPLACE PROCEDURE sp_approve_expense(
    p_expense_id BIGINT,
    p_approver_id BIGINT
)
LANGUAGE plpgsql AS $$
DECLARE
    v_budget_id BIGINT;
    v_amount    NUMERIC(12,2);
    v_remaining NUMERIC(12,2);
BEGIN
    -- 1. Harcama satırını kilitle
    SELECT budget_id, amount INTO v_budget_id, v_amount
    FROM expenses
    WHERE expense_id = p_expense_id AND approval_status = 'pending'
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Bekleyen harcama kaydı (%) bulunamadı.', p_expense_id;
    END IF;

    -- 2. Bütçe satırını kilitle ve bakiye kontrolü yap
    SELECT remaining_amount INTO v_remaining
    FROM budgets WHERE budget_id = v_budget_id FOR UPDATE;

    IF v_remaining < v_amount THEN
        RAISE EXCEPTION 'Yetersiz bütçe: Kalan %, Talep edilen %', v_remaining, v_amount;
    END IF;

    -- 3. İki tabloyu atomik güncelle
    UPDATE budgets
    SET remaining_amount = remaining_amount - v_amount, updated_at = now()
    WHERE budget_id = v_budget_id;

    UPDATE expenses
    SET approval_status = 'approved', approved_by = p_approver_id, approved_at = now()
    WHERE expense_id = p_expense_id;
END;
$$;

```

- Başarılı Test Senaryosu: remaining_amount = 5000, amount = 1500 iken CALL sp_approve_expense(101, 2); çalıştırılır; kalan bütçe 3500 olur ve harcama 'approved' durumuna geçer.
- Başarısız Test Senaryosu: remaining_amount = 1000, amount = 1500 iken CALL sp_approve_expense(102, 2); hata fırlatır; hem budgets hem expenses değişmeden kalır (ROLLBACK) 42, 43.
## 14. Eş Zamanlı İşlemlerden Kaynaklanan Veri Bütünlüğü Sorunları Nasıl Önlenir?
PostgreSQL'in varsayılan izolasyon seviyesi Read Committed'dir; bu seviyede iki paralel işlem aynı bütçeyi okuyup her ikisi de yeterli bakiye görerek bütçeyi aşabilir (write skew / lost update riski) 45-47. PostgreSQL'de eş zamanlılık kaynaklı bütünlük bozulmalarını önlemek için üç temel mekanizma kullanılır:
- Satır Düzeyi Kötümser Kilitleme (SELECT ... FOR UPDATE): Kritik bütçe veya kapasite satırlarını güncellemeden önce kilitleyerek paralel işlemlerin güncel, commit edilmiş veriyi beklemesini sağlar 39-41.
- Uygun İzolasyon Seviyesi (REPEATABLE READ veya SERIALIZABLE): Çoklu satır tutarlılığı gereken karmaşık işlemlerde SET TRANSACTION ISOLATION LEVEL SERIALIZABLE kullanılarak serileştirme anomalileri (serialization anomaly) ve hayalet okumalar (phantom read) tamamen engellenir 48-50. Not: SERIALIZABLE kullanan uygulama katmanı (FastAPI), 40001 (serialization_failure) hatası alındığında işlemi yeniden denemelidir (retry) 51, 52.
- Kilit Sıralaması (Deadlock Önleme): Birden fazla tabloyu kilitleyen yordamlarda kilitler her zaman sabit bir sırayla (örneğin önce budgets, sonra expenses veya her zaman artan ID sırasıyla) alınarak kilitlenme (deadlock) riski ortadan kaldırılır.

```sql

-- Eş zamanlı iki harcama onayında yarış durumunu önleyen güvenli blok:
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
CALL sp_approve_expense(101, 2); -- İçeride FOR UPDATE ile budgets satırını kilitler
COMMIT;

```

- Başarılı Test Senaryosu: İki paralel oturum 1000 TL kalan bütçeden aynı anda 700 TL ve 700 TL harcama onaylamaya çalışır. İlk oturum budgets satırını FOR UPDATE ile kilitler ve bakiyeyi 300 TL yapar; ikinci oturum kilidin açılmasını bekler, güncel 300 TL bakiyeyi okur ve Yetersiz bütçe hatasıyla güvenli biçimde geri alınır.
- Başarısız Test Senaryosu (Korumasız Tasarım): FOR UPDATE ve SERIALIZABLE kullanılmadan yapılan düz SELECT + UPDATE yaklaşımında her iki oturum da 1000 TL görüp bakiyeyi -400 TL veya tutarsız duruma düşürmeye çalışırdı (ancak son aşamada CHECK (remaining_amount >= 0) ikinci işlemi yakalasa bile approval_status güncellemesi kontrolsüz kalabilirdi).
🔍 İsterseniz bir sonraki adımda bu kuralları ve tabloları kapsayan uçtan uca PostgreSQL 18 kurulum betiğini (schema.sql), sentetik veri tohumlama dosyasını (seed.sql) ve EXPLAIN ANALYZE indeks optimizasyon senaryolarını hazırlayabiliriz.
