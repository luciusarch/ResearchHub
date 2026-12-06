# ResearchHub — Jüri Teknik Savunma Rehberi (42 Soru ve Kanıtlı Yanıt)

Bu rehber, 18 teknik kategoride 42 jüri sorusunu gerçek kaynak sembolleri ve doğrulanmış akademik kanıtlarla yanıtlar.

## Sistem Tasarımı
1. **Neden tek ilişkisel veritabanı ve tek API seçildi?** Karmaşıklığı azaltmak, gerçek ACID işlemleri ve PostgreSQL 18.6 kısıtlarını dağıtık sistem gürültüsü olmadan kanıtlamak için (`compose.yaml`, `backend/app/main.py`).
2. **Neden PostgreSQL 18.6?** `FORCE RLS`, `CREATE PROCEDURE / CALL`, ertelenebilir constraint trigger, kısmi UNIQUE indeks ve `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` desteği (`schema-inventory.json`).
3. **Altyapı tekrar üretilebilirliği nasıl garanti ediliyor?** Sabit Docker imaj digest'leri (`postgres:18.6-bookworm@sha256:...`), hash-locked `backend/requirements.txt`, kilitli `frontend/package-lock.json` ve Alembic tek şema kaynağı.

## ER Modeli
4. **Neden 20 alan tablosu var?** Araştırma yaşam döngüsündeki kimlik, rol, beceri, fırsat, proje, üyelik, danışman, görev, başvuru, değerlendirme, bütçe, gider, kaynak, mentorluk, rıza ve audit olguları 3NF bağlantı tablolarına ayrıştırıldığı için (`03-er-full-20-tables.mmd`).
5. **`rh_private.recommendation_consent_events` neden 20 tabloya dahil değil?** Kişisel rıza geçmişini `public` alan şemasından yalıtan ayrı özel şemada salt eklemeli tablodur (`0023_recommendation_consent.py`).
6. **Neden tüm 30 FK'da `ON DELETE RESTRICT` kullanıldı ve hangi FK'ler `NULL` kabul eder?** Akademik denetim izini korumak için `ON DELETE RESTRICT` uygulanmıştır. `5` FK isteğe bağlı (`NULL` kabul eder): `projects.opportunity_id`, `tasks(project_id,milestone_id)`, `tasks(project_id,assignee_id)`, `expenses.decided_by`, `audit_logs.actor_id`; `3` ilişki `1:0..1` sınırındadır (`budgets.project_id`, `recommendation_profiles.user_id`, `applications(project_id,opportunity_id)`) ([ER_CARDINALITY.md](diagrams/ER_CARDINALITY.md)).

## Normalizasyon
7. **1NF–3NF nasıl sağlandı ve bileşik FK hedefleri aday anahtar mıdır?** Çok değerli listeler bağlantı tablolarına alındı; harcama para birimi `budgets.currency` üzerinde tutuldu. `projects(id,opportunity_id)` ve `milestones(project_id,id)` minimal aday anahtar değil, bileşik FK hedefi olan **süper anahtarlardır** (`NORMALIZATION.md`).
8. **Hiç denormalizasyon / kontrollü tekrar var mı?** Evet: `applications.opportunity_id` ve `tasks.project_id` (kilometre taşı atanmış görevlerde koşullu geçişli bağımlılık oluşturur) bileşik FK hedefini proje sınırına ve RLS kapsamına kilitlemek için kontrollü tekrar olarak belgelenmiştir (`NORMALIZATION.md`).

## SQL Kısıtları
9. **Proje başına tek aktif lider nasıl korunuyor?** Kısmi indeks + ertelenebilir constraint trigger (`0009_integrity.py`, `tests/integrity/test_team.py::test_leader_unique_transfer_and_archiving`).
10. **DOI tekilliği nasıl çalışır?** `research_resources` üzerinde proje kapsamlı kısmi UNIQUE indeks (`doi IS NOT NULL`); DOI olmayan kaynaklara izin verirken aynı projede aynı DOI'yi engeller (`0027_library_resource_commands.py`).
11. **Kapasite sınırları nerede kontrol ediliyor?** Hem `CHECK` kısıtlarında hem satır kilitli üyelik yordamında (`sp_add_project_member`, `tests/integrity/test_concurrency.py::test_last_team_slot[1]`).

