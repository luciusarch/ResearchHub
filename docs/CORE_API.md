# RH-013 · Ürün API sözleşmesi

## Mimari ve kapsam

Tüm ürün yolları `/api/v1` altında, kimlik doğrulaması etkin çalışma modunda kaydolur. Doğrulanmış bearer subject ve güncel aktif hesap, RH-012’nin işlem yerel aktör bağıyla aynı kısıtlı `rh_app` bağlantısında kullanılır. On bir yazma yolu PostgreSQL `CALL` ile çalışır. Yanıt modeli açık işlem içinde doğrulanır ve başarı cevabı bağımlılık işlemi commit ettikten sonra gönderilir. Audit olayı prosedürün işlemine aittir. Güncel katalog sözleşmesi `0030_library_runtime_contract`. [Yetki](AUTHORIZATION.md) · [Prosedürler](STORED_PROCEDURES.md) · [Raporlar](DATABASE_VIEWS.md)

| Ürün alanı | Yollar ve PostgreSQL sınırı |
|---|---|
| Fırsatlar | Liste/detay için aktif fırsat görünümü. Sahipli koordinatör kapsamı ayrı seçim. |
| Projeler | Liste/detay ve üyelik/beceri/milestone alt listeleri. Proje erişimi ve her alt kaynak kendi RLS’siyle doğrulanır. |
| Proje yazımı | Proje oluşturma ve üye ekleme yerel prosedürler. İstemci oluşturucu veya lider belirleyemez. |
| Görev | Proje görev listesi, görev detayı ve durum geçiş prosedürü. Üye yalnız yetkili görev satırlarını görür. |
| Başvuru | Liste/detay ve proje üzerinden gönderim. Taslak değerlendirme alanları projeksiyon dışında. |
| Finans | Kanonik bütçe özeti ve yetkili bütçe üzerinden görünen gider satırları. Onay yerel prosedür. |
| Rapor | İlerleme, ekip yükü, başarı, dashboard. Tam kanonik toplamlar ile görünür detay sayaçları ayrı. |
| Araştırma ve mentor | Sürümlü kaynak ve danışman yazımları, güncel atamalar, tamamlanmış geri bildirim ve kanonik danışman yükü. Dış URL’ler yalnız veri olarak döner. |
| Beceri ve mahremiyet | Beceri kataloğu, öz beceri, maskeli ilişkili öğrenci profili, yönetici audit metadata. |

Ürün JSON kimlikleri kanonik onluk bigint dizgileridir. `auth/me` önceki sözleşmesini korur. Parasal alanlar kesirli sayısal metindir. Liste zarfları `items`, `has_more`, `next_offset` ve `next_cursor` taşır. Diğer listeler 25 varsayılan, en fazla 100 satır ve sınırlı offset kullanır. Görev listesi `updated_at DESC, id DESC` anahtarına göre ilerler. Her sayfa ayrı güncel işlemde görünürlük uygular.

Gider koleksiyonu bütçe/proje bağını mevcut `budgets` RLS’siyle çözer. Bütçe kapsamına giremeyen aktör bu proje koleksiyonunda 404 alır. Başka bir görünür kapsama ait olmayan bütçe ve eksik bütçe aynı hata sözleşmesini kullanır. Araştırma kaynağı ve danışman görüşmesi yazımları RH-020 kapsamında yerel yordamları kullanır. Öneri ve aday keşfi RH-019 Paket B kapsamındadır. Ek görev/başvuru/finans mutasyonları ilgili ürün modüllerinin komut sözleşmelerinde ele alınır.

## İstemci entegrasyonu

Aşağıdaki tablo RH-013’ün 29 ürün işlemini belgeler. RH-019 yedi, RH-020 dört okuma ve altı yazım olmak üzere on ürün işlemi ekler. Güncel toplam 46 ürün işlemi, giriş ve öz kimlik dahil 48 üretilen istemci işlemi ve sağlık ile metadata dahil 51 OpenAPI işlemidir. Korumalı işlemlerde `Authorization: Bearer <access token>` kullanılır. 401 geçersiz, pasif veya süresi geçmiş kimliğe işaret eder. Proje ve alt kaynak RLS sonuçları her istekte yeniden değerlendirilir. [Güncel OpenAPI](evidence/RH-020/openapi.json) · [Güncel işlem envanteri](evidence/RH-020/endpoint-inventory.json) · [RH-020 uçları](LIBRARY_MENTOR.md) · [Canlı OpenAPI karşılaştırması](evidence/RH-020/final/openapi-verification.txt)

