# RH-020 · Windows kabul kılavuzu

Bu kılavuz, bulut kabulünde sınanan **`4c677ff5acc31cd5f5efcbade6dd2a999360d44c`** uygulama commit’ini ayrı bir Git worktree’de açar. PowerShell 7, Git, Docker Desktop Linux konteynerleri, Docker Compose ve Node 22.23 gereklidir. Komutları mevcut ResearchHub checkout’unun kökünde tek PowerShell oturumunda çalıştırın. 15150 veya 18040 kullanımdaysa boş port seçin. İzole Compose projesi rastgele isim ve ayrı bir volume kullanır. Normal checkout, `.env` ve geliştirme veritabanı korunur.

```powershell
$ErrorActionPreference = 'Stop'
$commit = '4c677ff5acc31cd5f5efcbade6dd2a999360d44c'
$root = (git rev-parse --show-toplevel).Trim()
if ($LASTEXITCODE -ne 0) { throw 'ResearchHub checkout gerekli' }
$run = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
$worktree = Join-Path ([IO.Path]::GetTempPath()) "researchhub-rh020-$run"
$files = Join-Path $HOME "ResearchHub-RH-020-Windows-Evidence-$run"
$zip = "$files.zip"
$envNames = @(
  'CI','RH020_ACCEPTANCE','RH020_FOCUS','RH014_BACKEND_PORT','RH014_FRONTEND_PORT',
  'RH014_COMPOSE_OVERRIDE','RH014_CHROMIUM','RH015_ACCEPTANCE','RH016_ACCEPTANCE',
  'RH017_ACCEPTANCE','RH018_ACCEPTANCE','RH019_ACCEPTANCE'
)
$prior = @{}
foreach ($name in $envNames) {
  $prior[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
function Invoke-Logged([string] $file, [scriptblock] $command) {
  & $command 2>&1 | Tee-Object -FilePath (Join-Path $files $file)
  if ($LASTEXITCODE -ne 0) { throw "Başarısız komut. Özgün çıktı: $file" }
}

New-Item -ItemType Directory -Path $files | Out-Null
$pushed = $false
$added = $false
try {
  git -C $root fetch origin feat/rh-020-library-mentor
  if ($LASTEXITCODE -ne 0) { throw 'Özellik dalı okunamadı' }
  git -C $root worktree add --detach $worktree $commit
  if ($LASTEXITCODE -ne 0) { throw 'İzole worktree hazırlanamadı' }
  $added = $true
  Push-Location $worktree
  $pushed = $true
  if ((git rev-parse HEAD).Trim() -ne $commit) { throw 'Kabul commit’i eşleşmedi' }

  foreach ($name in $envNames) {
    [Environment]::SetEnvironmentVariable($name, $null, 'Process')
  }
  $env:CI = '1'
  $env:RH020_ACCEPTANCE = '1'
  $env:RH014_FRONTEND_PORT = '15150'
  $env:RH014_BACKEND_PORT = '18040'

  Invoke-Logged 'npm-install.txt' { npm.cmd --prefix frontend ci --no-audit --no-fund }
  Invoke-Logged 'playwright-install.txt' { node frontend/node_modules/@playwright/test/cli.js install chromium }
  Invoke-Logged 'node-results.txt' { npm.cmd --prefix frontend run contract:test }
  Invoke-Logged 'contract-check.txt' { npm.cmd --prefix frontend run contract:check }
  Invoke-Logged 'build.txt' { npm.cmd --prefix frontend run build }
  Invoke-Logged 'browser-command.txt' { npm.cmd --prefix frontend run test:browser -- $files }
  if ((Get-Content -Raw (Join-Path $files 'commit.txt')).Trim() -ne $commit) {
    throw 'Tarayıcı kanıtındaki commit eşleşmedi'
  }
  Invoke-Logged 'dashboard-validation.txt' { node frontend/scripts/dashboard-evidence.mjs $files }
  Invoke-Logged 'opportunity-validation.txt' { node frontend/scripts/opportunity-evidence.mjs $files }
  Invoke-Logged 'workspace-validation.txt' { node frontend/scripts/workspace-evidence.mjs $files --with-rh020 }
  Invoke-Logged 'budget-validation.txt' { node frontend/scripts/budget-evidence.mjs $files --with-rh020 }
  Invoke-Logged 'team-builder-validation.txt' { node frontend/scripts/team-builder-evidence.mjs $files --with-rh020 }
  Invoke-Logged 'library-mentor-validation.txt' { node frontend/scripts/library-mentor-evidence.mjs $files }

  $source = @(Get-ChildItem -LiteralPath $files -File -Recurse | Sort-Object FullName)
  $inventory = @($source | ForEach-Object {
    $name = [IO.Path]::GetRelativePath($files, $_.FullName).Replace('\', '/')
    [PSCustomObject]@{ path = $name; bytes = $_.Length; sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() }
  })
  $inventoryPath = Join-Path $files 'archive-inventory.json'
  $inventory | ConvertTo-Json | Set-Content -LiteralPath $inventoryPath -Encoding utf8
  [IO.Compression.ZipFile]::CreateFromDirectory($files, $zip)
  $archive = [IO.Compression.ZipFile]::OpenRead($zip)
  try {
    $expected = @($inventory.path + 'archive-inventory.json' | Sort-Object)
    $actual = @($archive.Entries | Where-Object { $_.Name } | ForEach-Object { $_.FullName.Replace('\', '/') } | Sort-Object)
    if (Compare-Object -ReferenceObject $expected -DifferenceObject $actual) { throw 'ZIP envanteri farklı' }
    foreach ($row in $inventory) {
      $entry = $archive.Entries | Where-Object { $_.FullName.Replace('\', '/') -eq $row.path }
      if ($entry.Length -ne $row.bytes) { throw "ZIP bayt sayısı farklı: $($row.path)" }
      $stream = $entry.Open()
      try {
        $digest = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream)).ToLowerInvariant()
        if ($digest -ne $row.sha256) { throw "ZIP SHA-256 farklı: $($row.path)" }
      } finally { $stream.Dispose() }
    }
  } finally { $archive.Dispose() }
  Get-FileHash -LiteralPath $zip -Algorithm SHA256
  Get-Item -LiteralPath $zip | Select-Object Name, Length
} finally {
  foreach ($name in $envNames) {
    [Environment]::SetEnvironmentVariable($name, $prior[$name], 'Process')
  }
  if ($pushed) { Pop-Location }
  if ($added) { git -C $root worktree remove --force $worktree }
  Write-Host "Özgün kanıt dizini: $files"
}
```

Beklenen tarayıcı envanteri 20 önceki senaryo ve yedi RH-020 senaryosudur. Bulutta kullanılan doğrulayıcılar LF/CRLF, `✓`/`ok` ve iki yol ayırıcısıyla sınandı. Arşiv adları ve SHA-256 değerleri komut geri döndüğünde üretilir. Doğrulayıcı veya ZIP işlemi başarısız olursa özgün dosyalar kanıt dizininde kalır. Bağımsız Windows sonucu sonraki incelemede kayda alınır. [Bulut kabulü](RH-020.md)

## Gerçekleşen Windows 5.1 kabulü

PowerShell 5.1 uyumlu betik, göreli yol ve SHA-256 için .NET Framework karşılıklarını kullandı. Özgün kanıtlar başarıyla paketlendi; 27 Chromium ve 26 Node testi geçti. [Windows arşiv incelemesi](RH-020/windows/README.md)
