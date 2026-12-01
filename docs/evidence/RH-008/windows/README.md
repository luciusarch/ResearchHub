# RH-008 Windows kanıtı

1 Aralık 2026 tarihli PowerShell arşivi, `34bcaeb410042879ebe8dc724d0eaf615ec11fdb` üzerinde alınan migration, işlev, test ve servis sağlığı sonuçlarını içerir. PR #14’ün `a5655913247028bfa0d5bc9e16ab5b646e187662` birleştirmesi aynı Git ağacına sahiptir. [PR #14](https://github.com/luciusarch/ResearchHub/pull/14)

## Özgün dosyalar

| Dosya | Kodlama | Bayt | Gözlenen sonuç |
|---|---|---:|---|
| [commit.txt](commit.txt) | UTF-8 BOM | 45 | Test edilen uygulama commit’i |
| [revision-before.txt](revision-before.txt) | UTF-16 LE BOM | 46 | `0013_reporting_views` |
| [revision-after.txt](revision-after.txt) | UTF-16 LE BOM | 66 | `0014_business_functions (head)` |
| [alembic-check.txt](alembic-check.txt) | UTF-16 LE BOM | 76 | `No new upgrade operations detected.` |
| [catalog.txt](catalog.txt) | UTF-16 LE BOM | 7.774 | PostgreSQL 18.6, işlev imzaları, bağımlılıklar ve ACL |
| [function-tests.txt](function-tests.txt) | UTF-16 LE BOM | 7.328 | `20 passed in 11.30s` |
| [function-results.txt](function-results.txt) | UTF-8 BOM | 3.623 | 23 yapılandırılmış sonuç |
| [health.txt](health.txt) | UTF-16 LE BOM | 2.336 | Üç sağlıklı Compose servisi ve üç sağlık yanıtı |

ZIP SHA-256 değeri `cf710a7a076b81227b5a328eb1ea1e5f714afaf43a7218a56f5098fa4c5efeb8`. Sekiz dosya adı, güvenli çıkarma yolu, CRC ve bayt uzunluğu doğrulandı. Arşiv, çalışma ağacı, Git indeksi ve kapanış commit’indeki dosya baytları eşleşti. BOM, CRLF ve sağlık çıktısının komut sütunundaki terminal karakterleri özgün biçimiyle saklandı. Mahremiyet incelemesinde ham iletişim bilgisi, erişim belirteci veya kişisel dizin saptanmadı.

```text
5eb389afcb1533a2737062dff37d4564afce7f540574296dad03775803b8ae60  alembic-check.txt
569c45703404997d169b5ffc6f62b717df7401a05916151047edf476af755dc6  catalog.txt
bc4b33c0d9c2078baa7bb20b7323e440b093a00c4edff728b832f7d5c14ee58e  commit.txt
014ca8ff1d078a414725398ff6c166dc8b9fa6c6653ec23da4610e0cf4ee3edb  function-results.txt
4d24f6364ff1173ee4579bcd172e5d401a86e1b7bedcd4fe2f2d227a3e04b919  function-tests.txt
04035da2b48a12c0b0c385d4bd4cd0b2774e7699ee8e25348e59d429780c2697  health.txt
a053f793ba633351ba9ebf8c60dbb2420723981a1ffb20a1548739057d04f9d2  revision-after.txt
baff8a5b608ca2b866c981fbed491903661c4ac270f8a41249c3f95890342317  revision-before.txt
```

## Katalog ve bağımlılıklar

Windows ve bulut katalogları, dosyalar kendi kodlamalarıyla okunduğunda satır satır eşleşti. Dört `prokind=f` kaydı `LANGUAGE SQL`, `STRICT` ve `SECURITY INVOKER`. Hepsinde `search_path=pg_catalog, pg_temp` ve `public_execute=f`. Üç sayısal dönüş tipi `numeric`, maske dönüş tipi `text`. [Bulut kataloğu](../catalog.txt)

| İşlev imzası | Volatilite ve paralellik | Katalogda görülen kullanım |
|---|---|---|
| `fn_calculate_project_progress(bigint)` | `STABLE PARALLEL RESTRICTED` | `v_project_progress` okunur. |
| `fn_get_remaining_budget(bigint)` | `STABLE PARALLEL RESTRICTED` | `v_project_budget_summary` okunur. |
| `fn_calculate_project_eval_score(bigint)` | `STABLE PARALLEL RESTRICTED` | `v_project_success_stats` okunur. |
| `fn_mask_email(text)` | `IMMUTABLE PARALLEL SAFE` | `v_masked_student_profiles` çağırır. |

Maskeli görünüm `user_id`, `display_name`, `masked_email`, `masked_phone` sırasını, `security_invoker=true`, `security_barrier=true` ve kapalı `PUBLIC` ACL’yi korudu. Görünümün bağımlılığı kanonik `fn_mask_email(text)` işlevini gösterdi. Windows paketindeki katalog testi dört sütunun tür ve sırasını da doğrular. [Katalog testi](../../../../backend/tests/functions/test_catalog.py)

