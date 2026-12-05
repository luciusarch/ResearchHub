# RH-024 · Çekirdek Uçtan Uca Kabul Sözleşmesi

Bu belge, RH-024 kapsamındaki modüller arası bütünleşik uçtan uca (E2E) kabul testlerinin önceki tek-modül testlerinden ayrımını ve izlenebilirliğini tanımlar.

## Test Sınıfları

| Sınıf | Konum | Amaç |
| --- | --- | --- |
| Birim testi | `backend/tests/` | Saf iş kuralları, doğrulayıcılar ve yardımcı işlevler |
| Bileşen testi | `frontend/src/**/*.test.tsx` (`173` Vitest) | İstemci durumları, biçimlendirme ve erişilebilir bileşen davranışı |
| API sözleşme testi | `frontend/scripts/*.test.mjs` (`38` Node) | OpenAPI üretimi, LF/CRLF uyumu ve kanıt doğrulayıcıları |
| PostgreSQL entegrasyon testi | `backend/tests/core_api/`, `integrity/`, `authentication/` (`386` pytest) | Kısıtlı LOGIN, FORCE RLS, yordamlar, kilit yarışları ve migration |
| Tek modül tarayıcı kabulü | `frontend/e2e/foundation..administration.spec.ts` (`42` Chromium) | Her ürün modülünün kendi izolasyonunda gerçek PostgreSQL kabulü |
| Modüller arası bütünleşik E2E | `frontend/e2e/core-e2e.spec.ts` (`5` Chromium) | Modüller arası veri akışı, oturum yalıtımı, eşzamanlılık ve toparlanma |

## Senaryo İzlenebilirlik Matrisi

| Senaryo | Grup | Gereksinim / AC | SQL Nesnesi | HTTP İşlemi | UI Akışı | Audit / Kanıt |
| --- | --- | --- | --- | --- | --- | --- |
| Fırsat keşfi, bağımsız proje oluşturma, yeniden giriş kalıcılığı ve kapsam reddi | `@e2e-lifecycle` | E2, AC-06, AC-09, AC-10 | `sp_create_project`, `projects`, `audit_logs` | `GET /opportunities`, `POST /projects`, `GET /projects/{id}`, `POST /projects/{id}/applications` | `/dashboard` → `/opportunities` → `/projects` → reload → `/login` → `/projects` | `audit=1`, `out_of_scope=404`, `RH024_LIFECYCLE` |
| Görev, ana panel, bütçe ve analitik tutarlılığı | `@e2e-lifecycle` | E3, E5, AC-07, AC-08, AC-10 | `fn_calculate_project_progress`, `fn_get_remaining_budget`, `audit_logs` | `GET /dashboard/summary`, `GET /analytics/summary`, `PATCH /tasks/{id}/status`, `POST /expenses/{id}/approve` | `/dashboard` → `/analytics` | `currencies=2`, `deny_task=403`, `deny_expense=403`, `audit_delta=0`, `RH024_CONSISTENCY` |
| Ekip önerisi, araştırma kütüphanesi ve danışman sınırları | `@e2e-lifecycle` | E4, AC-08, AC-09, AC-10 | `fn_recommend_team_members`, `sp_create_research_resource`, `fn_completed_mentor_feedback` | `GET /projects/{id}/recommendations`, `POST /projects/{id}/resources`, `GET /projects/{id}/mentor-feedback` | `/library` | `auto_member=false`, `dup_doi=409`, `out_scope=404`, `RH024_RESEARCH` |
| Gözlemevi kataloğu, arşiv bütünlüğü ve çoklu oturum yalıtımı | `@e2e-governance` | E5, E6, AC-09, AC-10 | Canlı katalog (`20` tablo, `14` prosedür, `20` FORCE RLS, `98` politika) | `GET /observatory/catalog`, `GET /observatory/benchmarks`, `GET /admin/summary` | İki ayrı `BrowserContext`: admin (`/observatory`, klavye çıkışı) ve öğrenci (`/dashboard` → `/admin` reddi) | `student_obs=403`, `student_admin=403`, `logout=login`, `RH024_GOVERNANCE` |
| Hata ayrımı, eşzamanlı DOI yarışı, 503 toparlanma, responsive ve axe | `@e2e-governance` | E6, §14, AC-04, AC-10 | `sp_create_research_resource`, kısmi tekil DOI indeksi | `GET /auth/me` (`401`), `GET /admin/summary` (`403`), `GET /projects/{id}` (`404`), paralel `POST /resources` (`201,409`), `503→200` | `/dashboard` ↔ `/projects`, 6 genişlik (`360`–`1440`), axe (`360`, `1440`) | `race=201,409`, `race_rows=1`, `12` responsive, `4` axe (`violations=0`), `2` PNG, `RH024_RECOVERY` |

