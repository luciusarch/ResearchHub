Önemli Not: Bu raporda sunulan PostgreSQL 18 güvenlik, yetkilendirme, Row-Level Security (RLS) ve veri maskeleme mimarisi ile test senaryoları henüz canlı bir veri tabanı veya uygulama sunucusunda çalıştırılmamış ve test edilmemiştir. Rapor boyunca kaynaklardan doğrudan elde edilen teknik ilkeler Kaynak Bulgusu ve [i] atıflarıyla, ResearchHub şemasına uyarlanan mimari yapılandırmalar ise Tasarım Önerisi etiketiyle birbirinden ayrılmıştır.
## 1. Veri Tabanı Güvenliği ve Erişim Kontrolü Temelleri (Konular 1–8)
### 1.1. Role-Based Access Control (RBAC) ve En Az Ayrıcalık İlkesi
- Kaynak Bulgusu: RBAC, izinlerin doğrudan bireysel kullanıcılara değil, kurumsal işlevlere karşılık gelen rollere atanmasını ve kullanıcıların bu rollere üye yapılmasını esas alır 1-3. İzinler ile kullanıcılar arasında bir ara katman oluşturan RBAC, rol hiyerarşileri (role-to-role) aracılığıyla yetki yönetimini, yetkilendirme devrini ve yetki geri alımını standartlaştırır 2, 3. En az ayrıcalık ilkesi (Principle of Least Privilege) ise her kullanıcıya, role veya uygulama sürecine yalnızca görevini yerine getirmesi için gereken asgari izinlerin verilmesini, gereksiz tüm yetkilerin kısıtlanmasını şart koşar 1, 2, 4.
### 1.2. PostgreSQL Database Roles, GRANT / REVOKE ve Sütun Düzeyi İzinler
- Kaynak Bulgusu: PostgreSQL'de roller küme genelinde tanımlanır ve işletim sistemi kullanıcılarından tamamen bağımsızdır 5. CREATE ROLE ile oturum açabilen (LOGIN) uygulama/sistem kullanıcıları veya oturum açamayan (NOLOGIN) grup rolleri oluşturulabilir; grup rollerine atanan yetkiler GRANT ile alt rollere devredilir (INHERIT) 6, 7.
- Kaynak Bulgusu: PostgreSQL'de nesne sahipliği dışında tüm yetkiler GRANT (ör. SELECT, INSERT, UPDATE, DELETE, EXECUTE, USAGE) ve REVOKE komutlarıyla yönetilir; özellikle PUBLIC sözde rolüne varsayılan olarak verilen gereksiz erişimlerin REVOKE ALL ON ... FROM PUBLIC ile kaldırılması gerekir 8, 9. Ayrıca PostgreSQL, GRANT SELECT (col1, col2) ON tablo TO rol ve GRANT UPDATE (col1) ON tablo TO rol sözdizimiyle sütun düzeyinde yetkilendirmeyi (column-level privileges) doğrudan destekler 10, 11.
- Tasarım Önerisi: ResearchHub'da PUBLIC rolünün tüm tablo ve fonksiyon yetkileri kapatılmalı; tablo bazlı yetkiler yalnızca işlevsel PostgreSQL grup rollerine (role_admin, role_coordinator, role_mentor, role_team_leader, role_student, role_evaluator, role_auditor) verilmelidir.
### 1.3. Row-Level Security (RLS) ve Tablo Sahibi / Ayrıcalıklı Rol Bypass Riski (Konu 4 ve 15)
- Kaynak Bulgusu: ALTER TABLE ... ENABLE ROW LEVEL SECURITY etkinleştirildiğinde, tablo üzerindeki tüm satır erişimleri CREATE POLICY ile tanımlanan kurallara tabi olur ve hiçbir politika yoksa varsayılan-reddet (default-deny) davranışı uygulanır 12. Birden fazla PERMISSIVE politika OR ile, RESTRICTIVE politikalar ise AND ile birleştirilir 13.
- Kaynak Bulgusu — Kritik Risk: PostgreSQL'de superuser yetkisine sahip roller ile BYPASSRLS özniteliğine sahip roller RLS politikalarını her zaman atlar (bypass eder) 14. Ayrıca tablo sahipleri (table owners) de varsayılan olarak RLS'ye tabi değildir; tablo sahibinin de RLS kurallarına uyması için mutlaka ALTER TABLE ... FORCE ROW LEVEL SECURITY çalıştırılmalıdır 14. Ek olarak, politika ifadeleri başka tablolara alt sorgu (SELECT) yapıyorsa eşzamanlı işlemlerde yarış durumu (race condition) kaynaklı bilgi sızıntısı riski doğabilir 15, 16; ayrıca hata üreten sorgularla (ör. sıfıra bölme) veya sızıntıya açık (non-leakproof) fonksiyonlarla yan kanal (side-channel) veri sızdırma riskine karşı dikkatli olunmalıdır 17, 18.
- Tasarım Önerisi:
- Şema nesnelerinin sahibi olan migrasyon/kurulum rolü (researchhub_owner) ile uygulama bağlantısı kuran çalışma zamanı rolü (researchhub_app) kesinlikle ayrı olmalıdır; researchhub_app rolüne asla SUPERUSER veya BYPASSRLS verilmemelidir.
- Ek bir savunma katmanı (defense in depth) olarak tüm hassas tablolarda (users, projects, tasks, budgets, expenses, applications, mentor_sessions) hem ENABLE ROW LEVEL SECURITY hem de FORCE ROW LEVEL SECURITY uygulanmalıdır.
### 1.4. Güvenli View Tasarımı, Veri Maskeleme ve Temel Tabloların Korunması (Konu 6 ve 7)
- Kaynak Bulgusu: Dinamik veri maskeleme (DDM), veri tabanındaki orijinal veriyi değiştirmeden sorgu anında yetkisiz kullanıcılara maskelenmiş çıktı sunar; statik maskeleme (SDM) ise test/geliştirme gibi canlı olmayan ortamlarda orijinal veriyi kalıcı olarak maskelenmiş kopyalarla değiştirir 19-21. Referans bütünlüğünü ve tutarlılığı korumak gereken durumlarda aynı girdiye her zaman aynı maskelenmiş çıktıyı üreten deterministik maskeleme tercih edilir 22, 23.
- Kaynak Bulgusu: Standart görünümlerde (view) kullanıcı kendi WHERE koşulunu veya hata üreten bir fonksiyonu iterek (pushdown) maskelenmemiş/filtrelenmemiş veriyi sızdırabilir; bu nedenle PostgreSQL'de güvenlik görünümlerinde WITH (security_barrier = true) ve çağıranın yetkilerini korumak için WITH (security_invoker = true) seçenekleri kritik önem taşır 17, 24. Ayrıca görünümler üzerinden yetki devri (WITH GRANT OPTION) zafiyetlerini önlemek için REVOKE ... CASCADE ve katı sahiplik kuralları uygulanmalıdır 25-27.
- Tasarım Önerisi — Maskelemenin Frontend'de Bırakılmaması ve Temel Tabloların Korunması:
- Veri maskeleme kesinlikle yalnızca React arayüzünde yapılmamalıdır; aksi halde tarayıcı ağ sekmesinden (DevTools) veya doğrudan API/DB sorgularından ham e-posta ve telefon verileri okunabilir.
- Temel Tablo İzolasyonu: users tablosundaki hassas sütunlara (email, phone, password_hash) doğrudan SELECT yetkisi role_student, role_evaluator, role_coordinator ve role_auditor rollerinden REVOKE edilmelidir.
- Bunun yerine, users tablosunu okuyabilen yetkili bir sahip üzerinden WITH (security_barrier = true) olarak tanımlanan v_masked_user_profiles görünümü açılır. Bu görünüm içinde PostgreSQL UDF'leri (fn_mask_email(email) → 'a***@mcbu.edu.tr', fn_mask_phone(phone) → '***-***-4567') çalışır; yalnızca role_admin veya kişinin kendi satırı (user_id = current_user_id) için maskesiz erişime izin verilir.
## 2. Uygulama Katmanı Güvenliği, Bağlam İlişkilendirme ve Denetim (Konu 9–14)
### 2.1. Parolaların Hashlenmesi ve JWT Tabanlı Kimlik Doğrulama (Konu 9 ve 12)
- Kaynak Bulgusu: FastAPI, standart OAuth2 tabanlı kimlik doğrulama akışını (OAuth2PasswordBearer), parola hashleme ve Bearer JWT token doğrulama mekanizmalarını yerleşik güvenlik araçlarıyla destekler ve iletişimin HTTPS üzerinden şifrelenmesini varsayar 28-30.
- Tasarım Önerisi:
- Parola Hashleme: users.password_hash sütununda düz metin veya zayıf MD5/SHA-256 yerine tuzlu ve bellek-yoğun Argon2id (veya en az bcrypt) kullanılmalıdır.
- JWT Yapısı: Oturum açma sonrasında kısa ömürlü (15–30 dk) bir JWT üretilir; payload içinde yalnızca sub (user_id), role (role_name) ve exp taşınır; hassas kişisel veriler JWT içine konulmaz.
### 2.2. Parametreli Sorgular ve SQL Injection Önleme (Konu 10)
- Kaynak Bulgusu: Kullanıcı girdilerini doğrudan SQL metnine birleştirmek (string concatenation) klasik ve UNION tabanlı SQL Injection saldırılarına yol açar 31, 32. En etkili savunma, SQL kod yapısını kullanıcı verisinden tamamen ayıran parametreli sorgular (prepared statements) kullanmaktır; buna ek olarak beyaz liste (whitelist) girdi doğrulaması, en az ayrıcalık ilkesi ve son kullanıcıya iç hata detaylarını gizleyen genel hata mesajları uygulanmalıdır 32, 33.
- Tasarım Önerisi: FastAPI veri erişim katmanında tüm sorgular psycopg / SQLAlchemy bind parametreleri (WHERE project_id = :project_id) veya CALL sp_approve_expense(:id, :actor) biçiminde çalıştırılmalı; dinamik tablo/sütun adı gereken yerlerde yalnızca önceden tanımlı Python Enum / beyaz liste eşleştirmesi yapılmalıdır.
### 2.3. Audit Log Güvenliği (Konu 11)
- Kaynak Bulgusu: Denetim kayıtları (auditing), sorumluluk (accountability) sağlamak ve şüpheli davranışları tespit etmek için kritik veri tabanı etkinliklerini kaydeder; denetim izlerinin ihmal edilmesi veya değiştirilebilir olması önemli bir güvenlik hatasıdır 4, 34.
- Tasarım Önerisi: audit_logs tablosu yalnızca ekleme yapılabilir (append-only) olarak tasarlanmalıdır:
- Tüm normal uygulama rollerinden UPDATE, DELETE ve TRUNCATE yetkileri REVOKE edilir.
- Kayıt ekleme işlemi doğrudan uygulama tarafından değil, SECURITY DEFINER tetikleyiciler (fn_write_audit_log()) aracılığıyla gerçekleştirilir.
- audit_logs üzerinde okuma (SELECT) yetkisi yalnızca role_admin ve role_auditor rollerine verilir.
### 2.4. Kullanıcı Kimliğinin DB ile İlişkilendirilmesi ve Bağlantı Havuzunda Bağlam Sızmasının Önlenmesi (Konu 13 ve 14)
- Kaynak Bulgusu: PostgreSQL'in çoklu işlem mimarisinde bağlantıların etkin yönetilmemesi CPU, bellek ve I/O darboğazlarına yol açtığından bağlantı havuzu (connection pooling) kullanımı kritik önem taşır 35. Öte yandan uygulama katmanındaki kimlik doğrulama sonrasında veri tabanı satır politikalarının doğru kullanıcıyı tanıması için oturum bağlamının (session context) veri tabanına güvenli biçimde iletilmesi gerekir 36.
- Tasarım Önerisi — Bağlantı Havuzu Bağlam Sızıntısı Önleme Protokolü:
- FastAPI, PostgreSQL'e tek bir NOINHERIT uygulama havuz kullanıcısı (researchhub_app) ile bağlanır; bu rolün doğrudan tablo erişimi yoktur, yalnızca SET ROLE ile iş rollerine geçiş yapabilir.
- Sızıntıyı Önleyen Transaction-Scoped Bağlam Kuralı: Bağlantı havuzunda (SQLAlchemy Pool veya PgBouncer transaction pooling) SET (oturum boyu geçerli) asla kullanılmamalıdır; aksi halde bir istekten kalan user_id veya rol sonraki isteğe sızar. Bunun yerine her FastAPI isteği tek bir transaction bloğu içinde açılır ve yalnızca o transaction bitiminde otomatik sıfırlanan SET LOCAL komutları çalıştırılır:

