# RH-013 · Windows doğrulaması

Docker Desktop Linux konteynerleri gerekir. Bu komutlar benzersiz Compose projesi ve ayrılmış 18013/15131 portlarını kullanır. Kullanıcının normal `.env` ve veritabanı volume’u korunur. Kapanış ZIP’i yalnız doğrulanmış, gizli değer içermeyen sonuçları kapsar.

Tekrar üretim, `main` üzerindeki doğrulanmış PR #24 birleşim commit’ine sabitlenir. Özgün Windows arşivinin `commit.txt` kaydı uygulama başı `9fb9994d470afbafea8bb132dd958df1c561294b` değerini taşır. [Birleşen uygulama PR’ı](https://github.com/luciusarch/ResearchHub/pull/24) · [Özgün Windows kanıtı](RH-013/windows/README.md)

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
function Check($step) { if ($LASTEXITCODE -ne 0) { throw "$step failed ($LASTEXITCODE)" } }
function Save($name,$values) {
    [IO.File]::WriteAllLines((Join-Path $evidence $name), [string[]]@($values), $utf8)
}
function Secret32 {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
}

git fetch origin refs/heads/main
Check "Fetch main"
$expectedCommit = "7d860d3d8c3ca1f4ea877d89666f2b83e22bbf0a"
git merge-base --is-ancestor $expectedCommit FETCH_HEAD
Check "Verified merge history"
git switch --detach $expectedCommit
Check "Checkout"
$commit = (git rev-parse HEAD).Trim()
Check "Revision"
if ($commit -ne $expectedCommit) { throw "Unexpected checkout revision" }
$run = [Guid]::NewGuid().ToString('N').Substring(0,12)
$evidence = Join-Path ([IO.Path]::GetTempPath()) "rh013-evidence-$run"
$private = Join-Path ([IO.Path]::GetTempPath()) "rh013-private-$run"
New-Item -ItemType Directory $evidence,$private | Out-Null
Save "commit.txt" $commit
$env:POSTGRES_DB = "researchhub_seed_rh013_$run"
$env:POSTGRES_USER = "researchhub"
$env:POSTGRES_PASSWORD = Secret32
$env:APP_ENV = "development"
$env:BACKEND_PORT = "18013"
$env:FRONTEND_PORT = "15131"
$env:ALLOWED_ORIGINS = '["http://localhost:15131","http://127.0.0.1:15131"]'
$isolatedEnv = Join-Path $private "compose.env"
[IO.File]::WriteAllText($isolatedEnv,"",$utf8)
$base = @("compose","--env-file",$isolatedEnv,"-p","rh013-$run","-f","compose.yaml")
$runtime = $base + @("-f","compose.runtime.yaml")
$psql = @("psql","-X","-v","ON_ERROR_STOP=1","-U",$env:POSTGRES_USER,"-d",$env:POSTGRES_DB)
$mount = "${private}:/scratch"
$pythonPath = "PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests"

docker @base config --quiet
Check "Compose configuration"
docker @base up -d --build --wait --wait-timeout 120
Check "Isolated Compose startup"
$roles = Get-Content -Raw database/provision_roles.sql | docker @base exec -T db @psql
Check "Managed roles"
Save "roles.txt" $roles
docker @base exec -T backend alembic -c ../database/alembic.ini upgrade head
Check "Fresh fixture migration"
$revision = docker @base exec -T backend alembic -c ../database/alembic.ini current --check-heads
Check "Head"
if ($revision -notmatch '0022_authentication_access') { throw "Unexpected database head" }
Save "revision.txt" $revision
$drift = docker @base exec -T backend alembic -c ../database/alembic.ini check
Check "Schema drift"
Save "alembic-check.txt" $drift

