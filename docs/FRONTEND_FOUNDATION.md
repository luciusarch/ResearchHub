# RH-014 · Ön yüz temeli

Doğrulanan `main` tabanı `78ddf9a5b1da16bbc2cc9dfdaf5a0de36636f30c`. RH-013 uygulama PR #24 ve Windows kapanışı PR #25 birleşti. Ön yüz PostgreSQL 18.6 ve `0022_authentication_access` üzerinde doğrulanmış RH-013 sözleşmesini kullanır. Başlangıç envanteri 258 backend ve dört ön yüz testidir. [Taban CI](https://github.com/luciusarch/ResearchHub/actions/runs/46843963330) · [API sözleşmesi](CORE_API.md)

| Alan | Tasarım sözleşmesi |
|---|---|
| Yapı | React Router, tek oturum sağlayıcısı, TanStack Query, sabit same-origin API yolları ve TypeScript |
| Rotalar | Açık `/login` ve `/system-status`. Korunan `/dashboard`, `/opportunities`, `/projects`, `/projects/:projectId`, `/team-builder`, `/library`, `/mentors`, `/budgets`, `/applications`, `/analytics`, `/observatory`, `/admin`, `/settings` |
| Görsel sistem | Lacivert #102745, mavi #2563EB, marka vurgusu #0D9488, zemin #F4F7FB ve beyaz yüzey. Koyu teal metin, yerel sistem sans, 4/8 piksel aralık, 8/12/16 piksel köşe |
| Yerleşim | 248 piksel masaüstü menüsü, 72 piksel dar mod, 64 piksel üst bölüm ve doğal modal mobil menü |
| Oturum | Anonim → giriş isteği → kimlik doğrulama → doğrulanmış oturum. Hata, süre sonu ve erişilemez durumları. Yetki ve kimlik kaynağı `auth/me` |
| İzolasyon | Yalnız sayfa belleğinde bearer. Oturum nesli özel anahtarları sınırlar, logout/eski oturum iptali sorguları temizler. Sağlık sorguları herkese açık |
| İş verisi | OpenAPI’den çevrimdışı türetme, ürün bigint metni, kesin para biçimleme, İstanbul varsayımı yerine kullanıcının yerel saat bölgesi |
| Kabul | Mevcut dört sağlık testi, bileşen/istemci testleri, izole Compose gerçek Chromium, klavye, altı viewport, kontrast, ekran görüntüleri, tam regresyon |

İş modüllerinin rota kabukları sonraki görevlerin yerini gösterir. API kaynak yetkisini FastAPI ve RLS belirler. RH-014 TESTED için gerçek tarayıcı ve bulut regresyonu, VERIFIED için ayrıca Windows ve CI gerekir. AC-09 RH-025’e, AC-10 bütünleşik ürün akışlarına bağlıdır. [İzlenebilirlik](ACCEPTANCE_MATRIX.md)
