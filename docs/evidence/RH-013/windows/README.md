# RH-013 · Özgün Windows ürün API kanıtı

Arşiv `ResearchHub-RH-013-Windows-Evidence-77b067d24467.zip`, 4.260 bayt. SHA-256 `3febde6d48f2513275ebc77a3e037d9d10f9508fcd9dc31103168ffb013fa222`. CRC, 15 düz dosya, beklenen yollar ve yinelenen ad denetimleri geçti. Mutlak, üst dizine çıkan ve normal dosya dışı ZIP girdileri için kontroller uygulandı. İçerik 5.013 bayt, BOM’suz UTF-8 ve CRLF. Her boyut ve SHA-256 özgün ZIP baytlarından bağımsız hesaplandı. ZIP girdisi, çalışma kopyası, Git hazırlık alanı ve commit blob’u karşılaştırmaları birebir eşleşti. Git öznitelikleri bu dizindeki özgün metinlerin satır sonlarını korur.

| Özgün dosya | Bayt | SHA-256 |
|---|---:|---|
| [alembic-check.txt](alembic-check.txt) | 37 | `adfdf8c417ef31380a4dd8a695b7d2707cdf16a67225a06157898f271b6421e1` |
| [authorization-results.txt](authorization-results.txt) | 445 | `ca9f8ad9012c7f1cd75fbabb491ef98630674796bd2a7d471b6686e2d750ff59` |
| [catalog.txt](catalog.txt) | 1497 | `8001f164dd694735b26734e7f67289ee634e543322ff3d349d76ada12b276c23` |
| [command-results.txt](command-results.txt) | 316 | `38a3bc03a29b4569119032be2c56644d47ac5e5197d318fe73ba656d216b67ba` |
| [commit.txt](commit.txt) | 42 | `689648cb55f21f79ba628c92e9e6395719b257735e661dd12e4faa860ea4d14b` |
| [concurrency-results.txt](concurrency-results.txt) | 348 | `b2b591407d1582d716a7c87d4408d68f98c173a2605a0faa8d22a4b8466fba34` |
| [http-results.txt](http-results.txt) | 79 | `3749b05264c72df0dbbc771fead05d21a8982d5da02987fbe75cd6f4d735e8c6` |
| [report-results.txt](report-results.txt) | 248 | `71bf9e27406ee3eef89e766a22acffec3e0ca04184bd0e52e6c0d61088993c3f` |
| [revision.txt](revision.txt) | 35 | `e02f7f46261c789690fa7488c7a83cab07f85ed807f940122e784240d14629c9` |
| [roles.txt](roles.txt) | 83 | `ea631f76a8b3386702e1a07de9ee577dff3eced55790eee5cec23e4bc7e99833` |
| [runtime-results.txt](runtime-results.txt) | 352 | `a04275bc45175734a9ad0e944f368d3fa9e0e57587536f50d8423b8dd04ac287` |
| [security-results.txt](security-results.txt) | 198 | `cf9896cc7ebde570cd4156b0c52ea29abdb9ccd5c2ca4325747665e250343026` |
| [services.txt](services.txt) | 931 | `856b5a9b17412c73c3e6e9a0be191f94feb50b21bc051a0ca14ad2234bc56ddc` |
| [test-summary.txt](test-summary.txt) | 32 | `edd2fef410bdd1353afb1fdfabd5e1eca270fcbe94e04aad72368953229cc286` |
| [transaction-results.txt](transaction-results.txt) | 370 | `e12b39e744b9faa186a59d2071f74fcd86dbd0dec74edbb6635ccea27657579c` |

## Kaynak ve CI

Windows `commit.txt` uygulama başı `9fb9994d470afbafea8bb132dd958df1c561294b` değerini içeriyor. Uygulama PR #24’ün birleşim commit’i ve doğrulanan kapanış tabanı `7d860d3d8c3ca1f4ea877d89666f2b83e22bbf0a`. [Özgün commit kaydı](commit.txt) · [Uygulama PR #24](https://github.com/luciusarch/ResearchHub/pull/24)

