# RH-012 · Uygulama ilerlemesi

Taban `7d8eabfd37e310dc095a73105f7f56374f22165e`, birleştirilmiş PR #21 ve `e98f2e36e4bd373671efbbbec1df907299ff8170` içerir. Dal `api/rh-012-authentication`. Başlangıç PostgreSQL 18.6 ve Alembic `0021_performance_indexes`. Bulut regresyon tabanı 226 test.

| Kontrol noktası | Durum |
|---|---|
| A | Taban ve güvenlik sözleşmesi incelendi. Ayrı kimlik doğrulama ve iş bağlantısı, erişim belirteci ve işlem sahipliği kararı kaydedildi. |
| B | 3 odaklı test, Argon2id, rol ve credential migration |
| C | İki gerçek LOGIN ile giriş, JWT ve öz kimlik |
| D | HTTP kapsamı, PID, savepoint, rollback, CALL ve audit |
| E | Katalog, yetki sınırı, doğrulanmış demo CLI düzeltmesi |
| F | 226 önceki ve 15 yeni test, gerçek Compose HTTP, belge ve Git teslimi. İlk teslimde Windows açıktı. |
| Kapanış | 12 özgün Windows dosyası, katalog ve HTTP/havuz karşılaştırması, CORS test izolasyonu. RH-012 VERIFIED. |

A commit’i `git log --grep='checkpoint A'` ile bulunur. Sonraki adım parola hizmeti, ayrı kimlik bilgisi okuyucusu ve gerçek PostgreSQL testidir. [Karar ve tehdit modeli](../../AUTHENTICATION.md)

## B · Parola ve kimlik bilgisi erişimi

PostgreSQL 18.6 üzerinde geçici DB, `0022_authentication_access`, 1 işlev, 1 FORCE RLS politikası ve iki dar küme rolü. Argon2id, e-posta eşleşmesi ve rol kapsamı 3 odaklı testte geçti (3,87 sn). Test, bu aşamada izin denetimi için `SET LOCAL ROLE` kullandı. Gerçek LOGIN ve HTTP aşamaları sonraki kontrol noktalarında. Paket kilidi uv ile üretildi. B commit’i `git log --grep='checkpoint B'` ile bulunur.

## C · Gerçek giriş ve JWT

8 odaklı test geçti (11,91 sn). Kısıtlı `rh_credential_reader` ile giriş 200, `rh_app` ile `me` 200. Beş eşdeğer 401, canlı rol ekleme/kaldırma, pasif hesap reddi, token türü ve zaman/subject denetimleri, CORS, gövde sınırı ve hız kısıtlaması sınandı. Geçici kümede gerçek LOGIN kimlikleri kullanıldı. C commit’i `git log --grep='checkpoint C'`. Havuz PID/rollback, iş prosedürü ve geniş yetki sınırları sırada.

## D · İşlem yerel aktör ve gerçek HTTP kapsamı

Tek bağlantılı havuzda iki sentetik aktör aynı fiziksel PID ile ayrı kapsamda yürüdü. Başarısız CALL HTTP 409 ile geri alındı ve audit satırı kalmadı. Başarılı CALL ile durum ve tek audit satırı birlikte commit oldu. Savepoint `22012` sonrası aktör işlem içinde doğru kaldı ve havuzda temizlendi. Rol/kimlik üstbilgileri işlem aktörünü değiştirmedi. Üyelik, danışman ataması, finans, maske ve yönetici audit kapsamları sınandı. D commit’i `git log --grep='checkpoint D'`. Son ölçülen PID ve durumlar teslim kanıtına aktarılacak.

## E · Güvenlik ve migration incelemesi

15 odaklı PostgreSQL/HTTP testi (40,56 sn). Ayrı LOGIN rollerinin 42501 sınırları, geçici tablonun kimlik kaynağını gölgeleyememesi, eski politikanın korunması, 33 indeks ve 71 politika doğrulandı. Dolu DB’de `0021 → 0022 → 0021 → 0022` geçişi veri parmak izini ve audit durumunu korudu. Eski PID’de kalıcı GUC işaretlenen test isteği 503 ile reddedildi ve yeni PID açıldı. Bağımsız Compose kontrolünde boş migrasyonlu DB’de öğrenci rolü bulunmadığı için demo CLI başarısız oldu. CLI artık yalnız sabit öğrenci rolünü gerektiğinde ekliyor, test boş DB’de sonucu yeniden doğruladı. Konsol gizli girdi sağlayamazsa CLI reddeder. E commit’i `git log --grep='checkpoint E'`. F için ağ üzerinden Compose HTTP ve CI teslimi sürüyor.

## F · Doğrulama ve teslim

226 önceki otomatik test, 15 yeni test. Optimize Python odaklı 2 denetim başarılı. TypeScript ve Vite başarılı. Ayrı Compose projesinde `0022` head, drift temiz, üç servis sağlıklı, giriş 200, öz kimlik 200 ve geçersiz bearer 401. CI adımı odaklı kısıtlı LOGIN testlerini çalıştırır. F commit’i `git log --grep='checkpoint F'` ile bulunur. [Bulut kanıtı](../RH-012.md) · [Windows komutları](../RH-012-windows.md)

Önceki SHA’lar sırasıyla A `9c659a3d11614c33069542621f141410ecdd4b43`, B `4bf614d64bfaffdc4c11910329ef4eb5a3fcf07a`, C `edaebbbac98c9d7f6ce188537d4308d046c36e01`, D `eeb8ce949d66508a0fb7677c17ce17470ca02058` ve E `b6cd18ee05fc0586ee5a6766c950f813d86fc722`.

## Windows kapanışı

PR #22 uygulama commit’i `778a80c3b1824f383d8ac16cd5ca1f975779d673`, birleşen main `705d335cd07b01929207b594cec9db72d0b6986b`. Son özgün Windows koşusu 15 testte başarılı. İlk 400 preflight ve sonraki PowerShell JSON ayrıştırma hatası sorun giderme görüşmesinden kayda geçti. Geçerli 15127 ayarıyla 400 bulutta yeniden üretildi. Sabit test origin’leriyle varsayılan ortam ve 15127 varyantı geçti. Tam odaklı paket 16 test, 23,31 saniye. PIDs dışındaki havuz kayıtları, HTTP, güvenlik ve katalog gözlemleri eşleşti. AC-09 TESTED, RH-013/RH-025 kapıları açık. [Arşiv ve karşılaştırma](windows/README.md) · [Odaklı regresyon](cors-closure-results.txt)
