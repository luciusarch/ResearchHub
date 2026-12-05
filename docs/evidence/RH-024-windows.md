# RH-024 · Windows PowerShell 5.1 kabul kılavuzu

Windows PowerShell 5.1, Git, Docker Desktop Linux konteynerleri, Docker Compose ve Node 22 kullanın. Tek PowerShell oturumunda çalıştırın. 15151 ve 18041 boş olmalıdır. Tarayıcı koşucusu rastgele adlı bir Compose projesi ve geçici PostgreSQL volume’u kullanır. Normal checkout, `.env` ve geliştirme veritabanı korunur. Uygulama commit’i `de70eb72dcf264c7936b8a2698db02cb313e1f80`.

Aşağıdaki komutları Windows PowerShell 5.1 oturumunda çalıştırın. Betiği geçici bir worktree üzerinden çalıştırın. Farklı bir checkout için `$root` değerini değiştirin. Yürütme ilkesi yalnız başlatılan PowerShell işlemi için ayarlanır.

```powershell
$root = 'C:\Dev\ResearchHub'
$runner = Join-Path ([IO.Path]::GetTempPath()) ('rh024-runner-' + [Guid]::NewGuid().ToString('N'))
git -C $root fetch origin qa/rh-024-e2e
if ($LASTEXITCODE -ne 0) { throw 'RH-024 dalı alınamadı.' }
git -C $root worktree add --detach $runner FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Geçici betik worktree açılamadı.' }
try {
  $script = Join-Path $runner 'docs/evidence/run-rh024-windows.ps1'
  $tokens = $null
  $parseErrors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$parseErrors)
  if ($parseErrors.Count) {
    throw ($parseErrors.Message -join [Environment]::NewLine)
  }
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -RepositoryPath $root
  if ($LASTEXITCODE -ne 0) { throw "RH-024 Windows koşusu başarısız ($LASTEXITCODE)." }
} finally {
  git -C $root worktree remove $runner
  if ($LASTEXITCODE -ne 0) { Write-Warning "Geçici betik worktree konumu $runner" }
}
```

[Betiğin](run-rh024-windows.ps1) fetch satırı `Invoke-Logged 'fetch.txt' git @('-C',$root,'fetch','origin','qa/rh-024-e2e')` komutunu kullanır. Betik, sabit kabul commit’inin (`de70eb72dcf264c7936b8a2698db02cb313e1f80`) alınan dalın geçmişinde olduğunu doğrular ve kabul koşusunu o commit’e ait ayrı bir worktree’de çalıştırır. Git blob ve arşiv SHA-256 ön kontrolü npm ve Chromium işlemlerinden önce çalışır. RH-014–RH-024 ortam seçenekleri ve on kanıt doğrulayıcısı birleşik regresyon için kullanılır.

Beklenen sonuç 16 grupta 47 Chromium senaryosu (5’i RH-024), 38 Node sözleşme testi ve izole PostgreSQL üzerinde odaklı Gözlemevi (18) ile Yönetim (16) backend testleridir. Arşivi paylaşmadan önce kişisel yol ve kimlik bilgileri için yerel kayıtları inceleyin. Hata halinde özgün kayıtlar ve worktree inceleme için kalır. Bağımsız Windows kabulü, uygulama PR birleşimi ve Main CI sonrasında kullanıcı tarafından ayrıca çalıştırılacaktır. [RH-024 kanıtları](RH-024.md)
