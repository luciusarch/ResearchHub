# RH-016 · Özgün Windows kabul kanıtı

`ResearchHub-RH-016-Windows-Evidence-b4b864e737fb.zip` arşivi **668.149 bayt**. Arşivin hesaplanan SHA-256 değeri `158ebee175eced29e4e93543b3f33e24934e5dce4659f61bd92da10199e91305`. 16 giriş toplam **715.279 bayt**. CRC, adlar, girdi türleri ve normalleştirilmiş yol benzersizliği denetlendi. Güvenli çıkarımda yalnız ZIP yol ayırıcıları dönüştürüldü. Aşağıdaki SHA-256 değerleri özgün giriş baytlarından hesaplandı.

Altı metin BOM’suz UTF-8. `api-contract-results.txt` 30 CRLF satır sonu ve 68 ANSI terminal kontrol dizisi içeriyor. Diğer beş metin LF kullanıyor. Yol dönüştürme ve karşılaştırma sırasında dosya içeriği korundu. ANSI ve satır sonu dönüşümleri yalnız karşılaştırma kopyalarında uygulandı. 16 özgün dosya ZIP, çıkarılan çalışma ağacı, hazırlık alanı ve commit blob’ları arasında bayt bayt doğrulandı. Dizine özgü Git nitelikleri bu biçimleri korur. ZIP’in kendisi sürüm kontrolü dışındadır.

| Özgün dosya | Bayt | SHA-256 | Biçim veya ölçü |
|---|---:|---|---|
| [api-contract-results.txt](api-contract-results.txt) | 1802 | `44af5bde0dec67d6b24faf5a1bc4f5ce7b483b8b9531a07dafd695e7e43b1ac6` | UTF-8, CRLF ve ANSI |
| [browser-results.txt](browser-results.txt) | 6490 | `5866dedad527728771ec5383c7ee3ad5315fb1cfbbb6c0ff2d37f05cff313f73` | UTF-8, LF |
| [catalog.txt](catalog.txt) | 1446 | `0eaeac1a2513ae297e37f30befb8566486aa75f1a0ba2c8dd4393106cfd264ea` | UTF-8, LF |
| [commit.txt](commit.txt) | 41 | `91a1d25ac4eec4d5fc7541e0374dd75ea80ecce5ed61dea01a47ba9de43d4a47` | UTF-8, LF |
| [revision.txt](revision.txt) | 70 | `73611ca2210cec46a048ebf2df62cf0a09ec3f1e88698e7f3499bb9749045fd9` | UTF-8, LF |
| [screenshots/rh016-application-detail.png](screenshots/rh016-application-detail.png) | 52383 | `7036b4801b5dd57b7e2441cf4c318fe725d344cb62cc03a059171dd00c896d78` | 1440 × 900 |
| [screenshots/rh016-application-mobile.png](screenshots/rh016-application-mobile.png) | 29193 | `af4b00bd5298a14db3e021443ba84cd0c4060425f5b2d9dd38ceda412ec3de9f` | 390 × 900 |
| [screenshots/rh016-closed.png](screenshots/rh016-closed.png) | 57742 | `bdda626e2ee7c76f924c9e4333d63b0e7c76cec7bf94409b4550c2e6ac95af71` | 1440 × 900 |
| [screenshots/rh016-confirmation.png](screenshots/rh016-confirmation.png) | 82505 | `ae5144a35f804ac1eea09767df0a6182235c653657c1a1d545d3ec0d17bf2829` | 1440 × 900 |
| [screenshots/rh016-detail.png](screenshots/rh016-detail.png) | 77250 | `a6f6fcb1a8ff1bc4fd7d77fdd80bd7e56a9dbb4893d5f27cb5a9942b8a9411b7` | 1440 × 900 |
| [screenshots/rh016-filtered.png](screenshots/rh016-filtered.png) | 120163 | `28ed6da0258b678b2a69780a393e08b711c243d88fe2fd657adc393373ebcf85` | 1440 × 900 |
| [screenshots/rh016-list.png](screenshots/rh016-list.png) | 111603 | `02d3a5ecc32c811037cbf8447d94add2db89854bdc131bc870622f90661cc3df` | 1440 × 900 |
| [screenshots/rh016-mobile.png](screenshots/rh016-mobile.png) | 33822 | `32900e129dbf7aa978bdbc3d71eba5f2b6e030ecb4da34b503fc9c3ec0aa51ba` | 390 × 900 |
| [screenshots/rh016-submitted.png](screenshots/rh016-submitted.png) | 71366 | `11a1e97e1703190318446be90777d8ab6a0c29cef47b15bf26ce3640489f9b8d` | 1440 × 900 |
| [screenshots/rh016-uncertain.png](screenshots/rh016-uncertain.png) | 69359 | `d69158f8852ba2764125b10a8a92fadc38149c1b4b4468da36e60c6f8a8b0fb5` | 1440 × 900 |
| [services.txt](services.txt) | 44 | `326ab6542c603fd935bc9149434accec833c6c335a985f6982ab876865ae3a9a` | UTF-8, LF |

