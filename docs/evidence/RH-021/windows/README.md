# RH-021 · Bağımsız Windows kabulü

4 Aralık 2026 · PowerShell 5.1 · PostgreSQL 18.6 · Chromium 159.0.8154.6. Uygulama kabul commit’i `038c673821612cfe17b0c586c207871a36526fa8`. Bulut teslim commit’i `782dd896e79c58fe0e40bdac7a3b56a11b2411f5`. PR #40 birleşim tabanı `e83fbb1bf1875a21beb358f442995a99b78e7e40`; Main CI #47403779804 başarılı.

- 33/33 Chromium (27 önceki, 6 RH-021), 31/31 Node; TypeScript, Vite, sözleşme farkı ve yedi kanıt doğrulayıcısı başarılı.
- 334 gözlem: 328 birebir, 5 Chromium sürümü ve 1 PostgreSQL PID farkı. RH-021 46/46 birebir. Yedi metadata dosyası bulutla bayt düzeyinde aynı.
- 17 proje, 3/13 görev, %23,08 ağırlıklı ve %6,37 aritmetik ortalama. Görev yazımı %25→%50, genel %30,77; gider onayı kalan 42,25→22,25 TRY, USD aynı. Her komut bir audit kaydı. Gerçek kapsam kaybı 404, sıfır ve null ayrımı, 503 sonrası gerçek 200 yeniden okuması doğrulandı.
- 30 taşma denetimi, 10 axe taraması (0 ihlal; iki color-contrast inceleme işareti). Bulut ortamındaki ayrı elle kontrast incelemesi 5,74:1 metin ve 5,17:1 çubuk oranını doğruladı; Windows arşivinde bağımsız kontrast ölçümü yok. Tam WCAG sertifikası değildir.
- 72 regresyon PNG’si (10 RH-021). Görsel incelemede koleksiyon ve danışman yükü PNG’leri sayfanın üst bölümünü gösteriyor; ilgili alt bölümlerin tamamını belgelemiyor. İşlev ve yerleşim iddiaları özgün test kayıtlarına dayanır. Ek hedef odaklı ekran görüntüleri RH-024 sırasında alınabilir.
- 587 benzersiz test envanteri korunur. Windows tekrarları yeni benzersiz test olarak sayılmaz. RH-024 bütünleşik kabulü ve RH-025 güvenlik kabulü açık.

## Özgün arşiv ve yayın kapsamı

`ResearchHub-RH-021-Windows-Evidence-20261204T190344Z-112fdd57.zip` · 4752653 bayt · 99 dosya · açılmış 5239599 bayt · 72 PNG. SHA-256: `a1008f480e5f17c05c6f92df20684e0a606bedca6bc93f0646a0bb5f24d67d84`. CRC ve özgün [envanter](archive-inventory.json) içindeki 98 hash doğrulandı. Windows ZIP yol ayraçları depoya aktarırken `/` biçimine çevrildi; dosya içerikleri değişmedi.

Özgün ZIP yerelde korunur. `browser-command.txt` içindeki iki kişisel yerel dizin yolu nedeniyle bu tek dosya yayımlanmadı. Ayrı [redakte edilmiş komut günlüğü](browser-command-redacted.txt) yalnız iki yolun yerini `[LOCAL_EVIDENCE_DIR]` ile değiştirir. Özgün envanter ve kalan 97 içerik dosyası (toplam 98 özgün dosya) bayt düzeyinde korunur. Özgün envanter arşive aittir; yayın klasörüne değil. [Yayın envanteri](publication-inventory.json) yayımlanan 99 kanıt dosyasının hashlerini ve özgün/derivatif durumunu içerir; README, öznitelik ve yayın envanterinin kendisi hariçtir.

[Chromium](browser-results.txt) · [Node](node-results.txt) · [Canlı OpenAPI](openapi-live.json) · [Katalog](catalog.txt) · [Kısıtlı runtime](runtime.txt) · [Doğrulayıcı](analytics-validation.txt) · [Analitik masaüstü](screenshots/rh021-analytics-overview-desktop.png) · [Proje analitiği mobil](screenshots/rh021-analytics-detail-mobile.png) · [Bulut kontrast incelemesi](../final/contrast-review.md)

Kapanış CI ve merge yayın kapılarıdır. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED.
