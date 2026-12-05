#Requires -Version 5.1
[CmdletBinding()]
param([string] $RepositoryPath = 'C:\Dev\ResearchHub')

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $RepositoryPath).ProviderPath
$gitRoot = & git -C $root rev-parse --show-toplevel
if ($LASTEXITCODE -ne 0 -or -not $gitRoot -or [IO.Path]::GetFullPath($gitRoot.Trim()) -ine [IO.Path]::GetFullPath($root)) {
  throw 'ResearchHub checkout kökünü -RepositoryPath ile belirtin.'
}
$origin = & git -C $root remote get-url origin
if ($LASTEXITCODE -ne 0 -or $origin -notmatch '^(?:https://github[.]com/|git@github[.]com:|ssh://git@github[.]com/)luciusarch/ResearchHub(?:[.]git)?/?$') {
  throw 'origin, GitHub üzerindeki luciusarch/ResearchHub deposunu göstermelidir.'
}
$run = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
$worktree = Join-Path ([IO.Path]::GetTempPath()) "researchhub-rh027-$run"
$files = Join-Path ([IO.Path]::GetTempPath()) "ResearchHub-RH-027-Windows-Delivery-$run"
$zip = "$files.zip"
$utf8 = New-Object System.Text.UTF8Encoding($false)
$priorConsoleEncoding = [Console]::OutputEncoding

function Invoke-Logged($file, $program, [string[]] $arguments) {
  $oldPreference = $ErrorActionPreference
  try {
    $null = Get-Command -Name $program -ErrorAction Stop
    $ErrorActionPreference = 'Continue'
    $output = @(& $program @arguments 2>&1)
    $code = $LASTEXITCODE
  } finally { $ErrorActionPreference = $oldPreference }
  $lines = @($output | ForEach-Object { $_.ToString() })
  $safe = @($lines | ForEach-Object {
    if ($_ -match '\bauthorization\b|\bbearer\b|\bjwt\b|eyJ[A-Za-z0-9_-]+|\bpassword\b|\bpasswd\b|access.token|\bdsn\b|[a-z][a-z0-9+.-]*://[^\s/]+@') {
      '[redacted credential-bearing line]'
    } else {
      $_.Replace($worktree, '[WORKTREE]').Replace($files, '[EVIDENCE]').Replace($root, '[CHECKOUT]')
    }
  })
  [IO.File]::WriteAllLines((Join-Path $files $file), [string[]] $safe, $utf8)
  if ($code -ne 0) { throw "$program başarısız ($code). Çıktı $file" }
}

function Get-FileDigest($path) {
  $algo = [Security.Cryptography.SHA256]::Create()
  $stream = [IO.File]::OpenRead($path)
  try { [BitConverter]::ToString($algo.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
  finally { $stream.Dispose(); $algo.Dispose() }
}

New-Item -ItemType Directory -Path $files | Out-Null
$pushed = $false
$passed = $false
try {
  [Console]::OutputEncoding = $utf8
  Invoke-Logged 'fetch.txt' git @('-C', $root, 'fetch', 'origin', 'docs/rh-027-delivery')
  Invoke-Logged 'worktree.txt' git @('-C', $root, 'worktree', 'add', '--detach', $worktree, 'FETCH_HEAD')
  Push-Location $worktree
  $pushed = $true
  Invoke-Logged 'head.txt' git @('rev-parse', 'HEAD')
  $commit = [IO.File]::ReadAllText((Join-Path $files 'head.txt')).Trim()
  Invoke-Logged 'node-version.txt' node @('--version')
  Invoke-Logged 'docker.txt' docker @('info', '--format', '{{.OSType}}')
  if ([IO.File]::ReadAllText((Join-Path $files 'docker.txt')).Trim() -ne 'linux') { throw 'Docker Desktop Linux gerekli' }
  Invoke-Logged 'docs-validation.txt' python @('docs/tools/validate_foundation.py')
  Invoke-Logged 'archive-integrity.txt' node @('frontend/scripts/observatory-integrity.mjs')
  Invoke-Logged 'npm-install.txt' npm.cmd @('--prefix', 'frontend', 'ci', '--no-audit', '--no-fund')
  Invoke-Logged 'contract-check.txt' npm.cmd @('--prefix', 'frontend', 'run', 'contract:check')
  Invoke-Logged 'node-tests.txt' npm.cmd @('--prefix', 'frontend', 'run', 'contract:test')
  Invoke-Logged 'vitest.txt' npm.cmd @('--prefix', 'frontend', 'test')
  Invoke-Logged 'build.txt' npm.cmd @('--prefix', 'frontend', 'run', 'build')
  Invoke-Logged 'runtime-perf.txt' node @('frontend/scripts/rh025-runtime-perf.mjs', (Join-Path $files 'rh027-runtime-performance.json'), '--demo-seed-out', (Join-Path $files 'rh027-demo-seed.txt'))
  Invoke-Logged 'runtime-perf-val.txt' node @('frontend/scripts/runtime-performance-evidence.mjs', (Join-Path $files 'rh027-runtime-performance.json'), '--commit', $commit)

  foreach ($rel in @(
    'docs/delivery/FINAL_REPORT.md','docs/delivery/PRESENTATION.md','docs/delivery/SCREENSHOT_CATALOG.md',
    'docs/delivery/DEMO_SCRIPT.md','docs/delivery/INSTALLATION_GUIDE.md','docs/delivery/USER_GUIDE.md',
    'docs/delivery/DEFENSE_GUIDE.md','docs/delivery/PERFORMANCE_SUMMARY.md','docs/delivery/DELIVERY_MANIFEST.md',
    'docs/delivery/delivery-manifest.json','docs/delivery/DELIVERY_CHECKLIST.md'
  )) {
    if (-not (Test-Path -LiteralPath (Join-Path $worktree $rel) -PathType Leaf)) { throw "Teslim dosyası eksik: $rel" }
  }

  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $prefix = [IO.Path]::GetFullPath($files).TrimEnd('\') + '\'
  $inventory = @(Get-ChildItem -LiteralPath $files -File -Recurse | Sort-Object FullName | ForEach-Object {
    [PSCustomObject]@{
      path = [IO.Path]::GetFullPath($_.FullName).Substring($prefix.Length).Replace('\', '/')
      bytes = $_.Length
      sha256 = Get-FileDigest $_.FullName
    }
  })
  [IO.File]::WriteAllText((Join-Path $files 'archive-inventory.json'), (ConvertTo-Json -InputObject $inventory -Depth 4), $utf8)
  [IO.Compression.ZipFile]::CreateFromDirectory($files, $zip)
  $digest = Get-FileDigest $zip
  [IO.File]::WriteAllText("$zip.sha256", "$digest  $([IO.Path]::GetFileName($zip))`r`n", $utf8)
  Write-Host "RH027_WINDOWS_DELIVERY_ZIP $zip SHA256=$digest"
  $passed = $true
} finally {
  if ($pushed) { Pop-Location }
  [Console]::OutputEncoding = $priorConsoleEncoding
  if ($passed) {
    git -C $root worktree remove --force $worktree
    if ($LASTEXITCODE -ne 0) { Write-Warning "Worktree temizlenemedi: $worktree" }
  }
}
