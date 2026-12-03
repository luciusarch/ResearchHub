# RH-018 · Kontrol noktaları

## A · Finans sözleşmesi ve taban

`main` gerçekten `729fe70a46c3f09db175cd1cfafc81f0ff43a8a5`. Uygulama PR #32 (`4bba91a8ccbb1c00a138b2dda55db8b0a3ac7e90`) ve Windows kapanışı PR #33 birleşmiş. 47099585092 koşusu bu main commit’i için başarılı. RH-017 VERIFIED. Başlangıç envanteri 258 backend, 93 Vitest, 13 Node ve 14 Chromium, toplam 378. [Main CI](https://github.com/luciusarch/ResearchHub/actions/runs/47099585092) · [Önceki Windows kanıtı](../RH-017/windows/README.md)

`/budgets` yetkili proje sayfasından seçim sunacak. `/budgets/:projectId` kanonik bigint kimliğiyle tam bütçe görünümünü ve bağımsız RLS gider koleksiyonunu açacak. 404 için aynı güvenli metin kullanılacak. Gider tablosundan hesap türetilmeyecek. Paralar iki kesirli metin ve BigInt, grafik oranı sınırlı sayısal geometri. Harcamalar kendi bütçe para biriminde.

Yazım, koordinatör rolü ve bağlı fırsatın yetkili sahiplik okuması ile hazırlanacak. Yerel `sp_approve_expense` sahiplik, öz-onay, durum ve kapasiteyi denetler. Kilit sırası fırsat, bütçe, gider. Başarılı, çakışan ve belirsiz sonuçlarda gerçek yetkili geri okuma olacak. Ayrı sentetik ilişkiler önceki 14 browser testinin kapsamını koruyacak. Bütçe kilidini kontrol eden izole gözlem ve gerçek iki HTTP isteği eşzamanlılık kanıtını sağlayacak. [Ürün API](../../CORE_API.md) · [Yetki](../../AUTHORIZATION.md) · [Yordam](../../STORED_PROCEDURES.md)

A sonu. Ekran, yazım, yeni testler ve PostgreSQL kabulü bekliyor.

## B · Bütçe Yönetimi ve yetkili okumalar

Kanonik proje kimliği, tembel rotalar, sayfalı proje seçimi, gerçek bütçe özeti ve sunucu gider filtreleri eklendi. BigInt tutarlılık denetimi tahsis, onay, kalan ve kullanım oranını doğruluyor. Bekleyen toplam ayrı gösteriliyor. Sıfır tahsis ve erişilemeyen proje durumları ayrıldı. Dashboard ve yetkili çalışma alanından bağlantılar eklendi. TypeScript ve `git diff --check` geçti. Yerel onay ve geri okuma C kapsamında.

## C · Yerel onay ve geri okuma

Onaydan önce bağlı fırsatın sahiplik kapsamı, yetkili gider satırı ve bütçe yeniden okunuyor. Klavye onayı gider kimliği ile tutarı ve BigInt tahmini gösteriyor. Yerel komut boş JSON gövdesiyle bir defa gönderiliyor. Başarılı işlem, çakışma ve belirsiz yanıt güncel kayıttan ayrıldı. Yetki reddi önceki tutarları gizliyor. İlgili proje, gider, bütçe ve Dashboard sorguları oturum nesli altında yenileniyor. TypeScript ve diff denetimi geçti. Odaklı güvenlik testleri D, PostgreSQL kanıtı E kapsamında.

## D · Bileşen testleri ve doğruluk incelemesi

19 yeni Vitest testi ve önceki 93 test geçti. Denetimler BigInt oranı ve USD/TRY ayrımı, kesin kimlik, uyumsuz gider para birimi, sahiplik ve bağımsız proje, üç sayfalık mutabakat sınırı, eski nesil ve bilinen 200 sonrası okuma hatasını kapsıyor. Ayrı bir test işlem anındaki bakiyenin daha sonra okunan bütçeyi ezmediğini doğruladı. Testlerde Türkçe “İ” eşleşmesi, ortak yeniden deneme düğmesinin adı ve ayrıştırılmış oturum tipleri düzeltildi. TypeScript ve odaklı 19 test temiz. Tarayıcı ve PostgreSQL kabulü E kapsamında.

## E · Gerçek tarayıcı kabul kaynakları

Dört yeni senaryo iki finans grubunda çalışıyor. Önceki 14 Chromium testi korunurken her grubun ayrı API ömrü giriş kotasını koruyor. Veri hazırlama ilk denemede `rh004_opportunity_status` ile kapalı fırsat eklemesini reddetti. Fixture artık fırsatı açık oluşturup aynı hazırlık işleminde kapatıyor. Böylece geçmiş kabulün açık fırsat sayısı korunuyor. Kaynaklar sürümlendi. PostgreSQL, gerçek HTTP, Chromium çıktıları ve görüntüler son başarılı koşudan sonra kaydedilecek.

## E · İnceleme düzeltmeleri ve odaklı doğrulama

Tarayıcı liste senaryosu durum metninde hem seçenek hem rozeti eşleştirdi. Arama gerçek gider listesine sınırlandı. Görsel inceleme yerel Chromium kullanım çubuğunun tema rengine uymadığını gösterdi. Semantik `progress` denetimi tema renkleriyle biçimlendirildi. Kanonik ondalık denetimi başında gereksiz sıfır bulunan metni reddediyor. Sentetik gider kategorileri rol veya talep eden kimliği ima etmeyen başlıklar kullanıyor.

Kısıtlı PostgreSQL üzerinde dört odaklı senaryo geçti. Gerçek iki oturumun aynı bütçe kilidinde beklediği gözlendi. 200 ve 409, bir onay ve bir audit, kalan 12,25 TRY. Gerçek upstream 200’den sonra kayıp yanıt enjeksiyonunda tek POST ve yetkili onaylı satır bulundu. Tüm önceki gruplarla son sürümlü koşu F öncesinde yürütülecek.

## F · Regresyon, özgün kanıt ve teslim

Uygulama ve Windows kabul kaynağı `f65d722385a6d2a43cc6e7a1e795d76a68b6f52c`. Son koşuda önceki 14 ve yeni dört Chromium testi, 61 bütçe gözlemi ve 11 özgün PNG doğrulandı. Görünen kullanım çubuğu tema rengi ve arşivli görüntü ile kontrol edildi. Dört kabul doğrulayıcısı geçti. RH-017 doğrulayıcısının bağımsız kullanım biçimi önceki kanıtlar üzerinde tekrar denetlendi.

Toplam 401 benzersiz test. PostgreSQL 18.6 üzerinde 258, Vitest 112, OpenAPI Node 13, Chromium 18. Python sözdizimi, TypeScript ve Vite, Compose yapılandırması, Alembic başı ve drift, kısıtlı katalog, üç servis ve belge bağlantıları geçti. Ekran görüntüleri özgün baytlarıyla korundu ve incelendi. Teslim farkı belge ve kanıt. RH-018 TESTED, bağımsız Windows kabulü açık. [Kabul raporu](../RH-018.md) · [Test envanteri](test-summary.txt) · [Windows](../RH-018-windows.md)

## Windows kapanışı

17 özgün girdi, SHA-256, CRC, PNG ve 208 gözlem denetlendi. 13 Node/18 Chromium geçti. PR #34 ve uygulama main CI başarılı. Kapanış dalı yalnız belge ve kanıt; son CI ve merge yayın kapısıdır. [Windows](windows/README.md)
