# RH-012 · Windows doğrulaması

PowerShell’i `C:\Dev\ResearchHub` içinde açın. Komutlar benzersiz bir Compose projesi, sentetik bir DB ve yalnız PowerShell oturumunda tutulan sırlar kullanır. Önceki `.env` ve Compose volume’ları korunur. Docker Desktop Linux konteynerleri ve 18012/15127 boş yerel portları gerekir. Aşağıdaki dal CORS test izolasyonunu içerir. Dal main’e alındıktan sonra fetch satırında `refs/heads/main` kullanılabilir.

```powershell
Set-Location C:\Dev\ResearchHub
$ErrorActionPreference = "Stop"
$utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8

function Check-Native($name) {
    if ($LASTEXITCODE -ne 0) { throw "$name failed ($LASTEXITCODE)" }
}
function Write-Evidence($name, $lines) {
    [System.IO.File]::WriteAllLines((Join-Path $evidence $name), [string[]]@($lines), $utf8)
}
function New-RandomSecret {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
}

git status --short
git fetch origin refs/heads/docs/rh-012-windows-verification
Check-Native "Fetch"
git switch --detach FETCH_HEAD
Check-Native "Checkout"
$commit = (git rev-parse HEAD).Trim()
Check-Native "Commit"
$run = [guid]::NewGuid().ToString("N").Substring(0,12)
$evidence = Join-Path ([IO.Path]::GetTempPath()) "rh012-evidence-$run"
New-Item -ItemType Directory $evidence | Out-Null
Write-Evidence "commit.txt" $commit

$env:APP_ENV = "development"
$env:POSTGRES_DB = "researchhub_auth_demo_$run"
$env:POSTGRES_USER = "researchhub"
$env:POSTGRES_PASSWORD = New-RandomSecret
$env:BACKEND_PORT = "18012"
$env:FRONTEND_PORT = "15127"
$base = @("compose","-p","researchhub-rh012-$run","-f","compose.yaml")
$runtime = $base + @("-f","compose.runtime.yaml")
$db = 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'

docker @base up -d --build --wait --wait-timeout 120
Check-Native "Isolated Compose"
$roles = Get-Content -Raw database/provision_roles.sql | docker @base exec -T db sh -ec $db
Check-Native "Role provisioning"
Write-Evidence "roles.txt" $roles
docker @base exec -T backend alembic -c ../database/alembic.ini upgrade 0021_performance_indexes
Check-Native "Baseline revision"
$before = docker @base exec -T backend alembic -c ../database/alembic.ini current
Check-Native "Revision before"
Write-Evidence "revision-before.txt" $before
docker @base exec -T backend alembic -c ../database/alembic.ini upgrade head
Check-Native "Upgrade"
$after = docker @base exec -T backend alembic -c ../database/alembic.ini current --check-heads
Check-Native "Revision after"
if ($after -notmatch '0022_authentication_access') { throw "Unexpected revision" }
Write-Evidence "revision-after.txt" $after
$check = docker @base exec -T backend alembic -c ../database/alembic.ini check
Check-Native "Alembic check"
Write-Evidence "alembic-check.txt" $check
```

Odaklı testler kendi geçici DB’leri ve geçici giriş parolalarıyla yürür. Bunu rol parolalarını ayarlamadan önce çalıştırın. Ham test çıktısı ZIP’e eklenmez. Yalnız izin listeli sentetik sonuç satırları ve test sayısı kaydedilir. Fixture test origin’lerini açıkça ayarlar ve 15127 ortamını ayrı varyant olarak sınar. PowerShell üzerinden Docker’a JSON değerli origin argümanı aktarmaya gerek yoktur. [Özgün 15 testlik Windows koşusu](RH-012/windows/README.md)

```powershell
$results = docker @base exec -T -e APP_ENV=testing backend python -m pytest -q -s --tb=short tests/authentication
Check-Native "Authentication tests"
$summary = @($results | Where-Object { $_ -match '^16 passed' })
if ($summary.Count -ne 1) { throw "Unexpected authentication test count" }
Write-Evidence "test-summary.txt" $summary
foreach ($group in @(
    @{ Marker="RH012_HTTP"; File="http-results.txt"; Count=5 },
    @{ Marker="RH012_POOL"; File="pool-results.txt"; Count=2 },
    @{ Marker="RH012_SECURITY"; File="security-results.txt"; Count=2 }
)) {
    $pattern = '^\.*' + $group.Marker + ' '
    $lines = @($results | Where-Object { $_ -cmatch $pattern } | ForEach-Object { $_ -replace '^\.+','' })
    if ($lines.Count -ne $group.Count) { throw "Incomplete $($group.File)" }
    Write-Evidence $group.File $lines
}
Remove-Variable results

$env:RH_APP_PASSWORD = New-RandomSecret
$env:RH_CREDENTIALS_PASSWORD = New-RandomSecret
$env:RH_AUTH_SIGNING_KEY = New-RandomSecret
@(
    "ALTER ROLE rh_app LOGIN PASSWORD '$env:RH_APP_PASSWORD';"
    "ALTER ROLE rh_credential_reader LOGIN PASSWORD '$env:RH_CREDENTIALS_PASSWORD';"
) | docker @base exec -T db sh -ec $db | Out-Null
Check-Native "Temporary runtime logins"
$catalog = Get-Content -Raw database/inspect_authentication.sql | docker @base exec -T db sh -ec $db
Check-Native "Authentication catalog"
Write-Evidence "catalog.txt" $catalog

docker @base exec backend python -m app.auth.provision_demo --database $env:POSTGRES_DB
Check-Native "Synthetic student"
docker @runtime config --quiet
Check-Native "Runtime Compose configuration"
docker @runtime up -d --no-build --wait --wait-timeout 90
Check-Native "Restricted startup"
$services = docker @runtime ps
Check-Native "Services"
Write-Evidence "services.txt" $services
```

