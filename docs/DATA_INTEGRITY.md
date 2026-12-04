# RH-004 veritabanı bütünlüğü

PostgreSQL, uygulama katmanını atlayan olağan SQL yazımlarına da aynı kuralları uygular. RH-004, RH-003’ün alan tabloları, anahtarları ve sütunları üzerinde çalışır. Bir iş yazımının yetkili aktörü, saklama politikası ve denetim kaydı ayrı tasarım kararlarıdır. [Veri sözlüğü](DATA_DICTIONARY.md) · [Güvenlik](SECURITY.md)

## Invariant matrisi

| Kural | Gereksinim ve kaynak | Tablo / alanlar | Geçerli durum ve geçersiz örnek | INSERT | UPDATE | DELETE veya ebeveyn değişikliği | Mekanizma ve SQLSTATE | Kabul senaryoları |
|---|---|---|---|---|---|---|---|---|
| I01 | Üyelik ve danışmanlık zamanı, ADR-006 ve FR-06 | `project_members.joined_at/ended_at`, `project_advisors.assigned_at/ended_at` | NULL bitiş veya başlangıca eşit/daha geç bitiş. Ters aralık geçersiz. | CHECK | CHECK, NULL bitişle yeniden etkinleştirme | İlişki anahtarları sabit. Ebeveyn FK’leri korunur. | Satır CHECK `23514`, kapsam değişikliğinde `P2001` | Eşit sınır, erken bitiş ve yeniden katılım. |
| I02 | Tam bir aktif lider, ADR-006 | `projects.status`, `project_members.member_role/ended_at` | Planning, active ve completed projede bir lider, archived projede sıfır veya bir. İki lider ya da arşiv dışı lidersiz commit geçersiz. | Kısmi UNIQUE ve ertelenmiş alt sınır | Üyelik rolü, bitiş ve proje durumu son durumdan denetlenir | Üye silme lider alt sınırına ve FK’lere tabi. Proje silme engelli. | Proje kilidi, kısmi UNIQUE `23505`, ertelenebilir tetikleyici `P2001` | Atomik kurulum, geçerli/geçersiz transfer, gerçek COMMIT ve lider yarışı. |
| I03 | Otoritatif ekip kapasitesi, ADR-006 | `project_members.ended_at`, `projects.independent_team_limit/opportunity_id`, `opportunities.max_team_size` | Aktif sayısı otoritatif limitin altında veya eşit. Geçmiş pasif satırlar sayılmaz. Arşiv dahil tüm durumlar kapsanır. | Üye yazımı kapsamında sayım | Üye reaktivasyonu ve limit azaltımı aynı kapsamda denetlenir | Üye silme sayıyı azaltır. Fırsat linki değişmez. Fırsat limitini düşüren yazım her bağlı projeyi denetler. | Fırsat → proje, yeni VOLATILE sorguda toplama, `P2001` | Sınır, taşma, pasif geçmiş, son koltuk ve iki limit azaltma yarışı. |
| I04 | Proje ve fırsat yaşam döngüsü, FR-02/04 | `projects.status/opportunity_id/id`, `opportunities.status/id` | Geçiş tablosundaki başlangıç ve oklar. Terminal durumdan dönüş veya kapsam anahtarını değiştirme geçersiz. | İlk durum denetimi | Durum oku ve değişmez anahtar denetimi | Fiziksel silme engelli. Fırsat değişiklikleri mevcut başvuruyu yeniden açmaz. | BEFORE, `P2001`, FK'ler `23503` | Açma, kapama, arşiv ve ters geçiş. |
| I05 | Proje başlangıcı ve teslim tarihleri, BR-003 | `projects.starts_at/target_end_at`, `tasks.due_at`, `milestones.due_at` | Başlangıca eşit veya daha geç teslim. Opsiyonel tarihte NULL. Başlangıçtan önceki teslim veya bağımlı satır varken başlangıcın değişmesi geçersiz. | Proje satır kilidi ve çocuk doğrulaması | Tarih değişiklikleri aynı denetimden geçer | Proje başlangıcı değişimi mevcut görev ve kilometre taşlarını kontrol eder. | RH-003 CHECK `23514`, kilitli çapraz tablo denetimi `P2001` | UTC eşdeğeri, erken ve NULL tarihler, ebeveyn–çocuk yarışı. |
| I06 | Aktif görev ataması ve geçmiş, SRS ve ADR-006 | `tasks.status/project_id/assignee_id`, `project_members.ended_at` | Atanmış todo/in_progress/review için aynı projede aktif üyelik. Tarihsel görevlerde önceki üyelik korunur. | Çocuk FK ve aktiflik | Yeniden atama, yeniden açma ve üye sonlandırma kontrolü | Ebeveyn üyeliğin bitişi işlemin sonunda çözülmüş görevleri gerektirir. FK bağlı geçmişi korur. | Proje kilidi, çocuk denetimi ve ertelenebilir ebeveyn tetikleyicisi, `23503` / `P2001` | Geçerli atama, pasif üye, atomik çözüm ve üyelik bitirme yarışı. |
| I07 | Aktif danışman ve görüşme geçmişi, FR-06 | `mentor_sessions.status/project_id/advisor_id`, `project_advisors.ended_at` | Scheduled görüşme, aktif danışman ataması gerektirir. Completed/cancelled geçmişi korunur. | Çocuk FK ve aktiflik | Danışman ve durum değişiklikleri kontrol edilir | Danışman bitişinde planlı görüşmeler işlem sonunda çözülmüş olmalı. | Proje kilidi, çocuk denetimi ve ertelenebilir ebeveyn tetikleyicisi, `23503` / `P2001` | Planlama, pasif danışman reddi, iptal ve sonlandırma yarışı. |
| I08 | İş durumu ve tamamlanma kaydı, ADR-002 ve FR-04/06 | `tasks.status/completed_at`, `milestones.status`, `mentor_sessions.status` | Done zaman içerir. Ongoing ve cancelled boş tamamlanma kullanır. Tamamlanmış görev arşivlenirken tarihi kalır. | İlk durum ve CHECK | Geçiş tablosu ve eşlik eden alan kuralları | Tarihsel çocuk kayıtlarının doğrudan silinmesi engelli. | BEFORE geçiş `P2001`, CHECK `23514` | Tamamlama, yeniden açma, arşiv ve geçmiş değiştirme reddi. |
| I09 | Bütçe üst sınırı, ADR-001 ve FR-07 | `budgets.allocated_amount`, `expenses.budget_id/status/amount` | Yalnız approved toplamı ≤ tahsis. Boş toplam sıfır ve tutar NUMERIC. | Pending masraf ve boş bütçe geçerli | Onay, iptal, çok satırlı yazım ve tahsis düşüşü aynı toplama sözleşmesine tabi | Masraf silme engelli, bağlı bütçe FK korumasında. Kapsam anahtarları sabit. | Bütçe → masraf, kilit sonrası güncel toplam, `P2001` | Sıfır, tam sınır, taşma, iki onay, tahsis ve iptal yarışları. |
| I10 | Masraf geçmişi ve kendi isteğini onaylamama, ADR-001 ve FR-07 | `expenses.requester_id/decided_by/decided_at/amount/status` | Bekleyen talep karar alır. Onaylı talep alanları korunarak iptal edilebilir. Kendi talebini onaylamak geçersiz. | Pending başlangıç | Karar ve değişmez alanlar geçişle doğrulanır | Finansal iz kaybını önleyen silme koruması | BEFORE `P2001`, kendi kararına CHECK `23514` | Geçerli onay, iki karar yarışı, eski tutar/aktör düzenleme ve kendi talebi reddi. |
| I11 | Tek para birimi, SRS | `budgets.currency`, `expenses.budget_id` | ISO 4217 ve ilk masraf öncesi değişiklik. Önceki tutarları yeniden yorumlayan değişiklik geçersiz. | RH-003 ISO kontrolü | Bütçe satır kilidi altında masraf varlığı | Bağlı masraf varken bütçeyi FK korur. | CHECK `23514`, BEFORE `P2001` | Masrafsız para birimi değişikliği ve geçmişe etkili değişikliğin reddi. |
| I12 | Başvuru kabul anı, SRS ve FR-08 | `applications.*`, `opportunities.status/opens_at/closes_at`, `projects.status`, lider/ekip | Açık fırsat, `[opens_at, closes_at)`, planning veya active proje, gönderen aktif lider ve geçerli kapasite. İşlem kilitleri alındığında güvenilir sunucu saati kullanılır. | Fırsat ve proje kilitleri sonrası kabul | Gönderim kimliği ve kapsam sabit, yaşam döngüsü ayrı | Kapanış geçmiş başvuruyu geçersiz kılmaz. Başvuru silme engelli. | BEFORE `P2001`, FK/UNIQUE `23503` / `23505` | Geçerli gönderim, zaman damgası hilesi ve fırsat kapanış yarışı. |
| I13 | Başvuru yaşam döngüsü, FR-08 | `applications.status` | Geçiş tablosundaki ilk durum ve ileri durumlar. Terminal durumdan yeniden başlatma geçersiz. | Submitted başlangıç | Geçiş denetimi | Fiziksel silme engelli | BEFORE `P2001` | İnceleme ve kabul, geçersiz atlama ve terminal durum. |
| I14 | Yazım izolasyonu ve toplu silme sınırı, ADR-001/006/011 | RH-004 yazım korumalı tablolar | READ COMMITTED ve işlem-sonu denetimi. Eski snapshot veya satır tetikleyicilerini atlayan toplu silme geçersiz. | İzolasyon denetimi | İzolasyon denetimi | İzolasyon denetimi ve TRUNCATE koruması | `0A000` / `P2001`, PostgreSQL kilitleri ve yeniden deneme `40001` / `40P01` | Daha güçlü izolasyon, UPSERT, çok satırlı yazım ve rollback. |

