# RH-020 · L1 ve L2 bulut doğrulaması

## L1 · Araştırma Kütüphanesi

**IN_PROGRESS** · Dal `feat/rh-020-library-mentor` · Taban `124add3e1975ca6183b8cec967304a7a30ea2e68`.

4 Aralık 2026’da odaklı kontroller, mevcut sabit imajdan başlatılan yalıtılmış PostgreSQL 18.6 kümesindeki atılabilir veritabanlarında çalıştı. Mevcut backend imajı ve salt okunur kaynak bağlamaları kullanıldı. `rh_app` test oturumları gerçek PostgreSQL LOGIN ile açıldı. Geliştirme servisleri ve `researchhub_pgdata` volume’u kullanılmaya devam etti. Geliştirme veritabanı `0026_team_builder_context` revizyonunda kaldı.

```text
APP_ENV=testing python -m pytest -p no:cacheprovider -v -s --tb=short tests/library
12 passed, 1 warning
```

Uyarı, Starlette TestClient’ın mevcut httpx bağımlılığına ilişkin kullanım dışı bırakma bildirimiydi. [Odaklı test çıktısı](focused-results.txt)

| Kontrol | Gözlenen sonuç |
|---|---|
| Yetki ve değişmez kimlik | Gerçek kısıtlı lider LOGIN’i ekledi ve düzenledi. Geçmiş lider, üye, kapsam dışı aktör, pasif hesap ve aktif olmayan proje reddedildi. Lider değiştiğinde özgün oluşturucu kaldı. |
| DOI ve URL | Normalize DOI çakışması `23505` üretti. Başka projede aynı DOI kabul edildi. Üç URL-only kayıt birlikte saklandı. Geçersiz konumlar `22023` döndürdü. |
| Eşzamanlı yazım | `pg_blocking_pids` çakışmayı gösterdi. DOI yarışında bir kaynak ve bir audit kaldı. Düzenleme yarışında eski sürüm `P2001` aldı ve son sürüm `2` oldu. |
| Atomik audit ve izinler | Çağıran rollback’i ve denetleyicinin `23514` reddi, kaynak ve audit değişikliklerini geri aldı. `rh_app` doğrudan DML ve rol yükseltme denemelerinde reddedildi. |
| İleri geçiş | `0027_library_resource_commands` üzerine geçildi. 31 mevcut kaynak, beş iş audit olayı, iki rıza olayı ve DOI indeks tanımı korundu. `alembic current --check-heads` ve `alembic check` geçti. |

Katalog, 20 FORCE RLS alan tablosu, 87 public politika, 33 indeks, yedi yordam, dokuz rapor görünümü, yedi kanonik fonksiyon, 10 yönetilen rol ve bir FORCE RLS rıza tablosu gösterdi. L1, dört politika ve iki yordam ekledi.

Smoke profili, seed `42` ve `2026-12-03T00:00:00Z` referans anıyla taban imajında ve L1 kaynaklarında aynı parmak izini verdi.

```text
828a1b6c922027d204c355351d8b7818fd929032200aa4e9e814947c795e5660
```

Şema, bütünlük, yetkilendirme, audit, öneri, seed, çekirdek API ve kimlik doğrulama paketlerinde toplam 199 test geçti. `npm --prefix frontend run contract:check` OpenAPI farkı bulmadı. `npm --prefix frontend run contract:test` 19 testte geçti. Belge doğrulaması ve `git diff --check` başarılı oldu.

L1’de danışman komutları, HTTP yazım API’leri ve tarayıcı iş akışı sonraki aşamalardaydı. [L1 sözleşmesi](../../LIBRARY_MENTOR.md)

## L2 · Danışman Merkezi

**IN_PROGRESS** · L1 tabanı `d1643af145671dc4c347326ce1c9f4b72441263b` · Yeni revizyon `0028_mentor_session_commands`. RH-024 bağımlılığı korunur.

4 Aralık 2026’da testler mevcut sabit imajlar, salt okunur kaynak bağlamaları ve yalıtılmış PostgreSQL 18.6 kümesindeki atılabilir veritabanlarıyla çalıştı. `rh_app` ve `rh_credential_reader` oturumları gerçek PostgreSQL LOGIN kullandı. Geliştirme veritabanındaki `0026_team_builder_context` revizyonu ve mevcut volume korundu.

```text
APP_ENV=testing python -m pytest -p no:cacheprovider -v -s --tb=short tests/mentor
22 passed, 1 warning
```

