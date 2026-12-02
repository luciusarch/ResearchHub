# RH-014 · Kontrol noktaları

| Nokta | Durum |
|---|---|
| A | `78ddf9a` tabanı, birleşen PR #24/#25 ve başarılı 46843963330 doğrulandı. Sağlık sayfası ve 29 ürün işlevi incelendi. Rota, görsel dil, oturum ve önbellek sözleşmesi kaydedildi. |
| B–F | Uygulama ve kabul bekliyor. |

A aşamasında yeni test çalıştırılmadı. Sonraki aşama tasarım sistemi ve kabuk. [Tasarım sözleşmesi](../../FRONTEND_FOUNDATION.md)

## B · Kabuk ve bileşenler

Lacivert yan menü, dar mod, yerel modal gezinme, üst bağlam ve kullanıcı açıklığı eklendi. Ortak kontroller ve veri durumları Türkçe etiketli. Dört özgün sağlık testi ve üç yeni bileşen testi geçti. TypeScript başarılı. Gerçek oturumla bağlantı ve tarayıcı kabulü sonraki aşamalarda. [Tasarım sözleşmesi](../../FRONTEND_FOUNDATION.md)

## C · Kimlik ve korunan yönlendirme

Giriş ve öz kimlik işlemleri, yalnız bellek oturumu, süre sonu, 401, güvenli dönüş yolu ve role göre menü eklendi. Türkçe giriş/hesap sayfaları ve herkese açık sistem durumu var. 22 ön yüz testi ve TypeScript geçti. Tarayıcı ve gerçek kısıtlı Compose kabulü E aşamasında.

## D · İstemci sözleşmesi ve izolasyon

Çevrimdışı OpenAPI üretimi 29 ürün ve iki kimlik işlemi ile 30 bearer sözleşmesini doğruladı. 33 Vitest geçti. Aynı origin, eski 200/401 yanıtları, bekleyen isteğin iptali, güncel rol değişimi, bigint, Decimal metin ve mutasyon tekrar politikası sınandı. PostgreSQL’de rol hazırlığı sonrasında seri 258 backend testi geçti. İlk çalıştırmanın eksik rol hazırlığı izole test kurulumuna aitti.

## E · Chromium ve kritik inceleme

İzole Compose, kısıtlı PostgreSQL LOGIN, head/drift ve üç servis sağlığı doğrulandı. Chromium 156.0.8078.79 üzerinde dört test 11,7 sn’de geçti. Altı genişlikte yatay taşma yok. Axe hesap düğmesi adlandırma hatası doğal düğme metniyle giderildi. Mobil giriş başlığı görsel inceleme sonrası içerik yüksekliğine bağlandı. Dört axe taramasında sıfır ihlal, üç otomatik kontrast inceleme notu. Son Vitest 35 geçti. [Tarayıcı](browser-results.txt) · [Erişilebilirlik](accessibility-results.txt)

## F · Regresyon ve teslim

258 backend, 35 Vitest ve dört Chromium ile 297 benzersiz test. Beş ayrı kanıt türü, sekiz gerçek PNG, revizyon ve katalog arşivlendi. Windows kılavuzu E uygulama commit’ine sabit. CI iş akışı kilitli Chromium ile izole çalışma zamanı kuruyor. RH-014 TESTED, Windows kapanışı açık. [Test toplamı](test-summary.txt) · [Kılavuz](../RH-014-windows.md)

## Windows kapanışı A · Arşiv ve kaynak

PR #26 birleşimi `451b79f` doğrulandı. Uygulama kabulü `ad61e9d` ile son teslim `b1a054d` arasındaki fark belge, kanıt ve CI. 14 özgün dosya SHA-256, CRC, boyut, PNG çözümleme ve özgün satır sonlarıyla doğrulandı. Windows dört test, 12,4 sn. 15 tarayıcı kaydında tek fark Chromium sürümü. 46855133471 ve 46856575540 iş ve tarayıcı adımı başarılı. Ayrı kopyada eski LF/CRLF/LF denetim çıkışları 0/1/0 ile hata yeniden üretildi. [Windows arşivi](windows/README.md)

## Windows kapanışı B · CRLF düzeltmesi

`--check` yalnız CRLF’yi karşılaştırma girdisinde LF olarak ele alıyor. `generated.ts` için yerel Git özniteliği LF. Geçici `core.autocrlf=true` checkout kanonik LF çıkardı. Alan, tip, enum, işlem, metadata, boşluk, sonda içerik ve kaynak envanter değişikliği reddediliyor. Node ile 11 yeni test geçti. CI’da açık bir sözleşme adımı eklendi. [Komut ve sonuç kaydı](contract-closure-results.txt)