## Yaşam döngüsü

Oklar durum değiştiren işlemleri gösterir. Yetki, aktörün gerçek kimliği ve iş akışını kimin başlatabildiği RH-006, RH-009 ve RH-012’de ele alınır.

| Kayıt | İlk durum | İzinli değişiklikler | Terminal ve eşlik eden alanlar |
|---|---|---|---|
| Proje | planning veya active | planning → active / archived, active → completed / archived, completed → archived | Archived’dan dönüş yok. Durum korunarak izinli alanlar düzenlenebilir. Arşiv dışı projede işlem sonunda lider gerekir. |
| Fırsat | draft veya open | draft → open, open → closed | Closed’dan dönüş yok. Var olan başvuru geçmişi korunur. |
| Görev | todo | Todo, in_progress, review kendi arasında veya done/cancelled/archived durumuna. Done → ongoing veya archived. Cancelled → archived. | Done için tamamlanma zamanı zorunlu, yeniden açmada temizlenir. Tamamlanmış görev arşive alınırken zaman korunur. Archived geçmişi değişmez. |
| Kilometre taşı | open | open → done / cancelled | Done ve cancelled terminal. |
| Danışman görüşmesi | scheduled | scheduled → completed / cancelled | Completed ve cancelled terminal. Planlı görüşmenin danışmanı değişebilir. Geçmiş geri bildirimi ayrı alandır. |
| Başvuru | submitted | submitted → under_review / withdrawn, under_review → accepted / rejected / withdrawn | Accepted, rejected ve withdrawn terminal. Gönderim kapsamı, zamanı ve gönderen değişmez. |
| Masraf | pending | pending → approved / rejected / cancelled, approved → cancelled | Bekleyen tutar ve kategori karardan önce düzenlenebilir. Onay sonrası iptal özgün karar ve talep bilgilerini korur. Rejected ve cancelled terminal. |

