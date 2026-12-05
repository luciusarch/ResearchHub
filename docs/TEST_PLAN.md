# Test planı

| Test grubu | Ölçüt | Yöntem ve olumsuz örnek |
|---|---|---|
| Gerçek PostgreSQL, kurulum ve migrations | AC-01/02/03/04 | Boş DB ve yeniden yükseltme, bozuk FK ve şema farkı |
| Kısıt, atomiklik ve rollback | AC-03/04/06 | PK/FK/UNIQUE/NOT NULL/CHECK ihlalleri, kırılan işlemde yazı yok |
| Sentetik veri yüklemesi | AC-03/04, RH-011 girdisi | Eşdeğer parmak izi, yeniden yükleme, kısmi hedef, hata sonrası geri alma ve eşzamanlı yükleme |
| Prosedür | AC-06 | Gerçek CALL ve OUT, iş kuralı/SQLSTATE testleri |
| Eşzamanlılık | AC-03/06 | İki bağlantı ve bariyer, son koltuk ve bütçe aşımı |
| Görünümler | AC-07 | Çoklu çocuk fixture, boşlar, RLS ve sonuç doğruluğu |
| Fonksiyonlar | AC-08 | Kanonik görünüm eşitliği, NULL, ondalık sınırlar, maskeleme, yetki reddi ve işlem görünürlüğü |
| RLS ve maske | AC-09 | Gerçek kısıtlı LOGIN, FORCE RLS, sütun reddi, havuz, beş CALL, rapor toplamları ve dokuz kilit yarışı. RH-010 kapsamlı maske, salt eklemeli audit, yönetici raporu ve geçmiş olay geçişi sınanır. |
| API kimlik ve doğrulama | AC-09/10 | Gerçek Argon2id ve JWT, iki kısıtlı LOGIN, canlı rol, fiziksel PID, rollback ve HTTP–RLS kapsamı. [RH-012 kanıtı](evidence/RH-012.md) |
| Vitest bileşenleri | AC-10 | Yüklenme, erişilebilir boş/hata/başarı durumları |
| Playwright uçtan uca | AC-09/10 | Gerçek DB destekli proje, başvuru ve gider. İkinci rol kapsam dışı |
| Performans | AC-05 | Geçici PostgreSQL 18.6, altı veri kümesi, iki ısınma ve yedi ölçüm, eşdeğer sonuç ve yetki bağlamı, plan/tampon/WAL ve indeks boyutları. CI için 12 odaklı test. [Kanıt](evidence/RH-011.md) |
| Akademik kabul | AC-01–10 | Matris satırı başına demo ve gerçek test/ölçüm çıktısı |

RH-003 şema testleri, gerçek PostgreSQL 18 üzerinde benzersiz, geçici bir veritabanına migration kurar. Boş DB, bootstrap yükseltmesi, geri dönüş ve yeniden yükseltme, PK/FK/UNIQUE/CHECK ve ORM-katalog karşılaştırması CI adımına dahildir. Fixture’lar sentetiktir ve her DML testi sonunda geri alınır. RH-002 entegrasyon testleri mevcut geliştirme servisindeki sağlık ve bağlantı davranışını doğrular. [Komutlar ve gözlemler](evidence/RH-003.md)

RH-004 CI adımı, tam olarak PostgreSQL 18.6 üzerinde `tests/integrity` paketini çalıştırır. Diske yazılan geçici veritabanları her test için ayrı kurulur. Testler SQLSTATE ve kural adını, ertelenen denetimde gerçek COMMIT davranışını ve hata sonrası kalıcı durumu sınar. Yarış testleri bağımsız bağlantılar kullanır, beklemeyi `pg_blocking_pids` ile kanıtlar ve sorgu ile kilit beklemelerini süreyle sınırlar. Son durum yeni bağlantıdan sorgulanır. [Bütünlük matrisi](DATA_INTEGRITY.md) · [Windows kanıt komutları](evidence/RH-004-windows.md)

