# RH-012 · Kimlik doğrulama ve işlem kapsamı

## Güven sınırı ve tasarım

Kısıtlı `rh_app` iş bağlantısı kullanıcı doğrulamadan önce kimlik bilgisi okuyamaz. İkinci havuz `rh_credential_reader` giriş rolünü kullanır ve tek e-posta eşleşmesi işlevini çalıştırır. NOLOGIN `rh_credential_owner` yalnız `users` tablosundaki kimlik, e-posta, aktiflik ve parola özeti sütunlarını FORCE RLS içinde okur. Giriş rolüne kaynak tablolar verilmez. Yeni politika yalnız işlev sahibine uygulanır. PostgreSQL yönetimi ve migration ayrı bootstrap bağlantısı kullanır.

Girişte katı boyut sınırı, istemci kaynağına göre geçici hız kısıtlaması ve Argon2id için eşzamanlı işlem sınırı uygulanır. Var olmayan veya doğrulanamayan hesaplarda sabit Argon2id doğrulama yolu ve genel 401 kullanılır. Özel sorgu tek parametreyle `lower(btrim(email))` eşleşmesi yapar. Anahtar, parola ve hash kayıtları API ve günlüklere çıkarılmaz. Kalıcı hesap kilidi uygulanmaz.

İmzalı kısa ömürlü JWT HS256, sabit issuer ve audience, zorunlu zaman alanları, belirteç amacı ve kanonik pozitif bigint metin subject taşır. İmzalama anahtarı depo dışından sağlanır. Roller ve iletişim bilgileri belirtece alınmaz. Korumalı işlem imzayı bağımsız denetler. Aynı bağlantı ve açık işlemde parametreyle `set_config(..., true)` çağırır, güncel aktif kullanıcıyı ve rolleri çözer ve iş SQL’ini aynı işlemde yürütür. İşlem sahibinin commit veya rollback işlemi sonrasında bağlantı havuza döner. GUC tek başına kimlik doğrulamaz. Keyfi SQL çalıştırabilen güvenilen bağlantı aktörü değiştirebilir.

Bu aşama erişim belirteci kullanır. Tarayıcıda bellek içi saklama depolama kalıcılığını azaltır. XSS, açık sayfadaki token ve istekleri etkileyebilir. Bearer başlığını tarayıcı kendiliğinden eklemediği için çerez tabanlı CSRF kapsamı açılmaz. Üretimde HTTPS, izin listeli origin ve dış katmanda dağıtık giriş hız kısıtlaması gerekir. İstemcinin logout işlemi token'ı siler. Geçerli token süre dolana kadar kullanılabilir ve her korumalı istekte aktif hesap yeniden doğrulanır. [Mevcut güvenlik sözleşmesi](SECURITY.md) · [Yetki sözleşmesi](AUTHORIZATION.md)

## HTTP ve parola sözleşmesi

| Uç | Girdi | Sonuç |
|---|---|---|
| `POST /api/v1/auth/login` | JSON `email` ve `password`, ek alanlar reddedilir | 200, `access_token`, `token_type=bearer`, `expires_in` |
| `GET /api/v1/auth/me` | Tek `Authorization: Bearer …` başlığı | 200, güncel `id`, `display_name`, `is_active` ve sıralı rol kodları |

E-posta en çok 320 UTF-8 bayt ve denetim karakteri içeremez. Normalizasyon PostgreSQL’in `lower(btrim(...))` sözleşmesidir. Parola 1–1.024 UTF-8 bayt kabul eder ve kenar boşlukları korunur. Argon2id sürüm 19, 64 MiB, 3 geçiş, paralellik 1, 16 bayt salt ve 32 bayt hash. Önceki 19–64 MiB ve 2–3 geçişli uyumlu profiller sınır içinde doğrulanabilir. Başarılı doğrulamadan sonra yeniden hash gereksinimi hesaplanabilir. Parola yenileme yaşam döngüsü RH-023 kapsamındadır. Mevcut RH-005 parola belirteçleri giriş sağlamaz. Olmayan/uygunsuz hesap ve yanlış parola aynı 401 sözleşmesini kullanır. Tam HTTP yolu için sabit süre garantisi verilmez.

`argon2-cffi==25.1.0` ve `PyJWT==2.15.1` kullanılır. Hash’li kilit dosyasında Argon2 bağları 26.2.0, CFFI 2.1.1 ve pycparser 3.12. Diğer bağımlılık sürümleri korunur.

`iss=researchhub`, `aud=researchhub-api`, `typ=at+jwt`, `token_use=access`, zorunlu `sub`, `iat`, `nbf`, `exp`. Zamanlar tamsayı saniye. İzin verilen ömür 60–1.800 saniye, varsayılan 900. Saat toleransı 0–15 saniye, varsayılan 5. `sub` başında sıfır olmayan ASCII onluk pozitif PostgreSQL bigint. HMAC anahtarı dışarıdan üretilmiş 32 rastgele baytın dolgusu çıkarılmış base64url biçiminde. Anahtar doğrulaması hatalı kodlamayı ve belirgin tekrarlı örnekleri reddeder. Anahtar entropisi, üretim yöntemi ve güvenli saklama süreçlerinin sorumluluğundadır. Endpointler hassas yanıtlarda `Cache-Control: no-store`, 401 sonucunda `WWW-Authenticate: Bearer` kullanır.

