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
| `rh_mask` | NOLOGIN, RH-010’a ayrılmış. Ham iletişim ve maskeli profil erişimi henüz kapalı. |
| `rh_observer` | Dışarıdan sağlanan giriş bilgileri, izin listeli şema metaverisi okuması. |

İç kapsam işlevleri özel şemada sabit arama yolu ve nitelikli başvurularla çalışır. Ayrı yordam rolünün politika bağımlılıkları başka aktör politikalarını çağırmaz. Uygulama ve gözlemci, sahiplik rollerini üstlenemez. Hesap yönetimi, kimlik doğrulama amaçlı dar hash erişimi ve ham öz iletişim için ileride ayrı arayüz gerekir.

Komutlar kendi yetki denetimlerini ve kilit sıralarını korur. Komut rolünün görünürlüğü kısıtlı çağıranın aldığı satır kümesinden bağımsızdır. Denetim eklemesi komutla aynı işlemdedir. Olay filtreleme ve yetkili temizlenmiş audit okuması RH-010 kapsamındadır. Rapor rolü uygulamaya görev içeriklerini, gider satırlarını veya taslak değerlendirme puanlarını açmadan ilgili yetkili üst kaydın tüm uygun çocuklarını toplar.

## Kurulum yaşam döngüsü

Küme yöneticisi `database/provision_roles.sql` dosyasını çalıştırır. Betik yalnız ResearchHub ad alanındaki küme rollerini oluşturur ve önceden var olan rollerin yetki niteliklerini doğrular. Giriş bilgileri depo dışından, ortam yöneticisi tarafından verilir. Alembic veritabanı yerel sahiplik, izin ve politikaların tek kaynağıdır. Yerel geri alma başka veritabanlarının kullanabileceği küme rollerini silmez.
