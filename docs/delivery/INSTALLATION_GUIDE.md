# ResearchHub — Temiz Kurulum ve Tekrar Üretilebilirlik Kılavuzu (Windows PowerShell 5.1)

Bu kılavuz, ResearchHub uygulamasını temiz bir bilgisayarda **mevcut geliştirme ortamına (`C:\Dev\ResearchHub`), diğer worktree'lere ve geliştirme Docker volume'larına dokunmadan** benzersiz rastgele adlandırılmış izole bir Docker Compose projesiyle ayağa kaldırmayı açıklar.

> **Kılavuz Commit'i ile Kurulum Commit'i Ayrımı:** Bu kılavuzun doğrulanmış `origin/main` tabanı `ce28f1f45103d447fb64075281a70138ad3452bd` (RH-026 kapanışı) olup teslim araçları RH-027 dalında (`docs/rh-027-delivery`, PR #54) yer alır. Temiz kurulumda hedeflediğiniz doğrulanmış immutable 40 karakterlik commit SHA değerini (`$TargetCommit`) açıkça seçin; kılavuz gelecekteki kendi merge commit hash'ini önceden tahmin etmez.

## 1. Sistem Gereksinimleri ve Sürüm Kontrolleri

- **İşletim Sistemi:** Windows 10/11 (Windows PowerShell `5.1`) veya Linux/macOS
- **Git:** `>= 2.40`
- **Python:** `>= 3.11` (dokümantasyon, manifesto ve akademik test kimliği doğrulayıcıları için)
- **Docker Desktop:** **Linux konteyner motoru** etkin (`linux`) ve Docker Compose v2
- **Node.js & npm:** Kanonik sözleşme ve bağımsız Windows kabul runner'ı için **Node `22.x`** (`v22.23.0` CI sürümü ile uyumlu; izole demo provası script'i ayrıca Node `24.x` ile de çalışabilir)
- **Portable Node 22 Seçeneği:** Makinenizde varsayılan Node sürümü `22.x` değilse (ör. `v24.x`), global kurulumu değiştirmeden taşınabilir `node-v22.x-win-x64` klasörünü yalnızca mevcut PowerShell oturumu için `$env:PATH` başına ekleyebilirsiniz:

```powershell
# İsteğe bağlı: Sistem Node sürümü 22.x değilse yalnız bu oturum için portable Node 22 kullanın
# $env:PATH = "C:\Tools\node-v22.23.0-win-x64;$env:PATH"

# UTF-8 Python araçları (yalnız mevcut PowerShell oturumu)
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

git --version; if ($LASTEXITCODE -ne 0) { throw "git bulunamadı" }
python --version; if ($LASTEXITCODE -ne 0) { throw "python bulunamadı" }
node --version; if ($LASTEXITCODE -ne 0) { throw "node bulunamadı" }
npm.cmd --version; if ($LASTEXITCODE -ne 0) { throw "npm bulunamadı" }
$dockerOs = (docker info --format '{{.OSType}}').Trim()
if ($LASTEXITCODE -ne 0 -or $dockerOs -ne 'linux') { throw "Docker Desktop Linux motoru gerekli (bulunan: $dockerOs)" }
docker compose version; if ($LASTEXITCODE -ne 0) { throw "docker compose v2 bulunamadı" }
```

## 2. Repository Clone ve Immutable Commit Checkout

```powershell
$TargetCommit = '<DOGRULANMIS_40_HEX_COMMIT_SHA>'
git clone https://github.com/luciusarch/ResearchHub.git C:\Dev\ResearchHub-Clean
if ($LASTEXITCODE -ne 0) { throw "git clone başarısız" }
Set-Location C:\Dev\ResearchHub-Clean
git fetch origin docs/rh-027-delivery
if ($LASTEXITCODE -ne 0) { throw "git fetch başarısız" }
git checkout --detach $TargetCommit
if ($LASTEXITCODE -ne 0) { throw "git checkout başarısız" }
if ((git rev-parse HEAD).Trim() -ne $TargetCommit) { throw "HEAD beklenen commit ile eşleşmedi" }
```

## 3. Benzersiz Compose Proje Adı, Boş Port ve CSPRNG Secret Üretimi

Sabit Compose proje adı veya sabit parola **kullanmayın**; `.env` dosyasını asla Git'e eklemeyin.

```powershell
function New-CsprngSecret([int]$Bytes = 32) {
  $buf = New-Object byte[] $Bytes
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($buf) } finally { $rng.Dispose() }
  return [Convert]::ToBase64String($buf).TrimEnd('=').Replace('+','-').Replace('/','_')
}

function Get-FreeTcpPort {
  $l = New-Object System.Net.Sockets.TcpListener([Net.IPAddress]::Loopback, 0)
  $l.Start()
  try { return $l.LocalEndpoint.Port } finally { $l.Stop() }
}

$runId = [Guid]::NewGuid().ToString('N').Substring(0, 8)
$proj = "rh_clean_$runId"
$dbName = "researchhub_seed_clean_$runId"
$backendPort = Get-FreeTcpPort
$frontendPort = Get-FreeTcpPort
while ($frontendPort -eq $backendPort) { $frontendPort = Get-FreeTcpPort }

$pgPass = New-CsprngSecret 32
$appPass = New-CsprngSecret 32
$credPass = New-CsprngSecret 32
$signKey = New-CsprngSecret 32
$envFile = Join-Path $env:TEMP "$proj.env"

@(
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
) | Set-Content -LiteralPath $envFile -Encoding UTF8
```