Parolayı yalnız yerel prompt’a girin. Token ve ham giriş cevabı PowerShell değişkeninde tutulur. Aşağıdaki JSON kanıtı yalnız durumları kaydeder. Üyelik, başka proje reddi ve işlem geri alma sonuçları test kayıtlarındadır.

```powershell
function HTTP-Status($uri, $headers) {
    try { return [int](Invoke-WebRequest -UseBasicParsing -Uri $uri -Headers $headers).StatusCode }
    catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        throw
    }
}
$api = "http://127.0.0.1:$($env:BACKEND_PORT)"
$secure = Read-Host "Synthetic student password" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $payload = @{email="auth-demo@example.invalid";password=$plain} | ConvertTo-Json -Compress
    try {
        $login = Invoke-WebRequest -UseBasicParsing -Method Post "$api/api/v1/auth/login" -ContentType "application/json" -Body $payload
    } catch { throw "Synthetic HTTP login failed" }
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    Remove-Variable plain,payload,secure -ErrorAction SilentlyContinue
}
$jwt = ($login.Content | ConvertFrom-Json).access_token
$headers = @{ Authorization="Bearer $jwt"; "X-Actor-ID"="999"; "X-User-ID"="999"; "X-Role"="admin" }
try { $me = Invoke-WebRequest -UseBasicParsing "$api/api/v1/auth/me" -Headers $headers }
catch { throw "Protected self identity failed" }
$identity = $me.Content | ConvertFrom-Json
if ($identity.id -eq 999 -or ($identity.roles -join ',') -ne "student") {
    throw "Unexpected actor or roles"
}
$invalidStatus = HTTP-Status "$api/api/v1/auth/me" @{Authorization="Bearer invalid"}
if ($invalidStatus -ne 401) { throw "Malformed bearer accepted" }
$expiredScript = @'
import sys
from time import time
import jwt
from app.auth.tokens import ALGORITHM, AUDIENCE, ISSUER, TYPE, signing_key
from app.core.config import Settings

now = int(time())
key = signing_key(Settings().auth_signing_key.get_secret_value())
claims = dict(iss=ISSUER, aud=AUDIENCE, sub=sys.argv[1], token_use='access',
              iat=now-120, nbf=now-120, exp=now-60)
print(jwt.encode(claims, key, algorithm=ALGORITHM, headers={'typ': TYPE}))
'@
$expiredToken = $expiredScript | docker @runtime exec -T backend python - $identity.id
Check-Native "Expired token fixture"
$expiredStatus = HTTP-Status "$api/api/v1/auth/me" @{Authorization="Bearer $expiredToken"}
if ($expiredStatus -ne 401) { throw "Expired bearer accepted" }
Remove-Variable expiredScript,expiredToken
$backendLive = (Invoke-RestMethod "$api/health/live").status
$backendReady = (Invoke-RestMethod "$api/health/ready").status
$proxy = (Invoke-RestMethod "http://127.0.0.1:$($env:FRONTEND_PORT)/health/ready").status
if ($backendLive -ne "alive" -or $backendReady -ne "ready" -or $proxy -ne "ready") {
    throw "Service health failed"
}
Write-Evidence "runtime.json" (@{
    login=[int]$login.StatusCode
    me=[int]$me.StatusCode
    invalid_bearer=$invalidStatus
    expired_bearer=$expiredStatus
    spoof_headers_ignored=$true
    backend_live=$backendLive
    backend_ready=$backendReady
    frontend_proxy=$proxy
} | ConvertTo-Json)
Remove-Variable jwt,headers,login,me,identity
if (@(Get-ChildItem -File -LiteralPath $evidence).Count -ne 12) {
    throw "Incomplete Windows evidence"
}
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$zip = Join-Path $desktop "ResearchHub-RH-012-Windows-Evidence-$run.zip"
Compress-Archive -Path (Join-Path $evidence "*") -DestinationPath $zip
Get-FileHash -Algorithm SHA256 $zip

# Only the uniquely named project and its disposable volume belong to this run.
docker @base down --volumes
Check-Native "Disposable project cleanup"
'POSTGRES_PASSWORD','RH_APP_PASSWORD','RH_CREDENTIALS_PASSWORD','RH_AUTH_SIGNING_KEY' |
    ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
```

JWT süresi dolmuş imzalı örneğin 401 sonucu, bütün diğer bearer sınıfları ve çapraz proje reddi `http-results.txt` kapsamındadır. ZIP’te parola, hash, token, imzalama anahtarı veya bağlantı URL’si bulunmamalıdır. [Bulut kabul kaydı](RH-012.md)

Özgün uygulama commit’indeki 15 testlik koşuyu yeniden üretmek gerektiğinde, geçerli JSON’u Python test sürecinde oluşturun. Bu komut yalnız tarihsel uygulama commit’inin test workaround’udur. Güncel sürüm için yukarıdaki 16 testlik komut kullanılır.

```powershell
@'
import json
import os
import pytest

os.environ["ALLOWED_ORIGINS"] = json.dumps([
    "http://localhost:5173", "http://127.0.0.1:5173"
])
raise SystemExit(pytest.main(["-q", "-s", "--tb=short", "tests/authentication"]))
'@ | docker @base exec -T -e APP_ENV=testing backend python -
Check-Native "Historical test-only origin override"
```
