# RH-009 · Veritabanı yetkilendirme tasarımı

## Güven sınırı

Uygulama rolleri (`roles`, `user_roles`) iş yetkisini, PostgreSQL rolleri bağlantı ve nesne yetkilerini belirler. Doğrulanmış HTTP kimliği RH-012 sözleşmesidir. Sunucu aynı fiziksel bağlantı ve işlemde parametrik olarak `set_config('researchhub.actor_id', :actor, true)` çalıştırır. İstemci kimliği, rol alanı ve eski belirteç rolleri yetki kaynağı değildir. Commit veya rollback sonrası bağlantı havuza döner. Keyfi SQL çalıştırabilen bir `rh_app` bağlantısı kimliği taklit edebilir. GUC güvenilen API bağlamıdır. HTTP istemcisine DB bağlantısı veya SQL çalıştırma arayüzü sağlanması bu sınırı bozar.

## Nesne ve rol ayrımı

| Kimlik | Sınır |
|---|---|
| Bootstrap ve göç yöneticisi | Küme rolleri ve Alembic. Ortam sahibinin ayrı yönetim kimliği. |
| Sentetik yükleyici | Yalnız açıkça seçilmiş yerel test/demo DB’sinde yönetim bağlantısı. |
| `rh_owner` | NOLOGIN, korunan şema ve tabloların sahibi. FORCE RLS. |
| `rh_app` | Dışarıdan sağlanan giriş bilgileri, seçili sütunlarda aktöre bağlı RLS okuması ve beş sabit CALL. |
| `rh_authz` | NOLOGIN, döngüsüz kapsam kararı için gerekli kimlik ve ilişki alanlarını okur. |
| `rh_command` | NOLOGIN, beş komut ve işlem sonunda çalışan iç tetikleyiciler. Doğrulama ve kilitlerden sonra bütünlük için tam satır kümeleri. |
| `rh_report` | NOLOGIN, güvenlik bariyerli raporların sahibi. Yalnız gerekli sütunlar ve rapor kapsamına uygun tam çocuk kümeleri. |
| `rh_mask` | NOLOGIN, RH-010 maskeli görünümünün sahibi. Ham temas sütunları yalnız kapsamlı maskeli projeksiyon için okunur. |
| `rh_observer` | Dışarıdan sağlanan giriş bilgileri, izin listeli şema metaverisi okuması. |

İç kapsam işlevleri özel şemada sabit arama yolu ve nitelikli başvurularla çalışır. Ayrı yordam rolünün politika bağımlılıkları başka aktör politikalarını çağırmaz. Uygulama ve gözlemci, sahiplik rollerini üstlenemez. RH-012 dar hash erişimini ayrı `rh_credential_owner` ve `rh_credential_reader` sınırında açar. Hesap yönetimi RH-023’e, ürün uçları ve kullanıcı akışları RH-013/RH-025’e bağlıdır. [Kimlik doğrulama ve ACL](AUTHENTICATION.md)

Komutlar kendi yetki denetimlerini ve kilit sıralarını korur. Komut rolünün görünürlüğü kısıtlı çağıranın aldığı satır kümesinden bağımsızdır. Denetim eklemesi komutla aynı işlemdedir. RH-010 olay doğrulamasını ve yetkili temizlenmiş audit okumasını uygular. Rapor rolü uygulamaya görev içeriklerini, gider satırlarını veya taslak değerlendirme puanlarını açmadan ilgili yetkili üst kaydın tüm uygun çocuklarını toplar.

## Kurulum yaşam döngüsü

Küme yöneticisi `database/provision_roles.sql` dosyasını çalıştırır. Betik yalnız ResearchHub ad alanındaki küme rollerini oluşturur ve önceden var olan rollerin yetki niteliklerini doğrular. Giriş bilgileri depo dışından, ortam yöneticisi tarafından verilir. Alembic veritabanı yerel sahiplik, izin ve politikaların tek kaynağıdır. Yerel geri alma başka veritabanlarının kullanabileceği küme rollerini silmez.

## RLS ve sütun envanteri

20 alan tablosunda ENABLE ve FORCE RLS etkin. Aşağıdaki hücrelerdeki okuma kapsamı `rh_app` içindir. Uygulamanın INSERT, UPDATE, DELETE ve TRUNCATE izinleri kapalıdır. `rh_owner` için aktör politikası yoktur. Rol, şema sahipliğini kullanarak idari DDL yapabildiği için bağlanan kimliklerden ayrı tutulur.

