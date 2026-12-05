# ResearchHub — Nihai Teslim Manifestosu (`CANDIDATE`)

- **Paket Durumu:** **`CANDIDATE`** (RH-027 PR birleşimi, nihai Main CI ve kullanıcı tarafından bağımsız Windows teslim kabulü tamamlanmadan `RELEASE` / `FINAL` ilan edilmez; gelecekteki merge commit hash'i uydurulmaz).
- **Doğrulanmış Taban `origin/main`:** `ce28f1f45103d447fb64075281a70138ad3452bd` (RH-026 kapanış Main CI [`47571314468`](https://github.com/luciusarch/ResearchHub/actions/runs/47571314468)).
- **Lisans:** [LICENSE](../../LICENSE)
- **Makinece Okunur SHA-256 Manifestosu:** [delivery-manifest.json](delivery-manifest.json)

## Hariç Tutulan İçerikler (Güvenlik ve Hijyen)

Teslim paketi ve manifesto üretiminde `.env`, JWT, parola/secret, gerçek kullanıcı verisi, `node_modules/`, Python `venv/`, önbellek, geçici build klasörleri (`dist/`), ham Windows ZIP arşivleri ve PostgreSQL volume içeriği **kesinlikle hariç tutulur**. Tarihsel araştırma ve RH-001–RH-026 kanıt arşivleri korunmuştur.

## Tekrar Üretilebilir Doğrulama

```powershell
python -c "import hashlib, json, pathlib; m=json.loads(pathlib.Path('docs/delivery/delivery-manifest.json').read_text(encoding='utf-8')); [print('FAIL', r['path']) for r in m['files'] if hashlib.sha256(pathlib.Path(r['path']).read_bytes()).hexdigest()!=r['sha256']]; print('MANIFEST_VERIFIED', len(m['files']))"
```
