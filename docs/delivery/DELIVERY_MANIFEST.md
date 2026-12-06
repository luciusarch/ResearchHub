# ResearchHub — Teslim Dokümantasyon Manifestosu ve Kaynak Paketi (`CANDIDATE`)

- **Paket Durumu:** **`CANDIDATE`** (Bağımsız Windows kabulü ve hotfix Main CI #128 başarılı; akademik kapanış PR/son Main CI ve ayrı nihai paket üretimi tamamlanmadan `RELEASE` / `FINAL` ilan edilmez; PDF/PPTX NOT_GENERATED. Gelecekteki merge commit hash'i uydurulmaz).
- **Doğrulanmış Taban `origin/main`:** `ce28f1f45103d447fb64075281a70138ad3452bd` (RH-026 kapanış Main CI [`47571314468`](https://github.com/luciusarch/ResearchHub/actions/runs/47571314468)).
- **Lisans:** [LICENSE](../../LICENSE)
- **Makinece Okunur Dokümantasyon ve Kanıt Manifestosu:** [delivery-manifest.json](delivery-manifest.json)

## Kapsam Ayrımı: Dokümantasyon Manifestosu vs. Tam Kaynak Kodlu Paket

1. **`docs/delivery/delivery-manifest.json` (Dokümantasyon ve Kanıt Envanteri):**
   - Yalnız `docs/delivery/` dosyalarını, üst seviye akademik belgeleri, RH-025/RH-026/RH-027 kanıt JSON'larını ve teslim doğrulama/paketleme araçlarını kapsar. **Tüm kaynak kod paketinin manifestosu değildir.**
   - Özetler Windows CRLF/LF farkından etkilenmemesi için doğrudan Git blob baytları (`git show <commit>:<path>`) üzerinden hesaplanır.
   - Kendine referanslı hash döngüsünü önlemek için `delivery-manifest.json` kendisini listelemez; doğrulanmış içerik commit'i (`source_commit`) üzerinden üretilir ve bir sonraki mühür commit'i (`HEAD`) üzerinde `merge-base --is-ancestor` + tam blob eşitliği ile doğrulanır.
2. **Tam Kaynak Kodlu `CANDIDATE` Arşivi ([build_delivery_package.py](../tools/build_delivery_package.py)):**
   - Immutable 40 karakterlik Git commit'inden yalnız Git izli (`git ls-tree -r -z`) dosyaları (`frontend/`, `backend/`, `database/`, `tests/`, `docs/`, `.github/`, `compose.yaml`, `compose.runtime.yaml`, `.env.example`, `LICENSE`, `README.md`, `ROADMAP.md`, `.gitattributes`, `.dockerignore`) ve arşiv içi `package-manifest.json` dosyasını içeren deterministik `.zip` ve harici `.zip.sha256` sidecar dosyası üretir.
   - ZIP içine kendi SHA-256 değerini yazmaz; üretim sonrasında arşivi yeniden açarak her girdinin bayt boyutunu ve SHA-256 değerini tek tek doğrular.

## Hariç Tutulan İçerikler (Güvenlik ve Hijyen)

Hem manifesto doğrulayıcısı hem kaynak paketleyici `.env` (`.env.example` hariç), özel anahtar (`.pem`, `.key`, `.p12`, `.pfx`), JWT/DSN/parola kalıpları, gerçek kullanıcı verisi, `node_modules/`, Python `venv/`, `dist/`, `__pycache__/`, ham Windows `.zip` arşivleri ve geçici çalışma dosyalarını **fail-closed** biçimde reddeder.

## Fail-Closed Manifesto Doğrulaması

```powershell
python docs/tools/verify_delivery_manifest.py docs/delivery/delivery-manifest.json --commit HEAD
if ($LASTEXITCODE -ne 0) { throw "Manifesto doğrulaması başarısız ($LASTEXITCODE)" }
```

Pozitif ve negatif kendi kendini sınama (`14` senaryo: geçerli manifesto, değiştirilmiş dosya, eksik dosya, yanlış hash, yanlış boyut, yinelenen yol, path traversal, mutlak yol, yanlış commit, ata olmayan commit, `file_count` uyuşmazlığı, yasaklı `.env`, hassas JWT içeriği; kayıtlı kanıt: [manifest-selftest.json](../evidence/RH-027/manifest-selftest.json)):

```powershell
python docs/tools/verify_delivery_manifest.py --self-test --report docs/evidence/RH-027/manifest-selftest.json
if ($LASTEXITCODE -ne 0) { throw "Manifesto self-test başarısız ($LASTEXITCODE)" }
```

## Manifestoyu Yeniden Üretme ve Tam Kaynak Paketi Oluşturma

```powershell
# 1. Doğrulanmış içerik commit'inden dokümantasyon/kanıt manifestosunu yeniden üret
$contentCommit = (git rev-parse HEAD).Trim()
python docs/tools/build_delivery_manifest.py --source-commit $contentCommit --output docs/delivery/delivery-manifest.json
if ($LASTEXITCODE -ne 0) { throw "Manifesto üretimi başarısız ($LASTEXITCODE)" }

# 2. Doğrulanmış immutable commit'ten deterministik CANDIDATE tam kaynak kod paketini üret (depo dışına)
$targetCommit = (git rev-parse HEAD).Trim()
python docs/tools/build_delivery_package.py --commit $targetCommit --output "$env:TEMP\ResearchHub-RH-027-Candidate-$($targetCommit.Substring(0,12)).zip"
if ($LASTEXITCODE -ne 0) { throw "Kaynak paketi üretimi başarısız ($LASTEXITCODE)" }
```