RH-005 seed paketi PostgreSQL 18.6 üzerinde geçici veritabanları kullanır. Aynı parametrelerle temiz kurulum, farklı tohumla içerik değişimi, işlem sonrası alan kuralları, mahremiyet ve katalog eşitliği denetlenir. CI hızlı smoke kontrollerini çalıştırır. Akademik sunum boyutundaki demo profili tam seed paketiyle ayrıca sınanır. [Sentetik veri yükleme ve kanıt komutları](SEED_DATA.md)

RH-006 CI adımı `tests/procedures` paketini gerçek PostgreSQL 18.6 üzerinde çalıştırır. Paket başarı, giriş, kapsam, rol, durum, zaman, bütçe, denetim hatası, çağıran rollback ve katalog izinlerini kapsar. Geçici veritabanlarında boş kurulum ve `0011 → 0012 → 0011 → 0012` çevrimi denetlenir. Dokuz yarışın her birinde iki işlem ve bir gözlemci kullanılır. Gözlemci `pg_blocking_pids` ile çakışmayı, ayrı bir işlemle de commit sonrası durumu doğrular. [Çalıştırma ve gerçek sonuçlar](evidence/RH-006.md)

RH-007 CI adımı `tests/views` paketini geçici PostgreSQL 18.6 veritabanlarında çalıştırır. Paket katalog, sütun türü, bağımlılık, izin, migration çevrimi, RH-005 `fan_out` doğrulaması ve zaman sınırlarını kapsar. Beş RH-006 prosedürünün rapor etkisi ayrı bağlantıdan commit ve rollback sonrasında okunur. Kısmi gider RLS’si geçici rolle sınanır. [Komutlar ve sonuçlar](evidence/RH-007.md)

RH-008 CI adımı `tests/functions` paketini geçici PostgreSQL 18.6 veritabanlarında çalıştırır. Sonuçlar bağımsız hesaplarla ve kaynak görünümlerle karşılaştırılır. Yetki reddi, kısmi RLS, geçici ilişkiler, Unicode ve `0013 → 0014 → 0013 → 0014` çevrimi sınanır. İki RH-006 çağrısındaki commit ve rollback gözlemleri ayrı fiziksel bağlantıdan alınır. [Komutlar ve sonuçlar](evidence/RH-008.md)

CI pozitif, negatif, atlanan ve başarısız sonuçları ayrı raporlar. Kanıtlar test girdileri, komut, commit, sürüm ve sonuçla saklanır. RH-001 doğrulaması belge ile sınırlıdır.

RH-009 paketi `tests/authorization`, PostgreSQL 18.6 geçici veritabanları üzerinde çalışır. Küme rol hazırlığı yalnızca kurulumda yapılır. Test LOGIN ve geçici DB kullanımdan sonra kaldırılır. RH-006–008’in tarihsel nesne iddiaları 0014’te korunur. Şema, bütünlük, seed ve yeni yetki testleri yeni head’i denetler. [Komutlar ve sonuçlar](evidence/RH-009.md)

RH-010 paketi `tests/masking_audit` ile geçici PostgreSQL 18.6 veritabanlarında çalışır. Testler rol ve sütun reddini, JSONB olay biçimini, audit ile iş satırının aynı işlemi paylaşmasını ve gerçek geçmişin migration boyunca korunmasını doğrular. RH-009’un dokuz yarış testi yeni migration başında yeniden koşulur. [Komutlar ve sonuçlar](evidence/RH-010.md)

RH-012 odaklı paket, CORS ve gövde sınırı testini varsayılan ortamda ve geçerli 15127 dağıtım origin’iyle ayrı ayrı sınar. Fixture sabit test origin’i tanımlar. Her iki varyant 5173 preflight 200, izin listesi dışındaki origin’ler 400 ve aşırı gövde 413 bekler. Güncel envanter 16 odaklı test. [Kapanış regresyon kaydı](evidence/RH-012/cors-closure-results.txt)

RH-013 `tests/core_api` gerçek kısıtlı LOGIN, 29 korumalı ürün işlemi, beş CALL, yetki ve mahremiyet, ertelenmiş commit hatası, dört HTTP kilit yarışı, Decimal ve görev imlecini kapsar. Windows’ta 20 odaklı test geçti. Ayrı Compose çalışma zamanı denetimi TCP kullanır. 262 benzersiz test tam bulut regresyonunun sayısıdır. [Bulut test ve kanıtı](evidence/RH-013.md) · [Özgün Windows sonuçları](evidence/RH-013/windows/README.md)