$results = docker @base exec -T -e APP_ENV=testing backend python -m pytest -q -s --tb=short tests/core_api
Check "Focused core API tests"
$summary = @($results | Where-Object { $_ -match '^20 passed\b' })
if ($summary.Count -ne 1) { throw "Unexpected focused test count" }
Save "test-summary.txt" $summary
foreach ($entry in @(
    @{Marker="HTTP"; File="http-results.txt"; Count=1},
    @{Marker="COMMAND"; File="command-results.txt"; Count=4},
    @{Marker="REPORT"; File="report-results.txt"; Count=2},
    @{Marker="AUTHZ"; File="authorization-results.txt"; Count=3},
    @{Marker="TRANSACTION"; File="transaction-results.txt"; Count=4},
    @{Marker="CONCURRENCY"; File="concurrency-results.txt"; Count=4},
    @{Marker="SECURITY"; File="security-results.txt"; Count=2}
)) {
    $pattern = '^\.*RH013_' + $entry.Marker + ' '
    $records = @($results | Where-Object { $_ -cmatch $pattern } | ForEach-Object { $_ -replace '^\.+','' })
    if ($records.Count -ne $entry.Count) { throw "Unexpected $($entry.Marker) record count" }
    Save $entry.File $records
}
Remove-Variable results
```

Gerçek ağ kabulü için aşağıdaki hazırlayıcı, taze seed öncesi durumu doğrular, smoke veri setini yükleyip manifest parmak izini kaydeder ve yalnız seçilen sentetik hesapların parola hash’lerini ek olarak ayarlar. Özel çalışma dosyası kanıt klasörünün dışında kalır. Login kimlikleri testler bittikten sonra ayarlanır.

```powershell
$prepared = docker @base run --rm --no-deps -T -v $mount -e APP_ENV=testing -e $pythonPath backend python -m core_api.runtime_smoke prepare --database $env:POSTGRES_DB --state /scratch/fixture.json
Check "Smoke fixture"
$env:RH_APP_PASSWORD = Secret32
$env:RH_CREDENTIALS_PASSWORD = Secret32
$env:RH_AUTH_SIGNING_KEY = Secret32
@(
    "ALTER ROLE rh_app LOGIN PASSWORD '$env:RH_APP_PASSWORD';"
    "ALTER ROLE rh_credential_reader LOGIN PASSWORD '$env:RH_CREDENTIALS_PASSWORD';"
) | docker @base exec -T db @psql | Out-Null
Check "Restricted temporary logins"
$catalog = Get-Content -Raw database/inspect_authentication.sql | docker @base exec -T db @psql
Check "Catalog"
Save "catalog.txt" $catalog

docker @runtime config --quiet
Check "Runtime configuration"
docker @runtime up -d --no-build --wait --wait-timeout 90
Check "Restricted Compose"
$observed = docker @runtime run --rm --no-deps -T -v $mount -e $pythonPath backend python -m core_api.runtime_smoke exercise --state /scratch/fixture.json
Check "Real HTTP smoke"
$safeRuntime = @(@($prepared) + @($observed) | Where-Object { $_ -cmatch '^RH013_RUNTIME ' })
if ($safeRuntime.Count -ne 2) { throw "Incomplete runtime observations" }
Save "runtime-results.txt" $safeRuntime
$services = docker @runtime ps
Check "Service health"
$proxy = (Invoke-RestMethod "http://127.0.0.1:15131/health/ready").status
if ($proxy -ne 'ready') { throw "Frontend readiness failed" }
Save "services.txt" (@($services) + "frontend_proxy=$proxy")

if (@(Get-ChildItem -File -LiteralPath $evidence).Count -ne 15) { throw "Incomplete evidence files" }
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-013-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $evidence "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip

docker @base down --volumes
Check "Isolated project cleanup"
Remove-Item (Join-Path $private "fixture.json") -ErrorAction SilentlyContinue
Remove-Item $isolatedEnv
Remove-Item $private
'POSTGRES_PASSWORD','RH_APP_PASSWORD','RH_CREDENTIALS_PASSWORD','RH_AUTH_SIGNING_KEY' |
    ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
```

Hata oluşursa ZIP üretmeden önce durun. Benzersiz proje ve geçici sır klasörü aynı son blokla kaldırılabilir. Ürün, test ve çalışma zamanı kabulü [bulut kanıtında](RH-013.md) ayrı ayrı kaydedilir.
