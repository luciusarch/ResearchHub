# RH-006 Windows kanıtı

1 Aralık 2026 tarihli PowerShell arşivi, `aaba55d017e3517dcb7b175b5fcb6bf372714011` üzerinde alınan migration, katalog, prosedür testi ve servis sağlığı sonuçlarını içerir. Bu commit, PR #10’un `144f14a3bf8736e6b2b326482248550076ffaf4f` birleştirmesiyle aynı Git ağacına sahiptir. [PR #10](https://github.com/luciusarch/ResearchHub/pull/10)

## Özgün dosyalar

| Dosya | Kodlama | Bayt | Gözlenen sonuç |
|---|---|---:|---|
| [commit.txt](commit.txt) | UTF-8 BOM | 45 | Sınanan uygulama commit’i |
| [revision-before.txt](revision-before.txt) | UTF-16 LE BOM | 56 | `0011_finance_applications` |
| [revision-after.txt](revision-after.txt) | UTF-16 LE BOM | 68 | `0012_business_procedures (head)` |
| [alembic-check.txt](alembic-check.txt) | UTF-16 LE BOM | 76 | `No new upgrade operations detected.` |
| [catalog.txt](catalog.txt) | UTF-16 LE BOM | 46.028 | PostgreSQL 18.6, sekiz rutinin imza, yetki ve tanımları |
| [procedure-tests.txt](procedure-tests.txt) | UTF-16 LE BOM | 10.878 | `33 passed in 18.95s` |
| [call-results.txt](call-results.txt) | UTF-8 BOM | 1.518 | Beş CALL, beş denetim olayı ve bir bütçe reddi |
| [concurrency-results.txt](concurrency-results.txt) | UTF-8 BOM | 3.870 | Dokuz yarışta kilit beklemesi ve ayrı oturumdan kalıcı durum |
| [health.txt](health.txt) | UTF-16 LE BOM | 2.336 | Üç sağlıklı servis ve üç sağlık yanıtı |

Arşiv tam dokuz giriş içeriyor ve CRC denetimi geçti. Çalışma ağacı ve Git indeksindeki dokuz dosya arşiv girdileriyle bayt düzeyinde karşılaştırıldı. Özgün BOM ve CRLF satır sonları korundu. ZIP SHA-256 değeri `98e93ba7acf9a9da4b5f1972e8d635137793e653e1d7aca64766ef26fc972da6`. Mahremiyet incelemesinde sentetik kimlikler, prosedür tanımları ve yerel servis çıktıları görüldü. Parola, erişim belirteci veya kişisel dizin saptanmadı.

## Katalog, CALL ve denetim kayıtları

Katalogda beş prosedür `prokind=p`, üç iç yardımcı fonksiyon `prokind=f` olarak kayıtlı. Sekizinde de `security_definer=f` ve `public_execute=f`. Rutin imzaları, IN/OUT sıraları, ACL’ler ve tanımlar bulut kataloğuyla eşleşir. [Bulut kataloğu](../catalog.txt)

| Prosedür | OUT | Gözlenen denetim olayı |
|---|---|---|
| `sp_create_project` | `project_id=13` | `project_created` |
| `sp_submit_application` | `application_id=6` | `application_submitted` |
| `sp_add_project_member` | `member_user_id=12` | `member_added` |
| `sp_update_task_status` | `applied_status=in_progress` | `task_status_changed` |
| `sp_approve_expense` | `expense_status=approved`, `remaining_amount=22.25` | `expense_approved` |

Beş denetim olayı commit sonrası sorgudan alındı. Olumsuz bütçe testinde 60,00 tutarındaki masraf reddedildi, durum `pending` ve onaylı toplam 57,75 kaldı. CALL, denetim ve bütçe satırları, PowerShell’in ayırdığı dosya ile özgün pytest günlüğünde aynı. Bulut çıktısındaki değerler ve JSON alanları da eşleşiyor. [Bulut CALL ve denetim kayıtları](../call-results.txt)

## Eşzamanlılık

Her kayıtta A, B ve gözlemci PID’leri farklı. A’nın PID’si B’yi bekleten süreçler arasında. A commit etti ve B beklenen SQLSTATE ile geri alındı. Yeni gözlemci işleminden okunan kalıcı durum, A’nın OUT değeri ve B’nin kural adı bulut koşusuyla eşleşiyor. Aşağıdaki dokuz satır başarılı test senaryolarının sonuçlarıdır. [Bulut yarış kayıtları](../concurrency-results.txt)

| Senaryo | B SQLSTATE | Commit sonrası durum |
|---|---|---|
| `opportunity_close_vs_project_creation` | `P2001` | Fırsat kapalı. Yeni proje ve denetim olayı yok. |
| `duplicate_application` | `23505` | Tek `submitted` başvuru ve tek denetim olayı. |
| `opportunity_close_vs_application` | `P2001` | Fırsat kapalı. Başvuru ve denetim olayı yok. |
| `final_team_slot` | `P2001` | Dört aktif üye, kapasite dört. İkinci aday yok, tek denetim olayı. |
| `same_expected_task_status` | `P2001` | Görev `in_progress`, tamamlanma zamanı boş ve tek denetim olayı. |
| `duplicate_expense_approval` | `P2001` | Masraf onaylı, toplam 77,75 ve tek denetim olayı. |
| `shared_budget_overflow` | `P2001` | İlk masraf onaylı, ikinci masraf `pending`, toplam 77,75 ve tek denetim olayı. |
| `actor_deactivation_while_waiting` | `42501` | Hesap pasif. Başvuru ve denetim olayı yok. |
| `application_window_expires_while_waiting` | `P2001` | Fırsat `open`, pencere süresi dolmuş. Başvuru ve denetim olayı yok. |

## Test kapsamı ve servisler

Windows’ta 33 prosedür testi 18,95 saniyede geçti. Buluttaki 117 testin 80’i mevcut backend, dördü mevcut frontend, 33’ü prosedür testidir. Windows günlüğünde PostgreSQL, backend ve frontend `healthy`. Backend canlılık yanıtı `alive`, backend hazırlık ve frontend proxy yanıtları `ready`. [Bulut regresyonu ve CI](../../RH-006.md) · [PowerShell doğrulama adımları](../../RH-006-windows.md)
