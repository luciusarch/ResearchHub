# RH-024 · İlerleme ve Doğrulama Günlüğü

- Başlangıç: `439a9a45b1e8ef68f04e017046433d3a5d69f5aa` (`origin/main`), izole worktree `C:\Dev\ResearchHub-RH024`, dal `qa/rh-024-e2e`.
- E1: Mevcut `42` Chromium testi, `browser-runtime.mjs`, `browser-groups.mjs`, `ci.yml` ve dokuz kanıt doğrulayıcısı incelendi; [RH-024 sözleşmesi](../../CORE_E2E_ACCEPTANCE.md) oluşturuldu.
- E2–E6: `frontend/e2e/core-e2e.spec.ts` içinde 5 modüller arası bütünleşik senaryo (`@e2e-lifecycle` 3, `@e2e-governance` 2) geliştirildi. Odaklı `RH024_FOCUS=1` koşularında OpenAPI alan adları (`starts_at` ISO-8601, `finance_by_currency`, `/api/v1/dashboard/summary`, `/api/v1/projects/{id}/applications`, `fn_get_remaining_budget(project_id)`), 64-bit proje kimliği metin karşılaştırması (`p.id::text`), bellek içi oturum yönlendirmesi ve klavyeyle çıkış akışı doğrulanarak 5/5 geçiş sağlandı (`7d57d2d`).
- CI ve doğrulayıcılar: `core-e2e-evidence.mjs`, `core-e2e-evidence.test.mjs` (+2 Node testi → `37/37`) ve mevcut 7 doğrulayıcıda `--with-rh024` desteği eklendi; `.github/workflows/ci.yml` `RH024_ACCEPTANCE=1` ve 10 doğrulayıcıyla güncellendi (`e729aed`).
- Windows kabul hazırlığı: `run-rh024-windows.ps1` (UTF-8 BOM, 0 akıllı tırnak, `Parser::ParseFile` 0 hata) ve `RH-024-windows.md` `e729aeddcf849a41b600f83441b16df70ac9cb25` commit'ine sabitlendi. Bağımsız kullanıcı Windows kabulü beklenmektedir.
