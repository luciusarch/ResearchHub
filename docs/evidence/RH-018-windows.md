# RH-018 · Windows bütçe tarayıcı kabulü

Git, kilit dosyasına uygun Node 22.23, Docker Desktop Linux konteynerleri, Docker Compose ve Chromium kullanın. 15143 ve 18029 doluysa başka boş portlar seçin. Bütün bloğu aynı PowerShell oturumunda yürütün. Geçici worktree, ayrı Compose projesi, disposable PostgreSQL 18.6 ve geçici test kimlikleri kullanılır. Olağan çalışma ağacı, `.env`, geliştirme veritabanı ve Docker volume’ları korunur. API `rh_app` ve `rh_credential_reader` üzerinden çalışır.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
function Check($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed ($LASTEXITCODE)" }
}
$commit = "f65d722385a6d2a43cc6e7a1e795d76a68b6f52c"
$run = [Guid]::NewGuid().ToString("N").Substring(0,12)
$temp = [IO.Path]::GetTempPath()
$checkout = Join-Path $temp "rh018-checkout-$run"
$evidence = Join-Path $temp "rh018-browser-$run"
$bundle = Join-Path $temp "rh018-bundle-$run"

$ref = "refs/heads/web/rh-018-budget"
$remoteBranch = @(git ls-remote --heads origin $ref)
Check "Read RH-018 branch"
if ($remoteBranch.Count -eq 0) { $ref = "refs/heads/main" }
git fetch origin $ref
Check "Fetch acceptance history"
git merge-base --is-ancestor $commit FETCH_HEAD
Check "Verify the pinned RH-018 acceptance commit"
git worktree add --detach $checkout $commit
Check "Open isolated application checkout"
Push-Location $checkout
try {
    if ((git rev-parse HEAD).Trim() -ne $commit) { throw "Unexpected application commit" }
    npm --prefix frontend ci --no-audit --no-fund
    Check "Install locked packages"
    New-Item -ItemType Directory $evidence | Out-Null
    $contract = @(npm --prefix frontend run contract:check)
    Check "OpenAPI drift"
    $contractTests = @(npm --prefix frontend run contract:test)
    Check "OpenAPI LF, CRLF, semantic drift and dictionary tests"
    [IO.File]::WriteAllLines((Join-Path $evidence "api-contract-results.txt"), [string[]]($contract + $contractTests), $utf8)
    Push-Location frontend
    try {
        npx playwright install chromium
        Check "Install Playwright Chromium"
    } finally { Pop-Location }

    Write-Host "READY $commit $checkout"

    $previousBudget = $env:RH018_ACCEPTANCE
    $previousFrontend = $env:RH014_FRONTEND_PORT
    $previousBackend = $env:RH014_BACKEND_PORT
    $previousOverride = $env:RH014_COMPOSE_OVERRIDE
    $previousChromium = $env:RH014_CHROMIUM
    try {
        $env:RH014_COMPOSE_OVERRIDE = $null
        $env:RH014_CHROMIUM = $null
        $env:RH018_ACCEPTANCE = "1"
        $env:RH014_FRONTEND_PORT = "15143"
        $env:RH014_BACKEND_PORT = "18029"
        npm --prefix frontend run test:browser -- $evidence
        Check "Chromium on restricted FastAPI and PostgreSQL"
    } finally {
        $env:RH018_ACCEPTANCE = $previousBudget
        $env:RH014_FRONTEND_PORT = $previousFrontend
        $env:RH014_BACKEND_PORT = $previousBackend
        $env:RH014_COMPOSE_OVERRIDE = $previousOverride
        $env:RH014_CHROMIUM = $previousChromium
    }
    node frontend/scripts/dashboard-evidence.mjs $evidence
    Check "Verify seven existing browser tests"
    node frontend/scripts/opportunity-evidence.mjs $evidence
    Check "Verify three existing opportunity workflow tests"
    node frontend/scripts/workspace-evidence.mjs $evidence --with-budget
    Check "Verify four existing workspace tests"
    node frontend/scripts/budget-evidence.mjs $evidence
    Check "Verify budget results and screenshots"
    if ((Get-Content -Raw -Encoding utf8 (Join-Path $evidence "commit.txt")).Trim() -ne $commit) {
        throw "Unexpected evidence commit"
    }
} finally { Pop-Location }

