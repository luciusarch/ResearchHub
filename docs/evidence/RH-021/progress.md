# RH-021 aşama kanıtları

**IN_PROGRESS** · A1 tabanı `872b997038d88dfcd2f4727dd7cb8f2b7921d24a`. RH-024 bağımlılığı korunur. [Sözleşme](../../ANALYTICS.md)

## A1 · Analitik sözleşmesi ve yetkili API

PostgreSQL 18.6 üzerinde izole test veritabanında dokuz test geçti. Alembic `0030_library_runtime_contract` head ve şema fark denetimi geçti. Testler kanonik %25,00 ilerleme, 85,00 yayımlanmış skor, 42,25 kalan tutar, ağırlıklı ilerleme, 2000000000079.98 bekleyen TRY, ayrı USD ve eski oturumla üyelik kaybını doğruladı. Yönetici rolü yeni veri kapsamı sağlamadı. İlk test fixture’ları mevcut görev başlangıcı ve ekip kapasitesi kurallarına uyarlandı. [Backend](a1-backend.txt) · [İlk fixture hataları](a1-initial.txt)

26 Node testi geçti. Önceki 51 OpenAPI işlemi ve ortak şemaları birebir korunurken güncel envanter 48 ürün, 50 istemci ve 53 OpenAPI işlemine ulaştı. TypeScript ve belge denetimi geçti. Tarayıcı ürün kabulü sonraki aşamalardadır. [Node](a1-node.txt) · [OpenAPI](openapi.json) · [Envanter](endpoint-inventory.json)

## A2.1 · Özet ve proje koleksiyonu

Üç odaklı Vitest testi, korumalı özet, sunucu oranları, ayrı para birimleri, büyük tutar, boş raporlar ve sunucu ofsetini doğruladı. İlk koşuda durum etiketi hem seçenek hem grafik metninde bulundu. Test grafik açıklamasındaki terime daraltıldı. TypeScript ve Vite üretim derlemesi geçti. [Özgün çıktı](a21.txt)

## A2.2 · Doğrudan proje ve iş yükü

Korumalı proje bağlantısı, ekip ve danışman sayfaları, büyük ondalık kimlikler, erişilebilir ilerleme değerleri, geçici hata, kapsam kaybı, proje ve oturum yalıtımı ile yazım sonrası analitik yenilemesi taklit HTTP kullanan odaklı Vitest koşusunda sınandı. Önceki Mentor Merkezi, uygulama rotaları ve API istemcisi denetimleri de aynı koşuya dahil edildi. [Vitest, TypeScript ve Vite](a22.txt) · [Node sözleşme testleri](a22-node.txt)

A1 API ve PostgreSQL sözleşmesi korunur. Gerçek PostgreSQL üzerinden Chromium kabulü A3 kapsamındadır. RH-021 **IN_PROGRESS**, RH-024 bağımlılığı korunur.

Son koşuda dokuzu analitik olmak üzere 63 Vitest testi geçti. TypeScript, Vite 7.3.8 üretim derlemesi, 26 Node testi ve OpenAPI fark denetimi geçti. Bir ara koşuda ekip üyesi sorgusuna yanlış bölümden başvurulması iki testi durdurdu. Başvuru kendi bileşenine alındı ve odaklı koşu tekrar geçti. [Ara koşu hatası](a22-initial.txt)

## A3.1 · Kanonik rapor ve kapsam

A2.2 tabanı `dbb7d089c3066ac86c7673687d233e1b3f977ff4`. İzole PostgreSQL 18.6, kısıtlı TCP FastAPI ve gerçek Chromium ile üç odaklı senaryo geçti. PostgreSQL ve HTTP ağırlıklı ilerlemeyi 3 / 13 (%23,08), aritmetik proje ortalamasını %6,37 olarak verdi. Arayüz ağırlıklı sonucu gösterdi. USD ve TRY ayrı kaldı. Sıfır veya boş değerler ayrı sınandı. Üye ilerlemeyi gördü ve gizli bütçe ile başarı alanları boş kaldı. İlgili koordinatör ve danışman raporları doğrulandı. Yönetici, ilgisiz aktör ve ataması kaldırılmış üye proje okumasında `404` aldı. Doğrudan proje girişi koleksiyonu çağırmadı.

Dokuz Vitest testi geçti. Proje yetkisi kaybında farklı ofsetli iş yükü anahtarlarının temizliği doğrulandı. Katalog, iki kısıtlı LOGIN, TCP sağlık ve kimlik doğrulaması, iki analitik ucu, Alembic head ve canlı OpenAPI eşitliği geçti. [Chromium](a31/browser-results.txt) · [Katalog](a31/catalog.txt) · [TCP](a31/runtime.txt) · [OpenAPI](a31/openapi-verification.txt) · [Vitest](a31/vitest.txt)

## A3.2 · Yerel yazımlar, yenileme ve erişilebilirlik

