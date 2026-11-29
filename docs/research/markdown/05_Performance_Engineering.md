Önemli Uyarı: Bu raporda sunulan tüm indeks tasarımları, sorgu optimizasyonu örnekleri, benchmark planı ve Database Observatory mimarisi henüz canlı bir PostgreSQL 18 sunucusunda çalıştırılmamış ve gerçek verilerle test edilmemiştir. Kullanıcı talebi doğrultusunda, test yapılmadan herhangi bir tahmini yürütme süresi (ms) veya TPS performans değeri üretilmemiştir.
## 1. PostgreSQL Sorgu Performansı ve Optimizasyon Stratejilerinin Değerlendirilmesi
### 1.1. B-tree, GIN ve Diğer PostgreSQL İndeks Türleri
PostgreSQL 18; B-tree, Hash, GiST, SP-GiST, GIN ve BRIN indeks yöntemlerini destekler 1, 2.
- B-tree (Varsayılan): Eşitlik ve aralık sorgularını (=, <, >, BETWEEN, IN, IS NULL, IS NOT NULL) ve sıralama (ORDER BY) işlemlerini destekler 3, 4. Çok düşük kardinaliteye sahip (örneğin %50/%50 dağılımlı boolean) sütunlarda seçicilik sağlamadığı için uygun değildir 3, 5.
- GIN (Generalized Inverted Index): JSONB, diziler (arrays) ve tam metin araması (full-text search) için kapsama ve eleman düzeyi sorguları destekler; ancak yazma maliyetleri daha yüksektir ve boyutu büyüktür 6, 7.
- Partial (Kısmi) ve Covering (INCLUDE) İndeksler: Kısmi indeksler yalnızca belirli bir WHERE koşulunu sağlayan satır alt kümesini indeksler 1, 7. Covering indeksler ise INCLUDE ile yaprak düğümlere ek sütunlar ekleyerek tablonun kendisine (heap) gitmeden Index-Only Scan yapılmasına imkân tanır 8-10.
- BRIN (Block Range Index): Fiziksel olarak sıralı büyük tablolarda (örneğin yalnızca ekleme yapılan audit_logs.changed_at zaman damgası sütununda) her blok aralığı için yalnızca minimum ve maksimum değerleri tutar; boyutu çok küçüktür 6, 7, 11.
- Hash, GiST ve SP-GiST: Hash indeksler yalnızca eşitlik kontrollerini destekler (aralık veya sıralama desteklemez) 4. GiST ve SP-GiST ise geometrik, uzamsal, hiyerarşik veya doğal dil işleme gibi karmaşık veri tipleri için kullanılır 11.
### 1.2. Primary Key ve Unique Constraint ile Otomatik Oluşturulan İndeksler
PostgreSQL'de UNIQUE indeksler sütunlardaki mükerrer değerleri engelleyerek veri bütünlüğünü korur 12. Mevcut erişim yöntemleri arasında benzersiz (unique) indeksleri yalnızca B-tree destekler 13. Bu nedenle ResearchHub şemasındaki tüm PRIMARY KEY ve UNIQUE kısıtları (users.email, roles.role_name, budgets.project_id, applications(project_id, opportunity_id) vb.) üzerinde ek bir CREATE INDEX yazmaya gerek kalmadan otomatik olarak benzersiz B-tree indeksleri oluşur; pg_stat_user_indexes incelemelerinde NOT i.indisunique filtresiyle bu bütünlük indekslerinin yanlışlıkla silinmesi önlenmelidir 14.
### 1.3. Foreign Key Sütunlarının İndekslenmesi
Referans bütünlüğü sağlayan yabancı anahtar (foreign key) kısıtları, referans verilen/alan sütunlarda indeks bulunduğunda JOIN sorgularını ve kademeli güncelleme/silme (CASCADE / RESTRICT) işlemlerini çok daha verimli hale getirir 12. ResearchHub'da tasks(project_id), tasks(assignee_id), expenses(budget_id), applications(opportunity_id) gibi tüm FK sütunlarına açıkça B-tree indeks tanımlanmalıdır.
### 1.4. Bileşik (Composite / Multicolumn) İndeks Kullanımı
PostgreSQL'de yalnızca B-tree, GiST, GIN ve BRIN çok sütunlu indeksleri destekler (en fazla 32 sütun) 15. B-tree bileşik indekslerinde sütun sırası kritiktir: (a, b) üzerindeki bir indeks a tek başına, a ve b birlikte veya a eşitliği ile b aralığı içeren sorgularda etkindir; ancak yalnızca b filtrelerinde klasik olarak verimli değildir 8, 16. Genel kural olarak en seçici sütun veya eşitlik filtresindeki sütun başa, aralık (<, >, BETWEEN) sütunu sona konulmalıdır 8. Ayrıca PostgreSQL 18, öndeki sütunda az sayıda farklı değer olduğunda yalnızca sonraki sütunu filtreleyen sorgular için skip scan optimizasyonunu desteklemektedir 6, 16, 17.
### 1.5. Kısmi (Partial) İndeks Kullanımı
Kısmi indeks, WHERE koşulu ile tablonun yalnızca sık sorgulanan bir alt kümesini indeksler 1, 7. Tipik iş yükünün ilgilenmediği satırları dışarıda bıraktığı için hem indeks boyutunu hem de bakım/yazma maliyetini düşürür 18, 19. WHERE ifadesinde alt sorgular ve kümeleme (aggregate) fonksiyonları kullanılamaz; yalnızca IMMUTABLE fonksiyon ve operatörlere izin verilir 20. ResearchHub'da opportunities tablosunda yalnızca status = 'open' olan çağrıları veya expenses tablosunda approval_status = 'pending' olan talepleri indekslemek için idealdir.
### 1.6. Metin Arama Optimizasyonu
Standart B-tree indeksleri önek eşleşmelerini (LIKE 'prefix%') hızlandırabilir, ancak bunun için veritabanının C locale'inde olması veya indeksin text_pattern_ops operatör sınıfıyla oluşturulması gerekir 3. Ortadan eşleşme, çoklu anahtar kelime veya tam metin aramalarında (örneğin research_resources başlık/notları veya opportunities açıklamaları) B-tree yetersiz kalır; bunun yerine GIN indeksi tam metin aramasını (tsvector) ve dizi/JSONB aramalarını destekler 6, 7.
### 1.7. JOIN Sorgularının Performansı
PostgreSQL sorgu planlayıcısı JOIN işlemleri için üç temel düğüm kullanır 21, 22:
- Nested Loop: Dış tablodaki her satır için iç tabloyu tarar; iç tablo küçük veya indekslenmişse çok verimlidir, aksi halde pahalıdır 22.
- Hash Join: Küçük ilişkiden bellekte bir hash tablosu oluşturup büyük ilişkiyi tarar; JOIN sütununda uygun indeks olmayan büyük tablolarda iyi çalışır 22. work_mem ayarı hash ve sıralama işlemlerinin diske taşmadan bellekte kalmasını sağlar 23, 24.
- Merge Join: Her iki girdinin de JOIN anahtarına göre sıralı olmasını gerektirir; önceden sıralanmış büyük veri setlerinde etkindir 22.
### 1.8. EXPLAIN ve EXPLAIN ANALYZE Kullanımı
Yalın EXPLAIN komutu sorguyu çalıştırmaz; yalnızca planlayıcının maliyet modelini, tahmini satır sayılarını, tarama yöntemlerini ve JOIN türlerini döndürür 21, 25. EXPLAIN ANALYZE ise ifadeyi gerçekten çalıştırarak düğüm bazında gerçek duvar saati sürelerini (actual time) ve gerçek satır sayılarını (actual rows) toplar 25. Önemli kural: EXPLAIN ANALYZE sorguyu yürüttüğü için üretim ortamında yoğun yük altında UPDATE veya DELETE gibi yazma sorgularında çalıştırılmamalıdır (testlerde mutlaka BEGIN; EXPLAIN ANALYZE ...; ROLLBACK; içinde kullanılmalıdır) 26.
### 1.9. EXPLAIN (ANALYZE, BUFFERS) Çıktılarının Yorumlanması
EXPLAIN (ANALYZE, BUFFERS) çıktısını doğru okumak için şu teknik kurallara dikkat edilmelidir:
- Döngü (loops=N) Çarpanı: Bir düğümde loops=N göründüğünde, hem actual time hem de actual rows değerleri N ile çarpılarak üst düğüme katkısı hesaplanmalıdır; bunu atlamak en yaygın okuma hatasıdır 27.
- Maliyet (cost) vs. Gerçek Süre (actual time): cost milisaniye değil, planlayıcı birimidir; yalnızca aynı plan içindeki düğümleri kıyaslamak için kullanılır 27.
- Tahmini vs. Gerçek Satırlar: Tahmini ve gerçek satırlar arasında büyük fark varsa istatistikler eskimiştir (ANALYZE gerekir), veri çarpıktır veya sütunlar korelasyonludur 28, 29.
- Tamponlar (BUFFERS): shared hit verinin PostgreSQL paylaşımlı önbelleğinden (shared_buffers), shared read ise işletim sistemi önbelleğinden veya diskten okunduğunu gösterir 29, 30. Yüksek shared read, çalışma kümesinin belleğe sığmadığına veya indeks yerine sıralı tarama (Seq Scan) yapıldığına işaret eder 29, 30.
- Özel Düğüm Artefaktları: BitmapAnd ve BitmapOr düğümleri her zaman actual rows = 0 raporlar (hata değildir); LIMIT ise taramayı erken durdurduğu için tahmin ile gerçek satır sayısı arasında beklenen bir fark oluşturur 31, 32.
### 1.10. Sayfalama (Pagination) Stratejileri
FastAPI dokümantasyonunda temel listeleme uç noktaları için offset ve limit parametreleriyle sayfalama örneği gösterilmektedir 33. Ancak ResearchHub gibi büyüyen tablolarda (10.000 – 100.000+ satır) yüksek OFFSET değerleri PostgreSQL'in önceki tüm satırları tarayıp atmasına neden olur. Tasarım Önerisi: Yüksek hacimli listelemelerde (tasks, audit_logs, opportunities) OFFSET yerine indekslenmiş son kayıt kimliği/tarihi üzerinden filtreleyen Keyset (Cursor) Pagination (WHERE (created_at, id) < (:cursor_ts, :cursor_id) ORDER BY created_at DESC, id DESC LIMIT :limit) kullanılmalıdır.
### 1.11. N+1 Sorgu Probleminin Önlenmesi
pg_stat_statements analizlerinde vurgulandığı üzere, tekil olarak çok hızlı görünen (örneğin 50 ms) bir sorgunun saatte 10.000 kez çağrılması toplamda 500 saniyelik yürütme maliyetine yol açarak nadir çalışan yavaş bir sorgudan çok daha büyük darboğaz oluşturabilir 34. FastAPI + SQLAlchemy/SQLModel katmanında bir proje listesi çekerken her proje için döngü içinde ayrı tasks veya project_members sorgusu atmak (N+1 problemi) bu tür aşırı çağrı yüküne neden olur. Tasarım Önerisi: İlişkili veriler tek bir JOIN sorgusu, önceden tanımlı VIEW (v_project_progress, v_team_workload) veya WHERE project_id = ANY(:ids) toplu sorgusuyla tek gidiş-dönüşte alınmalıdır.
### 1.12. İndekslerin Yazma Performansı ve Depolama Maliyetleri
Her yeni indeks, INSERT, UPDATE ve DELETE işlemlerinde indeks yapısının da güncellenmesini gerektirdiği için yazma maliyetini ve disk I/O'sunu artırır; ayrıca autovacuum iş yükünü ve ölü satır (dead tuple) şişmesini büyütür 14, 35, 36. PostgreSQL, indekslenmemiş sütunlar güncellendiğinde satır içi hızlı güncelleme yapan HOT (Heap-Only Tuples) optimizasyonunu uygular; ancak tablo çok fazla indekse sahipse veya güncellenen sütunlar indeksliyse HOT mekanizması devre dışı kalır 35. Bu nedenle yalnızca sorgu desenlerinin gerektirdiği sütunlar indekslenmeli 5 ve pg_stat_user_indexes üzerinden idx_scan = 0 olan kullanılmayan indeksler tespit edilip kaldırılmalıdır 14.
### 1.13. Sorgu İstatistikleri (pg_stat_statements ve ANALYZE)
En çok kaynak tüketen sorguları tespit etmek için pg_stat_statements eklentisi etkinleştirilmeli ve total_exec_time (toplam süre), mean_exec_time (ortalama süre), calls (çağrı sayısı) ile rows sütunları izlenmelidir 28, 34. Ayrıca PostgreSQL planlayıcısının doğru karar vermesi için tablo istatistiklerinin (pg_statistic) güncel tutulması şarttır; büyük veri yüklemelerinden veya indeks değişikliklerinden sonra mutlaka ANALYZE çalıştırılmalıdır 5, 37.
### 1.14. Veri Tabanı Bağlantı Havuzu Yönetimi
PostgreSQL çoklu işlem (multi-process) mimarisine sahip olduğu için çok sayıda eşzamanlı açık bağlantı CPU çekişmesine, aşırı bağlam değiştirmeye (context switching), yüksek bellek tüketimine ve disk I/O darboğazlarına yol açar 38, 39. Özellikle work_mem ayarı işlem ve paralel işçi başına uygulandığından, çok sayıda eşzamanlı bağlantı bellek baskısını katlar 23. PgBouncer gibi bir bağlantı havuzu (connection pooler) önceden açılmış sınırlı sayıdaki bağlantıyı yeniden kullanarak bağlantı kurma/kapama maliyetini düşürür 40, 41. Bununla birlikte max_connections sınırlandırılmalı, shared_buffers (genellikle RAM'in %25'i) ve effective_cache_size (genellikle RAM'in %75'i) donanıma göre ayarlanmalıdır 39, 42.
## 2. ResearchHub İçin Performans Açısından Kritik 5 Sorgu Senaryosu
Aşağıdaki 5 senaryo, bir önceki aşamada tasarlanan 16 tablolu ResearchHub şeması esas alınarak belirlenmiştir.
### Senaryo 1: Aktif Yarışma Çağrılarının Kategori ve Son Başvuru Tarihine Göre Filtrelenmesi
- Sorgu Amacı: Opportunity Center ve Dashboard ekranlarında yalnızca başvuruya açık (status = 'open') ve süresi geçmemiş çağrıları kalan gün sırasıyla hızlıca listelemek.
- Kullanılan Tablolar: opportunities
- Önerilen İndeks (Partial + Composite B-tree):

