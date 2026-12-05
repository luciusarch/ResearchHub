# RH-010 · Maskeleme ve salt eklemeli denetim

## Güven sınırı

Uygulama veritabanı rolü ham iletişim ve parola özetlerine erişemez. Görünümün güvenlik bariyeri, dış sorgu filtrelerinin yetkili satır kapsamına uygulanmasını destekler. Yetkiyi sahip bağlamı, sütun izinleri ve FORCE RLS politikaları belirler. Maske sınırlı bir iletişim izi gösterir ve kişisel veri sayılır.

İşlem yerel `researchhub.actor_id` güvenilen sunucu tarafından belirlenir. Keyfi SQL çalıştırabilen bağlantı değişkeni değiştirebilir. HTTP kimliğinin doğrulanması ve aktöre bağlanması RH-012 kapsamına aittir. PostgreSQL yöneticileri ve yetkili DDL ayrı güven sınırıdır.

## Profil ve kanonik maske

| Aktör | Görünür aktif öğrenci |
|---|---|
| Aktif öğrenci | Öz profil ve aktif üyesi olduğu aktif projelerin aktif öğrenci üyeleri |
| Aktif proje lideri veya üyesi | Aktif üyeliği bulunan aktif projenin mevcut öğrenci üyeleri |
| Atanmış danışman | Aktif ataması bulunan aktif projenin mevcut öğrenci üyeleri |
| Fırsat koordinatörü | Koordinatör olduğu fırsata bağlı aktif projenin mevcut öğrenci üyeleri |
| Yönetici, denetçi veya değerlendirici | Küresel rol tek başına öğrenci tarama yetkisi vermez. |
| Geçersiz veya pasif aktör | Boş küme |

Bir öğrenciyi birden çok rol veya ilişki görünür kılsa bile `users` tablosundan tek satır döner. Geçmiş üyelik veya atama, pasif hesap ve aktif olmayan proje ilişki kapsamından düşer. Aktif öğrencinin kendi maskeli profili proje koşuluna bağlı değildir. Aday keşfi ve açık rıza RH-019 kapsamındadır.

`rh_mask`, `v_masked_student_profiles(user_id bigint, display_name text, masked_email text, masked_phone text)` görünümünün NOLOGIN sahibidir. Kaynak tabloda sahipliği, BYPASSRLS yetkisi veya hash izni yoktur. Yalnız `users(id, display_name, is_active, email, phone)` sütunlarını okur. Öğrenci ve ilişki doğrulaması `rh_authz` yardımcılarına bağlıdır. `rh_app` maskeli görünümü okur. İki saf maske işlevinin EXECUTE izni, görünümün çağıran bağlamındaki işlev denetimi için gereklidir.

`fn_mask_email` RH-008 işlevini kullanır. `fn_mask_phone` 7–15 ASCII rakamı kabul eder. Başta tek artı ve rakam grupları arasında birer ASCII boşluk, nokta veya tire kullanılabilir. Örnek sentetik giriş `+90 555-123.45-42`, `****42` döndürür. Uzunluk ve biçim doğrulamasından sonra ayırıcılar çıkarılır. Diğer girdiler `****`, NULL girdi NULL verir. Sabit redaksiyon gerçek uzunluğu veya özgün noktalama işaretlerini taşımaz. Gramer kapsamlı telefon doğrulaması yapmaz.

## Denetim olayları

| Action / entity | `old_data` | `new_data` |
|---|---|---|
| `project_created / project` | SQL NULL | `status=planning`, `opportunity_id` pozitif bigint veya JSON null |
| `application_submitted / application` | SQL NULL | `project_id`, `opportunity_id` pozitif bigint, `status=submitted` |
| `member_added / project` | SQL NULL | `member_user_id` pozitif bigint, `reactivated` JSON boolean |
| `task_status_changed / task` | `status` görev değerlerinden biri | `status` önceki değerden farklı izinli görev değeri |
| `expense_approved / expense` | `status=pending` | `status=approved`, `budget_id` pozitif bigint |

