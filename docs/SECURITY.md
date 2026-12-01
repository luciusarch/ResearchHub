# Güvenlik ve yetki

FastAPI Argon2id ile parola doğrular. JWT imzası, issuer, audience, süre ve hesap durumu doğrulanır. Aktör doğrulanmış subject'ten gelir. İstemci rolü, aktör kimliği ve JWT içindeki eski rol bilgisi yetki vermez. Her işlemde sunucu rol ve üyelik bağlamını veritabanından çözer. Hatalar kişisel veri, SQL ve belirteç içermez.

| Uygulama rolü | Kaynak ve izin | Satır / sütun kapsamı | Veritabanı yolu | Engellenen örnek |
|---|---|---|---|---|
| System Administrator | Hesap ve rol yönetimi, denetim özeti | Kullanıcı kimliği, durum, rol, temizlenmiş olay | Kısıtlı yönetim rutinleri | Hash, token, olay silme |
| Project Coordinator | Fırsat yönetimi, başvuru ve onay | Kendi fırsatı, bağlı proje ve bütçe, izin verilen iş alanları | RLS + komutlar | Başka koordinatörün fırsatı |
| Academic Advisor | Atanmış proje ve görüşme | Atanmış proje ve danışman notu, sınırlı profil | RLS + mentor komutu | Harcama onayı |
| Team Leader | Ekip, görev, başvuru, gider isteği | Lider olduğu proje, maskeli aday ve iş verisi | RLS + iş rutinleri | Kapasiteyi değiştirme, kendi giderini onaylama |
| Student | Öz profil, üyelik, kendi görevi | Kendi profil alanları, üye olduğu proje ve yetkili görev | RLS + öz profil komutu | Başka kişinin ham iletişimi |
| Evaluator | Atanmış başvuru ve kendi puanı | Atanmış başvuru, kendi taslak değerlendirmesi | RLS + değerlendirme komutu | Atanmamış kayıt, başka taslak |
| Read-only Auditor | Kanıt ve Gözlemevi okuma | İzinli temiz metaveri ve sentetik kanıt | Salt okuma rapor rolü | Serbest SQL veya temel tablo |

Küresel katalogda admin, koordinatör, danışman, öğrenci, değerlendirici ve denetçi bulunur. Team Leader yetkisi `project_members` ilişkisinden gelir. Öğrenci ve akademisyen gibi kullanıcılar birden fazla küresel role sahip olabilir. Bir rol, proje kapsamını otomatik genişletmez.

PostgreSQL rolleri `rh_owner` (NOLOGIN şema sahibi), ayrı göç kimliği, `rh_app` (kısıtlı bağlantı), `rh_command` (NOLOGIN dar komut sahibi), `rh_mask` (NOLOGIN maske sahibi) ve `rh_observer` (rapor kapsamı) şeklinde planlanır. Kimlik doğrulama için ayrı kısıtlı kimlik ve açık sütun projeksiyonu gerekir. Varsayılan rol, şema ve rutin izinleri geri alınır. Çalışma rolleri NO BYPASSRLS ve tablo sahipliğinden ayrı tutulur. Uygun tablolarda FORCE RLS uygulanır. İş rolüne komut veya maske sahibi rol üyeliği verilmez.

RH-006 komutları açık işlemde `set_config('researchhub.actor_id', aktor_kimligi, true)` ile kurulan bağlamı kullanır. Havuza yalnız commit veya rollback sonrası bağlantı döner. Eksik bağlam varsayılan ret üretir. Bağlam, sunucu ile veritabanı arasındaki güven sınırının içindedir. Ele geçirilmiş uygulama DB kimliği ve keyfi SQL çalıştırma, özel değişkeni taklit edebilir. Parametrik sorgular, ağ ayrımı, dar GRANT, ayrı servis kimlikleri ve denetim etkiyi sınırlar. [ADR-003](architecture/ADR-003.md) · [RH-006 güvenlik sözleşmesi](STORED_PROCEDURES.md)

Yetkilendirme testleri farklı aktörle aynı bağlantıyı yeniden kullanır, hatadan sonra bağlam sızıntısını dener, eksik ve bozuk bağlamı reddeder, rol yükseltme ve doğrudan tablo erişimini dener. Maskeli okuma yalnız görünür kullanıcıyı döndürür. [ADR-004](architecture/ADR-004.md) ve [ADR-011](architecture/ADR-011.md) bu sınırı tamamlar.

Gözlemevi yalnız yönetici ve salt okunur denetçiye açıktır. Sunucu rapor kimliğini kontrol eder, şema ve nesne izin listesine göre sınırlı katalog alanları veya sentetik ölçüm artefaktı döndürür. Serbest sorgu parametresi bulunmaz. Plan filtre sabitleri, iç sorgu parçaları ve kullanıcı verisi arayüzden önce temizlenir. Denetçi operasyon kayıtlarını ancak ayrıca yetkilendirilmiş, temizlenmiş raporda görür.

RH-004’ün PL/pgSQL işlevleri çağıranın yetkileriyle, sabit arama yolu ve açık şema başvurularıyla çalışır. `row_security=off` ilgili kapsamı RLS filtreleyecekse sorguyu hata ile keser. RH-009 dar komut rolünün yetki denetiminden sonra kapasite ve finans toplamını eksiksiz gördüğünü doğrulamalıdır. Geniş yetkili geliştirme hesabı ile alınan sonuçlar iş kuralı kanıtıdır. Üretim yetkileri ve ayrıcalıklı yöneticilerin DDL erişimi ayrı güven sınırlarıdır. [Yazım ve güven sınırları](DATA_INTEGRITY.md)

Öz profil ham iletişim okuması ve güncellemesi dar öz profil arayüzünden yapılır. `rh_app` temel tablodan ham iletişimi okuyamaz. Salt okunur rapor kimliğinin yazma ve CALL yetkisi yoktur. RLS politika bağımlılıkları döngüsüz kurulmalı ve komut sahiplerinin erişimi ayrı negatif testlerle doğrulanmalıdır.
