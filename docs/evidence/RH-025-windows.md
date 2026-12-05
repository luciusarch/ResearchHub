# RH-025 · Windows PowerShell 5.1 kabul kılavuzu

Windows PowerShell 5.1, Git, Docker Desktop Linux konteynerleri, Docker Compose ve Node 22 kullanın. Tek PowerShell oturumunda çalıştırın. 15151 ve 18041 boş olmalıdır. Tarayıcı koşucusu rastgele adlı bir Compose projesi ve geçici PostgreSQL volume’u kullanır. Normal checkout, `.env` ve geliştirme veritabanı korunur. Uygulama commit’i `e8fa73727fca40d55e2b68d03b230b8a500c17a2`.

Aşağıdaki komutları Windows PowerShell 5.1 oturumunda çalıştırın. Betiği geçici bir worktree üzerinden çalıştırın. Farklı bir checkout için `$root` değerini değiştirin. Yürütme ilkesi yalnız başlatılan PowerShell işlemi için ayarlanır.

```powershell
$root = 'C:\Dev\ResearchHub'
$runner = Join-Path ([IO.Path]::GetTempPath()) ('rh025-runner-' + [Guid]::NewGuid().ToString('N'))
git -C $root fetch origin qa/rh-025-acceptance-tests
if ($LASTEXITCODE -ne 0) { throw 'RH-025 dalı alınamadı.' }
git -C $root worktree add --detach $runner FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Geçici betik worktree açılamadı.' }
try {
  $script = Join-Path $runner 'docs/evidence/run-rh025-windows.ps1'
  $tokens = $null
  $parseErrors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$parseErrors)
  if ($parseErrors.Count) {
    throw ($parseErrors.Message -join [Environment]::NewLine)
  }
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -RepositoryPath $root
  if ($LASTEXITCODE -ne 0) { throw "RH-025 Windows koşusu başarısız ($LASTEXITCODE)." }
} finally {
  git -C $root worktree remove $runner
  if ($LASTEXITCODE -ne 0) { Write-Warning "Geçici betik worktree konumu $runner" }
}
```

[Betiğin](run-rh025-windows.ps1) fetch satırı `Invoke-Logged 'fetch.txt' git @('-C',$root,'fetch','origin','qa/rh-025-acceptance-tests')` komutunu kullanır. Betik, sabit kabul commit’inin (`e8fa73727fca40d55e2b68d03b230b8a500c17a2`) alınan dalın geçmişinde olduğunu doğrular ve kabul koşusunu o commit’e ait ayrı bir worktree’de çalıştırır. Git blob ve arşiv SHA-256 ön kontrolü npm ve Chromium işlemlerinden önce çalışır.

Beklenen sonuç 17 grupta 50 Chromium senaryosu (3’ü RH-025), 42 Node sözleşme testi, izole PostgreSQL üzerinde odaklı Gözlemevi (18), Yönetim (16) ve RH-025 Güvenlik (9) backend testleri, ayrı izole Compose ortamında tam `demo` seed (`seed=42`) + kısıtlı `rh_app` SQL (`10` sorgu) + kontrollü HTTP (`5` uç nokta × eşzamanlılık `1`/`4`) performans deneyi (`rh025-runtime-performance.json`, `rh025-demo-seed.txt`) ve on iki kanıt doğrulayıcısıdır. Arşivi paylaşmadan önce kişisel yol ve kimlik bilgileri için yerel kayıtları inceleyin. Bağımsız Windows kabulü, uygulama PR birleşimi ve Main CI sonrasında kullanıcı tarafından ayrıca çalıştırılacaktır. [RH-025 kanıtları](RH-025.md)
