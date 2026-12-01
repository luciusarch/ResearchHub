# RH-010 Windows kanıtı

Arşiv uygulama commit’i `b0b32332073d98108a71ca0de78de09a649dcc0a` üzerinde alındı. PR #18’in `7a051bad4c9153cf67aa682a7dab2bc3329e5a56` birleştirmesi aynı Git ağacına sahip. [PR #18](https://github.com/luciusarch/ResearchHub/pull/18)

## Özgün arşiv

| Dosya | Bayt | Kodlama | SHA-256 |
|---|---:|---|---|
| [alembic-check.txt](alembic-check.txt) | 76 | UTF-16 LE BOM | `5eb389afcb1533a2737062dff37d4564afce7f540574296dad03775803b8ae60` |
| [audit-results.txt](audit-results.txt) | 1956 | UTF-8 BOM | `5cfc29ed63f1adb0bb2b1af3889e178becadd27a7714d813d94c80b6ef53f4f2` |
| [catalog.txt](catalog.txt) | 19622 | UTF-16 LE BOM | `64b16c0e734b73e5522ff7f146891ae098fde0d03385fc3d23de7181baf08c76` |
| [commit.txt](commit.txt) | 45 | UTF-8 BOM | `25ff4e73174cd3ffcbc31134b886d1e0e09c1b74cb06c45c37c05ed0c6addceb` |
| [concurrency-results.txt](concurrency-results.txt) | 10608 | UTF-16 LE BOM | `65e01ed66c7fb13e685f5da67456b6de328e39cd614c4124fa5b5950293630b4` |
| [health.txt](health.txt) | 2336 | UTF-16 LE BOM | `4cf93bc20f3c0c4d9539a53909cc4c8d20fde46f0bc2a395d7cbcedb982b850c` |
| [masking-results.txt](masking-results.txt) | 487 | UTF-8 BOM | `789656feca9e76a0d82d348816fbb0fe99464b40d893f85ae81b47b9c020371a` |
| [revision-after.txt](revision-after.txt) | 64 | UTF-16 LE BOM | `9cf31a2df3884e488714e2cdc0fe3515b3e757ccce1b3f7a5d290436cb0f23a7` |
| [revision-before.txt](revision-before.txt) | 52 | UTF-16 LE BOM | `b75cde9f7f0ee9f8e7c348a43c5651da6a96e1e1e34dba8dce881def0be628cc` |
| [role-provisioning.txt](role-provisioning.txt) | 168 | UTF-16 LE BOM | `73a8d4c595257b8ffad6785fc2c17cf1bd72347d35832d779fb131eac7a23737` |
| [security-results.txt](security-results.txt) | 3992 | UTF-8 BOM | `2d06cbf43fb533557019bfd3cf7b8a911a9628629d37f66427e1e6dd5c13f89a` |
| [test-results.txt](test-results.txt) | 14058 | UTF-16 LE BOM | `e7b933937708b21363a6f948b13fc49e1065a86e78df197986c0521c207838fd` |

ZIP SHA-256 değeri `2e2903e24742e0dae50bf9ab4b381ba3a6c16c0c30b93bb72a73f60b9ecbf2a9`. On iki girdinin adı, güvenli çıkarma yolu, CRC’si, boyutu ve SHA-256 değeri doğrulandı. ZIP girdileri, çalışma ağacı, Git indeksi ve kapanış commit’indeki blob’lar bayt düzeyinde eşleşti. BOM, CRLF, terminal karakterleri ve pytest ilerleme noktaları korundu. ZIP dosyası Git dışında tutuldu. Mahremiyet incelemesinde parola, belirteç, gizli bağlantı dizesi, parola doğrulayıcısı, ham kişisel iletişim veya kişisel dizin saptanmadı.

## PostgreSQL ve geçiş

Windows geliştirme veritabanı PostgreSQL 18.6 üzerinde `0018_authorized_reports` ile başladı ve `0019_production_masking` üzerinden `0020_audit_enforcement (head)` revizyonuna yükseldi. Rol hazırlığı `BEGIN`, advisory transaction lock için bir sonuç satırı, `DO` ve `COMMIT` verdi. Alembic `No new upgrade operations detected.` sonucunu döndürdü. Geçici test veritabanındaki `0018 → 0020 → 0018 → 0020` turunda beş tarihsel audit kaydı korundu. Ayrı ön denetim testinde üç uyumsuz tarihsel satır reddedildi ve saklanan veri değişmedi. [İşlem kaydı](test-results.txt) · [Migration testleri](../../../../backend/tests/masking_audit/test_audit_transactions.py)

Windows ve bulut katalogları BOM ve satır sonları çözüldüğünde 167 satır boyunca eşleşti. Şema kaynak sütun ACL’leri, politikalar, rutin öznitelikleri, varsayılan ACL’ler, sahipler ve tetikleyici tanımları karşılaştırıldı. [Bulut kataloğu](../catalog.txt)

