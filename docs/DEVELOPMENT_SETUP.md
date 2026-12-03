# RH-002 geliştirme ortamı

Docker Desktop'ı çalıştırın ve Linux container kipini seçin. Windows'ta WSL 2, Linux'ta Docker Engine ve Compose v2 eklentisi, macOS'te Docker Desktop kullanılabilir. Depo kökünde `docker version` ve `docker compose version` ile istemci ve motor erişimini kontrol edin. Uygulama bağımlılıkları imajlarda kurulur.

## Başlatma

Windows PowerShell'de depo kökünden çalıştırın. İlk kurulumda `.env` dosyasındaki örnek parolayı yerel bir değerle değiştirin.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Linux ve macOS'te aynı Compose komutlarını kullanın. Dosyayı ilk kez oluşturmak için `test -f .env || cp .env.example .env` çalıştırın. Sağlık kontrolleri ve bağımlılık zinciri PostgreSQL → API → Vite sırasını uygular. Üç servisin de `healthy` olmasını bekleyin. Toplu ve süre sınırlı komut için `docker compose up --build -d --wait --wait-timeout 90` kullanılabilir.

- Tarayıcıda `http://localhost:5173/system-status` adresindeki durum ekranını açın.
- API açıklaması `http://localhost:8000/docs`, OpenAPI şeması `http://localhost:8000/openapi.json` adresindedir.
- Liveness için `/health/live`, PostgreSQL üzerinde `SELECT 1` çalıştıran readiness için `/health/ready`, uygulama adı ve sürümü için `/api/v1/info` kullanılır.

```powershell
docker compose logs --tail 100 db
docker compose logs --tail 100 backend
docker compose logs --tail 100 frontend
```

## Ortam değişkenleri

| Değişken | Kullanım |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Geliştirme veritabanı ve ilk kurulum kimliği. Örnek parola yerel geliştirmeye özeldir. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Compose, API'ye `db:5432` adresini verir. Pydantic Settings, bağlantı adresini SQLAlchemy `URL.create` ile ayrı alanlardan kurar. |
| `APP_ENV` | Normal çalışma için `development`, entegrasyon komutu için `testing`. `production` API süreci için `POSTGRES_USER=rh_app` gerekir. |
| `BACKEND_PORT`, `FRONTEND_PORT` | Ana makinenin loopback bağlantı noktaları. Varsayılanlar 8000 ve 5173. Kapsayıcı portları sabittir. |
| `ALLOWED_ORIGINS` | API'nin CORS izin listesi. JSON dizi biçiminde şema, ana makine ve portu belirtin. Örnek dosya Vite portunu kullanır. |
| `API_PROXY_TARGET` | Vite sunucusunun hedefi. Compose içinde `http://backend:8000` olarak ayarlanır. |
| `VITE_API_BASE_URL` | Yalnız herkese açık sağlık istekleri için isteğe bağlı HTTP(S) origin’i. Ürün ve kimlik istekleri daima aynı origin üzerinden `/api/v1` kullanır. |

`.env` dosyası Git dışında kalır. Vite değişkenlerine sır koymayın. Smoke testi dışındaki paylaşımlı testlerde ayrı bir PostgreSQL 18 veritabanı ve ayrı kimlik kullanın. İlerideki dağıtımlar kendi gizli değer yönetimi, TLS, kısıtlı roller ve açık origin listesi gerektirir. Bu geliştirme imajlarında yerel OpenAPI ve Vite geliştirme sunucusu açıktır. Docker'ın ilk DB kurulum hesabı bootstrap yetkisine sahiptir. RH-009, kısıtlı `rh_app` rolünü bootstrap hesabından ayırır. RH-010 kapsamlı maske ve salt eklemeli audit denetimini uygular. [Rol sınırları](AUTHORIZATION.md) · [Audit ön denetimi](MASKING_AND_AUDIT.md)

## Alembic

Revizyonlar `database/migrations/versions/` altında tutulur. `0001_bootstrap` altyapı revizyonudur. RH-003 revizyonları bootstrap üzerine 20 alan tablosu kurar. Uygulanmış revizyonu Alembic sürüm tablosu izler. Revizyonları açıkça uygulayın.

```powershell
Get-Content -Raw database/provision_roles.sql | docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if ($LASTEXITCODE -ne 0) { throw "Role provisioning failed" }
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
docker compose exec -T backend alembic -c ../database/alembic.ini history
```

