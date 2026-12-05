# RH-026 · Erişilebilirlik ve Kontrast İncelemesi

## 1. Tarihsel 8 `color-contrast` İnceleme İşaretçisi

RH-025 bağımsız Windows `browser-results.txt` kaydında toplam `50` Chromium testinde **`0` otomatik axe-core WCAG 2.1 AA ihlali** (`violations=0`) ve **`8` `incomplete=color-contrast`** işaretçisi gözlenmiştir:

1. `RH014_A11Y view=login-desktop` (`incomplete=1 review=color-contrast`)
2. `RH014_A11Y view=login-mobile` (`incomplete=1 review=color-contrast`)
3. `RH014_A11Y view=shell-desktop` (`incomplete=1 review=color-contrast`)
4. `RH015_A11Y view=dashboard` (`incomplete=color-contrast`)
5. `RH021_A11Y view=overview width=360` (`incomplete=1 review=color-contrast`)
6. `RH021_A11Y view=overview width=1440` (`incomplete=1 review=color-contrast`)
7. `RH024_A11Y view=dashboard width=360` (`incomplete=1 review=color-contrast`)
8. `RH024_A11Y view=dashboard width=1440` (`incomplete=1 review=color-contrast`)

## 2. Kök Neden ve Gerçek Renk Tokenları (`frontend/src/styles.css`)

- `frontend/src/styles.css` (satır 212–213, 277) `radial-gradient(#87aac354 1px, transparent 1px)` + `mask-image: linear-gradient(...)` dekoratif arka plan katmanı ve Recharts SVG grafik alanları kullanır. `axe-core`, gradyan veya SVG katmanı üzerine binen metinlerde arka plan rengini statik olarak hesaplayamadığı için kuralı `violation` değil `incomplete` olarak işaretler.
- Gerçek temel renk çiftleri (`frontend/src/styles.css`):
  - `--color-navy` (`#102745`) üzerinde `--color-surface` (`#f4f7fb`): **14,35:1** (WCAG AAA)
  - `--color-navy` (`#102745`) üzerinde `#ffffff`: **15,32:1** (WCAG AAA)
  - `#ffffff` üzerinde `--color-primary` (`#2563eb`): **5,17:1** (WCAG AA normal metin >= 4,5:1)
- Renk paleti veya tasarım sistemi değiştirilmesine gerek görülmemiştir.

## 3. Sınırlılık

Otomatik `axe-core` taramasında `0` ihlal görülmesi kapsamlı manuel ekran okuyucu (NVDA/JAWS/VoiceOver) veya tam WCAG 2.1 AA sertifikası değildir; yalnızca otomatik erişilebilirlik kontrollerinin ve klavye/odak testlerinin geçtiğini gösterir.
