# Akademik kabul matrisi

Toplam azami 100 puan. Aşağıda tasarlanan uygulama ve kanıtlar yer alır. Durumlar PLANNED, IN_PROGRESS, IMPLEMENTED, TESTED, VERIFIED ve BLOCKED. Kazanılmış puan kaydedilmedi. AC-01–04 için [RH-003 katalog ve test kanıtı](evidence/RH-003.md) bulunur. AC-03/04’ün satırlar arası bütünlüğü RH-004 kapsamında bekliyor. [RH-002 altyapı doğrulaması](evidence/RH-002.md), AC-03 ve AC-10 için gerçek PostgreSQL ve web bağlantısını hazırlar. Akademik kanıtlar ilgili şema ve iş akışı görevlerinde üretilecek.

| ID / azami | Öğretim ölçütü ve uygulama / nesneler | Arayüz | Yöntem ve olumlu test | Olumsuz test | Performans kanıtı | Sunum kanıtı | Durum |
|---|---|---|---|---|---|---|---|
| AC-01 / 10 | En az 6 varlık; 20 alan tablosu | Gözlemevi | Katalog ve FK doğrula | Eksik ilişki şema sözleşmesini bozar | — | ER ve tablo envanteri | TESTED |
| AC-02 / 10 | 1NF–3NF, FD, bağımlı user_skills vb. | Gözlemevi | Beceriyi üyeden bağımsız ekle | Çelişkili başvuru fırsatını reddet | — | FD ve anomali örneği | TESTED |
| AC-03 / 10 | Anahtar, FK, işlem, kilit | Çalışma alanı ve bütçe | Lider ve projenin birlikte oluşması | Yarışta kapasite ve bütçe aşımı | — | İki bağlantılı işlem kanıtı | TESTED |
| AC-04 / 10 | ≥5 kısıt, ≥3 tür; PK/FK/UNIQUE/NOT NULL/CHECK | Form doğrulaması | Geçerli proje ve gider | Negatif tutar, NULL, tekrar ve sahipsiz FK | — | Katalog ve hatalar | TESTED |
| AC-05 / 10 | Opsiyonel indeksler, planlar | Gözlemevi | Eşdeğer çıktı, 3 ölçek ve 7 koşu | Sonuç farkı karşılaştırmayı geçersiz kılar | EXPLAIN ANALYZE BUFFERS | Önce/sonra planı | PLANNED |
| AC-06 / 10 | ≥2 CREATE PROCEDURE/CALL, 5 sp_ hedefi | Proje, başvuru, görev, bütçe | CALL ile onay ve OUT | Yetkisiz çağrı ve rollback | — | CALL ve SQLSTATE | PLANNED |
| AC-07 / 10 | ≥5 PostgreSQL görünümü, 8 v_ hedefi | Dashboard ve raporlar | Boş ve birden çok çocuk | Fan-out fixture'da çift sayım kontrolü | — | SQL sonucu ve ekran | PLANNED |
| AC-08 / 10 | ≥2 CREATE FUNCTION, 5 fn_ + sarmalayıcı planı | Bütçe, ilerleme, maske | Sınır puan ve boş bütçe | Gizli/NULL kayıt ve bozuk e-posta | — | Katalog imzası ve sınır çıktısı | PLANNED |
| AC-09 / 10 | RBAC, GRANT/REVOKE, RLS, maskeleme | Yönetim, maskeli profil | Yetkili kapsamda kısıtlı alan | Direkt tablo, farklı tenant kapsamı, PUBLIC CALL | — | Rol matrisi ve saldırı testleri | PLANNED |
| AC-10 / 10 | Gerçek PostgreSQL destekli web | Temel iş akışları | Playwright yazılan projenin yeniden okunması | Girişsiz ve kapsam dışı istek | — | Gerçek demo ve test raporu | PLANNED |
