# RH-021 · Windows PowerShell 5.1 kabul kılavuzu

Windows PowerShell 5.1, Git, Docker Desktop Linux konteynerleri, Docker Compose ve Node 22 kullanın. Tek PowerShell oturumunda çalıştırın. 15151 ve 18041 boş olmalıdır. Tarayıcı koşucusu rastgele adlı bir Compose projesi ve geçici PostgreSQL volume’u kullanır. Normal checkout, `.env` ve geliştirme veritabanı korunur. Uygulama commit’i `038c673821612cfe17b0c586c207871a36526fa8`.

```powershell
$ErrorActionPreference = 'Stop'
$root = 'C:\Dev\ResearchHub'
$commit = '038c673821612cfe17b0c586c207871a36526fa8'
$run = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
$worktree = Join-Path ([IO.Path]::GetTempPath()) "researchhub-rh021-$run"
$files = Join-Path ([IO.Path]::GetTempPath()) "ResearchHub-RH-021-Windows-Evidence-$run"
$zip = "$files.zip"
$utf8 = New-Object System.Text.UTF8Encoding($false)
$priorConsoleEncoding = [Console]::OutputEncoding
$names = @(
  'CI','RH021_ACCEPTANCE','RH021_FOCUS','RH020_ACCEPTANCE','RH020_FOCUS',
  'RH014_BACKEND_PORT','RH014_FRONTEND_PORT','RH014_COMPOSE_OVERRIDE','RH014_CHROMIUM',
  'RH015_ACCEPTANCE','RH016_ACCEPTANCE','RH017_ACCEPTANCE','RH018_ACCEPTANCE','RH019_ACCEPTANCE'
)
$prior = @{}
foreach ($name in $names) {
  $prior[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

function Invoke-Logged($file, $program, [string[]] $arguments) {
  $oldPreference = $ErrorActionPreference
  try {
    $null = Get-Command -Name $program -ErrorAction Stop
    $ErrorActionPreference = 'Continue'
    $output = @(& $program @arguments 2>&1)
    $code = $LASTEXITCODE
  } finally { $ErrorActionPreference = $oldPreference }
  $lines = @($output | ForEach-Object { $_.ToString() })
  [IO.File]::WriteAllLines((Join-Path $files $file), [string[]] $lines, $utf8)
  if ($code -ne 0) { throw "$program başarısız ($code). Çıktı $file" }
}

function Get-StreamDigest([IO.Stream] $stream) {
  $algorithm = [Security.Cryptography.SHA256]::Create()
  try { [BitConverter]::ToString($algorithm.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
  finally { $algorithm.Dispose() }
}
function Get-FileDigest($path) {
  $stream = [IO.File]::OpenRead($path)
  try { Get-StreamDigest $stream } finally { $stream.Dispose() }
}

New-Item -ItemType Directory -Path $files | Out-Null
$pushed = $false
$passed = $false
try {
  [Console]::OutputEncoding = $utf8
  Invoke-Logged 'fetch.txt' git @('-C',$root,'fetch','origin','feat/rh-021-analytics')
  Invoke-Logged 'worktree.txt' git @('-C',$root,'worktree','add','--detach',$worktree,$commit)
  Push-Location $worktree
  $pushed = $true
  Invoke-Logged 'head.txt' git @('rev-parse','HEAD')
  if ([IO.File]::ReadAllText((Join-Path $files 'head.txt')).Trim() -ne $commit) { throw 'Kabul commit’i eşleşmedi' }
  Invoke-Logged 'git-status.txt' git @('status','--porcelain')
  if ((Get-Item -LiteralPath (Join-Path $files 'git-status.txt')).Length -ne 0) { throw 'Worktree temiz olmalı' }

  foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $null, 'Process') }
  $env:CI = '1'
  $env:RH021_ACCEPTANCE = '1'
  $env:RH014_FRONTEND_PORT = '15151'
  $env:RH014_BACKEND_PORT = '18041'

  Invoke-Logged 'docker.txt' docker @('info','--format','{{.OSType}}')
  if ([IO.File]::ReadAllText((Join-Path $files 'docker.txt')).Trim() -ne 'linux') { throw 'Docker Desktop Linux gerekli' }
  Invoke-Logged 'npm-install.txt' npm.cmd @('--prefix','frontend','ci','--no-audit','--no-fund')
  Invoke-Logged 'playwright-install.txt' node @('frontend/node_modules/@playwright/test/cli.js','install','chromium')
  Invoke-Logged 'node-results.txt' npm.cmd @('--prefix','frontend','run','contract:test')
  Invoke-Logged 'contract-check.txt' npm.cmd @('--prefix','frontend','run','contract:check')
  Invoke-Logged 'build.txt' npm.cmd @('--prefix','frontend','run','build')
  Invoke-Logged 'browser-command.txt' npm.cmd @('--prefix','frontend','run','test:browser','--',$files)
  if ([IO.File]::ReadAllText((Join-Path $files 'commit.txt')).Trim() -ne $commit) { throw 'Tarayıcı commit’i eşleşmedi' }
  foreach ($name in @('dashboard','opportunity','workspace','budget','team-builder','library-mentor','analytics')) {
    $validatorArgs = @("frontend/scripts/$name-evidence.mjs", $files)
    if ($name -in @('workspace','budget','team-builder','library-mentor')) { $validatorArgs += '--with-rh021' }
    Invoke-Logged "$name-validation.txt" node $validatorArgs
  }

  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $prefix = [IO.Path]::GetFullPath($files).TrimEnd('\') + '\'
  $inventory = @(Get-ChildItem -LiteralPath $files -File -Recurse | Sort-Object FullName | ForEach-Object {
    $absolute = [IO.Path]::GetFullPath($_.FullName)
    if (-not $absolute.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Arşiv kökü dışında dosya' }
    [PSCustomObject]@{
      path = $absolute.Substring($prefix.Length).Replace('\', '/')
      bytes = $_.Length
      sha256 = Get-FileDigest $absolute
    }
  })
  $manifest = 'archive-inventory.json'
  $manifestPath = Join-Path $files $manifest
  [IO.File]::WriteAllText($manifestPath, (ConvertTo-Json -InputObject $inventory -Depth 4), $utf8)
  $expected = @{}
  foreach ($row in $inventory + @([PSCustomObject]@{
    path = $manifest
    bytes = (Get-Item -LiteralPath $manifestPath).Length
    sha256 = Get-FileDigest $manifestPath
  })) {
    if ($expected.ContainsKey($row.path)) { throw "Yinelenen yol $($row.path)" }
    $expected[$row.path] = $row
  }

  [IO.Compression.ZipFile]::CreateFromDirectory($files, $zip)
  $archive = [IO.Compression.ZipFile]::OpenRead($zip)
  try {
    $seen = @{}
    foreach ($entry in $archive.Entries) {
      $path = $entry.FullName.Replace('\', '/')
      if (-not $expected.ContainsKey($path) -or $seen.ContainsKey($path)) { throw "Beklenmeyen veya yinelenen yol $path" }
      $seen[$path] = $true
      $row = $expected[$path]
      if ($entry.Length -ne $row.bytes) { throw "ZIP boyutu farklı $path" }
      $stream = $entry.Open()
      try {
        if ((Get-StreamDigest $stream) -ne $row.sha256) { throw "ZIP SHA-256 farklı $path" }
      } finally { $stream.Dispose() }
    }
    if ($seen.Count -ne $expected.Count) { throw 'ZIP envanteri eksik' }
  } finally { $archive.Dispose() }
  $digest = Get-FileDigest $zip
  [IO.File]::WriteAllText("$zip.sha256", "$digest  $([IO.Path]::GetFileName($zip))`r`n", $utf8)
  Get-Item -LiteralPath $zip | Select-Object Name, Length
  Write-Host "SHA-256 $digest"
  $passed = $true
} finally {
  foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $prior[$name], 'Process') }
  if ($pushed) { Pop-Location }
  [Console]::OutputEncoding = $priorConsoleEncoding
  if ($passed) {
    git -C $root worktree remove --force $worktree
    if ($LASTEXITCODE -ne 0) { throw "İzole worktree temizlenemedi $worktree" }
  }
  Write-Host "Yerel kanıt dizini $files"
  if (-not $passed) { Write-Host "İnceleme için ayrılan worktree $worktree" }
}
```

Beklenen sonuç 11 grupta 33 Chromium senaryosu ve 31 Node testidir. Arşivi paylaşmadan önce kişisel yol ve kimlik bilgileri için yerel kayıtları inceleyin. Hata halinde özgün kayıtlar ve worktree inceleme için kalır. Teslim paketinin kaynağı Cloud Linux’tur. Bağımsız Windows koşusu ve incelemesi bekleniyor. [Bulut kabulü](RH-021.md)

## Gerçekleşen Windows PowerShell 5.1 kabulü

33 Chromium ve 31 Node testi, yedi doğrulayıcı ve arşiv bütünlüğü doğrulandı. [Windows arşiv incelemesi](RH-021/windows/README.md)