```sql

BEGIN;
SET LOCAL ROLE role_student;
SELECT set_config('app.current_user_id', '42', true); -- 'true' = is_local (sadece bu transaction için)
-- ... iş sorguları ve RLS kontrolleri ...
COMMIT; -- Transaction bittiğinde rol ve app.current_user_id otomatik sıfırlanır

```

- Ek güvence olarak bağlantı havuzuna iade edilmeden önce SQLAlchemy checkin olayında RESET ROLE; DISCARD TEMP; çalıştırılmalıdır.
## 3. Yedi Kullanıcı Rolü İçin Kapsamlı Erişim Matrisi
Aşağıdaki matris Tasarım Önerisi kapsamında her rolün Tablo / View, Satır (RLS), Sütun ve İşlem düzeyindeki yetkilerini en az ayrıcalık ilkesine göre tanımlar:
Rol (PostgreSQL Role),Erişebildiği Tablo / View,Satır Kapsamı (RLS Kuralı),Sütun Kısıtları & Maskeleme,İzinli İşlemler
Sistem Yöneticisi (role_admin),"Tüm iş tabloları, audit_logs, v_db_observatory_*",Tüm satırlar (USING (true)) (Ancak BYPASSRLS verilmez),password_hash hariç tüm sütunlar (maskesiz),"SELECT, INSERT, UPDATE, CALL tüm SP'ler (Kritik silme yerine arşivleme)"
Proje Koordinatörü (role_coordinator),"opportunities, applications, projects, v_masked_user_profiles, v_project_success_stats",Tüm açık/kapalı çağrılar ve bu çağrılara gelen başvurular,users.email/phone yalnızca maskeli (v_masked_user_profiles),"opportunities (INSERT, UPDATE), applications (SELECT, UPDATE durum), projects (SELECT)"
Akademik Danışman (role_mentor),"projects, tasks, milestones, research_resources, mentor_sessions, budgets, expenses, v_masked_user_profiles",Yalnızca mentor_id = current_user_id olan projelerin satırları,Danışmanı olduğu projede bütçe/harcama görünür; diğer kullanıcıların iletişim bilgileri maskeli,"Danışmanı olduğu projede mentor_sessions (INSERT, UPDATE), expenses (CALL sp_approve_expense), diğerlerinde SELECT"
Ekip Lideri (role_team_leader),"projects, project_members, project_skills, tasks, milestones, research_resources, budgets, expenses, applications, v_active_opportunities",Yalnızca leader_id = current_user_id veya üyesi olduğu projeler,Diğer öğrencilerin email/phone bilgisi v_masked_user_profiles üzerinden maskeli,"Proje/görev/kaynakça (INSERT, UPDATE), üye ekleme (CALL sp_add_project_member), başvuru (CALL sp_submit_application), harcama onayı"
Öğrenci (role_student),"v_active_opportunities, v_masked_user_profiles, projects, tasks, research_resources, mentor_sessions, expenses",Yalnızca project_members içinde aktif olduğu projelerin satırları + kendi users / user_skills satırı,Kendi profilini tam görür; diğer öğrencilerin e-posta/telefonu maskeli; budgets yalnızca özet,"Kendi profil/yetkinliğini UPDATE; üyesi olduğu projede görev durumu (CALL sp_update_task_status), kaynakça ve harcama talebi (INSERT)"
Değerlendirici (role_evaluator),"opportunities, applications, projects (özet), v_project_success_stats",Yalnızca kendisine atanmış (evaluator_id = current_user_id) başvurular ve ilgili proje özeti,"Öğrenci kişisel verileri (users.email, phone) ve budgets/expenses tamamen gizli","Atandığı applications satırlarında SELECT ve UPDATE (score, evaluation_notes, status) (sütun bazlı UPDATE)"
Salt Okunur Denetçi (role_auditor),"audit_logs, v_project_budget_summary, v_project_success_stats, v_masked_user_profiles, v_db_observatory_*",Tüm denetim ve özet satırları (salt okunur),"Kişisel iletişim bilgileri (email, phone) maskeli; password_hash erişimi yok","Yalnızca SELECT (INSERT, UPDATE, DELETE, CALL tamamen yasak)"
## 4. Başarılı ve Başarısız Yetkilendirme Test Senaryoları
Aşağıdaki test senaryoları Tasarım Önerisi olarak Pytest + PostgreSQL entegrasyon test paketinde doğrulanmak üzere tasarlanmıştır:
### Test 1: Sütun Bazlı Erişim ve Maskeleme Koruması (role_student vs role_admin)
- Başarısız Senaryo (Yetkisiz Temel Tablo Okuma):

