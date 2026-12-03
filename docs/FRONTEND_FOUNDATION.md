# RH-014 · Ön yüz temeli

Doğrulanan `main` tabanı `78ddf9a5b1da16bbc2cc9dfdaf5a0de36636f30c`. RH-013 uygulama PR #24 ve Windows kapanışı PR #25 birleşti. Ön yüz PostgreSQL 18.6 ve `0022_authentication_access` üzerinde doğrulanmış RH-013 sözleşmesini kullanır. Başlangıç envanteri 258 backend ve dört ön yüz testidir. [Taban CI](https://github.com/luciusarch/ResearchHub/actions/runs/46843963330) · [API sözleşmesi](CORE_API.md)

| Alan | Tasarım sözleşmesi |
|---|---|
| Yapı | React Router, tek oturum sağlayıcısı, TanStack Query, sabit same-origin API yolları ve TypeScript |
| Rotalar | Açık `/login` ve `/system-status`. Korunan `/dashboard`, `/opportunities`, `/projects`, `/projects/:projectId`, `/team-builder`, `/library`, `/mentors`, `/budgets`, `/applications`, `/analytics`, `/observatory`, `/admin`, `/settings` |
| Görsel sistem | Lacivert #102745, mavi #2563EB, marka vurgusu #0D9488, zemin #F4F7FB ve beyaz yüzey. Koyu teal metin, yerel sistem sans, Tailwind 4 piksel aralık birimi ile 8/16/24/32 piksel ana yerleşim aralıkları, 8/12/16 piksel köşe |
| Yerleşim | 248 piksel masaüstü menüsü, 72 piksel dar mod, 64 piksel üst bölüm ve doğal modal mobil menü |
| Oturum | Anonim → giriş isteği → kimlik doğrulama → doğrulanmış oturum. Hata, süre sonu ve erişilemez durumları. Yetki ve kimlik kaynağı `auth/me` |
| İzolasyon | Yalnız sayfa belleğinde bearer. Oturum nesli özel anahtarları sınırlar, logout/eski oturum iptali sorguları temizler. Sağlık sorguları herkese açık |
| İş verisi | OpenAPI’den çevrimdışı türetme, ürün bigint metni, kesin para biçimleme, İstanbul varsayımı yerine kullanıcının yerel saat bölgesi |
| Kabul | Mevcut dört sağlık testi, bileşen/istemci testleri, izole Compose gerçek Chromium, klavye, altı viewport, kontrast, ekran görüntüleri, tam regresyon |

İş modüllerinin rota kabukları sonraki görevlerin yerini gösterir. API kaynak yetkisini FastAPI ve RLS belirler. RH-014 TESTED için gerçek tarayıcı ve bulut regresyonu, VERIFIED için ayrıca Windows ve CI gerekir. AC-09 RH-025’e, AC-10 bütünleşik ürün akışlarına bağlıdır. [İzlenebilirlik](ACCEPTANCE_MATRIX.md)

## Uygulama sınırları

`src/app` yönlendirme ve QueryClient’ı, `src/auth` tek oturum deposunu, `src/api` HTTP ve OpenAPI sözleşmesini, `src/routes` menü/rota yetkisini, `src/components` kontrol ve yerleşimleri, `src/i18n` Türkçe etiketleri barındırır. Açık sistem sağlığı RH-002’nin iki sorgusunu kullanır. Gösterge paneli doğrulanmış ad ve ayarlar/sağlık bağlantılarını içerir. Planlanan modüller kendi durumunu açıkça gösterir. Gözlemevi, ekip önerisi, yönetim ve diğer iş ekranları ilgili ileriki görevlerde tamamlanır.

Ana kayıt `navigation.ts`. Yönetim bağlantısı ve kabuğu yalnız `admin` rolüyle görünür. Diğer global rol etiketlerinden nesne erişimi türetilmez. Danışmanlık, üyelik, liderlik ve koordinasyon FastAPI ile RLS’nin güncel ilişkilerine bağlıdır. Mobil navigasyon doğal modal iletişim kutusuyla arka planı devre dışı bırakır. Escape veya dış alana tıklama odağı tetikleyiciye döndürür. Ana içeriğe geçiş, görünür odak, üst konum ve dar menüde erişilebilir adlar vardır.

Uygulanan ortak bileşenler Button, IconButton, Input, PasswordInput, FormField, Card, Badge, Alert, PageHeader, DataState, gezinme modalı ve kullanıcı açıklığıdır. Düğmeler primary, secondary, outline, ghost ve destructive görünümleri ile native disabled ve pending durumlarını sağlar. Veri durumu yükleme, boş, hata ve erişim reddini metinle belirtir. Tarih ve para biçimleme `tr-TR` kullanır. Dil bilgisi statik Türkçe. Tam çeviri, tablo, sayfalama denetimleri ve koyu tema ilgili ekran görevlerinde değerlendirilir.

## Kimlik, önbellek ve ağ

Giriş formu parolanın boşluklarını korur, gönderimde alanı temizler ve eşzamanlı ikinci gönderimi engeller. Girişten sonra access token ve `expires_in` doğrulanır. `auth/me` güvenli tamsayı kimliğini, aktifliği, görünen adı ve mevcut rol kodlarını doğrular. Eski kimlik alanı JavaScript’in güvenli tamsayı sınırını aşarsa oturum kurulmaz. Rol yetkisi `auth/me` verisine dayanır. Ayarlar bu kaydı yeniden doğrulayabilir.

