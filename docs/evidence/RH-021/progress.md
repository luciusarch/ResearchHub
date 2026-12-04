# RH-021 aşama kanıtları

**IN_PROGRESS** · A1 tabanı `872b997038d88dfcd2f4727dd7cb8f2b7921d24a`. RH-024 bağımlılığı korunur. [Sözleşme](../../ANALYTICS.md)

## A1 · Analitik sözleşmesi ve yetkili API

PostgreSQL 18.6 üzerinde izole test veritabanında dokuz test geçti. Alembic `0030_library_runtime_contract` head ve şema fark denetimi geçti. Testler kanonik %25,00 ilerleme, 85,00 yayımlanmış skor, 42,25 kalan tutar, ağırlıklı ilerleme, 2000000000079.98 bekleyen TRY, ayrı USD ve eski oturumla üyelik kaybını doğruladı. Yönetici rolü yeni veri kapsamı sağlamadı. İlk test fixture’ları mevcut görev başlangıcı ve ekip kapasitesi kurallarına uyarlandı. [Backend](a1-backend.txt) · [İlk fixture hataları](a1-initial.txt)

26 Node testi geçti. Önceki 51 OpenAPI işlemi ve ortak şemaları birebir korunurken güncel envanter 48 ürün, 50 istemci ve 53 OpenAPI işlemine ulaştı. TypeScript ve belge denetimi geçti. Tarayıcı ürün kabulü sonraki aşamalardadır. [Node](a1-node.txt) · [OpenAPI](openapi.json) · [Envanter](endpoint-inventory.json)

## A2.1 · Özet ve proje koleksiyonu

Üç odaklı Vitest testi, korumalı özet, sunucu oranları, ayrı para birimleri, büyük tutar, boş raporlar ve sunucu ofsetini doğruladı. İlk koşuda durum etiketi hem seçenek hem grafik metninde bulundu. Test grafik açıklamasındaki terime daraltıldı. TypeScript ve Vite üretim derlemesi geçti. [Özgün çıktı](a21.txt)