## 4. İki Aşamalı İzole Kurulum, Rol/Migration/Seed ve Demo Giriş Hazırlığı

> **Önemli Güvenlik Tasarımı (`app.seed`):** `python -m app.seed --profile demo --seed 42 --target $dbName` komutu güvenlik gereği tüm `310` sentetik kullanıcının `password_hash` alanını giriş yapılamaz `!RH005-SYNTHETIC-NON-AUTHENTICATING!` belirteciyle yazar; yani veritabanında varsayılan veya sabit demo parolası yoktur. Gerçek Argon2id tarayıcı girişi için seçilen sentetik demo hesaplarına yalnızca bu geçici oturuma özel CSPRNG parolaları `app.auth.passwords.hash_password(...)` üzerinden atanır (tam otomatik akış için [run-rh027-rehearsal.ps1](../evidence/run-rh027-rehearsal.ps1) aracını kullanın).

```powershell
$base = @('compose', '--env-file', $envFile, '-p', $proj, '-f', 'compose.yaml')
$runtime = $base + @('-f', 'compose.runtime.yaml')

# 1) Owner bağlantısı ile veritabanı ve servisleri ayağa kaldır
docker @base config --quiet; if ($LASTEXITCODE -ne 0) { throw "compose config (base) başarısız" }
docker @base up --build -d --wait --wait-timeout 180; if ($LASTEXITCODE -ne 0) { throw "compose up (base) başarısız" }

# 2) En az yetkili rollerin kurulumu, oturum açma parolalarının atanması, Alembic migration ve demo seed (seed=42)
Get-Content database\provision_roles.sql -Raw | docker @base exec -T db psql -X -v ON_ERROR_STOP=1 -U researchhub -d $dbName
if ($LASTEXITCODE -ne 0) { throw "provision_roles.sql başarısız" }
"ALTER ROLE rh_app WITH LOGIN PASSWORD '$appPass'; ALTER ROLE rh_credential_reader WITH LOGIN PASSWORD '$credPass';" | docker @base exec -T db psql -X -v ON_ERROR_STOP=1 -U researchhub -d $dbName
if ($LASTEXITCODE -ne 0) { throw "ALTER ROLE LOGIN başarısız" }
docker @base exec -T backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw "alembic upgrade başarısız" }
docker @base exec -T backend alembic -c ../database/alembic.ini current --check-heads
if ($LASTEXITCODE -ne 0) { throw "alembic check-heads başarısız" }
docker @base exec -T backend python -m app.seed --profile demo --seed 42 --target $dbName
if ($LASTEXITCODE -ne 0) { throw "demo seed başarısız" }

# 3) Kısıtlı rh_app rolünün superuser=false, bypassrls=false olduğunu doğrula
docker @base exec -T db psql -X -At -v ON_ERROR_STOP=1 -U researchhub -d $dbName -c "SELECT rolname, rolsuper, rolbypassrls, rolcanlogin FROM pg_roles WHERE rolname = 'rh_app';"
if ($LASTEXITCODE -ne 0) { throw "rh_app rol doğrulaması başarısız" }

# 4) Backend'i kısıtlı runtime rollerine (rh_app / rh_credential_reader) geçir
docker @runtime up -d --no-build --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw "compose runtime geçişi başarısız" }
```

## 5. Sınırlı Sağlık Kontrolü (Bounded Health Loop)

```powershell
$ready = $false
for ($i = 1; $i -le 30; $i++) {
  try {
    $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$frontendPort/health/ready" -TimeoutSec 5
    if ($r.StatusCode -eq 200 -and $r.Content -match '"status"\s*:\s*"ready"') { $ready = $true; break }
  } catch { }
  Start-Sleep -Seconds 2
}
if (-not $ready) { throw "30 deneme içinde /health/ready hazır olmadı" }
Write-Host "Web UI: http://127.0.0.1:$frontendPort  |  API Docs: http://127.0.0.1:$backendPort/docs"
```

## 6. Tek Komutla Tekrar Üretilebilir Demo Provası ve Doğrulama Kapıları

```powershell
# İzole HTTP + Native Playwright Chromium UI demo provası (kendi ortamını otomatik temizler)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File docs\evidence\run-rh027-rehearsal.ps1
if ($LASTEXITCODE -ne 0) { throw "Demo provası başarısız ($LASTEXITCODE)" }

# Dokümantasyon, fail-closed manifesto, 660 kanonik test kimliği ve arşiv bütünlüğü
python docs/tools/validate_foundation.py; if ($LASTEXITCODE -ne 0) { throw "validate_foundation başarısız" }
python docs/tools/verify_delivery_manifest.py docs/delivery/delivery-manifest.json --commit HEAD; if ($LASTEXITCODE -ne 0) { throw "manifest verify başarısız" }
python docs/tools/verify_academic_test_ids.py; if ($LASTEXITCODE -ne 0) { throw "academic test IDs başarısız" }
node frontend/scripts/observatory-integrity.mjs; if ($LASTEXITCODE -ne 0) { throw "observatory-integrity başarısız" }
```

## 7. Güvenli İzole Kapatma ve Temizleme

Yalnız bu kurulumda oluşturduğunuz `$proj` projesini kapatır; mevcut geliştirme veritabanlarına dokunmaz:

```powershell
docker @runtime down --volumes --remove-orphans
if ($LASTEXITCODE -ne 0) { throw "izole compose down başarısız" }
Remove-Item -LiteralPath $envFile -Force -ErrorAction SilentlyContinue
```
