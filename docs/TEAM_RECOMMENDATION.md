# RH-019 · Açıklanabilir ekip önerisi

Paket A, açık rıza, dar aday kapsamı ve PostgreSQL skorlama sözleşmesini tanımlar. HTTP işlemleri ve Team Builder ekranı Paket B kapsamındadır. RH-019’un yol haritasındaki RH-024 bağımlılığı bütünleşik kabul için korunur. Veritabanı paketi RH-004 bütünlüğü, RH-009 satır yetkisi, RH-010 audit ve RH-012 işlem kimliği üzerinde erken uygulanır. [ADR-007](architecture/ADR-007.md) · [Yol haritası](../ROADMAP.md)

## Açık rıza

`recommendation_profiles` satırı tek başına katılım yetkisi sağlamaz. Kayıt, oturum, rol, beceri ve seed katılım başlatmaz. Önceki satırlara varsayılan NULL olan üç alan eklenir.

| Alan | Anlam |
|---|---|
| `consent_granted_at timestamptz` | Son açık rıza verildiğinde veritabanının kaydettiği an. |
| `consent_withdrawn_at timestamptz` | O rızanın varsa geri çekilme anı. |
| `consent_version integer` | Açık rıza metninin sürümü. Geçerli sürüm 1. |

Hiç rıza verilmediyse üçü NULL. Diğer geçerli durumda veriliş sonlu, sürüm pozitif ve geri çekilme ya NULL ya da verilişten önce olmayan sonlu bir andır. Güncel rıza için sürüm 1, veriliş dolu ve geri çekilme NULL olmalıdır. Eski sürüm gelecekte yeni metne otomatik taşınmaz. Rızalı kullanıcı düzenleme sırasında katılım durumunu korur. Geri çekmiş kullanıcı düzenleme sonrası kapsam dışında kalır.

| Kısıtlı SQL giriş noktası | Sonuç |
|---|---|
| `rh_team.grant_recommendation_consent(integer) → boolean` | Yalnız güncel sürüm açıkça gönderildiğinde etkinleştirir. Aynı etkin sürümün tekrarı `false`, yeni rıza ve açık regrant `true`. Geçersiz sürüm, NULL dahil, `22023`. |
| `rh_team.update_recommendation_preferences(numeric,text,integer) → void` | Kendi üç beyan alanını oluşturur veya değiştirir. NULL, eksik sinyaldir. Rıza sütunlarını korur. Geçersiz sayılar profil CHECK kuralıyla reddedilir. |
| `rh_team.withdraw_recommendation_consent() → boolean` | Açık olan son rızayı geri çeker. Tekrar veya rıza yokluğunda `false`. |

Bu komutlar READ COMMITTED ve mevcut işlem-yerel doğrulanmış etkin öğrenci kimliğini ister. Kullanıcı kimliği ve karar zamanı SQL parametresi değildir. Aynı profil üzerindeki değişiklikler satır kilidiyle sıralanır. Rıza yokken geri çekme bir kayıt üretmez. Var olmayan profil ile eşzamanlı ilk rıza, geri çekme onu göremediyse önce geri çekme sonra rıza sırasına eşdeğerdir. Tekrar rıza verildiğinde profil son dönemi yansıtır ve önceki olaylar kalır.

`rh_private.recommendation_consent_events` dar bir ekleme geçmişidir. Alanları olay kimliği, öğrenci kimliği, `granted|withdrawn`, sürüm ve andır. Rıza ile olay aynı işlemde commit veya rollback olur. Tercih, iletişim, beceri veya JSON saklanmaz. Bu sahiplik sınırı RH-010’un beş audit sözleşmesini, tetikleyicilerini ve mevcut yönetici metadata görünümünü korur. Operasyonel geçmiş tablosu ürün alan tablosu sayılmaz. Rıza geçmişi veya profil rıza durumu bulunan veritabanında yaşam döngüsü revizyonundan geriye geçiş güvenli biçimde durur. Geçmiş korunur. Boş rıza durumunda geri alma ve yeniden yükseltme geçici DB’de sınanır.