22 odaklı test kimliği bir kez sayıldı. Uyarı mevcut Starlette TestClient/httpx kullanım dışı bırakma bildirimiydi. [Odaklı test çıktısı](l2-focused-results.txt)

| Kontrol | Gözlenen sonuç |
|---|---|
| Yordamlar ve yetki | Atanmış danışman ekledi, yeniden planladı, tamamladı ve iptal etti. Sürüm, özgün kimlikler, sonlu zaman damgaları ve 4000 karakter sınırı sınandı. Terminal yazımlar, atamasız aktör ve yalnız öğrenci/yönetici/koordinatör rolü reddedildi. |
| Kilit yarışları | `pg_blocking_pids` ile bir yeniden planlama yarışı, iki atama sonlandırma sırası ve bekleme sırasında hesap/rol iptali gözlendi. Eski sürüm `P2001`, kapsam kaybı `42501` döndürdü. |
| Sorgular | `v_mentor_workload` için yaklaşan görüşme sayısı 1 → 2 → 1 → 0 oldu. Proje sorgusu bir tamamlanmış kayıt döndürdü ve planlanmış/iptal edilmiş eski geri bildirimi gizledi. Danışmanın kendi kayıt kapsamı korundu. |
| Audit ve izinler | Çağıran rollback’i ve altı geçersiz audit zarfı oturum ve audit değişikliğini geri aldı. Ham DML, rol yükseltme ve kimlik bilgisi okuyucusunun çağrısı reddedildi. |
| Geçiş ve geçmiş | `0027 → 0028 → 0027 → 0028` çevriminde 15 oturum, beş iş audit olayı, iki L1 kaynak audit olayı ve iki RH-019 rıza olayı korundu. Mentor audit’i bulunan veritabanında geriye geçiş reddedildi. |

`alembic current --check-heads` ve `alembic check` geçti. Yordam sayısı 7’den 11’e, public politika sayısı 87’den 91’e, kanonik fonksiyon sayısı 7’den 8’e çıktı. 20 FORCE RLS alan tablosu, 33 indeks, dokuz rapor görünümü, 10 yönetilen rol ve bir özel FORCE RLS rıza tablosu korundu. Smoke seed parmak izi L1 ile eşleşti. [Katalog ve Alembic çıktısı](l2-catalog.txt)

L1, şema, bütünlük, yetkilendirme, audit, öneri, seed, çekirdek API ve kimlik doğrulama regresyonlarında 211 test geçti. Node sözleşme denetimi OpenAPI farkı bulmadı ve 19 test geçti. Belge doğrulaması ve `git diff --check` başarılı oldu.

Atama yönetimi, otomatik takvim, HTTP yazımları ve arayüz bu aşamanın dışındadır. [L2 sözleşmesi](../../LIBRARY_MENTOR.md)

## L3.1 · Kütüphane API’si

L2 tabanı `c29bc5480f09e834bb1fb3ca44ce03560ba91747`. PostgreSQL 18.6 atılabilir veritabanında `0029_library_version_read` head ve Alembic şema denetimi geçti. Beş odaklı kontrol, gerçek kısıtlı PostgreSQL LOGIN’leriyle HTTP okuma ve iki CALL yazımı, 53 bit üzeri kaynak kimliği, DOI çakışması ve eski sürüm için `409`, kapsam dışı okuma için `404`, sınır kontrolleri ve iki rollback durumunu doğruladı. OpenAPI envanteri 39 ürün işlemi ve 44 toplam işlem gösterdi. İstemci üretimi L3.3 kontrolüne dahildir. [L3.1 test çıktısı](l31-api-results.txt)

## L3.2 · Danışman API’si

Altı odaklı kontrol, PostgreSQL 18.6 ve gerçek kısıtlı LOGIN’lerle dört yerel CALL, eski sürüm ve terminal durum reddi, güncel atama keşfi, eski token ile atama kaybı, tamamlanmış geri bildirim ve iki rollback durumunu doğruladı. Eski planlanmış ve iptal edilmiş geri bildirim proje sorgusunda gizli kaldı. L3.2 veritabanı değişikliği getirmedi. Canlı OpenAPI envanteri 46 ürün işlemi ve 51 toplam işlem gösterdi. [L3.2 test çıktısı](l32-api-results.txt)

## L3.3 · Sözleşme ve kısıtlı HTTP başlangıcı

