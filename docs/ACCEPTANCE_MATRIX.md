# Akademik kabul matrisi

Toplam azami 100 puan. Aşağıda tasarlanan uygulama ve kanıtlar yer alır. Durumlar PLANNED, IN_PROGRESS, IMPLEMENTED, TESTED, VERIFIED ve BLOCKED. Kazanılmış puan kaydedilmedi. AC-01–04 için [RH-003 katalog ve test kanıtı](evidence/RH-003.md) bulunur. RH-004, AC-03/04 için PostgreSQL satır ve işlem bütünlüğü kurallarını uygular. AC-03 ve AC-04 için Linux, Windows ve GitHub Actions veritabanı doğrulaması tamamlandı. AC-03 ve AC-10 için gerçek PostgreSQL ve web bağlantısı RH-002 kapsamında doğrulandı. [RH-004 kanıtı](evidence/RH-004.md) · [Bütünlük ve SQLSTATE sözleşmesi](DATA_INTEGRITY.md) · [RH-002 altyapı doğrulaması](evidence/RH-002.md)

| ID / azami | Öğretim ölçütü ve uygulama / nesneler | Arayüz | Yöntem ve olumlu test | Olumsuz test | Performans kanıtı | Sunum kanıtı | Durum |
|---|---|---|---|---|---|---|---|
| AC-01 / 10 | En az 6 varlık; 20 alan tablosu | Gözlemevi | Windows ve bulut katalogları, 30 FK ve ER envanteri | Geçersiz kapsam FK ile reddedilir | — | [ER ve tablo envanteri](evidence/RH-003/windows/README.md) | VERIFIED |
| AC-02 / 10 | 1NF–3NF, aday anahtarlar, işlevsel bağımlılıklar | Gözlemevi | Bağımsız beceri ve bağlantı tabloları, kontrollü tekrar analizi | Uyuşmayan başvuru fırsatı reddedilir | — | [Normalizasyon analizi](NORMALIZATION.md) | VERIFIED |
| AC-03 / 10 | PK, FK, ertelenebilir ilişki denetimi ve satır kilitleri | Çalışma alanı ve bütçe | Proje ve lider aynı işlemde kurulur | Lidersiz işlem veya kapasite ve tahsis aşımı reddedilir | — | [İşlem ve eşzamanlılık sözleşmesi](DATA_INTEGRITY.md) | VERIFIED |
| AC-04 / 10 | PK, FK, UNIQUE, NOT NULL, CHECK, kısmi UNIQUE ve kısıt tetikleyicileri | Form doğrulaması | Geçerli üyelik aralığı ve gider | İkinci aktif lider, ters tarih aralığı ve geçersiz durum geçişi reddedilir | — | [Mekanizma, kural ve hata eşleşmesi](DATA_INTEGRITY.md) | VERIFIED |
| AC-05 / 10 | Opsiyonel indeksler, planlar | Gözlemevi | Eşdeğer çıktı, 3 ölçek ve 7 koşu | Sonuç farkı karşılaştırmayı geçersiz kılar | EXPLAIN ANALYZE BUFFERS | [Altı eşleşen küme, 240 blok, dört indeks](evidence/RH-011/windows-comparison.md) | VERIFIED |
| AC-06 / 10 | Beş yerel CREATE PROCEDURE ve OUT parametresi | Proje, başvuru, görev, bütçe | Bulut ve Windows’ta eşleşen CALL ve denetim sonuçları, başarılı CI | Yetkisiz çağrı, PUBLIC reddi, rollback ve dokuz kilit yarışı | — | [Katalog, CALL ve SQLSTATE kanıtı](evidence/RH-006.md) | VERIFIED |
| AC-07 / 10 | Sekiz yerel PostgreSQL görünümü | Dashboard ve raporlar | Windows ve bulutta eşleşen katalog, `fan_out` ve işlem sonuçları, başarılı CI | Çift sayım, taslak puan, ham iletişim ve kısmi gider toplamı denetimi | — | [Katalog ve gerçek SQL sonuçları](evidence/RH-007.md) | VERIFIED |
| AC-08 / 10 | Dört yerel CREATE FUNCTION, iki öneri işlevi RH-019 kapsamında | Bütçe, ilerleme, değerlendirme, maske | Windows ve bulutta eşleşen katalog, kanonik değerler ve işlem sonuçları, başarılı CI | Gizli ve NULL kayıt, yetki reddi, bozuk e-posta, kısmi RLS ve rollback | — | [Katalog, SQL sonuçları ve kapsam](evidence/RH-008.md) | VERIFIED |
| AC-09 / 10 | RBAC, GRANT/REVOKE, FORCE RLS ve işlem yerel bağlam | 20 alan tablosu, beş CALL, yedi yetkili rapor | Gerçek kısıtlı LOGIN, tam toplamlar ve ayrı kapsamlar | Doğrudan DML, çapraz kapsam, PUBLIC, ham sütunlar ve havuz sızıntısı reddi | — | [RH-009 yetki doğrulaması](evidence/RH-009.md), [RH-010 maske/audit](evidence/RH-010.md). RH-012 gerçek HTTP ve işlem yerel aktörü doğruladı. RH-013 Windows ve bulutta kısıtlı ürün rotalarını, beş CALL ve dört gerçek HTTP yarışını doğruladı. RH-025 uçtan uca güvenlik kabulü açık. [RH-012 kanıtı](evidence/RH-012.md) · [RH-013 Windows ve bulut kanıtı](evidence/RH-013.md) | TESTED |
| AC-10 / 10 | Gerçek PostgreSQL destekli web | Temel iş akışları | Playwright yazılan projenin yeniden okunması | Girişsiz ve kapsam dışı istek | — | Bütünleşik demo ve test raporu bekleniyor. [RH-015 panel doğrulaması](evidence/RH-015.md) | PLANNED |

