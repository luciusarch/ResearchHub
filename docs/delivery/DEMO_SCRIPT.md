# ResearchHub — Canlı Jüri Demo Senaryosu (5–7 Dakika)

Bu senaryo, izole demo ortamında (`INSTALLATION_GUIDE.md`) gerçek PostgreSQL 18.6, FastAPI ve React arayüzü üzerinden yürütülebilecek 12 çekirdek adımı ve yedek planlarını tanımlar. Tüm UI etiketleri gerçek uygulama ekranlarından (`SCREENSHOT_CATALOG.md`) alınmıştır.

## Çekirdek Demo Akışı (12 Adım)

| # | Rol | UI İşlemi ve Sentetik Girdi | Beklenen UI Sonucu | API / SQL Nesnesi | Veritabanı Sonucu / AC | Yedek Plan |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `student` | `/login` → `E-posta adresi` + `Parola` → `Oturum aç` | Ana Panel açılır, bellek içi oturum kurulur | `POST /api/v1/auth/login` (`rh_credential_reader`) | Argon2id doğrulama, `200` (`AC-09`, `AC-10`) | `curl /health/ready` ile API durumunu göster |
| 2 | `student` | Yan menü `Fırsat Merkezi` → `Ara` | Yayındaki kurgu fırsat kartları listelenir | `GET /api/v1/opportunities` (`v_active_opportunities`) | Yetkili fırsat satırları (`AC-07`) | Sayfayı `Yenile` ile tazele |
| 3 | `student` | `Projelerim` → `+ Yeni proje` → sentetik başlık gir → kaydet | Yeni proje kartı oluşur | `POST /api/v1/projects` (`CALL sp_create_project`) | `projects` + `project_members(leader)` + `audit_logs` atomik commit (`AC-03`, `AC-06`) | Mevcut kurgu projeyi aç |
| 4 | `student` | Projeyi yeniden aç / `Projeyi yenile` | Kayıt PostgreSQL'den geri okunur | `GET /api/v1/projects/{id}` | Kalıcılık doğrulandı (`AC-10`) | `psql` ile satırı göster |
| 5 | `student` | Proje içinde `Ekip` ve `Kanban` sekmeleri | Ekip listesi ve 4 sütunlu Kanban (`Yapılacak`, `Devam ediyor`, `İncelemede`, `Tamamlandı`) | `GET /api/v1/projects/{id}/members`, `/tasks` | `project_members` + `tasks` RLS kapsamı (`AC-01`, `AC-09`) | Filtreyi `Tümü` yap |
| 6 | `student` | Kanban'da bir görevi `Tamamlandı` durumuna geçir | `Proje ilerlemesi` yüzdesi anında güncellenir | `PATCH /api/v1/tasks/{id}/status` (`CALL sp_update_task_status`) | `v_project_progress` + `fn_calculate_project_progress` + `1` audit (`AC-06`, `AC-07`, `AC-08`) | `Görevleri yenile` tıkla |
| 7 | `student` | `Başvuru Merkezi` → yetkili başvuru detayını aç | `Gönderildi` durumu, proje ve fırsat eşleşmesi | `GET /api/v1/applications/{id}` (`sp_submit_application`) | Bileşik FK bütünlüğü (`AC-02`, `AC-04`) | Fırsat detayından başvuruyu göster |
| 8 | `coordinator` | `Bütçe Yönetimi` → `Gider durumu: Bekliyor` → `... giderini onaya hazırla` → `Gideri onayla` | `Gider onayı kaydedildi.`, `Kalan bütçe` düşer | `POST /api/v1/expenses/{id}/approve` (`CALL sp_approve_expense`) | `FOR UPDATE` kilit + `v_project_budget_summary` + `1` `expense_approved` audit (`AC-03`, `AC-06`) | `rh025-finance-consistency-desktop.png` göster |
| 9 | `student` | `Akıllı Ekip Oluşturucu` → proje seç | Aday puanı (`Uyumluluk puanı 78.25`) ve 4 ağırlık kırılımı | `GET /api/v1/projects/{id}/recommendations` (`fn_recommend_team_members`) | Yalnız rızalı adaylar, otomatik üyelik yok (`AC-08`, `AC-09`) | `rh019-ranking-desktop.png` göster |
| 10 | `student` / `coordinator` | `Analitik` → `Özeti yenile` | Ağırlıklı görev ilerlemesi, para birimi ayrımı | `GET /api/v1/analytics/summary` (`v_project_progress`, `v_project_budget_summary`) | SQL ↔ API ↔ UI eşitliği (`AC-07`, `AC-10`) | `Ana Panel` özetini göster |
| 11 | `student` | Doğrudan `/observatory` veya `/admin` rotasına git | Erişim reddedildi; API `403 Forbidden` | `GET /api/v1/observatory/catalog` / `/admin/users` | RBAC + FORCE RLS reddi, `audit_delta=0` (`AC-09`) | Tarayıcı DevTools Network `403` göster |
| 12 | `admin` | `Veritabanı Gözlemevi` → `Genel bakış`, `SQL nesneleri`, `Performans laboratuvarı` | Canlı PG 18.6: `20` tablo, `30` FK, `33` indeks, `14` prosedür, `9` görünüm, `9` fonksiyon, `20` FORCE RLS | `GET /api/v1/observatory/catalog`, `/benchmarks` | Canlı katalog + RH-011 SHA-256 arşiv kanıtı (`AC-01`–`AC-09`) | `rh022-overview.png` göster |

## Demo Sonrası Güvenli Sıfırlama

Demo sırasında oluşturulan sentetik verileri temizlemek için yalnız izole demo Compose projesini sıfırlayın:

```powershell
docker compose -p rh_clean_demo -f compose.yaml -f compose.runtime.yaml down --volumes --remove-orphans
```