## Sonuç kayıtlarının karşılaştırması

`function-results.txt` içindeki 23 JSON kaydı, pytest ilerleme noktaları çıkarıldığında özgün test günlüğündeki satırlarla aynı. Windows ve bulut satırları ile ayrıştırılmış JSON alanları birebir eşleşti. Dağılım 10 `RH008_RESULT`, 3 `RH008_MASK`, 2 `RH008_DYNAMIC`, 7 `RH008_REVIEW` ve 1 `RH008_MIGRATION`. [Bulut sonuçları](../function-results.txt)

| Senaryo | İlerleme | Bakiye | Yayımlanmış puan |
|---|---:|---|---:|
| `fan_out` | %25,00 | 42,25 TRY | 85,00 |
| `empty_progress` | %0,00 | NULL | NULL |
| `expense_free_budget` | %25,00 | 125,00 TRY | NULL |
| `fully_consumed_budget` | %33,33 | 0,00 TRY | 87,50 |
| `zero_allocation` | %0,00 | 0,00 TRY | NULL |
| `null_project` | NULL | NULL | NULL |
| `missing_project` | NULL | NULL | NULL |

`complete_progress`, iki görev kapsam dışında kalırken %100,00 döndürdü. `currency_and_cancellation` için onay sonrası bakiye 28,75 EUR, iptal sonrası 30,00 EUR oldu. TRY bakiyesi 42,25 kaldı. `evaluation_boundaries` için yalnız taslak varken NULL, alt ve üst sınırlar 0,00 ile 100,00, yuvarlanan yayımlanmış ortalama 50,01 olarak kaydedildi.

Maske örnekleri `F***`, `Ş***` ve ek düzlemdeki U+10400 karakteriyle `𐐀***` verdi. Dolu sonuçlar dört Unicode kod noktasıdır. 34 uygunsuz örnek `****`, NULL girdi NULL verdi. Sınanan üst adres uzunluğu 254 UTF-8 baytıydı. Aktif çok rollü öğrenci için bir satır ve NULL telefon, pasif öğrenci için sıfır satır görüldü. İşlev, belgelenmiş gramerde ilk yerel kod noktasını açığa çıkarır. [Sınırlı maske grameri](../../../USER_DEFINED_FUNCTIONS.md#e-posta-maskeleme-grameri)

## İşlem, yetki ve migration sonuçları

Commit koşusunda gözlemci bağlantısının son okumasında ilerleme %25,00’dan %50,00’a, bakiye 42,25’ten 22,25 TRY’ye geçti. Yayımlanmış puan 85,00 kaldı. Ayrı rollback koşusunda yazıcı aynı geçici güncellemeleri gördü. Gözlemcinin son okuması o koşunun başlangıcındaki %25,00, 42,25 TRY ve 85,00 değerleriyle eşleşti. [İki işlem koşusu](function-results.txt)

| RLS uygulanan kaynak | Tam kapsam | Korumasız sonuç | İşlev |
|---|---:|---:|---|
| Görevler | %25,00 | %100,00 | NULL |
| Başvurular | 85,00 | 85,00 | NULL |
| Başvuru değerlendirmeleri | 85,00 | 80,00 | NULL |
| Masraflar | 42,25 TRY | 100,00 TRY | NULL |

Masraf görünümü kısıtlı rol için satır vermedi. Başvuru politikası altında örnek puan 85,00 kaldı. İşlev, kapsamın tamlığı doğrulanamadığı için NULL döndürdü. Erişilemeyen satırlarda üç işlevin sonucu NULL idi. Gerçek rol testinde dört işlev ve maskeli görünüm reddedildi. Yalnız EXECUTE ile kaynağı okumak `42501` verdi. `C` kolasyonu `Ş` harfini alfanümerik saymadı. `pg_unicode_fast` kullanan maske `Ş***` döndürdü.

Migration kaydı `0013_reporting_views` geri dönüşünde önceki maske ifadesinin geri geldiğini ve `0014_business_functions` yeniden uygulandığında kanonik maskenin `r***` döndürdüğünü gösterdi. RLS sonuçları savunma amaçlı geçici rol testlerinden gelir. Yetkili toplam görünürlüğü ve çalıştırma rolleri RH-009, maske sahipliği ve denetim uygulaması RH-010 kapsamında. [Yetki sınırı](../../../USER_DEFINED_FUNCTIONS.md#yetki-ve-görünürlük)

## Koşum kapsamı ve sağlık

Windows’ta 20 işlev testi 11,30 saniyede geçti. Bulutta 133 mevcut regresyon ve 20 yeni işlev testi olmak üzere toplam 153 test geçti. Windows günlüğünde üç Compose servisi `healthy`. Backend canlılığı `alive`, backend hazırlığı ve frontend proxy’si `ready`. [Bulut ve CI doğrulaması](../../RH-008.md) · [PowerShell kılavuzu](../../RH-008-windows.md)