PostgreSQL 18.6 üzerinde `0030_library_runtime_contract` head ve Alembic şema denetimi geçti. Migrasyon, L3.1’deki sürüm okuma izninin kısıtlı başlangıçta zorunlu olduğunu işaretleyen katalog açıklaması ekler. Katalog 20 FORCE RLS alan tablosu, 91 public politika, 33 indeks, 11 yordam, dokuz görünüm, sekiz kanonik fonksiyon, 10 yönetilen rol ve bir özel FORCE RLS rıza tablosu gösterdi.

Canlı OpenAPI ve işlem envanteri kayıtlı dosyalarla birebir eşleşti. Önceki 41 işlemin, ortak şemaların ve güvenlik şemasının tamamı aynı kaldı. Dört okuma ve altı yazım eklendi. Toplamlar 46 ürün, 48 üretilmiş istemci ve 51 OpenAPI işlemidir. 20 Node testi ile oluşturulan TypeScript istemcisinin tip denetimi geçti. [Sözleşme ve katalog çıktısı](l33-contract-and-catalog.txt)

Son odaklı koşuda 31 test geçti. Buna dahil 17 başlangıç testinde 15 uygunsuz katalog değişikliği başlatmayı engelledi ve son revizyon dahil sekiz desteklenen başlangıç sözleşmesi çalıştı. Önceki öneri sınırı, puanlama yordamları tamamlanmadan `0023` ara revizyonunu desteklemez.

Yeni Uvicorn süreci loopback TCP üzerinden gerçek `rh_app` ve `rh_credential_reader` LOGIN’leriyle açıldı. Liveness, readiness, login ve auth/me `200` döndürdü. Sürümlü kaynak okuması, kaynak oluşturma ve düzenleme, atanmış proje keşfi, planlama ve tamamlama, tamamlanmış geri bildirim ve `401/403/404` reddi görüldü. Başlangıç çıktısında kimlik bilgileri ve token değerleri tutulmadı. [Odaklı PostgreSQL, başlangıç ve TCP testleri](l33-focused-results.txt)

Seçilmiş API, yetkilendirme, kimlik doğrulama, kütüphane, danışman, audit, şema ve öneri paketlerinde 194 test geçti. Bu koşu, odaklı koşudaki testleri de içerir. Her iki pytest koşusunda mevcut Starlette TestClient/httpx kullanım dışı bırakma uyarısı görüldü. Belge doğrulaması ve `git diff --check` geçti.

Geliştirme veritabanı `0026_team_builder_context` revizyonunda kaldı. Tam tarayıcı kabulü ve tam regresyon kapanışı sonraki aşamadadır. RH-020 **IN_PROGRESS** ve RH-024 bağımlılığı korunur.

## L4.1 · Kütüphane okumaları

L3 tabanı `7351b73f1e82e6cbcc40139d27fab0ba9475d8aa`. Mevcut sabit frontend imajı kullanıldı. Beş Vitest testi yetkili proje seçimini, sunucu ofsetlerini, doğrudan rotayı, başlık/DOI aramasını, sayfa özetini ve oturum/proje yalıtımını doğruladı. TypeScript, belge doğrulaması ve `git diff --check` geçti. Testler ağ yanıtlarını taklit eder. [L4.1 çıktısı](l41-ui-results.txt)

## L4.2 · Kütüphane yazımları

21 kütüphane testi ve dokuz uygulama/rota testi geçti. Bu koşu L4.1 okuma testlerini de içerir. Testler DOI ve URL girişlerini, birebir POST/PATCH gövdelerini, 53 bit üstü kimlikleri ve sürümleri, iki farklı çakışma akışını, açık formda yetki kaybını, yinelenen gönderim engelini ve bekleyen yanıtın oturum kapsamını sınadı. Başarılı yazım sonrası okuma, filtre dışında kalan kaynak, yenileme hatası ve kayıp yazım yanıtı ayrı senaryolarda doğrulandı.

TypeScript ve Vite 7.3.8 üretim derlemesi mevcut sabit frontend imajında geçti. 20 Node sözleşme testi ve OpenAPI istemci farkı kontrolü başarılı oldu. Testler taklit HTTP yanıtları kullanır. Gerçek PostgreSQL üzerinden Chromium kabulü sonraki aşamadadır. RH-020 **IN_PROGRESS** ve RH-024 bağımlılığı korunur. [L4.2 test ve derleme çıktısı](l42-ui-results.txt)

## L5.1 · Mentor Merkezi okumaları

