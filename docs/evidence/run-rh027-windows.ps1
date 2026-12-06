#Requires -Version 5.1
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [ValidatePattern('^[0-9a-f]{40}$')]
  [string] $ExpectedCommit,
  [string] $Branch = 'docs/rh-027-delivery',
  [string] $RepositoryPath = 'C:\Dev\ResearchHub'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $RepositoryPath).ProviderPath
$gitRoot = & git -C $root rev-parse --show-toplevel
if ($LASTEXITCODE -ne 0 -or -not $gitRoot -or
    [IO.Path]::GetFullPath($gitRoot.Trim()) -ine [IO.Path]::GetFullPath($root)) {
  throw 'ResearchHub checkout kökünü -RepositoryPath ile belirtin.'
}
$origin = & git -C $root remote get-url origin
if ($LASTEXITCODE -ne 0 -or $origin -notmatch '^(?:https://github[.]com/|git@github[.]com:|ssh://git@github[.]com/)luciusarch/ResearchHub(?:[.]git)?/?$') {
  throw 'origin, GitHub üzerindeki luciusarch/ResearchHub deposunu göstermelidir.'
}

$commit = $ExpectedCommit.ToLowerInvariant()
$run = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
$worktree = Join-Path ([IO.Path]::GetTempPath()) "researchhub-rh027-$run"
$files = Join-Path ([IO.Path]::GetTempPath()) "ResearchHub-RH-027-Windows-Evidence-$run-$($commit.Substring(0, 12))"
$zip = "$files.zip"
$candidateZip = Join-Path ([IO.Path]::GetTempPath()) "ResearchHub-RH-027-Candidate-$run-$($commit.Substring(0, 12)).zip"
$utf8 = New-Object System.Text.UTF8Encoding($false)
$priorConsoleEncoding = [Console]::OutputEncoding