Bearer yalnız Session nesnesinin belleğindedir. Sayfa yenilemesi yeni giriş gerektirir. İşlem ömrü giriş isteğinden ölçülür, focus/visibility/pageshow ve korumalı istekler geçen süreyi denetler. Güncel oturumun HTTP 401 yanıtı oturumu geçersiz kılar. 403 ve 404 ilgili kaynak hatası olarak kalır. Logout istemci kimliğini bırakır, veritabanı tarafındaki stateless bearer ömrü kendi sınırıyla sürer.

Özel sorgu anahtarı `['private', nesil, işlem, girdi]`. Çıkış veya rol değişimi eski neslin isteklerini iptal eder, sorgularını ve mutasyon önbelleğini temizler. Eski yanıtın 200 veya 401 olması yeni oturumu etkilemez. Sağlık anahtarları farklı ve herkese açık. Bağlantı, zaman aşımı ve bağımlılık sorununda GET bir kez tekrar denenebilir. Komutlarda otomatik tekrar kapalı. Görev ve gider geçersizleştirme yardımcıları ilgili koleksiyon, ayrıntı ve özetleri aynı nesil içinde yeniler.

Ürün istekleri sabit `/api/v1` yolları, aynı origin, `no-store`, çerez gönderimi kapalı ve yönlendirme reddiyle çalışır. Ayrı `VITE_API_BASE_URL` yalnız açık sağlık isteklerinin operatör ayarıdır. Kabul edilen biçim kullanıcı bilgisi, yol, sorgu veya fragment taşımayan HTTP(S) origin’idir. Korumalı uygulama trafiği Vite veya dağıtım vekilinin aynı origin yönlendirmesini kullanır. [Kimlik sözleşmesi](AUTHENTICATION.md) · [Ürün API](CORE_API.md)

## Sözleşme üretimi ve kesin biçimler

`npm --prefix frontend run contract:generate` depodaki RH-013 OpenAPI ve işlem envanterinden çevrimdışı TypeScript tiplerini ve doğrulayıcı şemaları kanonik LF ile türetir. `npm --prefix frontend run contract:check` diskteki CRLF dizilerini karşılaştırma için LF olarak ele alır. Girdi dosyasını yazmadan diğer tüm içeriği tam karşılaştırır. `generated.ts` çekiminde yerel Git özniteliği LF seçer. `npm --prefix frontend run contract:test` gerçek süreç çıkışlarını, değişiklik reddini ve girdi baytlarını sınar. 29 ürün ve iki kimlik işlemi için yöntem, yol, sorgu, gövde, başarı durumu ve yanıt biçimi sözleşmeye bağlıdır. İstemci, dönen nesneleri şema alanları ve türleriyle doğrular. HTTP hata gövdelerinden yalnız tanınan kodlar kullanılır, metinler yerel güvenli karşılıklardan gelir. [Çapraz platform doğrulaması](evidence/RH-014/contract-closure-results.txt)

Ürün ID’leri başında sıfır olmayan pozitif PostgreSQL bigint metnidir ve sayı tipine çevrilmeden sınanır. Para birimi biçimleyicisi tamsayıyı BigInt ve Intl ile, kesri özgün iki hane ile biçimler. `2000000000079.98` → `₺2.000.000.000.079,98`. Sıfır ve eksik değer farklı gösterilir. Tarihler yalnız açık ofset veya Z içeren değerlerden kullanıcının yerel saatine çevrilir. Yeni tarih girdileri açık UTC damgası üretir. Bütçe ve ilerleme için yetkili sunucu görünümü doğruluk kaynağıdır. [Bütçe kararı](architecture/ADR-001.md) · [Sayfalama kararı](architecture/ADR-010.md)

RH-015 ana paneli ayrı yüklenen rota parçasıdır. QueryClient paylaşılır. Panel anahtarı nesil ve işlem ön ekini korur, ayrıca güvenli terminal yanıt türünü ayırır. Para seçimi nesille sıfırlanır. [Canlı panel sorguları](DASHBOARD.md)

RH-016, dört korumalı liste ve ayrıntı rotasında ortak nesil anahtarları, tembel yükleme, güvenli kayıt geri dönüşü ve yazım sonucu mutabakatını kullanır. [Sözleşme](OPPORTUNITIES_APPLICATIONS.md)

RH-017 çalışma alanı aynı tembel rota yüklemesini ve oturum nesli sınırını kullanır. Yalnız ilgili proje, görev ve Dashboard anahtarları yenilenir. Yazımlar istemci tarafından otomatik tekrarlanmaz. Eski hesaptan kalan sonuç, yeni hesapta durum veya navigasyon değiştiremez. [Çalışma alanı](PROJECT_WORKSPACE.md)

RH-018 tembel `/budgets` ve kanonik proje ayrıntı rotasını ekler. Oturum nesli, yetkili sahiplik, gerçek commit geri okuması ve kesin BigInt tutarlar korunur. [Bütçe Yönetimi](BUDGET_MANAGEMENT.md)