| Koşu | Olay ve commit | İş akışı | RH-013 API adımı |
|---|---|---|---|
| [46839519638](https://github.com/luciusarch/ResearchHub/actions/runs/46839519638) | `pull_request`, `9fb9994` | `success` | `success` |
| [46840528673](https://github.com/luciusarch/ResearchHub/actions/runs/46840528673) | `push` / `main`, `7d860d3` | `success` | `success` |

Sonuçlar GitHub Actions iş akışı ve adım metadata’sında doğrulandı. Ayrıntılı log indirme isteği `results-receiver.actions.githubusercontent.com` üzerinden `Forbidden` döndü. Aşağıdaki sürelerin kaynağı Windows özgün dosyası ve mevcut bulut kaydıdır. [Windows test özeti](test-summary.txt) · [Bulut test özeti](../test-summary.txt)

## Odaklı test ve bulut karşılaştırması

Windows odaklı koşusu `20 passed, 1 warning in 19.24s`. Bulutta aynı paket `20 passed, 1 warning in 40.77s`. Önceden kaydedilen tam bulut envanteri 258 backend ve 4 frontend olmak üzere 262 benzersiz testtir. İki `python -O` tekrarı odaklı paketin alt kümesidir. Starlette TestClient uyarısı bakım kaydında duruyor. Windows ZIP’i odaklı koşuyu ve ayrıca gerçek Compose TCP kabulünü gösterir. [Windows testi](test-summary.txt) · [Bulut regresyonu](../test-summary.txt)

| Kayıt işareti | Adet | Bulut karşılaştırması |
|---|---:|---|
| `RH013_HTTP` | 1 | Aynı |
| `RH013_COMMAND` | 4 | Aynı |
| `RH013_REPORT` | 2 | Aynı |
| `RH013_AUTHZ` | 3 | Aynı |
| `RH013_TRANSACTION` | 4 | Aynı |
| `RH013_CONCURRENCY` | 4 | Yalnız `writer_pids` farklı |
| `RH013_SECURITY` | 2 | Aynı |
| `RH013_RUNTIME` | 2 | HTTP satırı aynı, hazırlık satırında seed parmak izi farklı |

20 odaklı kaydın 16’sı yalnız satır sonu karşılaştırmasıyla eşleşti. Dört yarış satırında `writer_pids` alanı karşılaştırma kopyasında çıkarıldığında diğer tüm alanlar eşleşti. İki TCP satırıyla toplam 22 özgün yapılandırılmış gözlem var.

## HTTP, rapor ve yetki

Proje, fırsat ve proje alt koleksiyonları 200, kapsam dışı okuma 404. Dört komut satırı beş mevcut yerel prosedürün API çağrısını kapsıyor. `sp_create_project` 201, `sp_add_project_member` 200 ve iki kalıcı audit olayı. `sp_update_task_status` 200, tamamlama zamanı, eski beklenen duruma 409 ve üç geçerli geçiş için üç audit. `sp_submit_application` 201, mükerrer isteğe 409, kapsam dışına 404 ve bir audit. `sp_approve_expense` 200 ve bir audit. [HTTP kaydı](http-results.txt) · [Komutlar](command-results.txt)

Fan-out örneği %25,00 ilerleme, 57,75 TRY onaylı, 80,00 TRY bekleyen, 42,25 TRY bakiye ve 85,00 yayımlanmış puan verdi. Büyük bekleyen toplam `2000000000079.98`. Sıfır tahsis ve tükenmiş bakiye `0.00`, TRY ve USD ayrı. 20,00 TRY onayıyla toplam 77,75 TRY ve bakiye 22,25 TRY. Parasal doğrulama Decimal ile yapıldı. `rh_app` görev anahtar sayfalaması bu örnekte `Limit → Index Scan` kullandı. Bu plan ölçümü örnek sorguya aittir. [Raporlar](report-results.txt) · [Gider onayı](command-results.txt)

Lider altı görev detayı, üye kendi bir görev detayını ve tam %25,00 ilerleme raporunu gördü. İlgili koordinatör 200, ilişkisiz aktör 404 aldı. Sona eren üyelik ve danışmanlık ile kaldırılan değerlendirici rolü mevcut bearer ile 404 verdi. Sınanan görünmeyen ve bilinmeyen kaynakların yanıtları aynıydı. Kapalı iş akışı, dolu ekip, yetersiz bakiye ve geçersiz geçiş 409. Pasif aday 404. Kendi giderini onaylama ve bağımsız proje gider onayı 403. Öz maskeli profil dört alanla 200, yönetici genel profil taraması boş, auditor audit isteği 403, ilişkisiz bütçe 404. Reddedilen iş akışlarından başarılı audit çıkmadı. [Yetki kaydı](authorization-results.txt)

29 ürün işleminin tamamı bearer gerektiriyor. İlgili test, her uçta eksik bearer’a 401 ve geçersiz, süresi geçmiş veya pasif hesap bearer’ına 401 doğruluyor. Bootstrap modunda sıfır ürün yolu. Fazla yazma alanı 422, gövde sınırı 413, kimlikler kesin ve arama literal bağlanıyor. Reddedilen girdilerde başarılı audit sıfır. OpenAPI 34 işlem ve öz kimlik dahil 30 bearer sözleşmesi içeriyor. Yetki sonuçları sınanan aktör ve ilişki örneklerini kapsar. [Güvenlik kaydı](security-results.txt) · [OpenAPI](../openapi.json) · [Bearer test kaynağı](../../../../backend/tests/core_api/test_authorization.py)

## İşlem ve eşzamanlılık

| Enjekte edilen hata | HTTP | Kalıcı iş yazımı | Kalıcı audit | Temiz bağlam | Fiziksel bağlantı değişimi |
|---|---:|---:|---:|---|---|
| Ertelenmiş veritabanı kuralı | 422 | 0 | 0 | Evet | Hayır |
| Audit doğrulayıcısı | 422 | 0 | 0 | Evet | Hayır |
| Yanıt projeksiyonu | 500 | 0 | 0 | Evet | Hayır |
| Fiziksel bağlantı kopması | 503 | 0 | 0 | Evet | Evet |

Ertelenmiş kural ve hata üreten audit tetikleyicisi geçici test DB’sinde kuruldu. Başarı yanıtı, iş ve audit işlemi tamamlandıktan sonra gönderildi. Hata sonrası yeni sorgu temiz aktör bağlamı gözledi. [İşlem kaydı](transaction-results.txt) · [İşlem sözleşmesi](../../../CORE_API.md)

| Yarış | Windows PID’leri | Bulut PID’leri | HTTP | Başarılı audit |
|---|---|---|---|---:|
| Başvuru | 246, 249 | 3807, 3810 | 201, 409 | 1 |
| Son ekip yeri | 256, 259 | 3828, 3825 | 200, 409 | 1 |
| Beklenen görev durumu | 274, 277 | 3835, 3839 | 200, 409 | 1 |
| Gider bütçesi | 284, 287 | 3854, 3857 | 200, 409 | 1 |

Her çift farklı PID’lerden oluşuyor. Test önce ayrı bağlantıda ilgili fırsat, proje veya bütçe satırına kilit alıyor. İki HTTP isteği sürerken gözlem bağlantısı `pg_stat_activity` ve `pg_blocking_pids` ile iki `rh_app` yazıcısının beklediğini ve en az birinin fixture kilidine bağlı olduğunu doğruluyor. Ardından kilit bırakılıyor. Kalıcı durum ve tek audit yeni bağlantıdan kontrol ediliyor. PID, bağlantıyı tanımlar. Yarışı açıklayan veri gözlenen kilit ve sonuç durumudur. [Windows yarışları](concurrency-results.txt) · [Bulut yarışları](../concurrency-results.txt) · [Test kaynağı](../../../../backend/tests/core_api/test_concurrency.py)

## Katalog, rol hazırlığı ve gerçek TCP

Windows ve bulut katalogları satır sonları normalleştirilince eşleşti. PostgreSQL 18.6, 20 ENABLE ve FORCE RLS tablosu, 71 politika, 33 indeks, beş prosedür, dokuz raporlama ve mahremiyet görünümü, beş kanonik işlev ve ayrı kimlik bilgisi işlevi gözlendi. Dokuz yönetilen rolde üyelik sıfır. Yalnız `rh_app` ve `rh_credential_reader` LOGIN. Yönetilen rollerin SUPERUSER, BYPASSRLS, INHERIT, CREATEDB, CREATEROLE ve REPLICATION bayrakları kapalı. NOLOGIN `rh_credential_owner` sahipli `rh_login.lookup_credential(text)` SECURITY DEFINER, `search_path=pg_catalog, pg_temp` ve `row_security=on`. EXECUTE yalnız sahip ve okuyucuya ait, PUBLIC kapalı. Sahip için `email`, `id`, `is_active` ve `password_hash` SELECT izinleri devredilemez. `rh_credential_active` politikası aktif satırları seçiyor. [Windows kataloğu](catalog.txt) · [Bulut kataloğu](../catalog.txt) · [Katalog sorgusu](../../../../database/inspect_authentication.sql)

Taze izole DB mevcut `0022_authentication_access (head)` revizyonuna yükseltildi. Drift sonucu `No new upgrade operations detected.` Rol hazırlığında `BEGIN`, advisory işlem kilidi, `DO` ve `COMMIT` var. Migration yaşam döngüsü regresyonu bulut envanterinde. [Revizyon](revision.txt) · [Drift](alembic-check.txt) · [Rol hazırlığı](roles.txt)

Gerçek Compose TCP kaydında giriş, fırsat listesi, proje geri okuma, üye ekleme, görev geçişi, gider onayı ve maskeli profil 200. Proje oluşturma ve başvuru 201. İlerleme arttı, bakiye 22,25 TRY, yönetici yedi audit metadata olayı gördü. Kapsam dışı 404, geçersiz bearer 401, API `alive` ve `ready`. İkinci TCP satırı bulutla eşleşti. [Windows TCP](runtime-results.txt) · [Bulut TCP](../runtime-results.txt)

Windows seed parmak izi `eed6db6f5a1b237279ca2b2878fdbf9156e1c661c828e8cfa72ecd2aa312564d`. Bulut parmak izi `21511e3b0acd1267baed16d66a6b384f8de3621bea7d02919afe3c5bba89fe6c`. Hazırlayıcı `SELECT clock_timestamp()` değerinden bir saat çıkarıp `smoke` profiline seed 42 ile veriyor. Zaman alanları mantıksal parmak izine katılıyor. Arşiv yalnız sonuç parmak izini kaydediyor. Kaynak davranışı farklı koşu zamanlarının farklı parmak izleri üretebilmesini açıklıyor. İki ortamda manifest, geçici parola hash’leri eklenmeden önce üretildi ve iki hazırlık kaydı da `augmented_passwords=5` gösteriyor. RH-005 sabit referanslı determinizm ayrı kanıta dayanır. [Hazırlayıcı kaynak](../../../../backend/tests/core_api/runtime_smoke.py) · [Parmak izi kaynağı](../../../../backend/app/seed/loader.py) · [RH-005 kanıtı](../../RH-005.md)

İzole `rh013-77b067d24467` projesinde backend, PostgreSQL ve frontend sağlıklı. Backend yalnız `127.0.0.1:18013 → 8000/tcp`, frontend yalnız `127.0.0.1:15131 → 5173/tcp`. PostgreSQL `5432/tcp` konteyner portu olarak kayıtlı. Frontend proxy `ready`. PostgreSQL imajı `18.6-bookworm@sha256:f1ea2a1a4fb7b68d4836be1fdcb8a6466a89b072158bf9d97663600538c294c5` ve Compose tanımıyla eşleşiyor. [Servisler](services.txt) · [Compose tanımı](../../../../compose.yaml)

## Mahremiyet ve kabul sınırı

Özgün dosya envanteri ve Git hazırlık alanı JWT, parola ve anahtar atamaları, Argon2 ve diğer tanınan hash biçimleri, kimlik bilgili PostgreSQL URL’leri, ham temas verisi ve özel fixture içeriği örüntüleriyle tarandı. Eşleşen hassas değer bulunmadı. `password_hash` katalog sütunu, seed parmak izi mantıksal veri özeti. Tarama gözlenen içerik ve örüntülerle sınırlı. Odaklı Windows kabulü, bulut regresyonu, katalog ve CI sonuçları RH-013 **VERIFIED** durumunu destekliyor. Uçtan uca güvenlik RH-025, ürün ekranı kabulü ön yüz görevleri kapsamında. [Akademik kabul matrisi](../../../ACCEPTANCE_MATRIX.md) · [Windows yeniden üretim kılavuzu](../../RH-013-windows.md)
