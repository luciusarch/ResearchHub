# RH-017 · Kontrol noktaları

## A · Taban ve sözleşme

Uzak main `ef0063f3483baaad3d58a2a7e67067c2dee3c702`, birleşen RH-016 PR #30 ve #31. Taban 349 benzersiz test. [Doğrulanan main CI](https://github.com/luciusarch/ResearchHub/actions/runs/46947182673)

Proje oluşturma, üye ekleme ve görev durumu mevcut üç native CALL üzerinden. Yeni proje planlama durumunda doğar. Yalnız zaten etkin ilişkilere sahip ayrı sentetik projeler ekip ve görev yazımında kullanılacak. Proje/üye/kilometre taşı/beceri/iş yükü ofsetli, Kanban sunucu imzalı opak imleçli. Yetkili kanonik ilerleme görünür görev listesinden ayrı. [Ürün API](../../CORE_API.md) · [Yordamlar](../../STORED_PROCEDURES.md) · [Satır yetkisi](../../AUTHORIZATION.md)

## B · Projeler ve oluşturma

Başlık/durum filtreleri, sunucu ofseti, kanonik ayrıntı yolu ve yetkili proje başlığı bağlantıları bağlandı. Öğrenci/koordinatör için iki oluşturma türü, yerel saati RFC 3339’a dönüştürme, onay, eşzamanlı gönderim engeli ve 201 sonrası proje/liderlik okuması eklendi. Belirsiz sonuçta yepyeni kimlik varsayılmıyor. Yetkili ilerleme ayrı görünümden. TypeScript başarılı.

## C · Ekip ve proje raporları

Aktif ekip, kilometre taşları, beceriler ve iş yükü yetkili sayfalardan okunuyor. Bilinen öğrenci kimliğiyle onaylı, tek uçuşlu native üye ekleme ve en çok üç sayfalık kayıt okuması eklendi. Kapsam ve kapasite tahmini üretilmiyor. Kendi güvenli hesap kimliği ayarlarda görülebiliyor. TypeScript ve ayrı PostgreSQL’de 258 backend regresyonu geçti.