## Uygulanan kapsam ve kapanış sınırları

Bu matris izlenebilirlik hedefidir; gerçek assertion kapsamı ve açık maddeler [RH-024 kanıtında](evidence/RH-024.md) kayıtlıdır. Tam regresyon (`RH024_ACCEPTANCE=1`) 16 grupta 47 Chromium testi, 38 Node testi ve 10 kanıt doğrulayıcısı içerir. Odaklı koşuda önceki rıza mutasyonları yoksa öneri eşitliği iki boş listeyle geçebilir; kabul için tam regresyon kullanılır. CI’da 385 backend testi çalışır; 386 kimliklik tarihsel backend envanterinin tam demo seed testi ayrıca koşulmalıdır.

- Başvuru: gerçek açık fırsat başvurusu, tek satır ve tek audit, mükerrer 409 ve yeniden girişte Başvuru Merkezi görünümü sınandı. Kapalı fırsata bağlı **proje oluşturma** 403 alır; mevcut bağlı projenin kapalı fırsata başvuru göndermesi ayrı RH-024 assertion’ı değildir.
- Tutarlılık: görev SQL/Project/Analytics HTTP ve ilk mutasyon sonrası Analytics UI, Dashboard açık görev sayacı ve yeniden açılışta SQL/Project HTTP doğrulanır. Gider onayı API üzerinden, kesin kuruş aritmetiği ve SQL/Project/Analytics HTTP ile doğrulanır; bütçe/finans UI ve Dashboard finans değerleri yeni mutasyon için doğrudan assert edilmez.
- Araştırma: doğru kısıtlı aktör bağlamında öneri SQL–HTTP skor eşitliği, üyelik sayısının değişmemesi, kaynak 201/DOI 409/sürümlü edit 200/bayat edit 409 ve HTTP geri okuma, danışman görüşmesi 201 ve SQL–HTTP iş yükü artışı sınanır. Ekip önerisi ve danışman iş yükü UI eşitliği, ayrı yeni üyelik ve rıza akışı, güncellenen kaynak SQL/UI/audit eşitliği bütünleşik senaryoda tamamlanmamıştır.
- Yönetim: iki BrowserContext, mevcut token üzerinde rol atama/iptal, korumalı Gözlemevi UI verisi ve aynı context’te kullanıcı değişimi doğrulanır; önceki özel proje kaydının yalıtımı ayrıca assert edilmez.
- Toparlanma: DOI yarışında 201/409 ve tek SQL satırı, commit sonrası kayıp yanıt ve gerçek HTTP geri okuma, ayrıca Dashboard 503→200 UI retry sınanır. Kayıp yanıt kaynak yazımı doğrudan uygulama formu yerine tarayıcı fetch ile yapılır; Kütüphane UI uzlaştırması ve yarış/kayıp yanıt kesin audit sayıları ayrı açık maddelerdir.
- Erişilebilirlik: 12 yerleşim kontrolü, dört axe taraması, sıfır otomatik ihlal ve iki renk kontrastı inceleme işareti. Kapsamlı erişilebilirlik/gizlilik sertifikasyonu iddiası yoktur.

Önceki RH-014–RH-023 modül testleri korunur; bunlar yeni bütünleşik kapsamın eksik assertion’larını tamamlanmış olarak göstermez. Açık maddeler RH-025/RH-026 kapsamında izlenir. [Windows ve bulut karşılaştırması](evidence/RH-024/windows/comparison.md)