| Yöntem | `/api/v1` altındaki yol | Çıktı ve kaynak |
|---|---|---|
| GET | `/opportunities`, `/opportunities/{opportunity_id}` | `Opportunity` açık görünüm. `scope=owned` koordinatöre özel RLS ve ek alanlar |
| GET | `/projects`, `/projects/{project_id}` | `Project`, `ProjectDetail`. Detay üç skaler hesap sonucunu da taşır |
| POST | `/projects` | 201, `project_id` ve Location, `sp_create_project` |
| GET | `/projects/{project_id}/members` | Aktif üyelik ve yetkili maskeli görünümden ad, mevcut değilse NULL |
| POST | `/projects/{project_id}/members` | 200, `member_user_id`, `sp_add_project_member` |
| GET | `/projects/{project_id}/skills`, `/projects/{project_id}/milestones` | Ayrı RLS alt koleksiyonları |
| GET | `/projects/{project_id}/tasks`, `/tasks/{task_id}` | RLS görevleri, koleksiyonda imleç |
| PATCH | `/tasks/{task_id}/status` | 200, `applied_status`, `sp_update_task_status` |
| GET | `/applications`, `/applications/{application_id}` | RLS başvuru metadata, değerlendirme taslakları dışarıda |
| POST | `/projects/{project_id}/applications` | 201, `application_id` ve Location, `sp_submit_application` |
| GET | `/projects/{project_id}/budget`, `/projects/{project_id}/expenses` | Tam kanonik bütçe özeti ve ayrı RLS gider detayı |
| POST | `/expenses/{expense_id}/approve` | 200, `expense_status`, `remaining_amount`, `sp_approve_expense` |
| GET | `/projects/{project_id}/progress`, `/projects/{project_id}/workload`, `/projects/{project_id}/success` | Kanonik ilerleme, ekip yükü ve yayımlanan başarı raporları |
| GET | `/dashboard/summary` | Görünür proje ve görev sayaçları, en çok beş yaklaşan görev ve proje raporu, para birimine göre tam yetkili bütçeler |
| GET | `/projects/{project_id}/resources` | Araştırma kaynakları RLS. Başlık/DOI araması |
| GET | `/mentor/workload`, `/mentor/sessions` | Kanonik yük ve mevcut danışman atamasına bağlı öz görüşme |
| GET | `/skills`, `/me/skills`, `/students/masked` | Katalog, öz beceri ve izinli ilişkilerin maskeli öğrenci projeksiyonu |
| GET | `/admin/audit-events` | Güncel yönetici, altı alanlı metadata görünümü |

### Aktör ve ilişki matrisi

| Aktör | Geçerli kapsam |
|---|---|
| Aktif öğrenci | Açık fırsatlar, uygun proje oluşturma, öz beceri ve maskeli öz profil. Proje detayı için gerekli ilişki aranır. |
| Aktif proje lideri | İlgili proje, görünür görevlerin tamamı ve yetkili finans raporu. Üye ekleme, görev geçişi ve başvuru gönderme kendi yerel kurallarına bağlıdır. |
| Sıradan aktif üye | İlgili proje, kendi atanan görevleri ve kanonik ilerleme toplamı. Kendi uygun görev geçişleri, iptal ve arşivleme hariç. |
| Güncel danışman | Atandığı projenin izinli görevleri ve kendi mentorluk görüşmeleri. Atama sona erdiğinde eski imleçle yapılan istek de kapsam dışında kalır. |
| Güncel fırsat koordinatörü | Kendi fırsatı ve bağlı proje. Yetkili finans görünümü ve uygun bekleyen gider onayı. |
| Atanmış değerlendirici | İlişkili başvuru metadata alanları. Ürün şeması değerlendirme taslağını içermez. |
| Aktif yönetici | Yönetici audit metadata raporu. Diğer uçlar kendi ilişki kapsamını korur. |
| Auditor veya ilişkisiz aktör | Yönetici audit isteği 403. Görünürlük gerektiren kapsam dışı okumalar 404. |

