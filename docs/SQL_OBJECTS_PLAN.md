# PostgreSQL nesne sözleşmeleri

Tipler veri sözlüğüne uyar. Prosedürler RH-006, görünümler RH-007 ve dört işlev RH-008 ile uygulandı. Aktör, `researchhub.actor_id` işlem bağlamından alınır. Çağıran işlem sahibidir ve başarılı komut izin listeli `audit_logs` olayı ekler. Hata halinde işlem veya ilgili SAVEPOINT geri alınır. Yarış testleri ayrı bağlantılar ve PostgreSQL kilit gözlemi kullanır. [Veri sözlüğü](DATA_DICTIONARY.md) · [Uygulanan CALL imzaları](STORED_PROCEDURES.md) · [İşlev sözleşmeleri](USER_DEFINED_FUNCTIONS.md)

RH-006 komutlarında RH-004 kilit sıraları ve durum geçişleri geçerlidir. İç tetikleyici ve yetki fonksiyonları ilgili komutların altyapısıdır. Bağımsız proje masraf onayı, yetki kararı açık olduğu sürece reddedilir. [Bütünlük ve SQLSTATE sözleşmesi](DATA_INTEGRITY.md)

## Prosedürler

| CALL ve OUT | Tablolar, önkoşul ve yetki | Kilit, hata ve denetim | Olumlu, olumsuz ve yarış testi |
|---|---|---|---|
| sp_create_project(title, summary, starts_at, target_end_at?, opportunity_id?, independent_team_limit?) → project_id | projects, project_members, opportunities, audit_logs. Yetkili aktif öğrenci/koordinatör, bağlıysa açık fırsat, bağımsızsa doğrulanmış pozitif yerel limit | Bağlı fırsatı önce kilitle, proje ve lideri atomik ekle. Geçersiz limit 22023, kapalı fırsat P2001, project_created | Liderli proje; bağlı projeye istemci limiti reddi; fırsat kapatma ile yaratmanın seri sonucu |
| sp_submit_application(project_id) → application_id | projects, project_members, opportunities, applications, audit_logs. Aktif lider, bağlı açık fırsat ve geçerli son tarih, geçerli kapasite | Fırsat → proje. Kilit sonrası `clock_timestamp()`. 23505 mükerrer, P2001 süre/durum, application_submitted | Başvuru, başkasının projesi ve süre sonu. İki eşzamanlı başvurudan tek satır |
| sp_add_project_member(project_id, candidate_id) → member_user_id | opportunities, projects, project_members, users, audit_logs. Aktif lider, aday uygun ve aktif, proje aktif | Varsa fırsat → proje → ilgili üyelik/hesap; limit yalnız otoritatif kaynaktan, aktif mükerrer 23505, dolu P2001, member_added | Yeni ve yeniden etkin üyelik; dolu/yetkisiz; son koltuk yarışında tek başarılı |
| sp_update_task_status(task_id, expected_status, new_status) → applied_status | tasks, projects, project_members, audit_logs. Aktif proje; lider veya kendi görevi üzerinde aktif atanan. İzinli todo/in_progress/review/done geçişleri, iptal/arşiv yalnız lider | Proje → görev, eski durumu doğrula ve done durumuna girerken completed_at alanını doldur, yeniden açarken temizle, arşive alırken koru. Eski durum P2001, bilinmeyen durum 22023, task_status_changed | Geçerli geçiş; kapalı görev/yetkisiz; aynı eski durumdan iki geçişte yalnız biri başarılı |
| sp_approve_expense(expense_id) → expense_status, remaining_amount | budgets, expenses, projects, opportunities, audit_logs. Fırsatın aktif koordinatörü, başkasının `pending` isteği ve yeterli bütçe | Fırsat sahipliğinde paylaşım kilidi, ardından bütçe → masraf. Kilit sonrası güncel toplam. Yetersiz bakiye ve ikinci karar P2001, expense_approved | Kalan tutar, kendi isteği ve bağımsız proje reddi, aynı masraf ve toplamı aşan onay yarışları |

