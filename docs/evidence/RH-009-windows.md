# RH-009 · Windows doğrulama ve kanıt toplama

Docker Desktop ve PowerShell ile depo kökünde çalıştırın. Önce açık değişiklikleri kontrol edin. Mevcut `.env`, PostgreSQL veritabanı ve Docker volume korunur. Komutlar mevcut Compose kurulumundaki bootstrap kimliğini kullanır. Geçici DB ve geçici test giriş kimlikleri testlerce temizlenir. Normal geliştirme DB’sinde ileri Alembic yükseltmesi yapılır. Geri alma testi geçici DB’de çalışır.

```powershell
git status --short
git fetch origin db/rh-009-authorization
git switch --track origin/db/rh-009-authorization
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 120
Get-Content -Raw database/provision_roles.sql | docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if ($LASTEXITCODE -ne 0) { throw "Role provisioning failed" }
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw "Alembic upgrade failed" }
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
docker compose exec -T backend alembic -c ../database/alembic.ini check
```

Dal zaten yerelde varsa `git switch db/rh-009-authorization` ve `git pull --ff-only` kullanın. Katalog ve testler yalnız sentetik veri ile güvenlik üstverisini kapsar. Parola, `.env`, bağlantı URL’si veya kişisel veriyi arşive eklemeyin.

```powershell
$evidence = Join-Path ([System.IO.Path]::GetTempPath()) ("rh009-" + [guid]::NewGuid())
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-009-Windows-Evidence.zip"
New-Item -ItemType Directory -Path $evidence | Out-Null

git rev-parse HEAD | Set-Content -Encoding utf8 (Join-Path $evidence "commit.txt")
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads |
    Set-Content -Encoding utf8 (Join-Path $evidence "revision.txt")
Get-Content -Raw database/inspect_authorization.sql |
    docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' |
    Set-Content -Encoding utf8 (Join-Path $evidence "catalog.txt")
if ($LASTEXITCODE -ne 0) { throw "Catalog inspection failed" }

docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/authorization 2>&1 |
    Set-Content -Encoding utf8 (Join-Path $evidence "authorization-results.txt")
if ($LASTEXITCODE -ne 0) { throw "Authorization tests failed" }
Select-String -Path (Join-Path $evidence "authorization-results.txt") -Pattern 'REPORT ' |
    ForEach-Object { $_.Line } | Set-Content -Encoding utf8 (Join-Path $evidence "report-visibility-results.txt")
Select-String -Path (Join-Path $evidence "authorization-results.txt") -Pattern 'RH009_WRITER|RH006_RACE' |
    ForEach-Object { $_.Line } | Set-Content -Encoding utf8 (Join-Path $evidence "concurrency-results.txt")

$backendPort = if ($env:BACKEND_PORT) { $env:BACKEND_PORT } else { 8000 }
$frontendPort = if ($env:FRONTEND_PORT) { $env:FRONTEND_PORT } else { 5173 }
@(
    docker compose ps
    "Backend live"
    Invoke-RestMethod "http://127.0.0.1:$backendPort/health/live" | ConvertTo-Json -Compress
    "Backend ready"
    Invoke-RestMethod "http://127.0.0.1:$backendPort/health/ready" | ConvertTo-Json -Compress
    "Frontend proxy"
    Invoke-RestMethod "http://127.0.0.1:$frontendPort/health/ready" | ConvertTo-Json -Compress
) | Set-Content -Encoding utf8 (Join-Path $evidence "health.txt")

Compress-Archive -Path (Join-Path $evidence "*") -DestinationPath $zip
Get-Item $zip
```

Portları `.env` içinde değiştirdiyseniz komutlardaki iki port değişkenini kendi değerlerinize göre ayarlayın. Çalışan gerçek rolün kimliği ve GUC kapsamı test kaydında, servis durumu sağlık kaydında yer alır. [Yetki sözleşmesi](../AUTHORIZATION.md) · [Bulut kanıtı](RH-009.md)