```sql

BEGIN;
SET LOCAL ROLE role_student;
SELECT email, phone FROM users WHERE user_id = 99;
-- Beklenen Sonuç: ERROR: permission denied for table users (veya column email)
ROLLBACK;

```

- Başarılı Senaryo (Maskelenmiş View Üzerinden Okuma):

```sql

BEGIN;
SET LOCAL ROLE role_student;
SELECT full_name, masked_email, masked_phone FROM v_masked_user_profiles WHERE user_id = 99;
-- Beklenen Sonuç: ('Mehmet Demir', 'm***@ogr.cbu.edu.tr', '***-***-8899')
ROLLBACK;

```

### Test 2: Row-Level Security (RLS) İzolasyonu (projects / tasks)
- Başarısız Senaryo (Üye Olunmayan Projeye Erişim):

```sql

BEGIN;
SET LOCAL ROLE role_student;
SELECT set_config('app.current_user_id', '42', true);
SELECT * FROM tasks WHERE project_id = 999; -- 42 numaralı öğrenci 999'un üyesi değil
-- Beklenen Sonuç: 0 satır döner (hata vermeden RLS tarafından filtrelenir)
ROLLBACK;

```

- Başarılı Senaryo (Üye Olunan Projede Güncelleme):

```sql

BEGIN;
SET LOCAL ROLE role_student;
SELECT set_config('app.current_user_id', '42', true);
CALL sp_update_task_status(201, 'in_progress', 42); -- 201, öğrencinin üye olduğu projede
-- Beklenen Sonuç: Başarılı güncelleme
ROLLBACK;

```