## Stored Procedure (`14` `public.sp_*`)
12. **Stored procedure ile function farkı nedir?** `14` `CREATE PROCEDURE` (`sp_*`) durum değiştiren iş akışlarını `CALL` ile yürütür, kilit alır ve `audit_logs` yazar; `9` `CREATE FUNCTION` (`fn_*`) deterministik hesaplama/maskeleme/öneri döndürür (`sql-object-inventory.json`).
13. **Neden uygulama kodu yerine `CALL sp_*` kullanıldı?** İş kuralı, kilit ve audit kaydının tek atomik veritabanı sınırında kalması ve doğrudan DML'nin `rh_app` için kısıtlanması için (`tests/authorization/test_commands.py`).
14. **Hata olursa audit kaydı kalır mı?** Hayır; rollback tüm yazımları ve audit satırlarını birlikte geri alır (`tests/procedures/test_commands.py::test_caller_rollback_removes_all_command_writes_and_audits`).

## View (`9` `public` + `1` `rh_observation`)
15. **Görünümler neden kullanıldı?** `v_project_progress`, `v_project_budget_summary`, `v_mentor_workload` gibi raporlarda join kaynaklı çift sayımı (fan-out) önlemek ve tek kanonik SQL kaynağı sağlamak için (`tests/views/`).
16. **Neden 8 public görünümde `security_invoker=false, security_barrier=true` var?** Yetkili rapor sahibi (`rh_report`/`rh_mask`) altında tam bütçe/ilerleme toplamlarını hesaplarken `rh_private.actor_id()` ve `security_barrier` ile sızıntıyı önlemek için (`0018_authorized_reports.py`).
17. **Materialized view kullanıldı mı?** Hayır; tüm görünümler anlık tutarlılık için canlı sorgulanır.

## UDF (`9` kanonik `public.fn_*`)
18. **Kanonik bütçe bakiyesi nasıl hesaplanır?** `public.fn_get_remaining_budget` tahsis tutarından yalnızca `approved` giderleri düşer; `pending` giderler bakiyeden düşülmez (`tests/functions/test_reports.py`).
19. **Maskeleme neden veritabanında?** `fn_mask_email` ve `fn_mask_phone` ham kişisel iletişim bilgisinin uygulama katmanına çıkmadan maskelenmesini sağlar (`tests/functions/test_mask.py`).

## İndeks ve `EXPLAIN ANALYZE`
20. **Kaç indeks var ve nasıl seçildi?** `29` zorunlu + `4` isteğe bağlı (`0021_performance_indexes.py`) = `33` indeks.
21. **RH-011 ile RH-025 performans deneyleri neden ayrı ve indeksler her sorguyu hızlandırdı mı?** RH-011 `480` senaryoda indeks öncesi/sonrası karşılaştırmasıdır (`273` blob, `240/240` `equivalent=true`); birleştirilmiş 84 senaryoda `58` hızlı, `12` nötr, `14` yavaş sonuç (örn. küçük ölçekte `Q07` `-3,39%`) dürüstçe korunmuştur ([RH011_PERFORMANCE_TABLE.md](RH011_PERFORMANCE_TABLE.md)). RH-025 ise kısıtlı `rh_app` + HTTP eşzamanlılık çalışma zamanı ölçümüdür (`PERFORMANCE_SUMMARY.md`).
22. **Neden medyan ve P95 ayrı raporlanıyor?** Küçük örneklemlerde (`n=7` SQL, `n=8` HTTP) nearest-rank P95 tek kuyruk örneğine duyarlıdır; eşikler medyana uygulanır, P95 şeffaflık için ayrı verilir.

## Transaction ve Concurrency
23. **Eşzamanlı gider onayında bütçe aşımı nasıl önlenir?** `sp_approve_expense` ilgili `budgets` satırını `FOR UPDATE` ile kilitler; ikinci işlem güncel kalan bakiyeyi görüp `409 Conflict` ile geri alınır (`08-budget-approval-lock.mmd`).
24. **Proje ve lider nasıl atomik oluşturulur?** `sp_create_project` tek işlemde proje + lider üyelik + audit yazar; ertelenebilir constraint trigger lidersiz commit'i reddeder (`tests/integrity/test_team.py`).
25. **Kayıp HTTP yanıtında çift kayıt nasıl önlenir?** Kütüphane UI'da `201` sonrası ağ kopması simüle edildiğinde DOI tekilliği çift yazımı engeller ve yeniden arama mevcut kaydı gösterir (`RH025_SECURITY_E2E lost_ui_reconciled=true`).

