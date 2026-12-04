# RH-021 · Yetkili Analitik

Proje kapsamı `projects` satır güvenliğinden gelir. İlerleme, başarı ve bütçe yalnız mevcut güvenlik bariyerli görünümlerin döndürdüğü satırlardan okunur. Öğrenci, lider, danışman, koordinatör ve değerlendirici ilişkileri mevcut politikalara tabidir. Yönetici rolü tek başına rapor erişimi sağlamaz.

- Durum toplamları görünür projeleri sayar. İlerleme kapsamı bulunan raporlar üzerinden tamamlanan görev toplamı uygun görev toplamına bölünür ve yüzde iki ondalığa yuvarlanır. Payda sıfırsa sonuç boştur.
- Kabul oranı yetkili başarı raporlarındaki kabul edilen başvuruların tüm başvurulara oranıdır. Başvuru yoksa yüzde boştur. Yayımlanmış not önce başvuru içinde, sonra proje içinde eşit ağırlıkla ortalanır. Projeler arasında not ortalaması üretilmez.
- Bütçe toplamları yalnız yetkili rapor satırlarından ve her para birimi için ayrı hesaplanır. Bekleyen gider onaylanan giderden ayrıdır. Tüm tutarlar ondalık metindir.
- Proje listesi başlık ve durum filtresiyle kimliğe göre sayfalanır. Rapor alanlarındaki boş değer, sayısal sıfırdan ayrılır. Kapsam sayaçları rapor satırı bulunan proje sayısını gösterir.

## API

- `GET /api/v1/analytics/summary` tüm yetkili projelerin anlık toplamlarını ve ilerleme, başarı, finans raporu kapsamlarını tek PostgreSQL sorgusunda döndürür. Başvuru sayısı kabul oranının paydasıdır. Durum sözlüğünde yalnız mevcut gruplar yer alır.
- `GET /api/v1/analytics/projects` için `q` en çok 120 karakter, `limit` 1–100 ve `offset` 0–10000 aralığındadır. `status` proje durumlarıyla sınırlıdır. Proje kimlikleri ondalık metin, tutarlar iki ondalık haneli metindir.

Bütçe ve başarı satırları etkin lider ya da yetkili koordinatör ilişkisine göre kanonik görünümlerden gelir. Birden fazla rolün etkisi mevcut politikalarla hesaplanır. Yetkili ekip ve danışman iş yükü için mevcut uçlar kullanılabilir. Kapsam, mevcut durumun anlık görüntüsüdür. [Yetki sözleşmesi](AUTHORIZATION.md) · [Aşama kanıtları](evidence/RH-021/progress.md)

## A2.1 · Analitik özeti

`/analytics` oturum açıldıktan sonra sunucunun genel oranlarını, pay ve paydaları, rapor kapsamını ve para birimlerine ayrılmış finansı gösterir. Proje listesi kendi arama, durum ve sayfalama durumuna sahiptir. Durum grafiğinin değerleri metin olarak da sunulur.

## A2.2 · Proje ve iş yükü

`/analytics/:projectId` önce yetkili proje bağlamını doğrular. Ardından ilerleme, başarı, bütçe ve ekip iş yükünü mevcut kapsamlı uçlardan okur. Doğrudan bağlantı proje koleksiyonunu taramaz. Ekip yükündeki kullanıcılar, yetkili üye sayfasında ad bulunduğunda adla, diğer durumlarda tam kimlikle gösterilir. Koordinatör ve danışmanlara sunucu kapsamındaki sayfalı danışman yükü sunulur.

Görev, başvuru, gider ve danışman yazımı sonrasında mevcut sorgu yenileme mekanizması analitik özetini ve koleksiyonunu da günceller. Oturum, proje ve sayfa değişiklikleri veriyi ayrı anahtarlarda tutar. `503` yanıtında son doğrulanmış değer ekranda açık uyarıyla kalabilir. Yetki veya yanıt doğrulaması kaybında ilgili veri gösterimden kaldırılır. Bu görünümdeki ilerleme karşılaştırması yalnız açık sayfanın anlık değerlerini içerir ve her çubuğun metin karşılığı vardır.

## A3.1 · Gerçek rapor kabulü