Altı Chromium senaryosu geçti. Native görev durum yazımı `200` döndürdü. Veritabanı ve arayüz 1 / 4 (%25,00) → 2 / 4 (%50,00) ilerleme gösterdi. HTTP ekip yükü bir tamamlanan görev arttı. Genel oran 4 / 13 (%30,77) oldu. Ayrı gider onayı `200` döndürdü. Onaylanan 57,75 → 77,75 TRY, bekleyen 20,00 → 0,00 TRY, kalan 42,25 → 22,25 TRY ve kullanım %57,75 → %77,75 olarak değişti. USD kaydı aynı kaldı. Her komut bir audit olayı yazdı. İki güncelleme tam sayfa yenilemeden görüldü.

Analitik özeti, koleksiyon, proje ayrıntısı, ekip ve danışman yükü 360, 390, 768, 1024, 1280 ve 1440 pikselde sınandı. 30 taşma denetimi geçti. On odaklı axe taramasında sıfır ihlal, özetin iki taramasında birer `color-contrast` incelemesi kaydedildi. Bu ölçümler tam erişilebilirlik sertifikasyonu kapsamına girmez. Klavyeyle arama, yenileme, proje bağlantısı ve iki komut onayı çalıştı. Deney amacıyla üretilen `503` eski veriyi uyarıyla gösterdi. Gerçek yeniden okuma `200` ile uyarıyı kaldırdı.

İlk koşuda atanmamış görevin tamamlanması proje toplamını artırdı ve üye yükünü değiştirmedi. Fixture görevi etkin üyeye atayacak şekilde düzeltildi. Özet seçicisi proje kartındaki benzer değerden tam eşleşmeyle ayrıldı. [İlk hatalar](a32/initial-failures.txt) · [Tarayıcı](a32/browser-results.txt) · [Mobil özet](a32/screenshots/rh021-analytics-overview-mobile.png) · [Masaüstü proje raporu](a32/screenshots/rh021-analytics-detail-desktop.png)

## A3.3 · Çapraz platform araçları ve CI

A3.2 tabanı `832b325c9689ff0160711a3c5441a43a45cb492d`. Birleşik Linux Chromium koşusunda 33 senaryo geçti. Önceki 27 senaryo ve altı analitik senaryosu gerçek kısıtlı TCP ve PostgreSQL ile doğrulandı. Proje ve üye kimlikleri 53 bit üzerinde korundu. Tam kullanıcı kimliği üye API’sinde ve iş yükü API’sinde eşleşti. Oturum değişimi ve kapsam dışı ile eksik proje yanıtlarının eşitliği tarayıcıda sınandı. Taslak puanlar fan-out değerine katılmadı.

İlk birleşik hazırlıkta ortak fixture işlemi veritabanı hatası verdi. Proje sırası hazırlığında DDL yerine `setval` kullanıldı ve önceki sayaç geri yüklendi. Karma TCP ön kontrolü seçilen analitik hesabının kimliğine bağlandı. Büyük kimlikli üyenin zorunlu oluşturulma zamanı eksik olduğunda PostgreSQL `23502` döndürdü. Fixture alanı tamamlandı. Bu hatalar tarayıcı senaryolarından önce oluştu. [Özgün hazırlık hataları](a33/initial-failures.txt)

31 Node testi ve belge, TypeScript, sözleşme farkı ve Git kontrolleri geçti. Kayıtlı Linux ve Windows RH-020 arşivleri özgün dosyalarla doğrulandı. Yeni doğrulayıcı LF/CRLF, iki başarı işareti ve yol ayırıcısını kabul eder. Hatalı grup, test adı, yinelenen kayıt, sayısal değer ve PNG boyutu reddedilir. RH-020 grupları gerçek spec ve test kayıtlarıyla seçilir. CI, `RH021_ACCEPTANCE=1` ve tüm uygulanabilir doğrulayıcılara bağlandı. RH-011 smoke adımı, akademik durumlar ve RH-024 bağımlılığı korundu. [Birleşik Chromium](a33/browser-results.txt) · [Doğrulayıcılar](a33/browser-validation.txt) · [Node](a33/node-results.txt) · [Arşiv denetimi](a33/archived-validation.txt)

Bu aşama **IN_PROGRESS** durumunu korur. A4 tam regresyonu, teslim PR’ı ve bağımsız Windows koşusu açık.

## A4 · Son bulut regresyonu

**TESTED** · Uygulama commit’i `038c673821612cfe17b0c586c207871a36526fa8`. Toplam 587 benzersiz test geçti. İki axe kontrast işareti korundu ve SVG etiketleri elle değerlendirildi. Bağımsız Windows kabulü ile RH-024 bütünleşik kabulü açık. [Bulut kabulü](../RH-021.md) · [Windows kılavuzu](../RH-021-windows.md)

## Bağımsız Windows kapanışı

33 Chromium, 31 Node, 30 taşma kontrolü ve 10 axe taraması kaydedildi. 334/334 gözlem ve yedi metadata dosyası doğrulandı. RH-021 VERIFIED kapanış dalında kaydedildi; kapanış CI ve merge yayın kapılarıdır. RH-024 bağımlılığı korunur. [Windows kanıtı](windows/README.md)
