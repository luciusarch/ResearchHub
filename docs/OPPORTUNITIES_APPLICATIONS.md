# Fırsat ve Başvuru Merkezleri

RH-016, doğrulanmış oturumda `/opportunities`, `/opportunities/:opportunityId`, `/applications` ve `/applications/:applicationId` rotalarını açar. Liste ve ayrıntılar ayrı tembel yüklenen rota bileşenleridir. Uygulama içi oturum dönüşleri yalnız kanonik pozitif PostgreSQL bigint yazımına sahip ayrıntı yollarını kabul eder. Ürün kimlikleri dizge olarak taşınır. [API sözleşmesi](CORE_API.md) · [Oturum ve yalın ön yüz](FRONTEND_FOUNDATION.md)

## Fırsat kapsamı ve sayfalama

Yayımlanan kapsam `v_active_opportunities` üzerinden anlık görünürlüğü kullanır. Yayımlanan kartın **Yayında** etiketi görünüm kapsamını belirtir. Açılış, uygunluk metni ve saklanan durum sözleşmesi NULL alanlar döndürür. Ayrıntı yalnız sunulan bilgiyi gösterir. Koordinatörün ayrı sahip kapsamı RLS üzerinden kendi yetkili satırlarını okuyabilir. Saklanan durum, açılış ve varsa uygunluk metni bu kapsamda gösterilir.

Başlık veya düzenleyen araması `q`, kategori ayrı kesin eşleşmedir. Arayüz 12 satır ister ve sonraki sayfada yanıtın `next_offset` değerini kullanır. Önceki sayfa bilinen ofset geçmişinden açılır. Filtre ve kapsam değişimi ofseti sıfırlar. `has_more=true` ve boş sonraki ofset, ofset sınırı olarak açıklanır. Ekranda sayfa adedi görünür. READ COMMITTED kapsamında sayfalar arasındaki sunucu veri değişiklikleri sonuçları etkileyebilir. [Görünüm sözleşmesi](DATABASE_VIEWS.md) · [Yetki tablosu](AUTHORIZATION.md)

## Başvuru

Bağlı fırsatı eşleşen ve `planning` veya `active` durumundaki projeler, yetkili proje sayfasından aday olur. Seçilen proje için ayrıntı, 25 satıra kadar etkin üye ve proje kimliğine filtrelenmiş başvuru okunur. Etkin liderlik yalnız mevcut hesabın kanonik kimliğini taşıyan lider satırıyla doğrulanır. Üye sayfası liderliği göstermiyorsa ekran belirsizliği bildirir. Yeterli hazırlık ve açık onay olmadan yazım başlamaz.

Onayda proje, üyelik ve mevcut başvuru tekrar okunur. İstemci aynı anda tek gönderime izin verir ve POST otomatik olarak tekrar edilmez. Gövde boş nesne ve yol seçilmiş proje kimliğidir. `sp_submit_application` işlemi aktif lideri, bağlanan fırsatı, kapasiteyi, durumları, tekilliği ve kilitler alındıktan sonraki `opens_at <= now < closes_at` aralığını denetler. Başvuru ve audit aynı işlemde yazılır.

201 sonrası dönen kanonik kimlikle ayrıntı okunur. HTTP 201 ile kaydedilen başvurunun ayrıntısı alınamazsa başarı korunur ve güvenli GET yeniden denemesi sunulur. 409 genel durum çakışması olarak gösterilir. Yalnız yeni yetkili okuma mükerrerliği doğruladığında mevcut kayıt bağlantısı gösterilir. Taşıma hatası, zaman aşımı, belirsiz sunucu hatası veya geçersiz başarı yanıtı sonucun doğrulanamadığını belirtir. Projeye filtrelenen yetkili okuma sonucu uzlaştırır. Boş sonuç önceki isteğin sonradan tamamlanabilmesine izin veren bir açıklamayla gösterilir ve yeniden gönderim yeni açık onay ister. [Yordam sözleşmesi](STORED_PROCEDURES.md) · [İşlem ve kilit kuralları](DATA_INTEGRITY.md)

## Takip ve oturum yalıtımı

Başvuru merkezi RLS ile görülebilen kayıtları gönderim tarihi ve kimlik azalan sırada, isteğe bağlı durum ve proje filtresiyle gösterir. Proje ve fırsat başlığı sayfadaki en çok 12 benzersiz kimlik için kaynak başına yetkili okuyucudan alınır. Süresi geçmiş fırsatın ayrıntısı görünümden kalkarsa başvuru, kendi yetkili yanıtındaki fırsat kimliği ile okunabilir. İşlem durumu tarihe veya yerel modele göre türetilmez.

Okumalar mevcut özel QueryClient nesil anahtarını kullanır. Onaylı yazım veya bulunan kayıt, bu neslin ilgili başvuru listeleri, başvuru ayrıntısı, proje ayrıntısı ve başarı raporu anahtarlarını yeniler. Etkilenmeyen panel, görev ve bütçe sorguları kendi yenileme kurallarına bağlı. Oturum değişiminde özel sorgu ve mutasyon önbellekleri temizlenir. Sonradan gelen yazım yanıtı eski nesilse ekran, gezinme ve önbellek değişmez. Geri çekme, değerlendirme, karar ve tam proje oluşturma sonraki ürün sözleşmelerine bağlıdır.

## Windows kabul kaydı

Yetkili etkileşimler ve işlem gözlemleri Windows ile bulutta eşleşti. Proje 3 ve fırsat 2 için klavyeyle gönderim, bir başvuru ve bir audit üretti. Mükerrer ve kapalı fırsat reddinde yeni yazım görülmedi. Kontrollü kayıp yanıt sonrası yetkili okuma kaydı buldu. [Özgün Windows sonuçları](evidence/RH-016/windows/README.md)