### İstek ve yanıt örnekleri

Proje oluşturma yalnız `title`, `summary`, `starts_at`, isteğe bağlı `target_end_at`, `opportunity_id` ve `independent_team_limit` kabul eder. Başlık 256, özet 4.000 karaktere kadar. Yalın örnek bağımsız proje isteği aşağıdaki gibidir.

```json
{"title":"Synthetic proposal","summary":"Acceptance fixture","starts_at":"2026-01-01T00:00:00Z","independent_team_limit":4}
```

Üye ekleme `{"candidate_id":"25"}`. Görev durum değişimi `{"expected_status":"todo","new_status":"in_progress"}`. Başvuru gönderme ve gider onayı boş istek veya `{}` kabul eder. Zaman girdileri saniyeli, açık UTC ofsetli RFC 3339 metni olmalı. Yazma gövdesi 64 KiB. Ek yazma alanları 422. İstemciden gelen aktör başlıkları yetkiyi değiştirmez. İzinli enum değerleri OpenAPI şemalarındadır.

Bütçe örneği `{"project_id":"2","currency":"TRY","allocated_amount":"100.00","approved_amount":"57.75","pending_amount":"80.00","remaining_amount":"42.25","utilization_pct":"57.75"}`. Sayısal metinler iki kesir hanesiyle ve Decimal üzerinden serileştirilir. Bekleyen toplam tek gider sınırını aşabilir. Para birimleri dashboard’da ayrı tutulur. Görünür boş bütçe sıfır toplamlar verir. Yetki dışı veya eksik bütçe aynı 404’tür. Proje detayındaki nullable finans/puan değerleri yetkili skaler sözleşmeden gelir. Beceri NULL satırı öz beceri API’sinde boş koleksiyona dönüşür.

Sayfa örneği `{"items":[],"has_more":false,"next_offset":null,"next_cursor":null}`. Offset 0–10.000. Koleksiyonların sırası sabit SQL’de tanımlı ve sonuçlar ikinci kimlik anahtarıyla eşitlikten çıkar. Offset üst sınırında daha fazla sonuç varsa `next_offset` NULL kalabilir. Görev imleci proje, filtre, zaman ve kimlik anahtarını imzayla bağlar. Aynı filtrelerle kullanılmalıdır. `limit` 1–100, varsayılan 25. Geçersiz imleç 422, kapatılmış proje kapsamı 404. Arama 120 karaktere kadar ve sözcükler literal bağlanır. İstekler READ COMMITTED olduğundan eşzamanlı güncelleme sırasında sayfa dizilimi değişebilir.

Hatalar `{"code":"not_found","message":"Resource not found."}` biçimindedir. SQLSTATE 42501 kapsam reddine 403, P0002 görünürlük/eksikliğe 404, 23505/P2001 ve 40001/40P01 çakışmaya 409, 22023 girdiye 400, 23514 kurala 422, bağlantı kesintisi 503. Kapsam dışı ve bilinmeyen masraf aynı 403’tür. İşlem kuralı ve audit hata detayları dışarı çıkmaz. API işlem çakışmalarını otomatik tekrar etmez.

Bu yolların ön yüz iş akışları ayrı ürün kabulü kapsamındadır. Üyelik tarihi, iş atama, fırsat ve başvuru durum yönetimi, gider oluşturma, değerlendirme yazma, araç yönetimi ve bağımsız proje gider onayı için ayrı onaylı komut/ürün sözleşmeleri gerekir. Proje listeleme ve dashboard SQL’i her aktörün izin verdiği satır sayısı kadar çalışabilir. Görev imleci için gözlenen `Limit → Index Scan`, kayıtlı örnek sorguya aittir. [Özgün Windows kabulü](evidence/RH-013/windows/README.md) · [Windows tekrar üretimi](evidence/RH-013-windows.md) · [Test kapsamı](TEST_PLAN.md)