$shots = Join-Path $bundle "screenshots"
New-Item -ItemType Directory -Force $shots | Out-Null
$textFiles = @("commit.txt","revision.txt","catalog.txt","services.txt","browser-results.txt","api-contract-results.txt")
foreach ($file in $textFiles) {
    Copy-Item -LiteralPath (Join-Path $evidence $file) -Destination $bundle
}
Get-ChildItem -LiteralPath (Join-Path $evidence "screenshots") -File -Filter "rh018-*.png" |
    Copy-Item -Destination $shots
if (@(Get-ChildItem -LiteralPath $bundle -File -Recurse).Count -ne 17) { throw "Unexpected evidence inventory" }
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-018-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $bundle "*") -DestinationPath $zip
if ((Get-Item -LiteralPath $zip).Length -le 0) { throw "Empty evidence archive" }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead($zip)
try {
    if (@($archive.Entries | Where-Object { $_.Name }).Count -ne 17) { throw "Unexpected ZIP inventory" }
} finally { $archive.Dispose() }
Get-Item -LiteralPath $zip | Select-Object Name, Length
Get-FileHash -Algorithm SHA256 -LiteralPath $zip
git worktree remove --force $checkout
Check "Remove the temporary checkout and its node_modules"
Remove-Item -LiteralPath $evidence, $bundle -Recurse
```

PowerShell komutları 13 Node sözleşme testi ve 18 gerçek Chromium testi bekler. Dört doğrulayıcı önceki 14 tarayıcı testini ve dört finans senaryosunu denetler. Kanıt ZIP’i altı özgün metin ve 11 RH-018 PNG olmak üzere 17 dosya içerir. Eşzamanlılık gözlemi özgün `browser-results.txt` içindedir. PostgreSQL oturum kimlikleri ve süreler koşuya göre değişebilir. Masaüstü ZIP’inin boyutu ve SHA-256 değeri çıktı olarak kaydedilir. [Bulut kabulü](RH-018.md)

## Sorun giderme

Değişkenler aynı PowerShell oturumunda hazırlanır. READY satırından önce hiçbir kabul çıktısı beklemeyin. `Unexpected application commit` için çalışma yolunu ve `git rev-parse HEAD` değerini kontrol edin. Boş Path hatasında hazırlık bloğunu aynı oturumda baştan çalıştırın. Çalıştırıcı kendi geçici konteyner ve test volume’uyla sınırlıdır.

Paket kurulumunda `EIDLETIMEOUT` veya `ECONNRESET` görülürse asıl npm çıktısını saklayın. Ev sahibi terminalde ve aynı sabit Node imajında `npm ping` ile temel kayıt sunucusu erişimini kontrol edin. Ping başarısı dosya indirmelerinin hepsini doğrulamaz. Kilitli paketleri, Docker önbelleğini ve TLS doğrulamasını koruyun. Önceki RH-017 Windows kapanışında paket indirme zaman aşımından sonraki yeniden koşu uygulama değişikliği olmadan geçti. Yeni sonuç, kendi CI kaydı üzerinden değerlendirilir. [RH-017 Windows arşivi](RH-017/windows/README.md)


```powershell
npm ping
docker run --rm node:22.23.0-bookworm-slim@sha256:d9f850096136edbc402debdd8729579a288aac64574ada0ff4db26b6ae58b0b2 npm ping
```

## Gerçekleşen kabul

13 Node, 18 Chromium ve 17 özgün dosya teslim edildi. [Windows sonuçları](RH-018/windows/README.md)