| Tablo | Uygulama SELECT kapsamı | Dışarıda kalan veri ve iç yol |
|---|---|---|
| `roles` | Aktif aktöre kod ve kimlik | Komut rolü rol kaydını kilitleyebilir. |
| `users` | Öz kimlik, görünen ad, aktiflik ve oluşturma zamanı | E-posta, telefon ve hash kapalı. İç kapsam sahibi yalnız kimlik ve aktifliği okur. |
| `user_roles` | Öz rol ilişkileri | Komut rolü yetkiyi kilit altında yeniden denetler. |
| `skills` | Aktif aktöre beceri kataloğu | Yazım kapalı. |
| `user_skills` | Öz beceriler | Başkasının becerileri ve aday keşfi kapalı. |
| `opportunities` | Fırsatın güncel koordinatörü | Öğrenci açık fırsatların yayın projeksiyonunu görür. Listelenmemiş ve bilinmeyen fırsat komutta aynı kapsam reddini verir. |
| `projects` | Aktif üye, atanmış aktif danışman veya bağlı fırsat koordinatörü | Komut kendi aktörü için planlama aşamasında proje ekler. |
| `project_members` | Görünür projenin aktif üyelikleri | İç komut yolu geçmiş üyeliği bulup yeniden etkinleştirebilir. |
| `project_skills` | Görünür proje | Öneri rızası veya aday profili sağlamaz. |
| `project_advisors` | Görünür projenin aktif atamaları | Geçmiş atama yeni erişim sağlamaz. |
| `milestones` | Görünür proje | Yazım kapalı. |
| `tasks` | Koordinatör, danışman ve lider için kendi proje kapsamı. Diğer aktif üyeler için kendine atanmış görev. | Komut yalnız durum, güncelleme ve tamamlanma alanlarını değiştirir. |
| `research_resources` | Görünür proje | Yazım kapalı. |
| `mentor_sessions` | Aktif atanmış danışmanın kendi görüşmeleri | Diğer roller ham danışman notunu okuyamaz. |
| `budgets` | Aktif lider veya ilgili fırsat koordinatörü | Komut yalnız kilit ve toplam denetimi yapar. |
| `expenses` | İlgili fırsat koordinatörü veya aktif üyenin kendi isteği | Yetkili lider, başka isteklilerin ham satırlarını görmeden finans toplamı alabilir. Onay komutu kendi talebini reddeder. |
| `applications` | Aktif lider, ilgili fırsat koordinatörü veya değerlendirme satırıyla atanmış değerlendirici | Sırf değerlendirici rolü atama sayılmaz. |
| `application_evaluations` | Aktif değerlendirici yalnız kendine atanmış satırı okur. | Rapor rolüne yalnız yayımlanmış skorların yetkili proje toplamı açılır. |
| `audit_logs` | Kapalı | Komut, aktörle eşleşen beş olay türünü aynı işlemde ekler. Ham payload ve tablo değişikliği çalışma rollerine kapalı. |
| `recommendation_profiles` | Kapalı | RH-019 açık rıza ve yetkili aday kapsamını tanımlar. |

Tam politika ifadeleri, rol hedefleri, komut türleri, `USING` ve `WITH CHECK` sütunları ile sütun ACL’leri [PostgreSQL kataloğunda](evidence/RH-009/catalog.txt). 68 politika, 18 uygulama okuması, 10 kapsam çözümleme okuması, 25 komut politikası ve 15 rapor okuması içerir. Uygulama politikaları aktöre bağlıdır. Kapsam çözümleyicinin sınırlı sütun okumaları ve komutun bütünlük için tam okumaları ayrı NOLOGIN rollere yönelir. Bunlar birbirini çağıran tablolardaki aktör politikalarına geri dönmez.

## Komutlar ve raporlar

Beş CALL `rh_command` sahipli SECURITY DEFINER olarak çalışır. Varsayılan READ COMMITTED, fırsat → proje → üyelik ve fırsat → bütçe → gider sıraları korunur. Kilit için gerekli UPDATE sütun izni, yalnız kilitlenen tablolarda `WITH CHECK (false)` ile yazıma kapanır. Gerçek INSERT ve UPDATE politikaları komutun izinli alanlarını ek sınırla denetler. Identity değerleri tablonun ekleme işlemiyle üretilir ve komut rolüne doğrudan sequence izni verilmez. Tetikleyiciler var olan olay, kilit ve SQLSTATE sözleşmesini sürdürür. İşlem sonuna kalan üç tetikleyici ayrı komut sahipliğiyle aynı tam satır kapsamından okur. [CALL sözleşmeleri](STORED_PROCEDURES.md)

