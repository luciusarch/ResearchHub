# Performans planı

RH-011, PostgreSQL 18'de sabit rastgele tohum ve UTC referans anı ile 1.000, 10.000 ve 100.000 tasks satırı üretir. Her 100 görev için yaklaşık bir proje, üç üyelik, beş gider ve projelerin yarısı için bir fırsat/başvuru oluşturulur. Proje yükleri hem eşit hem çarpık dağılımla ölçülür. Durum ve son tarih histogramları ile tanım dosyası kanıt kümesine yazılır.

| İş yükü | Aday indeks | Gerekçe |
|---|---|---|
| Proje görev listesi ve keyset | tasks (project_id, updated_at DESC, id DESC) | Proje eşitliği ve kararlı sıra |
| üye iş yükü | tasks (project_id, assignee_id, status) | Atanan üye ve görev filtresi |
| açık fırsat | opportunities (status, closes_at, id) | Durum, tarih aralığı ve keyset |
| onaylı gider toplamı | expenses (budget_id, status) | Bütçe eşitliği ve durum seçiciliği |

Zorunlu PK ve UNIQUE indeksleri her yapılandırmada korunur. İlgili FK erişim indeksleri iş yüküyle gerekçelendirilir. Baseline ile her aday ayrı karşılaştırılır. Aynı snapshot, sorgu, parametre, kullanıcı/RLS profili ve PostgreSQL ayarında ANALYZE sonrası iki ısınma ve yedi ölçüm kullanılır. Eşdeğer çıktı ve sıralama kontrol edilir. Sorgu ve indeks sırası dönüşümlü tutulur. Soğuk önbellek ancak kontrollü tekrar kurulabiliyorsa ayrıca ölçülür.

EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) yalnız güvenli test örneğinde çalıştırılır. Yazma senaryolarında izole fixture ve rollback gerekir. Planlama ve yürütme zamanı, medyan ve min/max, shared hit/read, temp read/write, tahmini ve gerçekleşen satır, tarama türü ve indeks boyutu kaydedilir. Ek yazma maliyeti ve bellek baskısı rapora girer. Sürüm, donanım/limit, yapılandırma, veri tohumu, sorgu ve revizyon [kanıta](evidence/README.md) eklenir. Bir indeks taraması zorunlu sonuç değildir.

Kaynak §2 senaryolarından kategori filtreli fırsat, Kanban ve denetim tarih aralığı ana profillerdir. Gözlemevi için audit_logs (occurred_at, id) B-tree ve BRIN (occurred_at) bağımsız adaylardır. Denetim keyset sırası occurred_at DESC, id DESC. FTS için aynı tokenizer ve aynı arama semantiğiyle GIN etkisi, Katman 2'de ayrıca ölçülür. Aday skorları için aynı filtreler ve aynı sıralama korunarak user_skills (skill_id, proficiency, user_id) denenir. Covering tek başına heap erişimini kaldırmayı garanti etmez. Sorgu çıkışı yalnız sentetik veride alınarak planın sabit değerleri ve iç metaverisi izin listesiyle temizlenir.

## RH-011 çalıştırma protokolü

Altı ayrı geçici DB, üç görev ölçeğinin dengeli ve çarpık dağılımlarını taşır. RH-005’in planlama/boş proje ve `fan_out` referansı korunur. Geri kalan görevler dengeli profilde eşit paylaştırılır. Çarpık profilde yaklaşık %30 bir sıcak projede, kalan görevler diğer projelere eşit dağılır. Kategori ve pozitif finans/görev filtreleri sabit. Fırsat karşılaştırmasında açık pencerenin iki sınırı aynı bağlanan UTC anıyla sınanır. Audit kalıbı yalnız geçici DB’de, 0019’a yükseltildikten sonra gerçek sentetik görevlerin zamanları ve geçişlerinden türetilir ve 0020’nin değişmemiş tarihsel ön denetiminden geçer.

Her iş yükünün baseline ve ilişkili tekil aday deneyi eşit parametre ve bağlam kullanır. İndeks etkilerini ayırmak için aday sorgusu sırasında diğer adaylar kurulmaz. Altı DB için blok sırası sabit tohum ve ölçekle döndürülür. Son birleşim ayrıca ölçülür. Isınma ve örnekler sıcak önbellek ölçümüdür. Gözlem başı iki ısınma ve yedi ölçüm. Dağılım ölçüsü Tukey çeyrekleridir. Şüpheli veya başarısız blok kabul analizine girmez ve hata kaydı korunur.

Önceden belirlenen seçim ölçütü büyük ölçekte ilgili iş yükünün medyanında en az %15 ve 0,05 ms azalma, baseline IQR’sinin yarısını aşan mutlak fark ve aşağıdaki iki sinyalden biri: gerçek indeks erişim yolu veya azalan üst düğüm shared hit/read toplamı. Diğer dağılımda aynı aday belirgin bir regresyon (%15 ve 0,05 ms birlikte) üretirse tutma kararı verilmez. Mantıksal eşdeğerlik zorunludur. Eşiği geçen benzer indekslerin yalnız ölçüme göre tamamlayıcı en küçük kümesi tutulur. Bu eşikler CI hız hedefi değildir.

Yazma ölçümü sıcak proje üzerinde tek geçerli görev güncellemesi ve yedi geri alınan örnek kullanır. Zamanlama yalnız EXPLAIN ANALYZE içinde. Önce ve birleşik koşullar aynı satırı hedefler. Rollback fiziksel ölü satır ve önbellek etkisi bırakabilir. İşlem süresi veya throughput iddiası yapılmaz.

## Gerçekleşen deney

11 adayın tamamı tekil olarak ölçüldü. 0021 için dört B-tree seçildi. Diğer yedi adayın ret gerekçeleri ve birleşik yapılandırmanın önce/sonra planları yayımlandı. `--phase full` günlük CI’dan ayrı çalışır. Aynı iş yükünü yetkili yol ve açık SQL kapsamıyla ölçen Q01R ve Q04R, sonuç eşdeğerliğiyle birlikte yorumlanır. [Ölçüm raporu](PERFORMANCE_BENCHMARKS.md) · [Adaylar](evidence/RH-011/index-decisions.md) · [Kayıt ve komutlar](evidence/RH-011.md)
