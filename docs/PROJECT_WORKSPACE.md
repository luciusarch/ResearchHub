# Araştırma projesi çalışma alanı

`/projects` yetkili proje koleksiyonunu başlık ve durumla arar. Kartlar `list_projects` sırasını korur ve sunucunun `next_offset` değerine göre sayfalanır. `/projects/:projectId` pozitif, kanonik PostgreSQL bigint metni kabul eder. Örneğin `9007199254740993` tam olarak korunur. Yetkili Dashboard ve Başvuru Merkezi bağlantıları aynı çalışma alanını açar. Ayrıntıya doğrudan giden kullanıcı girişten sonra güvenli dönüş yoluna ulaşır. [Ürün API sözleşmesi](CORE_API.md)

| Bölüm | Yetkili kaynak ve sınır |
|---|---|
| Genel Bakış | `get_project` başlık, özet, durum, tarihler ve fırsat bağını verir. Fırsat adı okunamazsa bilinen proje ilişkisinin kimliği gösterilir. Üyelik metni ilk yetkili etkin üye sayfasından gelir. |
| İlerleme | `get_project_progress` ve `v_project_progress` uygun ve tamamlanan görev sayılarını ve kesin ondalık yüzdeyi verir. İptal ve arşiv durumları uygun görev paydasının dışındadır. Okunamayan rapor kullanılabilirlik mesajı gösterir. |
| Ekip | `list_project_members` etkin üye, rol, katılım tarihi ve varsa yetkili görünen adı sunar. Sayfada en çok 25 kişi var. Kimlik yedeği doğrudan satırdan gelir. |
| Kanban | `list_project_tasks` ve `get_task` yetkili görevleri verir. Kartlar `todo`, `in_progress`, `review` ve `done` sütunlarında, `cancelled` ve `archived` ise ayrı geçmiş görünümünde yer alır. |
| Kilometre Taşları | `list_project_milestones` başlık, tarih ve açık/tamamlanmış/iptal durumu. |
| Beceriler | `list_project_skills` sözlük etiketi, gerekli seviye ve gerekli kişi sayısı. |
| İş Yükü | `list_project_workload` yetkili kullanıcı satırları, açık ve tamamlanan görev sayıları. Görünen ad varsa ekip sayfasından eşlenir. |

Proje okuması yetkisiz olduğunda çalışma alanı ve yazım kontrolleri kapanır. Alt bölümler kendi yüklenme, boş, hata veya yetki sınırını gösterir. İlerleme lider ve olağan üye için aynı kanonik raporu gösterebilirken Kanban kartları aktörün yetkili satırlarını gösterir. Gizli görevler, kişi bilgisi veya finans satırları istemcide türetilmez. [Rapor ve satır kapsamı](AUTHORIZATION.md)

## Yerel PostgreSQL yazımları

| Eylem | Sözleşme | Onay ve geri okuma |
|---|---|---|
| Proje oluşturma | Öğrenci veya koordinatör `create_project → sp_create_project`. Bağımsız pozitif tamsayı kapasitesi veya yetkili fırsat kimliği gönderilir. Tarayıcı yerel saatini saniyeli RFC 3339 UTC zamanına çevirir. | Proje `planning` durumunda açılır. HTTP 201 sonrasında gerçek ayrıntı ve etkin liderlik okunur. Okuma aksarsa bilinen kayıt kimliği korunur. Sonuç belirsizse yetkili liste yenilenebilir ve yeni gönderim ayrı onay ister. Başlık eşleşmesi tek başına kesin kanıt sağlamaz. |
| Üye ekleme | `add_project_member → sp_add_project_member` etkin proje ve doğrulanmış etkin liderlik ister. Adayın tam kimliği kullanıcının girdisidir. Yalnızca yetkili fırsat satırı kapasite sağlarsa kapasite gösterilir. | Mevcut sayfada doğrulanan mükerrerler önlenir. Sunucu adayın etkinliğini, rolünü, üyeliği ve kapasiteyi işlem içinde denetler. 200 yanıtından sonra en çok üç yetkili sayfa okunur. Gerçek `joined_at` korunur. 409 için güvenli genel açıklama kullanılır. Belirsiz sonuçta etkin satır manuel kontrolle aranabilir. |
| Görev durumu | `update_task_status → sp_update_task_status`. Onay, yetkili ayrıntıdaki gerçek `expected_status` ve yasal `new_status` değerini gönderir. | Bir eşzamanlı kullanıcı işlemi gerçekleşir. 409 ve belirsiz yanıt yeni PATCH çıkarmadan görevi yeniden okur. Eşleşen durum gözlemdir. İşlemin kime ait olduğu için audit bilgisi gerekir. Tamamlanma ve güncelleme zamanını PostgreSQL üretir. |