Yedi görünüm `rh_report` sahipli `security_barrier` ve owner-context kullanır. `rh_report` kaynaklarda tablo sahibi değildir, BYPASSRLS yetkisi yoktur ve yalnız gereken sütunları okur. İlerleme ve iş yükü görünen projenin tam görev ve aktif üyelik kümesini kullanır. Finans lider ve koordinatör kapsamına, başarı özeti aynı kapsam ve yayımlanmış skorlara bağlıdır. Öğrenci becerileri öz kapsamla sınırlıdır. Danışman öz atamalarını, koordinatör ilgili proje atamalarının ve görüşmelerinin toplamını görür. Açık fırsatlar öğrenci ve koordinatör için anlık kabul penceresine bağlıdır. Yetkisiz satır adı geçen görünümde görünmez. Üç skaler okuyucu aynı görünümleri kullanır ve kapsam dışı proje için NULL döndürür. Ayrı bootstrap süper kullanıcı oturumu bakım çıktısının tamamını okuyabilir. `SET ROLE rh_app` sonrası bakım kapsamı kapalıdır. [Görünüm sözleşmeleri](DATABASE_VIEWS.md)

RH-010, `rh_mask` sahipli maskeli görünümü aktif öğrenci öz ve aktif proje kapsamına açar. `rh_app` ham temas sütunlarını okuyamaz. `rh_observer` profil ve audit olaylarını okuyamaz. Audit metadata raporu yalnız aktif yönetici aktörüne açık. RH-010 ile 68 RH-009 politikasına iki ayrı okuma politikası eklendi. Gözlemci yalnız `rh_observation.authorization_inventory` üzerinden izin listeli tablo adlarını ve RLS bayraklarını görür. Katalog, paylaşılan PostgreSQL üstverisi ve kullanıcıya ait geçici nesneler sunucunun ayrı idari katmanıdır. Serbest SQL arayüzü sunulmaz. [Güncel maske ve audit izinleri](MASKING_AND_AUDIT.md)

## Hata ve işletim sözleşmesi

Eksik, boş, biçimsiz, sıfır, negatif, bigint taşması, bilinmeyen ve pasif aktör okumalarda veri üretmez. Yetkisiz CALL `42501` üretir. Kapsam içindeki çakışmalar önceki `23505`, `P2001` ve `P0002` sözleşmelerine uyar. Geçersiz parametre `22023` verir. İstemciye kısıt adı, SQL metni, iç ayrıntı veya parametre döndürmeden güvenli hata eşlemesi RH-012/RH-013 entegrasyonunda yapılır. PostgreSQL FK/UNIQUE ayrıntıları ayrı güvenilen bakım kimliği için kalır. Bilinen bir üst kayıtta izinli komutun durum hatası iş akışı bilgisini taşır.

Linux ve Windows kurulumunda başlangıçta servis rolleri NOLOGIN. Küme yöneticisi `rh_app` ve gerekirse `rh_observer` için LOGIN ve parola işlerini Git dışından ayarlar. Diğer beş rol için LOGIN ve üyelik kapalıdır. Yönetim/seed başlatıcısı ve üretim API süreci farklı ortam sırları kullanır. Kurulum veya yükseltme özgün Alembic yöneticisiyle yapılır. Standart dışı `public` ACL, sahiplik, ek nesne veya ayrıcalıklı rol üyeliği varsa yükseltme bunları incelemek için durur. Geri alma yalnız geçici veritabanında sınandı ve küme rollerini bırakır.

RH-010 üretim maskesi, audit olay alanı filtreleri ve salt eklemeyi uygular. Hesap/parola doğrulama kimliği, oturum ve doğrulanmış API aktör bağlamı RH-012’ye aittir. Hesap ve rol yönetim işlemleri RH-023’te dar arayüzle tanımlanır. Bağımsız proje gider onayı kapalıdır. [Test kanıtı](evidence/RH-009.md)

RH-013, proje/alt kaynak kapsamı ve tam rapor ile kısıtlı detay ayrımını gerçek ürün uçlarında kullanır. Kapalı veya bilinmeyen üst kaynakların yanıtı eşdeğer 404. Beş iş yazımı `CALL` ile gerçekleşir. [Ürün API yetki sınırı](CORE_API.md)

RH-023, rol ve hesap değişikliklerini güncel etkin admin rolünü işlem içinde doğrulayan dar komutlarla sınırlar. İki runtime LOGIN, FORCE RLS ve NOLOGIN sahiplik sınırları korunur. [Yetki matrisi ve kilit sırası](ADMINISTRATION.md)
