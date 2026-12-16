# Durum (v2)

## RH-028 — Tasarım sistemi

Aşama: **TESTED**. Taslak [PR #58](https://github.com/luciusarch/ResearchHub/pull/58); birleştirilmedi.
Kod commit'i `4f89ef67ce7b4bd55b1c6bd6d653915ff4ae2a8e`: [CI başarılı](https://github.com/luciusarch/ResearchHub/actions/runs/49771603416) (tam regresyon).
Başlangıç: `54df07e6a1d78ab74c5d30fc5fccf30d15d16c5d`. Dal: `feat/rh-028-design-system`.

### Yerel doğrulama (Windows 11, Node 24.16, Docker 29.5.2)

| Komut | Sonuç |
| --- | --- |
| `npm run build` (typecheck dahil) | Başarılı |
| `npx vitest run` | 173/173 |
| `RH015_ACCEPTANCE=1 node frontend/scripts/browser-runtime.mjs` | 7/7, önce ve sonra |
| Tarayıcı: 360–1440px | Yatay taşma yok |
| Tarayıcı: axe | 0 ihlal; bazı `color-contrast` denetimleri "incomplete" |
| Token çiftleri kontrast hesabı (19 çift) | Tümü eşiğin üzerinde |

Depoda lint betiği yok; lint **çalıştırılmadı**. Ekran okuyucu ile elle test yapılmadı.

### Ekran görüntüleri (sentetik veri)

[evidence/RH-028](evidence/RH-028): `before-*` / `after-*` masaüstü panel, mobil panel, mobil çekmece; `after-user-menu-open`, `after-desktop-collapsed`.

## Çözülmemiş kabul senaryoları (8 Aralık 2026 koşusu: 33 PASS, 1 FAIL, 2 BLOCKED)

[Rapor](../testing). Bunlar **düzeltilmedi**.

- **A-09 FAIL**: beklenen `task_status_updated`, kaydedilen `task_status_changed`.
- **L-11 BLOCKED**: lider kapsamında ikinci para birimi yoktu.
- **X-03 BLOCKED**: liderle ortak proje bakiyesi ölçülemedi.

## Güvenlik ve kanıt sınırlamaları

[RH-026 açık riskler](../evidence/RH-026/open-risks.md), değişmedi: geliştirme bağımlılıklarında 4 GHSA (R-01), parola değişiminde eski JWT iptal edilmez (R-02), görüntülerin çoğu görsel incelenmedi (R-03), uç noktaların bir kısmında dolaylı test (R-04), elle erişilebilirlik sertifikasyonu yok (R-05), küçük performans örneklemi (R-06).

## Akademik belgeler

`PROJECT_STATUS.md` ve `ACCEPTANCE_MATRIX.md` RH-027 teslim manifestinde özetlendiği için değiştirilmedi; RH-028 durumu yalnız burada izlenir. Akademik ölçüt durumu değişmedi.
