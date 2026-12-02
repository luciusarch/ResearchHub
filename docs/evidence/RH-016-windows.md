# RH-016 · Windows tarayıcı doğrulaması

Windows üzerinde Git, kilit dosyasına uygun Node sürümü, Docker Desktop Linux konteynerleri, Docker Compose ve Playwright Chromium kullanın. Aşağıdaki varsayılan portları boş portlarla değiştirebilirsiniz. Komutlar geçici çalışma ağacı, ayrı Compose projesi ve disposable PostgreSQL 18.6 veritabanı oluşturur. Olağan `.env` ve geliştirme volume’u korunur. Çalıştırıcı `0022_authentication_access` başını doğrular ve test API’sini `rh_app` ile `rh_credential_reader` üzerinden çalıştırır.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
function Check($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed ($LASTEXITCODE)" }
}
$commit = "cd80cf848a8895541560921406ee778ea0e05625"
$run = [Guid]::NewGuid().ToString("N").Substring(0,12)
$temp = [IO.Path]::GetTempPath()
$checkout = Join-Path $temp "rh016-checkout-$run"
$evidence = Join-Path $temp "rh016-browser-$run"
$bundle = Join-Path $temp "rh016-bundle-$run"

git fetch origin refs/heads/web/rh-016-opportunities-applications
Check "Fetch RH-016"
git merge-base --is-ancestor $commit FETCH_HEAD
Check "Verify the RH-016 acceptance commit belongs to the RH-016 branch"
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

    $previousDashboard = $env:RH016_ACCEPTANCE
    $previousFrontend = $env:RH014_FRONTEND_PORT
    $previousBackend = $env:RH014_BACKEND_PORT
    try {
        $env:RH016_ACCEPTANCE = "1"
        $env:RH014_FRONTEND_PORT = "15141"
        $env:RH014_BACKEND_PORT = "18027"
        npm --prefix frontend run test:browser -- $evidence
        Check "Chromium on restricted FastAPI and PostgreSQL"
    } finally {
        $env:RH016_ACCEPTANCE = $previousDashboard
        $env:RH014_FRONTEND_PORT = $previousFrontend
        $env:RH014_BACKEND_PORT = $previousBackend
    }
    node frontend/scripts/dashboard-evidence.mjs $evidence
    Check "Verify seven existing browser tests"
    node frontend/scripts/opportunity-evidence.mjs $evidence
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
Get-ChildItem -LiteralPath (Join-Path $evidence "screenshots") -File -Filter "rh016-*.png" |
    Copy-Item -Destination $shots
if (@(Get-ChildItem -LiteralPath $bundle -File -Recurse).Count -ne 16) { throw "Unexpected evidence inventory" }
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-016-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $bundle "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip
git worktree remove --force $checkout
Check "Remove the temporary checkout and its node_modules"
Remove-Item -LiteralPath $evidence, $bundle -Recurse
```

Kabulde yedi mevcut Chromium testi, üç yeni RH-016 senaryosu ve 13 Node sözleşme testi beklenir. Kanıt komutu RH-016 işaretleri ve 10 ekran görüntüsünü kontrol eder. Altı metin ve 10 özgün PNG masaüstündeki ZIP’e girer. Tarayıcı grupları aynı yalıtılmış PostgreSQL’i paylaşır. Ayrı API başlangıcı uygulamanın doğal giriş kotasını test grupları arasında yalıtır. Otomasyon yalnız kendi oluşturduğu geçici kimlik dosyaları ve test volume’unu kaldırır.

Yeni grupta 38 beklenen işaret var. Dört görünümde altışar RESPONSIVE, iki A11Y ve OPPORTUNITY, SEARCH, PAGINATION, SUBMIT, READBACK, DATABASE, DUPLICATE, CLOSED, AUTHZ, RECONCILE, SECURITY, BROWSER için birer satır. Kayıp yanıt deneyi Playwright enjeksiyonu ile gerçek commit’i ayırır. Testte kullanılan sırlar ZIP’e girmez.

`npm ci` ve Docker derlemesi geçici `ECONNRESET` ile durursa sabit frontend Node imajından `npm ping` ile kayıt sunucusuna erişimi sınayın. Olağan TLS doğrulamasını ve kilitli bağımlılıkları koruyun. Bulut kayıtları Windows kabulünden ayrı değerlendirilir. [Bulut kabul kanıtı](RH-016.md)

## Çalışma ağacı ve PowerShell oturumu

Hazırlık ve kabul komutlarını aynı PowerShell oturumunda baştan sona çalıştırın. `Unexpected application commit` görürseniz `git rev-parse HEAD` ile kılavuzdaki `$commit` eşleşmesini ve `$checkout` dizininde olduğunuzu denetleyin. `Path` değeri boşsa `$checkout`, `$evidence` ve `$bundle` değişkenleri hazırlanan oturumda tanımlanır. Bu durumda hazırlık bloğunu yeniden çalıştırın. [Başarılı özgün Windows arşivi](RH-016/windows/README.md)