Aktif üyelik ve danışman ataması `ended_at IS NULL` ile belirlenir. Yeniden etkinleştirme aynı doğal anahtarlı satırın bitişini kaldırır. Bu satır birden fazla ayrık tarihsel aralığın kaydı değildir. Ayrı bir tarihçe tablosu yerine olay geçmişini RH-010 tamamlayacaktır. Hesabın `is_active` alanı, küresel rol ve proje üyeliğinin rolü ayrı olgulardır. Hesabın kapanması üyeliği veya danışman atamasını kendiliğinden bitirmez. RH-009 ve RH-012 erişim ve oturum kurallarını uygular.

## İşlem, kilit ve hata sözleşmesi

- **READ COMMITTED.** Yazım korumaları bu izolasyonu şart koşar. REPEATABLE READ ve SERIALIZABLE oturumlarında korumalı yazımlara `0A000` gelir. Daha güçlü snapshot altında kilidi bekleyen işlemin eski satır kümesiyle karar vermesi bu yolla engellenir.
- **Ekip.** Bağlı projede önce fırsat, sonra proje satırı. Bağımsız projede proje satırı. Bir fırsatı kullanan projeler PK sırasıyla kilitlenir. Görev ve danışmanlık yazımları ortak proje kilidini kullanır. Üyelik ve danışmanlık bitişi için ertelenebilir denetim aynı proje kapsamında işlemin son durumuna bakar.
- **Bütçe.** Masraf yazımı bütçe satırında `FOR NO KEY UPDATE` ile serileşir. Tahsis değişikliği bütçe UPDATE kilidine katılır. Aynı kapsamdaki onay toplamı ayrı VOLATILE sorguda yeniden okunur. PostgreSQL READ COMMITTED’de bu sorgu, kilit beklerken tamamlanan işlemlerin verisini ve işlemin kendi önceki yazımlarını görür.
- **Doğrudan SQL.** Bir UPDATE/DELETE önce hedef satırı kilitleyebilir. Uygulama komutları fırsat → proje → üyelik ve bütçe → masraf sırasını önceden almalıdır. Ham SQL kilit sırasını tersine çevirdiğinde PostgreSQL `40P01` döndürebilir. Yazmayı yapan taraf `40P01` ve `40001` için güvenli işlemi baştan ve sınırlı sayıda tekrarlar. İş kuralı hatası `P2001` için işlemi aynı girdilerle tekrarlamak uygun değildir.
- **Ertelenebilir denetimler.** `DEFERRABLE INITIALLY DEFERRED` ile proje ve ilk lider, lider transferi ve ilişki sonlandırma atomik çalışır. `SET CONSTRAINTS … IMMEDIATE` ilgili denetimi erkene alır. Kısmi UNIQUE lider üst sınırı anlık olduğundan lider transferinde önce eski liderin rolü veya aktifliği değiştirilir.
- **Yerel kısıt ve parametre hataları.** `23502` NOT NULL, `23503` FK, `23505` PK/UNIQUE ve tekil indeks, `23514` CHECK. RH-006’daki doğrulanmamış komut girdileri için planlanan `22023` ayrıdır. `P2001` hataları kural adını tanı alanında taşır. Hata iletileri talep içeriği veya kimlik bilgisi içermez.
- **Yetki sınırı.** Fonksiyonlar çağıranın yetkileriyle ve sabit arama yolu ile çalışır. İç fonksiyonların PUBLIC EXECUTE izni geri alınır. `row_security=off` kapsamdaki RLS sonucu kısmi veri döndürmek yerine hata verir. RH-009, yetki denetiminden sonra kilitli toplamın tamamını gören komut yolunu test etmelidir. Geliştirme bootstrap hesabı DDL yetkilidir ve üretim yetkilendirme kanıtı sayılmaz. Tetikleyici kapatan yönetim işlemleri olağan yazım sözleşmesinin dışındadır.

