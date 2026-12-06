# RH-027 — Bağımsız Windows PowerShell 5.1 Teslim Kabul Kılavuzu

- **Kapsam:** Bu kılavuz, kullanıcının kendi Windows PowerShell 5.1 oturumunda **immutable 40 karakterlik commit SHA** üzerinden tam bağımsız teslim kabulünü tekrar üretmesi için hazırlanmıştır.
- **Kayıtlı Durum:** Bağımsız Windows koşusu `a5c18c1ed82dd8be2bc6fb6d249fd30257159d51` üzerinde PASS; [kanıt özeti](RH-027/windows-acceptance-summary.json). Akademik kapanış PR ve son Main CI yayın kapısıdır. PDF/PPTX ve nihai kaynak paketi ayrı açık teslimatlardır.
- **Test Sayım Kuralı:** Kanonik benzersiz envanter **`660`** testtir (`395` pytest, `173` Vitest, `42` Node, `50` Chromium). Windows koşusunda yeniden çalıştırılan testler (`42` Node + `173` Vitest + `50` Chromium E2E + `43` hedefli backend güvenlik/yönetim/gözlemevi testi) `660` sayısına **eklenmez**. Tüm `395` backend pytest testi Linux GitHub Actions CI üzerinde çalışır; Windows runner yalnızca `43` hedefli backend kabul testini (`18` Gözlemevi + `16` Yönetim + `9` RH-025 güvenlik) + tam tarayıcı/performans/demo kapılarını yeniden yürütür.

## Ön Koşullar

1. Windows PowerShell `5.1` (`powershell.exe`).
2. `git`, `python` (`3.11+`), `Node 22.x` ve `npm` (makinede varsayılan Node sürümü farklıysa portable Node 22 dizinini yalnızca bu oturumun `$env:PATH` başına ekleyin).
3. Docker Desktop **Linux konteyner motoru** çalışır durumda (`docker info --format '{{.OSType}}'` -> `linux`) ve `docker compose version` erişilebilir.
4. `C:\Dev\ResearchHub` deposu `origin = luciusarch/ResearchHub` olarak yapılandırılmış (runner mevcut çalışma dizinini değiştirmez; `%TEMP%` altında geçici detached worktree açar).

Windows üzerinde Python araçları için oturum bazında `$env:PYTHONUTF8 = '1'` ve `$env:PYTHONIOENCODING = 'utf-8'` kullanın. Dokümantasyon doğrulayıcısı UTF-8 kodlamasını ayrıca açıkça belirtir. Runtime performans doğrulayıcısının kanonik demo seed kanıt adı `rh025-demo-seed.txt` olarak korunur.

## Doğrulanmış Komutlar

`<EXPECTED_40_HEX_COMMIT>` yerine PR #54 üzerinde doğrulanmış ve CI'dan geçmiş tam 40 karakterlik commit SHA değerini yazın (kılavuz gelecekteki kendi commit hash'ini uydurmaz; runner `-ExpectedCommit` parametresini `^[0-9a-f]{40}$` ve `git merge-base --is-ancestor` ile doğrular):

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

# Varsayılan Node sürümü 22.x değilse yalnızca bu oturum için portable Node 22 ekleyin:
# $env:PATH = "C:\Tools\node-v22.23.0-win-x64;$env:PATH"

$ExpectedCommit = '<EXPECTED_40_HEX_COMMIT>'
powershell.exe -NoProfile -ExecutionPolicy Bypass `
  -File C:\Dev\ResearchHub-RH027\docs\evidence\run-rh027-windows.ps1 `
  -ExpectedCommit $ExpectedCommit `
  -Branch 'docs/rh-027-delivery' `
  -RepositoryPath 'C:\Dev\ResearchHub'
if ($LASTEXITCODE -ne 0) { throw "RH-027 bağımsız Windows kabulü başarısız ($LASTEXITCODE)" }
```

## Koşulan Zorunlu Kapılar

1. Git origin, `fetch`, `merge-base --is-ancestor`, detached worktree ve `HEAD == $ExpectedCommit` kontrolü.
2. Node `22.x`, npm, Python, Docker Linux ve Compose doğrulaması.
3. `validate_foundation.py`, `verify_delivery_manifest.py --commit HEAD`, `verify_delivery_manifest.py --self-test`, `verify_academic_test_ids.py` (`660` ID, `52/52` referans, `unresolved_test_ids=0`), `observatory-integrity.mjs`.
4. `npm ci`, Playwright Chromium, `contract:check`, `42` Node testi, `173` Vitest testi, `typecheck` ve `vite build`.
5. `RH025_ACCEPTANCE=1` + `RH025_VERIFY_BACKEND=1` + `RH023_VERIFY_BACKEND=1` + `RH022_VERIFY_BACKEND=1` altında `50` Chromium E2E + `43` hedefli backend testi + `11` tarayıcı kanıt doğrulayıcısı.
6. `rh025-runtime-perf.mjs` (tam demo seed + kısıtlı SQL/HTTP performans ölçümü) + `runtime-performance-evidence.mjs`.
7. `run-rh027-rehearsal.ps1` (izole HTTP + native Playwright UI demo provası).
8. `build_delivery_package.py --commit $ExpectedCommit` ile `CANDIDATE` kaynak paketi doğrulaması.
9. Tüm test logları, demo sonuç JSON'u, manifesto doğrulama çıktısı ve güvenli metadata içeren yeniden açılıp doğrulanmış kanıt ZIP arşivi + `.zip.sha256` dosyası.
