# RH-015 · Windows tarayıcı doğrulaması

Windows 10/11 üzerinde Git, Node 22.12+ veya 24, Docker Desktop Linux konteynerleri ve Docker Compose kullanın. Portları boş iki değere ayarlayın. Komutlar geçici bir çalışma ağacı, benzersiz bir Compose projesi ve ayrı bir veritabanı oluşturur. Olağan `.env` ve geliştirme volume’u korunur.

Otomasyon PostgreSQL 18.6 üzerinde yönetilen rolleri ve mevcut `0022_authentication_access` revizyonunu hazırlar. Sentetik veriyi yükledikten sonra gerçek `rh_app` ve `rh_credential_reader` bağlantılarıyla API’yi başlatır. Geçici hesap ve imza bilgileri arşive girmez. Başarılı veya başarısız koşu sonunda otomasyon kendi geçici dosyalarını, konteynerlerini ve volume’unu siler.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
function Check($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed ($LASTEXITCODE)" }
}
$commit = "e9a957d634f38de9fc07cfa2dc6b262b5c3a622f"
$run = [Guid]::NewGuid().ToString("N").Substring(0,12)
$temp = [IO.Path]::GetTempPath()
$checkout = Join-Path $temp "rh015-checkout-$run"
$evidence = Join-Path $temp "rh015-browser-$run"
$bundle = Join-Path $temp "rh015-bundle-$run"

git fetch origin refs/heads/main
Check "Fetch main"
git merge-base --is-ancestor $commit FETCH_HEAD
Check "Verify the RH-015 acceptance commit is on main"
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

    $previousDashboard = $env:RH015_ACCEPTANCE
    $previousFrontend = $env:RH014_FRONTEND_PORT
    $previousBackend = $env:RH014_BACKEND_PORT
    try {
        $env:RH015_ACCEPTANCE = "1"
        $env:RH014_FRONTEND_PORT = "15140"
        $env:RH014_BACKEND_PORT = "18026"
        npm --prefix frontend run test:browser -- $evidence
        Check "Chromium on restricted FastAPI and PostgreSQL"
    } finally {
        $env:RH015_ACCEPTANCE = $previousDashboard
        $env:RH014_FRONTEND_PORT = $previousFrontend
        $env:RH014_BACKEND_PORT = $previousBackend
    }
    node frontend/scripts/dashboard-evidence.mjs $evidence
    Check "Verify evidence markers and screenshots"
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
Get-ChildItem -LiteralPath (Join-Path $evidence "screenshots") -File -Filter "dashboard-*.png" |
    Copy-Item -Destination $shots
if (@(Get-ChildItem -LiteralPath $bundle -File -Recurse).Count -ne 14) { throw "Unexpected evidence inventory" }
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-015-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $bundle "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip
git worktree remove --force $checkout
Check "Remove the temporary checkout and its node_modules"
Remove-Item -LiteralPath $evidence, $bundle -Recurse
```

Kabulde dört eski ve üç yeni Chromium testi, 13 Node sözleşme testi, 16 RH-015 tarayıcı gözlemi ve sekiz dashboard PNG dosyası beklenir. Dağılım `KPI 1`, `PROGRESS 1`, `FINANCE 1`, `AUTHZ 1`, `CHANGE 2`, `BROWSER 2`, `RESPONSIVE 6`, `A11Y 1`, `SECURITY 1`. Değişim satırı PostgreSQL → HTTP → UI zincirinde %25,00 → %50,00, bir audit kaydı ve klavyeyle yenileme göstermelidir. Hata ekranı deneyi tarayıcıda taklit edilen 503 ile başlar ve gerçek 200 ile biter.

ZIP, yukarıdaki altı UTF-8 metin dosyasını ve `screenshots/` altındaki `dashboard-{desktop,mobile,tablet,collapsed,currency,member-no-budget,keyboard,mocked-refresh-error}.png` dosyalarını içerir. Tekrar koşusunda üretilen ZIP ile SHA-256 çıktısını saklayın. [Özgün Windows kabulü](RH-015/windows/README.md) · [Bulut ve kanıt envanteri](RH-015.md)

## Docker içinde npm erişimi

İlk kabul girişiminde frontend imajındaki `npm ci`, tarayıcı başlamadan önce `ECONNRESET` ve `network aborted` bildirdi. Sorun yeniden görülürse frontend Dockerfile’ındaki mevcut sabit Node imajıyla konteyner içinden `npm ping` çalıştırıp npm kayıt sunucusu erişimini denetleyin. Proje sahibinin sonraki denemesi PONG döndürdü ve alınan arşiv başarılı koşuyu belgeledi. Kesin ağ kök nedeni belirlenmedi. Olağan TLS doğrulamasını ve kilitli bağımlılıkları kullanın. [Özgün Windows kabulü ve olay kaydı](RH-015/windows/README.md)