RH-005 sentetik veri kümesi Linux, Windows ve GitHub Actions kanıtlarıyla doğrulandı. 20 alan tablosu için eşleşen demo sayımları ve parmak izi, sonraki performans, SQL nesneleri, yetki ve arayüz çalışmalarına temel sağlar. Bu çalışmalar kendi kabul kanıtlarıyla değerlendirilir. [RH-005 doğrulaması](evidence/RH-005.md) · [Sentetik veri ve senaryolar](SEED_DATA.md)

AC-01 ve AC-02’nin şema ölçütleri katalog, ER modeli ve gerçek PostgreSQL testleriyle doğrulandı. Gözlemevi ekranında sunum RH-022 kapsamındadır. [RH-003 kabul kanıtı](evidence/RH-003.md)

AC-05 için bulut ve Windows tam koşuları altı veri kümesinde eşleşti. Bağımsız ham plan hesabı, sorgu eşdeğerliği, 33 indekslik katalog ve başarılı PR/main CI akademik doğrulamayı tamamladı. [RH-011 deney ve test kanıtı](evidence/RH-011.md)

RH-013, AC-06–08 için beş CALL, dokuz görünüm ve kanonik hesapların HTTP bütünleşmesini gösterir. Ürün API kapsamı Windows, bulut ve CI kanıtıyla VERIFIED. AC-09 TESTED ve AC-10 PLANNED. Uçtan uca güvenlik RH-025, tam iş akışları ön yüz kabulü kapsamındadır. [Ürün API envanteri](evidence/RH-013/endpoint-inventory.json) · [Özgün Windows kanıtı](evidence/RH-013/windows/README.md)

RH-014 ön yüz temeli, Windows ve bulutta gerçek FastAPI girişi, `auth/me`, güncel rol kabuğu, mobil ve klavye erişimi ile bellek oturumu kanıtıyla VERIFIED. CRLF uyumlu sözleşme denetimi CI’da başarılı. AC-10 PLANNED ve proje, fırsat, görev, bütçe ile diğer iş ekranlarının bütünleşik kabulüne bağlı. AC-09 TESTED, RH-025 bütünleşik güvenlik kabulünü bekliyor. [Ön yüz kabulü](evidence/RH-014.md) · [Özgün Windows tarayıcı kanıtı](evidence/RH-014/windows/README.md)

