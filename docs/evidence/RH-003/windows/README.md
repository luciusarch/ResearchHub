# RH-003 Windows doğrulaması

Proje sahibi doğrulama görüntülerini 30 Kasım 2026’da Windows Docker Desktop ve PowerShell oturumundan paylaştı. Tarih, arşivin teslimine dayanır. Sekiz özgün PNG, arşiv girdileriyle bayt düzeyinde eşleşir. PNG imzaları ve görüntülerin tam olarak açılabildiği doğrulandı. Görseller parola, erişim belirteci, kimlik bilgisi ve hassas kişisel veri açısından incelendi. Görüntülerde bu tür veri saptanmadı.

## Görüntü envanteri

| Görüntü | Boyut | Gözlenen sonuç |
|---|---:|---|
| [01-before-migration.png](01-before-migration.png) | 1908 × 666 | Backend ve frontend imajları derlendi. Üç servis sağlıklı. Mevcut PostgreSQL kapsayıcısı çalışıyor ve Alembic `0001_bootstrap` gösteriyor. |
| [02-migration-success.png](02-migration-success.png) | 1912 × 635 | `upgrade head` sonrası `current --check-heads` çıktısı `0008_currency_codes (head)`. `alembic check` sonucu `No new upgrade operations detected.` |
| [03-database-tables.png](03-database-tables.png) | 1902 × 996 | `\\dt public.*` çıktısı `alembic_version` ile 21 tablo gösteriyor. Kalan 20 tablo RH-003 alan envanteriyle eşleşiyor. |
| [04-schema-catalog.png](04-schema-catalog.png) | 1332 × 430 | PostgreSQL 18.6, Alembic revizyonu ve katalog özet sayımları görülüyor. |
| [05-foreign-key-constraints.png](05-foreign-key-constraints.png) | 1490 × 1037 | `public.tasks` ve `public.applications` tanımlarında PK, CHECK ve bileşik FK’ler, görev tablosunda NOT NULL ve başvuruda `UNIQUE (project_id, opportunity_id)` görünüyor. |
| [05b-applications-constraints-continuation.png](05b-applications-constraints-continuation.png) | 1647 × 240 | `public.applications` tanımının devamında NOT NULL kolonları ve `application_evaluations` tablosundan gelen FK görünüyor. |
| [06-schema-tests.png](06-schema-tests.png) | 973 × 113 | Gerçek PostgreSQL üzerinde `pytest -q tests/schema` sonucu `7 passed in 0.98s`. |
| [07-regression-build-and-health.png](07-regression-build-and-health.png) | 1913 × 1028 | Üretim derlemesinde `tsc --noEmit` geçti. Vite 1.801 modülü dönüştürdü ve derlemeyi 2,40 saniyede tamamladı. Üç kapsayıcı sağlıklı. Backend canlılık yanıtı `alive`, backend ve frontend proxy hazırlık yanıtları `ready`. |

Alembic çıktıları mevcut geliştirme veritabanının bootstrap revizyonundan ileriye yükseltildiğini gösteriyor. Downgrade ve yeniden yükseltme güvencesi geçici veritabanında yürütülen şema testlerinden geliyor.

## Katalog karşılaştırması

| Ölçüt | Windows | Bulut Linux |
|---|---:|---:|
| PostgreSQL | 18.6 | 18.6 |
| Alembic revizyonu | `0008_currency_codes` | `0008_currency_codes` |
| Alan tablosu | 20 | 20 |
| Toplam `public` tablosu | 21 | 21, alan tabloları ve `alembic_version` |
| Kolon | 114 | 114 |
| NOT NULL kolon | 89 | 89 |
| NULL kabul eden kolon, 114 − 89 | 25 | 25 |
| Identity kolon | 13 | 13 |
| PK | 20 | 20 |
| FK | 30 | 30 |
| UNIQUE kısıtı | 6 | 6 |
| CHECK kısıtı | 29 | 29 |
| Bileşik PK, FK ve UNIQUE | 13 | 13 |

Ekranda görülen sayımlar, sürümler ve alan tabloları bulut kanıtıyla eşleşiyor. Teslim edilen ZIP yalnız PNG içeriyor. `rh003-windows-catalog.txt` dosyasının ilk 20 satırı görüntüde okunabiliyor. Tam Windows katalog metni paylaşılmadığından ayrıntılı satır karşılaştırması görünen çıktılarla sınırlı. PK ve UNIQUE kısıtlarını destekleyen 26 indeks, 2 tekil ifade indeksi ve toplam 28 alan indeksi bulut kataloğundan ölçüldü. [Windows katalog görüntüsü](04-schema-catalog.png) · [Bulut katalog çıktısı](../catalog.txt)

## Bileşik yabancı anahtarlar

| Kaynak | Hedef | Veritabanı güvencesi |
|---|---|---|
| `tasks(project_id, assignee_id)` | `project_members(project_id, user_id)` | Atanan kullanıcı için aynı projeye ait bir üyelik satırı gerekir. |
| `tasks(project_id, milestone_id)` | `milestones(project_id, id)` | Seçilen kilometre taşı görevin projesine ait olmalıdır. |
| `applications(project_id, opportunity_id)` | `projects(id, opportunity_id)` | Başvurudaki fırsat projenin kendisine bağlanan fırsatla eşleşmelidir. |

`applications` tablosundaki iki kapsam kolonu NOT NULL ve çift UNIQUE olduğundan aynı proje ve fırsat için ikinci başvuru reddedilir. Aktif üyelik, yarış koşullarında ekip kapasitesi ve diğer satırlar arası iş kuralları RH-004 kapsamındadır. [Tablo tanımları](05-foreign-key-constraints.png) · [Başvuru tanımının devamı](05b-applications-constraints-continuation.png)

## Test ve CI kapsamı

Windows görüntüleri 7 şema testini, üretim derlemesi içindeki TypeScript denetimini, Vite derlemesini ve üç servis için sağlık sonuçlarını belgeler. Görünen sağlık değerleri yanıt gövdeleridir. Backend birim testleri, ayrı PostgreSQL entegrasyon paketi ve Vitest sonuçları için bulut Linux kaydı 4 birim, 3 entegrasyon, 7 şema ve 4 frontend testi olmak üzere toplam 18 başarılı test belgeler. Windows çalıştırmasının commit SHA’sı görüntülerde yer almıyor. Proje sahibi ilgili dalın doğrulanmış commit’ini `ee720662e17734d40aa2ccec35f5dbfa0d8ef7c1` olarak bildirdi. [Bulut test kaydı](../../RH-003.md#bulut-kontrolleri)

GitHub Actions `Development checks` koşusu `46395514163`, PR #4’ün `ee720662e17734d40aa2ccec35f5dbfa0d8ef7c1` başı için başarıyla tamamlandı. Geçici PostgreSQL veritabanında şema ve migration yaşam döngüsünü doğrulayan adımın sonucu `success`. Birleştirme commit’i `a5b598aaa3545ba38ceec4e0cdeaf9fc71cc50a7` için koşu `46395764050` da `success`. [PR denetimleri](https://github.com/luciusarch/ResearchHub/pull/4/checks) · [PR koşusu](https://github.com/luciusarch/ResearchHub/actions/runs/46395514163/job/141768407687) · [Main koşusu](https://github.com/luciusarch/ResearchHub/actions/runs/46395764050)
