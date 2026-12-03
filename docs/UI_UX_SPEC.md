# UI ve UX tasarımı

Sol kalıcı menü, üst bölümde konum, dil ve kullanıcı menüsü; dar ekranda klavye erişimli açılır menü. #102745 başlık ve menü, #2563EB birincil eylem, #0D9488 vurgu, #F4F7FB zemin ve #FFFFFF kart. Teal küçük yazılarda kontrast testi gerekir. Tutarlı yuvarlatma, 4/8 tabanlı aralık, okunaklı sans, görünür odak ve WCAG AA hedefi. Her veri alanı yükleme, boş veri ve tekrar denenebilir hata mesajı içerir. Rol menüsü görünümü yönetir, erişimi API ve DB uygular.

| Sayfa | Ana kullanım | Katman |
|---|---|---|
| Giriş | Form, güvenli hata, odak ve klavye | 1 |
| Dashboard | Canlı ilerleme, bütçe, görev, süre, etkinlik ve fırsat kartları | 1 |
| Fırsatlar | Filtre, sıralama, koşul, son tarih | 1 |
| Projeler | Rol kapsamlı proje listesi ve oluşturma | 1 |
| Proje ayrıntısı | Üye, görev, kilometre taşı, aktivite | 1 |
| Kanban | Durum düğmeleri ve atama; klavye eşdeğerli sürükleme daha sonra | 1/2 |
| Akıllı ekip | Açık beceriler, rızalı adaylar, puan bileşenleri | 2 |
| Araştırma kütüphanesi | DOI, bağlantı, not ve arama | 2 |
| Mentor merkezi | Danışman, takvim, geri bildirim ve iş yükü | 2 |
| Bütçe | Tahsis, masraf, kalan ve karar durumu | 1 |
| Başvurular | Form, zaman penceresi ve yayımlanmış sonuç | 1 |
| Analiz | Trend, kırılım ve tablo karşılığı olan Recharts grafikler | 2 |
| Gözlemevi | İzinli envanter, deney ve kabul kanıtları | 1 |
| Yönetim | Hesap, rol ve temizlenmiş denetim | 1 |
| Kullanıcı ayarları | Profil ve dil tercihi | 1 |

Öncelik Türkçe arayüz, çeviri anahtarları ve Intl tabanlı tarih/para biçimleme. İngilizce taslak etiketleri erken, tam çeviri Katman 3. Açık tema önce, koyu tema Katman 3. Ekran okuyucu, klavye, mobil taşma, grafik tablo karşılığı ve boş veri kabul ölçütleridir.

RH-014 kabuğu 900 px altında odak yönetimli doğal mobil modal, geniş ekranda 248 px veya 72 px dar menü kullanır. Varsayılan görünüm Türkçe, hesap menüsü gerçek kimlik ve güncel rollere bağlıdır. Girişte genel hata, bekleme, süre sonu ve hız sınırı durumları görünür. Planlanan modüller boş ürün kabuğu olarak işaretlenir. [Bileşenler ve rota sözleşmesi](FRONTEND_FOUNDATION.md)

RH-015, ana panelde kompakt başlık, dört yetkili KPI, kesin tablo karşılıklı durum ve bütçe grafikleri, ilerleme ile görev ve fırsat önizlemeleri kullanır. Dar genişliklerde iki KPI sütunu ve tek panel sütunu bulunur. Yerel para birimi seçimi klavye erişimlidir. [Panel kapsamı](DASHBOARD.md)

RH-016’da yayımlanan ve koordinatörün sahip olduğu kapsamlar, kesin filtreler, dar ekranda kartlar, açık gönderim onayı ve belirsiz sonuçta kayıt kontrolü yer alır. [Ekran ve akışlar](OPPORTUNITIES_APPLICATIONS.md)

RH-017 proje kartları, yerel yazım onayları ve altı çalışma alanı bölümü aynı Türkçe gezinme sözlüğünü kullanır. Görev değişimi klavye ile yapılabilir. Dar ekranda görev sütunları üst üste gelir. Yetkili ilerleme raporu ile görünen kart adedi ayrı gösterilir. [Akışlar](PROJECT_WORKSPACE.md)

Bütçe Yönetimi ayrı tahsis, onaylı, kalan ve bekleyen kartları, erişilebilir kullanım oranı, gider durum filtresi ve klavyeli onay sunar. Mobilde tutarlar ve liste kartlara yerleşir. [Bütçe ekranı ve durumları](BUDGET_MANAGEMENT.md)
