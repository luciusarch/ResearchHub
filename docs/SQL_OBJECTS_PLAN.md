# Önerilen PostgreSQL nesne sözleşmeleri

Tipler [veri sözlüğündeki](DATA_DICTIONARY.md) tiplere uyar. Aşağıdaki arayüzler öneridir. Aktör, doğrulanmış işlem bağlamından alınır. Uygulama işlem sahibi olup CALL içinde COMMIT/ROLLBACK yapılmaz. Hata halinde işlem bütünüyle geri alınır. 42501 yetkisiz, P0002 yetkili kapsamda bulunamadı, 22023 geçersiz girdi, 23505 mükerrer, P2001 iş kuralı çatışmasıdır. Kapsam dışı kimliklerde tutarlı erişim hatasıyla varlık bilgisi gizlenir. Başarılı komut izin listeli audit_logs olayı ekler. Kilit sıraları tüm yazma yollarında ortaktır. Yarış testleri ayrı bağlantılar ve bariyer kullanır.

RH-004 bütünlük tetikleyicileri veritabanında zaten çalışır. RH-006 çağrıları aynı kilit sırasına ve durum geçişlerine uyar, aktörü ve erişimini doğrular, güvenli denetim olayı yazar. İç tetikleyici fonksiyonları RH-008 iş fonksiyonu envanterinin dışında tutulur. Bağımsız proje masraf onayı için yetkili rol kararı açıktır. [Bütünlük ve SQLSTATE sözleşmesi](DATA_INTEGRITY.md)

## Prosedürler

| CALL ve OUT | Tablolar, önkoşul ve yetki | Kilit, hata ve denetim | Olumlu, olumsuz ve yarış testi |
|---|---|---|---|
| sp_create_project(title, summary, starts_at, target_end_at?, opportunity_id?, independent_team_limit?) → project_id | projects, project_members, opportunities, audit_logs. Yetkili aktif öğrenci/koordinatör, bağlıysa açık fırsat, bağımsızsa doğrulanmış pozitif yerel limit | Bağlı fırsatı önce kilitle, proje ve lideri atomik ekle. Geçersiz limit 22023, kapalı fırsat P2001, project_created | Liderli proje; bağlı projeye istemci limiti reddi; fırsat kapatma ile yaratmanın seri sonucu |
| sp_submit_application(project_id) → application_id | projects, project_members, opportunities, applications, audit_logs. Aktif lider, bağlı açık fırsat ve geçerli son tarih, geçerli kapasite | Fırsat → proje; süreyi kilitten sonra statement/clock temelli denetle; 23505 mükerrer, P2001 süre/durum, application_submitted | Başvuru; başkasının projesi ve süre sonu; iki eşzamanlı başvurudan tek satır |
| sp_add_project_member(project_id, candidate_id) → member_user_id | opportunities, projects, project_members, users, audit_logs. Aktif lider, aday uygun ve aktif, proje aktif | Varsa fırsat → proje → ilgili üyelik/hesap; limit yalnız otoritatif kaynaktan, aktif mükerrer 23505, dolu P2001, member_added | Yeni ve yeniden etkin üyelik; dolu/yetkisiz; son koltuk yarışında tek başarılı |
| sp_update_task_status(task_id, expected_status, new_status) → applied_status | tasks, projects, project_members, audit_logs. Aktif proje; lider veya kendi görevi üzerinde aktif atanan. İzinli todo/in_progress/review/done geçişleri, iptal/arşiv yalnız lider | Proje → görev, eski durumu doğrula ve done durumuna girerken completed_at alanını doldur, yeniden açarken temizle, arşive alırken koru. Eski durum P2001, bilinmeyen durum 22023, task_status_changed | Geçerli geçiş; kapalı görev/yetkisiz; aynı eski durumdan iki geçişte yalnız biri başarılı |
| sp_approve_expense(expense_id) → expense_status, remaining_amount | budgets, expenses, projects, opportunities, audit_logs. Fırsat koordinatörü veya bağımsız proje için yetkili yönetici; kendi isteğini onaylayamaz, pending ve bütçe yeterli | Bütçe → masraf; kilitten sonra güncel toplamı yeniden oku; yetersiz/ikinci karar P2001, expense_approved | Kalan tutar; ret/yetersiz; aynı masraf ve toplamı aşan iki masraf yarışları |

## Görünümler

Genel raporlar security_invoker adayıdır. İlgili güvenli sütunlara doğrudan SELECT ve satır politikası gerekir. Ayrı çocuk kümeleri önce kendi anahtarında gruplanır. Kayıt sayısı sıfıra çevrilir, veri yokken ortalama NULL kalır. Maskeli görünüm bu modele kontrollü bir istisnadır.

