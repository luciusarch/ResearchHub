# RH-026 · Erişilebilirlik ve Kontrast İncelemesi

## 1. Tarihsel 8 `color-contrast` İnceleme İşaretçisi

RH-025 bağımsız Windows `browser-results.txt` kaydında toplam `50` Chromium testinde **`0` otomatik axe-core WCAG 2.1 AA ihlali** (`violations=0`) ve **`8` `incomplete=color-contrast`** işaretçisi gözlenmiştir. Her işaretçi için öğe düzeyinde piksel-bileşik kontrast ölçümü bu aşamada yapılmadığından tüm 8 işaretçi dürüst biçimde **`MANUAL_REVIEW_REQUIRED`** olarak açık bırakılmıştır:

| # | İşaretçi | Görünüm / Genişlik | İlgili Arayüz Katmanı | Karar |
| --- | --- | --- | --- | --- |
| 1 | `RH014_A11Y view=login-desktop` | Giriş (masaüstü) | `.login-brand .brand-pattern` (`radial-gradient` + `mask-image`) | `MANUAL_REVIEW_REQUIRED` |
| 2 | `RH014_A11Y view=login-mobile` | Giriş (mobil) | `.login-brand .brand-pattern` (`radial-gradient` + `mask-image`) | `MANUAL_REVIEW_REQUIRED` |
| 3 | `RH014_A11Y view=shell-desktop` | Uygulama kabuğu (masaüstü) | Gezinme/arka plan katmanı | `MANUAL_REVIEW_REQUIRED` |
| 4 | `RH015_A11Y view=dashboard` | Ana Panel | Recharts SVG grafik ve kart yüzeyi | `MANUAL_REVIEW_REQUIRED` |
| 5 | `RH021_A11Y view=overview width=360` | Analitik genel bakış (`360px`) | Recharts SVG grafik yüzeyi | `MANUAL_REVIEW_REQUIRED` |
| 6 | `RH021_A11Y view=overview width=1440` | Analitik genel bakış (`1440px`) | Recharts SVG grafik yüzeyi | `MANUAL_REVIEW_REQUIRED` |
| 7 | `RH024_A11Y view=dashboard width=360` | Ana Panel (`360px`) | Recharts SVG grafik yüzeyi | `MANUAL_REVIEW_REQUIRED` |
| 8 | `RH024_A11Y view=dashboard width=1440` | Ana Panel (`1440px`) | Recharts SVG grafik yüzeyi | `MANUAL_REVIEW_REQUIRED` |

## 2. Temel Renk Tokenları ve Sınırlılık

- `frontend/src/styles.css` temel düz renk çiftleri (`#102745` / `#f4f7fb` = `14,35:1`; `#102745` / `#ffffff` = `15,32:1`; `#ffffff` / `#2563eb` = `5,17:1`) WCAG 2.1 AA sınırının üzerindedir; ancak genel CSS token çiftleri tek başına gradyan/SVG katmanlarındaki 8 işaretçinin kapandığı anlamına gelmez.
- Ürün tasarımında veya renk paletinde değişiklik yapılmamıştır.
- Otomatik `axe-core` taramasında `0` ihlal görülmesi kapsamlı manuel ekran okuyucu (NVDA/JAWS/VoiceOver) veya tam WCAG 2.1 AA sertifikası değildir.