L4 tabanı `59262a1307a3bd62202a8a7eb879bfdb44a9e7c9`. Altı Mentor Merkezi ve on uygulama/rota testi geçti. Testler oturum açma sonrası derin bağlantıyı, sayfalanan atama seçimini, `all` ve `upcoming` sorgularını, kanonik iş yükünü, tamamlanmış geri bildirim yetkisini ve oturum/proje yalıtımını taklit HTTP yanıtlarıyla sınadı. TypeScript ve Vite üretim derlemesi, 20 Node sözleşme testi, OpenAPI fark denetimi, belge doğrulaması ve `git diff --check` geçti. [L5.1 test ve derleme çıktısı](l51-ui-results.txt)

## L5.2 · Mentor Merkezi yazımları

L5.1 tabanı `4111049a4c43df2b1165787a3bdc3317edcf3e08` GitHub dal başı olarak doğrulandı. Mevcut frontend imajında 25 Mentor Merkezi, 21 Araştırma Kütüphanesi ve 10 uygulama/rota testi geçti. Mentor testlerinden altısı L5.1 kapsamındaki okumaları da içerir.

| Kontrol | Gözlenen sonuç |
|---|---|
| Zaman ve sözleşme | İstanbul saati geçerli UTC zamanına çevrildi. Geçersiz gün, atlanan saat ve çift anlamlı saat reddedildi. Geçmiş bir tarih ve `planning` durumundaki proje için planlama sınandı. Dört yazım tam oluşturulan API gövdelerini ve 53 bit üzeri kimlik/sürümleri kullandı. |
| Yetki ve terminal durum | Yetki yalnız güncel atama ve oturum kapsamıyla sağlandı. Dört sayfa sınırında yazım gönderilmedi. Atama kaybı ve 403/404 sonrası form kapandı, ilgili görüşme gizlendi ve atamalar yeniden okundu. Tamamlama ve iptal açık onay gerektirdi. Terminal görüşmelerde işlem düğmeleri gösterilmedi. |
| Sürüm ve taslak | 409 sonrasında geri bildirim taslağı korundu. Yeni sürüm açık inceleme ve yeni tamamlama onayıyla kullanıldı. Terminal duruma geçen görüşmenin tarih taslağı korunurken yeni yazım engellendi. Yinelenen gönderim tek istek üretti. |
| Geri bildirim ve oturum | Boş metin `null` gönderildi. 4000 Unicode karakter kabul edildi, 4001 reddedildi. Önceki projenin ve önceki hesabın verileri ile oturum değişiminden sonra gelen yazım yanıtı gizli kaldı. |
| Sunucudan yeniden okuma | Yönetilen görüşmeler, kanonik iş yükü ve proje geri bildirimi yeniden okundu. Aynı kimlik ve sürüm doğrulandı. Farklı sürüm ayrı gösterildi. Tamamlanan ve iptal edilen görüşmeler tüm görüşmelere geçilerek gösterildi. Yenileme hatası sunucu onayından ayrıldı. Kayıp cevapta okuma yapıldı ve yazım sonucu belirsiz kaldı. |

TypeScript ve Vite 7.3.8 üretim derlemesi, 20 Node sözleşme testi, OpenAPI fark denetimi, belge doğrulaması ve `git diff --check` geçti. Envanter 46 ürün, 48 istemci ve 51 OpenAPI işlemi olarak korundu. Geliştirme hizmetleri sağlıklıydı, liveness ve readiness HTTP 200 verdi. Çalışan geliştirme veritabanı `0026_team_builder_context` revizyonunda kaldı. Dalın Alembic head’i `0030_library_runtime_contract`. Geliştirme volume’u korundu.

Vitest taklit HTTP yanıtları kullanır. Gerçek PostgreSQL ve Chromium uçtan uca ürün kabulü sonraki aşamadadır. RH-020 **IN_PROGRESS** ve RH-024 bağımlılığı korunur. [L5.2 test ve derleme çıktısı](l52-ui-results.txt)

## L6.1 · Gerçek Araştırma Kütüphanesi kabulü

