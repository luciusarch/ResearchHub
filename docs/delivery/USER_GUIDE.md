# ResearchHub — Rol Bazlı Kullanıcı Kılavuzu

> **Güvenlik İlkesi:** Frontend yan menüsünde bir bağlantının gizlenmesi yalnızca kullanıcı deneyimi (UX) kolaylığıdır; gerçek erişim kontrolü FastAPI yetki katmanı ve PostgreSQL `20` `FORCE RLS` tablosundaki `98` politika ile zorunlu kılınır. Doğrudan URL veya API çağrısıyla yetkisiz kaynağa erişim denemesi `401`, `403` veya `404` ile reddedilir.

## 1. Öğrenci / Proje Lideri (`student`)
- **Erişilebilen Ekranlar:** Ana Panel, Fırsat Merkezi, Başvuru Merkezi, Projelerim / Kanban, Araştırma Kütüphanesi, Mentor Merkezi (tamamlanmış geri bildirimler), Bütçe Yönetimi (lider ise), Akıllı Ekip Oluşturucu, Analitik, Ayarlar.
- **Yapılabilen İşlemler:** Yeni proje oluşturma (`POST /api/v1/projects`), lideri olduğu projeye üye ekleme, görev durumu güncelleme, kaynak ekleme/düzenleme, rıza verme/geri çekme, başvuru gönderme.
- **Yapılamayan İşlemler:** Başkasının özel projesini görüntüleme (`404`), olağan üye olarak proje bütçesini görme (`404`), kendi giderini onaylama (`403`/`409`), Gözlemevi ve Yönetim Merkezi (`403`).

## 2. Danışman (`advisor`)
- **Erişilebilen Ekranlar:** Ana Panel, Projelerim (atandığı projeler), Mentor Merkezi, Araştırma Kütüphanesi, Bütçe Yönetimi (atandığı projeler), Analitik, Ayarlar.
- **Yapılabilen İşlemler:** Atandığı projelerde mentorluk görüşmesi planlama, yeniden planlama, tamamlama (geri bildirimle) ve iptal etme; kendi iş yükünü (`v_mentor_workload`) izleme.
- **Yapılamayan İşlemler:** Atanmadığı projeleri okuma (`404`), Gözlemevi ve Yönetim Merkezi (`403`), yönetici rol ataması (`403`).

## 3. Koordinatör (`coordinator`)
- **Erişilebilen Ekranlar:** Ana Panel, Fırsat Merkezi, Başvuru Merkezi, Bütçe Yönetimi (koordine ettiği fırsata bağlı projeler), Analitik, Ayarlar.
- **Yapılabilen İşlemler:** Koordine ettiği fırsatlardaki proje bütçelerini izleme ve bekleyen giderleri satır kilidiyle onaylama (`POST /api/v1/expenses/{id}/approve`).
- **Yapılamayan İşlemler:** Başka koordinatörün fırsatına bağlı gideri onaylama (`403`/`404`), Gözlemevi ve Yönetim Merkezi (`403`).

## 4. Değerlendirici (`evaluator`)
- **Erişilebilen Ekranlar:** Ana Panel, Başvuru Merkezi (kapsamı içindeki başvurular), Analitik, Ayarlar.
- **Yapılabilen İşlemler:** Yetkili başvuru detaylarını ve değerlendirme kayıtlarını görüntüleme.
- **Yapılamayan İşlemler:** Kapsam dışı projelere yazma (`403`/`404`), Gözlemevi ve Yönetim Merkezi (`403`).

## 5. Denetçi (`auditor`)
- **Erişilebilen Ekranlar:** Ana Panel, Veritabanı Gözlemevi (salt okunur), Yönetim Merkezi (salt okunur hesap ve denetim kayıtları), Ayarlar.
- **Yapılabilen İşlemler:** Canlı PostgreSQL katalog envanterini, RH-011 performans arşivini, hesap listesini ve `v_audit_events` kayıtlarını inceleme.
- **Yapılamayan İşlemler:** Rol atama/kaldırma (`POST /api/v1/admin/users/{id}/roles` → `403`), hesap durumu değiştirme (`PATCH /api/v1/admin/users/{id}/status` → `403`).

## 6. Yönetici (`admin`)
- **Erişilebilen Ekranlar:** Tüm sistem ekranları dahil Veritabanı Gözlemevi ve Yönetim Merkezi.
- **Yapılabilen İşlemler:** Hesap arama, rol atama/kaldırma (`sp_admin_set_role`), hesap etkinleştirme/devre dışı bırakma (`sp_admin_set_account_status`), denetim kayıtlarını ve canlı kataloğu izleme.
- **Yapılamayan İşlemler:** `audit_logs` kayıtlarını değiştirme veya silme (`SQLSTATE 42501`), ham parola hash'ini okuma (`SQLSTATE 42501`).

## 7. Yaygın Hata Mesajları
- **`401 Unauthorized`:** Oturum yok, token süresi dolmuş veya hesap devre dışı.
- **`403 Forbidden`:** Kimliğiniz doğrulandı ancak rolünüz bu işleme yetkili değil.
- **`404 Not Found`:** Kayıt yok veya `FORCE RLS` kapsamınız dışında (varlık sızıntısını önlemek için aynı kod döner).
- **`409 Conflict`:** İş kuralı/eşzamanlılık çakışması (yetersiz bütçe, mükerrer DOI, mükerrer başvuru, eski sürüm).
- **`422 Unprocessable Entity`:** Geçersiz girdi, sınır dışı `limit` veya yasaklı alan (`extra='forbid'`).