RH-015 VERIFIED. AC-07 için kanonik ilerleme ve bütçe görünümlerinin yetkili web sunumu, AC-10 için PostgreSQL → HTTP → Chromium değer zinciri Windows, bulut ve CI kabulüyle belgelendi. Görev işlemi sonrası ilerleme %25,00’dan %50,00’a çıktı. Fırsat başvurusu, proje çalışma alanı ve gider yönetiminin bütünleşik kabulü AC-10 için açık. AC-01–08 VERIFIED, AC-09 RH-025’e kadar TESTED ve AC-10 PLANNED. [RH-015 kanıtı](evidence/RH-015.md) · [Windows karşılaştırması](evidence/RH-015/windows/README.md)

RH-016 VERIFIED. Windows, bulut ve CI kabulü AC-03 ve AC-06 için yerel yordamın tek kayıt ve auditini, mükerrer ve kapanış reddini, AC-10 için yetkili Chromium’dan PostgreSQL yazımını ve tekrar okumayı belgeliyor. AC-01–08 VERIFIED, AC-09 RH-025’e kadar TESTED, bütünleşik iş akışlarına bağlı AC-10 PLANNED. [RH-016 kabulü](evidence/RH-016.md) · [Windows karşılaştırması](evidence/RH-016/windows/README.md)

RH-017 bulut kabulü, AC-03 ve AC-06 için yerel proje, üyelik ve görev CALL’ları ile gerçek audit yazımlarını genişletir. Kısıtlı lider/üye/danışman ayrımı AC-09 kanıtına, Chromium üzerinden PostgreSQL yazımı ve geri okuma AC-10 kanıtına eklenir. AC-01–08 VERIFIED, AC-09 TESTED ve AC-10 PLANNED. [RH-017 kabulü](evidence/RH-017.md)

RH-017 Windows ve bulut kabulü, yerel CALL, commit, audit, kapasite, kanonik görünüm, iki oturumlu çakışma ve kayıp yanıt uzlaştırması için ek AC-03/04/06/07/08/10 kanıtı sağlar. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED olarak korunur. [Özgün Windows kanıtı](evidence/RH-017/windows/README.md)

RH-018, AC-03/04/06 için yerel gider onayı, kapasite ve kilit zincirini, AC-07/08 için kanonik finansı, AC-09 için ilişki kapsamını ve AC-10 için gerçek Chromium → HTTP → PostgreSQL akışını sınadı. AC-01–08 VERIFIED, AC-09 TESTED ve AC-10 PLANNED. [Bütçe deneyleri](evidence/RH-018.md)

RH-018 Windows ve bulut kabulü, gerçek gider CALL, kanonik bakiye, tek audit, iki oturumlu bütçe kilidi ve yetki reddini belgeliyor. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED korunur. [Windows kanıtı](evidence/RH-018/windows/README.md)

RH-019 Paket A, AC-08’e iki yerel öneri işlevi ve AC-09’a rıza, etkin lider kapsamı ve kısıtlı LOGIN kanıtı ekler. AC-01–08 VERIFIED, AC-09 TESTED ve AC-10 PLANNED durumları korunur. Paket B bulut kabulünde 78,25 puanı PostgreSQL, HTTP ve Chromium’da eşleşti. Özel rıza geçmişi, kısıtlı başlangıç, kapsam dışı adayların elenmesi ve ayrı yerel üyelik audit’i doğrulandı. Bağımsız Windows kabulü geçti; kapanış CI ve birleşim sonrası CI yayın kapısıdır. [Windows kanıtı](evidence/RH-019/windows/README.md) · [Paket A kanıtı](evidence/RH-019/progress.md) · [Bulut kabulü](evidence/RH-019.md)

RH-020 L1, AC-03/04 için proje kapsamlı DOI tekilliği ve kayıp güncelleme korumasını, AC-06/09 için kısıtlı LOGIN üzerinden iki yerel CALL ve atomik audit davranışını sınadı. AC-07 ve AC-10 için RH-020 ürün kabulü sonraki aşamalardadır. [L1 kanıtı](evidence/RH-020/progress.md)