| Görünüm | Girdiler ve beklenen sütunlar | Kapsam, rol ve RLS | Toplulaştırma, performans, ekran ve doğrulama |
|---|---|---|---|
| v_project_progress | projects, tasks → project_id, eligible_count, done_count, progress_pct | Görünür projede tutarlı görev kapsamı, rh_app | Tek görev ön toplamı, boşta 0%; (project_id,status) adayı, Dashboard; iptal/boş ve çapraz proje testi |
| v_student_skills | users, roles, user_roles, user_skills, skills → user_id, skill_id, skill_label, proficiency | Aktif öğrenci, öz profil veya izinli adaylar; rh_app, yalnız güvenli sütunlar | Beceri başına satır, becerisiz öğrenci için NULL beceri; user_skills PK, ekip ekranı; özel sütun yok ve görünürlük testi |
| v_team_workload | projects, project_members, tasks → project_id, user_id, open_count, done_count | Görünür proje ve aktif üyelikler, rh_app | Atanan görevler (project_id,assignee_id) bazında; boş görevde 0, üyesiz projede üye satırı yok; Kanban ve çapraz çoğalma testi |
| v_active_opportunities | opportunities → opportunity_id, title, organizer, category, closes_at, max_team_size | Açık ve zaman penceresindeki görünür fırsat, rh_app | Toplam yok, (status,closes_at,id) adayı; fırsat listesi ve açılış/kapanış sınırı testi |
| v_mentor_workload | project_advisors, mentor_sessions → advisor_id, active_project_count, upcoming_session_count | Danışmanın kendi ilişkileri veya yetkili koordinatör, rh_app | Atama ve görüşmeyi bağımsız grupla; ataması olmayan danışman için satır yok, görüşme yoksa 0; mentor ekranı ve iki ilişkiyle çoğalma testi |
| v_project_budget_summary | budgets, expenses → project_id, currency, allocated_amount, approved_amount, pending_amount, remaining_amount, utilization_pct | Finans görme yetkisi olan proje, rh_app | Masraf yoksa 0 onay/istek ve bakiye tahsis, sıfır tahsiste oran 0; bütçesiz proje satırı yok; (budget_id,status) adayı; bütçe, parallel approve ve iptal testi |
| v_project_success_stats | projects, applications, application_evaluations → project_id, application_count, accepted_count, published_avg_score | Yetkili proje ve yayımlanmış skor politikası, rh_app | Önce başvuru başına yayın ortalaması, sonra proje; başvuru yoksa 0 ve skor NULL, değerlendirme yoksa NULL; Analytics ve iki değerlendiriciyle sayım testi |
| v_masked_student_profiles | users, roles, user_roles → user_id, display_name, masked_email, masked_phone | Aktif, yetkili aday/üye bağlamı; rh_app yalnız görünüm, rh_mask sahip ve RLS'ye tabi | Tek öğrenci satırı, güvenli ifade, başta maske; aday paneli ve görünmeyen satır, NULL, filtre ve doğrudan taban bypass testleri |

## Fonksiyonlar

| CREATE FUNCTION imzası | Kural, NULL ve sınırlar | Volatilite, bağlam, bağımlılık ve test |
|---|---|---|
| fn_calculate_project_progress(project_id) → numeric | Uygun görevler içinde done yüzdesi, boşta 0, NULL/görünmeyen proje NULL; iptal/arşiv hariç | STABLE INVOKER, v_project_progress; boş, tamamı done ve görünmeyen proje |
| fn_calculate_team_compatibility(project_id, candidate_id) → bileşenler ve total_score | Filtrelenemeyen adayda NULL, mevcut üyeler hariç; eksik sinyal 0; 0–100 ve açıklama | STABLE INVOKER; project_skills, project_members, user_skills, recommendation_profiles, opportunities; eksik, eşik, gizli ve rızası çekilmiş aday |
| fn_get_remaining_budget(project_id) → numeric | Tahsis eksi approved toplamı, 0 masraf geçerli, bütçe yok/gizli veya NULL girdi NULL | STABLE INVOKER, v_project_budget_summary; sıfır, iptal ve gizli bütçe |
| fn_calculate_project_eval_score(project_id) → numeric | Başvuru ortalamalarının ortalaması, yalnız yayımlanmış değer, veri yok veya görünmezse NULL | STABLE INVOKER, v_project_success_stats; karma veri, sınır 0/100, görünmeyen taslak |
| fn_mask_email(email) → text | NULL → NULL, bozuk biçim → sabit maske; geçerli biçim ilk karakter dışında tüm adresi maskeler | IMMUTABLE STRICT INVOKER, saf metin işlemi; tek harf, Unicode, bozuk giriş, NULL |
| fn_recommend_team_members(project_id, max_results) → user_id, score, açıklama | 1–50 limit; NULL kimlik/erişimsiz proje boş, geçersiz limit 22023. Filtreleme ve sıralama yapar, puan formülünü çoğaltmaz | STABLE INVOKER, uyumluluk hesabı ve rızalı profiller; eşitlik, limit, rıza, mevcut üye. Katman 2 |

MVP'nin beş fonksiyon hedefi için ekip uyumluluğu sözleşmesi tasarlanmıştır. Rıza ve profil tablosu Katman 2'de kalırsa MVP'de dört fonksiyonla akademik asgari iki fonksiyon karşılanır. Sıralama sarmalayıcısı ve profil tablosu aynı aşamada teslim edilir. Liste toplulaştırmaları görünüm üzerinden set tabanlıdır. ID başına çağrı büyük listelerde kullanılmaz.

## Türler ve hata eşlemesi

Prosedürlerde tüm kimlik, `project_id`, `application_id` ve `member_user_id` OUT parametreleri bigint. `title`, `summary`, görev/masraf durum girdileri ve çıktıları text. `starts_at` ve `target_end_at` timestamptz, `independent_team_limit` integer, `remaining_amount` numeric(14,2). Sayımlar bigint, yüzdeler numeric(5,2), maskeler text. Ekip uyumluluğu 0–100 arası dört bileşen ve toplam numeric(5,2) ile eşleşen becerileri içeren jsonb döndürür. Öneri limiti integer'dır. API 42501'i 403, kapsam içi P0002'yi 404, 22023'ü 422, 23505/P2001'i 409 olarak çevirir. 40001 ve 40P01 durumunda yalnız güvenli işlem bütün olarak ve sınırlı sayıda yeniden denenebilir.

Kalan tutar hesaplanırken yetkili finans okuyucusu ilgili bütçenin tüm onaylı giderlerini görmelidir. RLS yüzünden eksik gider toplamı onay kararı için kullanılamaz. Komut rolünün proje izin kontrolü ile tam bütçe toplamını okuma politikası ayrı test edilir.