L5.2 tabanı `e3e5513b1b6a49c0f3539bf793277b573d001a82`. PostgreSQL 18.6 ve Chromium 156.0.8078.79 ile yeni bir Compose projesi kullanıldı. Alembic `0030_library_runtime_contract` head ve şema denetimi geçti. Katalog 20 FORCE RLS tablosu, 91 politika, 33 indeks, 11 yordam, dokuz görünüm, sekiz kanonik UDF, 10 yönetilen rol ve bir özel rıza tablosu doğruladı. Kısıtlı iki PostgreSQL LOGIN’i ile TCP üzerinden liveness, readiness, login ve auth/me doğrulandı. Geliştirme veritabanı `0026_team_builder_context` revizyonunda korundu. [Katalog](l61/catalog.txt) · [TCP ve LOGIN](l61/runtime.txt)

| Katman | Gerçek sonuç |
|---|---|
| Chromium, üç senaryo | Yetkili proje seçimi, sunucuda DOI araması ve 12 → 1 sayfa sayımı. Dört ilk proje kaynağı ve bir diğer proje kaynağı `201` döndürdü. Aynı projede normalize DOI çakışması `409`, diğer projede aynı DOI `201`. Eksik konum `400`, güvensiz bağlantı formda engellendi. Not düz metin ve bağlantılar güvenli hedef öznitelikleriyle gösterildi. |
| TCP API, Chromium ve PostgreSQL | Eski sürüm `409` döndürdü. Açık inceleme, korunmuş taslakla sürümü 1 → 2 → 3 ilerletti. Yordam doğrulanmış lideri kullanırken DOI ve oluşturucu korundu. Normal üyenin ve kapsam dışı aktörün yazımları `403`, gizli proje okuması `404`. Liderlik aktarılınca açık form yeni yazım göndermedi. |
| PostgreSQL ve API, 16 test | Normalizasyon ve eski sürüm yarışları `pg_blocking_pids` ile gözlendi. Her yarışta tek yazım ve tek audit kaldı. Reddedilen girdiler, rol izinleri, geriye uyumluluk ve atomik rollback bu katmanda tekrar sınandı. Tarayıcı her ayrıntılı SQL negatif vakasını tekrar etmedi. |
| Kayıp yanıt | Sunucu gerçek `201` üretti. Tarayıcıya yanıt verilmedi. Tek istek, tek DB satırı ve tek audit doğrulandı. Sonraki okuma satırı buldu ve arayüz yazımı belirsiz göstermeyi sürdürdü. |

Audit verisi ilgili proje, sürüm ve olay kimliğiyle eşleşti. Başlık, DOI, URL ve notlar audit alanlarında bulunmadı. İlk denemelerde arama testinin seçicileri birden çok öğeyle eşleşti ve eksik konum için beklenen HTTP kodu yanlış yazıldı. Seçiciler daraltıldı ve sonraki koşuda gerçek `400 invalid_operation` sözleşmesi doğrulandı. [İlk hatalar](l61/initial-failures.txt) · [Chromium çıktısı](l61/browser-results.txt) · [PostgreSQL ve API çıktısı](l61/backend-results.txt) · [Özgün masaüstü PNG](l61/rh020-library-desktop.png)

## L6.2 · Gerçek Mentor Merkezi kabulü

L6.1 tabanı `e27230a635e87d70e1929bf89f4be9a6059e260f`. Aynı yalıtılmış PostgreSQL 18.6, `0030_library_runtime_contract` ve kısıtlı TCP FastAPI düzeninde iki yazım ve iki okuma olmak üzere dört Chromium senaryosu geçti. Danışman atamaları ve yaklaşan görüşmeler 12 → 1 satıra sayfalandı. `all` filtresi ofseti sıfırladı. Tamamlanmış geri bildirim yetkili katılımcıya düz metin ulaştı. Hesap ve proje değişiminde önceki özel geri bildirim görünmedi. Planlanmış ve iptal edilmiş eski geri bildirim, katılımcı sorgusuna dönmedi. [Chromium çıktısı](l62/browser-results.txt) · [Kısıtlı TCP](l62/runtime.txt)

| PostgreSQL yordamı | HTTP ve kayıt |
|---|---|
| `sp_schedule_mentor_session` | İki `201`, büyük ondalık oturum kimlikleri ve sürüm `1`. İstanbul 13.30 → 10.30 UTC gerçek veritabanıyla eşleşti. |
| `sp_reschedule_mentor_session` | Rakip yazım `200`, eski sürüm `409`, açık inceleme sonrası yeni yazım `200`. Aynı oturumun sürümü 1 → 2 → 3 oldu. |
| `sp_complete_mentor_session` | `200`, aynı oturumun sürümü `4` ve durum `completed`. Katılımcı geri bildirimi ile veritabanı eşleşti. |
| `sp_cancel_mentor_session` | `200`, ikinci oturumun sürümü `2` ve durum `cancelled`. Oturum geçmişte korundu. Terminal düzenleme `409` döndürdü. |