RH-020 L2, AC-03/04/06/09 için atama ve planlama yarışlarını, dört yerel CALL ile tamamlanmış geri bildirim kapsamını sınadı. AC-07 için kanonik danışman iş yükünün geçişlere tepkisi PostgreSQL üzerinde doğrulandı. HTTP ve arayüz kabulü sonraki aşamadadır. [L2 kanıtı](evidence/RH-020/progress.md)

RH-020 L3, AC-03/06/09 için sürümlü kaynak ve danışman komutlarını, yetkili geri bildirim sorgusunu ve kısıtlı FastAPI başlangıcını HTTP üzerinden sınadı. AC-10 için tarayıcı kabulü sonraki aşamadadır. [L3 kanıtı](evidence/RH-020/progress.md)

RH-020 L4, Araştırma Kütüphanesi’nde yetkili proje seçimini, sürümlü kaynak yazımlarını ve yeniden okumayı taklit HTTP yanıtlarıyla sınadı. AC-10 için gerçek PostgreSQL ve tarayıcı kabulü sonraki aşamadadır. [L4 kanıtı](evidence/RH-020/progress.md)

RH-020 L5, AC-03/06/07/10 için yetkili danışman atamalarını, kanonik iş yükünü, sürümlü görüşme yazımlarını ve tamamlanmış geri bildirimin ayrı proje kapsamını taklit HTTP yanıtlarıyla sınadı. Gerçek PostgreSQL üzerinden tarayıcı kabulü sonraki aşamadadır. [L5 kanıtı](evidence/RH-020/progress.md)

RH-020 L6 bulut kabulü, AC-03/04/06 için sürümlü yerel kaynak ve görüşme komutlarını, AC-07 için `v_mentor_workload` sayaçlarını, AC-09/10 için kısıtlı TCP kapsamını ve Chromium’dan gerçek PostgreSQL yazımlarını belgeliyor. AC-01–08 **VERIFIED**, AC-09 **TESTED** ve AC-10 **PLANNED** olarak korunur. RH-024 bütünleşik kabulü açık. [RH-020 kabulü](evidence/RH-020.md)

RH-020 bağımsız Windows kabulü AC-03/04/06/07/09/10 için bulut ile aynı iş gözlemlerini doğruladı. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED; RH-024 ve RH-025 bütünleşik kabul kapıları korunur. [Windows kanıtı](evidence/RH-020/windows/README.md)

RH-021 A4, AC-07 kapsamında kanonik rapor görünümlerini ve AC-10 kapsamında görev ile gider yazımlarının gerçek tarayıcıdan geri okunmasını belgeledi. AC-01–08 **VERIFIED**, AC-09 **TESTED** ve AC-10 **PLANNED**. RH-024 bütünleşik kabulü açık. [Analitik kabulü](evidence/RH-021.md)

RH-021 bağımsız Windows kabulü AC-07 ve AC-10 için kanonik rapor değerlerini, AC-06/09 için mevcut komut ve yetki sınırlarını bulutla eşleştirdi. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED; RH-024 ve RH-025 bütünleşik kabul kapıları korunur. [Windows kanıtı](evidence/RH-021/windows/README.md)

RH-022 Gözlemevi, AC-02–05 için tablo ve kısıt metadata’sı, AC-06–08 için gerçek SQL nesneleri, AC-09 için RLS ve RH-011 deney izini sağlar. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED**. RH-024 ve RH-025 kapıları açık. [Gözlemevi sözleşmesi](DATABASE_OBSERVATORY.md)

RH-022’nin bağımsız Windows kanıtı, Gözlemevi kapsamındaki önceki akademik eşleştirmeleri destekler. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED**. RH-024 ve RH-025 kabul kapıları açıktır. [Windows kanıtı](evidence/RH-022/windows/README.md)

RH-023, AC-09 için güncel rol ve hesap kapsamı ile işlemsel denetim kaydını, AC-10 için gerçek yönetim akışlarını destekler. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED**. RH-024 ve RH-025 açık. [Yönetim](ADMINISTRATION.md)

