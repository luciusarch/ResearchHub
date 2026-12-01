# RH-010 · Windows doğrulaması

Docker Desktop ve PowerShell ile depo kökünde çalıştırın. Mevcut `.env` ve PostgreSQL volume korunur. İleri Alembic yükseltmesi geliştirme veritabanına uygulanır. Geri alma, geçici test veritabanında yürütülür. Tarihsel audit ön denetimi hata verirse sınıf ve adetleri kaydedin ve ilerlemeyi durdurun. [Tarihsel veri sözleşmesi](../MASKING_AND_AUDIT.md)

```powershell
git status --short
git fetch origin db/rh-010-masking-audit
git switch --track origin/db/rh-010-masking-audit
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw "Compose startup failed" }

$evidence = Join-Path ([System.IO.Path]::GetTempPath()) ("rh010-" + [guid]::NewGuid())
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-010-Windows-Evidence.zip"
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
Get-Content -Raw database/inspect_masking_audit.sql |
    docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' |
    Set-Content -Encoding Unicode (Join-Path $evidence "catalog.txt")
if ($LASTEXITCODE -ne 0) { throw "Catalog failed" }
```

Dal yerelde varsa `git switch db/rh-010-masking-audit` ve `git pull --ff-only` kullanın. Testler sentetik verileri kullanır. Kanıt arşivine yalnız oluşturulan dosyaları ekleyin.

```powershell
$results = Join-Path $evidence "test-results.txt"
$races = Join-Path $evidence "concurrency-results.txt"
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/masking_audit 2>&1 |
    Set-Content -Encoding Unicode $results
if ($LASTEXITCODE -ne 0) { throw "Privacy tests failed" }
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/authorization/test_concurrency.py 2>&1 |
    Set-Content -Encoding Unicode $races
if ($LASTEXITCODE -ne 0) { throw "Concurrency tests failed" }
foreach ($group in @(
    @{ File = "masking-results.txt"; Pattern = '^\.*(MASK|PROFILE) ' },
    @{ File = "audit-results.txt"; Pattern = '^\.*AUDIT(_[A-Z]+)? ' },
    @{ File = "security-results.txt"; Pattern = '^\.*BOUNDARY ' }
)) {
    Select-String -Path $results -Pattern $group.Pattern | ForEach-Object { $_.Line } |
        Set-Content -Encoding $utf8Bom (Join-Path $evidence $group.File)
}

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

Özel port kullanılıyorsa port değişkenlerini eşleştirin. Paylaşmadan önce kayıtları mahremiyet açısından inceleyin ve arşivdeki özgün dosya baytlarını koruyun. [Bulut test kanıtı](RH-010.md)
