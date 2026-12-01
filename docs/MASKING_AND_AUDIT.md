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
