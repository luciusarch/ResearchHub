# RH-012 · Özgün Windows kimlik doğrulama kanıtı

Arşiv `ResearchHub-RH-012-Windows-Evidence-fc6f418c9028.zip`, 3.304 bayt. SHA-256 `5aee32ae2fab3c86007a8b53c9d1ea55fa1d00bc156152fd8dfc883d9adf67a6`. CRC denetimi geçti. ZIP içindeki 12 özgün dosya uygulama commit’i `778a80c3b1824f383d8ac16cd5ca1f975779d673` üzerinde kaydedildi. Birleştirme commit’i `705d335cd07b01929207b594cec9db72d0b6986b`. [Uygulama PR #22](https://github.com/luciusarch/ResearchHub/pull/22)

Çıkarımda normalleştirilmiş yollar denetlendi. Mutlak, üst dizine çıkan, yinelenen ve normal dosya dışı girdiler reddedilir. Dosya uzunlukları ve SHA-256 değerleri bağımsız hesaplandı. UTF-8 ve CRLF baytları ZIP girdileri, çıkarılan dosyalar, hazırlık alanı ve commit karşılaştırmalarında birebir eşleşti. Git öznitelikleri yalnız bu kanıt dizinine uygulanır.

| Özgün dosya | Bayt | SHA-256 |
|---|---:|---|
| [alembic-check.txt](alembic-check.txt) | 37 | `adfdf8c417ef31380a4dd8a695b7d2707cdf16a67225a06157898f271b6421e1` |
| [catalog.txt](catalog.txt) | 1497 | `8001f164dd694735b26734e7f67289ee634e543322ff3d349d76ada12b276c23` |
| [commit.txt](commit.txt) | 42 | `0410b9bff43f13c178e7b104d0dba48c00042b14f1dd9c0404a5e14f20230fee` |
| [http-results.txt](http-results.txt) | 454 | `01491d9df46c2ef7e856e59b349a3a143d2376fb04e523f99440139f7ea283f4` |
| [pool-results.txt](pool-results.txt) | 289 | `2e8cc6938fe0e3a071c607cf71e66fe1777fe40996cc9d94cf6823d17c2ec9f5` |
| [revision-after.txt](revision-after.txt) | 35 | `e02f7f46261c789690fa7488c7a83cab07f85ed807f940122e784240d14629c9` |
| [revision-before.txt](revision-before.txt) | 26 | `944ec44df25515c8f00a3c15611a684f4d59d5feb0f67c86912fa91ceb7a9a4e` |
| [roles.txt](roles.txt) | 83 | `ea631f76a8b3386702e1a07de9ee577dff3eced55790eee5cec23e4bc7e99833` |
| [runtime.json](runtime.json) | 233 | `be32bd442abcccdc12cbf91dab73f5593191685946df316354bc9e71c0e59887` |
| [security-results.txt](security-results.txt) | 314 | `dcb53900e890b77e4d662e122a611365f6a17c980fa434ff33b7a0ecd931b968` |
| [services.txt](services.txt) | 949 | `7d55ec052b377cd361545f1b2c5a798081450f1e7d5dfe309faacf177dacd32e` |
| [test-summary.txt](test-summary.txt) | 32 | `55388507ae462cf85857ff494786c727543973002733dfa2300977d1986e8e3c` |

## Windows denemeleri ve kalıcı test düzeltmesi

| Deneme | Gözlem | Kanıt |
|---|---|---|
| İlk Windows koşusu | `1 failed, 14 passed, 1 warning in 15.27s`. `test_body_limit_and_explicit_cors` izinli kabul ettiği `http://localhost:5173` için 400 döndü. Compose, `FRONTEND_PORT=15127` üzerinden izinli origin listesini oluşturdu. Test fixture’ı bu dağıtım ayarını miras almıştı. | Windows sorun giderme görüşmesi |
| PowerShell Docker argümanı | `2 failed, 2 passed, 1 warning, 11 errors in 1.88s`. Pydantic `allowed_origins` alanını ortam kaynağından ayrıştıramadı. PowerShell’in yerel komut argümanına aktardığı JSON’un tırnakları olası neden. | Windows sorun giderme görüşmesi |
| Süreç içi JSON | Python test sürecinde `json.dumps` ile üretilen geçerli `ALLOWED_ORIGINS` kullanıldı. `15 passed, 1 warning in 13.74s`. Çalışan servis kendi 15127 origin yapılandırmasını kullanmaya devam etti. | [Özgün test özeti](test-summary.txt) |

İlk iki denemenin kaynağı sorun giderme görüşmesindeki çıktılardır. ZIP son başarılı koşuyu içerir. Starlette TestClient’ın HTTPX kullanımdan kaldırma uyarısı bir bakım kaydıdır. Demo hesabı CLI’ı 12 karakterden kısa bir parolayı reddetti. Sonraki hazırlık ve gerçek HTTP girişi başarılı oldu. Bu manuel girdi doğrulaması test sayısına eklenmedi.

Kapanışta önce eski test geçerli 15127 origin JSON’u altında yeniden çalıştırıldı ve 400 yanıtı yeniden üretildi. Fixture artık test için 5173 origin listesini açıkça ayarlıyor. Mevcut CORS ve 413 testi varsayılan ortam ve geçerli 15127 ortamı için parametreleştirildi. Böylece 5173 preflight 200, 15127 ve ilgisiz origin 400, büyük gövde 413 olarak sınanır. Test dışı CORS yapılandırması önceki sözleşmeyi kullanır. Varsayılan ortamda hedeflenen test 1,39 saniyede, 15127 ortamında tam odaklı paket 23,31 saniyede geçti. Güncel envanter 16 odaklı test. [Kapanış test kaydı](../cors-closure-results.txt) · [Güncel PowerShell adımları](../../RH-012-windows.md)

## HTTP, işlem ve katalog karşılaştırması

Beş `RH012_HTTP` ve iki `RH012_SECURITY` satırı bulutla birebir eşleşti. `fan_out` ilerleme %25,00, onaylanan 57,75 TRY, bekleyen 80,00 TRY, kalan 42,25 TRY ve yayımlanmış puan 85,00. Kapsam dışı proje/kapalı üyelik ve danışman ataması 404, ek aktör alanı 422. Giriş ve öz kimlik 200, pasif hesap ve 36 geçersiz bearer 401, hız kısıtı 429. İş kapsamı ve prosedür senaryoları yalnız test uygulamasına eklenen rotalarda sınandı. [Windows HTTP testi](http-results.txt) · [Bulut HTTP testi](../http-results.txt) · [Güvenlik kaydı](security-results.txt)

Windows’ta sentetik aktörler 2 ve 25 aynı fiziksel `rh_app` bağlantısını PID 1402’de kullandı. 409 rollback sonrası audit sıfır, 200 commit sonrası audit bir satır. Savepoint `22012` sonrasında işlem kapsamı korundu. İşlem bitince aktör temizdi. Kirli PID 1418, 503 ile reddedildi ve temiz PID 1420 açıldı. Bulutta karşılıkları 4211, 4228 ve 4230. PID dışındaki iki kaydın tüm alanları eşleşti. [Windows havuz kaydı](pool-results.txt) · [Bulut havuz kaydı](../pool-results.txt)

Kataloglar satır sonları karşılaştırma için normalleştirildiğinde eşleşti. PostgreSQL 18.6, dokuz yönetilen rol, sıfır üyelik. Yalnız `rh_app` ve `rh_credential_reader` LOGIN. Dokuz rolde süper kullanıcı, BYPASSRLS, INHERIT, CREATEDB, CREATEROLE ve REPLICATION kapalı. `rh_login.lookup_credential(text)`, NOLOGIN `rh_credential_owner` sahipli SECURITY DEFINER. Arama yolu `pg_catalog, pg_temp`, `row_security=on`. EXECUTE ACL’i sahip ve okuyucuya ait. PUBLIC EXECUTE kapalı. Sahip `email`, `id`, `is_active`, `password_hash` için devredilemez SELECT ve aktif hesap politikasına sahip. 20 FORCE RLS tablosu, 71 politika, 33 indeks, beş iş prosedürü, dokuz görünüm ve beş kanonik işlev gözlendi. [Windows kataloğu](catalog.txt) · [Bulut kataloğu](../catalog.txt)

Windows revizyon kaydı `0021_performance_indexes → 0022_authentication_access (head)`. Rol hazırlama advisory işlem kilidiyle tamamlandı. Alembic drift temiz. Ayrı geçici DB testi `0021 → 0022 → 0021 → 0022` boyunca veri parmak izini korudu. [Önce](revision-before.txt) · [Sonra](revision-after.txt) · [Alembic](alembic-check.txt) · [Rol hazırlama](roles.txt)

Gerçek Windows Compose projesi `researchhub-rh012-fc6f418c9028`. Backend 18012 ve frontend 15127 yalnız loopback üzerinde yayımlandı. PostgreSQL’in 5432 portu konteyner içindeydi. Üç servis sağlıklı. Çalışan FastAPI servisi giriş ve öz kimlik için 200, geçersiz ve süresi dolmuş bearer için 401 döndürdü. Kimlik taklidi üstbilgileri yetkiyi değiştirmedi. Kısıtlı DB rollerinin kanıtı katalog ve entegrasyon çıktısındadır. Kesinti/toparlanma ve güvenli log gözlemleri bulut deneyine aittir. [Windows çalışma zamanı](runtime.json) · [Windows servisleri](services.txt) · [Bulut kaydı](../http-results.txt)

Arşiv ve hazırlanan değişiklikler kullanıcı parolası, JWT, imza anahtarı, Argon2 hash değeri, bağlantı dizesi ve kişisel temas verisi açısından içerik taramasından geçti. `password_hash` katalogda sütun adıdır. İçerik taraması gözlenen dosyalarla sınırlıdır. AC-09’un RH-013 ürün rotaları ve RH-025 uçtan uca akışları açık. [Uygulama PR CI](https://github.com/luciusarch/ResearchHub/actions/runs/46755441657) · [Birleştirme CI](https://github.com/luciusarch/ResearchHub/actions/runs/46756364451)
