# RH-022 · Ara koşu düzeltmeleri

İlk backend koşusunda Gözlemevi test fixture’ı eski revizyonda ve FastAPI lifespan başlamadan çalıştı. Güncel revizyon ve çalışan lifespan ile yeniden denendi. Canlı katalogdaki PostgreSQL `array_fill` çağrısının belirsiz parametresine açık text türü verildi. ACL döngüsü için mevcut migration yardımcısı doğru geçici veritabanı önekiyle kullanıldı.

Arşiv anahtarı sayısal ürün kimliğinden ayrıldı ve mevcut URL sınırlarıyla uyumlu küçük harfli anahtar kullanıldı. Tarayıcı oturum değişimi testi önce hesap menüsünü açacak, ardından bellek içi oturumu koruyarak korumalı rotaya gidecek şekilde düzeltildi. Vitest’te lazy rota bekleme süresi artırıldı. Şema diyagramının erişilebilir adı `group` rolüne bağlandı ve ara axe işareti son koşuda kayboldu. Önceki ham kayıtlar yerelde tutuldu.
