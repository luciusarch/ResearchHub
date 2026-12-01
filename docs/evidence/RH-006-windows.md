# RH-006 Windows doğrulaması

1 Aralık 2026 tarihli Windows koşumunun dokuz özgün dosyası arşivlendi. Aşağıdaki komutlar, kanıtın alındığı RH-006 commit’inde aynı kontrolleri yürütür. [Arşiv ve doğrulanan sonuçlar](RH-006/windows/README.md)

Komutları Docker Desktop çalışırken ResearchHub depo kökünde yürütün. Mevcut `.env` ve PostgreSQL birimini kullanın. Geri dönüş çevrimini test paketindeki geçici veritabanı çalıştırır. Kurulum adımları yerel geliştirme veritabanını ileri yükseltir.

## Dal ve migration

```powershell
git status --short
$ExpectedCommit = 'aaba55d017e3517dcb7b175b5fcb6bf372714011'
git fetch origin refs/heads/main:refs/remotes/origin/main
if ($LASTEXITCODE -ne 0) { throw 'Main fetch failed.' }
git merge-base --is-ancestor $ExpectedCommit origin/main
if ($LASTEXITCODE -ne 0) { throw 'Verified commit is missing from origin/main.' }
git switch --detach $ExpectedCommit
if ($LASTEXITCODE -ne 0) { throw 'Verified commit checkout failed.' }
$Commit = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $Commit -ne $ExpectedCommit) {
    throw 'Unexpected RH-006 commit.'
}

$Evidence = Join-Path $env:TEMP ("researchhub-rh006-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $Evidence | Out-Null
$Commit | Set-Content -Encoding utf8 (Join-Path $Evidence 'commit.txt')

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
docker compose up --build -d --wait --wait-timeout 120 backend
if ($LASTEXITCODE -ne 0) { throw 'Backend build or startup failed.' }
docker compose up -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Compose health check failed.' }

$Before = docker compose exec -T backend alembic -c ../database/alembic.ini current
if ($LASTEXITCODE -ne 0 -or ($Before -join '') -notmatch '^(0011_finance_applications|0012_business_procedures)( \(head\))?$') {
    throw 'Check the target database and its starting revision.'
}
$Before | Set-Content -Encoding utf8 (Join-Path $Evidence 'revision-before.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Alembic upgrade failed.' }
$After = docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
if ($LASTEXITCODE -ne 0 -or ($After -join '') -ne '0012_business_procedures (head)') {
    throw 'Expected the RH-006 revision.'
}
$After | Set-Content -Encoding utf8 (Join-Path $Evidence 'revision-after.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini check |
    Tee-Object -FilePath (Join-Path $Evidence 'alembic-check.txt')
if ($LASTEXITCODE -ne 0) { throw 'Alembic detected schema drift.' }
```

## Katalog, CALL, yarış ve servis sağlığı

`$DbUser` ve `$DbName` değerlerini yerel Compose ayarına göre seçin. Ortam ayarlarında özel portlar varsa sağlık adreslerini uyarlayın.

```powershell
$DbUser = 'researchhub'
$DbName = 'researchhub'
$Catalog = Join-Path $Evidence 'catalog.txt'
Get-Content -Raw database/inspect_procedures.sql |
    docker compose exec -T db psql -X -U $DbUser -d $DbName |
    Tee-Object -FilePath $Catalog
if ($LASTEXITCODE -ne 0) { throw 'Procedure catalog inspection failed.' }

$Results = Join-Path $Evidence 'procedure-tests.txt'
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/procedures |
    Tee-Object -FilePath $Results
if ($LASTEXITCODE -ne 0) { throw 'Procedure tests failed.' }
Select-String -Path $Results -Pattern 'RH006_CALL |RH006_AUDIT |RH006_BUDGET ' |
    ForEach-Object { $_.Line.TrimStart('.') } |
    Set-Content -Encoding utf8 (Join-Path $Evidence 'call-results.txt')
Select-String -Path $Results -Pattern 'RH006_RACE ' |
    ForEach-Object { $_.Line.TrimStart('.') } |
    Set-Content -Encoding utf8 (Join-Path $Evidence 'concurrency-results.txt')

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
$Evidence
```

Kanıtta PostgreSQL `18.6`, `0012_business_procedures`, `kind=p` olan beş prosedür ve `kind=f` olan üç yardımcı beklenir. Sekizinde de `security_definer=f` ve `public_execute=f` olmalı. Test çıktısında beş CALL sonucu, beş denetim olayı, dokuz `RH006_RACE` satırı ve 33 geçen test yer almalı. Her yarış satırında A, B ve gözlemci PID’leri ile commit sonrası durum görülebilir. Akademik teslim için dokuz özgün dosyayı BOM ve CRLF ile saklayın. [Arşivlenen dosyalar](RH-006/windows/README.md)