RH-014 Vitest bileşen, istemci, oturum yarışı ve kesin biçim kontrollerini yürütür. Ayrı Chromium koşusu gerçek kısıtlı Compose ve PostgreSQL üzerinde giriş, aktif kimlik, 401, rol kabuğu, modal ve sağlık aktarımını sınar. Axe taramaları ve altı genişlik raporlanır. [Ön yüz kanıtı](evidence/RH-014.md) · [Windows komutları](evidence/RH-014-windows.md)

RH-014 kapanışında `npm --prefix frontend run contract:test` için 11 Node testi eklendi. Geçici LF/CRLF kopyalarıyla gerçek checker çıkış kodları, alan ve işlem değişikliklerinin reddi, envanter tutarlılığı ve özgün baytların korunması sınanır. Program ve tarayıcı adımları CI’da ayrı raporlanır. 258 backend, 35 Vitest, 4 Playwright ve 11 Node testiyle benzersiz envanter 308. Özgün Windows kanıtı dört tarayıcı testini kapsar. [Özgün Windows kanıtı](evidence/RH-014/windows/README.md) · [Kontrat regresyonu](evidence/RH-014/contract-closure-results.txt)

RH-015, seyrek OpenAPI sözlüğü, sınırlandırılmış sorgular, kesin ondalık ve eski veri/403/401 ayrımını sınar. Kısıtlı Compose tarayıcı deneyi iki gerçek aktörü karşılaştırır ve `sp_update_task_status` sonrasında kanonik DB, HTTP ve UI değerlerini ölçer. RH-014 tarayıcılarıyla aynı yalıtılmış çalışma zamanı paylaşılır. [Bulut tarayıcı ve regresyon sonuçları](evidence/RH-015.md)

RH-015 Windows kabulünde yedi Chromium ve 13 Node sözleşme testi geçti. Canlı mutasyon, yetki ayrımı ve para birimleri aynı test vakalarıyla bulutla eşleşti. Windows tekrarları toplam 335 benzersiz teste dahildir. [Windows karşılaştırması](evidence/RH-015/windows/README.md) · [Benzersiz test envanteri](evidence/RH-015/test-summary.txt)

RH-016’da 11 Vitest ve üç Chromium senaryosu eklendi. Toplam 349 benzersiz test. Gerçek 201 ve audit gözlemi, 409 mükerrer/kapanış, 403 olağan üye, 404 kapsam dışı ayrıntı ve commit sonrası taklit kayıp yanıt sınanır. [Test ve browser kanıtı](evidence/RH-016.md)

Windows kabulünde 13 Node ile 10 Chromium testi tekrarlandı. Bulutla 66/69 işaret birebir eşleşti, üç fark Chromium sürümüydü. Benzersiz test envanteri 349. [Windows ve bulut karşılaştırması](evidence/RH-016/windows/README.md)

RH-017 25 Vitest ve dört gerçek Chromium senaryosu ekler. Benzersiz envanter 378. Kritik sonuçlar PostgreSQL’de ayrı gözlemciyle doğrulanır. Sınamalar yerel saat, kesin aday kimliği, kanonik ilerleme, opak imleç kapsamı, tamamlama ve geri açma, arşiv, iki oturumlu çakışma, kayıp yanıt ve rol sınırlarını kapsar. [Bulut çıktıları](evidence/RH-017.md) · [Windows kabulü](evidence/RH-017-windows.md)

RH-017 Windows tekrarında 13 Node ve 14 Chromium testi geçti. Dört Chromium sürümü kaydı dışında 143/147 yapılandırılmış gözlem eşleşti. Benzersiz envanter 378 olarak korunur. [Özgün Windows kabulü](evidence/RH-017/windows/README.md)