RH-023 bağımsız Windows kabulü; 14 saklı yordam, 9 görünüm, 9 kanonik işlev, 20 FORCE RLS tablosu, 98 politika ve 29/29 RH-023 gözlem eşleşmesiyle AC-09 ve AC-10 eşleştirmelerini destekler. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED**. RH-024 ve RH-025 kabul kapıları açıktır. [Windows kanıtı](evidence/RH-023/windows/README.md)

RH-024 çekirdek uçtan uca paketi, AC-10 için 5 modüller arası Chromium senaryosu (fırsat/proje yaşam döngüsü, görev/panel/bütçe/analitik tutarlılığı, ekip/kütüphane/danışman sınırları, Gözlemevi/yönetim oturum yalıtımı, hata/eşzamanlılık/erişilebilirlik) ile kanıt sağlar. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED** (tam PR CI, bağımsız Windows kabulü ve RH-025/RH-026 kapıları açık). [Çekirdek E2E sözleşmesi](CORE_E2E_ACCEPTANCE.md) · [RH-024 kanıtları](evidence/RH-024.md)

RH-024 uygulama PR/Main CI ve bağımsız Windows koşusunda sınanan beş çekirdek senaryo ile AC-06/07/08/09/10 için ek kanıt sağlar: gerçek başvuru 201 ve audit, görev mutasyonu ve kanonik ilerleme, gerçek 10,00 TRY gider onayı ve SQL–HTTP tutarlılığı, danışman iş yükü 0→1, canlı rol atama/iptal 200→403, paralel DOI 201/409 ve tek satır, commit sonrası HTTP geri okuma. 21/21 RH-024 gözlemi bulutla eşleşti. Finans/danışman UI eşitliği, DOI yarışında ve kayıp yanıtta kesin audit, ürün UI uzlaştırması, özel proje cache ve kapsamlı güvenlik/gizlilik kabulü RH-025/RH-026 için açıktır. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED** (nihai güvenlik, bütünleşik demo ve akademik kabul kapıları) korunur; RH-024’ün sınanan kapsamı genel AC-10 kapanışı değildir. [RH-024 Windows](evidence/RH-024/windows/README.md) · [Karşılaştırma](evidence/RH-024/windows/comparison.md)

RH-025 güvenlik, performans ve son regresyon paketi AC-09 için kısıtlı LOGIN/FORCE RLS/`SECURITY DEFINER` denetimi, JWT/RBAC negatif matrisi, SQLi/XSS/mass-assignment ve `pg_backend_pid()` havuz yalıtımı kanıtlarını; AC-10 için özel proje cache yalıtımı, boş olmayan öneri rızası, tam demo seed (`test_demo.py`) ve PostgreSQL 18.6 performans ölçümünü ekler. AC-01–08 **VERIFIED**; AC-09 **TESTED** (VERIFIED adayı) ve AC-10 **PLANNED** (VERIFIED adayı) nihai PR CI, bağımsız Windows kabulü ve RH-026 akademik denetimine kadar korunur. [Güvenlik Sözleşmesi](SECURITY_ACCEPTANCE.md) · [RH-025 Kanıtları](evidence/RH-025.md)

RH-025 PR #49/#50, Main CI #115 ve bağımsız Windows kabulü AC-09 için kısıtlı LOGIN, SQLSTATE, JWT/RBAC, havuz ve özel proje yalıtımı; AC-10 için gerçek gider onayı, SQL/Bütçe API/UI, Dashboard API, Analytics API/UI, DOI yarışında tek audit ve gerçek Kütüphane UI kayıp yanıt uzlaştırması kanıtlarını genişletir. 660 CI geçişi, 135 Windows tekrarı ve tekrar üretilebilir SQL/HTTP performans deneyleri doğrulandı. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED; RH-026 akademik denetiminde kalan kapsam ve bağımlılık riskleri değerlendirilir. Puan kazanımı iddia edilmez. [RH-025 bağımsız Windows kanıtı](evidence/RH-025/windows/README.md)
