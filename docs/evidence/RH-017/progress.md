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

## E · Gerçek tarayıcı ve PostgreSQL

İlk iki koşuda fırsat seçicisinin kesin adı ile kapalı fırsatın RH-009 keşfedilebilirlik sonucu düzeltildi. Kapalı fırsatın öğrenciye 403 dönmesi `0017_authorized_commands` ile uyumlu. Kararlı tarayıcı koşusu iki 201, etkin üyelik, gerçek 409, kanonik 25 → 50, yeniden açma, geçmiş zamanını koruyan arşiv ve tek PATCH ile kayıp yanıt uzlaştırmasını doğruladı. Kabul doğrulayıcısında PNG isimleri aynı sözlük sırasıyla karşılaştırılır. [Özgün sonuçlar](browser-results.txt)

## F · İnceleme ve teslim

Bayat onayda geri okuma tamamlandığında güncel durum gösteriliyor. Mobil görüntü gerçek yığılmış görev sütunlarını kapsıyor. Son kabul kaynak commit’i `147c85ef7d51781335d1f16dda26b396f5ae417e`. 258 backend, 93 Vitest, 13 Node ve 14 Chromium, toplam 378. Görüntüleme ve belge bağlantı denetimleri tamamlandı. RH-017 TESTED. Kabul matrisi AC-01–08 VERIFIED, AC-09 TESTED ve AC-10 PLANNED. [Kabul raporu](../RH-017.md) · [Windows](../RH-017-windows.md)

## Windows kapanışı · A–C

Özgün arşiv, 20 girdi, CRC, SHA-256 ve PNG bütünlüğü incelendi. Windows 13 Node/14 Chromium, 78 RH-017 gözlemi; bulutla 143/147 tam eşleşme. Uygulama PR #32 ve main CI başarılı. Kapanış dalı yalnız belge ve özgün kanıtları içerir; CI ve merge sonrası main kabulü nihai yayın kapısıdır. [Windows kanıtı](windows/README.md)