Geri çekme sonraki yetkili anlık görüntüden itibaren öneri keşfini durdurur. Daha önce başlatılan veya teslim edilen sonuçlar kendi okuma anına aittir. Saklanan tercih ve işlem geçmişinin silinmesi ayrı hesap yaşam döngüsüdür.

## Keşif ve aday kapsamı

Keşif yalnız hedef etkin projenin etkin lideri olan doğrulanmış etkin öğrenciye açıktır. Projede boş yer gerekir. Kapasite, bağlı fırsatın `max_team_size` değeri veya bağımsız projenin `independent_team_limit` değeridir. Üyelik sayımında `ended_at IS NULL` kullanılır.

Aday etkindir, öğrenci rolü vardır, güncel açık rızalıdır, çağıran aktör değildir, hedefin etkin üyesi değildir ve tüm projelerde bitişi kaydedilmemiş üçten az üyeliğe sahiptir. Önceki bitmiş üyelik bu sayıya girmez. Yönetici, koordinatör veya danışman rolü kendi başına keşif vermez. Gerek doğrudan puan gerek sıralama aynı aday ve proje yetkisini kullanır.

`rh_recommend` kısıtlı NOLOGIN sahip rolüdür. Ham iletişim, parola ve genel profil sorgularına uygulama erişimi açılmaz. İç kapsam yardımcıları `rh_private` altında kalır. `rh_team` yalnız kimlikten türetilen rıza komutlarını ve kamuya açık kanonik SQL imzalarıyla aynı kapsamı denetleyen dar projeksiyonları taşır. Credential reader bu şemaya alınmaz. SECURITY DEFINER rutinleri güvenilir `search_path = pg_catalog, pg_temp`, tam nitelikli ilişkiler, FORCE RLS ve `row_security=on` ile çalışır. PUBLIC yürütmesi kapalıdır.

## ADR-007 puanlama sözleşmesi

| SQL imzası | Dönüş |
|---|---|
| `public.fn_calculate_team_compatibility(bigint,bigint)` | Tek uygun adayın ağırlıklı dört bileşeni, `total_score`, toplam açık, kapatılan yuva sayısı ve eşleşen beceriler. NULL, erişilemeyen ve uygun olmayan kimlikler sıfır satır döndürür. Tek değerli üst sorguda sonuç SQL NULL’dır. |
| `public.fn_recommend_team_members(bigint,integer)` | Yetkili `user_id`, `total_score` ve aynı hesaptan gelen açıklama. NULL dahil 1–50 dışında limit `22023`. Geçerli limit ile NULL veya yetkisiz proje boş. |

Beceri açığı required_count eksi eşiği karşılayan mevcut etkin üyedir ve sıfırın altına inmez. Aday her beceride en çok bir açık yuva kapatır. Kapsam, kapanan yuva sayısının toplam açığa oranıdır. Toplam açık sıfırsa kapsam sıfırdır. Kullanılabilirlik min(saat/10, 1), deneyim min(adet/5, 1). İlgi yalnız bağlı fırsat kategorisi tam olarak eşleşiyorsa 1. Boş sinyal ve bağımsız proje ilgisi 0.

Toplam = 100 × (0,55 × kapsam + 0,20 × kullanılabilirlik + 0,15 × ilgi + 0,10 × deneyim). PostgreSQL numeric katkılar yuvarlanmamış ifadelerden hesaplanır. Dönüşte katkı ve toplam ayrı ayrı iki haneye yuvarlanır. Gösterilen katkıların toplamı bu nedenle son hanede farklı olabilir. Açıklama yalnız açık ve eşik üstü becerilerin kimliğini, etiketini ve kalan yuvasını beceri kimliği sırasında içerir. Ham aday beyanı ve beceri seviyesi yayınlanmaz. Sıra dönen `total_score DESC, user_id ASC`, limit kapsam ve puanlamadan sonradır.

Bağımsız kontrol örneği dört açık yuva, üç eşleşme, sekiz saat, kategori eşleşmesi ve üç deneyim için 41,25 + 16,00 + 15,00 + 6,00 = **78,25**. Ağırlıklar ve eşikler sürümlü mühendislik varsayımlarıdır. [ADR-007](architecture/ADR-007.md) · [Kontrol noktaları](evidence/RH-019/progress.md)
