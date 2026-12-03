# RH-017 · Windows tarayıcı kabulü

Git, Node 22.23, Docker Desktop Linux konteynerleri, Docker Compose ve Playwright Chromium kullanın. Portlar 15142 ve 18028 doluysa ikisini de boş portlarla değiştirin. Geçici worktree ile ayrı Compose projesi ve disposable PostgreSQL 18.6 kullanılır. Yerel geliştirme veritabanı ve olağan `.env` korunur. Kurulum kısıtlı `rh_app` ve `rh_credential_reader` LOGIN’leri ile `0022_authentication_access` Alembic başını doğrular.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
function Check($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed ($LASTEXITCODE)" }
}
$commit = "147c85ef7d51781335d1f16dda26b396f5ae417e"
$run = [Guid]::NewGuid().ToString("N").Substring(0,12)
$temp = [IO.Path]::GetTempPath()
$checkout = Join-Path $temp "rh017-checkout-$run"
$evidence = Join-Path $temp "rh017-browser-$run"
$bundle = Join-Path $temp "rh017-bundle-$run"

$ref = "refs/heads/web/rh-017-workspace"
$remoteBranch = @(git ls-remote --heads origin $ref)
Check "Read RH-017 branch"
if ($remoteBranch.Count -eq 0) { $ref = "refs/heads/main" }
git fetch origin $ref
Check "Fetch acceptance history"
git merge-base --is-ancestor $commit FETCH_HEAD
Check "Verify the pinned RH-017 acceptance commit"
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

    $previousWorkspace = $env:RH017_ACCEPTANCE
    $previousFrontend = $env:RH014_FRONTEND_PORT
    $previousBackend = $env:RH014_BACKEND_PORT
    try {
        $env:RH017_ACCEPTANCE = "1"
        $env:RH014_FRONTEND_PORT = "15142"
        $env:RH014_BACKEND_PORT = "18028"
        npm --prefix frontend run test:browser -- $evidence
        Check "Chromium on restricted FastAPI and PostgreSQL"
    } finally {
        $env:RH017_ACCEPTANCE = $previousWorkspace
        $env:RH014_FRONTEND_PORT = $previousFrontend
        $env:RH014_BACKEND_PORT = $previousBackend
    }
    node frontend/scripts/dashboard-evidence.mjs $evidence
    Check "Verify seven existing browser tests"
    node frontend/scripts/opportunity-evidence.mjs $evidence
    Check "Verify three existing opportunity workflow tests"
    node frontend/scripts/workspace-evidence.mjs $evidence
    Check "Verify project workspace results and screenshots"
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
Get-ChildItem -LiteralPath (Join-Path $evidence "screenshots") -File -Filter "rh017-*.png" |
    Copy-Item -Destination $shots
if (@(Get-ChildItem -LiteralPath $bundle -File -Recurse).Count -ne 20) { throw "Unexpected evidence inventory" }
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-017-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $bundle "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip
git worktree remove --force $checkout
Check "Remove the temporary checkout and its node_modules"
Remove-Item -LiteralPath $evidence, $bundle -Recurse
```

Kabul sonunda 13 Node sözleşme testi ve 14 gerçek Chromium testi beklenir. Ortak çalıştırıcı yedi temel ve Dashboard, üç fırsat ve başvuru, dört proje çalışma alanı senaryosunu aynı disposable veritabanında yürütür. Her grubun ayrı API süreç ömrü giriş kotasını korur. Kanıt doğrulayıcı RH-017 gözlem satırlarını, 14 PNG, katalog, revizyon ve servis sağlığını denetler. Masaüstündeki ZIP altı metin ile 14 özgün PNG içerir. SHA-256 çıktısını arşivle birlikte kaydedin. Geçici fixture kimlik bilgileri çalıştırıcı tarafından temizlenir ve ZIP’e alınmaz.

Adımları aynı PowerShell oturumunda yürütün. Bir adım başarısız olursa komutun çıktısını saklayın. Kılavuzdaki sabit commit ile `git rev-parse HEAD` ve `commit.txt` değerlerini karşılaştırın. Bulut sonuçları ve seçili erişilebilirlik ölçümleri bağımsız Windows çalıştırmasından ayrı değerlendirilir. [Bulut kabul kanıtı](RH-017.md)

## Gerçekleşen kabul

13 Node ve 14 Chromium testi ile 20 özgün kanıt dosyası teslim edildi. [Özgün Windows sonuçları](RH-017/windows/README.md)