## Hata kimlikleri

İstemci eşlemesinde SQLSTATE ve PostgreSQL tanı alanındaki kural adı birlikte kullanılır.

| Kurallar | SQLSTATE | Tanı adı veya örnek |
|---|---|---|
| I01 | `23514` | `ck_project_members_interval`, `ck_project_advisors_interval` |
| I02 | `23505`, `P2001` | `ux_project_members_active_leader`, `rh004_active_leader` |
| I03 | `P2001` | `rh004_team_capacity` |
| I04 | `P2001` | `rh004_project_status`, `rh004_opportunity_status`, `rh004_project_identity` |
| I05 | `23514`, `P2001` | `ck_projects_date_order`, `rh004_project_start`, `ri_tasks_project_start`, `ri_milestones_project_start` |
| I06–I07 | `23503`, `P2001` | FK adı, `ri_tasks_active_assignee`, `ri_mentor_sessions_active_advisor` |
| I08 | `23514`, `P2001` | `ck_tasks_completion`, `ri_tasks_transition`, `ri_tasks_history`, `ri_milestones_transition`, `ri_mentor_sessions_transition` |
| I09–I10 | `23514`, `P2001` | `ck_expenses_amount`, `ck_expenses_no_self_approval`, `rh004_budget_limit`, `rh004_expense_state`, `rh004_expense_history` |
| I11 | `23514`, `P2001` | `ck_budgets_currency_iso4217`, `rh004_budget_currency` |
| I12–I13 | `23503`, `23505`, `P2001` | FK ve UNIQUE adları, `rh004_application_window`, `rh004_application_project_state`, `rh004_application_submitter`, `rh004_application_state` |
| I14 | `0A000`, `P2001` | `rh004_write_isolation`, `rh004_truncate` |

