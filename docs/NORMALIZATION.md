# Normalizasyon ve bütünlük

## Birinci normal biçim

Roller, beceriler, proje üyeleri ve danışman atamaları birbirinden bağımsız satırlardır. Örneğin bir kullanıcının becerileri `users` alanında liste halinde tutulmaz. Bir `user_skills` satırı bir kullanıcı, bir beceri ve o becerideki tek yeterlik değerini gösterir. Denetim olayının JSONB yükü işlem bağlamını taşır ve ilişkisel iş kurallarını belirlemez. Alan filtreleme ve değişmezlik RH-010 kapsamındadır.

## İkinci normal biçim

Bağlantı tablosunda anahtarın tamamı olguyu belirler. `(user_id, skill_id) → proficiency`, `(project_id, skill_id) → (required_level, required_count)`, `(project_id, user_id) → (member_role, joined_at, ended_at)`, `(project_id, advisor_id) → (assigned_at, ended_at)` ve `(application_id, evaluator_id) → (score, feedback, published_at)`. Beceri etiketi yalnız `skill_id` tarafından belirlenir ve `skills` tablosunda kalır. Kullanıcı ve rol arasındaki çoktan çoğa ilişkinin bağımsız özellikleri bulunmadığından `user_roles` yalnız doğal bileşik anahtardan oluşur.

## Üçüncü normal biçim ve aday anahtarlar

Birincil anahtar aday anahtarlardan biridir. `roles.code`, `skills.code`, normalize edilmiş kullanıcı e-postası ve `budgets.project_id` alternatif kimliklerdir. `(project_id, normalize(doi))` yalnız DOI bulunan kaynaklarda bir alternatif kimliktir. Kilometre taşı `(project_id, id)` ve proje `(id, opportunity_id)` birleşimleri, tekil `id` zaten belirleyici olduğundan asgari aday anahtar yerine bileşik FK hedefi olan süper anahtarlardır.

`opportunity_id → (category, closes_at, max_team_size)` bağımlılığındaki alanlar fırsatta kalır. Harcama para birimini bütçesinden alır. Harcamada tekrar tutulması `expense_id → budget_id → currency` geçişli bağımlılığını yaratırdı. Bütçe bakiyesi ve proje ilerlemesi sonraki görevlerde hesaplanacaktır.

- **Başvuru.** Tek fırsatlı MVP'de `project_id → opportunity_id`. Bu bağımlılık `applications` tablosuna taşınır. Aynı proje için yalnız tek başvuru bulunduğundan `project_id` de türetilmiş bir aday anahtardır. Bu nedenle bağımlılık tek başına 3NF ihlali sayılmaz. Fırsat değeri yine de proje tablosunu tekrarlayan kontrollü bir fazlalıktır. İki alanın NULL kabul etmemesi, projeye bileşik FK ve çiftin UNIQUE olması çelişkiyi ve ikinci başvuruyu engeller. Başvuru varken proje fırsatının bağımsız bir işlemle değiştirilmesi FK tarafından reddedilir.
- **Görev.** Bir görev için `task_id → project_id` her zaman geçerlidir. `milestone_id → project_id` bağımlılığı kilometre taşı atanmış alt kümede geçerlidir. Bu alt kümede kilometre taşı görevler üzerinde anahtar değildir. Aynı bilgiyi tekrar saklamak 3NF açısından koşullu bir geçişli bağımlılık yaratır. Proje alanı, kilometre taşı bulunmayan görevleri de kapsar ve her iki bileşik FK'nin kapsamını sabitler. Tek başına `assignee_id` projeyi belirlemez. Bir kullanıcı birden fazla projede üye olabilir.

## Anomaliler

- **Ekleme.** Bir beceri kataloğa eklenirken yapay bir kullanıcı veya proje üyeliği açmak gerekmez.
- **Güncelleme.** Fırsat kapasitesi ve beceri etiketleri tek yerde değişir. Başvuru ve görev kapsamındaki tekrarlı anahtarlar bileşik FK ile eşleşir.
- **Silme.** Bir kullanıcının son beceri ilişkisini silmek katalog becerisini silmez. Tarihsel ilişkilerde ebeveyni kaldırma isteğini FK reddeder.

Aynı projeye ait olmak ile aktif üye veya danışman olmak farklı kurallardır. RH-004 aktiflik, lider, kapasite, bütçe toplamı, çapraz tablo tarihleri ve eşzamanlı değişiklikleri işlem sınırında ele alır. [Gerçek şema ve test kanıtı](evidence/RH-003.md)