- `rh_owner`, `rh_app`, `rh_authz`, `rh_command`, `rh_report`, `rh_mask` ve `rh_observer` katalogda NOLOGIN, NOINHERIT, NOSUPERUSER, NOBYPASSRLS, NOCREATEDB, NOCREATEROLE ve NOREPLICATION. Yönetilen rol üyeliği sıfır satır.
- 20 alan tablosunun tamamında ENABLE ve FORCE RLS etkin. 70 politika dağılımı `rh_app` 18, `rh_authz` 10, `rh_command` 25, `rh_mask` 1 ve `rh_report` 16.
- `v_masked_student_profiles` sahibi `rh_mask`. `security_barrier=true`, `security_invoker=false`. Dört alanı `user_id bigint`, `display_name text`, `masked_email text`, `masked_phone text`. Maske sahibinin kaynak izinleri yalnız kimlik, görünen ad, aktiflik, e-posta ve telefon sütunlarına. Aktif öğrenci ve öz/aktif proje kapsamı RLS ve kapsam yardımcısıyla uygulanıyor.
- `fn_mask_email(text)` ve `fn_mask_phone(text)` görünümün katalog bağımlılıkları. Her ikisi IMMUTABLE, STRICT, INVOKER, PARALLEL SAFE. EXECUTE yalnız sahip ve görünümde gereken `rh_app` ile `rh_mask` rollerine açık. `PUBLIC EXECUTE` kapalı.
- `v_audit_events` sahibi `rh_report`. Güvenlik bariyeri ve varsayılan owner-context ile güncel aktif yöneticiye `id`, `actor_id`, `action`, `entity_type`, `entity_id`, `occurred_at` alanlarını sunuyor. `old_data` ve `new_data` görünümde ve rapor sahibinin okuma ACL’sinde yok. `audit_logs` sahibi `rh_owner`. Komut için sınırlı INSERT, rapor için yönetici SELECT politikası ve iki koruma tetikleyicisi etkin. [Rol ve olay sözleşmesi](../../../MASKING_AND_AUDIT.md)

## Maske ve terminal kodlaması

Özgün maske özeti, tam test günlüğündeki 7 `MASK` ve 10 `PROFILE` satırıyla birebir eşleşti. Anlam karşılaştırmasında pytest ilerleme noktaları kaldırıldı ve yalnız iki e-posta değeri için aşağıdaki dönüşüm uygulandı. Ham dosyalar kendi kodlamalarıyla korundu. [Windows maske çıktısı](masking-results.txt) · [Bulut maskeleri](../masking-results.txt)

| Özgün terminal değeri | CP857 ile kodlanan baytlar | UTF-8 çözümü |
|---|---|---|
| `┼Ş***` | `C5 9E 2A 2A 2A` | `Ş***`, U+015E ve üç yıldız |
| `\u00ADÉÉÇ***` | `F0 90 90 80 2A 2A 2A` | `𐐀***`, U+10400 ve üç yıldız |

İkinci değerin ilk özgün kod noktası U+00AD SOFT HYPHEN. Python’da `value.encode("cp857").decode("utf-8")` iki değeri de bulut çıktısıyla eşleştirdi. ASCII e-posta `t***`, geçerli telefon `****42`, geçersiz telefon `****`; e-posta ve telefon NULL girdileri NULL. Gözlenen bozulma terminal gösteriminde, PostgreSQL karşılaştırmasının sonucu değişmedi.

Aktör 25, 26, 30 ve 31 için görünür küme `[25, 26]`. Aktör 29 ve 28 yalnız kendi profilini gördü. Aktör 27, 32, eksik kimlik ve kanonik olmayan `'001'` boş küme aldı. Tek kaynak satırı çoklu ilişki ve rolde yinelenmeyi önlüyor. Aktif üyelik ve atama koşulları kapsamı daraltıyor. Rızaya bağlı aday keşfi RH-019’da. [Kapsam ve atama testleri](../../../../backend/tests/masking_audit/test_profile_security.py)

## Audit özeti ve türetilmiş kayıt

Özgün `audit-results.txt` içindeki 20 satır ilgili tam günlük satırlarıyla birebir eşleşti. Tam günlüğün 25 audit satırı, özette bulunmayan beş kaydı da içeriyor: yük doğrulaması, çağıran rollback/savepoint, doğrulayıcı hatası, tarihsel geçiş ve ihlal ön denetimi. Eksik seçimin nedeni belirlenmedi. [Özgün özet](audit-results.txt) · [Tam özgün günlük](test-results.txt) · [Türetilmiş 25 kayıt](audit-results-derived.txt)

Türetilmiş metin kaynağının SHA-256 değeri `e7b933937708b21363a6f948b13fc49e1065a86e78df197986c0521c207838fd`. Aşağıdaki komut 25 satırı kaynak sırasıyla çıkarır. Türetilmiş dosya UTF-8/LF ve izlenebilirlik başlığı içerir. İçerik satırlarındaki pytest noktaları kalır.

```powershell
Select-String -LiteralPath test-results.txt -CaseSensitive -Pattern '^\.*AUDIT(_[A-Z]+)? ' |
    ForEach-Object { $_.Line }
```