## Commit ve CI kökeni

Windows uygulama kabul commit’i `cd80cf848a8895541560921406ee778ea0e05625`, teslim commit’i `1ac39330f3d157894ba0b96efd2e930fa5959b7c`. Aralarındaki fark belge, kanıt ve CI ile sınırlı. Sonraki boş tetikleyici `9af3f921d9cd4540e1fcfa9986a57c70f88a6711` teslim commit’iyle aynı ağaca sahip. GitHub PR #30 birleşim kaydı ve uzak `main`, kapanış tabanı olarak aynı commit’i gösteriyor. Commit `121da9fe4efd31c489f0d931be9f63d43fc3db7f`, önceki main `acf483a` ve tetikleyici `9af3f92` ebeveynlerine sahip. Özgün bulut koşusu D HEAD (`963f1a2`) ve çalışma ağacındaki E kaynaklarıyla yapıldı. [Windows commit kaydı](commit.txt) · [Bulut kökeni](../test-summary.txt) · [Uygulama PR #30](https://github.com/luciusarch/ResearchHub/pull/30)

| GitHub Actions | Olay | Commit | Sonuç |
|---|---|---|---|
| [46911989057](https://github.com/luciusarch/ResearchHub/actions/runs/46911989057) | Önceki main push | `acf483a` | Başarılı |
| [46937320508](https://github.com/luciusarch/ResearchHub/actions/runs/46937320508) | Uygulama PR #30 | `1ac3933` | Başarılı |
| [46938472292](https://github.com/luciusarch/ResearchHub/actions/runs/46938472292) | Uygulama PR #30 | `1ac3933` | Başarılı |
| [46938912443](https://github.com/luciusarch/ResearchHub/actions/runs/46938912443) | PR #30 boş tetikleyici | `9af3f92` | Başarılı |
| [46940432858](https://github.com/luciusarch/ResearchHub/actions/runs/46940432858) | Birleşim sonrası main push | `121da9f` | Başarılı |
| [46941152146](https://github.com/luciusarch/ResearchHub/actions/runs/46941152146) | Kapanış PR #31 | `7d4f8aa` | Başarılı |

Uygulama, birleşim ve kapanış koşularında 22–25 numaralı adımlar sırasıyla OpenAPI LF/CRLF, ortak Chromium ve RH-015 ile RH-016 kanıt denetimleri olarak başarıyla tamamlandı. CI durumları iş ve adım metadata’sından doğrulandı. Arşivdeki ölçümler gerçek Windows koşularından gelir.

## Test karşılaştırması

Windows Node koşusu **13 test, 13 geçti, 0 başarısız, 0 iptal, 0 atlanan, 0 todo**, süre **1063,6003 ms**. İşaret `RH014_API operations=31 products=29 auth=2 protected=30 drift=0`. LF/CRLF bayt koruması, semantik değişiklik testleri ve sonlu seyrek sözlük regresyonları geçti. [Özgün sözleşme çıktısı](api-contract-results.txt)

| Ortam | Chromium | RH-014 ve RH-015 | RH-016 |
|---|---|---|---|
| Windows | 159.0.8154.6 | 7 geçti, 17,5 sn | 3 geçti, 12,5 sn |
| Bulut | 156.0.8078.79 | 7 geçti, 57,3 sn | 3 geçti, 22,8 sn |

Her iki ortamda aynı on senaryo geçti. Yapılandırılmış satırlarda RH-014 14/15, RH-015 15/16 ve RH-016 37/38 olmak üzere **66/69** tam eşleşme var. Üç farklı satır yalnız Chromium sürümünde değişiyor. Süreler farklı ortamlardaki kabul koşularına ait. Benzersiz envanter 258 backend + 68 Vitest + 13 Node + 10 Playwright = **349**. Windows’ta Node ve Playwright grupları tekrarlandı. [Windows tarayıcı kaydı](browser-results.txt) · [Bulut tarayıcı kaydı](../browser-results.txt) · [Test envanteri](../test-summary.txt)

## Fırsat, başvuru ve işlem gözlemleri

Gerçek sunucu araması düzenleyen alanında HTTP 200 döndürdü. Kategori ayrı kesin eşleşmeyle uygulandı. Kapanış zamanı ve kimliğe göre sıralanan ilk sayfa 12 kayıt, `next_offset=12`, ikinci sayfa bir kayıt ve geri dönüşte 12 verdi. Yayımlanan ayrıntı 200. Açılış ve uygunluk gibi seçenekli alanların sunulmadığı açıklandı. RH-016 çalıştırıcısı 13 sentetik fırsat eklediğinden dashboard gözlemi her iki ortamda 18 açık fırsat verdi. Özgün RH-015 tarihi kaydı kendi beş fırsatlık test verisini taşır. [Windows işaretleri](browser-results.txt) · [RH-015 tarihi kanıtı](../../RH-015/windows/README.md)

| Deney | Doğrulanan sonuç |
|---|---|
| Klavyeyle gönderim | Etkin liderin proje **3**, fırsat **2** gönderimi `sp_submit_application` ile HTTP **201** ve başvuru kimliği **6** üretti. |
| Commit ve gerçek okuma | Başta sıfır başvuru ve audit vardı. Sonra proje-fırsat çiftiyle eşleşen **bir `submitted` satırı ve bir audit** görüldü. Yetkili ayrıntı ve liste 200, durum ve proje filtreleriyle kayıt arayüzde görünür. |
| Mükerrer | Kontrollü gerçek API çağrısı **409 `conflict`**. İlk kayıt okunabilir ve satır ile audit sayıları birer kaldı. |
| Kapalı fırsat | Ayrı tek kullanımlık fırsat gönderimden önce gerçekten `open → closed` değişti. **409 `conflict`**, yayımlanan ayrıntı kullanılamıyor, yeni kayıt ve audit sıfır. |
| Olağan üye | Arayüz gönderimi engelledi. Kontrollü gerçek POST **403 `forbidden`**, yeni kayıt ve audit sıfır. İlgisiz oturumda başvuru ayrıntısı **404**. Yeniden girişte dönüş ile geri/ileri gezinme geçti. |
| Kayıp yanıt | Gerçek commit ve upstream **201** sonrasında Playwright tarayıcı yanıtını kesti. UI belirsizlik gösterdi, yetkili yeniden okuma kaydı buldu. Bir POST, bir satır ve bir audit. |

`submitted`, arayüzde **Gönderildi** durumudur. İstek bağlamındaki gerçek 409 kodu genel çakışma anlamı taşır. Mükerrer ve kapanış ayrımı ayrı senaryolar ve bağımsız PostgreSQL gözlemiyle doğrulandı. Kayıp yanıt kontrollü tarayıcı enjeksiyonudur. [Özgün gönderim, ret ve uzlaştırma işaretleri](browser-results.txt)

## Görseller ve erişilebilirlik

Fırsatlar, onay, başvuru ayrıntısı ve başvurular görünümlerinde 360, 390, 768, 1024, 1280 ve 1440 px genişlikleri ölçüldü. 24 ölçümde kaydırma genişliği viewport’a eşit. Axe onayda 19, ayrıntıda 9 geçen kural, ikisinde de 0 ihlal ve boş eksik inceleme listesi bildirdi. RH-014 ve RH-015 gözlemlerindeki elle kontrast inceleme sınırları korunuyor. Ekran okuyucu, diğer tarayıcı motorları ve tam WCAG değerlendirmesi ayrı kapsamdır. [Tarayıcı ve axe işaretleri](browser-results.txt)

| Görsel | İncelenen içerik |
|---|---|
| [Fırsat listesi](screenshots/rh016-list.png) | Sentetik masaüstü kartları ve iki etiketli arama alanı. |
| [Mobil fırsatlar](screenshots/rh016-mobile.png) | 390 px’de filtreler ve tek sütunlu kartlar. |
| [Filtrelenmiş liste](screenshots/rh016-filtered.png) | Düzenleyen, kesin kategori ve görünür klavye odağı. |
| [Fırsat ayrıntısı](screenshots/rh016-detail.png) | Yayın kapsamı açıklaması ve proje seçici. |
| [Onay](screenshots/rh016-confirmation.png) | Seçili proje, etkin liderlik ve onay başlığı. Alt bölüm viewport’un dışında. Klavye gönderimi özgün test çıktısında doğrulanıyor. |
| [Başarılı gönderim](screenshots/rh016-submitted.png) | Başvuru #6 ve ayrıntı bağlantısı. |
| [Başvuru ayrıntısı](screenshots/rh016-application-detail.png) | Gönderildi durumu ve yetkili proje-fırsat bilgisi. |
| [Mobil başvurular](screenshots/rh016-application-mobile.png) | Durum ve proje filtresiyle aynı kayıt. |
| [Kapanış reddi](screenshots/rh016-closed.png) | Yayımlanan kayıt kullanılamıyor ve genel çakışma uyarısı. |
| [Belirsiz sonuç](screenshots/rh016-uncertain.png) | Taklit kayıp yanıt sonrası kayıt kontrolü seçeneği. |

On PNG’nin tümü çözümlendi ve özgün halleriyle incelendi. Görseller sentetik ad ve veriler içeriyor. Metinler JWT, Argon2, parola, imza anahtarı, kimlik bilgili URL, özel test durumu ve iletişim bilgisi örüntüleriyle tarandı. Görülebilir içerikte açık kimlik bilgisi gözlenmedi. `password_hash` bir katalog sütun adıdır. Kontrol görülebilir içerik ve taranan örüntülerle sınırlı.

## Veritabanı ve servisler

Katalog, revizyon ve servis kayıtları Windows ve bulutta bayt düzeyinde aynı. PostgreSQL **18.6**, Alembic `0022_authentication_access (head)` ve `No new upgrade operations detected.` doğrulandı. 20 FORCE RLS tablosu, 71 politika, 33 indeks, beş yerel iş prosedürü, dokuz görünüm, beş kanonik işlev ve dokuz yönetilen rol kaydedildi.

Yönetilen rollerde yalnız `rh_app` ve `rh_credential_reader` LOGIN, yükseltilmiş yetki ve rol üyeliği sayısı sıfır. Ayrı `rh_login.lookup_credential(text)` işlevi, `rh_credential_owner` sahipli SECURITY DEFINER, sabit `search_path=pg_catalog, pg_temp`, `row_security=on` ve kapalı PUBLIC EXECUTE ile kayıtlı. Sahip için dört devredilemez sütun SELECT yetkisi var. Backend, DB ve frontend `healthy`. [Katalog](catalog.txt) · [Revizyon](revision.txt) · [Servisler](services.txt)

## Windows sorun giderme

Proje sahibi ilk denemede normal depo dizininde, yalıtılmış checkout değişkenleri yüklenmeden `Unexpected application commit` ve `Cannot bind argument to parameter 'Path' because it is null.` hatalarını bildirdi. Hazırlık aynı PowerShell oturumunda yeniden yürütüldü. Bu arşiv başarılı koşuya ait. İlk denemeye ilişkin bilgi sorun giderme kaydından gelir. [PowerShell kılavuzu](../../RH-016-windows.md)