Yazılabilir bir CTE’de bağlı çocuk işlenmeden önce doğrulama için gerekli ebeveyn satırı görünür ve kilitlenebilir olmalıdır. Bağlı nesneleri bağımsız SQL ifadeleriyle aynı işlem içinde ebeveyn, ardından çocuk sırasıyla yazın. Boyut/iş durumuna etkisi bulunmayan geçmiş silme politikaları ürün kararı olarak bekler.

## RH-005 ve RH-006 kullanım sırası

1. Fırsat ile limitini kurun veya pozitif bağımsız proje limitini sağlayın. Projeyi ve aktif lideri aynı işlemde ekleyin. Geçmiş/pasif üyeleri doğru tarih sırasıyla ekleyin, aktif üyeleri limite göre sayın.
2. Açık görevleri aktif üyeye ve planlı görüşmeleri aktif danışmana bağlayın. Tarihsel görev ve görüşmeleri önce izinli başlangıç durumunda oluşturun, sonra durum geçişlerini uygulayın. Üyeliği ya da atamayı bitirmeden önce açık işleri çözün.
3. Bütçeyi doğru para birimiyle açın. Masrafı pending kaydedin, sonra farklı aktörle karar verin. Onay toplamının tahsis içinde kalmasını sağlayın. Düzeltmede onaylı satırı iptal edip ayrı istek oluşturun.
4. Sentetik başvuru için gerçek yükleme anını içeren açık fırsat penceresi kullanın. Sabit sentetik `submitted_at` değeri aynı pencereye düşmeli ve kabul anından ileri olmamalı. Tarihsel senaryoda önce bu koşullarla geçerli başvuru yapın, sonra fırsatı kapatıp geçişleri uygulayın. Kabul kuralı sistem saati ile sınandığından tekrar üretilebilir yükleme aralığı veri setiyle birlikte belgelenmelidir.
5. RH-006 prosedürleri kilit sırasına uyar, beklenen eski durumu sınar ve işlemi çağırana bırakır. `sp_update_task_status` done’a girerken `completed_at` yazar, yeniden açarken temizler, arşivlenen tamamlanma geçmişini korur. Aktör ve denetim olayı komut katmanında belirlenir. [Planlanan SQL sözleşmeleri](SQL_OBJECTS_PLAN.md)

## RH-020 L1 kaynak yazımları

Kaynak ekleme ve düzenleme, mevcut ekip kilit sırasını izler. Beklenen düzenleme sürümü kaynak satırı kilitliyken karşılaştırılır. Eski sürüm `P2001` ve `rh020_stale_resource`, değişmez kimlik yazımı `P2001` ve `rh020_resource_identity`, aynı projedeki normalize DOI çakışması `23505` ve `ux_research_resources_project_doi_normalized` döndürür. Kaynak ve audit yazımı aynı işlemde tamamlanır. [Komutlar ve kabul kanıtı](LIBRARY_MENTOR.md)

## RH-020 L2 görüşme yazımları

Yordamlar danışman yetkisini RH-004 proje kilidinden sonra yeniden doğrular ve oturumun `scheduled` durumunu beklenen sürümle sınar. Eski sürüm `P2001` ve `rh020_stale_mentor_session` döndürür. Sonlandırılan atamada planlanmış görüşme bırakmayan ertelenebilir denetim geçerliliğini korur. [Komutlar ve kabul kanıtı](LIBRARY_MENTOR.md)
