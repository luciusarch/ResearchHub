# Devir notu

## Şu an

RH-028 [taslak PR #58](https://github.com/luciusarch/ResearchHub/pull/58): kod commit'inde CI başarılı; inceleme ve birleştirme kararı bekliyor. **RH-029 başlamadı**; ayrı onay ister.

- Token'lar `frontend/src/styles/tokens.css`; kurallar ve iyileştirme listesi [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md).
- Doğrulama sonuçları ve açık konular [STATUS.md](STATUS.md).

## Komutlar

`frontend/` içinde `npm run build`, `npm test`. Gerçek yığınla panel ve kabuk: depo kökünde Docker açıkken `RH015_ACCEPTANCE=1 node frontend/scripts/browser-runtime.mjs <çıktı-dizini>`.

## Tuzaklar

- CI, [teslim manifestindeki](../delivery/delivery-manifest.json) dosyaların (README, kök ROADMAP, PROJECT_STATUS, ACCEPTANCE_MATRIX vb.) özetlerini doğrular.
- 660 kanonik test kimliği korunur; test yeniden adlandırılmaz.
- `budgets.spec.ts` ilerleme dolgusunun `#0b6b62` olmasını bekler.
