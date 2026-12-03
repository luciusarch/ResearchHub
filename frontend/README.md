# ResearchHub ön yüzü

React Router kabuğu, Türkçe oturum açma, `auth/me` doğrulaması, bellek oturumu ve açık `/system-status` sayfası. İş verisi aynı origin `/api/v1` vekili üzerinden gelir. Korunan rotaları denemek için kısıtlı kimlik doğrulama çalışma zamanı gerekir. [Ön yüz sözleşmesi](../docs/FRONTEND_FOUNDATION.md) · [Geliştirme kılavuzu](../docs/DEVELOPMENT_SETUP.md)

```sh
npm ci
npm run contract:check
npm run contract:test
npm run typecheck
npm test
npm run build
```

Tarayıcı kabulü gerçek PostgreSQL, iki kısıtlı LOGIN ve ayrı Compose projesi oluşturur. Node 22 veya 24, Docker Compose ve Playwright Chromium gerekir. `npm run test:browser -- /path/to/evidence` çıktı dizinini belirler. [Windows kurulumu ve kanıt üretimi](../docs/evidence/RH-014-windows.md)

`contract:check` eşdeğer LF ve CRLF dosyalarını salt okunur doğrular. Sözleşme kaynağı kasıtlı olarak güncellendiğinde `contract:generate` kanonik LF çıktıyı yazar. [OpenAPI doğrulama kaydı](../docs/evidence/RH-014/contract-closure-results.txt)

RH-015 paneli `/dashboard` altında yetkili API özetini ve grafiklerini gösterir. Panel kabulünü mevcut izole Chromium koşusuna eklemek için `RH015_ACCEPTANCE=1` ayarlanır. [Panel verisi ve sınırları](../docs/DASHBOARD.md) · [Windows kabulü ve yeniden çalıştırma](../docs/evidence/RH-015-windows.md)

Fırsat ve Başvuru Merkezleri doğrulanmış oturumda çalışır. `RH016_ACCEPTANCE=1` kısıtlı Compose ile gerçek başvuru senaryolarını çalıştırır. [Akış sözleşmesi](../docs/OPPORTUNITIES_APPLICATIONS.md) · [Windows kanıt kılavuzu](../docs/evidence/RH-016-windows.md) · [Özgün Windows sonuçları](../docs/evidence/RH-016/windows/README.md)

Proje çalışma alanı için `npm run test` bileşen sınamalarını, `RH017_ACCEPTANCE=1` kısıtlı Compose ile yerel akışları kapsar. [Çalışma alanı sözleşmesi](../docs/PROJECT_WORKSPACE.md) · [Windows](../docs/evidence/RH-017-windows.md)

RH-017 bağımsız Windows kabulü 13 sözleşme ve 14 gerçek Chromium testini kapsar. [Özgün kanıt](../docs/evidence/RH-017/windows/README.md)

Bütçe Yönetimi kanonik proje finansını ve yetkili giderleri kullanır. `RH018_ACCEPTANCE=1` mevcut gerçek tarayıcı kabulüne finans işlem sınamalarını ekler. [Akışlar](../docs/BUDGET_MANAGEMENT.md) · [Windows](../docs/evidence/RH-018-windows.md)

RH-018 bağımsız Windows kabulü: 13 Node, 18 Chromium. [Özgün kanıt](../docs/evidence/RH-018/windows/README.md)

RH-019 Windows kabulü: 15 özgün Node, 20 Chromium; dört ek doğrulayıcı regresyonu. [Kanıt](../docs/evidence/RH-019/windows/README.md)
