# RH-022 · Windows PowerShell 5.1 kabul kılavuzu

Windows PowerShell 5.1, Git, Docker Desktop Linux konteynerleri, Docker Compose ve Node 22 kullanın. Tek PowerShell oturumunda çalıştırın. 15151 ve 18041 boş olmalıdır. Tarayıcı koşucusu rastgele adlı bir Compose projesi ve geçici PostgreSQL volume’u kullanır. Normal checkout, `.env` ve geliştirme veritabanı korunur. Uygulama commit’i `86807d719da64066cc876e40b6cd2555335c7dee`.

Aşağıdaki komutları Windows PowerShell 5.1 oturumunda çalıştırın. Betiği geçici bir worktree üzerinden çalıştırın. Farklı bir checkout için `$root` değerini değiştirin. Yürütme ilkesi yalnız başlatılan PowerShell işlemi için ayarlanır.

```powershell
$root = 'C:\Dev\ResearchHub'
$runner = Join-Path ([IO.Path]::GetTempPath()) ('rh022-runner-' + [Guid]::NewGuid().ToString('N'))
git -C $root fetch origin fix/rh-022-windows-integrity
if ($LASTEXITCODE -ne 0) { throw 'RH-022 dalı alınamadı.' }
git -C $root worktree add --detach $runner FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Geçici betik worktree açılamadı.' }
try {
  $script = Join-Path $runner 'docs/evidence/run-rh022-windows.ps1'
  $tokens = $null
  $parseErrors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$parseErrors)
  if ($parseErrors.Count) {
    throw ($parseErrors.Message -join [Environment]::NewLine)
  }
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -RepositoryPath $root
  if ($LASTEXITCODE -ne 0) { throw "RH-022 Windows koşusu başarısız ($LASTEXITCODE)." }
} finally {
  git -C $root worktree remove $runner
  if ($LASTEXITCODE -ne 0) { Write-Warning "Geçici betik worktree konumu $runner" }
}
```

[Betiğin](run-rh022-windows.ps1) fetch satırı `Invoke-Logged 'fetch.txt' git @('-C',$root,'fetch','origin','fix/rh-022-windows-integrity')` komutunu kullanır. Betik, sabit kabul commit’inin alınan dalın geçmişinde olduğunu doğrular ve kabul koşusunu o commit’e ait ayrı bir worktree’de çalıştırır. Git blob ve arşiv SHA-256 ön kontrolü npm ve Chromium işlemlerinden önce çalışır. RH-014–RH-021 ortam seçenekleri ve doğrulayıcıları, birleşik regresyon için kullanılır.

Beklenen sonuç 12 grupta 37 Chromium senaryosu, 34 Node testi ve izole PostgreSQL’de 18 odaklı Gözlemevi backend testidir. Arşivi paylaşmadan önce kişisel yol ve kimlik bilgileri için yerel kayıtları inceleyin. Hata halinde özgün kayıtlar ve worktree inceleme için kalır. Teslim paketinin kaynağı Cloud Linux’tur. Bağımsız Windows koşusu ve incelemesi bekleniyor. [Bulut kabulü](RH-022.md)

## Bağımsız koşu kaydı

Sabit kabul commit’i üzerinde bağımsız Windows PowerShell 5.1 koşusu tamamlandı. Özgün ZIP ve test sonuçları bağımsız olarak doğrulandı. [Sonuçlar](RH-022/windows/README.md)
