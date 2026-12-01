# RH-007 Windows doğrulaması

1 Aralık 2026 tarihli doğrulamanın sekiz özgün dosyası arşivlendi. Aşağıdaki komutlar, kanıtın alındığı commit’te aynı kontrolleri yürütür. [Windows arşivi ve sonuçları](RH-007/windows/README.md)

Windows Docker Desktop çalışırken komutları ResearchHub depo kökünde yürütün. Mevcut `.env` ve PostgreSQL birimini kullanın. Geri dönüş çevrimi ayrı geçici PostgreSQL veritabanında test paketi tarafından yürütülür.

## Uygulama commit’i ve migration

```powershell
git status --short
$ExpectedCommit = '80dd7cd7c9febfec132249f465051dfc0046d9e8'
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'Main fetch failed.' }
git merge-base --is-ancestor $ExpectedCommit origin/main
if ($LASTEXITCODE -ne 0) { throw 'Verified commit is missing from origin/main.' }
git switch --detach $ExpectedCommit
if ($LASTEXITCODE -ne 0) { throw 'Verified commit checkout failed.' }
$Commit = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $Commit -ne $ExpectedCommit) { throw 'Unexpected RH-007 commit.' }

$Evidence = Join-Path $env:TEMP ("researchhub-rh007-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $Evidence | Out-Null
$Commit | Set-Content -Encoding utf8 (Join-Path $Evidence 'commit.txt')

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
docker compose up --build -d --wait --wait-timeout 120 backend
if ($LASTEXITCODE -ne 0) { throw 'Backend build or startup failed.' }
docker compose up -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Compose health check failed.' }

$Before = docker compose exec -T backend alembic -c ../database/alembic.ini current
if ($LASTEXITCODE -ne 0 -or ($Before -join '') -notmatch '^(0012_business_procedures|0013_reporting_views)( \(head\))?$') {
    throw 'Check the target database and starting revision.'
}
$Before | Set-Content -Encoding utf8 (Join-Path $Evidence 'revision-before.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Alembic upgrade failed.' }
$After = docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
if ($LASTEXITCODE -ne 0 -or ($After -join '') -ne '0013_reporting_views (head)') {
    throw 'Expected the RH-007 revision.'
}
$After | Set-Content -Encoding utf8 (Join-Path $Evidence 'revision-after.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini check |
    Tee-Object -FilePath (Join-Path $Evidence 'alembic-check.txt')
if ($LASTEXITCODE -ne 0) { throw 'Alembic detected schema drift.' }
```

## Görünümler, sağlık ve ZIP kanıtı

`$DbUser`, `$DbName` ve sağlık portlarını yerel Compose ayarına göre uyarlayın.

```powershell
$DbUser = 'researchhub'
$DbName = 'researchhub'
Get-Content -Raw database/inspect_views.sql |
    docker compose exec -T db psql -X -U $DbUser -d $DbName |
    Tee-Object -FilePath (Join-Path $Evidence 'catalog.txt')
if ($LASTEXITCODE -ne 0) { throw 'View catalog inspection failed.' }

$Tests = Join-Path $Evidence 'view-tests.txt'
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/views |
    Tee-Object -FilePath $Tests
if ($LASTEXITCODE -ne 0) { throw 'Reporting view tests failed.' }
Select-String -Path $Tests -Pattern '^\.*RH007_(COUNTS|VIEW|DYNAMIC|REVIEW) ' |
    ForEach-Object { $_.Line.TrimStart('.') } |
    Set-Content -Encoding utf8 (Join-Path $Evidence 'view-results.txt')

$Health = Join-Path $Evidence 'health.txt'
docker compose ps | Tee-Object -FilePath $Health
if ($LASTEXITCODE -ne 0) { throw 'Could not check Compose services.' }
$Live = Invoke-RestMethod 'http://127.0.0.1:8000/health/live'
$Ready = Invoke-RestMethod 'http://127.0.0.1:8000/health/ready'
$Proxy = Invoke-RestMethod 'http://127.0.0.1:5173/health/ready'
if ($Live.status -ne 'alive' -or $Ready.status -ne 'ready' -or $Proxy.status -ne 'ready') {
    throw 'Unexpected health status.'
}
@{ backend_live = $Live; backend_ready = $Ready; frontend_proxy = $Proxy } |
    ConvertTo-Json -Depth 3 | Tee-Object -FilePath $Health -Append

$Zip = Join-Path $Evidence 'ResearchHub-RH-007-Windows-Evidence.zip'
Compress-Archive -Path (Join-Path $Evidence '*.txt') -DestinationPath $Zip
Get-FileHash -Algorithm SHA256 $Zip
```

Katalogda sekiz `kind=v` ve `security_invoker=true` satırı, 36 çıktı sütunu ve 20 tablo bağımlılığı beklenir. Her görünüm için `public_has_privileges=f`, maske için ayrıca `security_barrier=true` olmalı. Test günlüğünde 16 geçen test, smoke sayımları, `fan_out` sonuçları ve ayrı commit ile rollback kayıtları bulunmalı. Fırsatın `closes_at` değeri koşudaki sentetik referansa göre değişir. ZIP’teki sekiz dosyayı özgün kodlamaları ve satır sonlarıyla saklayın. [Arşivlenen dosyalar](RH-007/windows/README.md)