$names = @(
  'CI','RH025_ACCEPTANCE','RH025_FOCUS','RH025_VERIFY_BACKEND','RH024_ACCEPTANCE','RH024_FOCUS',
  'RH023_ACCEPTANCE','RH023_FOCUS','RH023_VERIFY_BACKEND','RH022_ACCEPTANCE','RH022_FOCUS','RH022_VERIFY_BACKEND',
  'RH021_ACCEPTANCE','RH021_FOCUS','RH020_ACCEPTANCE','RH020_FOCUS',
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
  $safe = @($lines | ForEach-Object {
    if ($_ -match '\bauthorization\b|\bbearer\b|\bjwt\b|eyJ[A-Za-z0-9_-]+|\bpassword\b|\bpasswd\b|access.token|\bdsn\b|[a-z][a-z0-9+.-]*://[^\s/]+@') {
      '[redacted credential-bearing line]'
    } else {
      $_.Replace($worktree, '[WORKTREE]').Replace($files, '[EVIDENCE]').Replace($root, '[CHECKOUT]')
    }
  })
  if (($safe -join "`n") -cne ($lines -join "`n")) {
    $local = "$files-private"
    [IO.Directory]::CreateDirectory($local) | Out-Null
    [IO.File]::WriteAllLines((Join-Path $local $file), [string[]] $lines, $utf8)
  }
  [IO.File]::WriteAllLines((Join-Path $files $file), [string[]] $safe, $utf8)
  if ($code -ne 0) { throw "$program başarısız ($code). Çıktı: $file" }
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
  Invoke-Logged 'fetch.txt' git @('-C', $root, 'fetch', 'origin', $Branch)
  Invoke-Logged 'acceptance-ancestry.txt' git @('-C', $root, 'merge-base', '--is-ancestor', $commit, 'FETCH_HEAD')
  Invoke-Logged 'worktree.txt' git @('-C', $root, 'worktree', 'add', '--detach', $worktree, $commit)
  Push-Location $worktree
  $pushed = $true

  Invoke-Logged 'head.txt' git @('rev-parse', 'HEAD')
  if ([IO.File]::ReadAllText((Join-Path $files 'head.txt')).Trim() -ne $commit) { throw 'Kabul commiti HEAD ile eşleşmedi.' }
  Invoke-Logged 'git-status.txt' git @('status', '--porcelain')
  if ((Get-Item -LiteralPath (Join-Path $files 'git-status.txt')).Length -ne 0) { throw 'İzole worktree temiz olmalıdır.' }

  Invoke-Logged 'node-version.txt' node @('--version')
  Invoke-Logged 'npm-version.txt' npm.cmd @('--version')
  Invoke-Logged 'python-version.txt' python @('--version')
  if ([IO.File]::ReadAllText((Join-Path $files 'node-version.txt')).Trim() -notmatch '^v22\.') {
    throw 'Node 22.x gereklidir (bkz. INSTALLATION_GUIDE.md portable Node 22 kullanımı).'
  }
  Invoke-Logged 'docker.txt' docker @('info', '--format', '{{.OSType}}')
  Invoke-Logged 'compose.txt' docker @('compose', 'version')
  if ([IO.File]::ReadAllText((Join-Path $files 'docker.txt')).Trim() -ne 'linux') { throw 'Docker Desktop Linux konteyner motoru gereklidir.' }

  # Documentation, manifest, academic test ID and archive integrity gates
  Invoke-Logged 'docs-validation.txt' python @('docs/tools/validate_foundation.py')
  Invoke-Logged 'manifest-verify.txt' python @('docs/tools/verify_delivery_manifest.py', 'docs/delivery/delivery-manifest.json', '--commit', 'HEAD')
  Invoke-Logged 'manifest-selftest.txt' python @('docs/tools/verify_delivery_manifest.py', '--self-test')
  Invoke-Logged 'academic-test-ids.txt' python @('docs/tools/verify_academic_test_ids.py')
  Invoke-Logged 'academic-test-ids-selftest.txt' python @('docs/tools/verify_academic_test_ids.py', '--self-test')
  Invoke-Logged 'archive-integrity.txt' node @('frontend/scripts/observatory-integrity.mjs')

  # Reset acceptance environment variables cleanly
  foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $null, 'Process') }
  $env:CI = '1'
  $env:RH025_ACCEPTANCE = '1'
  $env:RH025_VERIFY_BACKEND = '1'
  $env:RH023_VERIFY_BACKEND = '1'
  $env:RH022_VERIFY_BACKEND = '1'
  $env:RH014_FRONTEND_PORT = '15153'
  $env:RH014_BACKEND_PORT = '18043'

  # Frontend install, OpenAPI contract, 42 Node tests, 173 Vitest tests, typecheck, production build
  Invoke-Logged 'npm-install.txt' npm.cmd @('--prefix', 'frontend', 'ci', '--no-audit', '--no-fund')
  Invoke-Logged 'playwright-install.txt' node @('frontend/node_modules/@playwright/test/cli.js', 'install', 'chromium')
  Invoke-Logged 'contract-check.txt' npm.cmd @('--prefix', 'frontend', 'run', 'contract:check')
  Invoke-Logged 'node-results.txt' npm.cmd @('--prefix', 'frontend', 'run', 'contract:test')
  Invoke-Logged 'vitest-results.txt' npm.cmd @('--prefix', 'frontend', 'test', '--', '--maxWorkers=4')
  Invoke-Logged 'typecheck.txt' npm.cmd @('--prefix', 'frontend', 'run', 'typecheck')
  Invoke-Logged 'build.txt' npm.cmd @('--prefix', 'frontend', 'run', 'build')

  # 50 real Chromium E2E + 18 Observatory + 16 Admin + 9 RH-025 security backend tests (43 targeted backend tests)
  Invoke-Logged 'browser-command.txt' npm.cmd @('--prefix', 'frontend', 'run', 'test:browser', '--', $files)
  if ([IO.File]::ReadAllText((Join-Path $files 'commit.txt')).Trim() -ne $commit) { throw 'Tarayıcı kabul commiti eşleşmedi.' }
  foreach ($name in @('dashboard','opportunity','workspace','budget','team-builder','library-mentor','analytics','observatory','administration','core-e2e','security-acceptance')) {
    $validatorArgs = @("frontend/scripts/$name-evidence.mjs", $files)
    if ($name -in @('workspace','budget','team-builder','library-mentor','analytics','observatory','administration','core-e2e')) { $validatorArgs += '--with-rh025' }
    Invoke-Logged "$name-validation.txt" node $validatorArgs
  }

  # Demo seed inventory and restricted runtime SQL/HTTP performance probe
  Invoke-Logged 'runtime-performance-command.txt' node @('frontend/scripts/rh025-runtime-perf.mjs', (Join-Path $files 'rh027-runtime-performance.json'), '--demo-seed-out', (Join-Path $files 'rh027-demo-seed.txt'))
  Invoke-Logged 'runtime-performance-validation.txt' node @('frontend/scripts/runtime-performance-evidence.mjs', (Join-Path $files 'rh027-runtime-performance.json'), '--evidence-dir', $files, '--commit', $commit)

  # RH-027 real isolated HTTP + native Playwright UI demo rehearsal
  Invoke-Logged 'demo-rehearsal.txt' powershell.exe @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'docs/evidence/run-rh027-rehearsal.ps1', '-RepositoryPath', $worktree, '-OutputJson', (Join-Path $files 'rh027-demo-rehearsal.json'))

  # Candidate source package determinism & integrity verification (artifact kept outside evidence zip)
  Invoke-Logged 'candidate-package-check.txt' python @('docs/tools/build_delivery_package.py', '--commit', $commit, '--output', $candidateZip)
  if (Test-Path -LiteralPath $candidateZip) { Remove-Item -LiteralPath $candidateZip -Force -ErrorAction SilentlyContinue }
  if (Test-Path -LiteralPath "$candidateZip.sha256") { Remove-Item -LiteralPath "$candidateZip.sha256" -Force -ErrorAction SilentlyContinue }

  foreach ($required in @(
    'docs-validation.txt','manifest-verify.txt','manifest-selftest.txt','academic-test-ids.txt',
    'archive-integrity.txt','contract-check.txt','node-results.txt','vitest-results.txt','typecheck.txt','build.txt',
    'rh025-backend.txt','rh023-backend.txt','rh022-backend.txt','rh027-demo-seed.txt','rh027-runtime-performance.json',
    'runtime-performance-validation.txt','rh027-demo-rehearsal.json','candidate-package-check.txt',
    'observatory-validation.txt','administration-validation.txt','core-e2e-validation.txt','security-acceptance-validation.txt',
    'runtime.txt','revision.txt'
  )) {
    if (-not (Test-Path -LiteralPath (Join-Path $files $required) -PathType Leaf)) { throw "Zorunlu kanıt dosyası eksik: $required" }
  }

  $meta = [ordered]@{
    schema_version = 1
    task = 'RH-027'
    expected_commit = $commit
    branch = $Branch
    utc_completed = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    canonical_unique_test_ids = 660
    windows_executed_scope = '42 Node + 173 Vitest + 50 Chromium E2E + 43 targeted backend tests (18 Observatory + 16 Admin + 9 RH-025 security) + 11 browser validators + runtime perf + RH-027 HTTP/UI rehearsal'
    full_395_backend_pytest_in_windows_runner = $false
    note = 'All 395 backend pytest tests execute in Linux GitHub Actions CI; Windows repetitions are not added to the 660 unique test count.'
  }
  [IO.File]::WriteAllText((Join-Path $files 'windows-acceptance-metadata.json'), (ConvertTo-Json -InputObject $meta -Depth 4) + "`n", $utf8)

  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $prefix = [IO.Path]::GetFullPath($files).TrimEnd('\') + '\'
  $inventory = @(Get-ChildItem -LiteralPath $files -File -Recurse | Sort-Object FullName | ForEach-Object {
    $absolute = [IO.Path]::GetFullPath($_.FullName)
    if (-not $absolute.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Arşiv kökü dışında dosya.' }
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
    if ($expected.ContainsKey($row.path)) { throw "Yinelenen arşiv yolu: $($row.path)" }
    $expected[$row.path] = $row
  }

  [IO.Compression.ZipFile]::CreateFromDirectory($files, $zip)
  $archive = [IO.Compression.ZipFile]::OpenRead($zip)
  try {
    $seen = @{}
    foreach ($entry in $archive.Entries) {
      $path = $entry.FullName.Replace('\', '/')
      if (-not $expected.ContainsKey($path) -or $seen.ContainsKey($path)) { throw "Beklenmeyen veya yinelenen ZIP girdisi: $path" }
      $seen[$path] = $true
      $row = $expected[$path]
      if ($entry.Length -ne $row.bytes) { throw "ZIP boyutu farklı: $path" }
      $stream = $entry.Open()
      try {
        if ((Get-StreamDigest $stream) -ne $row.sha256) { throw "ZIP SHA-256 farklı: $path" }
      } finally { $stream.Dispose() }
    }
    if ($seen.Count -ne $expected.Count) { throw 'ZIP envanteri eksik.' }
  } finally { $archive.Dispose() }

  $digest = Get-FileDigest $zip
  [IO.File]::WriteAllText("$zip.sha256", "$digest  $([IO.Path]::GetFileName($zip))`r`n", $utf8)
  Get-Item -LiteralPath $zip | Select-Object Name, Length
  Write-Host "RH027_WINDOWS_ACCEPTANCE_PASS commit=$commit zip=$zip sha256=$digest"
  $passed = $true
} finally {
  foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $prior[$name], 'Process') }
  if ($pushed) { Pop-Location }
  [Console]::OutputEncoding = $priorConsoleEncoding
  if ($passed) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
      git -C $root worktree remove --force $worktree
      if ($LASTEXITCODE -ne 0) { throw "İzole worktree temizlenemedi: $worktree" }
    } finally { $ErrorActionPreference = $prevEap }
  }
  Write-Host "Yerel kanıt dizini: $files"
  if (-not $passed) { Write-Host "İnceleme için ayrılan worktree: $worktree" }
}