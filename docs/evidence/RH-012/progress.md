# RH-012 · Uygulama ilerlemesi

Taban `7d8eabfd37e310dc095a73105f7f56374f22165e`, birleştirilmiş PR #21 ve `e98f2e36e4bd373671efbbbec1df907299ff8170` içerir. Dal `api/rh-012-authentication`. Başlangıç PostgreSQL 18.6 ve Alembic `0021_performance_indexes`. Bulut regresyon tabanı 226 test.

| Kontrol noktası | Durum |
|---|---|
| A | Taban ve güvenlik sözleşmesi incelendi. Ayrı kimlik doğrulama ve iş bağlantısı, erişim belirteci ve işlem sahipliği kararı kaydedildi. |
| B–F | Uygulama, saldırıya dayanıklılık testleri, migrasyon, regresyon ve teslim bekliyor. |

A commit’i `git log --grep='checkpoint A'` ile bulunur. Sonraki adım parola hizmeti, ayrı kimlik bilgisi okuyucusu ve gerçek PostgreSQL testidir. [Karar ve tehdit modeli](../../AUTHENTICATION.md)

## B · Parola ve kimlik bilgisi erişimi

PostgreSQL 18.6 üzerinde geçici DB, `0022_authentication_access`, 1 işlev, 1 FORCE RLS politikası ve iki dar küme rolü. Argon2id, e-posta eşleşmesi ve rol kapsamı 3 odaklı testte geçti (3,87 sn). Test, bu aşamada izin denetimi için `SET LOCAL ROLE` kullandı. Gerçek LOGIN ve HTTP aşamaları sonraki kontrol noktalarında. Paket kilidi uv ile üretildi. B commit’i `git log --grep='checkpoint B'` ile bulunur.

## C · Gerçek giriş ve JWT

8 odaklı test geçti (11,91 sn). Kısıtlı `rh_credential_reader` ile giriş 200, `rh_app` ile `me` 200. Beş eşdeğer 401, canlı rol ekleme/kaldırma, pasif hesap reddi, token türü ve zaman/subject denetimleri, CORS, gövde sınırı ve hız kısıtlaması sınandı. Geçici kümede gerçek LOGIN kimlikleri kullanıldı. C commit’i `git log --grep='checkpoint C'`. Havuz PID/rollback, iş prosedürü ve geniş yetki sınırları sırada.

## D · İşlem yerel aktör ve gerçek HTTP kapsamı

Tek bağlantılı havuzda iki sentetik aktör aynı fiziksel PID ile ayrı kapsamda yürüdü. Başarısız CALL HTTP 409 ile geri alındı ve audit satırı kalmadı. Başarılı CALL ile durum ve tek audit satırı birlikte commit oldu. Savepoint `22012` sonrası aktör işlem içinde doğru kaldı ve havuzda temizlendi. Rol/kimlik üstbilgileri işlem aktörünü değiştirmedi. Üyelik, danışman ataması, finans, maske ve yönetici audit kapsamları sınandı. D commit’i `git log --grep='checkpoint D'`. Son ölçülen PID ve durumlar teslim kanıtına aktarılacak.

## E · Güvenlik ve migration incelemesi

15 odaklı PostgreSQL/HTTP testi (40,56 sn). Ayrı LOGIN rollerinin 42501 sınırları, geçici tablonun kimlik kaynağını gölgeleyememesi, eski politikanın korunması, 33 indeks ve 71 politika doğrulandı. Dolu DB’de `0021 → 0022 → 0021 → 0022` geçişi veri parmak izini ve audit durumunu korudu. Eski PID’de kalıcı GUC işaretlenen test isteği 503 ile reddedildi ve yeni PID açıldı. Bağımsız Compose kontrolünde boş migrasyonlu DB’de öğrenci rolü bulunmadığı için demo CLI başarısız oldu. CLI artık yalnız sabit öğrenci rolünü gerektiğinde ekliyor, test boş DB’de sonucu yeniden doğruladı. Konsol gizli girdi sağlayamazsa CLI reddeder. E commit’i `git log --grep='checkpoint E'`. F için ağ üzerinden Compose HTTP ve CI teslimi sürüyor.
