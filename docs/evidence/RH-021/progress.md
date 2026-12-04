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
