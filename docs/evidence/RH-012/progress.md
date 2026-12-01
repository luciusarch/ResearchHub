# RH-012 · Uygulama ilerlemesi

Taban `7d8eabfd37e310dc095a73105f7f56374f22165e`, birleştirilmiş PR #21 ve `e98f2e36e4bd373671efbbbec1df907299ff8170` içerir. Dal `api/rh-012-authentication`. Başlangıç PostgreSQL 18.6 ve Alembic `0021_performance_indexes`. Bulut regresyon tabanı 226 test.

| Kontrol noktası | Durum |
|---|---|
| A | Taban ve güvenlik sözleşmesi incelendi. Ayrı kimlik doğrulama ve iş bağlantısı, erişim belirteci ve işlem sahipliği kararı kaydedildi. |
| B–F | Uygulama, saldırıya dayanıklılık testleri, migrasyon, regresyon ve teslim bekliyor. |

A commit’i `git log --grep='checkpoint A'` ile bulunur. Sonraki adım parola hizmeti, ayrı kimlik bilgisi okuyucusu ve gerçek PostgreSQL testidir. [Karar ve tehdit modeli](../../AUTHENTICATION.md)

## B · Parola ve kimlik bilgisi erişimi

PostgreSQL 18.6 üzerinde geçici DB, `0022_authentication_access`, 1 işlev, 1 FORCE RLS politikası ve iki dar küme rolü. Argon2id, e-posta eşleşmesi ve rol kapsamı 3 odaklı testte geçti (3,87 sn). Test, bu aşamada izin denetimi için `SET LOCAL ROLE` kullandı. Gerçek LOGIN ve HTTP aşamaları sonraki kontrol noktalarında. Paket kilidi uv ile üretildi. B commit’i `git log --grep='checkpoint B'` ile bulunur.