RH-020 iki araştırma kaynağı ve dört danışman görüşmesi yordamı ekler. Her kaynak yazımı güncel proje liderliğini, her danışman yazımı etkin danışman rolünü ve güncel atamayı denetler. İlgili sürüm ve audit olayı aynı işlemde güncellenir. `fn_completed_mentor_feedback(bigint)`, proje yetkisi denetlenen tamamlanmış geri bildirim projeksiyonudur. RH-020 komutları geçersiz işlem parametrelerini SQLSTATE `22023` üzerinden HTTP `400` olarak eşler. `0030_library_runtime_contract` kataloğunda 11 iş yordamı, dokuz rapor görünümü ve sekiz kanonik işlev doğrulandı. [RH-020 imzaları](LIBRARY_MENTOR.md) · [Katalog](evidence/RH-020/final/catalog.txt)

## Görünümler

RH-009 yedi raporu `rh_report` sahibi ve FORCE RLS ile sunar. RH-010 maskeli görünümü `rh_mask` sahipli ve FORCE RLS ile sunar. `PUBLIC` ayrıcalıkları kapalıdır. Çocuk kümeleri kendi anahtarında gruplanır, boş sayımlar sıfır ve boş ortalama NULL döner. Maskeli görünümde güvenlik bariyeri, kanonik e-posta ve telefon maskeleri vardır. Olay metadata’sı için RH-010 ayrıca `v_audit_events` yönetim görünümünü sağlar. [Uygulanan sütun tipleri, kapsam ve NULL davranışı](DATABASE_VIEWS.md)

| Görünüm | Girdiler ve beklenen sütunlar | Kapsam, rol ve RLS | Toplulaştırma, performans, ekran ve doğrulama |
|---|---|---|---|
| v_project_progress | projects, tasks → project_id, eligible_count, done_count, progress_pct | Görünür projede tutarlı görev kapsamı, rh_app | Tek görev ön toplamı, boşta 0%; (project_id,status) adayı, Dashboard; iptal/boş ve çapraz proje testi |
| v_student_skills | users, roles, user_roles, user_skills, skills → user_id, skill_id, skill_label, proficiency | Aktif öğrenci, öz beceriler. Aday keşfi açık rıza ve yetki gerektirir. | Beceri başına satır, becerisiz öğrenci için NULL beceri; user_skills PK, ekip ekranı; özel sütun yok ve görünürlük testi |
| v_team_workload | project_members, tasks → project_id, user_id, open_count, done_count | Görünür proje ve aktif üyelikler, rh_app | Atanan görevler (project_id,assignee_id) bazında toplanır. Açık `todo/in_progress/review`, tamamlanan `done`. Boş görevde 0, üyesiz projede satır yok. |
| v_active_opportunities | opportunities → opportunity_id, title, organizer, category, closes_at, max_team_size | Açık ve zaman penceresindeki görünür fırsat, rh_app | `open` ve `[opens_at, closes_at)` penceresi `statement_timestamp()` ile denetlenir. |
| v_mentor_workload | project_advisors, mentor_sessions → advisor_id, active_project_count, upcoming_session_count | Danışmanın kendi ilişkileri veya yetkili koordinatör, rh_app | Aktif atama ve aynı kapsamdaki gelecekteki `scheduled` görüşmeler ayrı gruplarda sayılır. Aktif atama yoksa satır yok, görüşme yoksa 0. |
| v_project_budget_summary | budgets, expenses → project_id, currency, allocated_amount, approved_amount, pending_amount, remaining_amount, utilization_pct | Aktif lider veya fırsat koordinatörü. `rh_report` projenin bütün onaylı ve bekleyen giderlerini okur. | Yalnız onaylı gider bakiyeyi azaltır. Bekleyen toplam `numeric`. Masrafsız bütçede bakiye tahsis, sıfır tahsiste oran 0. |
| v_project_success_stats | projects, applications, application_evaluations → project_id, application_count, accepted_count, published_avg_score | Yetkili proje ve yayımlanmış skor politikası, rh_app | Önce başvuru başına yayın ortalaması, sonra proje; başvuru yoksa 0 ve skor NULL, değerlendirme yoksa NULL; Analytics ve iki değerlendiriciyle sayım testi |
| v_masked_student_profiles | users, roles, user_roles → user_id, display_name, masked_email, masked_phone | Öz profil veya aktif projeden yetkili üye kapsamı. `rh_mask` sahipliği ve FORCE RLS. | Öğrenci başına tek satır. `fn_mask_email` ve `fn_mask_phone`, NULL korunur. |

