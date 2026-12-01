# RH-008 Windows doğrulaması

1 Aralık 2026 tarihli doğrulamanın sekiz özgün dosyası arşivlendi. Aşağıdaki komutlar, kanıtın alındığı commit’te aynı kontrolleri yürütür. [Windows arşivi ve sonuçları](RH-008/windows/README.md)

Komutları Docker Desktop çalışırken ResearchHub depo kökünde yürütün. Mevcut `.env` ve PostgreSQL birimini kullanın. Geri dönüş ve ileri geçiş çevrimini test paketi ayrı geçici veritabanlarında sınar.

## Dal ve migration

```powershell
git status --short
$ExpectedCommit = '34bcaeb410042879ebe8dc724d0eaf615ec11fdb'
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'Main fetch failed.' }
git merge-base --is-ancestor $ExpectedCommit origin/main
if ($LASTEXITCODE -ne 0) { throw 'Verified commit is missing from origin/main.' }
git switch --detach $ExpectedCommit
if ($LASTEXITCODE -ne 0) { throw 'Verified commit checkout failed.' }
$Commit = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $Commit -ne $ExpectedCommit) { throw 'Unexpected RH-008 commit.' }

$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Evidence = Join-Path $env:TEMP ("researchhub-rh008-" + $Stamp)
New-Item -ItemType Directory -Path $Evidence | Out-Null
$Commit | Set-Content -Encoding utf8 (Join-Path $Evidence 'commit.txt')

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
docker compose up --build -d --wait --wait-timeout 120 backend
if ($LASTEXITCODE -ne 0) { throw 'Backend build or startup failed.' }
docker compose up -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Compose health check failed.' }

$Before = docker compose exec -T backend alembic -c ../database/alembic.ini current
if ($LASTEXITCODE -ne 0 -or ($Before -join '') -notmatch '^(0013_reporting_views|0014_business_functions)( \(head\))?$') {
    throw 'Check the target database and starting revision.'
}
$Before | Set-Content -Encoding utf8 (Join-Path $Evidence 'revision-before.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Alembic upgrade failed.' }
$After = docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
if ($LASTEXITCODE -ne 0 -or ($After -join '') -ne '0014_business_functions (head)') {
    throw 'Expected the RH-008 revision.'
}
$After | Set-Content -Encoding utf8 (Join-Path $Evidence 'revision-after.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini check |
    Tee-Object -FilePath (Join-Path $Evidence 'alembic-check.txt')
if ($LASTEXITCODE -ne 0) { throw 'Alembic detected schema drift.' }
```

## İşlev, sağlık ve Masaüstü ZIP kanıtı

`$DbUser`, `$DbName` ve sağlık portlarını yerel Compose ayarına göre uyarlayın.

```powershell
$DbUser = 'researchhub'
$DbName = 'researchhub'
Get-Content -Raw database/inspect_functions.sql |
    docker compose exec -T db psql -X -U $DbUser -d $DbName |
    Tee-Object -FilePath (Join-Path $Evidence 'catalog.txt')
if ($LASTEXITCODE -ne 0) { throw 'Function catalog inspection failed.' }

$Tests = Join-Path $Evidence 'function-tests.txt'
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/functions |
    Tee-Object -FilePath $Tests
if ($LASTEXITCODE -ne 0) { throw 'Function tests failed.' }
Select-String -Path $Tests -Pattern '^\.*RH008_(RESULT|MASK|DYNAMIC|REVIEW|MIGRATION) ' |
    ForEach-Object { $_.Line.TrimStart('.') } |
    Set-Content -Encoding utf8 (Join-Path $Evidence 'function-results.txt')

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

$Desktop = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::DesktopDirectory)
if ([string]::IsNullOrWhiteSpace($Desktop) -or -not (Test-Path -LiteralPath $Desktop -PathType Container)) {
    throw 'Windows Desktop folder could not be resolved.'
}
$Zip = Join-Path $Desktop 'ResearchHub-RH-008-Windows-Evidence.zip'
if (Test-Path -LiteralPath $Zip) {
    $Zip = Join-Path $Desktop ("ResearchHub-RH-008-Windows-Evidence-" + $Stamp + ".zip")
}
Compress-Archive -Path (Join-Path $Evidence '*.txt') -DestinationPath $Zip -ErrorAction Stop
Get-FileHash -LiteralPath $Zip -Algorithm SHA256
```

Katalogda dört `kind=f` satırı, üç işlev–görünüm bağımlılığı ve maskeli görünümün `fn_mask_email` bağımlılığı beklenir. Her işlevde `public_execute=f` olmalı. Test günlüğünde 20 geçen test ve 23 sonuç kaydı yer almalı. ZIP, mevcut Windows Masaüstü konumuna yazılır. Sekiz özgün dosyayı kodlamaları ve satır sonlarıyla saklayın. [Arşivlenen dosyalar](RH-008/windows/README.md)
