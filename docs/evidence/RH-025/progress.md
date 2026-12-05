# RH-025 · İlerleme ve Doğrulama Günlüğü

- Başlangıç: `b67c2a4449108b58e4a1338e29e698ef1d4df760` (`origin/main`), izole worktree `C:\Dev\ResearchHub-RH025`, dal `qa/rh-025-acceptance-tests`.
- S1–S8 & P1–P5 (ilk aday `1498052899a3351cde432b61f7c8e8edacfa802d`): `test_security_acceptance.py` (9 test), `security-acceptance.spec.ts`, `test_demo.py`, `performance-probe.json`. CI #111 (`47551239855`) `SUCCESS`.
- Güvenlik & ilk kısıtlı runtime turu (`f05fc20d42b9e79c14a337d68afa64e48aaf0af3`): kesin `SQLSTATE 42501`, `SECURITY DEFINER`, `withdraw_excluded=true`, `doi_audit=1`, `lost_ui_reconciled=true`, `runtime-performance.json`. CI #112 (`47553776214`) `SUCCESS`.
- Son tekrar üretilebilir kabul kapıları (`e8fa73727fca40d55e2b68d03b230b8a500c17a2`):
  - `frontend/scripts/rh025-runtime-perf.mjs` (izole Compose + PG 18.6 + demo seed 42 + rastgele kimlik bilgileri + temizleme) ve `frontend/scripts/runtime-performance-evidence.mjs` (+2 Node negatif/pozitif test → `42/42`) oluşturuldu.
  - `backend/tools/rh025_runtime_perf.py`: canlı `current_setting('researchhub.actor_id', true)`, boş olmayan `P04b_opportunity_search_coordinator` (`3` satır, `0.650 ms`) ve `P06b_mentor_workload_advisor` (`1` satır, `6.995 ms`), concurrency `1`≡`4` SHA-256 eşitliği ve kanonik SQL↔HTTP tutarlılığı eklendi (`runtime-performance-v2.json`).
  - `frontend/e2e/security-acceptance.spec.ts`: bütünleşik finansal UI gider onayı testi (`RH025_FINANCE_UI approve_http=200 sql_delta=15.00 budget_ui_match=true dashboard_match=true analytics_ui_match=true audit_delta=1`) eklendi → `50/50` Chromium testi + `660` genel test envanteri.
  - `.github/workflows/ci.yml` ve `docs/evidence/run-rh025-windows.ps1` tekrar üretilebilir performans + demo seed + doğrulayıcı adımlarıyla güncellendi ve yerel tam kabul geçişi (`ALL_FULL_GATES_PASSED=true`) doğrulandı.

- PR #49 ve #50 birleşti; CI #114 ve Main CI #115 SUCCESS. 2026-12-05 bağımsız Windows arşivinde 135/135 test tekrarı, 12 doğrulayıcı, 10 SQL ve 80 HTTP isteği geçti; SHA-256 ve manifest bağımsız doğrulandı. [Windows kanıtı](windows/README.md). Akademik kapanış PR/Main CI beklenir; RH-026 açık konuları korunur.
