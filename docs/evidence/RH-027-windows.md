# RH-027 · Bağımsız Windows PowerShell 5.1 Teslim Kabul Kılavuzu

Bu kılavuz, kullanıcının RH-027 teslim paketini kendi Windows PowerShell 5.1 ortamında bağımsız olarak doğrulaması için hazırlanmıştır. **Bu kabul koşusu henüz kullanıcı tarafından çalıştırılmamıştır; dolayısıyla `VERIFIED` olarak işaretlenmemiştir.**

## Çalıştırma Komutları (Windows PowerShell 5.1)

```powershell
$root = 'C:\Dev\ResearchHub'
$runner = Join-Path ([IO.Path]::GetTempPath()) ('rh027-runner-' + [Guid]::NewGuid().ToString('N'))
git -C $root fetch origin docs/rh-027-delivery
if ($LASTEXITCODE -ne 0) { throw 'RH-027 dalı alınamadı.' }
git -C $root worktree add --detach $runner FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Geçici betik worktree açılamadı.' }
try {
  $script = Join-Path $runner 'docs/evidence/run-rh027-windows.ps1'
  $tokens = $null; $parseErrors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$parseErrors)
  if ($parseErrors.Count) { throw ($parseErrors.Message -join [Environment]::NewLine) }
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -RepositoryPath $root
  if ($LASTEXITCODE -ne 0) { throw "RH-027 Windows teslim kabulü başarısız ($LASTEXITCODE)." }
} finally {
  git -C $root worktree remove $runner
}
```

- [Betik](run-rh027-windows.ps1) yalnızca kendi geçici Compose projesini ve geçici worktree'sini kullanır; global `ExecutionPolicy` değiştirmez, mevcut `.env` ve geliştirme volume'larına dokunmaz.
- Doğrulanan adımlar: `validate_foundation.py`, `observatory-integrity.mjs`, `contract:check`, `contract:test` (`42`), `vitest` (`173`), `vite build`, izole PostgreSQL 18.6 + demo seed `42` + `rh025-runtime-perf.mjs` + `runtime-performance-evidence.mjs`, tüm `11` teslim dosyasının varlığı, `archive-inventory.json` ve SHA-256 doğrulamalı kanıt ZIP'i.
