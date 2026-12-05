# RH-025 · İlerleme ve Doğrulama Günlüğü

- Başlangıç: `b67c2a4449108b58e4a1338e29e698ef1d4df760` (`origin/main`), izole worktree `C:\Dev\ResearchHub-RH025`, dal `qa/rh-025-acceptance-tests`.
- S1–S6: `backend/tests/core_api/test_security_acceptance.py` (9 test) ve [SECURITY_ACCEPTANCE.md](../../SECURITY_ACCEPTANCE.md) oluşturuldu. Tek rollü sentetik hesaplarla 9/9 test gerçek kısıtlı `rh_app` ve `rh_credential_reader` bağlantılarında geçti (`11.21s`).
- S7 & A3: `frontend/e2e/security-acceptance.spec.ts` (2 Chromium testi), `security-acceptance-evidence.mjs` ve `security-acceptance-evidence.test.mjs` (2 Node testi → `40/40`) eklendi; 8 tarihsel doğrulayıcıya `--with-rh025` desteği eklendi.
- S8 & P1–P5: `tests/seed/test_demo.py` gerçek PostgreSQL 18.6'da geçti (`2.88s`) ve CI'a eklendi. `backend/tools/rh025_perf_probe.py` tam demo veri kümesinde (`310` kullanıcı, `100` proje, `1000` görev, `500` gider) 8/8 sorguda eşikleri geçti (`all_thresholds_passed=true`). `npm audit --omit=dev` 0 üretim açığı verdi; dev-only `vitest`/`tinypool` zincirindeki 3 bulgu raporlandı.
- Yerel tam regresyon (`RH025_ACCEPTANCE=1`), Windows runner sabitlemesi ve PR teslimi yürütüldü.