RH-015 dashboard okuması `get_dashboard_summary`, yayımlanan kapsamda üç `list_opportunities` satırı ve en çok on tekil `get_project` başlığı kullanır. Durum sözlüğü dört izinli anahtarın seyrek kümesidir. İlerleme önizlemesi en çok beş kimlik azalan sıradaki yetkili proje. Açık görev sayacı RLS detay görünürlüğüne, ilerleme `v_project_progress` tam yetkili toplama aittir. Bütçe birimi bazındaki kalan tutar sunucudan okunur. [Canlı panel sözleşmesi](DASHBOARD.md)

RH-016, `list_opportunities`, `get_opportunity`, proje/üyelik görünümleri ve başvuru okuma/yazma işlemlerini bağlar. Gönderim gövdesi boş ve proje kimliği kanonik. Yayın görünümündeki NULL alanlar korunur, yerel CALL yetki ve işlemi belirler. [Ürün akışı](OPPORTUNITIES_APPLICATIONS.md)

RH-017 mevcut `create_project`, `add_project_member` ve `update_task_status` işlemlerinin yanı sıra proje, üye, kilometre taşı, beceri, görev, iş yükü ve kanonik ilerleme okumalarını bağlar. API envanteri ve oluşturulan sözleşme korunur. [Çalışma alanı projeksiyonları ve yerel yordamlar](PROJECT_WORKSPACE.md)

RH-018 yetkili proje seçimini, kanonik `get_project_budget`, RLS sınırlı `list_project_expenses` ve boş onay gövdeli `approve_expense` işlemlerine bağlar. Kayıtlı ret bir gider durumudur. Kullanıcı yazımı, mevcut yerel onay sözleşmesiyle sınırlıdır. [Bütçe Yönetimi](BUDGET_MANAGEMENT.md)

## Ekip önerileri

RH-019 kişisel rıza/tercih komutlarını ve iki kanonik PostgreSQL puanlama okumasını `AuthenticatedWork` üzerinden açar. Yanıtlar önbelleğe alınmaz. Aday tanıtımı doğrulanmış aday kimliği ve görünür adla sınırlıdır. [HTTP ve yetki sözleşmesi](TEAM_RECOMMENDATION.md#paket-b-http-sözleşmesi)

Proje seçimi sonrası `GET /api/v1/projects/{project_id}/recommendation-context` adaylardan bağımsız, toplu kapasite ve beceri bağlamı sağlar. Bu okuma öneri sıralamasıyla aynı proje yetkisine tabidir. [Proje öneri bağlamı](TEAM_RECOMMENDATION.md#proje-öneri-bağlamı)

RH-021 A1 iki yetkili okuma ekler. `GET /analytics/summary` görünür proje ve kanonik rapor toplamlarını döndürür. `GET /analytics/projects` başlık ve durum filtreli, sıralı bir koleksiyondur. Envanter 48 ürün, 50 istemci ve 53 OpenAPI işlemidir. [Analitik sözleşmesi](ANALYTICS.md)

RH-021 A4 canlı TCP sözleşmesi, iki analitik okuma dahil 48 ürün, 50 üretilen istemci ve 53 OpenAPI işlemini doğruladı. Özet pay ve paydaları RLS kapsamındaki kanonik satırlardan gelir. Para birimleri ayrıdır ve tutarlar iki ondalıklı metin olarak taşınır. [Canlı OpenAPI karşılaştırması](evidence/RH-021/final/openapi-verification.txt)

RH-022 üç yönetici GET işlemi ekler. Sözleşme 51 ürün işlemi, 53 istemci işlemi ve 56 OpenAPI işlemini içerir. [API ve izin matrisi](DATABASE_OBSERVATORY.md#izinler-ve-veri-akışı)

RH-023 yedi korumalı işlem ekler. Mevcut audit okumasının filtre ve çıktı enum’ları genişledi. Güncel envanter 58 ürün, 60 istemci ve 63 OpenAPI işlemidir. [Yönetim API’si](ADMINISTRATION.md#api)