Fırsat seçimi öğrenci için yayımlanan, koordinatör için yetkili sahiplik kapsamındadır. Her iki role sahip hesap kapsam değiştirebilir. Kapanmış ya da henüz yayımlanmamış fırsata doğrudan öğrenci isteği mevcut keşfedilebilirlik sınırında genel 403 dönebilir. Kilit beklerken kapanan, önceden keşfedilebilir fırsat için sunucunun mevcut çakışma kuralı geçerlidir. [Yerel yordamlar](STORED_PROCEDURES.md)

Ekipte global aday keşfi, e-posta/telefon araması ve ham kişi bilgisi gösterimi yoktur. Yetkili bir aday adı elde edilirse yalnızca izin verilen projeksiyondan gösterilir. Bu akışın onayı girilen aday kimliğini ve proje adını taşır. Üyelik, görev, ilerleme, Dashboard ve iş yükü ilgili değişikliklerde mevcut aktörün önbelleğinde güncellenir. Özel önbellek, kullanıcı çıkışı veya hesap değişiminde oturum nesli değiştiğinde temizlenir. Geç yanıt eski nesle ayrıntı ya da navigasyon yazamaz. [Oturum ve anahtarlar](FRONTEND_FOUNDATION.md)

## Kanban kapsamı

Her sütun kendi sunucu imlecini kullanır. Varsayılan sayfa 12 karttır ve sütun başına en çok beş sayfa açılır. Bir kimlik aynı imleç zincirinde bir kez gösterilir. Öncelik, atanan üye, kilometre taşı ve teslim zamanı aralığı `[başlangıç, üst sınır)` sunucuda uygulanır. Üye ve kilometre taşı seçenekleri yalnız ilk yetkili sayfadandır. Filtre veya yazım sonrası imleç yeniden başlar. READ COMMITTED altında sayfalar ayrı okumalardır. Eşzamanlı güncellenen görevler sayfalar arasında yer değiştirebilir ve bütün liste için tek anlık görüntü garantisi yoktur.

| Mevcut durum | Etkin lider hedefleri |
|---|---|
| Yapılacak / Devam ediyor / İncelemede | Diğer iki devam durumu, Tamamlandı, İptal edildi, Arşivlendi |
| Tamamlandı | Yapılacak, Devam ediyor, İncelemede, Arşivlendi |
| İptal edildi | Arşivlendi |
| Arşivlendi | Son durum |

Etkin olağan üye, kendine atanmış görevde İptal edildi ve Arşivlendi dışındaki yasal hedefleri kullanabilir. Danışman/koordinatör/yönetici görünürlüğü kendi başına yazma yetkisi vermez. Durumun yeniden açılması `completed_at` alanını temizler. Tamamlanmış görev arşivlendiğinde tarih korunur ve görev ilerleme paydasından çıkar. PostgreSQL yetki ve geçiş için bağlayıcıdır. [Durum ve zaman kuralları](DATA_INTEGRITY.md)

Formlar yerel girişleri, klavyeyle onayı ve görünür durum mesajlarını kullanır. Kanban dar ekranda tek, orta ekranda iki, uygun genişlikte dört sütundur. Görev taşındığında ayrıntı kapatma odağı mevcut kaynak karta ya da Kanban başlığına döner. Aktivasyon, görev oluşturma/atama, üye çıkarma ve dosya işlemleri ilgili ürün kapsamlarına aittir. Yetkili finans bağlantısı ilgili proje bütçesini ayrı Bütçe Yönetimi ekranında açar. [Bütçe yönetimi](BUDGET_MANAGEMENT.md) [Kabul kanıtı](evidence/RH-017.md) · [Windows](evidence/RH-017-windows.md)

## Windows kabulü

Bağımsız Windows koşusunda 14 Chromium ve 13 Node testi geçti. Üç yerel yazım ve kanonik ilerleme sonuçları bulutla eşleşti. [Windows karşılaştırması](evidence/RH-017/windows/README.md)