- Yönetici 1 metadata satırı gördü. Denetçi, öğrenci, yönetici olmayan koordinatör ve eksik aktör 0. Beş audit çalışma rolünün mutation denemeleri `42501` ile reddedildi. 22 geçersiz yükün sınıf dağılımı bulutla eşleşti.
- Beş olayın iki tekrar kümesi iki ayrı test senaryosuna ait. Komut ve audit aktör/hedef çiftleri sırasıyla proje oluşturma 12/13, başvuru 3/6, üye ekleme 3/3, görev 2/1 ve gider 17/3. Yükler, OUT değerleri ve 22,25 TRY kalan tutar bulutla eşleşti. [Komut ve işlem testleri](../../../../backend/tests/masking_audit/test_audit_transactions.py)
- Çağıran rollback beş işlemi, savepoint bir işlemi geri aldı. Geçersiz çağrı `22023`, yetkisiz çağrı `42501`, doğrulayıcı hatası `23514` verdi. Son durumda doğrulayıcı hatasından sonra sıfır iş ve audit satırı yazılmıştı. Beş tarihsel satır korunurken üç uyumsuz kayıt sınıflandırıldı.

## Erişim ve kilit sonuçları

48 `BOUNDARY` satırı özgün tam günlükle birebir eşleşti. İlerleme noktaları ve sondaki biçim boşlukları ayrıştırıldığında bulutun BOUNDARY alt kümesiyle eşleşti. 41 `42501` yetersiz yetkiyi, 7 `42703` ise maskeli veya temizlenmiş projeksiyonda bulunmayan sütunu gösterdi. Ham temas ve parola özeti, ham audit yükü, yetkisiz audit görünümü, ayrıcalıklı role geçiş, audit UPDATE/DELETE/TRUNCATE, yazılabilir CTE ile silme, doğrudan ekleme, sequence, JOIN/alt sorgu ve özel yardımcı erişimleri sınandı. [Sınır kayıtları](security-results.txt) · [Bulut güvenlik ve kilit çıktısı](../security-results.txt)

Özgün ayrı yarış günlüğünde **9 test 10,26 saniyede** geçti. 14 kısıtlı yazıcı kaydı ve 9 yarış JSON kaydı eşleştirildi. Her senaryoda A, B ve gözlemci farklı PID kullanıyor. A, B’nin engelleyicisi ve commit eden taraf. B rollback oldu. İş durumu, SQLSTATE, kısıt adı ve audit sayısı RH-009 ve RH-010 bulut kayıtlarıyla eşleşti. PID ve süreler ortamdan geliyor. [Windows yarış günlüğü](concurrency-results.txt) · [RH-009 bulut yarışları](../../RH-009/concurrency-results.txt)

| Yarış | B SQLSTATE | Commit sonrası sonuç | Audit |
|---|---|---|---:|
| Aktörün işlem sırasında pasifleştirilmesi | `42501` | Pasif aktör, 0 başvuru | 0 |
| Başvuru süresinin dolması | `P2001` | Fırsat açık, süre dolu, 0 başvuru | 0 |
| Son ekip yeri | `P2001` | 4/4 üye, ikinci aday eklenmedi | 1 |
| Mükerrer gider onayı | `P2001` | Gider onaylı, toplam 77,75 TRY | 1 |
| Ortak bütçeyi aşan gider | `P2001` | İlk gider onaylı, ikincisi bekliyor, toplam 77,75 TRY | 1 |
| Aynı görev durumunun değiştirilmesi | `P2001` | `in_progress`, `completed_at=NULL` | 1 |
| Mükerrer başvuru | `23505` | Tek `submitted` başvuru | 1 |
| Fırsatın başvuru öncesi kapanması | `P2001` | Kapalı fırsat, 0 başvuru | 0 |
| Fırsatın proje öncesi kapanması | `P2001` | Kapalı fırsat, 0 yeni proje | 0 |

## Koşum kapsamı ve kabul

Windows’ta 29 maske ve audit testi **19,25 saniyede**, dokuz yarış testi **10,26 saniyede** geçti. İki koşumda 38 test yürütüldü. Bulutta 185 mevcut ve 29 yeni test olmak üzere 214 benzersiz test geçti. Yeni paket 30,35 saniye sürdü. Tekrar yürütülen dokuz yarış mevcut envanter içinde. Süreler test gözlemidir. RH-011 performans ölçümü ayrı kapsamdır. Üç Windows Compose servisi sağlıklı. Backend live `alive`, backend ready ve frontend proxy `ready`. [Sağlık kanıtı](health.txt)

PR #18 ve main koşularında RH-010 ile ilgili regresyon adımları başarılı. **RH-010 VERIFIED. AC-09 TESTED.** Doğrulanmış HTTP aktör bağlamı RH-012 kapsamında. Keyfi SQL çalıştırabilen bağlantılar özel GUC’yi değiştirebilir. Veritabanının ayrıcalıklı yönetimi ayrı bir güven sınırı. Denetçi olay kapsamı ve bağımsız proje gider onayı kapalı. [CI ayrıntıları](../../RH-010.md) · [PowerShell kılavuzu](../../RH-010-windows.md)
