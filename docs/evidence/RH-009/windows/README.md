# RH-009 Windows kanıtı

Windows PowerShell arşivi, uygulama commit’i `9f8c208949f41355e0657fcd2779a812c47914ed` üzerinde alındı. PR #16’nın `f00ca57eabb3cd5f0bb56961e6362d294ff75ee7` birleştirmesi aynı Git ağacına sahip. [PR #16](https://github.com/luciusarch/ResearchHub/pull/16)

## Özgün dosyalar

| Dosya | Bayt | Kodlama | SHA-256 |
|---|---:|---|---|
| [alembic-check.txt](alembic-check.txt) | 76 | UTF-16 LE BOM | `5eb389afcb1533a2737062dff37d4564afce7f540574296dad03775803b8ae60` |
| [authorization-results.txt](authorization-results.txt) | 20698 | UTF-16 LE BOM | `0b03af20afc5aa923f3ea8754bb6a0b791f3159985d263a53b403123bffb789c` |
| [catalog.txt](catalog.txt) | 53486 | UTF-16 LE BOM | `f45a82348f14d3558067cd7c4d0a362a2e2b667ad829b2b74eb92112c0bae887` |
| [commit.txt](commit.txt) | 45 | UTF-8 BOM | `694742b65c03e3e5239dc065751012f181c9ba66429cc411ba7ebda2bbd3fcbf` |
| [concurrency-results.txt](concurrency-results.txt) | 5284 | UTF-8 BOM | `d67d7fe15da70203cf0acc4beda3def4fb51defa85d8ff61af1d041c57e7cd0a` |
| [health.txt](health.txt) | 2368 | UTF-16 LE BOM | `b005bb8a78b85123a4cacd1d0d282ebc8ab28d7d07a7d0a9cd06af0f03277d86` |
| [report-visibility-results.txt](report-visibility-results.txt) | 378 | UTF-8 BOM | `e0d89f43bc2987bb70bb8eb8a5d3196077cabfa99f5e2c1f4f08b08716b004e9` |
| [revision-after.txt](revision-after.txt) | 66 | UTF-16 LE BOM | `45cae3e4df9b5cbb24b50689df1bf1633ed60eec2a72b4196bd75b3691b9221d` |
| [revision-before.txt](revision-before.txt) | 52 | UTF-16 LE BOM | `33ec79cda71173b1f2d1455bfd3edef67aa46d22ddd31be8425a86a2720720fe` |
| [role-provisioning.txt](role-provisioning.txt) | 168 | UTF-16 LE BOM | `73a8d4c595257b8ffad6785fc2c17cf1bd72347d35832d779fb131eac7a23737` |

ZIP SHA-256 değeri `4eda820436482da2b6d3810d5898e978d1430902c45cf01ed1b5026b496cd02b`. On girdinin CRC’si, adı, güvenli çıkarma yolu, boyutu ve SHA-256 değeri doğrulandı. ZIP girdileri, çıkarılan dosyalar, Git indeksi ve kapanış commit’indeki blob’lar bayt düzeyinde eşleşti. Git öznitelikleri BOM ve Windows CRLF’yi korur. Arşiv dosyasının kendisi Git dışında tutuldu.

Mahremiyet incelemesinde parola, parola doğrulama değeri, belirteç, gizli bağlantı dizesi, ham kişisel iletişim veya kişisel dizin saptanmadı. `rh009_login_` önekli UUID, testin geçici kullanıcı adıdır. Parola ayrı üretilir. Test, `rh_app` yetkilerini miras alan bu LOGIN rolünü sonunda kaldırır. Sağlık çıktısındaki komut sütununun terminal karakterleri ve pytest ilerleme noktaları özgün dosyalarda korundu. [LOGIN test düzeneği](../../../../backend/tests/authorization/test_boundaries.py)

## Rol hazırlığı ve migration

PostgreSQL 18.6 kataloğu kaydedildi. Rol hazırlığı `BEGIN`, `pg_advisory_xact_lock` için bir sonuç satırı, `DO` ve `COMMIT` gösterdi. Geliştirme veritabanının gözlenen ilerleyişi `0014_business_functions` revizyonundan `0018_authorized_reports (head)` revizyonuna. Alembic denetimi `No new upgrade operations detected.` sonucu verdi. İleri geçiş sırası `0015_authorization_roles` → `0016_row_security` → `0017_authorized_commands` → `0018_authorized_reports`.

