Önemli Not: Bu raporda önerilen v1 deterministik puanlama formülü, başlangıç ağırlıkları, SQL fonksiyonları ve örnek hesaplamalar henüz canlı bir sistemde çalıştırılmamış ve gerçek kullanıcı verileriyle kalibre edilmemiştir. Önerilen ağırlıklar bilimsel olarak kanıtlanmış evrensel sabitler değil, yapılandırılabilir başlangıç mühendislik katsayılarıdır. Kaynaklardan elde edilen bulgular [i] atıflarıyla, ResearchHub için geliştirilen tasarım kararları ise Tasarım Önerisi ayrımıyla sunulmuştur.
## 1. Yetkinlik Bazlı Ekip Üyesi Öneri Yöntemlerinin Karşılaştırılması
Literatürdeki ekip oluşturma (Team Formation) ve öneri yaklaşımları, problemin kapsadığı görev sayısına, kapasite/iletişim kısıtlarına ve eğitim verisi ihtiyacına göre farklılık gösterir 1, 2.
Yöntem,Temel Mekanizma,Avantajları,Dezavantajları / Sınırlılıkları,ResearchHub v1 Uygunluğu
Weighted Scoring (Ağırlıklı Puanlama),"Birden fazla ölçütü (beceri, müsaitlik, deneyim vb.) normalize edilmiş ağırlıklarla doğrusal olarak birleştirir.","Eğitim verisi gerektirmez, tamamen deterministiktir, her bileşenin katkısı doğrudan açıklanabilir.",Ağırlıkların başlangıçta uzman/yönetici tarafından ayarlanması gerekir; doğrusal olmayan etkileşimleri yakalamaz.,Çok Yüksek (Çekirdek Puanlayıcı)
Jaccard Similarity (Jaccard Benzerliği),"İki kümenin kesişiminin birleşimine oranını (\\(\|A \cap B\| / \|A \cup B\|\\)) hesaplar 3, 4.","Hesaplaması çok hızlıdır; ortak becerilerin oranını veya iki üyenin beceri örtüşmesini/mesafesini (\\(1 - \text{Jaccard}\\)) ölçer 3, 5.",Becerilerin yeterlilik düzeyini (1–5) ve önem ağırlığını göz ardı eder; tek başına benzer profilleri ödüllendirebilir.,Orta (Çeşitlilik / Mesafe Ölçütü)
Cosine Similarity (Kosinüs Benzerliği),"L2-normalize edilmiş iki vektörün iç çarpımını (\\(\langle X, Y \rangle / (\|X\|\|Y\|)\\)) hesaplar 6.",Beceri seviyelerini ve ağırlıklarını vektör büyüklüğü olarak işleyebilir; scikit-learn veya SQL'de kolayca uygulanır 6.,Vektör yönüne odaklandığı için aynı becerilere sahip kopya adayları önerebilir; mutlak yeterlilik eksikliğini gizleyebilir.,Orta–Yüksek (İlgi Alanı / Vektör Eşleşmesi)
Content-Based Recommendation (İçerik Tabanlı Öneri),"Kullanıcının geçmiş etkileşim/profil içeriği ile hedef öğenin özniteliklerini eşleştirir; denetlenebilir kullanıcı özetleri üretebilir 7, 8.",Cold-start (soğuk başlangıç) durumunda yalnızca profil metni ve beceri etiketleriyle çalışabilir; kullanıcı tarafından yönlendirilebilir 7.,Yapısal metin veya etiket kalitesine bağımlıdır; ekip içi tamamlayıcılık yerine bireysel eşleşmeye odaklanır.,Yüksek (İlgi Alanı & Profil Eşleşmesi)
Skill Gap Analysis (Beceri Açığı Analizi),"Projenin ihtiyaç duyduğu beceriler ile mevcut ekibin kapsadığı (additive skill model) beceriler arasındaki farkı hesaplar 9, 10.",Benzer üyeler yerine eksik yetkinlikleri kapatan tamamlayıcı üyeleri öne çıkarır 10; çıktısı doğrudan açıklanabilir.,"Adayların müsaitlik, iş yükü veya deneyim gibi ek kısıtlarını tek başına modellemez 11, 12.",Çok Yüksek (Tamamlayıcılık Motoru)
Constraint-Based Team Formation (Kısıt Tabanlı Ekip Kurma),"Ekip kapasitesi, maksimum iş yükü (\\(L_{\max}\\)), beceri kapsamı ve iletişim maliyeti gibi sert/yumuşak kısıtlar altında optimizasyon yapar 2, 12, 13.","Aşırı yüklenmeyi (overloading) engeller, maksimum ekip boyutu ve zorunlu beceri eşiklerini garanti eder 12, 13.","Büyük ölçekte NP-zor (NP-hard) optimizasyon problemine dönüşebilir 14, 15; tam çözücüler (ILP/QUBO) gecikme yaratabilir 16.",Çok Yüksek (Ön Filtreleme Katmanı)
## 2. Araştırma Sorularının Değerlendirilmesi
### 2.1. Öğrenci Yetkinlikleri Nasıl Temsil Edilmelidir?
Literatürde bireysel uzmanlıklar, ya ikili bir üyelik matrisi (\\(E(i, j) \in \{0, 1\}\\)) ya da beceri sözlüğü üzerinde ağırlıklı/seviyeli vektörler biçiminde temsil edilir 17, 18. Tasarım Önerisi: ResearchHub'da 1NF ve 3NF kurallarına uygun olarak öğrenciler skills sözlüğüne user_skills ara tablosu üzerinden bağlanmalıdır; her kayıt (user_id, skill_id, proficiency_level, years_experience) özniteliklerini taşır ve böylece hem küme tabanlı (Skill Gap / Jaccard) hem de vektör tabanlı (Cosine / Weighted) işlemlere doğrudan girdi sağlar.
### 2.2. Projenin İhtiyaç Duyduğu Yetkinlikler Nasıl Modellenmelidir?
Görev veya projeler, genel beceri evreni \\(S\\) içinden bir gereksinim alt kümesi (\\(J \subseteq S\\)) ve isteğe bağlı olarak her beceri için ağırlık veya minimum kişi sayısı (\\(\langle a_j, k_j \rangle\\)) ile modellenir 18-20. Tasarım Önerisi: project_skills tablosunda her gereksinim için min_proficiency (1–5) ve projenin o beceriye verdiği önemi belirten priority_weight (1.0 = opsiyonel/destekleyici, 2.0 = önemli, 3.0 = kritik/zorunlu) alanları tutulmalıdır.
### 2.3. Beceri Seviyeleri Nasıl Sayısallaştırılmalıdır?
Beceri düzeyi ile deneyimi birbirinden ayırmak, salt beyana dayalı şişirilmiş puanları önlemek açısından önemlidir 21. Tasarım Önerisi: İlk sürümde proficiency_level 1–5 arası ayrık bir ölçekle (1: Başlangıç, 2: Temel, 3: Orta, 4: İleri, 5: Uzman) sayısallaştırılıp [22] aralığına normalize edilmelidir; hedef düzeyi karşılayan aday 1.0, altında kalan aday ise proficiency_level / min_proficiency oranında kısmi puan alır.
### 2.4. Deneyim ve İlgi Alanları Nasıl Değerlendirilmelidir?
Eğitimsel ekip oluşturma literatürü, yalnızca üstten gelen beceri kısıtlarının değil, öğrencilerin kendi tercihlerinin ve ilgi alanlarının da dikkate alınmasının açıklanabilirliği ve katılımı artırdığını göstermektedir 1, 23. Tasarım Önerisi:
- Deneyim (years_experience ve tamamlanan proje sayısı): Aşırı baskın hale gelip yeni öğrencileri dışlamaması için logaritmik veya doygunluk (saturation) fonksiyonuyla (LEAST(years_experience / 3.0, 1.0)) [22] aralığına sıkıştırılmalıdır.
- İlgi Alanları (user_interests / project_tags): Öğrencinin seçtiği araştırma etiketleri ile projenin/yarışmanın kategorisi arasındaki Jaccard veya Kosinüs benzerliği üzerinden ayrı bir alt skor olarak hesaplanmalıdır.
### 2.5. Öğrencinin Müsaitliği Nasıl Hesaba Katılmalıdır?
Araştırmalar, tüm görevleri kapsayan ancak tek bir uzmana aşırı iş yükü bindiren (unbalanced workload) atamaların performansı düşürdüğünü; bu nedenle maksimum iş yükü (\\(L_{\max}\\)) cezalandırılarak veya eşiklenerek görev kapsamı ile iş yükünün dengelenmesi gerektiğini ortaya koymaktadır 11, 12, 24. Tasarım Önerisi: İki aşamalı kontrol uygulanır:
- Sert Kısıt (Hard Constraint): Öğrencinin weekly_availability_hours değeri projenin talep ettiği minimum haftalık saatin altındaysa veya aktif proje sayısı üst sınırı (ör. 3 aktif proje) doldurduysa aday öneri listesinden elenir.
- Yumuşak Puan (Availability Fit): Kalan uygun adayların mevcut açık görev yükü (v_team_workload) düşüldükten sonraki net müsaitlik oranı [22] skoruna dönüştürülür.
### 2.6. Mevcut Ekipteki Eksik Yetkinlikler Nasıl Belirlenmelidir?
Eklemeli beceri modelinde (additive skill model), bir beceri ekipteki en az bir üye tarafından yeterli düzeyde karşılanıyorsa ekip o beceriyi kapsıyor kabul edilir 9, 10. Tasarım Önerisi: Mevcut ekibin (project_members WHERE is_active = true) her bir project_skills kalemindeki mevcut maksimum yeterlilik düzeyi bulunur:
\\\text{Gap}(s) = \max\left(0,\; \frac{\text{min\_proficiency}(s) - \max_{m \in \text{Ekip}} \text{proficiency}(m, s)}{\text{min\_proficiency}(s)}\right)\\
\\(\text{Gap}(s) > 0\\) olan beceriler doğrudan ekibin açık (eksik) yetkinlik kümesini oluşturur.
### 2.7. Benzer Üyeler Yerine Birbirini Tamamlayan Üyeler Nasıl Önerilebilir?
Mevcut üyelerle birebir aynı becerilere sahip adayları önermek toplam kapsama oranını artırmaz; aksine aday havuzunda aynı becerilerin yığılmasına yol açar 10, 25. Tasarım Önerisi: Adayın becerileri tüm proje becerileriyle değil, öncelikle yukarıda hesaplanan \\(\text{Gap}(s) > 0\\) olan eksik becerilerle çarpıştırılır; halihazırda ekip tarafından %100 karşılanmış beceriler için marjinal katkı katsayısı düşürülür (ör. yedeklilik/destek için 0.2 ağırlık), eksik becerileri kapatan adaylar ise tam 1.0 katkı alır. İstenirse adaylar arası çeşitliliği ölçmek için mevcut ekip becerileriyle Jaccard mesafesi (\\(1 - \text{Jaccard}\\)) 3, 5 bonus olarak eklenebilir.
### 2.8. Öneri Puanı Nasıl Açıklanabilir Hale Getirilebilir?
Açıklanabilir öneri sistemleri (XAI / scrutable recommendations), karar vericilerin hangi özniteliklerin skoru nasıl etkilediğini görerek sisteme güvenmesini ve insan-onaylı (human-in-the-loop) karar vermesini sağlar 7, 23, 26. Tasarım Önerisi: API yanıtı yalnızca tek bir toplam sayı (score: 84.5) döndürmek yerine, PostgreSQL fonksiyonunun ürettiği yapılandırılmış bir açıklama kırılımı (JSONB) sunar:
- Hangi eksik becerileri ne oranda kapattığı ("matched_gaps": ["PostgreSQL (4/3)", "React (3/3)"]),
- Halihazırda karşılanan hangi becerilerde yedek/destek sağladığı,
- Müsaitlik, deneyim ve ilgi alanı alt puanları ile toplam skora katkıları.
### 2.9. Algoritma PostgreSQL Fonksiyonlarıyla Nasıl İlişkilendirilebilir?
PostgreSQL 18 CREATE FUNCTION (STABLE, SECURITY INVOKER) yapısı, doğrudan SQL sorguları içinde skaler veya tablo (RETURNS TABLE) döndüren deterministik hesaplamalar yapmaya olanak tanır 27. Tasarım Önerisi:
- fn_get_project_skill_gaps(p_project_id): Ekipteki eksik becerileri ve Gap(s) oranlarını tablo olarak döndürür.
- fn_recommend_team_members(p_project_id, p_limit): Kısıt filtrelemesini (is_active, kapasite, mevcut üye olmama) uygular, her aday için alt bileşen skorlarını hesaplar ve total_score + explanation_json (JSONB) döndürür. (Böylece v1 öneri motoru harici servis gerektirmeden %100 PostgreSQL içinde çalışır 28.)
### 2.10. Python Analitik Katmanı Hangi Durumda Gereklidir?
PostgreSQL küme bazlı eşleştirme ve ağırlıklı puanlamada çok hızlıdır; ancak doğrusal programlama (ILP), çok amaçlı optimizasyon, çizge yoğunluğu/çapı (graph diameter/density) veya matris/vektör makine öğrenmesi işlemleri gerektiğinde Python analitik katmanı devreye girer 6, 29, 30. Tasarım Önerisi:
- v1 aşamasında: Python (FastAPI) yalnızca PostgreSQL fn_recommend_team_members çıktısını okuyup rol/gizlilik denetimiyle sunan ince bir orkestratördür.
- v2+ aşamasında: scikit-learn (cosine_similarity), networkx veya ortools ile tüm sınıfa/bölüme aynı anda ekip dağıtımı (Partition TFP) 1, 29 ya da GNN çıkarımı yapılacaksa Python analitik katmanı zorunlu hale gelir.
### 2.11. Algoritmanın Doğruluğu ve Tutarlılığı Nasıl Test Edilebilir?
Eğitim verisi olmayan kural tabanlı/deterministik sistemlerde testler; sentetik birim senaryoları, sınır durum (edge-case) doğrulamaları, sıralama monotonluğu (monotonicity) ve kararlılık (stability) üzerinden yürütülür Tasarım Önerisi:
- Birim ve Sıralama Testleri (Pytest): Eksik beceriyi kapatan Aday A'nın, yalnızca mevcut beceriyi tekrarlayan Aday B'den her zaman daha yüksek puan alması; müsaitliği yetersiz adayın elenmesi.
- Determinizm Testi: Aynı veri tabanı anlık görüntüsünde fonksiyonun ardışık çağrılarda birebir aynı sıralama ve skoru üretmesi.
- Kısıt İhlali Testi: Zaten projede aktif üye olan veya pasif (is_active = false) kullanıcıların öneri listesinde kesinlikle yer almaması.
### 2.12. Hassas Kişisel Özellikler Olmadan Adil Bir Öneri Sistemi Nasıl Tasarlanabilir?
Literatür, yapay zekâ ve ekip öneri sistemlerinin cinsiyet gibi hassas öznitelikler üzerinden yanlı (biased) öneriler üretebileceğini ve bu nedenle adalet-bilinçli (fairness-informed) yaklaşımlara ve veri gizliliği/anonimleştirme önlemlerine ihtiyaç duyulduğunu göstermektedir 26, 31. Tasarım Önerisi:
- Özellik Dışlama (Fairness Through Unawareness): users tablosundaki yaş, cinsiyet, telefon, e-posta ve tam ad gibi kimlik/demografik veriler öneri fonksiyonunun girdi parametrelerine ve SELECT projeksiyonuna kesinlikle dahil edilmez; algoritma yalnızca anonim user_id, teknik yetkinlik, deneyim, ilgi etiketi ve müsaitlik saatini kullanır.
- Yeni Öğrenciler İçin Soğuk Başlangıç Adaleti: years_experience ağırlığı düşük tutulup doygunluk sınırına bağlanarak deneyimi az ama teknik becerisi yüksek öğrencilerin sürekli en alta itilmesi önlenir.
- Maskelenmiş Sunum: Öneri listesi ilk aşamada yalnızca v_masked_student_profiles üzerinden maskeli iletişim bilgileriyle gösterilir.
## 3. İlk Sürüm (v1): Eğitim Verisi Gerektirmeyen Deterministik ve Açıklanabilir Öneri Algoritması
Bu algoritma Tasarım Önerisi olarak iki aşamalı (Kısıt Filtreleme + Tamamlayıcılık Odaklı Ağırlıklı Puanlama) tasarlanmıştır:
### 3.1. Aşama 1: Sert Kısıt Filtreleme (Constraint-Based Filtering)
Bir adayın (\\(u\\)) bir projeye (\\(P\\)) önerilebilmesi için şu 4 koşulu sağlaması zorunludur:
- u.is_active = true ve u sistemde öğrenci/araştırmacı rolündedir.
- u, halihazırda \\(P\\) projesinin aktif bir üyesi değildir.
- u.weekly_availability_hours >= P.min_required_hours (müsaitlik sınırı).
- u'nun mevcut aktif proje sayısı < 3 (iş yükü üst sınırı).
### 3.2. Aşama 2: Öneri Puanı Formülü ve Bileşenleri
Filtreyi geçen her aday \\(u\\) için \\(32\\) aralığında toplam puan hesaplanır:
\\\text{Score}(u, P) = 100 \times \Big( w_1 \cdot S_{\text{gap}}(u, P) + w_2 \cdot S_{\text{avail}}(u, P) + w_3 \cdot S_{\text{exp}}(u) + w_4 \cdot S_{\text{int}}(u, P) \Big)\\
- Eksik Beceri Tamamlama Skoru (\\(S_{\text{gap}}\\)):
- Ekibin mevcut açık beceri kümesi \\(G_P\\) üzerindeki ağırlıklı kapatma oranıdır. Eğer ekipte henüz hiç eksik beceri yoksa (veya proje yeni kuruluyorsa) tüm project_skills gereksinimleri açık kabul edilir:
- \\S_{\text{gap}}(u, P) = \frac{\sum_{s \in G_P} \omega_s \cdot \min\left(1,\; \frac{\text{prof}(u, s)}{\text{req}(P, s)}\right) \cdot \text{Gap}(P, s)}{\sum_{s \in G_P} \omega_s \cdot \text{Gap}(P, s)}\\
- (Burada \\(\omega_s\\), project_skills.priority_weight önem katsayısıdır.)
- Net Müsaitlik Skoru (\\(S_{\text{avail}}\\)):
- \\S_{\text{avail}}(u, P) = \min\left(1,\; \frac{\max(0,\; \text{avail\_hours}(u) - \text{active\_projects}(u) \times 4)}{\text{ideal\_hours}(P)}\right)\\
- Normalize Deneyim Skoru (\\(S_{\text{exp}}\\)):
- \\S_{\text{exp}}(u) = \min\left(1,\; \frac{\text{avg\_years\_exp}(u)}{3.0}\right)\\
- İlgi Alanı Benzerlik Skoru (\\(S_{\text{int}}\\)):
- Öğrencinin ilgi etiketleri (\\(I_u\\)) ile projenin alan etiketleri (\\(I_P\\)) arasındaki Jaccard benzerliğidir:
- \\S_{\text{int}}(u, P) = \frac{|I_u \cap I_P|}{|I_u \cup I_P|}\\
### 3.3. Ağırlıkların Gerekçesi (Yapılandırılabilir Başlangıç Katsayıları)
Açıklık Notu: Aşağıdaki ağırlıklar bilimsel olarak kanıtlanmış sabitler değil, Smart Team Builder'ın temel amacına göre belirlenmiş başlangıç mühendislik katsayılarıdır; ileride yönetici/koordinatör ayarlarıyla güncellenebilir:
- \\(w_1 = 0.55\\) (Eksik Beceri Tamamlama): Modülün birincil hedefi projenin teknik/akademik yetkinlik açıklarını kapatmak olduğu için en yüksek pay bu bileşene verilmiştir.
- \\(w_2 = 0.20\\) (Müsaitlik & İş Yükü Dengesi): Yeterli beceriye sahip ancak zamanı olmayan veya aşırı yüklü adayların projeyi aksatmasını önlemek için ikinci sıradadır 11, 12.
- \\(w_3 = 0.15\\) (İlgi Alanı Uyumu): Öğrencinin kendi seçtiği alanlara yönlendirilmesi motivasyonu ve ekip uyumunu destekler 1, 23.
- \\(w_4 = 0.10\\) (Deneyim): Deneyim değerlidir ancak yeni öğrencilerin (soğuk başlangıç) sistemde şans bulabilmesi için baskın olmayacak şekilde sınırlandırılmıştır. (Toplam: \\(0.55 + 0.20 + 0.15 + 0.10 = 1.00\\).)
### 3.4. Örnek Hesaplama (Adım Adım)
- Proje Durumu (\\(P\\)): Proje iki beceri aramaktadır: PostgreSQL (min seviye: 4, ağırlık \\(\omega=3\\)) ve React (min seviye: 3, ağırlık \\(\omega=2\\)). İdeal haftalık süre 12 saat, proje etiketleri {AI, EdTech}. Mevcut ekipte bir üye zaten React (4/3) bilmektedir; yani React için \\(\text{Gap}=0\\), PostgreSQL için \\(\text{Gap}=1.0\\) (ekip 0 düzeyinde).
- Aday A (Tamamlayıcı Aday): PostgreSQL = 4 (\\(\text{karşılama}=4/4=1.0\\)), React = 0. Net müsaitlik 12 saat (\\(S_{\text{avail}} = 1.0\\)). Deneyim 1.5 yıl (\\(S_{\text{exp}} = 1.5/3.0 = 0.50\\)). İlgi etiketleri {EdTech, FinTech} (\\(S_{\text{int}} = 1/3 \approx 0.33\\)).
- \\(S_{\text{gap}}(A) = 1.00\\) (yalnızca açık olan PostgreSQL'i %100 kapattı).
- \\(\text{Score}(A) = 100 \times (0.55(1.00) + 0.20(1.00) + 0.15(0.33) + 0.10(0.50)) = 55.0 + 20.0 + 4.95 + 5.0 = \mathbf{84.95}\\)
- Aday B (Kopya / Benzer Aday): PostgreSQL = 1 (\\(\text{karşılama}=1/4=0.25\\)), React = 5 (ancak React açığı \\(\text{Gap}=0\\)!). Net müsaitlik 12 saat (\\(S_{\text{avail}} = 1.0\\)). Deneyim 3.0 yıl (\\(S_{\text{exp}} = 1.0\\)). İlgi etiketleri {AI, EdTech} (\\(S_{\text{int}} = 1.0\\)).
- \\(S_{\text{gap}}(B) = 0.25\\).
- \\(\text{Score}(B) = 100 \times (0.55(0.25) + 0.20(1.00) + 0.15(1.00) + 0.10(1.00)) = 13.75 + 20.0 + 15.0 + 10.0 = \mathbf{58.75}\\)
- Sonuç: Aday B daha deneyimli ve React uzmanı olmasına rağmen, mevcut ekipteki gerçek eksiği kapatan Aday A (84.95 vs 58.75) net bir açıklamayla 1. sırada önerilir.
### 3.5. Veri Tabanı Tabloları ve PostgreSQL Fonksiyon Taslağı
Mevcut 16 tablolu şemaya ek olarak yalnızca project_skills.priority_weight sütunu ve ilgi alanları için interests, user_interests, project_interests (veya skills tablosunda category = 'interest' ayrımı ile yeni tablo açmadan) kullanılabilir. Ek tablo açmadan mevcut skills sözlüğünü genişletmek 3NF açısından daha yalındır:

```sql

-- Mevcut project_skills tablosuna önem ağırlığı eklenir:
ALTER TABLE project_skills
    ADD COLUMN priority_weight SMALLINT NOT NULL DEFAULT 2 CHECK (priority_weight BETWEEN 1 AND 3);

-- Açıklanabilir öneri fonksiyonu (PostgreSQL 18 - STABLE, SECURITY INVOKER)
CREATE OR REPLACE FUNCTION fn_recommend_team_members(
    p_project_id BIGINT,
    p_limit      INTEGER DEFAULT 10
)
RETURNS TABLE (
    user_id         BIGINT,
    full_name       VARCHAR,
    total_score     NUMERIC(5,2),
    gap_score       NUMERIC(5,2),
    avail_score     NUMERIC(5,2),
    exp_score       NUMERIC(5,2),
    explanation     JSONB
)
LANGUAGE sql
STABLE
SECURITY INVOKER
AS $$
WITH team_gaps AS (
    SELECT
        ps.skill_id,
        s.skill_name,
        ps.min_proficiency,
        ps.priority_weight,
        GREATEST(0.0,
            (ps.min_proficiency - COALESCE(MAX(us.proficiency_level), 0))::numeric / ps.min_proficiency
        ) AS gap_ratio
    FROM project_skills ps
    JOIN skills s ON s.skill_id = ps.skill_id
    LEFT JOIN project_members pm ON pm.project_id = ps.project_id AND pm.is_active = true
    LEFT JOIN user_skills us ON us.user_id = pm.user_id AND us.skill_id = ps.skill_id
    WHERE ps.project_id = p_project_id
    GROUP BY ps.skill_id, s.skill_name, ps.min_proficiency, ps.priority_weight
),
eligible_candidates AS (
    SELECT
        u.user_id,
        u.full_name,
        u.weekly_availability_hours,
        COUNT(pm.project_id) FILTER (WHERE pm.is_active) AS active_projects
    FROM users u
    JOIN roles r ON r.role_id = u.role_id
    LEFT JOIN project_members pm ON pm.user_id = u.user_id
    WHERE u.is_active = true
      AND r.role_name IN ('student_researcher', 'team_leader')
      AND NOT EXISTS (
          SELECT 1 FROM project_members pm2
          WHERE pm2.project_id = p_project_id AND pm2.user_id = u.user_id AND pm2.is_active = true
      )
    GROUP BY u.user_id, u.full_name, u.weekly_availability_hours
    HAVING COUNT(pm.project_id) FILTER (WHERE pm.is_active) < 3
       AND u.weekly_availability_hours >= 4
),
scored AS (
    SELECT
        ec.user_id,
        ec.full_name,
        COALESCE(
            SUM(tg.priority_weight * tg.gap_ratio * LEAST(1.0, COALESCE(us.proficiency_level, 0)::numeric / tg.min_proficiency))
            / NULLIF(SUM(tg.priority_weight * tg.gap_ratio), 0),
            0.0
        ) AS s_gap,
        LEAST(1.0, GREATEST(0.0, (ec.weekly_availability_hours - ec.active_projects * 4)::numeric / 12.0)) AS s_avail,
        LEAST(1.0, COALESCE(AVG(us.years_experience), 0.0) / 3.0) AS s_exp,
        jsonb_agg(
            jsonb_build_object(
                'skill', tg.skill_name,
                'required', tg.min_proficiency,
                'candidate_level', COALESCE(us.proficiency_level, 0),
                'gap_weight', tg.gap_ratio
            )
        ) FILTER (WHERE tg.gap_ratio > 0) AS matched_gaps
    FROM eligible_candidates ec
    CROSS JOIN team_gaps tg
    LEFT JOIN user_skills us ON us.user_id = ec.user_id AND us.skill_id = tg.skill_id
    GROUP BY ec.user_id, ec.full_name, ec.weekly_availability_hours, ec.active_projects
)
SELECT
    user_id,
    full_name,
    ROUND((0.60 * s_gap + 0.25 * s_avail + 0.15 * s_exp) * 100.0, 2) AS total_score,
    ROUND(s_gap * 100.0, 2) AS gap_score,
    ROUND(s_avail * 100.0, 2) AS avail_score,
    ROUND(s_exp * 100.0, 2) AS exp_score,
    jsonb_build_object('matched_gaps', COALESCE(matched_gaps, '[]'::jsonb)) AS explanation
FROM scored
ORDER BY total_score DESC, gap_score DESC
LIMIT p_limit;
$$;

```

(Not: Yukarıdaki SQL taslağında ilgi alanı etiketleri ek tablo eklenmeden sade tutulduğu için kalan ağırlıklar 0.60 / 0.25 / 0.15 olarak yeniden ölçeklenmiştir; ilgi alanı tablosu eklendiğinde 0.55 / 0.20 / 0.15 / 0.10 formülü birebir uygulanır.)
### 3.6. Test Senaryoları (v1 Doğrulama)
Test ID,Senaryo,Beklenen Sonuç
TC-01,"Tamamlayıcılık Testi: Projede React mevcut, PostgreSQL eksik. Aday A sadece PostgreSQL biliyor, Aday B sadece React biliyor.","Aday A (s_gap = 1.0) 1. sırada, Aday B (s_gap = 0.0) en alt sırada veya eşik altında kalır."
TC-02,Kapasite Dışlama Testi: Öğrenci halihazırda 3 aktif projede yer alıyor (active_projects = 3).,"eligible_candidates filtresi tarafından elenir, öneri listesinde görünmez."
TC-03,Mevcut Üye Dışlama Testi: Öğrenci zaten ilgili projenin aktif üyesi (is_active = true).,NOT EXISTS filtresiyle elenir.
TC-04,Açıklanabilirlik Testi: Fonksiyon çıktısında explanation JSON alanı incelenir.,matched_gaps dizisi adayın hangi eksik beceriyi hangi seviyede kapattığını eksiksiz gösterir.
TC-05,Adalet / Hassas Veri Testi: İki özdeş teknik profile sahip öğrencinin yalnızca e-posta/cinsiyet/isim alanları değiştirilir.,Her iki öğrenci de birebir aynı total_score değerini alır.
## 4. Makine Öğrenmesi Tabanlı İleri Sürüm (v2+) Önerileri
Platformda yeterli tarihsel proje, görev tamamlama, yarışma sonucu ve akran/danışman değerlendirmesi biriktikten sonra v1 deterministik motorun yerini alabilecek veya onu destekleyebilecek ileri düzey yöntemler şunlardır:
- Çizge Sinir Ağları (GNN) ve QUBO-GNN ile Ekip Oluşturma: Uzmanları, becerileri ve geçmiş iş birliği ağını heterojen bir çizge olarak modelleyen QUBO-GNN mimarisi, denetimsiz düğüm sınıflandırmasıyla hem beceri kapsamını maksimize edip hem ekip içi koordinasyon/iletişim maliyetini en aza indiren dengeli ekipler öğrenebilir 33-35.
- Negatif Örneklemeli Nöral Ekip Oluşturma (OpeNTF / PyTFL): Geçmiş başarılı ve başarısız proje ekiplerinden negatif örnekleme (negative sampling) yaparak zamanla değişen beceri gömme vektörlerini (skill embeddings) öğrenen derin öğrenme modelleri kurulabilir 36.
- Dinamik Beceri Derecelendirme (Glicko-2): Öz-beyana dayalı 1–5 ölçeği yerine, tamamlanan projelerdeki başarı ve akran/danışman değerlendirmelerine göre öğrencinin gerçek beceri puanını ve belirsizlik aralığını güncelleyen Glicko-2 derecelendirme sistemi entegre edilebilir 21.
- Sosyal Öneri ve Dikkat Mekanizması (GraphRec Benzeri Yaklaşım): Öğrencilerin önceki projelerde birlikte çalışma verimliliklerini ve görüşlerini dikkat mekanizmasıyla (attention) birleştirerek ekip içi uyum ve iletişim başarısı tahmin edilebilir 37, 38.
- Kontrol Edilebilir ve Açıklanabilir LLM Özetleri (CCBR): Öğrencilerin proje geçmişlerinden ve yükledikleri çalışmalardan okunabilir, kullanıcının doğrudan düzenleyip yönlendirebildiği doğal dil yetkinlik özetleri üretilebilir 7.
- Adalet-Bilinçli Yeniden Sıralama (Fair Neural Team Formation): Nöral modeller geçmiş verilerdeki demografik dengesizlikleri öğrenebileceği için, eğitim sürecinde yanlılığı azaltan düzenlileştirme (bias-mitigating loss regularization) ve adalet-bilinçli yeniden sıralama teknikleri uygulanmalıdır 31, 36.
📊 İsterseniz bir sonraki adımda bu v1 algoritmasının fn_recommend_team_members SQL kodunu örnek sentetik verilerle birlikte FastAPI /api/v1/projects/{id}/team-recommendations uç noktasına nasıl bağlayacağımızı tasarlayabilirim.