```sql

CREATE INDEX idx_opportunities_open_cat_deadline
ON opportunities (category, deadline_date)
WHERE status = 'open';

```

- Gerekçe: Arşivlenmiş veya kapanmış çağrıları indeks dışı bırakarak indeksi küçük tutar 1, 19; eşitlik (category) sütununu başa, aralık (deadline_date >= CURRENT_DATE) sütununu sona alır 8.
- Optimizasyon Öncesi SQL (Tam Tablo Taraması / Geçici Sıralama Riski):

```sql

SELECT opportunity_id, title, organizer, deadline_date
FROM opportunities
WHERE status = 'open' AND category = 'AI' AND deadline_date >= CURRENT_DATE
ORDER BY deadline_date ASC;

```

- Optimizasyon Sonrası SQL (Keyset Pagination + Covering Kısmi İndeks Kullanımı):

```sql

-- İsteğe bağlı Covering (INCLUDE) ile Index-Only Scan hedeflenir:
-- CREATE INDEX idx_opp_open_cov ON opportunities (category, deadline_date, opportunity_id)
-- INCLUDE (title, organizer) WHERE status = 'open';
SELECT opportunity_id, title, organizer, deadline_date
FROM opportunities
WHERE status = 'open'
  AND category = 'AI'
  AND deadline_date >= CURRENT_DATE
  AND (deadline_date, opportunity_id) > ('2026-12-01', 0)
ORDER BY deadline_date ASC, opportunity_id ASC
LIMIT 20;

```

