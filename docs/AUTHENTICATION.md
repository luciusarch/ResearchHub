# RH-012 · Kimlik doğrulama ve işlem kapsamı

## Güven sınırı ve tasarım

Kısıtlı `rh_app` iş bağlantısı kullanıcı doğrulamadan önce kimlik bilgisi okuyamaz. İkinci havuz `rh_credential_reader` giriş rolünü kullanır ve tek e-posta eşleşmesi işlevini çalıştırır. NOLOGIN `rh_credential_owner` yalnız `users` tablosundaki kimlik, e-posta, aktiflik ve parola özeti sütunlarını FORCE RLS içinde okur. Giriş rolüne kaynak tablolar verilmez. Yeni politika yalnız işlev sahibine uygulanır. PostgreSQL yönetimi ve migration ayrı bootstrap bağlantısı kullanır.

Girişte katı boyut sınırı, istemci kaynağına göre geçici hız kısıtlaması ve Argon2id için eşzamanlı işlem sınırı uygulanır. Var olmayan veya doğrulanamayan hesaplarda sabit Argon2id doğrulama yolu ve genel 401 kullanılır. Özel sorgu tek parametreyle `lower(btrim(email))` eşleşmesi yapar. Anahtar, parola ve hash kayıtları API ve günlüklere çıkarılmaz. Kalıcı hesap kilidi uygulanmaz.

İmzalı kısa ömürlü JWT HS256, sabit issuer ve audience, zorunlu zaman alanları, belirteç amacı ve kanonik pozitif bigint metin subject taşır. İmzalama anahtarı depo dışından sağlanır. Roller ve iletişim bilgileri belirtece alınmaz. Korumalı işlem imzayı bağımsız denetler. Aynı bağlantı ve açık işlemde parametreyle `set_config(..., true)` çağırır, güncel aktif kullanıcıyı ve rolleri çözer ve iş SQL’ini aynı işlemde yürütür. İşlem sahibinin commit veya rollback işlemi sonrasında bağlantı havuza döner. GUC tek başına kimlik doğrulamaz. Keyfi SQL çalıştırabilen güvenilen bağlantı aktörü değiştirebilir.

Bu aşama erişim belirteci kullanır. Tarayıcıda bellek içi saklama depolama kalıcılığını azaltır. XSS, açık sayfadaki token ve istekleri etkileyebilir. Bearer başlığını tarayıcı kendiliğinden eklemediği için çerez tabanlı CSRF kapsamı açılmaz. Üretimde HTTPS, izin listeli origin ve dış katmanda dağıtık giriş hız kısıtlaması gerekir. İstemcinin logout işlemi token'ı siler. Geçerli token süre dolana kadar kullanılabilir ve her korumalı istekte aktif hesap yeniden doğrulanır. [Mevcut güvenlik sözleşmesi](SECURITY.md) · [Yetki sözleşmesi](AUTHORIZATION.md)
