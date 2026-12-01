# Akademik kabul matrisi

Toplam azami 100 puan. Aşağıda tasarlanan uygulama ve kanıtlar yer alır. Durumlar PLANNED, IN_PROGRESS, IMPLEMENTED, TESTED, VERIFIED ve BLOCKED. Kazanılmış puan kaydedilmedi. AC-01–04 için [RH-003 katalog ve test kanıtı](evidence/RH-003.md) bulunur. RH-004, AC-03/04 için PostgreSQL satır ve işlem bütünlüğü kurallarını uygular. AC-03 ve AC-04 için Linux, Windows ve GitHub Actions veritabanı doğrulaması tamamlandı. AC-03 ve AC-10 için gerçek PostgreSQL ve web bağlantısı RH-002 kapsamında doğrulandı. [RH-004 kanıtı](evidence/RH-004.md) · [Bütünlük ve SQLSTATE sözleşmesi](DATA_INTEGRITY.md) · [RH-002 altyapı doğrulaması](evidence/RH-002.md)

| ID / azami | Öğretim ölçütü ve uygulama / nesneler | Arayüz | Yöntem ve olumlu test | Olumsuz test | Performans kanıtı | Sunum kanıtı | Durum |
|---|---|---|---|---|---|---|---|
| AC-01 / 10 | En az 6 varlık; 20 alan tablosu | Gözlemevi | Windows ve bulut katalogları, 30 FK ve ER envanteri | Geçersiz kapsam FK ile reddedilir | — | [ER ve tablo envanteri](evidence/RH-003/windows/README.md) | VERIFIED |
| AC-02 / 10 | 1NF–3NF, aday anahtarlar, işlevsel bağımlılıklar | Gözlemevi | Bağımsız beceri ve bağlantı tabloları, kontrollü tekrar analizi | Uyuşmayan başvuru fırsatı reddedilir | — | [Normalizasyon analizi](NORMALIZATION.md) | VERIFIED |
| AC-03 / 10 | PK, FK, ertelenebilir ilişki denetimi ve satır kilitleri | Çalışma alanı ve bütçe | Proje ve lider aynı işlemde kurulur | Lidersiz işlem veya kapasite ve tahsis aşımı reddedilir | — | [İşlem ve eşzamanlılık sözleşmesi](DATA_INTEGRITY.md) | VERIFIED |
| AC-04 / 10 | PK, FK, UNIQUE, NOT NULL, CHECK, kısmi UNIQUE ve kısıt tetikleyicileri | Form doğrulaması | Geçerli üyelik aralığı ve gider | İkinci aktif lider, ters tarih aralığı ve geçersiz durum geçişi reddedilir | — | [Mekanizma, kural ve hata eşleşmesi](DATA_INTEGRITY.md) | VERIFIED |
| AC-05 / 10 | Opsiyonel indeksler, planlar | Gözlemevi | Eşdeğer çıktı, 3 ölçek ve 7 koşu | Sonuç farkı karşılaştırmayı geçersiz kılar | EXPLAIN ANALYZE BUFFERS | Önce/sonra planı | PLANNED |
| AC-06 / 10 | Beş yerel CREATE PROCEDURE ve OUT parametresi | Proje, başvuru, görev, bütçe | Bulut ve Windows’ta eşleşen CALL ve denetim sonuçları, başarılı CI | Yetkisiz çağrı, PUBLIC reddi, rollback ve dokuz kilit yarışı | — | [Katalog, CALL ve SQLSTATE kanıtı](evidence/RH-006.md) | VERIFIED |
| AC-07 / 10 | Sekiz yerel PostgreSQL görünümü | Dashboard ve raporlar | Windows ve bulutta eşleşen katalog, `fan_out` ve işlem sonuçları, başarılı CI | Çift sayım, taslak puan, ham iletişim ve kısmi gider toplamı denetimi | — | [Katalog ve gerçek SQL sonuçları](evidence/RH-007.md) | VERIFIED |
| AC-08 / 10 | Dört yerel CREATE FUNCTION, iki öneri işlevi RH-019 kapsamında | Bütçe, ilerleme, değerlendirme, maske | Windows ve bulutta eşleşen katalog, kanonik değerler ve işlem sonuçları, başarılı CI | Gizli ve NULL kayıt, yetki reddi, bozuk e-posta, kısmi RLS ve rollback | — | [Katalog, SQL sonuçları ve kapsam](evidence/RH-008.md) | VERIFIED |
| AC-09 / 10 | RBAC, GRANT/REVOKE, RLS, maskeleme | Yönetim, maskeli profil | Yetkili kapsamda kısıtlı alan | Direkt tablo, farklı tenant kapsamı, PUBLIC CALL | — | Rol matrisi ve saldırı testleri | PLANNED |
| AC-10 / 10 | Gerçek PostgreSQL destekli web | Temel iş akışları | Playwright yazılan projenin yeniden okunması | Girişsiz ve kapsam dışı istek | — | Gerçek demo ve test raporu | PLANNED |

RH-005 sentetik veri kümesi Linux, Windows ve GitHub Actions kanıtlarıyla doğrulandı. 20 alan tablosu için eşleşen demo sayımları ve parmak izi, sonraki performans, SQL nesneleri, yetki ve arayüz çalışmalarına temel sağlar. Bu çalışmalar kendi kabul kanıtlarıyla değerlendirilir. [RH-005 doğrulaması](evidence/RH-005.md) · [Sentetik veri ve senaryolar](SEED_DATA.md)

AC-01 ve AC-02’nin şema ölçütleri katalog, ER modeli ve gerçek PostgreSQL testleriyle doğrulandı. Gözlemevi ekranında sunum RH-022 kapsamındadır. [RH-003 kabul kanıtı](evidence/RH-003.md)
