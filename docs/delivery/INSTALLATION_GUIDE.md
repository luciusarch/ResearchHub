# ResearchHub — Temiz Kurulum ve Tekrar Üretilebilirlik Kılavuzu (Windows PowerShell 5.1)

Bu kılavuz, ResearchHub uygulamasını temiz bir bilgisayarda **mevcut geliştirme ortamına ve Docker volume'larına dokunmadan** izole bir Docker Compose projesiyle ayağa kaldırmayı açıklar.

## 1. Sistem Gereksinimleri

- **İşletim Sistemi:** Windows 10/11 (Windows PowerShell 5.1) veya Linux/macOS
- **Git:** `>= 2.40`
- **Docker Desktop:** Linux konteynerleri modu etkin, Docker Compose v2 (`docker compose version`)
- **Node.js & npm:** Node `22.x` (`node --version` → `v22.*`) ve `npm` (sözleşme ve tarayıcı testleri için)
- **Boş yerel portlar:** İzole kurulum için örn. `15173` (frontend), `18000` (backend)

## 2. Repository Clone ve Doğrulanmış Commit Checkout

```powershell
git clone https://github.com/luciusarch/ResearchHub.git C:\Dev\ResearchHub-Clean
Set-Location C:\Dev\ResearchHub-Clean
git checkout ce28f1f45103d447fb64075281a70138ad3452bd
```

## 3. Ortam Değişkenleri ve Yerel Geçici Secret Üretimi

Depodaki `.env.example` dosyasını kopyalayın; **üretim parolası kullanmayın ve `.env` dosyasını asla Git'e eklemeyin**.

```powershell
Copy-Item .env.example .env
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$signingKey = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
$env:POSTGRES_USER = 'researchhub'
$env:POSTGRES_PASSWORD = 'rh_local_owner_ephemeral'
$env:POSTGRES_DB = 'researchhub_seed_demo_local'
$env:RH_APP_PASSWORD = 'rh_local_app_ephemeral'
$env:RH_CREDENTIALS_PASSWORD = 'rh_local_cred_ephemeral'
$env:RH_AUTH_SIGNING_KEY = $signingKey
$env:BACKEND_PORT = '18000'
$env:FRONTEND_PORT = '15173'
```

## 4. İzole PostgreSQL 18.6, Rol Provisioning, Migration ve Demo Seed

```powershell
$proj = 'rh_clean_demo'
docker compose -p $proj -f compose.yaml -f compose.runtime.yaml up -d --wait db
Get-Content database\provision_roles.sql -Raw | docker compose -p $proj -f compose.yaml -f compose.runtime.yaml exec -T db psql -v ON_ERROR_STOP=1 -U $env:POSTGRES_USER -d $env:POSTGRES_DB
"ALTER ROLE rh_app WITH LOGIN PASSWORD '$($env:RH_APP_PASSWORD)'; ALTER ROLE rh_credential_reader WITH LOGIN PASSWORD '$($env:RH_CREDENTIALS_PASSWORD)';" | docker compose -p $proj -f compose.yaml -f compose.runtime.yaml exec -T db psql -v ON_ERROR_STOP=1 -U $env:POSTGRES_USER -d $env:POSTGRES_DB

$ownerDsn = "postgresql+psycopg://$($env:POSTGRES_USER):$($env:POSTGRES_PASSWORD)@db:5432/$($env:POSTGRES_DB)"
docker compose -p $proj -f compose.yaml -f compose.runtime.yaml run --rm --no-deps -e POSTGRES_USER=$env:POSTGRES_USER -e POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD -e POSTGRES_DB=$env:POSTGRES_DB -e DATABASE_URL=$ownerDsn backend alembic -c /opt/researchhub/database/alembic.ini upgrade head
docker compose -p $proj -f compose.yaml -f compose.runtime.yaml run --rm --no-deps -e POSTGRES_USER=$env:POSTGRES_USER -e POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD -e POSTGRES_DB=$env:POSTGRES_DB -e DATABASE_URL=$ownerDsn backend python -m app.seed --profile demo --seed 42 --target $env:POSTGRES_DB
```

> **Not:** `app.seed` güvenlik gereği yalnız `researchhub_seed_*` adlandırmalı izole veritabanlarına yükleme yapar. Bilinen 7 ana veri grubunda `2430` kayıt (`310` kullanıcı, `100` proje, `1000` görev, `40` fırsat, `500` gider, `300` kaynak, `180` mentor görüşmesi) ve 20 tablonun tamamında toplam `5279` sentetik kayıt oluşturulur.

## 5. Backend ve Frontend Servislerinin Başlatılması ve Sağlık Kontrolü

```powershell
docker compose -p $proj -f compose.yaml -f compose.runtime.yaml up --build -d backend frontend
Invoke-RestMethod -Uri "http://127.0.0.1:$($env:BACKEND_PORT)/health/ready"
Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$($env:FRONTEND_PORT)/" | Select-Object StatusCode
```

- Web arayüzü: `http://127.0.0.1:15173`
- API OpenAPI belgeleri: `http://127.0.0.1:18000/docs`

## 6. Test ve Doğrulama Komutları

```powershell
python docs/tools/validate_foundation.py
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run contract:check
npm --prefix frontend run contract:test
node frontend/scripts/observatory-integrity.mjs
node frontend/scripts/rh025-runtime-perf.mjs "$env:TEMP\rh027-perf.json"
node frontend/scripts/runtime-performance-evidence.mjs "$env:TEMP\rh027-perf.json"
```

## 7. Güvenli Kapatma, Sıfırlama ve Sorun Giderme

- **Yalnız bu izole ortamı kapatma ve sıfırlama:** `docker compose -p $proj -f compose.yaml -f compose.runtime.yaml down --volumes --remove-orphans`
- **Port çakışması:** `BACKEND_PORT` ve `FRONTEND_PORT` değerlerini boş portlara değiştirin.
- **Signing key hatası:** `RH_AUTH_SIGNING_KEY` tam 32 bayt base64url olmalıdır (Bölüm 3'teki komut bunu üretir).
- **Seed hedef reddi:** `POSTGRES_DB` adı `researchhub_seed_` önekiyle başlamalıdır.