`0014 → 0018 → 0014 → 0018` döngüsü testin geçici veritabanına ait. Test, 402 smoke satırının ve mantıksal parmak izinin korunduğunu (`fingerprint_preserved=True`), 0014 kataloğunun geri geldiğini ve yeniden yükseltmede 0018 kataloğunun eşleştiğini doğruladı. Windows geliştirme DB’sine ait before/after kayıtları yalnız ileri geçişi gösteriyor. [Migration testi](../../../../backend/tests/authorization/test_migrations.py)

## Güvenlik kataloğu

Windows ve bulut katalogları BOM ve satır sonları çözülünce 315 satır boyunca aynı. PostgreSQL sürümü, şema sahipliği, tablo/görünüm/rutin sahipliği, ilişki ACL’leri, 106 sütun ACL kaydı, politika ifadeleri, rutin ACL’leri ve yedi varsayılan ACL eşleşiyor. Ham dosya baytları farklı kodlama ve satır bitişleri taşır. [Bulut kataloğu](../catalog.txt)

- Yönetilen yedi rol `rh_owner`, `rh_app`, `rh_authz`, `rh_command`, `rh_report`, `rh_mask` ve `rh_observer`. Kurulum kataloğunda hepsi NOLOGIN, NOSUPERUSER, NOBYPASSRLS, NOCREATEDB, NOCREATEROLE, NOREPLICATION ve NOINHERIT. Yönetilen rol üyelik sorgusu sıfır satır verdi. Doğrudan LOGIN testi ayrı geçici kimlikle çalıştı.
- `rh_owner`, korunan şemalara ve 20 alan tablosuna sahip. 20 tabloda ENABLE ve FORCE RLS etkin. 68 politikanın dağılımı 18 uygulama, 10 yetki çözümleme, 25 komut, 15 rapor politikası.
- `rh_command`, beş SECURITY DEFINER prosedürün sahibi. `rh_report`, yedi yetkili görünümün sahibi. `rh_observer` yalnız `rh_observation` şema kullanımına ve `authorization_inventory` görünümünde SELECT iznine sahip. Maskeli profil sahibinde kalıyor ve uygulama erişimi RH-010’a kadar kapalı. Varsayılan rutin ACL’leri yalnız sahip EXECUTE iznini içeriyor. [Rol ve yetki sözleşmesi](../../../AUTHORIZATION.md)

## Erişim, bağlantı havuzu ve komutlar

24 `BOUNDARY` kaydı `42501` verdi. Kayıtlar dört ayrıcalıklı role geçişi, CREATE ROLE, izinsiz GRANT ve şemada CREATE işlemlerini, RLS kapatmayı, doğrudan INSERT/UPDATE/DELETE/TRUNCATE işlemlerini, ham audit okuma ve yazmayı, e-posta ve telefon sütunlarını, `password_hash`, iç yardımcılar ve öneri profili erişimini kapsıyor.

Geçici kısıtlı LOGIN ile aynı fiziksel bağlantı aktör 1 ve 2 için yeniden kullanıldı. Test, commit sonrası boş bağlamı, rollback sonrası temizliği ve savepoint geri dönüşünde önceki aktörün geri gelmesini doğruluyor. Eksik, boş, `01`, negatif, sıfır, NaN, bigint taşması ve bilinmeyen hesap vakalarının her birinde kullanıcı ve proje satırı sayısı sıfır. [Bağlantı ve ret kaydı](authorization-results.txt) · [Havuz testi](../../../../backend/tests/authorization/test_boundaries.py)

| Kısıtlı CALL | Commit sonucu |
|---|---|
| `sp_create_project` | `project_id=13` |
| `sp_submit_application` | `application_id=6` |
| `sp_add_project_member` | `member_user_id=12` |
| `sp_update_task_status` | `applied_status=in_progress` |
| `sp_approve_expense` | `expense_status=approved`, `remaining_amount=22.25` |

Test, beş iş sonucunu ve bunların beş audit olayını ayrı bağlantıdan denetliyor. 11 `DENIED` kaydı 6 yetki reddi (`42501`), 1 bulunamayan uygun aday (`P0002`), 1 benzersizlik çatışması (`23505`) ve 3 iş kuralı çatışması (`P2001`) içeriyor. Listelenmeyen kapalı fırsat ve bilinmeyen fırsat aynı `42501` sonucunu verdi. Yetkili aktörün kendi kapalı fırsatında `P2001` korundu. [Komut testi](../../../../backend/tests/authorization/test_commands.py)

## Yetkili raporlar

