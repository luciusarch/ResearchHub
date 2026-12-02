# RH-014 · Özgün Windows tarayıcı kanıtı

Arşiv `ResearchHub-RH-014-Windows-Evidence-439330ba116c.zip`, 335.389 bayt. SHA-256 `8283c5d099269772533c287bd019220bcfc09defab287def0f8b257e358eb82a`. On dört dosya toplam 364.615 bayt. CRC, giriş türü, beklenen yol, mutlak veya üst dizine çıkan yol ve yinelenen ad denetimleri tamamlandı. Yalnız ZIP yol ayırıcıları güvenli çıkarım için dönüştürüldü. Özgün dosya boyutları ve SHA-256 değerleri aşağıda. BOM’suz UTF-8 metinlerde bir CRLF ve beş LF kaydı, sekiz PNG’de özgün görüntü baytları var. Arşiv girdileri, çıkarılan dosyalar, çalışma kopyası, Git hazırlık alanı ve commit blob’ları birebir karşılaştırıldı.

| Özgün dosya | Bayt | SHA-256 | Biçim veya boyut |
|---|---:|---|---|
| [api-contract-results.txt](api-contract-results.txt) | 65 | `cc4592b1fdd6c3df402881d94d86163d8090688f97d3bcf3fa4d1000122cdd2a` | UTF-8 / CRLF |
| [browser-results.txt](browser-results.txt) | 1689 | `0c649cc90be898076a68bf1e47ce2dff4415bf99f1ffc49b42cc108ed388fbe7` | UTF-8 / LF |
| [catalog.txt](catalog.txt) | 1446 | `0eaeac1a2513ae297e37f30befb8566486aa75f1a0ba2c8dd4393106cfd264ea` | UTF-8 / LF |
| [commit.txt](commit.txt) | 41 | `2e31a68967d99befb9156b7c7476667aa23c7c83d4b2ec2f2730c4fb4c38a7bf` | UTF-8 / LF |
| [revision.txt](revision.txt) | 70 | `73611ca2210cec46a048ebf2df62cf0a09ec3f1e88698e7f3499bb9749045fd9` | UTF-8 / LF |
| [screenshots/access-denied.png](screenshots/access-denied.png) | 44095 | `0398d3c6bd3ef01a8b15f6709d135fd50466e1a0dec3d72a16f1ee22cee02bfd` | 1440 × 900 |
| [screenshots/component-states.png](screenshots/component-states.png) | 51051 | `645b716f826bd4e50d3469f520c26e2ab200af6df687984d3e4318c4830af933` | 1440 × 900 |
| [screenshots/desktop-collapsed.png](screenshots/desktop-collapsed.png) | 53718 | `1a0725b8a15bb61259d89dc018bc103ee08a9f35ef12d86e184264b8adecbc75` | 1440 × 900 |
| [screenshots/desktop-login.png](screenshots/desktop-login.png) | 58338 | `d9e43ab4998e2092f314f184dc495b745aabd55c86fcf8e38e864bac35c63404` | 1440 × 900 |
| [screenshots/desktop-shell.png](screenshots/desktop-shell.png) | 72200 | `928c90afca5e97805ad20c6f36b112157e80f552f54889c367be7844da22c2ef` | 1440 × 900 |
| [screenshots/mobile-drawer.png](screenshots/mobile-drawer.png) | 34925 | `55661f390c9f8d7245d5cb5d9cfda643e7a0643bcb45fe7a8c7f74463729161d` | 390 × 844 |
| [screenshots/mobile-login.png](screenshots/mobile-login.png) | 18790 | `7f4c92bc6f910fdd9b567f6891bea04131d38289020c69e434901d0c7f918508` | 390 × 844 |
| [screenshots/mobile-shell.png](screenshots/mobile-shell.png) | 28143 | `73086d801e03924278f75f8aa2bff66c74f543314ddd71055d9481c04efcaa36` | 390 × 844 |
| [services.txt](services.txt) | 44 | `326ab6542c603fd935bc9149434accec833c6c335a985f6982ab876865ae3a9a` | UTF-8 / LF |

## Commit ve CI kaynağı

