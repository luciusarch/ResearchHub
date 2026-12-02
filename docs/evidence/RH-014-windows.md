# RH-014 · Windows tarayıcı doğrulaması

Gereksinimler Node 22.12+ veya 24, Git, Docker Desktop Linux konteynerleri ve Docker Compose. Test Chromium’u Windows ana makinesinde Playwright kurar. Depodaki Node imajı ön yüz servisini çalıştırır.

Aşağıdaki komutlar CRLF uyumlu denetimi içeren commit’i açar. `contract:check` LF ve CRLF kopyalarını salt okunur denetler. Yalnız satır sonu farkı için üretim komutu gerekmez. Özgün Windows arşivindeki uygulama kabul commit’i `ad61e9de407260bf0b888ca2ea80c926bb698307` olarak kayıtlıdır. [Özgün Windows kanıtı](RH-014/windows/README.md) · [CRLF regresyon kaydı](RH-014/contract-closure-results.txt)

Otomasyon benzersiz `rh014-<run>` projesi ve ayrı 18025/15139 portları kullanır. Bu proje için geçici boş Compose ortam dosyası oluşturur. Uygulamanın normal `.env` ve veritabanı volume’u korunur. Ayrı kısıtlı LOGIN’ler, geçici imza anahtarı ve sentetik hesaplar otomasyon tarafından hazırlanır.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
function Check($Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed ($LASTEXITCODE)" }
}
git fetch origin refs/heads/main
Check "Fetch main"
$expectedCommit = "162d97972355eaeb7502308266c77129cd1a5d21"
git rev-parse --verify --quiet "$expectedCommit^{commit}" | Out-Null
if ($LASTEXITCODE -eq 0) {
    git merge-base --is-ancestor $expectedCommit FETCH_HEAD
}
if ($LASTEXITCODE -ne 0) {
    git fetch origin refs/heads/docs/rh-014-windows-verification
    Check "Fetch RH-014 closure"
    git merge-base --is-ancestor $expectedCommit FETCH_HEAD
    Check "Check closure history"
}
git switch --detach $expectedCommit
Check "Checkout compatible checker"
$actualCommit = (git rev-parse HEAD).Trim()
Check "Verify checkout"
if ($actualCommit -ne $expectedCommit) { throw "Unexpected application commit" }
npm --prefix frontend ci --no-audit --no-fund
Check "Install locked packages"
npm --prefix frontend run contract:test
Check "OpenAPI compatibility regression"
Push-Location frontend
try {
    npx playwright install chromium
    Check "Install Playwright Chromium"
} finally { Pop-Location }

$run = [Guid]::NewGuid().ToString("N").Substring(0,12)
$evidence = Join-Path ([IO.Path]::GetTempPath()) "rh014-acceptance-$run"
New-Item -ItemType Directory $evidence | Out-Null
$contract = @(npm --prefix frontend run contract:check)
Check "OpenAPI drift"
$contractMarkers = @($contract | Where-Object { $_ -match '^RH014_API ' })
if ($contractMarkers.Count -ne 1) { throw "Missing OpenAPI evidence" }

npm --prefix frontend run test:browser -- $evidence
Check "Chromium against restricted PostgreSQL"
[IO.File]::WriteAllLines((Join-Path $evidence "api-contract-results.txt"), [string[]]$contractMarkers, $utf8)
$log = @(Get-Content -Encoding utf8 (Join-Path $evidence "browser-results.txt"))
if (@($log | Where-Object { $_ -match '^\s*4 passed\b' }).Count -ne 1) { throw "Browser test summary differs" }
$markerCounts = @{ A11Y=4; RESPONSIVE=6; BROWSER=2; AUTH=1; SESSION=1; SECURITY=1 }
foreach ($entry in $markerCounts.GetEnumerator()) {
    if (@($log | Where-Object { $_ -cmatch "^RH014_$($entry.Key) " }).Count -ne $entry.Value) {
        throw "Unexpected $($entry.Key) observation count"
    }
}
$expected = @("commit.txt","revision.txt","catalog.txt","services.txt","browser-results.txt","api-contract-results.txt")
foreach ($file in $expected) {
    if (-not (Test-Path -LiteralPath (Join-Path $evidence $file) -PathType Leaf)) { throw "Missing $file" }
}
$shots = Join-Path $evidence "screenshots"
if (@(Get-ChildItem -LiteralPath $shots -File -Filter "*.png").Count -ne 8) { throw "Missing screenshots" }
if (@(Get-ChildItem -LiteralPath $evidence -File -Recurse).Count -ne 14) { throw "Unexpected evidence files" }
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-014-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $evidence "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip
```

Otomasyon taze DB’yi `0022_authentication_access` revizyonuna getirir ve drift kontrolü yapar. RH-013 hazırlayıcısıyla sentetik hesap üretir, sonra gerçek kısıtlı çalışma zamanı açılır. Dört Chromium testi kimlik doğrulaması, rol, tarayıcı yenilemesi, uygunsuz aktiflik, altı ekran genişliği, klavye ve sağlık aktarımını sınar. Resimler koşu sırasında boş giriş alanları ve sentetik adlarla kaydedilir. ZIP kapsamı altı metin ve sekiz PNG. `finally` bloğu özel geçici hesabın dosyasını ve yalnız oluşturduğu Compose projesinin volume’unu kaldırır. Bir komut hatasında ZIP yerine gerçek hata kaydı incelenir. [Bulut doğrulaması](RH-014.md)