## Fonksiyonlar

| CREATE FUNCTION imzası | Kural, NULL ve sınırlar | Volatilite, bağlam, bağımlılık ve test |
|---|---|---|
| fn_calculate_project_progress(project_id) → numeric | Uygun görevler içinde done yüzdesi, boşta 0, NULL/görünmeyen proje için NULL | STABLE STRICT INVOKER, v_project_progress. Boş, tümü done ve görünmeyen proje. |
| fn_calculate_team_compatibility(project_id, candidate_id) → bileşenler ve total_score | Geçersiz, görünmeyen veya rızasız adayda sıfır satır. Eksik sinyal 0. Yalnız etkin lider ve kapasitesi olan etkin proje. | Katman 2, RH-019. STABLE INVOKER; project_skills, project_members, user_skills, recommendation_profiles, opportunities; eksik, eşik, gizli ve rızası çekilmiş aday |
| fn_get_remaining_budget(project_id) → numeric | Tahsis eksi approved toplamı, 0 masraf geçerli, bütçe yok/gizli veya NULL girdi NULL | STABLE STRICT INVOKER, v_project_budget_summary. Sıfır, iptal ve gizli bütçe. |
| fn_calculate_project_eval_score(project_id) → numeric | Başvuru ortalamalarının ortalaması, yalnız yayımlanmış değer. Yayımlanmış veri yoksa veya proje görünmezse NULL. | STABLE STRICT INVOKER, v_project_success_stats. Karma veri, sınır 0/100 ve görünmeyen taslak. |
| fn_mask_email(email) → text | NULL → NULL. Desteklenen biçimde ilk yerel kod noktası ve `***`. Diğer metinlerde `****`. | IMMUTABLE STRICT INVOKER, saf metin işlemi. Tek harf, Unicode, bozuk giriş, NULL. |
| fn_mask_phone(phone) → text | NULL → NULL. 7–15 ASCII rakam ve izinli ayırıcılarla son iki rakam, uygunsuz girişte `****`. | IMMUTABLE STRICT INVOKER PARALLEL SAFE. RH-010 kanonik telefon maskesi. |
| fn_recommend_team_members(project_id, max_results) → user_id, score, açıklama | 1–50 limit. NULL limit ve aralık dışı değer 22023. Görünmeyen veya NULL proje boş. Kanonik puan azalan ve aday kimliği artan. | Katman 2, RH-019. STABLE INVOKER, uyumluluk hesabı ve rızalı profiller; eşitlik, limit, rıza, mevcut üye |

RH-008 dört MVP işlevini teslim etti. RH-019 Paket A, rıza yaşam döngüsünü ve iki yerel öneri işlevini `0023_recommendation_consent` ve `0024_recommendation_scoring` ile ekler. Kamu şemasındaki STABLE INVOKER girişleri, dar yetkili `rh_recommend` projeksiyonları aracılığıyla aynı aday kapsamını uygular. [Puan ve yetki sözleşmesi](TEAM_RECOMMENDATION.md) · [ADR-007](architecture/ADR-007.md)

## Türler ve hata eşlemesi

Prosedürlerde tüm kimlik, `project_id`, `application_id` ve `member_user_id` OUT parametreleri bigint. `title`, `summary`, görev/masraf durum girdileri ve çıktıları text. `starts_at` ve `target_end_at` timestamptz, `independent_team_limit` integer, `remaining_amount` numeric(14,2). Sayımlar bigint, yüzdeler numeric(5,2), maskeler text. Ekip uyumluluğu 0–100 arası dört bileşen ve toplam numeric(5,2) ile eşleşen becerileri içeren jsonb döndürür. Öneri limiti integer'dır. API 42501'i 403, kapsam içi P0002'yi 404, 22023'ü 422, 23505/P2001'i 409 olarak çevirir. 40001 ve 40P01 durumunda yalnız güvenli işlem bütün olarak ve sınırlı sayıda yeniden denenebilir.

Kalan tutar hesaplanırken yetkili finans okuyucusu ilgili bütçenin tüm onaylı giderlerini görmelidir. RLS yüzünden eksik gider toplamı onay kararı için kullanılamaz. Komut rolünün proje izin kontrolü ile tam bütçe toplamını okuma politikası ayrı test edilir.
