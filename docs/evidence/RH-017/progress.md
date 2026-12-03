# RH-017 · Kontrol noktaları

## A · Taban ve sözleşme

Uzak main `ef0063f3483baaad3d58a2a7e67067c2dee3c702`, birleşen RH-016 PR #30 ve #31. Taban 349 benzersiz test. [Doğrulanan main CI](https://github.com/luciusarch/ResearchHub/actions/runs/46947182673)

Proje oluşturma, üye ekleme ve görev durumu mevcut üç native CALL üzerinden. Yeni proje planlama durumunda doğar. Yalnız zaten etkin ilişkilere sahip ayrı sentetik projeler ekip ve görev yazımında kullanılacak. Proje/üye/kilometre taşı/beceri/iş yükü ofsetli, Kanban sunucu imzalı opak imleçli. Yetkili kanonik ilerleme görünür görev listesinden ayrı. [Ürün API](../../CORE_API.md) · [Yordamlar](../../STORED_PROCEDURES.md) · [Satır yetkisi](../../AUTHORIZATION.md)

## B · Projeler ve oluşturma

Başlık/durum filtreleri, sunucu ofseti, kanonik ayrıntı yolu ve yetkili proje başlığı bağlantıları bağlandı. Öğrenci/koordinatör için iki oluşturma türü, yerel saati RFC 3339’a dönüştürme, onay, eşzamanlı gönderim engeli ve 201 sonrası proje/liderlik okuması eklendi. Belirsiz sonuçta yepyeni kimlik varsayılmıyor. Yetkili ilerleme ayrı görünümden. TypeScript başarılı.

## C · Ekip ve proje raporları

Aktif ekip, kilometre taşları, beceriler ve iş yükü yetkili sayfalardan okunuyor. Bilinen öğrenci kimliğiyle onaylı, tek uçuşlu native üye ekleme ve en çok üç sayfalık kayıt okuması eklendi. Kapsam ve kapasite tahmini üretilmiyor. Kendi güvenli hesap kimliği ayarlarda görülebiliyor. TypeScript ve ayrı PostgreSQL’de 258 backend regresyonu geçti.

## D · Kanban ve istemci regresyonu

Dört etkin sütun ve ayrı geçmiş görünümü. Sunucu imleci sütun ve filtre kapsamına bağlı; her sütun 12'şer görev ve en çok beş sayfa yükler. Filtre ile yerel yazım sonrasında imleç zinciri baştan başlar. Kanonik ilerleme ayrı kalır. PostgreSQL geçiş matrisi istemcide yalnızca düğme seçeneklerini belirler; onay gerçek `expected_status` değerini gönderir. Başarılı, çakışan ve belirsiz yazımlar yetkili okumayla ele alınır.

İncelemede aday kimliğinin tarayıcı `maxlength` ile kesilerek başka geçerli bir kimliğe dönüşebilmesi ve taşınan görev kartı kaldırıldığında klavye odağının kaybolması düzeltildi. RH-014 derin bağlantı testi yer tutucu yerine gerçek ayrıntı başlığını ve oturum açılmadan önce özel isteğin yapılmadığını sınayacak şekilde korundu.