- Veri Üretim Stratejisi: generate_series ile %70 'closed'/'archived', %30 'open' dağılımlı sentetik çağrı kayıtları üretilir.
- Ölçüm Yöntemi: ANALYZE opportunities; sonrası EXPLAIN (ANALYZE, BUFFERS) ile Seq Scan → Index Scan / Index Only Scan dönüşümü ve shared hit/read değişimi gözlenir 5, 28.
### Senaryo 2: Proje Kanban Panosu Görevlerinin ve İlerleme Durumunun Çekilmesi
- Sorgu Amacı: Project Workspace modülünde seçilen projenin aktif görevlerini durum ve öncelik sırasına göre getirmek (N+1 sorgusu olmadan atanan kullanıcı adını dahil ederek).
- Kullanılan Tablolar: tasks, users
- Önerilen İndeks (Composite + Covering B-tree):

```sql

CREATE INDEX idx_tasks_proj_status_prio
ON tasks (project_id, kanban_status, priority DESC)
INCLUDE (title, assignee_id, due_date);

```

- Optimizasyon Öncesi SQL (N+1 Deseni / Eksik İndeks):

```sql

-- 1. sorgu: SELECT * FROM tasks WHERE project_id = 10;
-- Ardından her satır için döngüde: SELECT full_name FROM users WHERE user_id = :assignee_id;

```

