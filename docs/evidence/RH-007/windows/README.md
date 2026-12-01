# RH-007 Windows kanıtı

1 Aralık 2026 tarihli PowerShell arşivi, `80dd7cd7c9febfec132249f465051dfc0046d9e8` üzerinde alınan migration, görünüm, test ve servis sağlığı sonuçlarını içerir. PR #12’nin `b70432f446d5420612990d7aaa1ea6645a0a26bf` birleştirmesi aynı Git ağacına sahiptir. [PR #12](https://github.com/luciusarch/ResearchHub/pull/12)

## Özgün dosyalar

| Dosya | Kodlama | Bayt | Gözlenen sonuç |
|---|---|---:|---|
| [commit.txt](commit.txt) | UTF-8 BOM | 45 | Sınanan uygulama commit’i |
| [revision-before.txt](revision-before.txt) | UTF-16 LE BOM | 54 | `0012_business_procedures` |
| [revision-after.txt](revision-after.txt) | UTF-16 LE BOM | 60 | `0013_reporting_views (head)` |
| [alembic-check.txt](alembic-check.txt) | UTF-16 LE BOM | 76 | `No new upgrade operations detected.` |
| [catalog.txt](catalog.txt) | UTF-16 LE BOM | 20.758 | PostgreSQL 18.6, sekiz görünüm, türler, tanımlar, yetkiler ve bağımlılıklar |
| [view-tests.txt](view-tests.txt) | UTF-16 LE BOM | 13.408 | `16 passed in 7.99s` |
| [view-results.txt](view-results.txt) | UTF-8 BOM | 6.668 | 12 yapılandırılmış sayım, senaryo, işlem ve inceleme kaydı |
| [health.txt](health.txt) | UTF-16 LE BOM | 2.336 | Üç sağlıklı Compose servisi ve üç sağlık yanıtı |

ZIP SHA-256 değeri `cd6d96ed222e09ee3a79492b200aa23610f6810f13253dac5ac48225e9ab791e`. Arşivde tam sekiz beklenen dosya adı ve geçerli CRC bulundu. Arşiv girdileri, diske çıkarılan dosyalar ve Git indeksindeki blob’lar bayt düzeyinde eşleşti. Özgün BOM ve CRLF satır sonları korundu. Mahremiyet incelemesi kurgusal senaryo kimliklerini, katalog tanımlarını ve yerel servis çıktısını kapsadı. Kimlik bilgisi, erişim belirteci, ham iletişim bilgisi veya kişisel dizin saptanmadı.

Özgün dosyaların SHA-256 değerleri aşağıdadır.

```text
5eb389afcb1533a2737062dff37d4564afce7f540574296dad03775803b8ae60  alembic-check.txt
1ce7cf655dd3581b079683f72a67536f1bac3faa77bb54cf0572dfd5d4e1a6f0  catalog.txt
79bffdd81bb8151d302433e74784d6a559ca4c2a01248437f04842e1e50a2e40  commit.txt
bf4e9f07f18e0a2d6dde8f488392da3c4ed2bf2304cc902f6edc409189c9db1a  health.txt
0bf7513c2d69b630e373a1e5a54712a5d2ca64381f05c5fcb60cf237dccaffb5  revision-after.txt
e3ed76cc7bac8f42c125a2fcf5cec29a809eec313cc9c1b4f7cca5d99ab9493f  revision-before.txt
68c08690c4a502df20cc2b35d89ec9ed4cd60a6bbd763a1577654583d6116d0c  view-results.txt
2b9f970c66b5129ac519963edc70684a3d68aabb403a7e9fa8cd56dfc776e132  view-tests.txt
```

## Katalog ve sorgu sonuçları

Windows ve bulut katalogları, dosyalar kendi kodlamalarıyla okunduğunda satır satır eşleşti. PostgreSQL 18.6’da sekiz `relkind=v` nesnesi, 36 sıralı çıktı sütunu ve 20 görünüm–tablo bağımlılığı doğrulandı. Sekiz görünümde `security_invoker=true` ve `public_has_privileges=f`. Maske görünümünde ayrıca `security_barrier=true`. [Bulut kataloğu](../catalog.txt)

Windows `view-results.txt` dosyasındaki 12 JSON kaydı, pytest ilerleme noktaları ayıklandıktan sonra özgün test günlüğündeki satırlarla birebir eşleşti. `smoke` profili ve tohum 42 için sayımlar aşağıdadır.

