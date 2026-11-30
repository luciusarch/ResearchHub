# RH-004 Windows doğrulaması

PowerShell komutlarını Windows Docker Desktop çalışırken ResearchHub depo kökünde yürütün. Kanıt klasörü `TEMP` altında açılır. Var olan `.env` dosyasını ve Compose PostgreSQL birimini kullanın. Varsayılandan farklı bir PostgreSQL kullanıcı adı veya veritabanı adı kullanıyorsanız `$DbUser` ve `$DbName` değerlerini uyarlayın.

## Dal, derleme ve ileri migration

Yerel çalışma ağacındaki değişikliklerinizi koruyun. Komutlar mevcut yerel dalı yalnız ileri yönde günceller veya uzak dalı izleyen bir yerel dal oluşturur.

```powershell
git status --short
git fetch origin refs/heads/db/rh-004-integrity:refs/remotes/origin/db/rh-004-integrity
if ($LASTEXITCODE -ne 0) { throw "Could not fetch origin." }
git show-ref --verify --quiet refs/heads/db/rh-004-integrity
if ($LASTEXITCODE -eq 0) {
    git switch db/rh-004-integrity
    if ($LASTEXITCODE -ne 0) { throw "Could not switch to the local RH-004 branch." }
    git merge --ff-only origin/db/rh-004-integrity
    if ($LASTEXITCODE -ne 0) { throw "Local RH-004 branch could not be fast-forwarded." }
} else {
    git switch --track origin/db/rh-004-integrity
    if ($LASTEXITCODE -ne 0) { throw "Could not switch to the published RH-004 branch." }
}
$Head = git rev-parse HEAD
$BranchHead = git rev-parse origin/db/rh-004-integrity
if ($LASTEXITCODE -ne 0) { throw "Published RH-004 commit could not be resolved." }
if ($Head -ne $BranchHead) { throw "Checkout the published RH-004 commit." }
$Head
$Evidence = Join-Path $env:TEMP ("researchhub-rh004-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $Evidence | Out-Null
$Head | Set-Content -Encoding utf8 (Join-Path $Evidence 'commit.txt')

if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Invalid Compose configuration." }
docker compose up --build -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw "Compose deployment failed." }

$BeforeRevision = docker compose exec -T backend alembic -c ../database/alembic.ini current
if ($LASTEXITCODE -ne 0) { throw "Could not read the current revision." }
$BeforeRevision | Tee-Object -FilePath (Join-Path $Evidence 'revision-before.txt')
if (($BeforeRevision -join '') -notmatch '^(0008_currency_codes|0011_finance_applications)( \(head\))?$') {
    throw "Unexpected starting revision. Check the local database before upgrading."
}
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw "Migration failed. Review the reported integrity rule." }
$AfterRevision = docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
if ($LASTEXITCODE -ne 0 -or ($AfterRevision -join '') -ne '0011_finance_applications (head)') {
    throw "Expected the RH-004 head."
}
$AfterRevision | Tee-Object -FilePath (Join-Path $Evidence 'revision-after.txt')
docker compose exec -T backend alembic -c ../database/alembic.ini check |
    Tee-Object -FilePath (Join-Path $Evidence 'alembic-check.txt')
if ($LASTEXITCODE -ne 0) { throw "Alembic detected schema drift." }
```

RH-003’ten ilk geçişte beklenen başlangıç revizyonu `0008_currency_codes`, yeni head ise `0011_finance_applications`. İlk komut farklı bir revizyon gösterirse geçerli dalı ve veritabanını doğrulayın. Ön denetim bir mevcut veri ihlali bildirirse kuralı inceleyin, veriyi yedekleyin ve düzeltmeyi açık bir işlemle uygulayın. Migration yükseltmesini ancak düzeltmenin ardından tekrar çalıştırın. Geri dönüş çevrimini şema paketinin oluşturduğu geçici veritabanına bırakın.

## Katalog ve test kanıtı

```powershell
$DbUser = 'researchhub'
$DbName = 'researchhub'
$Catalog = Join-Path $Evidence 'catalog.txt'
$Checks = 'ck_project_members_interval|ck_project_advisors_interval|ck_tasks_completion|ck_expenses_no_self_approval|ux_project_members_active_leader'
Get-Content -Raw database/inspect_schema.sql |
    docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U $DbUser -d $DbName |
    Set-Content -Encoding utf8 $Catalog
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL catalog inspection failed." }
Select-String -Path $Catalog -Pattern '^PostgreSQL 18\.6', '^0011_finance_applications$', $Checks
Select-String -Path $Catalog -Pattern '^domain_tables$', '^primary_keys\|', '^domain_indexes\|', '^regular_triggers\|', '^integrity_functions\|' -Context 0,1

docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/schema |
    Tee-Object -FilePath (Join-Path $Evidence 'schema-tests.txt')
if ($LASTEXITCODE -ne 0) { throw "Schema regression suite failed." }
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/integrity --ignore=tests/integrity/test_concurrency.py |
    Tee-Object -FilePath (Join-Path $Evidence 'integrity-tests.txt')
if ($LASTEXITCODE -ne 0) { throw "Integrity suite failed." }
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/integrity/test_concurrency.py |
    Tee-Object -FilePath (Join-Path $Evidence 'concurrency-results.txt')
if ($LASTEXITCODE -ne 0) { throw "Concurrent transaction suite failed." }
```

`catalog.txt` gerçek CHECK tanımlarını, kısmi UNIQUE indeks koşulunu, tetikleyici isimlerini, tanımları ve ertelenebilirlik alanlarını içerir. Yarış paketi işlemlerin sonuçlarını ve ayrı oturumdan gözlenen son durumu metin olarak kaydeder.

## Servis sağlığı

```powershell
$Health = Join-Path $Evidence 'health.txt'
docker compose ps | Tee-Object -FilePath $Health
if ($LASTEXITCODE -ne 0) { throw "Could not inspect Compose services." }
$Live = Invoke-RestMethod http://localhost:8000/health/live
$Ready = Invoke-RestMethod http://localhost:8000/health/ready
$Proxy = Invoke-RestMethod http://localhost:5173/health/ready
$HealthOutput = @(
    "Backend live: $($Live.status)"
    "Backend ready: $($Ready.status)"
    "Frontend proxy: $($Proxy.status)"
)
$HealthOutput | Add-Content -Path $Health
$HealthOutput
if ($Live.status -ne 'alive' -or $Ready.status -ne 'ready' -or $Proxy.status -ne 'ready') {
    throw "A health response did not match the expected value."
}
Get-ChildItem $Evidence
```

Kanıt klasöründeki commit, katalog, test ve sağlık dosyalarını gerçek çalıştırma tarihiyle kaydedin. Paylaşmadan önce yalnız doğrulama çıktısı ve sentetik test verisi içerdiğini denetleyin.
