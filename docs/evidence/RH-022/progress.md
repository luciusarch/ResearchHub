# RH-022 aşama kaydı

## O1 · Katalog ve izinler

Üç korumalı GET işlemi, güncel etkin uygulama yöneticisi rolüyle açılır. Roller ve işlemler mevcut iki kısıtlı LOGIN mimarisini kullanır. `0031_observatory_revision_read` yalnız Alembic revizyon sütununa SELECT verir. Katalog 20 public tabloyu ve güvenli SQL nesnesi sınıflarını kapsar. İlk PostgreSQL odaklı koşuda test fixture’ı eski revizyondaydı. Güncel revizyon ve çalışır FastAPI lifespan eklendi. Gerçek katalog sorgusunda `array_fill` parametresine açık text türü eklenerek PostgreSQL’in bilinmeyen tür hatası giderildi.

## O2 · RH-011 arşivi

Her iki ortamın manifest kapsamındaki ölçüm girdileri doğrulandı. Daha sonra güncellenen bulut `progress.md` anlatısı ölçüm kaynağı kapsamının dışında bırakıldı. Aday yapılandırmanın ölçüm medyanı ve planı birlikte sunulur. Paket 480 temiz okuma planı ve ölçümü içerir. [Kaynaklar ve temizleme](../../DATABASE_OBSERVATORY.md#arşiv-ve-plan)

## O3 · Arayüz

Yönetici menüsünde erişilen Gözlemevi canlı katalog, odaklı ER, nesne türü filtreleri, RLS ve arşivlenmiş performans bölümlerini sunar. İlk tarayıcı denemesinde arşiv senaryo anahtarı sayısal alan kimliği gibi doğrulanıyordu. Senaryo anahtarı ayrı sözleşmeye alındı. Oturumdan sonra reddedilen dönüş yolu mevcut uygulama davranışıyla Ana Panel’e gider. Doğrudan URL denetimi bu girişten sonra ayrı test edilir.

## O4 · Bulut kabulü

611 benzersiz test ve sekiz tarayıcı doğrulayıcısı geçti. Uygulama CI başarılı. RH-022 **TESTED**. Bağımsız Windows ve yayın kapıları açık. [Son kabul kaydı](../RH-022.md)

## Windows bütünlük düzeltmesi

Bildirilen PowerShell ayrıştırma ve arşiv SHA-256 hataları ayrı Linux checkout’larında yeniden üretildi. Git bayt koruması, çalıştırıcı ön kontrolü ve güvenli test tanılaması eklendi. Bağımsız Windows koşusu yeniden bekleniyor. [Kanıtlar](windows-integrity/README.md)

## Bağımsız Windows doğrulaması

Arşiv, test çıktıları ve 362 tarayıcı gözlemi karşılaştırıldı. Akademik kapanış, PR birleşimi ve başarılı son Main CI sonrasında kesinleşir. [Windows kanıtı](windows/README.md)