## RBAC ve RLS
26. **RBAC ile FORCE RLS arasındaki fark nedir?** RBAC genel rol yetkisini (`admin`, `coordinator`, vb.), `FORCE RLS` (`98` politika) ise her satırda `rh_private.actor_id()` ile nesne düzeyinde erişimi zorunlu kılar.
27. **Bağlantı havuzunda aktör sızıntısı nasıl önlenir?** Her istekte `set_config('researchhub.actor_id', :uid, true)` (`SET LOCAL`) kullanılır; commit/rollback sonrası aynı `pg_backend_pid()` üzerinde bağlam sıfırlanır (`test_rh025_connection_pool_pid_reuse_and_append_only_audit`).
28. **Frontend menü gizlemesi güvenlik sağlar mı?** Hayır; yalnızca UX kolaylığıdır. Gerçek güvenlik FastAPI + PostgreSQL `FORCE RLS` + `SQLSTATE 42501` katmanındadır.

## JWT
29. **JWT nerede saklanır?** Tarayıcıda yalnızca React bellek içinde (`localStorage`/`sessionStorage` kullanılmaz); sayfa yenilemede veya çıkışta temizlenir.
30. **Stateless JWT'nin gerçek sınırlılığı nedir?** Parola değişikliği veya hesap yeniden etkinleştirmesinde eski süresi dolmamış token iptal edilmez (`R-02`). Bu sınır gizlenmeden belgelenmiştir.

## Audit
31. **`audit_logs` değiştirilebilir veya silinebilir mi?** Hayır; append-only tetikleyici ve kısıtlı `rh_app` ACL nedeniyle `UPDATE`/`DELETE` kesin `SQLSTATE 42501` ile reddedilir (`test_rh025_catalog_security_definer_and_restricted_logins`).
32. **Başarısız/yetkisiz istekler audit üretir mi?** Hayır; başarısız mutasyonlarda `audit_delta=0` doğrulanmıştır.

## Ekip Öneri Algoritması
33. **Ekip önerisi bir ML/LLM modeli mi?** Hayır. `public.fn_recommend_team_members` deterministik, açıklanabilir ağırlıklı puanlama (`%55` beceri + `%20` uygunluk + `%15` ilgi + `%10` deneyim) kullanır.
34. **Rıza geri çekildiğinde ne olur?** `POST /api/v1/team-builder/withdrawal` sonrası aday anında önerilerden düşer (`withdraw_excluded=true`) ve geçmiş `rh_private.recommendation_consent_events` tablosuna eklenir.

## FastAPI ve React
35. **Frontend–Backend sözleşme kayması nasıl önleniyor?** `app.api.export_contract` çıktısı `frontend/src/api/generated.ts` ile `npm run contract:check` adımında karşılaştırılır (`0` semantic drift).
36. **Kullanıcı değişiminde React Query önbelleği sızar mı?** Hayır; çıkışta önbellek sıfırlanır ve aynı `BrowserContext` üzerinde User B oturum açtığında User A'nın özel projesi görünmez (`RH025_CACHE_ISOLATION`).

## Test Stratejisi, CI ve Performans
37. **660 kanonik testin dağılımı nedir?** `395` pytest, `173` Vitest (`172` ham ad + `mentor.test.tsx:310-311` parametrik ayrımı), `42` Node, `50` Chromium (`unresolved_test_ids=0`; `135` Windows tekrarı hariç).
38. **Demo seed gerçek veri içerir mi?** Hayır; `--seed 42` ile tamamen kurgu (`Kurgu`, `.example`) verisi üretir ve yalnız `researchhub_seed_*` hedeflerine yüklenir.
39. **Performans sonuçları üretim garantisi midir?** Hayır; izole Compose + küçük örneklem (`n=7`/`n=8`) kabul kapısıdır (`R-06`).

## Proje Sınırlılıkları
40. **Frontend'deki 3 npm audit bulgusu neden kapatılmadı?** Yalnız `devDependencies` (`vitest@3.2.7`, `tinypool@1.1.1`) kapsamındadır (`npm audit --omit=dev` = `0`); düzeltme kırıcı `vitest@5.1.2` major sürümü gerektirir (`R-01`).
41. **Neden tüm 58 endpoint'te satır-bazlı doğrudan negatif assertion yok?** `25/58` doğrudan pozitif ve `21/58` doğrudan negatif AST/satır-bağlı doğrulanmıştır; kalan `37/58` yardımcı sarıcılarla dolaylı kapsanır ve açıkça `R-04` olarak belgelenmiştir.
42. **Erişilebilirlik ve PNG incelemesinde kalan sınır nedir?** `8` `color-contrast` işaretçisi `MANUAL_REVIEW_REQUIRED` (`R-05`) ve RH-025 arşivindeki tarihsel PNG'lerin incelenmeyen kısmı açıkça kayıtlıdır (`R-03`).
