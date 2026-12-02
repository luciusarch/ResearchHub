# Güvenlik ve yetki

RH-012’de FastAPI Argon2id ile parola doğrular. JWT imzası, issuer, audience, süre ve hesap durumu doğrulanır. Aktör doğrulanmış subject'ten gelir. İstemci rolü, aktör kimliği ve JWT içindeki eski rol bilgisi yetki vermez. Her işlemde sunucu rol ve üyelik bağlamını veritabanından çözer. Hatalar kişisel veri, SQL ve belirteç içermez.

| Uygulama rolü | Kaynak ve izin | Satır / sütun kapsamı | Veritabanı yolu | Engellenen örnek |
|---|---|---|---|---|
| System Administrator | Hesap ve rol yönetimi, denetim özeti | Kullanıcı kimliği, durum, rol, temizlenmiş olay | Kısıtlı yönetim rutinleri | Hash, token, olay silme |
| Project Coordinator | Fırsat yönetimi, başvuru ve onay | Kendi fırsatı, bağlı proje ve bütçe, izin verilen iş alanları | RLS + komutlar | Başka koordinatörün fırsatı |
| Academic Advisor | Atanmış proje ve görüşme | Atanmış proje ve danışman notu, sınırlı profil | RLS + mentor komutu | Harcama onayı |
| Team Leader | Ekip, görev, başvuru, gider isteği | Lider olduğu proje, maskeli mevcut üye ve iş verisi | RLS + iş rutinleri | Kapasiteyi değiştirme, kendi giderini onaylama |
| Student | Öz profil, üyelik, kendi görevi | Kendi profil alanları, üye olduğu proje ve yetkili görev | RLS + öz profil komutu | Başka kişinin ham iletişimi |
| Evaluator | Atanmış başvuru ve kendi puanı | Atanmış başvuru, kendi taslak değerlendirmesi | RLS + değerlendirme komutu | Atanmamış kayıt, başka taslak |
| Read-only Auditor | Kanıt ve Gözlemevi okuma | İzinli temiz metaveri ve sentetik kanıt | Salt okuma rapor rolü | Serbest SQL veya temel tablo |

Küresel katalogda admin, koordinatör, danışman, öğrenci, değerlendirici ve denetçi bulunur. Team Leader yetkisi `project_members` ilişkisinden gelir. Öğrenci ve akademisyen gibi kullanıcılar birden fazla küresel role sahip olabilir. Bir rol, proje kapsamını otomatik genişletmez.

RH-009, `rh_owner`, `rh_app`, `rh_authz`, `rh_command`, `rh_report`, `rh_mask` ve `rh_observer` rollerini kurar. Ayrı bootstrap kimliği Alembic’i ve izinleri yönetir. Tüm alan tablolarına FORCE RLS uygulanır. Uygulama ve gözlem rolü sahiplik yetkisi, BYPASSRLS veya ayrıcalıklı grup üyeliği almaz. RH-012 ayrı LOGIN kimliği ve NOLOGIN işlev sahibiyle dar parola doğrulama arayüzü kurar. [HTTP kimlik sözleşmesi](AUTHENTICATION.md) [Rol ve politika envanteri](AUTHORIZATION.md)

RH-006 komutları açık işlemde `set_config('researchhub.actor_id', aktor_kimligi, true)` ile kurulan bağlamı kullanır. Havuza yalnız commit veya rollback sonrası bağlantı döner. Eksik bağlam varsayılan ret üretir. Bağlam, sunucu ile veritabanı arasındaki güven sınırının içindedir. Ele geçirilmiş uygulama DB kimliği ve keyfi SQL çalıştırma, özel değişkeni taklit edebilir. Parametrik sorgular, ağ ayrımı, dar GRANT, ayrı servis kimlikleri ve denetim etkiyi sınırlar. [ADR-003](architecture/ADR-003.md) · [RH-006 güvenlik sözleşmesi](STORED_PROCEDURES.md)

Yetkilendirme testleri farklı aktörle aynı bağlantıyı yeniden kullanır, hatadan sonra bağlam sızıntısını dener, eksik ve bozuk bağlamı reddeder, rol yükseltme ve doğrudan tablo erişimini dener. RH-010 maskeli projeksiyonu aktif öğrenci öz ve ortak aktif proje kapsamıyla sınırlar. [ADR-004](architecture/ADR-004.md) ve [ADR-011](architecture/ADR-011.md) bu sınırı tamamlar.

Gözlemevi yalnız yönetici ve salt okunur denetçiye açıktır. Sunucu rapor kimliğini kontrol eder, şema ve nesne izin listesine göre sınırlı katalog alanları veya sentetik ölçüm artefaktı döndürür. Serbest sorgu parametresi bulunmaz. Plan filtre sabitleri, iç sorgu parçaları ve kullanıcı verisi arayüzden önce temizlenir. Denetçi operasyon kayıtlarını ancak ayrıca yetkilendirilmiş, temizlenmiş raporda görür.

RH-009, beş RH-006 komutunu RLS’ye tabi `rh_command` sahibine bağlar. Komutların ve işlem sonu bütünlük tetikleyicilerinin gerekli okumaları tam kapsam alır. `rh_app` doğrudan tablo yazımı yapamaz. Raporda `rh_report` gerekli çocuk satırları, yetkili üst kapsam ve dar sütunlarla okur. Üretim yetkileri ve ayrıcalıklı yöneticilerin DDL erişimi ayrı güven sınırlarıdır. [Yazım ve güven sınırları](DATA_INTEGRITY.md)

Öz profil ham iletişim okuması ve güncellemesi ileride dar öz profil arayüzünden yapılacak. `rh_app` temel tablodan ham iletişimi okuyamaz. Salt okunur rapor kimliğinin yazma ve CALL yetkisi yoktur. RLS politika bağımlılıkları döngüsüz kurulmalı ve komut sahiplerinin erişimi ayrı negatif testlerle doğrulanmalıdır.

RH-010 audit olayı aktöre ve iş kaydına bağlıdır. Beş izinli olayın JSON anahtarları ve türleri sınırlandırılır. Uygulama yöneticisi yalnız temiz olay metadata’sını okur. Saklama ve yetkili DDL ayrı yönetim sınırıdır. [Maske ve audit sözleşmesi](MASKING_AND_AUDIT.md)

RH-013 ürün katmanı kısıtlı `rh_app` iş birimini, sabit SQL, açık yanıt projeksiyonu ve işlem yerel aktörü kullanır. Yönetici audit’i mevcut altı metadata alanıyla sınırlandırılır. Yazma gövdesi 64 KiB. [Ürün sözleşmesi](CORE_API.md)

RH-014, bearer isteklerini sabit same-origin API yollarına bağlar ve HTTP yönlendirmelerini reddeder. Saklama sayfa belleğiyle sınırlı. Çıkış ve değişen veritabanı rolü, eski özel önbellek neslini iptal eder. Menü, görünürlük düzeyinde yardımcıdır. Nesne erişim yetkisini güncel FastAPI ve RLS kararı belirler. [Ön yüz güvenlik sınırı](FRONTEND_FOUNDATION.md)
