# RH-019 · Windows kabulü

Bu kılavuz, bağımsız Windows doğrulaması için sabit uygulama commit’ini kullanır. Docker Desktop Linux konteynerleri, Docker Compose, Git ve Node 22.23 gereklidir. PowerShell bloğunu tek oturumda çalıştırın. 15149 veya 18039 doluysa boş bir port seçin. Geçici worktree ve ayrı Compose projesi geliştirme veritabanını ve çalışma ağacını korur. Testler sentetik hesaplarla ve kısıtlı `rh_app` ile `rh_credential_reader` LOGIN’leriyle çalışır.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = 'Stop'
$utf8 = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

function Check($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed ($LASTEXITCODE)" }
}

$commit = 'cca5e1f4749a7b4d4118aaaefd868926e3ec27c1'
$run = [Guid]::NewGuid().ToString('N').Substring(0, 12)
$temp = [IO.Path]::GetTempPath()
$checkout = Join-Path $temp "rh019-checkout-$run"
$evidence = Join-Path $temp "rh019-browser-$run"
$bundle = Join-Path $temp "rh019-bundle-$run"
$ref = 'refs/heads/feat/rh-019-team-builder'
$branch = @(git ls-remote --heads origin $ref)
Check 'Read RH-019 branch'
if ($branch.Count -eq 0) { $ref = 'refs/heads/main' }
git fetch origin $ref
Check 'Fetch acceptance history'
git merge-base --is-ancestor $commit FETCH_HEAD
Check 'Verify pinned application commit'
git worktree add --detach $checkout $commit
Check 'Open isolated application checkout'

Push-Location $checkout
try {
    $head = (git rev-parse HEAD).Trim()
    Check 'Read application commit'
    if ($head -ne $commit) { throw 'Unexpected application commit' }
    npm --prefix frontend ci --no-audit --no-fund
    Check 'Install locked packages'
    New-Item -ItemType Directory $evidence | Out-Null
    $contract = @(npm --prefix frontend run contract:check)
    Check 'OpenAPI drift'
    $contractTests = @(npm --prefix frontend run contract:test)
    Check 'Node contract tests'
    [IO.File]::WriteAllLines((Join-Path $evidence 'api-contract-results.txt'), [string[]]($contract + $contractTests), $utf8)

    Push-Location frontend
    try {
        npx playwright install chromium
        Check 'Install Playwright Chromium'
    } finally { Pop-Location }

    $settings = @{
        RH018_ACCEPTANCE = '1'
        RH019_ACCEPTANCE = '1'
        RH014_FRONTEND_PORT = '15149'
        RH014_BACKEND_PORT = '18039'
        RH014_COMPOSE_OVERRIDE = $null
        RH014_CHROMIUM = $null
    }
    $previous = @{}
    foreach ($key in $settings.Keys) { $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process') }
    try {
        foreach ($key in $settings.Keys) { [Environment]::SetEnvironmentVariable($key, $settings[$key], 'Process') }
        npm --prefix frontend run test:browser -- $evidence
        Check 'Chromium on restricted FastAPI and PostgreSQL'
    } finally {
        foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process') }
    }

    $validation = @()
    $validation += @(node frontend/scripts/dashboard-evidence.mjs $evidence)
    Check 'RH-015 browser evidence'
    $validation += @(node frontend/scripts/opportunity-evidence.mjs $evidence)
    Check 'RH-016 browser evidence'
    $validation += @(node frontend/scripts/workspace-evidence.mjs $evidence --with-budget --with-team-builder)
    Check 'RH-017 browser evidence'
    $validation += @(node frontend/scripts/budget-evidence.mjs $evidence --with-team-builder)
    Check 'RH-018 browser evidence'
    # The pinned application commit predates the cross-platform parser fix.
    $validator = Join-Path $checkout 'frontend/scripts/team-builder-evidence.mjs'
    $fixed = Join-Path $checkout 'frontend/scripts/team-builder-evidence-windows-temp.mjs'
    if (Test-Path $fixed) { throw 'Temporary validator already exists' }
    $source = [IO.File]::ReadAllText($validator)
    $old = @'
assert.equal((teamGroup.match(/✓[^\r\n]*e2e\/team-builder\.spec\.ts:/g) || []).length, 2)
'@
    $new = @'
// Playwright uses a checkmark and slash on Linux, and ok and backslash on Windows.
const successfulTeamTests = [...teamGroup.matchAll(/^[ \t]*(?:\u2713|ok)[ \t]+([12])[ \t]+e2e[\\/]team-builder\.spec\.ts:\d+:\d+[^\r\n]*$/gm)]
assert.deepEqual(successfulTeamTests.map(m => Number(m[1])).sort(), [1, 2], 'Two distinct Team Builder successes required')
'@
    if (-not $source.Contains($old)) { throw 'Unexpected pinned validator' }
    [IO.File]::WriteAllText($fixed, $source.Replace($old, $new), $utf8)
    try {
        $validation += @(node $fixed $evidence)
        Check 'RH-019 browser evidence'
    } finally { Remove-Item -LiteralPath $fixed }
    [IO.File]::WriteAllLines((Join-Path $evidence 'browser-validation.txt'), [string[]]$validation, $utf8)
    if ((Get-Content -Raw -Encoding utf8 (Join-Path $evidence 'commit.txt')).Trim() -ne $commit) {
        throw 'Unexpected evidence commit'
    }
} finally { Pop-Location }

$files = @(
    'commit.txt', 'revision.txt', 'catalog.txt', 'services.txt',
    'browser-results.txt', 'api-contract-results.txt', 'browser-validation.txt',
    'screenshots/rh019-consent-regranted.png',
    'screenshots/rh019-ranking-desktop.png',
    'screenshots/rh019-ranking-mobile.png'
)
New-Item -ItemType Directory -Path (Join-Path $bundle 'screenshots') | Out-Null
foreach ($file in $files) {
    Copy-Item -LiteralPath (Join-Path $evidence $file) -Destination (Join-Path $bundle $file)
}
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$zip = Join-Path $desktop "ResearchHub-RH-019-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $bundle '*') -DestinationPath $zip
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead($zip)
try {
    $actual = @($archive.Entries | Where-Object { $_.Name } | ForEach-Object { $_.FullName.Replace('\', '/') })
    if ($actual.Count -ne 10 -or (Compare-Object -ReferenceObject $files -DifferenceObject $actual)) {
        throw 'Unexpected ZIP inventory'
    }
} finally { $archive.Dispose() }
Get-Item -LiteralPath $zip | Select-Object Name, Length
Get-FileHash -Algorithm SHA256 -LiteralPath $zip
git worktree remove --force $checkout
Check 'Remove temporary worktree'
Remove-Item -LiteralPath $evidence, $bundle -Recurse
```

Beklenen koşu 15 Node testi ve 20 Chromium testidir. Arşiv, bloktaki yedi özgün metin dosyasını ve üç RH-019 PNG’yi içerir. Test süreleri ve PostgreSQL oturum kimlikleri koşuya göre değişebilir. Windows kabulü, ZIP içeriği, commit, dosya boyutu ve SHA-256 değeri bağımsız koşudan sonra doğrulanınca kayda alınır.

## Gerçekleşen kabul ve doğrulayıcı uyumluluğu

Sabit uygulama commit’i üzerinde 15 Node ve 20 Chromium testi geçti. Yukarıdaki geçici parser uyarlaması, özgün Windows çıktısını değiştirmez; kalıcı düzeltme kapanış dalında test edilir. Dört yeni doğrulayıcı testi ayrı kapanış regresyonudur. [Windows kanıtı](RH-019/windows/README.md)