Yeni revizyon hazırlamak için depo kopyasındaki `database` dizinine yazabilen yerel sanal ortamı kullanın. Python 3.12 ile depo kökünde Windows PowerShell komutları aşağıdadır.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r backend/requirements.txt
.\.venv\Scripts\alembic.exe -c database/alembic.ini revision -m "describe change"
```

Linux ve macOS'te `python3.12` ve `.venv/bin/` yollarını kullanın. Yeni şema değişiklikleri için Alembic revizyonları tek kaynaktır. PostgreSQL'e özgü rol, yetki, prosedür, görünüm, fonksiyon, tetikleyici ve RLS deyimleri revizyonlara yerel SQL olarak eklenebilir. Bu geliştirme imajı şema dosyalarını build sırasında kopyalar. Değişiklikleri kapsayıcıya almak için yeniden derleyin.

## Doğrulama

PowerShell'de varsayılan port, DB ve kullanıcı adlarıyla aşağıdaki komutları çalıştırın. Bu ayarları değiştirdiyseniz komutlardaki değerleri eşleştirin.

```powershell
docker compose config --quiet
docker compose ps
docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U researchhub -d researchhub -c 'SELECT version()' -c 'SELECT 1'
Invoke-RestMethod http://localhost:8000/health/live
Invoke-RestMethod http://localhost:8000/health/ready
Invoke-RestMethod http://localhost:8000/api/v1/info
Invoke-RestMethod http://localhost:5173/health/ready
docker compose exec -T backend python -m compileall -q app tests ../database/migrations
docker compose exec -T backend python -m pytest -q tests/unit
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/integration
docker compose exec -T frontend npm run typecheck
docker compose exec -T frontend npm test
docker compose exec -T frontend npm run build
git diff --check
```

`Invoke-RestMethod` yerine Linux ve macOS'te aynı URL'lerle `curl -fsS` kullanın. Entegrasyon testleri gerçek PostgreSQL ile salt okuma ve işlem yerel ayarının geri alınmasını kontrol eder. Test komutunun çıkış kodu sıfır olmalıdır.

İzole geliştirme ortamında kesinti ve kalıcılığı doğrulamak için önce `upgrade head` ve `current --check-heads` çalıştırın. Sonra PowerShell'de şu adımları izleyin. `curl.exe` readiness isteği için HTTP 503 yazdırmalı. Liveness isteği `alive` dönmeli. Veritabanını geri getirdikten sonra readiness `ready`, Alembic revizyonu kurulu dalın head değeri olmalıdır. RH-002 kanıtı `0001_bootstrap`, RH-003 şemasının head değeri `0008_currency_codes` revizyonudur.

```powershell
docker compose stop db
try {
    curl.exe -sS -w '\nHTTP %{http_code}\n' http://localhost:8000/health/ready
    Invoke-RestMethod http://localhost:8000/health/live
} finally {
    docker compose up -d --wait --wait-timeout 90 db
}