İzinli görev değerleri `todo`, `in_progress`, `review`, `done`, `cancelled`, `archived`. İş kuralı geçişlerini önceki tetikleyiciler uygular. Yükler tam anahtar kümesi ve izinli skaler türlerle doğrulanır. JSONB nesne anahtarları dizi ve iç içe nesne kabul etmez. Pozitif kimliğin JSON sayısı olarak bigint aralığında kanonik tamsayı olması gerekir. SQL NULL ve JSON null ayrı ele alınır. İki yük birlikte en çok 512 baytlık JSONB metni tutar. Alanlarda serbest metin, ham iletişim veya sır bulunmaz.

`rh_command`, FORCE RLS altında açıkça izinli sütunlara INSERT yapar. Komutun aktörü, olay ve gerçek iş kaydı karşılaştırılır. Mevcut kilit sırası korunur. Olay tetikleyicisi yeni satır kilidi almaz. Uygun olaylarda satırdaki işlem zamanı prosedürün PostgreSQL saatiyle ürettiği zamanla eşleşir. Geçmiş üyeliği açan komut, ilk `joined_at` değerini korur. İş değişikliği ile audit satırı aynı commit, rollback veya savepoint sonucunu paylaşır.

| Ret | SQLSTATE ve sınıf |
|---|---|
| Aktör veya kimlik yetkisi, salt ekleme dışında işlem | `42501` |
| Olay tipi, kimlik, JSON anahtar/tür/değer veya boyut reddi | `23514 / rh010_audit_event` |
| Komut zamanı aralığı veya gerçek iş kaydı eşleşmesi | `23514 / rh010_audit_clock`, `23514 / rh010_audit_entity` |
| Tarihsel satır uyumsuzluğu | `23514 / rh010_audit_history`, ayrıntıda yalnız sınıf ve adet |

Normal roller UPDATE, DELETE, TRUNCATE veya doğrudan sequence erişimi almaz. Yazılabilir CTE aynı izinlere tabi. Koruma tetikleyicisi ayrıca üst yetkili sıradan DML’yi reddeder. PostgreSQL süper kullanıcısının, yetkili DDL veya ele geçirilmiş komut sahibinin güven sınırı ayrı. Audit kriptografik değişmezlik sağlamaz. Otomatik saklama veya silme işi yoktur.

## Temizlenmiş rapor ve geçmiş verisi

`v_audit_events`, NOLOGIN `rh_report` sahipli, güvenlik bariyerli ve sahip bağlamında. `id bigint`, `actor_id bigint`, `action text`, `entity_type text`, `entity_id bigint`, `occurred_at timestamptz` alanları olay izlenebilirliği için gösterilir. Yalnız geçerli işlem aktörü ve güncel aktif yönetici rolü bu kimlikleri okuyabilir. `rh_report` audit yüklerine SELECT alamaz. Denetçi rolünün olay düzeyi kapsamı tanımlanmadığı için kapalıdır. `rh_observer` önceki izin listeli şema metaverisiyle sınırlı.

0020 ön denetimi yazımla çakışan tablo kilidi altında aynı olay biçimi doğrulayıcısını çalıştırır. Her aykırı satır ilk ihlal sınıfında bir kez sayılır. Polimorfik olay hedefi için mevcut kimlik kontrol edilir. Tarihsel aktörün bugün pasif olması eski olayı geçersiz yapmaz. Tarihsel durum ve liderlik sonradan değişebildiğinden eski olaylar bugünkü iş durumu ile karşılaştırılmaz. Uyumsuz veri yükseltmeyi durdurur ve yük metnini yazdırmaz. İhlal varsa kontrollü ayrı bir kopyada sınıfları inceleyin. Üretim verisine müdahale için ayrı onay, yedek ve belgelenmiş düzeltme gerekir. [İşlem ve geçiş kanıtı](evidence/RH-010.md)

RH-023 rol atama ve kaldırma, hesap durumu değişikliği ve öz parola değişikliği olaylarını atomik yazar. Payload yalnız izinli rol kodu veya boolean durum içerir. Öz parola olayının payload’ı boş nesnedir. Audit API yalnız metadata sunar. [Yönetim audit sözleşmesi](ADMINISTRATION.md#kilitler-audit-ve-geri-alma)
