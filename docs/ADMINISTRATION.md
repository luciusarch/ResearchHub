# RH-023 · Güvenli Yönetim Merkezi

`/admin` etkin uygulama yöneticilerine ayrılmıştır. Özet ve kullanıcı okumaları, güncel aktörü PostgreSQL'de doğrulayan `fn_admin_accounts()` projeksiyonunu kullanır. Kimlik, görünen ad, hesap durumu, oluşturulma zamanı ve uygulama rolleri gösterilir. İletişim bilgileri ile parola hash'i bu projeksiyonun dışındadır. Proje, mentor ve profil kapsamı kendi RLS ilişkilerine tabidir. Uygulama `admin` rolü PostgreSQL küme rolü değildir. [Yetkilendirme](AUTHORIZATION.md) · [Audit](MASKING_AND_AUDIT.md)

| İşlem | Etkin admin | Diğer etkin hesap | Pasif veya oturumsuz |
| --- | --- | --- | --- |
| Yönetim okuma ve komutları | İzinli kapsam | 403 | 401 |
| Öz parola değişikliği | Kendi hesabı | Kendi hesabı | 401 |
| Audit okuma | Yalnız metadata | 403 | 401 |

`rh_app` ve `rh_credential_reader` ayrı kısıtlı LOGIN olarak kalır. Yönetim yordamları `rh_command`, parola değiştirme yordamı `rh_credential_owner` NOLOGIN sahipliğindedir. Tarayıcı yalnız veri parametreleri gönderir. Definer yordamları sabit `pg_catalog, pg_temp` arama yolunu ve FORCE RLS sınırını kullanır. Ham yazım ve parola okuma çalışma zamanı LOGIN'lerine verilmez. [Kimlik doğrulama](AUTHENTICATION.md)

## API

| Yol | İşlem |
| --- | --- |
| GET `/api/v1/admin/summary` | Hesap sayısı ve rol dağılımı |
| GET `/api/v1/admin/users` | Ad, kimlik, aktiflik, rol, limit ve ofset filtreli liste |
| GET `/api/v1/admin/users/{user_id}` | Tek sınırlı hesap projeksiyonu |
| GET `/api/v1/admin/roles` | Uygulama rol kataloğu |
| POST `/api/v1/admin/users/{user_id}/roles` | `role` ve `assigned` ile rol ekle veya kaldır |
| PATCH `/api/v1/admin/users/{user_id}/status` | `expected_active` ve `is_active` ile durum değiştir |
| GET `/api/v1/admin/audit-events` | Mevcut metadata projeksiyonu, yeni olay ve varlık filtreleri |
| POST `/api/v1/me/password` | E-posta, mevcut parola ve yeni parola ile öz değişiklik |

Yazım sonuçları onaydan sonra sunucudan yeniden okunur. Çakışan, zaman aşımına uğrayan veya yanıtı kaybolan bir yazım otomatik tekrar edilmez. Yetki kaybında istemci oturum kimliğini yeniden okur. HTTP başarı yanıtları ve güvenli hata yanıtları `no-store` kullanır. [OpenAPI](evidence/RH-023/openapi.json)

## Kilitler, audit ve geri alma

Rol ve hesap komutları READ COMMITTED altında önce ortak işlem yerel advisory kilidini, sonra hedef kullanıcı satırının kilidini alır. Aktörün etkinliği ve admin rolü ortak kilitten sonra tekrar okunur. Kendi admin rolünü kaldırma ve kendi hesabını pasifleştirme reddedilir. Etkin yönetici sayısı ortak kilit altında korunur. Aktif liderlik, danışmanlık, fırsat ve değerlendirme ilişkileri için muhafazakâr ret uygulanır. İlişkiler otomatik değiştirilmez.

Parola değişikliği mevcut kısıtlı credential lookup ve Argon2id doğrulamasını kullanır. Yeni parola en az 12 karakter ve en çok 1024 UTF-8 bayt olmalıdır. SQL yordamı etkin aktör için eski hash ile koşullu güncelleme yapar. Çakışan yazım reddedilir. Parola ve hash audit, yanıt ve kanıt kayıtlarının dışındadır. Token politikası stateless kalır. Pasifken mevcut token reddedilir. Yeniden etkinleşmede süresi dolmamış token yeniden kullanılabilir. Parola değişikliği eski parolayla yeni girişi engeller. Önceden verilmiş token süresi, rol ve hesap durumu kurallarına tabidir.

Rol ve hesap komutları yeni iş durumu ile tek audit satırını aynı işlemde yazar. Yönetim audit payload'ı rol kodu veya önceki ve sonraki boolean durumuyla sınırlıdır. Öz parola olayı boş JSON nesnesi taşır. Mevcut audit satırları append-only sözleşmesine tabidir. Veritabanı bootstrap yöneticisi ayrı güven sınırıdır. Alembic 0032 geri alma işlemi, yeni yönetim audit geçmişi varsa veri kaybını önlemek için reddedilir. [Migration envanteri](../database/migrations/versions/0032_secure_administration.py)

| PostgreSQL sonucu | HTTP davranışı |
| --- | --- |
| 42501 | 403 |
| P0002 | 404 |
| P2001, 23505, 40001, 40P01 | 409 |
| 23514 veya HTTP girdi doğrulaması | 422 |
| 55P03, 57014 ve bağlantı hatası | 503 |

Öz parola kurtarma, yönetici sıfırlaması ve token iptal defteri ürün kapsamı dışındadır. İstemci, kısıtlı çalışma zamanı kimliğine API üzerinden erişir. Şema ve audit üzerinde yetkili PostgreSQL işletmecisi ayrı güven sınırındadır.

Bağımsız Windows PowerShell 5.1 kabulünde `sp_admin_set_role`, `sp_admin_set_account_status`, `sp_change_own_password` ve `fn_admin_accounts` nesneleri, dar LOGIN ACL sınırları, 16 yönetim backend testi ve 5 RH-023 Chromium senaryosu PostgreSQL 18.6 ve Alembic `0032_secure_administration` üzerinde doğrulandı. [Windows kanıtı](evidence/RH-023/windows/README.md)