| Görünüm | Windows ve bulut satır sayısı |
|---|---:|
| `v_project_progress` | 12 |
| `v_student_skills` | 46 |
| `v_team_workload` | 31 |
| `v_active_opportunities` | 5 |
| `v_mentor_workload` | 3 |
| `v_project_budget_summary` | 9 |
| `v_project_success_stats` | 12 |
| `v_masked_student_profiles` | 12 |

| Senaryo | Windows’ta gözlenen sonuç |
|---|---|
| `fan_out` | 6 toplam görev, 4 uygun, 1 tamamlanan ve %25,00 ilerleme. 3 aktif üye. TRY 100,00 tahsis, 57,75 onaylı, 80,00 bekleyen ve 42,25 bakiye. 3 değerlendirmenin 2’si yayımlanmış, ortalama 85,00. |
| `empty_progress` | Görev ve başvuru sayaçları sıfır, ilerleme %0,00, puan ortalaması NULL ve bütçe satırı yok. |
| `student_without_skills` | Beceri alanları NULL. Maske görünümünde e-posta `***`, telefon NULL. |
| `application_ready` | Fırsat 2, açık pencerede, ekip sınırı 5. |
| `zero_allocation` | TRY 0,00 tahsis ve bakiye, 230,56 bekleyen, %0,00 kullanım. |
| `expense_free_budget` | TRY 125,00 bakiye, sıfır onaylı ve bekleyen gider. |
| `fully_consumed_budget` | TRY 42,42 tahsis ve onay, 20,72 bekleyen, 0,00 bakiye, %100,00 kullanım. |

İki ortamın JSON kayıtları yalnız `application_ready.opportunity.closes_at` alanında farklıydı. Test fixture’ı her koşuda PostgreSQL saatinden bir gün önceyi sentetik referans olarak alır. Kapanış zamanı referansa 1.825 gün eklenerek hesaplanır. Görünüm gerçek komut başlangıç zamanını kullanır. Diğer alanlar, işlem anlık değerleri ve inceleme kayıtları bulut sonuçlarıyla eşleşti. [Bulut sorgu kayıtları](../view-results.txt)

## İşlem ve koruma testleri

Commit koşusunda beş prosedürün sonucu ayrı gözlemci bağlantısından okundu. Proje ilerlemesi %25,00’dan %50,00’a, onaylı gider 57,75’ten 77,75 TRY’ye yükseldi. Bekleyen gider 80,00’dan 60,00 TRY’ye, bakiye 42,25’ten 22,25 TRY’ye düştü. Başvuru sayısı 0’dan 1’e çıktı. Yeni proje %0,00 ilerlemeyle, yeni üye sıfır görevle göründü. Atanan kişinin açık ve tamamlanan görev sayaçları `(1,1) → (0,2)` oldu. Ayrı rollback koşusunda yazıcı geçici güncellemeleri gördü ve gözlemcinin son durumu o koşunun başlangıcıyla eşleşti. [Testteki gözlemci bağlantısı](../../../../backend/tests/views/test_procedure_consistency.py)

- İki geçerli bekleyen gider dar `numeric(14,2)` türe zorlandığında beklenen `22003` oluştu. Görünüm kısıtsız `numeric` ile toplamı `1999999999999.98` olarak döndürdü.
- Geçici RLS rolü ile korumasız hesap 100,00 TRY gösterdi. Tam kapsamda bakiye 42,25 TRY idi. Korumalı görünüm sıfır satır döndürerek kısmi bakiyenin raporlanmasını engelledi. RH-009 yetkili toplama kapsamının eksiksizliğini ayrıca doğrulayacak.

## Koşum kapsamı ve servis sağlığı

Windows’ta 16 görünüm testi 7,99 saniyede geçti. Bulut koşumunda 113 mevcut backend, 4 mevcut frontend ve 16 görünüm testi olmak üzere 133 test geçti. Windows kaydında PostgreSQL, backend ve frontend sağlıklı. Backend canlılığı `alive`, backend hazırlığı ve frontend proxy’si `ready`. [Bulut ve CI doğrulaması](../../RH-007.md) · [PowerShell kılavuzu](../../RH-007-windows.md)