Sentetik senaryoda 17 yetkili projede 13 uygun görevin üçü tamamlandı. Genel oran %23,08, proje oranlarının aritmetik ortalaması %6,37 oldu. Kanonik proje %25,00 ilerleme, 85,00 yayımlanmış puan, 42,25 TRY kalan ve 2.000.000.000.079,98 TRY bekleyen gider gösterdi. Ayrı sıfır senaryosu, başvurusu olan projenin %0,00 kabul oranını ve 0,00 yayımlanmış puanını doğruladı. [Kanıt](evidence/RH-021/a31/browser-results.txt)

## A3.2 · Yazım sonrası doğrulama

Mevcut Kanban işlemi, kanonik görev ilerlemesini %25,00’dan %50,00’a ve genel ağırlıklı oranı %30,77’ye çıkardı. Ayrı gider senaryosunda onaylanan tutar 57,75’ten 77,75 TRY’ye, kalan tutar 42,25’ten 22,25 TRY’ye geçti. Bekleyen tutar 20,00’dan 0,00 TRY’ye indi. Her yazım bir audit olayı oluşturdu. İki senaryoda ekran, uygulama içi gezinmeyle güncel raporu gösterdi. [Özgün Chromium çıktısı](evidence/RH-021/a32/browser-results.txt)

## A3.3 · Birleşik kanıt doğrulaması

`RH021_ACCEPTANCE=1` önceki 27 ve yeni altı Chromium senaryosunu 11 grupta çalıştırır. `RH021_FOCUS` için `canonical`, `changes` ve `both` desteklenir. RH-020 bağımsız ve odaklı modları korunur. Birleşik doğrulayıcılar `--with-rh021` ile eski grupları ve güncel envanteri doğrular. Yeni analitik doğrulayıcısı sayısal gözlemleri, ekran genişliklerini, axe sonuçlarını, PNG envanterini, katalog ve canlı OpenAPI’yi denetler. [Birleşik çıktı](evidence/RH-021/a33/browser-results.txt) · [Doğrulama](evidence/RH-021/a33/browser-validation.txt)

## A4 · Son bulut kabulü

Ağırlıklı oran, rapor kapsamındaki tüm tamamlanan görevlerin tüm uygun görevlere oranıdır. Aritmetik proje ortalaması, hesaplanabilir proje yüzdelerine eşit ağırlık verir. A4’te 3 / 13 görev %23,08 ağırlıklı ilerleme, proje yüzdeleri %6,37 aritmetik ortalama verdi. Kabul oranı yetkili projelerdeki kabul sayısını tüm başvurulara böler. Pozitif paydada sıfır kabul %0,00 olarak gösterilir. Sıfır payda null kalır. Yayımlanmış 0,00 puan ayrı bir değerdir.

Görünür proje ve ilerleme, başarı, finans rapor kapsamları mevcut güvenlik bariyerli görünümler ve RLS ilişkileriyle belirlenir. Tutarlar ayrı para birimlerinde toplanır ve iki ondalıklı metin olarak taşınır. A4, 2000000000079.98 TRY bekleyen tutarın tam değerini doğruladı. Raporlar anlık görüntüdür. Projeler arası değerlendirme ortalaması, tarihsel seri ve tahmin rapor kapsamının dışındadır.

Gerçek görev ve gider komutları HTTP 200 döndürdü. Proje ilerlemesi %25,00’dan %50,00’a, onaylanan gider 57,75’ten 77,75 TRY’ye ve kalan tutar 42,25’ten 22,25 TRY’ye geçti. Her komut bir audit kaydı oluşturdu. İki güncelleme tam sayfa yenilemeden görüldü. On odaklı axe taramasında sıfır ihlal vardı. İki SVG kontrast işareti korundu ve etiketler elle 5,74:1 ölçüldü. Sonuç incelenen öğelerle sınırlıdır. [Bulut kabulü](evidence/RH-021.md) · [Kontrast kanıtı](evidence/RH-021/final/contrast-review.md)

## Bağımsız Windows kabulü

33 Chromium ve 31 Node testi, 46/46 RH-021 gözlemi ve gerçek görev/gider sonrası raporlar bulutla eşleşti. Kapanış CI ve merge yayın kapılarıdır. RH-024 bütünleşik kabulü açık. [Windows kanıtı](evidence/RH-021/windows/README.md)