### Test 3: Değerlendirici Sütun Kısıtı ve Salt Okunur Denetçi Kısıtı
- Başarısız Senaryo (role_evaluator Bütçe/Başvuru Sahibi Değiştirme Girişimi):
- role_evaluator rolü UPDATE applications SET project_id = 5 WHERE application_id = 12; çalıştırdığında sütun düzeyindeki GRANT UPDATE (score, evaluation_notes, status) kısıtı nedeniyle permission denied for column project_id hatası alır.
- Başarısız Senaryo (role_auditor Yazma ve Denetim Kaydı Silme Girişimi):
- role_auditor rolü DELETE FROM audit_logs WHERE audit_id = 1; çalıştırdığında permission denied for table audit_logs hatası alır; ancak SELECT * FROM audit_logs LIMIT 10; başarılı olur.
### Test 4: Bağlantı Havuzu Bağlam Sızması Testi (Pytest / FastAPI)
- Başarılı İzolasyon Senaryosu: Ardışık iki HTTP isteği aynı veri tabanı havuz bağlantısını kullanır:
- İstek 1 (role_admin JWT ile): /api/v1/admin/audit-logs → 200 OK.
- İstek 2 (role_student JWT ile, aynı havuz bağlantısı üzerinde): /api/v1/admin/audit-logs → SET LOCAL ROLE role_student uygulandığı için 403 Forbidden (veya DB'de 0 satır/izin reddi); önceki role_admin bağlamı sızmaz.
## 5. Database Observatory Modülünün Güvenli Tasarımı
- Kaynak Bulgusu: Database Observatory modülü yetkili kullanıcılar için veri tabanı nesnelerini, kısıt (constraint) yapılarını, view, stored procedure, kullanıcı tanımlı fonksiyon ve sorgu performans analizlerini göstermekle görevlidir; sistem normal kullanıcılara kontrolsüz SQL çalıştırma yetkisi vermemelidir 37, 38.
- Tasarım Önerisi: Rastgele SQL çalıştırılmasını %100 engelleyen güvenli mimari 4 kurala dayanır:
- Sıkı Rol Kapısı: FastAPI /api/v1/observatory/* uç noktalarına yalnızca role_admin ve salt-okunur role_auditor erişebilir; diğer tüm roller 403 Forbidden alır.
- Serbest SQL Giriş Alanı Yoktur (Zero Arbitrary SQL): Arayüzde kullanıcının SQL yazıp gönderebileceği bir metin kutusu bulunmaz; bunun yerine önceden tanımlanmış beyaz listeli (allowlisted) katalog görünümleri (v_obs_tables_constraints, v_obs_routines, v_obs_indexes) ve sabit senaryo kimlikleri (scenario_id: 1..5) seçilir.
- İzole Katalog Rolü: Observatory servisi veri tabanında yalnızca pg_catalog, information_schema, pg_stat_user_indexes ve pg_stat_statements üzerinde okuma iznine sahip özel bir salt-okunur rol kullanır; users veya expenses satırlarına erişemez.
- Güvenli EXPLAIN (FORMAT JSON) Yürütmesi: Seçilen sabit senaryo için EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) yalnızca salt-okunur SELECT senaryolarında (veya yazma senaryoları için BEGIN; EXPLAIN ...; ROLLBACK; içinde) çalıştırılır; dönen JSON çıktısı yalnızca yürütme planı ve tampon metriklerini içerdiğinden tablo verisi sızdırmaz.
🛡️ İsterseniz bir sonraki adımda, tüm bu güvenlik kurallarını (RBAC rolleri, FORCE ROW LEVEL SECURITY politikaları, security_barrier maskeleme view'ları, SET LOCAL FastAPI bağımlılığı ve audit_logs tetikleyicileri) içeren tamamlayıcı PostgreSQL 18 güvenlik DDL betiğini (security_rls_masking.sql) hazırlayabilirim.