- Optimizasyon Sonrası SQL (Tekil JOIN + İndeks Hizalı Sıralama):

```sql

SELECT t.task_id, t.title, t.kanban_status, t.priority, t.due_date, u.full_name AS assignee_name
FROM tasks t
LEFT JOIN users u ON u.user_id = t.assignee_id
WHERE t.project_id = 10
  AND t.kanban_status IN ('todo', 'in_progress', 'review')
ORDER BY t.priority DESC;

```

- Veri Üretim Stratejisi: Projeler başına ortalama 20–50 görev olacak şekilde sentetik tasks kayıtları üretilir.
- Ölçüm Yöntemi: İndeks öncesi/sonrası EXPLAIN (ANALYZE, BUFFERS) ile Sort düğümünün ve Seq Scan'in ortadan kalktığı doğrulanır.
### Senaryo 3: Araştırma Kütüphanesinde Tam Metin Arama (Research Library)
- Sorgu Amacı: Makale başlığı ve araştırma notları içinde anahtar kelime aramak.
- Kullanılan Tablolar: research_resources
- Önerilen İndeks (Generated tsvector + GIN İndeksi):

```sql

ALTER TABLE research_resources
ADD COLUMN search_vector tsvector
GENERATED ALWAYS AS (
    to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(research_notes, ''))
) STORED;

CREATE INDEX idx_resources_search_gin ON research_resources USING GIN (search_vector);

```