Üç rapor satırı, yetkilendirme günlüğünden özgün ilerleme noktalarıyla birebir seçilmiş. Yalnız anlam karşılaştırmasında noktalar göz ardı edildi. Üç sonuç bulutla eşleşti. [Windows raporları](report-visibility-results.txt) · [Bulut raporları](../report-visibility-results.txt)

| Kapsam | Gözlenen sonuç |
|---|---|
| Aktör 5, proje 2, ilerleme | 1 görünür ham görev. Tam raporda 4 uygun, 1 tamamlanmış görev ve %25,00. |
| Aktör 5, proje 2, bütçe ve değerlendirme | 0 görünür ham gider. Tahsis 100,00 TRY, onaylı 57,75, bekleyen 80,00, bakiye 42,25. 1 başvuru, 1 kabul, yayımlanmış ortalama 85,00. |
| Koordinatör 17, proje 2, gider kararı | Commit sonrası onaylı 77,75 TRY ve bakiye 22,25. Bağımsız rollback koşusunda bakiye 42,25. |

`rh_report` politikaları yetkili proje için doğru çocuk satırlarının tamamını toplar. Çağıranın doğrudan çocuk satırı kapsamı ayrı uygulanır. Bu ayrım ham görev ve gider görünürlüğünü genişletmeden tam toplam verir.

## Eşzamanlılık

23 satırın tamamı test günlüğüyle birebir eşleşti. 14 kısıtlı yazıcı kaydı dokuz JSON senaryosuyla eşleştirildi. Her senaryoda A, B ve gözlemci PID’leri farklı. A, B’yi bloke etti ve commit etti. B rollback oldu. Beş senaryoda iki yazıcı da kısıtlı komut kullandı. Kalan dört senaryoda A yönetim işlemini yaptı veya kilidi tuttu, B kısıtlı CALL ile yarıştı. SQLSTATE, kısıt adı, nihai iş durumu ve audit sayısı bulutla eşleşti. [Windows kilit kaydı](concurrency-results.txt) · [Bulut kilit kaydı](../concurrency-results.txt)

| Senaryo | B SQLSTATE | Son commit durumu | Audit |
|---|---|---|---:|
| `actor_deactivation_while_waiting` | `42501` | Aktör pasif, 0 başvuru | 0 |
| `application_window_expires_while_waiting` | `P2001` | Fırsat açık, süre doldu, 0 başvuru | 0 |
| `final_team_slot` | `P2001` | 4/4 aktif üye, ikinci aday eklenmedi | 1 |
| `duplicate_expense_approval` | `P2001` | Gider onaylı, toplam 77,75 TRY | 1 |
| `shared_budget_overflow` | `P2001` | İlk gider onaylı, ikincisi bekliyor, toplam 77,75 TRY | 1 |
| `same_expected_task_status` | `P2001` | `in_progress`, `completed_at=NULL` | 1 |
| `duplicate_application` | `23505` | Tek `submitted` başvuru | 1 |
| `opportunity_close_vs_application` | `P2001` | Fırsat kapalı, 0 başvuru | 0 |
| `opportunity_close_vs_project_creation` | `P2001` | Fırsat kapalı, 0 yeni proje | 0 |

## Koşum kapsamı ve kabul

Windows yetki paketi 23,34 saniyede **32 test** geçti. Bulutta 153 mevcut regresyon ve 32 yeni yetki testi olmak üzere **185 test** geçti. Bulut yetki paketi 31,26 saniye sürdü. PID, geçici LOGIN takısı ve süreler çalışma ortamına özgü. Bu süreler test koşum süresidir. RH-011 performans ölçümü ayrı kapsamda. Üç Windows Compose servisi `healthy`. Backend canlılığı `alive`, backend hazırlığı ve frontend proxy sonucu `ready`. [Servis çıktısı](health.txt)

PR ve main iş akışlarında RH-009 adımı başarılı. RH-009 teknik olarak **VERIFIED**. **AC-09 TESTED** kalır. GUC, güvenilen API sınırındadır. Keyfi SQL çalıştırabilen bağlantı `researchhub.actor_id` değerini değiştirebilir. Üretim maskesi ve audit denetimi RH-010, doğrulanmış HTTP kimliğinin DB aktörüne bağlanması RH-012 kapsamındadır. Bağımsız proje gider onayı kapalı ve öneri kapsamı RH-019’a ayrılmıştır. [CI ve bulut doğrulaması](../../RH-009.md) · [PowerShell kılavuzu](../../RH-009-windows.md)
