# Tasarım sistemi

Academic Blue kimliği. Yeni UI çatısı yok: yerel CSS, Tailwind 4, lucide.

## Token'lar

Kaynak: [tokens.css](../../frontend/src/styles/tokens.css). Katman: palet (`--rh-*`) → anlamsal (`--color-*`, `--space-*`, `--radius-*`, `--shadow-*`, `--duration-*`, `--focus-*`) → bileşen.

| Rol | Değer | Kural |
| --- | --- | --- |
| Primary | `#2563EB` | Eylem ve seçim |
| Navigation | `#102745` | Kenar menüsü |
| Accent | `#0D9488` | Yalnız süs (beyazda 3,7:1). Metin için `--color-accent-text` |
| Background / Surface | `#F4F7FB` / `#FFFFFF` | Sayfa / kart |

- Bileşen CSS'i ham hex ve `--rh-*` yerine anlamsal token kullanır.
- Koyu tema ileride yalnız anlamsal katmanı `[data-theme="dark"]` altında geçersiz kılar. Bugün koyu tema yok.
- Kırılım noktaları: `--breakpoint-compact` 600px, `--breakpoint-shell` 900px (`AppShell` içindeki `matchMedia` ile aynı kalmalı). İçerik ızgaraları 768/1280px.
- Hareket: `--duration-fast` 140ms, `--duration-base` 200ms. `prefers-reduced-motion` süreleri sıfırlar, döngüyü durdurur.
- Kontrast: metin çiftleri ≥4,5:1; kontrol kenarlığı, odak ve aktif menü işareti ≥3:1.
- `--ink`, `--muted`, `--border` gibi eski adlar özellik CSS'leri için takma addır; RH-033'te kaldırılır.

## Bileşenler

| Bileşen | Kaynak |
| --- | --- |
| `Button`, `IconButton`, `Input`, `PasswordInput`, `Select`, `FormField` | [controls.tsx](../../frontend/src/components/ui/controls.tsx) |
| `Card`, `Badge`, `Alert`, `PageHeader`, `DataState` (yükleme, hata, boş, erişim reddi) | [surfaces.tsx](../../frontend/src/components/ui/surfaces.tsx) |
| `.table` tablo tabanı, yerel `<dialog>` tabanı | [styles.css](../../frontend/src/styles.css) |
| Modal davranışı | [Modal.tsx](../../frontend/src/components/layout/Modal.tsx) |

Kurallar: dokunma hedefi 44px; durum yalnız renkle anlatılmaz; etkileşimsiz karta hover verilmez; gradyan ve süs animasyonu eklenmez.

## Sayfa envanteri (54df07e)

| Rota | Durum |
| --- | --- |
| `/login` | Ortak bileşenler; marka paneli sabit hex kullanıyor |
| `/dashboard` | RH-028 temsili bölüm (gösterge kartları, tablolar, para seçimi) |
| `/opportunities`, `/applications` | `workflow.css`; yerel filtre stilleri |
| `/projects` | `workspace.css`; ayrı tablo stili, `.input` sınıflı select |
| `/team-builder` | Ortak `styles.css` sonunda özel kurallar |
| `/library`, `/mentors` | Ayrı dialog ve form düzenleri |
| `/budgets` | `budget.css` |
| `/analytics` | Ayrı tablo stili |
| `/observatory` | Stilsiz select ve tablo varyantları |
| `/admin` | Stilsiz select, ayrı tablo, sabit hex |
| `/settings` | Parola formu büyük ölçüde stilsiz |
| `/system-status` | Kabuk dışında ayrı marka başlığı |

## Öncelikli iyileştirme listesi

1. **P1** Ayarlar parola formu: `FormField` ve `PasswordInput` kullanımı.
2. **P1** Admin ve Observatory denetimleri: `Input`/`Select`, `.table`.
3. **P1** Kalan tabloları `.table` üzerine taşımak; dar ekran davranışı.
4. **P2** Özellik CSS'lerindeki sabit renkleri token'a çevirmek, takma adları kaldırmak.
5. **P2** Ortak dialog düzeni (başlık, eylem satırı).
6. **P2** Giriş ve sistem durumu markasını birleştirmek (RH-029).
7. **P3** Koyu tema.

## Gelecekte isteğe bağlı etkileşimler

"Liquid Bulge" ve "Butter Button" efektleri **uygulanmadı**. Eklenirse azaltılmış hareket tercihine uymalı ve isteğe bağlı kalmalıdır.
