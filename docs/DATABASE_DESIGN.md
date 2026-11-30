# İlişkisel tasarım

RH-003, [ER diyagramı](diagrams/03-erd.mmd) ve [sözlükteki](DATA_DICTIONARY.md) 16 başlangıç tablosunu ve dört gerekçeli ek tabloyu uyguladı. `recommendation_profiles` boş yapısal temel olarak kuruldu. Tavsiye verisi ve sıralama Katman 2 kapsamındadır. PostgreSQL oluşturma sırası önce kimlik, katalog ve fırsat, sonra proje ve ilişkiler, daha sonra görev, finans, başvuru ve denetim şeklindedir.

| Ek tablo | Gereksinim ve mevcut boşluk | Normalizasyon | Karmaşıklık ve güvenlik | Aşama |
|---|---|---|---|---|
| user_roles | FR-11, bir hesap birden fazla küresel role sahip olabilir | Kullanıcı-rol çoktan çoğa, doğal bileşik anahtar | Düşük, yazma yönetici rutinine kapatılır | MVP |
| project_advisors | FR-06, danışman kapsamı görüşme olmadan da tanımlanmalı | Atama olgusu görüşmeden ve ekip üyeliğinden ayrılır | Orta, proje bazlı RLS; ilişki tek başına finans yazma hakkı vermez | MVP kapsamı, görüşme arayüzü Katman 2 |
| application_evaluations | FR-08, birden fazla atanmış değerlendirici, puan ve yayımlama | Başvuru ve değerlendirici çifti tek değerlendirmeyi belirler | Orta, taslakları yazara ve koordinatöre sınırla | MVP |
| recommendation_profiles | FR-03, isteğe bağlı görünürlük, kapasite ve ilgi verisi | Değerler kullanıcı anahtarına bağlı 1:0..1; ayrı yaşam döngüsü ve izin | Orta, açık rıza, kategori kontrollü, opt-out saklanmaz | Katman 2 |

## RH-003 şema sözleşmesi

Proje, bağımsız veya tek fırsata bağlıdır. MVP'de bir proje kendi fırsatına bir kez başvurur. Kaynak 02 §6/11 birden çok çağrıyı önerir. MVP tek bir otoritatif ekip limiti ve daha sade onay kapsamı seçer. Çoklu çağrı desteği, kapasitenin farklı başvurularda nasıl korunacağı onaylanana dek ertelendi. `applications(project_id, opportunity_id)` çiftinin `projects(id, opportunity_id)` UNIQUE kapsam anahtarına FK olması eşleşmeyi güvenceye alır. Görevin kilometre taşı ve atanmış üyesi aynı projeye ait olmalıdır. Bileşik FK, aktiflik ve izin ise kilitli geçişle doğrulanır.

## Gelecek bütünlük ve yetkilendirme kuralları

Projeye lider ataması, üyelik ve başlangıç denetimi atomiktir. Tam bir aktif lider için kısmi UNIQUE lider üst sınırı ve ertelenebilir bütünlük kontrolü lider alt sınırı uygulanır. Arşivleme izinleri ve proje geçmişini korur. Fiziksel silme, ebeveyn görünürlüğü ve saklama politikası belirlenmeden açılmaz. RH-003 FK’leri silmede RESTRICT, güncellemede NO ACTION kullanır. Taksonomi bağlantıları silme politikası onaylandıktan sonra CASCADE adayıdır. Denetim varlık kimliği polimorfiktir. Tür ve kimlik doğrulaması sonraki denetim kapsamındadır. NULL denetim aktörü sistem olayını gösterir.

RH-003 yerel kısıt örnekleri şunlardır. PK ve FK'ler, UNIQUE normalize e-posta ve DOI, görev başlığında NOT NULL, masraf için pozitif tutar CHECK, puan için 0–100 CHECK, zaman penceresinde kapanışın açılıştan sonra olması CHECK. Kapasite, statü geçişi ve bakiye çok satırlı olduğundan işlem ve kilit gerektirir. Varsayılanlar ile performans indeksleri bütünlük ölçütüne sayılmaz.

Geliştirme ayrıntıları [normalizasyon](NORMALIZATION.md), [rutin sözleşmeleri](SQL_OBJECTS_PLAN.md) ve [kararlar](architecture/README.md) belgelerindedir.

Görev ve kilometre taşı teslim zamanları proje başlangıcından önce olamaz. Planlama başladıktan ve görev/kilometre taşı açıldıktan sonra başlangıç tarihi doğrudan değiştirilemez. Değişiklik gerekirse ilgili tüm tarihler proje kilidi altında tek komutla yeniden doğrulanır. Alt görev hiyerarşisi, döngü ve aynı proje kapsamı kuralı tasarlandıktan sonra değerlendirilecek.

Kaynak 02 ve 04 proje oluşturmayı bütçe ile birleştirir. MVP önerisinde proje oluşturucu lider olur, tahsis kararı ise ayrı finans yetkisindedir. Bütçesiz proje geçerli olup Dashboard bütçe durumu bu durumda boş gösterilir.
