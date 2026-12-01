# RH-011 · Windows yeniden üretimi

PowerShell’i `C:\Dev\ResearchHub` içinde açın. Docker Desktop Linux konteynerleri kullanır. Tam deney için başlangıç önerisi dört mantıksal CPU ve 8 GiB Docker belleği. Doğrulanan Windows koşusu 16 CPU ve yaklaşık 3,69 GiB Docker VM belleğiyle altı veri kümesini tamamladı. WSL 2 arka ucunda mevcut `%USERPROFILE%\.wslconfig` dosyasının `[wsl2]` bölümünde `processors=4` ve `memory=8GB` ayarlarını kullanabilirsiniz. WSL yeniden başlatması açık oturumları durdurduğu için bu ayarı deneyden önce yapın. Aynı Windows çalışmasındaki önce/sonra oranlarını değerlendirin. [Bulut metodolojisi](../PERFORMANCE_BENCHMARKS.md)

Özgün kapanış koşusu `1cfe8a4f06afa7c24aa3d870198c0a759474d25a` üzerinde kaydedildi. Yeniden üretimde uygulama dalının doğrulanacak commit’ini başlangıçta sabitleyin. Doğrulanan şema yaşam döngüsünü içeren D commit’i `4abcd8af5c64897c006af2d00001e86c255989b2` bu commit’in atası olmalıdır. Mevcut Compose volume’u ve `.env` dosyası korunur. Aktif geliştirme DB’sine yalnız ileri revizyon uygulanır. Smoke testi, ölçüm ve geri alma ayrı geçici DB’lerde çalışır.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

function Confirm-Native([string]$step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed ($LASTEXITCODE)" }
}

function Save-Evidence([string]$name, $lines) {
    Confirm-Native $name
    [System.IO.File]::WriteAllLines((Join-Path $evidence $name), [string[]]@($lines), $utf8)
}

git status --short
$branch = "perf/rh-011-benchmarks"
git fetch origin "refs/heads/$branch"
Confirm-Native "Git fetch"
$gitHead = git rev-parse FETCH_HEAD
Confirm-Native "Resolve commit"
$commit = $gitHead.Trim()
git merge-base --is-ancestor 4abcd8af5c64897c006af2d00001e86c255989b2 $commit
Confirm-Native "Verify tested migration ancestry"
git switch --detach $commit
Confirm-Native "Git checkout"

