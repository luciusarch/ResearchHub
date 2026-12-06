#Requires -Version 5.1
[CmdletBinding()]
param(
  [string] $RepositoryPath = '',
  [string] $OutputJson = '',
  [string] $ComposeOverride = ''
)

$ErrorActionPreference = 'Stop'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
if (-not $RepositoryPath) {
  $RepositoryPath = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).ProviderPath
}
$root = (Resolve-Path -LiteralPath $RepositoryPath).ProviderPath
if (-not $OutputJson) {
  $OutputJson = Join-Path $root 'docs\evidence\RH-027\demo-rehearsal-result.json'
}

function New-Secret([int] $byteLength = 32) {
  $bytes = New-Object byte[] $byteLength
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function Get-FreeTcpPort {
  $listener = New-Object System.Net.Sockets.TcpListener([Net.IPAddress]::Loopback, 0)
  $listener.Start()
  try { return $listener.LocalEndpoint.Port } finally { $listener.Stop() }
}

function Invoke-Checked([string] $Step, [string] $Program, [string[]] $Arguments, [string] $StdinText = $null) {
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $Program
  $psi.WorkingDirectory = $root
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $psi.RedirectStandardInput = ($null -ne $StdinText)
  $psi.UseShellExecute = $false
  $psi.StandardOutputEncoding = $utf8NoBom
  $psi.StandardErrorEncoding = $utf8NoBom
  $escaped = @($Arguments | ForEach-Object {
    if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ }
  })
  $psi.Arguments = ($escaped -join ' ')
  $proc = New-Object System.Diagnostics.Process
  $proc.StartInfo = $psi
  $null = $proc.Start()
  if ($null -ne $StdinText) {
    $sw = New-Object System.IO.StreamWriter($proc.StandardInput.BaseStream, $utf8NoBom)
    $sw.Write($StdinText)
    $sw.Close()
  }
  $stdout = $proc.StandardOutput.ReadToEnd()
  $stderr = $proc.StandardError.ReadToEnd()
  $proc.WaitForExit()
  if ($proc.ExitCode -ne 0) {
    $diag = (($stderr + "`n" + $stdout) -split "`r?`n" | Where-Object { $_ -and $_ -notmatch 'password|passwd|bearer|eyJ|://' } | Select-Object -Last 12) -join "`n"
    throw "$Step başarısız (exit $($proc.ExitCode)):`n$diag"
  }
  return $stdout
}

# Verify prerequisites
$osType = (Invoke-Checked 'Docker Linux kontrolü' 'docker' @('info', '--format', '{{.OSType}}')).Trim()
if ($osType -ne 'linux') { throw "Docker Desktop Linux konteyner motoru gerekli, bulunan: $osType" }
$null = Invoke-Checked 'Docker Compose kontrolü' 'docker' @('compose', 'version')
$nodeVer = (Invoke-Checked 'Node sürüm kontrolü' 'node' @('--version')).Trim()
if ($nodeVer -notmatch '^v(22|24)\.') { throw "Node 22.x (veya desteklenen 24.x) gerekli, bulunan: $nodeVer" }

$runId = [Guid]::NewGuid().ToString('N').Substring(0, 8)
$project = "rh027reh_$runId"
$dbName = "researchhub_seed_rh027_$runId"
$backendPort = Get-FreeTcpPort
$frontendPort = Get-FreeTcpPort
while ($frontendPort -eq $backendPort) { $frontendPort = Get-FreeTcpPort }

$scratch = Join-Path ([IO.Path]::GetTempPath()) "rh027-rehearsal-$runId"
New-Item -ItemType Directory -Path $scratch | Out-Null
$envFile = Join-Path $scratch 'rehearsal.env'
$fixtureFile = Join-Path $scratch 'fixture.json'
$uiOutFile = Join-Path $scratch 'ui-result.json'

$pgPass = New-Secret 32
$appPass = New-Secret 32
$credPass = New-Secret 32
$signKey = New-Secret 32
$demoPasswords = @{
  leader      = New-Secret 24
  candidate   = New-Secret 24
  coordinator = New-Secret 24
  admin       = New-Secret 24
}

