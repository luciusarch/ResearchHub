# RH-019 Paket A · Kontrol noktaları

## A1 · Rıza, keşif ve skor sözleşmesi

`main` = `0e0498233ba95fbd80877dbe17c3bdbc3da063fc`. PR #34 ve #35 birleşmiş. Bu SHA için 47129626034 başarılı. RH-018 VERIFIED ve başlangıç benzersiz envanteri 401.

Açık sürüm 1, yalnız kendi etkin öğrenci işlemi, sonlu veriliş/geri çekme zamanları ve örtük katılımı engelleyen NULL varsayılanlar tanımlandı. Ayrı özel ekleme geçmişi RH-010 iş olaylarını korur. Aktif lider öğrenci ve mevcut kapasite keşfi sınırlar. Özel NOLOGIN rolü ve dar şema erişimi mevcut kimlik ile çalışır. ADR-007 ağırlıkları ve 78,25 bağımsız örnek belgelendi. Bu noktada şema ve test uygulaması A2/A3’e devredildi. [Sözleşme](../../TEAM_RECOMMENDATION.md) · [Başlangıç CI](https://github.com/luciusarch/ResearchHub/actions/runs/47129626034)

## A2 · Rıza yaşam döngüsü ve yetki

`0023_recommendation_consent`, üç nullable profil alanını, korunan ekleme geçmişini ve `rh_recommend` NOLOGIN sahibiyle işlem kimliğine bağlı SQL girişlerini ekler. Tarihsel profil ve tercih düzenleme katılım sağlamıyor. PostgreSQL 18.6 üzerinde kısıtlı iki gerçek LOGIN ile sekiz rıza testi geçti. Eşzamanlı geri çekme/yeniden verme, işlem geri alması, mevcut iş audit sözleşmesi ve boş 0022↔0023 geçişi doğrulandı. Olay kaydı varken geri alma `23514` ile durdu. [Test çıktısı](consent-results.txt)

## A3 · Kanonik puan, sıralama ve regresyon

`0024_recommendation_scoring` iki STABLE INVOKER kanonik işlev ve iki dar SECURITY DEFINER geçit ekler. Doğrudan puan ve sıralama aynı lider/proje, aday ve açık rıza kapsamındadır. Dört yuva ve üç eşleşme örneği 78,25 verdi. 51 uygun adayda limit, eşitlerin kimlik sırası ve yuvarlanan puana göre sıralama sınandı. [Skor çıktısı](scoring-results.txt) · [Yetki çıktısı](authorization-results.txt)

| PostgreSQL katalog ölçüsü | 0022 | 0024 |
|---|---:|---:|
| Genel alan tabloları / sütunları | 20 / 114 | 20 / 117 |
| Genel alan kısıtları / indeksleri | 182 / 33 | 183 / 33 |
| Genel ENABLE ve FORCE RLS tabloları / politikaları | 20 / 71 | 20 / 83 |
| Özel geçmiş tablo / sütun / kısıt / indeks / politika | 0 / 0 / 0 / 0 / 0 | 1 / 5 / 10 / 1 / 1 |
| Sağlanan yönetilen roller / kanonik işlevler | 9 / 5 | 10 / 7 |
| Yerel iş prosedürleri / görünümler | 5 / 9 | 5 / 9 |

Kısıt sayımı PostgreSQL 18’in NOT NULL kayıtlarını içerir. Yeni rol kümede önceden sağlanır ve `0023` ile veri tabanı yetki alanına alınır. Hedefte iki kanonik işlev dışında dört özel yardımcı ile beş dar giriş noktası var. Yetki testi iki kısıtlı rolü gerçek LOGIN olarak açar. Katalog çıktısında kurulumun NOLOGIN varsayılanı görülür. [Katalog](catalog.txt) · [Alembic kontrolü](revision.txt)

İlk A3 koşusunda credential reader katalog denetiminin `public` ad alanına erişmeye çalıştığı görüldü. Nesne erişimi gerektirmeyen katalog sorgusuna geçildi. Genişletilen regresyon, tarihsel seed doğrulayıcısının yeni model CHECK’ini eski şemada çalıştırdığını gösterdi. Eski revizyonlara bağlı seed ve benchmark hazırlığına açık tarihsel şema seçeneği eklendi. Güncel doğrulama rıza CHECK’ini de denetler. ADR-007 incelemesinde ilk kapsamın planlama, tamamlanmış ve arşivli projelerdeki bitirilmemiş üyelikleri de saydığı bulundu. A3, mevcut yetki sahibinin dar etkin proje denetimini kullanır. Negatif ve pozitif test artık hem üyelik bitişini hem proje durumunu kapsar. Mevcut bütünlük ve yetki testlerinin katalog beklentileri yeni CHECK ve iki işlevi açıkça sayar. Eski tarayıcı kanıtı denetleyicileri özgün ve yeni revizyonu ayrı katalog beklentileriyle tanır. [Geçiş, seed ve regresyon](migration-results.txt)

Son koşuda **114 test geçti**. Bunların 19’u RH-019 ve 95’i seçilmiş önceki regresyonlar. Tek uyarı Starlette TestClient’ta httpx’in kullanım dışı kalmasına ilişkin. 402 satırlık smoke veri kümesi tarihsel revizyondan güncel revizyona aynı parmak iziyle taşındı. Güncel şemadaki demo yükleme 5.279 satırlık envanteri doğruladı. Sabit tarihli demo manifesti RH-005’in `5f76aaaa20ee506c819b96a7da24b5d4feb9652b6e8feae231806962597bd807` parmak izini korudu. Demo profilleri rıza üretmez. Beş iş audit olayı ve append-only koruması ilgili regresyonlarda geçti. [Geçiş ve nihai test sonucu](migration-results.txt)

### Yeniden çalıştırma

Önce izole Compose projesinde rol sağlama betiğini ve Alembic’i çalıştır. Sonra aşağıdaki sınırlı seçimi çalıştır. Testler ayrı PostgreSQL veritabanları oluşturur. [Kurulum ve katalog komutları](../../../database/README.md#rh-019-öneri-kataloğu)

```bash
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s \
  -p no:cacheprovider --tb=short tests/recommendations tests/schema tests/authorization \
  tests/masking_audit tests/functions tests/authentication/test_security.py \
  tests/integrity/test_migrations.py tests/seed/test_demo.py
python3 docs/tools/validate_foundation.py
git diff --check
```

401 testlik başlangıç kümesi, Playwright ve RH-011 benchmark’ı Paket A kapsamı dışında bırakıldı. RH-019 ve RH-024 bütünleşik kabulü ile yeni dalın PR CI koşusu bekliyor. [Paket B başlangıcı](../../TEAM_RECOMMENDATION.md#paket-b-başlangıcı)

## B1 · HTTP sözleşmesi ve işlem yetkisi

Yerel ve uzak dal `0c22fd8` A3’te eşleşti. Çalışma ağacı temizdi. B1–B4 için ayrı teslim kaydı bulunmadığından Paket B, depodaki devir sözleşmesinden başladı.

`0025_team_builder_reads` üç dar okuma girişini sağlar. Öğrenci kendi durumunu okur. Proje keşfi A3 kapsamının aynısını kullanır ve aday adı aynı yetkiyle çözülür. Rıza yazımları A2 komutlarını, sıralama ve tekil puan A3 işlevlerini çağırır. HTTP yanıtlarından iletişim, ham tercih ve profil geçmişi dışarıda kalır. Kapsam dışı proje ve aday aynı 404’ü alır. Yetkili projede aday yoksa 200 ve boş dizi döner.

PostgreSQL 18.6 üzerinde 4 yeni HTTP ve 3 mevcut yetki testi geçti. 78,25 skoru iki HTTP okumasında eşleşti. 0025 geri alma ve yeniden yükseltme, rıza geçmişi ve kanonik puanlamayı korudu. 37 istemci işlemi üretildi. Önceki 34 OpenAPI işlemi ve paylaşılmış şemalar birebir eşleşti. 13 Node sözleşme testi geçti. [HTTP kanıtı](http-results.txt) · [OpenAPI](openapi.json) · [İşlem envanteri](endpoint-inventory.json)

## B2.1 · Öneri katılım ayarları

Yeni yürütücüde uzak B1 ucu `985124a75bf97437a79d15c39fc55f79b48d73f1` doğrulandı. Ayarlar ekranı, öğrenci için üç nullable tercihi ve ayrı sürüm 1 rıza işlemlerini mevcut korumalı API üzerinden sunar. Her başarılı yazımdan sonra sunucudaki durum yeniden okunur. Önceki yürütücünün commit edilmemiş çalışmalarına dayanılmadı.

Odaklı `App.test.tsx` koşusunda 7 test ve TypeScript kontrolü geçti. Yeni test kesin ondalık değeri, nullable kaydı, başlangıçta işaretsiz kutuyu, tercih kaydının katılımı değiştirmemesini ve rıza/geri çekme/yeniden rıza sonrası sunucu okumalarını doğrular. Gerçek kısıtlı PostgreSQL ve Chromium kabulü B3.1 kapsamındadır.

## B2 · Proje öneri bağlamı uzantısı

`0026_team_builder_context`, etkin öğrenci liderine aday listesi boşken de yetkili proje kapasitesini ve beceri açıklarını gösteren dar okuma geçidini ekler. Eski 40 OpenAPI işlemi ve şemaları yeni üretimle birebir eşleşti. İstemciye bir işlem eklendi. İzole PostgreSQL 18.6 üzerinde 16 test geçti. Testler bağlı ve bağımsız kapasiteyi, boş aday listesini, eşik altı üyeyi, sıralamayla aynı açığı, yetki reddini ve geri almayı kapsadı.

## B2.2 · Akıllı Ekip Oluşturucu

Aktif ve görünür proje sayfaları, her proje için öneri yetkisi denetlenerek listelenir. Doğrudan proje bağlantısı aynı bağlamı kullanır. Kapasite, açık beceriler, sıralı adaylar ve dört katkı sunucudan okunur. Toplam puan yeniden hesaplanmaz. Proje çalışma alanına giden bağlantı Ekip bölümünü açar ve mevcut elle üyelik akışını kullanır. Arayüz, bu işlemin güncel öneri rızasını denetlemediğini açıklar.

33 odaklı Vitest testi, TypeScript denetimi ve Vite üretim derlemesi geçti. Yeni rota testi sayfalama, kapsam dışı proje, birebir ondalık gösterim, ayrı yuvarlanan katkılar ve Ekip bölümüne geçişi doğruladı.

## B3.0 — Kısıtlı başlangıç ve şema uyumu

4d9b5c6 imajı, izole PostgreSQL 18.6 üzerinde 0026 geçişinden sonra kısıtlı Uvicorn başlangıcında kod 3 ile çıktı. Aynı imajda gerçek `rh_app` bağlantısıyla doğrudan doğrulama, `check_recommendation_boundary` işlevinin 0026 `recommendation_project_context(bigint)` imzasını eksik envanter nedeniyle reddettiğini doğruladı. Eski tam kümeler korundu ve 0026 tam kümesi eklendi. Yeni işlev mevcut sahiplik, yürütme izni ve güvenlik özniteliği kontrollerinden geçiyor.

Yeni 0026 veritabanlarında taze FastAPI başlangıcı iki kısıtlı LOGIN ile doğrulandı. Odaklı pytest çalıştırmasında 30 test geçti. Yeni regresyonlar geçerli başlangıcı, hatalı `row_security` ayarını, uygulama rolünde eksik EXECUTE iznini ve kimlik okuyucusunda fazladan EXECUTE iznini kapsıyor. Ayrı Compose projesinde Uvicorn sağlıklı kaldı. TCP üzerinden liveness, readiness, oturum açma, `/auth/me` ve yetkili proje bağlamı HTTP 200 döndürdü. Alembic head ve şema farkı kontrolleri geçti. [Başlangıç çıktısı](b3-runtime-gate.txt)

Tarayıcı envanteri 0025 ve 0026’yı açıkça tanıyor. PostgreSQL kataloğunda 20 FORCE RLS tablosu, 83 public politika, 33 indeks, 5 yordam, 9 görünüm, 7 kanonik fonksiyon, 10 yönetilen rol ve 1 FORCE RLS özel rıza geçmişi tablosu doğrulandı. 15 Node sözleşme ve katalog testi geçti. Canlı OpenAPI, kayıtlı şemayla eşleşti ve 41 işlem içerdi. Bunların 36’sı ürün işlemi, üretilen istemcide 38 işlem var. RH-019 IN_PROGRESS. Chromium kabulü B3.1 ile başlayacak.

## B3.1 — Gerçek rıza kabulü

Chromium 156.0.8078.79, TCP üzerinden kısıtlı FastAPI ve PostgreSQL 18.6 ile çalıştı. Bir RH-019 rıza senaryosu ve dört mevcut RH-014 temel senaryosu geçti. Sentetik aday tercihler kaydedilince listelenmedi, açık sürüm 1 rızasıyla göründü, geri çekince kayboldu ve tercih değişikliği onu tekrar listelemedi. Açık yeniden rıza uygunluğu geri getirdi. Yinelenen grant profili veya geçmişi değiştirmedi. Ayrı salt okunur PostgreSQL gözlemi her aşamada profil durumunu ve özel geçmişi aynı sorgu anında okudu. Üç olayın sürümleri ve zaman damgaları API durumuyla eşleşti. Ayrı Chromium bağlamlarındaki lider ve aday profilleri birbirinden yalıtıldı. [Chromium çıktısı](b3-consent-browser-results.txt) · [Yeniden rıza ekranı](screenshots/rh019-consent-regranted.png)

## B3.2 — Kanonik öneri ve yerel üyelik

29 öneri testi ve Chromium’da 2 RH-019 ile 4 temel RH-014 senaryosu geçti. Kısıtlı PostgreSQL’de kanonik fonksiyon, HTTP doğrudan/sıralı okumaları ve arayüz, 41,25 + 16,00 + 15,00 + 6,00 = 78,25 sonucunda eşleşti. Testler kimlik sıralı eşitlikleri, 1 ve 50 sınırlarını, rızasız ve geri çekilmiş adayların elenmesini, etkin olmayan veya öğrenci olmayan adayları, üç etkin proje üyeliğini, dolu ve etkin olmayan projeleri ve yetkisiz keşfi kapsadı. HTTP alanları ve arayüzdeki aday kartı iletişim veya ham tercih verisi göstermedi. Aynı tarayıcı sayfasında liderden başka bir oturuma geçince önbellekteki puan görülmedi.

Bağlı proje kapasitesi 6 ve bağımsız proje kapasitesi 4 olarak okundu. Boş aday listesinde beceri açığı döndü. Çoklu yuvalı 0026 izdüşümü, eşik altı yeterliğin ve geçmiş üyeliğin sayılmadığı örnekte kanonik fonksiyonla 2, 1 ve sıfır açık için eşleşti. Arayüz elle üyelik sınırını açıkça gösterdi. Rıza geri çekildikten sonra ayrı yerel üyelik işlemi başarılı oldu ve tam bir `member_added` audit satırı üretti. Sonraki yeniden rızaya rağmen etkin üye önerilerden elendi. [Chromium çıktısı](b3-recommendation-browser-results.txt)

## B3.3 — Tarayıcı kanıtı

İki RH-019 Chromium senaryosu geçti. Rıza ve öneri sayfaları 360, 390, 768, 1024, 1280 ve 1440 pikselde yatay taşma göstermedi. Her iki sayfa 360 ve 1440 pikselde axe taramasından geçti. Dört taramada ihlal veya tamamlanmamış kural bulunmadı. Rıza onayı, proje ekibine geçiş ve elle üyelik onayı klavyeyle sınandı. Doğrulayıcı üç gerçek PNG’yi, test sayılarını, 0026 kataloğunu ve yapılandırılmış gözlemleri denetledi. Önceki doğrulayıcılar kendi bulut arşivlerinde geçti. CI, mevcut 18 senaryoyu ve iki RH-019 senaryosunu aynı koşuda çağıracak. [Chromium çıktısı](b3-browser-results.txt) · [Doğrulama](b3-browser-validation.txt) · [Masaüstü](screenshots/rh019-ranking-desktop.png) · [Mobil](screenshots/rh019-ranking-mobile.png)

## B4 — Bulut regresyonu ve teslim

Sabit uygulama commit’i `cca5e1f4749a7b4d4118aaaefd868926e3ec27c1` üzerinde 114 Vitest, 15 Node ve 20 Chromium testi geçti. Tek tam backend koşusunda 285 test geçti ve eski 35 ürün işlemi beklentisi nedeniyle bir test kaldı. Canlı OpenAPI’de 36 ürün ve 41 toplam işlem doğrulandı. Envanter beklentisi düzeltildikten sonra aynı yetki testi geçti. Toplam 286 backend ve 435 benzersiz test geçti. RH-011 gerçek benchmark smoke testi seçim dışındaydı. Alembic, canlı OpenAPI, kısıtlı katalog, Compose sağlık durumu, belge, TypeScript, Vite ve Git denetimleri başarılı. [Kabul raporu](../RH-019.md)

RH-019 **TESTED**. Sabit uygulama commit’i ve on dosyalık Windows arşiv envanteri belgelendi. Bağımsız Windows yürütmesi ve kapanış bekleniyor. AC-01–08 VERIFIED, AC-09 TESTED ve AC-10 PLANNED. [Windows kılavuzu](../RH-019-windows.md)

Taslak PR’ın ilk CI koşusu incelenirken öneri paketinin iş akışında yinelendiği görüldü. Mevcut RH-019 adımı, taze 0026 başlangıç testleri dahil bütün öneri paketini tek kez çalıştıracak şekilde korundu.

## Windows kapanışı

10 özgün dosya, CRC, SHA-256 ve 228 gözlem karşılaştırıldı. 15 Node ve 20 Chromium geçti. Özgün doğrulayıcının Linux başarı işareti/yol ayracı varsayımı düzeltildi; dört yeni Node regresyonu eklendi. PR #36 uygulama merge ve CI başarılı. Kapanış CI ve final main CI yayın kapısıdır. [Windows](windows/README.md)
