# RH-009 · Windows doğrulama ve kanıt toplama

Kapanışa esas Windows arşivi 1 Aralık 2026’da `9f8c208949f41355e0657fcd2779a812c47914ed` üzerinde alındı. On özgün dosyanın arşiv özeti ve karşılaştırması yayımlandı. Aşağıdaki komutlar ileri geçişi ve ayrı test veritabanındaki yetki koşumunu kaydeder. [Doğrulanmış Windows arşivi](RH-009/windows/README.md)

Docker Desktop ve PowerShell ile depo kökünde çalıştırın. Mevcut `.env`, geliştirme veritabanı ve Docker volume korunur. Komutlar Compose bootstrap kimliğini kullanır. Geri alma denetimi geçici test veritabanında, ileri Alembic geçişi geliştirme veritabanında çalışır. `revision-before.txt` mevcut revizyonu kaydeder. Tarihsel 0014 → 0018 geçişinin birebir yeniden üretimi için başlangıç revizyonunun 0014 olduğu ayrı bir geliştirme kopyası kullanın.

```powershell
git status --short
git fetch origin db/rh-009-authorization
git switch --track origin/db/rh-009-authorization
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw "Compose startup failed" }

$evidence = Join-Path ([System.IO.Path]::GetTempPath()) ("rh009-" + [guid]::NewGuid())
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-009-Windows-Evidence.zip"
$utf8Bom = if ($PSVersionTable.PSVersion.Major -ge 6) { "utf8BOM" } else { "utf8" }
New-Item -ItemType Directory -Path $evidence | Out-Null

git rev-parse HEAD | Set-Content -Encoding $utf8Bom (Join-Path $evidence "commit.txt")
docker compose exec -T backend alembic -c ../database/alembic.ini current |
    Set-Content -Encoding Unicode (Join-Path $evidence "revision-before.txt")
if ($LASTEXITCODE -ne 0) { throw "Initial revision check failed" }
Get-Content -Raw database/provision_roles.sql |
    docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' |
    Set-Content -Encoding Unicode (Join-Path $evidence "role-provisioning.txt")
if ($LASTEXITCODE -ne 0) { throw "Role provisioning failed" }
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw "Alembic upgrade failed" }
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads |
    Set-Content -Encoding Unicode (Join-Path $evidence "revision-after.txt")
if ($LASTEXITCODE -ne 0) { throw "Head revision check failed" }
docker compose exec -T backend alembic -c ../database/alembic.ini check |
    Set-Content -Encoding Unicode (Join-Path $evidence "alembic-check.txt")
if ($LASTEXITCODE -ne 0) { throw "Alembic drift check failed" }
```

Dal yerelde varsa `git switch db/rh-009-authorization` ve `git pull --ff-only` kullanın. Katalog ve testler sentetik veri ile güvenlik üstverisi içerir. ZIP’e yalnız aşağıda üretilen on kanıt dosyasını ekleyin.

```powershell
Get-Content -Raw database/inspect_authorization.sql |
    docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' |
    Set-Content -Encoding Unicode (Join-Path $evidence "catalog.txt")
if ($LASTEXITCODE -ne 0) { throw "Catalog inspection failed" }

docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/authorization 2>&1 |
    Set-Content -Encoding Unicode (Join-Path $evidence "authorization-results.txt")
if ($LASTEXITCODE -ne 0) { throw "Authorization tests failed" }
Select-String -Path (Join-Path $evidence "authorization-results.txt") -Pattern '^\.*REPORT ' |
    ForEach-Object { $_.Line } |
    Set-Content -Encoding $utf8Bom (Join-Path $evidence "report-visibility-results.txt")
Select-String -Path (Join-Path $evidence "authorization-results.txt") -Pattern '^\.*(RH009_WRITER|RH006_RACE) ' |
    ForEach-Object { $_.Line } |
    Set-Content -Encoding $utf8Bom (Join-Path $evidence "concurrency-results.txt")

$backendPort = if ($env:BACKEND_PORT) { $env:BACKEND_PORT } else { 8000 }
$frontendPort = if ($env:FRONTEND_PORT) { $env:FRONTEND_PORT } else { 5173 }
@(
    docker compose ps
    @{
        backend_live = Invoke-RestMethod "http://127.0.0.1:$backendPort/health/live"
        backend_ready = Invoke-RestMethod "http://127.0.0.1:$backendPort/health/ready"
        frontend_proxy = Invoke-RestMethod "http://127.0.0.1:$frontendPort/health/ready"
    } | ConvertTo-Json -Depth 3
) | Set-Content -Encoding Unicode (Join-Path $evidence "health.txt")

Compress-Archive -Path (Join-Path $evidence "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip
```

Portları `.env` içinde değiştirdiyseniz iki port değişkenini eşleştirin. Özgün dosyaları arşivden çıkarırken BOM, CRLF ve pytest ilerleme noktalarını koruyun. Süre, PID ve geçici test LOGIN adı yeni koşumda değişebilir. [Yetki sözleşmesi](../AUTHORIZATION.md) · [Bulut ve CI kanıtı](RH-009.md)