$ready = $false
for ($i = 0; $i -lt 20; $i++) {
    try {
        $ready = (Invoke-RestMethod http://localhost:8000/health/ready -TimeoutSec 8).status -eq 'ready'
        if ($ready) { break }
    } catch {}
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw 'API readiness did not recover.' }

docker compose restart db
docker compose up -d --wait --wait-timeout 90 db
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
```

## Kapatma ve sorun giderme

`docker compose down` servisleri kaldırır ve veritabanı volume'unu korur. PostgreSQL 18 imajı `PGDATA` için varsayılan olarak `/var/lib/postgresql/18/docker` kullanır. Bu nedenle `pgdata` volume'u bir üst dizin olan `/var/lib/postgresql` yoluna bağlanır.

**Veri silme uyarısı.** `docker compose down --volumes` PostgreSQL geliştirme verilerini kalıcı olarak siler. Yalnız atılabilir bir çalışma alanında, veri kaybının kabul edildiğinden ve gerekirse yedek alındığından emin olduktan sonra kullanın.

- Port doluysa `.env` dosyasında ilgili portu değiştirin ve `docker compose up -d` çalıştırın. Özel CORS listesi kullanıyorsanız aynı origin'i orada da güncelleyin.
- API `503` veriyorsa `docker compose ps` ve DB günlüklerini kontrol edin. PostgreSQL, `POSTGRES_*` başlangıç değişkenlerini yalnız boş volume ilk hazırlanırken kullanır. Dolu volume'un parolasını DB içinde yetkili bir hesapla güncelleyin ve uygulama ayarını bununla eşleştirin.
- Tarayıcıdaki erişim hatasında önce frontend portundan `/health/live` ve `/health/ready` isteklerini deneyin. Özel API kökünde tarayıcının erişebildiği adresi ve CORS listesini kontrol edin.
- İmaj derlemesi bir HTTPS proxy'sinin CA'sında duruyorsa güvenilen kurum CA'sını Docker ve paket araçları için yapılandırın. TLS doğrulamasını etkin tutun.

[RH-002 doğrulama kaydı](evidence/RH-002.md)


## Kısıtlı çalışma kimliği

Mevcut Compose çalışma şekli, yönetim/yükseltme ve sentetik seed için bootstrap bağlantısını korur. Kısıtlı çalışma için `rh_app` ve `rh_credential_reader` LOGIN parolaları ile JWT anahtarı Git dışında sağlanır. `compose.runtime.yaml` ikisini ayrı bağlantı havuzlarında kullanır. İleri migration ve başlangıç doğrulamaları için RH-012 kılavuzundaki sırayı izleyin. Yükseltme ve seed komutlarını yönetim kimliğiyle, temel Compose dosyasından ayrı tek seferlik `docker compose run --rm --no-deps backend …` işlemleri olarak çalıştırın. Uygulama sürecinde yönetim sırrı kullanmayın. Yetkili çalışmada readiness iki havuzun bağlantısını sınar. [Rol hazırlama ve Windows kanıt kılavuzu](evidence/RH-012-windows.md)

## RH-011 ölçüm ve indeks kataloğu

PostgreSQL 18.6 üzerinde `0021_performance_indexes` için ileri Alembic yükseltmesi ve katalog komutu [Windows kılavuzunda](evidence/RH-011-windows.md). `docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/performance` odaklı kontroldür. Runner yalnız kendi oluşturduğu geçici DB’leri ölçer ve varsayılan olarak bunları kaldırır. Normal geliştirme volume’u korunur. [Tam deney komutları](evidence/RH-011.md)

RH-013 için mevcut `0022_authentication_access` head kullanılır. Ayrı Compose projesiyle TCP üzerinden beş ürün komutu ve güvenli kanıt paketi tekrar üretilebilir. [Windows ve PowerShell](evidence/RH-013-windows.md)

RH-014 tarayıcı kabulü için Node 22.12+ veya 24 ve Playwright Chromium gerekir. Yerleşik geliştirme volume’u dışında test projesi ve geçici hesaplar hazırlanır. `npm --prefix frontend run contract:check` Windows CRLF ve kanonik LF dosyalarını salt okunur doğrular. `npm --prefix frontend run contract:test` geçici kopyalarda sözleşme değişikliği ve çıkış kodu regresyonlarını çalıştırır. [Tarayıcı tekrar üretimi](evidence/RH-014-windows.md) · [Çapraz platform kanıtı](evidence/RH-014/contract-closure-results.txt)

RH-015 için `RH015_ACCEPTANCE=1` aynı izole tarayıcı çalıştırıcısına panel senaryolarını ekler. Kullanılabilir portlar mevcut `RH014_BACKEND_PORT` ve `RH014_FRONTEND_PORT` ayarlarıyla seçilir. [Canlı panel](DASHBOARD.md)

`RH016_ACCEPTANCE=1` mevcut Chromium altyapısına fırsat ve başvuru senaryolarını ekler. Aynı disposable DB üzerinde iki ayrı API süreç ömrü giriş kotasını yalıtır. [Windows ve PowerShell](evidence/RH-016-windows.md)

`RH017_ACCEPTANCE=1` önceki Chromium gruplarının ardından kısıtlı PostgreSQL ile dört çalışma alanı senaryosunu yürütür. Çalıştırıcı kendi geçici veritabanını, Compose projesini ve sentetik kimliklerini kurar. [Windows arşiv komutları](evidence/RH-017-windows.md) · [Bulut kabulü](evidence/RH-017.md)

`RH018_ACCEPTANCE=1` kısıtlı PostgreSQL ile önceki Chromium gruplarını ve bütçe kabulünü yürütür. Ayrı çalıştırıcı sentetik finans ilişkilerini disposable veritabanında kurar ve kapatır. [Windows PowerShell](evidence/RH-018-windows.md)
