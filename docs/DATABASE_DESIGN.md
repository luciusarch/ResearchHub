# İlişkisel tasarım

RH-003, [ER diyagramı](diagrams/03-erd.mmd) ve [sözlükteki](DATA_DICTIONARY.md) 16 başlangıç tablosunu ve dört gerekçeli ek tabloyu uyguladı. `recommendation_profiles` boş yapısal temel olarak kuruldu. Tavsiye verisi ve sıralama Katman 2 kapsamındadır. PostgreSQL oluşturma sırası önce kimlik, katalog ve fırsat, sonra proje ve ilişkiler, daha sonra görev, finans, başvuru ve denetim şeklindedir.

| Ek tablo | Gereksinim ve mevcut boşluk | Normalizasyon | Karmaşıklık ve güvenlik | Aşama |
|---|---|---|---|---|
| user_roles | FR-11, bir hesap birden fazla küresel role sahip olabilir | Kullanıcı-rol çoktan çoğa, doğal bileşik anahtar | Düşük, yazma yönetici rutinine kapatılır | MVP |
| project_advisors | FR-06, danışman kapsamı görüşme olmadan da tanımlanmalı | Atama olgusu görüşmeden ve ekip üyeliğinden ayrılır | Orta, proje bazlı RLS; ilişki tek başına finans yazma hakkı vermez | MVP kapsamı, görüşme arayüzü Katman 2 |
| application_evaluations | FR-08, birden fazla atanmış değerlendirici, puan ve yayımlama | Başvuru ve değerlendirici çifti tek değerlendirmeyi belirler | Orta, taslakları yazara ve koordinatöre sınırla | MVP |
| recommendation_profiles | FR-03, isteğe bağlı görünürlük, kapasite ve ilgi verisi | Değerler kullanıcı anahtarına bağlı 1:0..1; ayrı yaşam döngüsü ve izin | Orta, açık rıza, kategori kontrollü, opt-out saklanmaz | Katman 2 |

## RH-003 şema sözleşmesi

Proje, bağımsız veya tek fırsata bağlıdır. MVP'de bir proje kendi fırsatına bir kez başvurur. Kaynak 02 §6/11 birden çok çağrıyı önerir. MVP tek bir otoritatif ekip limiti ve daha sade onay kapsamı seçer. Çoklu çağrı desteği, kapasitenin farklı başvurularda nasıl korunacağı onaylanana dek ertelendi. `applications(project_id, opportunity_id)` çiftinin `projects(id, opportunity_id)` UNIQUE kapsam anahtarına FK olması eşleşmeyi güvenceye alır. Görevin kilometre taşı ve atanmış üyesi aynı projeye ait olmalıdır. Bileşik FK kapsamı doğrular. RH-004, açık görevlerde üyelik aktifliğini proje kilidi altında denetler. Aktöre bağlı erişim kuralları RH-009 kapsamındadır.

## RH-004 işlem bütünlüğü

Proje ile ilk lider aynı işlemde oluşturulur. Kısmi UNIQUE indeks aktif lider üst sınırını, ertelenebilir kısıt tetikleyicileri de arşiv dışı projelerde işlem sonu alt sınırını uygular. Aktif üye sayısının sınırı, bağlı projede fırsattan, bağımsız projede proje satırından okunur. Bütçe tahsisi, onaylı masraf toplamının altına düşemez. Arşivleme proje geçmişini korur. FK’ler silmede RESTRICT, güncellemede NO ACTION kullanır. RH-004 kapsamındaki korumalı yazımlar READ COMMITTED ile çalışır. [Kurallar ve hata sözleşmesi](DATA_INTEGRITY.md)

Başlangıç denetim olayı RH-006 komutuyla yazılır. Denetim varlık kimliği polimorfiktir. Tür ve kimlik doğrulaması sonraki denetim kapsamındadır. NULL denetim aktörü sistem olayını gösterir. Saklama ve fiziksel silme politikası ayrı karardır.

RH-003 yerel kısıt örnekleri şunlardır. PK ve FK'ler, UNIQUE normalize e-posta ve DOI, görev başlığında NOT NULL, masraf için pozitif tutar CHECK, puan için 0–100 CHECK, zaman penceresinde kapanışın açılıştan sonra olması CHECK. Kapasite, statü geçişi ve bakiye çok satırlı olduğundan işlem ve kilit gerektirir. Varsayılanlar ile performans indeksleri bütünlük ölçütüne sayılmaz.

Geliştirme ayrıntıları [normalizasyon](NORMALIZATION.md), [rutin sözleşmeleri](SQL_OBJECTS_PLAN.md) ve [kararlar](architecture/README.md) belgelerindedir.

Görev ve kilometre taşı teslim zamanları proje başlangıcından önce olamaz. Bir görev veya kilometre taşı kaydedildikten sonra proje başlangıç tarihi sabitlenir. Bu koruma çocuk yazımlarıyla aynı proje satırına kilit alır. Alt görev hiyerarşisi, döngü ve aynı proje kapsamı kuralı tasarlandıktan sonra değerlendirilecek.

Kaynak 02 ve 04 proje oluşturmayı bütçe ile birleştirir. MVP önerisinde proje oluşturucu lider olur, tahsis kararı ise ayrı finans yetkisindedir. Bütçesiz proje geçerli olup Dashboard bütçe durumu bu durumda boş gösterilir.

## RH-020 kaynak ve görüşme sürümleri

Kaynaklar mevcut `research_resources` tablosunda kalır. Kaynak kimliği, proje, oluşturucu ve ilk DOI korunur. DOI tekilliği proje içinde `lower(btrim(doi))` üzerinden sağlanır. `mentor_sessions`, mevcut proje ve danışman ilişkisine bağlıdır. Görüşme kimliği ve danışman geçmişi korunur. İki tablonun sürüm alanları kayıp güncellemeyi önler. Sürüm ve durum doğrulaması PostgreSQL yordamında tamamlanır. Audit içeriği özel notları ve geri bildirimi içermez.

PostgreSQL 18.6 üzerinde `0030_library_runtime_contract` head, 20 public FORCE RLS alan tablosu, 91 public RLS politikası, 33 indeks, 11 iş yordamı, dokuz rapor görünümü, sekiz kanonik işlev, 10 yönetilen rol ve bir özel rıza geçmişi tablosu doğrulandı. [RH-020 sözleşmesi](LIBRARY_MENTOR.md) · [Katalog](evidence/RH-020/final/catalog.txt)