Özgün Windows deneyi uygulama kabul commit’i `ad61e9de407260bf0b888ca2ea80c926bb698307` üzerinde çalıştı. Son uygulama teslimi `b1a054d37ebb7de4dbb60f69319357bd6194f38d`, PR #26 birleşimi ve kapanışın doğrulanan `main` tabanı `451b79f3f746697cc8e043430567d020e030679e`. Kabul ve son teslim arasındaki değişiklikler belge, kanıt ve CI kapsamındadır. Uygulama kaynakları, Playwright ve çalıştırıcı kaynakları ile paket kilitleri eşleşti. [Özgün commit kaydı](commit.txt) · [Uygulama PR #26](https://github.com/luciusarch/ResearchHub/pull/26)

| GitHub Actions | Olay | development işi | RH-014 tarayıcı adımı |
|---|---|---|---|
| [46855133471](https://github.com/luciusarch/ResearchHub/actions/runs/46855133471) | PR #26 | `143369614046`, başarılı | 22, başarılı |
| [46856575540](https://github.com/luciusarch/ResearchHub/actions/runs/46856575540) | Birleşim sonrası `main` push | `143374601244`, başarılı | 22, başarılı |
| [46884905527](https://github.com/luciusarch/ResearchHub/actions/runs/46884905527) | Kapanış PR #27, `162d979` | `143473377208`, başarılı | 23, başarılı |

Kapanış koşusunda yeni LF/CRLF ve semantik drift adımı 22 başarılı. Sonuçlar GitHub Actions iş ve adım metadata’sından doğrulandı. Sürüm ve sürelerin kaynağı özgün tarayıcı çıktılarıdır.

## Gerçek tarayıcı karşılaştırması

Windows Chromium **159.0.8154.6**, tek worker, **4 geçti, 12,4 sn**. Bulut Chromium **156.0.8078.79**, **4 geçti, 11,7 sn**. Playwright yapılandırması varsayılan olarak kendi kurduğu Chromium’u kullanır. `RH014_CHROMIUM` yürütülebilir dosya yolunu belirtebilir. Bulut kabulünde mevcut sistem Chromium’u kullanıldı. Süreler farklı ortam ve yürütülebilir dosyaların ölçümleridir. Windows kapsamı dört odaklı tarayıcı testidir. [Windows tarayıcı çıktısı](browser-results.txt) · [Bulut tarayıcı çıktısı](../browser-results.txt) · [Playwright yapılandırması](../../../../frontend/playwright.config.ts)

| İşaret | Adet | Bulut karşılaştırması |
|---|---:|---|
| `RH014_A11Y` | 4 | Eşleşti |
| `RH014_RESPONSIVE` | 6 | Eşleşti |
| `RH014_BROWSER` | 2 | Bir kayıt eşleşti. Diğerinde yalnız `chromium` sürümü farklı |
| `RH014_AUTH` | 1 | Eşleşti |
| `RH014_SESSION` | 1 | Eşleşti |
| `RH014_SECURITY` | 1 | Eşleşti |
| `RH014_API` | 1 | Satır sonu dönüşümüyle eşleşti |

On beş tarayıcı kaydının 14’ü karşılaştırma kopyasında aynı. API ile toplam 16 kayıt var. API gözlemi `operations=31 products=29 auth=2 protected=30 drift=0`. Backend OpenAPI toplamı 34 işlem. İlk Windows denemesinde `core.autocrlf=true` ve `i/lf w/crlf` nedeniyle bayt karşılaştırması durdu. Denetim durunca rehberin marker adımı da `Missing OpenAPI evidence` verdi. İlk hata ve yerel üretim önerisinin kaynağı sorun giderme görüşmesi. Arşiv başarılı marker’ı ve uygulama kabul commit’ini içeriyor. Bağımsız CRLF deneyi kapanış sırasında yapıldı. [Windows API kaydı](api-contract-results.txt) · [Bulut API kaydı](../api-contract-results.txt) · [Kapanış regresyonu](../contract-closure-results.txt) · [API sözleşmesi](../../../FRONTEND_FOUNDATION.md)

Klavye girişi ve `auth/me` 200, öğrenci yönetim reddi, yönetici kabuğu, çıkış ve yenilemede girişe dönüş kaydedildi. Pasifleştirilen sentetik hesap gerçek 401 aldı, özel kabuk temizlendi ve güvenli Türkçe bildirim gösterildi. Sınanan tarayıcı bağlamında çerez, localStorage, sessionStorage ve IndexedDB sayıları sıfır. Geçmiş kayıtlarında bearer izi görülmedi. Bu gözlem sınanan oturum akışına aittir. [Oturum ve depolama kayıtları](browser-results.txt)

360, 390, 768, 1024, 1280 ve 1440 px’de sayfanın kaydırma genişliği ölçülen viewport genişliğine eşitti. Yerel modal, Escape, dış alana tıklama, odak dönüşü, rota değişimiyle kapanma, azaltılmış hareket ve kompakt giriş başlığı geçti. Sağlık vekili HTTP 200 döndürdü. [Windows duyarlı yerleşim kayıtları](browser-results.txt)

## Erişilebilirlik ve özgün PNG incelemesi

Dört axe taramasında sıfır otomatik ihlal ve 70 geçen kural gözlemi var. Bu toplam taramaların kural sayılarının toplamıdır. Masaüstü giriş, masaüstü kabuk ve mobil girişte birer `color-contrast` inceleme notu açık. Mobil modal taramasında açık inceleme yok. Bulut sRGB ölçümleri beyaz/mavi 5,17:1, koyu teal/beyaz 6,38:1, marka teal/beyaz 3,74:1, soluk metin/zemin 5,53:1, menü metni/lacivert 11,66:1 ve etkin menü 8,73:1. Bu oranlar mevcut bulut ölçümleridir. Ekran okuyucu ve diğer tarayıcı motorları ayrı doğrulama kapsamındadır. [Windows axe satırları](browser-results.txt) · [Bulut kontrast ölçümleri](../accessibility-results.txt)

Sekiz PNG’nin tamamı çözümlendi ve görsel olarak incelendi. Masaüstünde giriş formu, açık ve dar menü, ayarlarda kimlik doğrulama geri bildirimi ve kapsam reddi ayrı görüntülerde doğrulandı. Mobilde giriş ve çalışma alanı etiketleri okunuyor, menünün kapatma odağı görünür. Bu görüntülerde belirgin taşma, kırpılma veya örtüşme görülmedi. Mobil girişte marka başlığı ile form arasındaki geniş boşluk isteğe bağlı bir tasarım iyileştirmesi olarak ele alınabilir. Giriş alanları boş ve görünen ad sentetik. Örnek e-posta yazısı form yer tutucusudur. [Masaüstü giriş](screenshots/desktop-login.png) · [Mobil giriş](screenshots/mobile-login.png) · [Mobil odak](screenshots/mobile-drawer.png)

## Veritabanı, servis ve mahremiyet

Windows ve bulut katalogları eşleşti. PostgreSQL 18.6, dokuz yönetilen rol ve sıfır rol üyeliği. Yalnız `rh_app` ve `rh_credential_reader` LOGIN. Yönetilen rollerde SUPERUSER, BYPASSRLS, INHERIT, CREATEDB, CREATEROLE ve REPLICATION kapalı. `rh_login.lookup_credential(text)`, NOLOGIN `rh_credential_owner` sahipli SECURITY DEFINER. `search_path=pg_catalog, pg_temp`, `row_security=on`, PUBLIC EXECUTE kapalı. Sahip dört sütun için devredilemez SELECT yetkisine sahip. 20 ENABLE/FORCE RLS tablosu, 71 politika, 33 indeks, beş iş prosedürü, dokuz görünüm ve beş kanonik işlev. Alembic `0022_authentication_access (head)` ve drift sonucu `No new upgrade operations detected.` Sağlık dosyası backend, DB ve frontend için üç `healthy` satırı içerir. İzole proje ve port yapılandırması çalıştırıcı ile kılavuzda tanımlanır. [Windows katalog](catalog.txt) · [Bulut katalog](../catalog.txt) · [Alembic](revision.txt) · [Servisler](services.txt) · [Çalıştırıcı](../../../../frontend/scripts/browser-runtime.mjs)

Özgün metinler ve hazırlanan değişiklikler bilinen parola, anahtar, bearer, hash, bağlantı dizesi, kişisel temas ve özel fixture örüntüleriyle tarandı. PNG yapısında metin veya EXIF alanı görülmedi. Özgün dosya envanteri yalnız özetler ve PNG’lerden oluşur. Görsel ve örüntü tabanlı kontroller gözlenen içerikle sınırlıdır. `password_hash` katalog sütun adıdır. [RH-014 kabul özeti](../../RH-014.md)