Giriş gövdesi 8 KiB ile sınırlanır. Her çalışan süreçte doğrudan ağ kaynağı başına 60 saniyede 10 deneme, en fazla 1.024 kayıtlı kaynak ve aynı anda iki parola doğrulaması. Kullanılan Argon2id bellek bütçesi süreç başına en fazla yaklaşık 128 MiB. Uvicorn istemciden gelen vekil başlıklarını ve URL erişim günlüğünü kapatır. Dağıtık üretimde hız kısıtlaması ve gövde/zaman sınırları güvenilen ters vekilde de uygulanmalıdır. Aynı ağ adresindeki istemciler sürecin kaynak limitini paylaşabilir. Operasyon kayıtları sabit kabul/ret olaylarıdır. Beş olaylı işletme denetimi kendi veritabanı sözleşmesinde kalır.

## PostgreSQL ve işlem sahipliği

`0022_authentication_access` şemaya `rh_login.lookup_credential(text)`, bir sütun izin kümesi ve `rh_credential_active` SELECT politikası ekler. İşlev yalnız aktif eşleşmenin `user_id` ve `password_hash` sütunlarını döndürür. `SECURITY DEFINER`, `pg_catalog, pg_temp` arama yolu, açık `row_security=on` ve nitelikli `public.users` kullanır. İşlev sahibi kısıtlı NOLOGIN, okuyucu ayrı LOGIN. PUBLIC ve `rh_app` işlevi çalıştıramaz. Ele geçirilen okuyucu kimliği, tahmin edilen e-postalar üzerinden tek tek sorguya ulaşabileceğinden erişim ve rotasyon hizmete özel tutulur. Sahip rolü veritabanı yöneticisinin yetki alanındadır.

Başlangıçta iki bağlantının gerçek oturum ve etkin rolü, küme ayrıcalıkları, üyelik, ham sütun/DDL yetkileri, sahiplik ve işlev güvenlik ayarları kontrol edilir. Korumalı iş birimi doğrulanmış aktörü aynı fiziksel bağlantıda `set_config('researchhub.actor_id', :actor, true)` ile bağlar. İlk kimlik sorgusu ve sonraki SQL aynı açık işlemde. PostgreSQL READ COMMITTED görünürlüğü ve mevcut RLS kuralları geçerlidir. Havuz dönüşünde rollback yapılandırılmıştır. İstek istisnası işlemi geri alır. Kirli aktör bağlamı saptanırsa fiziksel bağlantı geçersizleştirilir. Uçlar işlem sahibine commit yetkisini devretmez. Testlerdeki proje, rapor ve CALL uçları yalnız test uygulamasına eklenir.

| PostgreSQL durumu | HTTP |
|---|---|
| `42501` | 403, güvenli iş kapsamı reddi |
| `P0002` | 404, kaynak görünmüyor veya yok |
| `23505`, `P2001` | 409, kayıt veya durum çakışması |
| `22023` | 400, geçersiz komut parametresi |
| `23514` | 422, veri kuralı reddi |
| `40001`, `40P01` | 409, işlem çakışması |
| Bağlantı zaman aşımı veya bağlantı hatası | 503, bağımlılık kullanılamıyor |

İstemciye SQL, kısıt adı, parametre veya istisna zinciri verilmez. Beklenmeyen SQL hatası 500. Yeniden deneme, işlem idempotansı değerlendirildikten sonra baştan kurulmalıdır. Endpoint ve istemciye yönelik gerçek proje/komut iş akışları RH-013’te, uçtan uca kabul RH-025’te ele alınır. [Kabul kanıtı](evidence/RH-012.md) · [Windows komutları](evidence/RH-012-windows.md)

## Windows ve CORS test izolasyonu

Yayımlanan çalışma zamanı origin listesi Compose ortamı tarafından belirlenir. Entegrasyon fixture’ı 5173 origin’lerini açıkça seçer. 15127 dağıtım ayarı altında izinli test origin’i 200, dağıtım origin’i ve ilgisiz origin 400, aşırı gövde 413 olarak sınanır. Özgün Windows çalışması gerçek giriş, geçersiz ve süresi geçmiş bearer reddi, işlem yerel aktör ve ayrı LOGIN sınırlarını doğruladı. [Windows arşivi](evidence/RH-012/windows/README.md)

Auth etkin modda RH-013 ürün uçları aynı iş birimine bağlanır. OpenAPI bearer şeması doğrulama sözleşmesini gösterir. Ürün yanıtları bigint kimliklerini metin olarak serileştirir. Öz kimlik önceki tipini korur. [Ürün uçları](CORE_API.md)

RH-014 tarayıcı oturumu girişten sonra `auth/me` doğrulamasıyla açılır. Bearer uygulama belleğinde tutulur ve sayfa yenilemesi yeniden giriş gerektirir. Çıkış ve güncel oturumun 401 yanıtı özel sorguları iptal edip temizler. Eski neslin yanıtı yeni kimliği etkileyemez. [Tarayıcı oturumu sözleşmesi](FRONTEND_FOUNDATION.md)

RH-023 öz parola değişikliği mevcut parola doğrulamasını, Argon2id’yi ve eski hash ile koşullu güncellemeyi kullanır. Pasif hesap mevcut token ile erişemez. Süresi dolmamış token yeniden etkinleşmede mevcut stateless kurallarla kullanılabilir. [Parola yaşam döngüsü](ADMINISTRATION.md#kilitler-audit-ve-geri-alma)