Her başarılı komut tam bir audit olayı oluşturdu. Geri bildirim audit gövdesinde yer almadı. Kanonik sayaç PostgreSQL, HTTP ve ekranda **0 → 1 → 2 → 2 → 1 → 0** oldu. Atama sonlandıktan sonra açık form sıfır yazım gönderdi. Eski, atamasız ve ilgisiz danışman ile öğrenci, koordinatör ve yönetici komutları `403`, kapsam dışı geri bildirim okuması `404` döndürdü. Tek gerçek onaylı yazımda geri bildirim yeniden okuması `503` ile kesildi ve okuma tekrarında doğrulandı. İkinci `201` yanıtı tarayıcıya ulaşmadı. Aynı yazım tekrarlanmadı ve sonuç belirsiz gösterildi.

28 PostgreSQL ve API testi geçti. Atama sonlandırma yarışları, terminal durum, rol ve audit rollback kapsamı bu katmanda tekrar sınandı. Mevcut Starlette TestClient uyarısı görüldü. [PostgreSQL ve API çıktısı](l62/backend-results.txt) · [Danışman oturumları PNG](l62/rh020-mentor-desktop.png) · [Katılımcı geri bildirimi PNG](l62/rh020-mentor-feedback-desktop.png)

## L6.3 · Tarayıcı araçları ve çapraz platform kanıtı

L6.2 tabanı `222b7fe798dfe60d36482ef5caaff9ab78da2ea3`. Team Builder grubu gerçek spec ve iki benzersiz test kaydıyla bulunuyor. `RH020_ACCEPTANCE=1` eski 20 senaryoya üç kütüphane ve iki ayrı grupta dört danışman senaryosu ekliyor. Giriş oran sınırı aynı. RH-017 ve RH-018 doğrulayıcıları açık `--with-rh020` moduyla dokuz grubu denetler. Eski modlar ve RH-011 benchmark smoke CI adımı korunur.

Yedi odaklı Chromium senaryosu ve 26 Node testi geçti. RH-014–019 arşivleri özgün Linux ve Windows dosyalarıyla doğrulandı. LF/CRLF, iki başarı işareti ve iki yol ayırıcısı ile başarı kayıtları sınandı. Eksik, başarısız, atlanan, kararsız, tekrarlanan ve yanlış spec kayıtları reddedildi. [Node](l63/node-results.txt) · [Arşiv doğrulamaları](l63/archived-validation.txt)

Beş görünüm için 360, 390, 768, 1024, 1280 ve 1440 pikselde 30 yatay taşma denetimi geçti. 360 ve 1440 pikseldeki 10 odaklı axe taramasında sıfır ihlal ve sıfır eksik inceleme kaydedildi. Tarama başına 11–22 kural geçti. İki form Enter ile açıldı, Escape ile kapandı ve odak açan düğmeye döndü. Bu taramalar tam erişilebilirlik sertifikasyonu kapsamına girmez. Sekiz özgün PNG’nin envanteri ve boyutları doğrulandı. [Tarayıcı](l63/browser-results.txt) · [Doğrulayıcı](l63/browser-validation.txt) · [Canlı OpenAPI](l63/openapi-verification.txt)

## L6.4 · Tam bulut regresyonu

Uygulama kabulü `4c677ff5acc31cd5f5efcbade6dd2a999360d44c` commit’inden yürütüldü. 348 backend, 162 Vitest, 26 Node ve 27 Chromium olmak üzere 563 benzersiz test geçti. İzole katalog, kısıtlı LOGIN, canlı OpenAPI, Alembic head ve şema denetimi, Compose sağlığı, TypeScript ve üretim derlemesi doğrulandı. RH-020 **TESTED** durumuna alındı. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED** ve RH-024 bağımlılığı korunur. [Bulut kabulü](../RH-020.md) · [Windows kılavuzu](../RH-020-windows.md)

## Bağımsız Windows kapanışı

27 Chromium, 26 Node, 30 taşma, 10 axe ve iki klavye kontrolü geçti. 288/288 gözlem karşılaştırması ve altı metadata dosyası doğrulandı. RH-020 VERIFIED kapanış dalında kaydedildi; kapanış CI ve merge yayın kapısıdır. RH-024 bağımlılığı korunur. [Windows kanıtı](windows/README.md)