$evidence = Join-Path ([System.IO.Path]::GetTempPath()) ("rh011-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $evidence | Out-Null
Save-Evidence "commit.txt" $commit
docker compose config --quiet
Confirm-Native "Compose configuration"
docker compose up --build -d --wait --wait-timeout 120
Confirm-Native "Compose startup"
Save-Evidence "docker-resources.txt" (docker info --format 'CPU={{.NCPU}} memory_bytes={{.MemTotal}}')

Save-Evidence "revision-before.txt" (docker compose exec -T backend alembic -c ../database/alembic.ini current)
Save-Evidence "role-provisioning.txt" (
    Get-Content -Raw database/provision_roles.sql |
        docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
)
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
Confirm-Native "Forward migration"
Save-Evidence "revision-after.txt" (docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads)
Save-Evidence "alembic-check.txt" (docker compose exec -T backend alembic -c ../database/alembic.ini check)
Save-Evidence "catalog.txt" (
    Get-Content -Raw database/inspect_performance.sql |
        docker compose exec -T db sh -ec 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
)
Save-Evidence "performance-tests.txt" (
    docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/performance
)
if (-not (Select-String -Quiet -LiteralPath (Join-Path $evidence "revision-after.txt") -Pattern '0021_performance_indexes')) {
    throw "Unexpected Alembic head"
}
```

Varsayılan `full` altı veri kümesini seçer. Donanım yetersizse yalnız `$mode = "smoke"` ile bir küçük dengeli küme ve tek örnek alınır. Bu sınırlı çıktı tam üç ölçek kabulü için kullanılamaz. Ölçüm bitene kadar geliştirme servislerinde başka yük başlatmayın. Veri tabanı güvenliği için hedef adı CLI tarafından üretilir, mevcut DB ve volume korunur ve ölçümün kendi DB’si sonunda kaldırılır.

```powershell
$mode = "full"
$expectedBlocks = if ($mode -eq "full") { 240 } else { 14 }
$expectedArtifacts = if ($mode -eq "full") { 172 } else { 18 }
$options = @()
if ($mode -eq "smoke") { $options += "--smoke" }
$mount = "${evidence}:/benchmark-evidence"
$out = "/benchmark-evidence/$mode"

$composeArgs = @("compose", "run", "--rm", "--no-deps", "-T", "-e", "APP_ENV=testing", "-v", $mount, "backend")
Save-Evidence "benchmark-log.txt" (
    docker @composeArgs python -m app.benchmark run --phase full --retain page member kanban expense --git-commit $commit --output $out @options
)
Save-Evidence "benchmark-validation.txt" (
    docker @composeArgs python -m app.benchmark validate --output $out
)

$modeDir = Join-Path $evidence $mode
$manifest = Get-Content -Raw -Encoding UTF8 (Join-Path $modeDir "manifest.json") | ConvertFrom-Json
if ($manifest.artifacts.Count -ne $expectedArtifacts) { throw "Unexpected artifact inventory" }
if (@(Get-ChildItem -File -LiteralPath $modeDir).Count -ne ($expectedArtifacts + 1)) {
    throw "Incomplete benchmark files"
}
$results = Get-Content -Raw -Encoding UTF8 (Join-Path $modeDir "benchmark-results.json") | ConvertFrom-Json
$cloud = Get-Content -Raw -Encoding UTF8 docs/evidence/RH-011/benchmark-results.json | ConvertFrom-Json
$expectedCases = if ($mode -eq "full") { 6 } else { 1 }
if ($results.datasets.Count -ne $expectedCases -or $results.git_commit -ne $commit) {
    throw "Unexpected case count or commit"
}
$observed = 0
foreach ($case in $results.datasets) {
    $observed += $case.experiments.Count
    $known = @($cloud.datasets | Where-Object {
        $_.scale -eq $case.scale -and $_.distribution -eq $case.distribution
    })
    if ($known.Count -ne 1 -or $known[0].data.fingerprint -cne $case.data.fingerprint) {
        throw "Dataset fingerprint differs from cloud"
    }
}
if ($observed -ne $expectedBlocks) { throw "Unexpected measured block count" }
if ($mode -eq "full" -and ($results.warmups -ne 2 -or $results.repetitions -ne 7)) {
    throw "Incomplete full experiment"
}

$backendPort = if ($env:BACKEND_PORT) { $env:BACKEND_PORT } else { 8000 }
$frontendPort = if ($env:FRONTEND_PORT) { $env:FRONTEND_PORT } else { 5173 }
Save-Evidence "services.txt" (docker compose ps)
$health = @{
    backend_live = (Invoke-RestMethod "http://127.0.0.1:$backendPort/health/live").status
    backend_ready = (Invoke-RestMethod "http://127.0.0.1:$backendPort/health/ready").status
    frontend_proxy = (Invoke-RestMethod "http://127.0.0.1:$frontendPort/health/ready").status
}
if ($health.backend_live -ne "alive" -or $health.backend_ready -ne "ready" -or $health.frontend_proxy -ne "ready") {
    throw "Service health failed"
}
[System.IO.File]::WriteAllText((Join-Path $evidence "health.json"), ($health | ConvertTo-Json), $utf8)

$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-011-Windows-Evidence-$mode.zip"
Compress-Archive -Path (Join-Path $evidence "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip
```

JSON ve gzip planlarını runner doğrudan yazar. PowerShell yalnız metin kayıtlarını UTF-8’e çevirir. Ölçüm ve ZIP başarılı olduktan sonra geçici kanıt klasörünü silmek isteğe bağlıdır. Normal Compose hizmetlerini kapatmak için `docker compose stop` kullanılabilir. Özgün Windows kaydında iki revizyon çıktısı da `0021_performance_indexes (head)`. Geri alma ve yeniden yükseltme ayrı geçici DB testlerindedir. [Özgün Windows arşivi](RH-011/windows/README.md) · [Bağımsız karşılaştırma](RH-011/windows-comparison.md) · [Bulut ölçüm paketi](RH-011/manifest.json)
