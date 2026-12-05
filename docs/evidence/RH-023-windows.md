# RH-023 · Windows PowerShell 5.1 kabul kılavuzu

Windows PowerShell 5.1, Git, Docker Desktop Linux konteynerleri, Docker Compose ve Node 22 kullanın. Tek PowerShell oturumunda çalıştırın. 15151 ve 18041 boş olmalıdır. Tarayıcı koşucusu rastgele adlı bir Compose projesi ve geçici PostgreSQL volume’u kullanır. Normal checkout, `.env` ve geliştirme veritabanı korunur. Uygulama commit’i `6dda1eb3c62a195976438c82fdfa31b4f01e7583`.

Aşağıdaki komutları Windows PowerShell 5.1 oturumunda çalıştırın. Betiği geçici bir worktree üzerinden çalıştırın. Farklı bir checkout için `$root` değerini değiştirin. Yürütme ilkesi yalnız başlatılan PowerShell işlemi için ayarlanır.

```powershell
$root = 'C:\Dev\ResearchHub'
$runner = Join-Path ([IO.Path]::GetTempPath()) ('rh023-runner-' + [Guid]::NewGuid().ToString('N'))
git -C $root fetch origin web/rh-023-administration
if ($LASTEXITCODE -ne 0) { throw 'RH-023 dalı alınamadı.' }
git -C $root worktree add --detach $runner FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Geçici betik worktree açılamadı.' }
try {
  $script = Join-Path $runner 'docs/evidence/run-rh023-windows.ps1'
  $tokens = $null
  $parseErrors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$parseErrors)
  if ($parseErrors.Count) {
    throw ($parseErrors.Message -join [Environment]::NewLine)
  }
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -RepositoryPath $root
  if ($LASTEXITCODE -ne 0) { throw "RH-023 Windows koşusu başarısız ($LASTEXITCODE)." }
} finally {
  git -C $root worktree remove $runner
  if ($LASTEXITCODE -ne 0) { Write-Warning "Geçici betik worktree konumu $runner" }
}
```

[Betiğin](run-rh023-windows.ps1) fetch satırı `Invoke-Logged 'fetch.txt' git @('-C',$root,'fetch','origin','web/rh-023-administration')` komutunu kullanır. Betik, sabit kabul commit’inin alınan dalın geçmişinde olduğunu doğrular ve kabul koşusunu o commit’e ait ayrı bir worktree’de çalıştırır. Git blob ve arşiv SHA-256 ön kontrolü npm ve Chromium işlemlerinden önce çalışır. RH-014–RH-022 ortam seçenekleri ve doğrulayıcıları, birleşik regresyon için kullanılır.

Beklenen sonuç 14 grupta 42 Chromium senaryosu, 35 Node testi ve izole PostgreSQL üzerinde odaklı yönetim ile Gözlemevi testleridir. Arşivi paylaşmadan önce kişisel yol ve kimlik bilgileri için yerel kayıtları inceleyin. Hata halinde özgün kayıtlar ve worktree inceleme için kalır. Teslim paketinin kaynağı Cloud Linux’tur. Bağımsız Windows koşusu ve incelemesi bekleniyor. [Bulut kabulü](RH-023.md)

## Bağımsız koşu kaydı

Sabit kabul commit'i (`6dda1eb3c62a195976438c82fdfa31b4f01e7583`) üzerinde bağımsız Windows PowerShell 5.1 koşusu (`2026-12-05`) tamamlandı. Özgün ZIP (`5.868.472` bayt, SHA-256 `e3a2360da3f70529cf7bebc379b70c698bd320cedc7996f118c9ec6822b86ea1`), özgün `.sha256` yan dosyası, 128/128 manifest girdisi, 91/91 PNG ve 111 mevcut test tekrarı bağımsız olarak doğrulandı. [Sonuçlar](RH-023/windows/README.md) · [Karşılaştırma](RH-023/windows/comparison.md)