RH-018 19 Vitest ve dört Chromium testi ekler. Benzersiz envanter 401. Kesin para, ayrı para birimi ve yetki, klavye onayı, yerel commit ve audit, iki gerçek oturumun aynı bütçe kilidinde beklemesi ve kayıp yanıt mutabakatı doğrulanır. [Bulut kanıtı](evidence/RH-018.md) · [Windows](evidence/RH-018-windows.md)

RH-018 Windows tekrarında 13 Node ve 18 Chromium testi geçti. 202/208 gözlem birebir, altı fark yalnız Chromium sürümü ve iki PostgreSQL PID değeridir. Benzersiz envanter 401. [Windows kabulü](evidence/RH-018/windows/README.md)

RH-019 Paket A, PostgreSQL 18.6 üzerinde ayrı tek kullanımlık veritabanları ve gerçek kısıtlı LOGIN’lerle açık verme, geri çekme, eşzamanlı işlem, profilde ham erişim, kanonik skorlama, sabit sıralama ve migration yaşam döngüsünü sınar. Önceki yetki, audit, şema ve işlevlerden ilgili regresyonlar seçilir. Tarayıcı ve uçtan uca ürün kabulü Paket B’de yürütülür. [Komut ve gerçek sonuçlar](evidence/RH-019/progress.md)

RH-019 Windows kabulünde 15 Node ve 20 Chromium testi geçti. 222/228 gözlem birebir, altı ortam farkı dışında tüm sonuçlar eşleşti. Dört ek çapraz platform doğrulayıcı regresyonu ile benzersiz envanter 439 (benchmark smoke hariç). [Windows kanıtı](evidence/RH-019/windows/README.md)

RH-020 L6 bulut koşusunda 348 backend, 162 Vitest, 26 Node ve 27 Chromium olmak üzere 563 benzersiz test geçti. `RH020_ACCEPTANCE=1`, yalıtılmış PostgreSQL ve kısıtlı FastAPI üzerinde önceki 20 tarayıcı senaryosuna yedi kütüphane ve danışman senaryosu ekler. PostgreSQL yarışları ve atomik rollback arka uçta, izin kapsamı ve yazım geri okuması canlı HTTP ve Chromium’da sınanır. Girdi, durum ve taslak sınırları Vitest’te de kapsanır. [Test envanteri](evidence/RH-020/final/test-inventory.json) · [Windows komutları](evidence/RH-020-windows.md)

RH-020 bağımsız Windows koşusu 27 Chromium ve 26 Node testi ile doğrulandı. Bu tekrarlar 563 benzersiz test envanterini artırmaz. [Windows sonuçları](evidence/RH-020/windows/README.md)

RH-021 A4 bulut regresyonunda 352 backend, 171 Vitest, 31 Node, 33 Chromium olmak üzere 587 benzersiz test geçti. Tüm backend paketleri, gerçek PostgreSQL demo seed testi ve RH-011 smoke dahildir. Üç ölçekli RH-011 tam benchmark kapsam dışıdır. RH-021 yerleşim, axe ve doğrulayıcı gözlemleri test toplamına eklenmez. [Envanter](evidence/RH-021/final/test-inventory.json) · [Windows PowerShell 5.1 kılavuzu](evidence/RH-021-windows.md)

RH-021 bağımsız Windows koşusu 33 Chromium ve 31 Node testi ile doğrulandı. Bu tekrarlar 587 benzersiz test envanterini artırmaz. [Windows sonuçları](evidence/RH-021/windows/README.md)

RH-022 bulut regresyonu 369 backend, 173 Vitest, 32 Node ve 37 Chromium testini kapsadı. Demo seed ve RH-011 smoke çalıştı. [Test envanteri](evidence/RH-022/final/test-inventory.json) · [Windows kılavuzu](evidence/RH-022-windows.md)

RH-022 son bulut envanteri 614 benzersiz testtir. Bağımsız Windows koşusunda 18 backend, 34 Node ve 37 Chromium testi geçti. Windows tekrarları envanteri artırmaz. [Bulut envanteri](evidence/RH-022/windows-integrity/test-inventory.json) · [Windows](evidence/RH-022/windows/README.md)