- Optimizasyon Öncesi SQL (ILIKE '%...%' ile İndeks Kullanamayan Tarama):

```sql

SELECT resource_id, title, doi
FROM research_resources
WHERE project_id = 10
  AND (title ILIKE '%masking%' OR research_notes ILIKE '%masking%');

```

- Optimizasyon Sonrası SQL (GIN Destekli @@ Operatörü):

```sql

SELECT resource_id, title, doi
FROM research_resources
WHERE project_id = 10
  AND search_vector @@ plainto_tsquery('simple', 'masking');

```

- Veri Üretim Stratejisi: Akademik terimler içeren sentetik başlık ve özet metinleri research_resources tablosuna yüklenir.
- Ölçüm Yöntemi: EXPLAIN (ANALYZE, BUFFERS) çıktısında Bitmap Index Scan on idx_resources_search_gin kullanımı ve tampon okuma sayıları karşılaştırılır.
### Senaryo 4: Smart Team Builder İçin Yetkinlik Bazlı Aday Eşleştirme
- Sorgu Amacı: Bir projenin aradığı yetkinliklere sahip, haftalık müsaitliği yeterli aktif öğrencileri uyumluluk skoruna göre sıralamak.
- Kullanılan Tablolar: project_skills, user_skills, users
- Önerilen İndeks (Bileşik Ters İndeks):
- (Not: user_skills PK'sı (user_id, skill_id) sırasındadır; skill_id üzerinden ters arama için (skill_id, proficiency_level, user_id) indeksi gerekir.)

```sql

CREATE INDEX idx_user_skills_skill_prof
ON user_skills (skill_id, proficiency_level DESC)
INCLUDE (user_id);

```

- Optimizasyon Öncesi SQL (Tam users Taraması Üzerinden Skaler UDF Çağrısı):

```sql

SELECT u.user_id, u.full_name, fn_calculate_team_compatibility(u.user_id, 10) AS score
FROM users u
WHERE u.is_active = true
ORDER BY score DESC
LIMIT 10;

```

- Optimizasyon Sonrası SQL (Aday Havuzunu İndeksle Daraltan Kümeleme):

```sql

SELECT u.user_id, u.full_name,
       ROUND(SUM(LEAST(us.proficiency_level::numeric / ps.min_proficiency, 1.0)) * 100.0
             / (SELECT COUNT(*) FROM project_skills WHERE project_id = 10), 2) AS match_score
FROM project_skills ps
JOIN user_skills us ON us.skill_id = ps.skill_id
JOIN users u ON u.user_id = us.user_id AND u.is_active = true
WHERE ps.project_id = 10
GROUP BY u.user_id, u.full_name
ORDER BY match_score DESC
LIMIT 10;

```

- Veri Üretim Stratejisi: Öğrenci başına 3–8 rastgele beceri atayan sentetik user_skills verisi üretilir.
- Ölçüm Yöntemi: EXPLAIN (ANALYZE, BUFFERS) ile her iki sorgunun Execution Time ve loops değerleri karşılaştırılır.
### Senaryo 5: Denetim Kayıtları (audit_logs) Tarih Aralığı Raporlaması
- Sorgu Amacı: Administration modülünde son 7 gün içindeki kritik tablo değişikliklerini incelemek.
- Kullanılan Tablolar: audit_logs
- Önerilen İndeks (BRIN İndeksi):

```sql

CREATE INDEX idx_audit_logs_changed_at_brin
ON audit_logs USING BRIN (changed_at) WITH (pages_per_range = 64);

```

- Gerekçe: audit_logs yalnızca ekleme yapılan (append-only) ve changed_at değerinin fiziksel satır sırasını takip ettiği bir tablodur; BRIN çok küçük depolama maliyetiyle ilgisiz blokları atlar 6, 7.
- Optimizasyon Öncesi SQL (İndekssiz Tam Tablo Taraması):

```sql

SELECT audit_id, actor_id, table_name, action_type, changed_at
FROM audit_logs
WHERE changed_at >= now() - interval '7 days'
ORDER BY changed_at DESC
LIMIT 50;

```

- Optimizasyon Sonrası SQL (Keyset + BRIN Destekli Sorgu):

```sql

SELECT audit_id, actor_id, table_name, action_type, changed_at
FROM audit_logs
WHERE changed_at >= now() - interval '7 days'
  AND audit_id < :last_seen_audit_id
ORDER BY changed_at DESC, audit_id DESC
LIMIT 50;

```

- Veri Üretim Stratejisi: Tarih sırasına göre artan sentetik audit_logs kayıtları eklenir.
- Ölçüm Yöntemi: pg_relation_size() ile B-tree vs. BRIN indeks boyutları ve EXPLAIN (ANALYZE, BUFFERS) ile taranan blok sayıları kıyaslanır.
## 3. Tekrarlanabilir Benchmark Planı (1.000, 10.000 ve 100.000 Kayıt Seviyeleri)
Bu plan, Docker Compose altındaki izole PostgreSQL 18 konteynerinde deterministik ve tekrarlanabilir ölçümler üretmek için tasarlanmıştır:
- Sabit Ortam ve Donanım İzolasyonu:
- Konteyner bellek ve CPU limitleri (cpus, mem_limit) docker-compose.yml içinde sabitlenir.
- postgresql.conf parametreleri (shared_buffers, work_mem, effective_cache_size, random_page_cost) ve pg_stat_statements eklentisi her ölçek koşusu için aynı bırakılır 23, 34, 42, 43.
- Deterministik Sentetik Veri Üretimi (setseed(0.42)):
- Gerçek kişisel veri yerine yalnızca sentetik veriler kullanılır 44.
- Tek bir benchmark_seed.sql betiği SELECT setseed(0.42); ve generate_series(1, :N) kullanarak sırasıyla 1.000, 10.000 ve 100.000 kayıt seviyelerini (tasks, opportunities, research_resources, user_skills, audit_logs) oluşturur.
- Her veri yüklemesi sonrasında planlayıcı istatistiklerinin güncellenmesi için mutlaka VACUUM ANALYZE; çalıştırılır 5, 32.
- Ölçüm Protokolü (İndeks Öncesi vs. İndeks Sonrası):
- Her ölçek seviyesinde önce önerilen indeksler olmadan (Baseline), ardından indeksler oluşturulup ANALYZE çalıştırılarak (Optimized) test yapılır.
- Önbellek etkisini ayrıştırmak için her sorgu önce soğuk/ilk çalıştırma, ardından ısınmış önbellek için en az 5–10 tekrarlı çalıştırılır; medyan ve p95 süreler ile EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) çıktıları kaydedilir 26.
- Eşzamanlı bağlantı ve havuzlama etkisini görmek için pgbench ile özel SQL betikleri (pgbench -f scenario.sql -c ... -T ...) çalıştırılarak TPS ve ortalama gecikme (latency) ölçülür 45, 46.
- Kayıt ve Raporlama:
- Her ölçek seviyesi için plan düğümü değişimi (Seq Scan → Index Scan), shared hit / shared read oranları, indeks disk boyutları (pg_indexes_size) ve Pytest zaman aşımı/regresyon kontrolleri GitHub deposunda belgelenir.
## 4. Sonuçların Database Observatory Arayüzünde Güvenli Biçimde Gösterilmesi
Database Observatory modülü; yetkili kullanıcılar için veri tabanı nesnelerini, kısıtları, view/prosedür/fonksiyonları ve sorgu performans analizlerini göstermekle yükümlüdür, ancak normal kullanıcılara kesinlikle kontrolsüz SQL çalıştırma yetkisi verilmemelidir 47, 48.
Bu güvenliği sağlamak için şu katmanlı mimari uygulanmalıdır:
- Rol İzolasyonu (RBAC + Salt-Okunur Katalog Rolü):
- Database Observatory API uç noktaları FastAPI katmanında yalnızca admin (Sistem Yöneticisi) rolüne izin verir.
- PostgreSQL tarafında yalnızca sistem kataloglarını (pg_catalog, information_schema, pg_stat_user_indexes, pg_stat_statements) okuyabilen özel bir salt-okunur rol tanımlanır; iş tablolarındaki hassas kullanıcı verilerine doğrudan erişim verilmez.
- Serbest SQL Yerine Beyaz Listeli (Allowlisted) Hazır Sorgu Katalogları:
- Kullanıcı arayüzünden gelen ham SQL metni asla EXPLAIN veya SELECT içine doğrudan enjekte edilmez (SQL Injection ve yetkisiz veri okuma riskini önlemek için).
- Bunun yerine, yalnızca önceden tanımlı ve parametresiz (veya sıkı doğrulanmış sabit senaryo ID'li) 5 kritik benchmark sorgusu ile sistem katalog view'ları (v_db_observatory_objects, v_db_observatory_indexes, v_db_observatory_stats) sunulur.
- EXPLAIN (FORMAT JSON) Kullanımı ve Veri Sızıntısı Önlemi:
- EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) çıktısı gerçek tablo satırlarını değil, yalnızca plan düğümlerini, maliyetleri, süreleri ve tampon sayılarını döndürür 26.
- Yazma sorgularının (sp_approve_expense vb.) planları incelenecekse yalnızca EXPLAIN (çalıştırmadan) veya sunucu tarafında BEGIN ... ROLLBACK içine sarılmış güvenli test oturumunda yürütülür.
- pg_stat_statements sonuçları gösterilirken parametre değerlerinin maskelenmiş/normalleştirilmiş ($1, $2) biçimde kalması sağlanarak hassas parametre sızıntısı önlenir.
📈 İsterseniz bir sonraki adımda bu 5 kritik senaryonun indekslerini, generate_series ile 1.000 / 10.000 / 100.000 kayıt üreten benchmark_seed.sql dosyasını ve otomatik EXPLAIN (ANALYZE, BUFFERS) çıktısı toplayan Python benchmark betiğini hazırlayabilirim.