$envLines = @(
  'APP_ENV=development',
  "POSTGRES_DB=$dbName",
  'POSTGRES_USER=researchhub',
  "POSTGRES_PASSWORD=$pgPass",
  "RH_APP_PASSWORD=$appPass",
  "RH_CREDENTIALS_PASSWORD=$credPass",
  "RH_AUTH_SIGNING_KEY=$signKey",
  "BACKEND_PORT=$backendPort",
  "FRONTEND_PORT=$frontendPort",
  'VITE_API_BASE_URL=',
  "ALLOWED_ORIGINS=[`"http://127.0.0.1:$frontendPort`",`"http://localhost:$frontendPort`"]"
)
[IO.File]::WriteAllLines($envFile, $envLines, $utf8NoBom)

$baseComposeArgs = @('compose', '--env-file', $envFile, '-p', $project, '-f', 'compose.yaml')
if ($ComposeOverride) {
  $baseComposeArgs += @('-f', (Resolve-Path -LiteralPath $ComposeOverride).ProviderPath)
}
$runtimeComposeArgs = $baseComposeArgs + @('-f', 'compose.runtime.yaml')

$started = $false
try {
  $null = Invoke-Checked 'Compose config (base)' 'docker' ($baseComposeArgs + @('config', '--quiet'))
  $null = Invoke-Checked 'Compose config (runtime)' 'docker' ($runtimeComposeArgs + @('config', '--quiet'))
  $started = $true
  $upFlags = @('up', '-d', '--wait', '--wait-timeout', '180')
  if (-not $ComposeOverride) { $upFlags = @('up', '--build', '-d', '--wait', '--wait-timeout', '180') }
  $null = Invoke-Checked 'Compose up (bootstrap)' 'docker' ($baseComposeArgs + $upFlags)

  # Provision least-privilege PostgreSQL roles and grant ephemeral LOGIN credentials via stdin
  $roleSql = [IO.File]::ReadAllText((Join-Path $root 'database\provision_roles.sql'), $utf8NoBom)
  $null = Invoke-Checked 'PostgreSQL rol kurulumu' 'docker' ($baseComposeArgs + @('exec', '-T', 'db', 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', $dbName)) $roleSql
  $loginSql = "ALTER ROLE rh_app WITH LOGIN PASSWORD '$appPass';`nALTER ROLE rh_credential_reader WITH LOGIN PASSWORD '$credPass';`n"
  $null = Invoke-Checked 'Kısıtlı rol LOGIN hazırlığı' 'docker' ($baseComposeArgs + @('exec', '-T', 'db', 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', $dbName)) $loginSql

  # Run Alembic migrations as owner
  $null = Invoke-Checked 'Alembic upgrade head' 'docker' ($baseComposeArgs + @('exec', '-T', 'backend', 'alembic', '-c', '../database/alembic.ini', 'upgrade', 'head'))
  $null = Invoke-Checked 'Alembic check heads' 'docker' ($baseComposeArgs + @('exec', '-T', 'backend', 'alembic', '-c', '../database/alembic.ini', 'current', '--check-heads'))

  # Load deterministic demo dataset (seed=42)
  $null = Invoke-Checked 'Demo seed yükleme' 'docker' ($baseComposeArgs + @('exec', '-T', 'backend', 'python', '-m', 'app.seed', '--profile', 'demo', '--seed', '42', '--target', $dbName))

  # Provision ephemeral Argon2id hashes onto 4 selected synthetic accounts
  $provBytes = [IO.File]::ReadAllBytes((Join-Path $root 'docs\tools\rh027_provision_rehearsal.py'))
  $provB64 = [Convert]::ToBase64String($provBytes)
  $provInput = (ConvertTo-Json -InputObject @{ passwords = $demoPasswords } -Compress)
  $provStdout = Invoke-Checked 'Demo hesap Argon2id hazırlığı' 'docker' ($baseComposeArgs + @(
    'exec', '-T', 'backend', 'python', '-c', "import base64; exec(base64.b64decode('$provB64').decode('utf-8'))"
  )) $provInput
  $prov = $provStdout.Trim() | ConvertFrom-Json

  # Switch backend to restricted runtime roles (rh_app / rh_credentials)
  $null = Invoke-Checked 'Compose up (restricted runtime)' 'docker' ($runtimeComposeArgs + @('up', '-d', '--no-build', '--wait', '--wait-timeout', '120'))

  # Wait for bounded frontend & backend health readiness
  $ready = $false
  for ($attempt = 1; $attempt -le 30; $attempt++) {
    try {
      $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$frontendPort/health/ready" -TimeoutSec 5
      if ($resp.StatusCode -eq 200 -and $resp.Content -match '"status"\s*:\s*"ready"') {
        $ready = $true
        break
      }
    } catch { }
    Start-Sleep -Seconds 2
  }
  if (-not $ready) { throw 'Sınırlı sağlık kontrolü (30 deneme) içinde /health/ready 200 dönmedi.' }

  $fixtureObj = @{
    accounts = $prov.accounts
    passwords = $demoPasswords
    targets = $prov.targets
  }
  [IO.File]::WriteAllText($fixtureFile, (ConvertTo-Json -InputObject $fixtureObj -Depth 6), $utf8NoBom)

  # Ensure Playwright is available
  $pwDir = Join-Path $root 'frontend\node_modules\@playwright\test'
  if (-not (Test-Path -LiteralPath $pwDir -PathType Container)) {
    $null = Invoke-Checked 'Frontend bağımlılıkları (npm ci)' 'npm.cmd' @('--prefix', 'frontend', 'ci', '--no-audit', '--no-fund')
    $null = Invoke-Checked 'Playwright Chromium kurulumu' 'node' @('frontend/node_modules/@playwright/test/cli.js', 'install', 'chromium')
  }

  # Execute isolated HTTP + native Playwright UI rehearsal
  $uiStdout = Invoke-Checked 'HTTP ve Native Playwright UI provası' 'node' @(
    'docs/tools/rh027_ui_rehearsal.mjs',
    '--base-url', "http://127.0.0.1:$frontendPort",
    '--fixture', $fixtureFile,
    '--out', $uiOutFile
  )
  Write-Host $uiStdout.Trim()

  $uiData = [IO.File]::ReadAllText($uiOutFile, $utf8NoBom) | ConvertFrom-Json
  $headCommit = (Invoke-Checked 'HEAD commit' 'git' @('rev-parse', 'HEAD')).Trim()

  $finalReport = [ordered]@{
    schema_version = 1
    task = 'RH-027'
    rehearsal_utc = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    source_commit = $headCommit
    compose_project_prefix = 'rh027reh_<ephemeral_8hex>'
    postgres_version = $prov.postgres_version
    alembic_revision = $prov.alembic_revision
    rh_app_role_verified = $prov.rh_app_role_verified
    seed_profile = 'demo'
    seed_value = 42
    ephemeral_secrets_generated = $true
    http_rehearsal = $uiData.http_rehearsal
    native_ui_rehearsal = $uiData.native_ui_rehearsal
    rehearsed_ui_step_count = $uiData.rehearsed_ui_step_count
    not_rehearsed_ui_step_count = $uiData.not_rehearsed_ui_step_count
  }

  $outDir = Split-Path -Parent $OutputJson
  if ($outDir -and -not (Test-Path -LiteralPath $outDir)) {
    New-Item -ItemType Directory -Path $outDir | Out-Null
  }
  [IO.File]::WriteAllText($OutputJson, (ConvertTo-Json -InputObject $finalReport -Depth 8) + "`n", $utf8NoBom)
  Write-Host "RH027_REHEARSAL_JSON_WRITTEN $OutputJson"
} finally {
  if ($started) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
      $null = & docker @runtimeComposeArgs down --volumes --remove-orphans 2>&1
      if ($LASTEXITCODE -ne 0) {
        Write-Warning "İzole Compose ortamı ($project) temizlenirken uyarı oluştu ($LASTEXITCODE)."
      }
    } finally {
      $ErrorActionPreference = $prevEap
    }
  }
  if (Test-Path -LiteralPath $scratch) {
    Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue
  }
}