RH-023 bulut regresyonunda 386 backend, 173 Vitest, 35 Node ve 42 Chromium testi geçti. Önceki 614 kimlik korundu. [Test envanteri](evidence/RH-023/final/test-inventory.json) · [Windows PowerShell 5.1](evidence/RH-023-windows.md)

RH-023 bağımsız Windows koşusunda (`6dda1eb3c62a195976438c82fdfa31b4f01e7583`) 18 Gözlemevi backend, 16 Yönetim backend, 35 Node ve 42 Chromium testi (111 mevcut test tekrarı) geçti; 391 gözlemin 385'i birebir, 6'sı beklenen ortam farkıyla, 29 RH-023 gözlemi birebir eşleşti. Windows tekrarları 636 benzersiz genel envantere eklenmez. [Windows sonuçları](evidence/RH-023/windows/README.md) · [Karşılaştırma](evidence/RH-023/windows/comparison.md)

RH-024 çekirdek uçtan uca paketi 5 yeni modüller arası Chromium senaryosu (`core-e2e.spec.ts`) ve 3 yeni Node kanıt doğrulayıcı/uyumluluk testi (`core-e2e-evidence.test.mjs`) ekler; yeni benzersiz envanter 644'tür (`386` backend, `173` Vitest, `38` Node, `47` Chromium). Tam regresyon PR CI'ında, bağımsız Windows kabulü ise birleşim sonrasında yürütülür. [RH-024 sözleşmesi](CORE_E2E_ACCEPTANCE.md) · [Windows PowerShell 5.1](evidence/RH-024-windows.md)

RH-024 PR #47 ve uygulama Main CI başarılı. 644 benzersiz kimlik envanterinde 386 backend, 173 Vitest, 38 Node ve 47 Chromium vardır; güncel CI iş akışı `tests/seed/test_demo.py::test_demo_dataset_full_inventory_on_postgresql` testini hariç tuttuğundan 385 backend ve toplam 643 benzersiz test koştu. Önceki demo seed kanıtı tarihsel kalır; yeni tam demo seed koşusu RH-025’e açıktır. Önceki 35 Node ve 42 Chromium kimliği güncel CI loglarıyla karşılaştırıldı; üç Node ve beş Chromium kimliği eklendi. Backend ve Vitest kaynaklarında RH-024 değişikliği yoktur. [Kimlik envanteri](evidence/RH-024/final/test-inventory.json)

RH-024 bağımsız Windows koşusunda 18 Gözlemevi backend, 16 Yönetim backend, 38 Node ve 16 grupta 47 Chromium (119 mevcut test tekrarı) geçti. 10 doğrulayıcı başarı kaydı, 131/131 manifest, 93/93 PNG bütünlüğü, 411/412 birebir gözlem ve bir beklenen PID farkı doğrulandı. RH-024’ün 21 gözlemi birebir eşleşti. Bu tekrarlar benzersiz envanteri artırmaz. İki Dashboard axe taramasında renk kontrastı için birer inceleme işareti vardır; sıfır otomatik ihlal tüm erişilebilirliğin doğrulandığı anlamına gelmez. Entegrasyon kapsamı ve açık maddeler [RH-024 kanıtında](evidence/RH-024.md), [Windows doğrulamasında](evidence/RH-024/windows/README.md) ve [karşılaştırmada](evidence/RH-024/windows/comparison.md) kayıtlıdır.

RH-025 güvenlik, performans ve son regresyon paketi 9 yeni backend güvenlik kabul testi (`test_security_acceptance.py`), 2 yeni Node kanıt doğrulayıcı testi (`security-acceptance-evidence.test.mjs`) ve 2 yeni Chromium güvenlik/önbellek testi (`security-acceptance.spec.ts`) ekler; ayrıca `tests/seed/test_demo.py` zorunlu CI adımı olarak geri alınır. Yeni benzersiz envanter **657**'dir (`395` backend, `173` Vitest, `40` Node, `49` Chromium; önceki 644 kimlik korundu). [Güvenlik Sözleşmesi](SECURITY_ACCEPTANCE.md) · [Performans](evidence/RH-025/performance.md) · [Windows PowerShell 5.1](evidence/RH-025-windows.md)
