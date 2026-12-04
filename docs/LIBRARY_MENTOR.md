# RH-020 · Araştırma Kütüphanesi ve Danışman Merkezi

RH-020 **VERIFIED**. Bulut kabulü iki sürümlü PostgreSQL akışını, kimlik doğrulamalı HTTP sözleşmesini ve Araştırma Kütüphanesi ile Mentor Merkezi’ni gerçek Chromium üzerinde doğruladı. Bağımsız Windows kabulü doğrulandı; kapanış CI yayın kapısıdır ve RH-024 bütünleşik kabulü açık. [Windows kanıtı](evidence/RH-020/windows/README.md) [Yol haritası](../ROADMAP.md) · [Bulut kabulü](evidence/RH-020.md) · [Aşama kanıtları](evidence/RH-020/progress.md)

## L1 komutları

| Yerel yordam | Girdiler | Çıktılar |
|---|---|---|
| `sp_create_research_resource` | Proje kimliği, başlık, DOI, URL, not | Kaynak kimliği ve ilk düzenleme sürümü `1` |
| `sp_edit_research_resource` | Proje kimliği, kaynak kimliği, beklenen sürüm, başlık, URL, not | Yeni düzenleme sürümü |

Çağrı, mevcut işlem yerel aktör bağlamında `rh_app` tarafından yapılır. Her iki yordam `READ COMMITTED` kullanır. Hesap etkin olmalı, proje `active` durumda bulunmalı ve aktör, bitiş tarihi olmayan `leader` üyeliğine sahip olmalıdır. Var olan ekip kilit sırası fırsat → proje olarak korunur. Hesap ve liderlik kilit beklemesinin ardından tekrar denetlenir. Düzenleme, kaynak satırını da kilitler ve beklenen sürümü güncel değerle karşılaştırır. Başarılı düzenleme sürümü bir artırır. `NULL` URL veya not, ilgili alanı kaldırır.

Oluşturucu işlem aktöründen gelir. Kaynak kimliği, proje kimliği, oluşturucu ve ilk DOI değeri saklanır. Bu kapsam, URL ile açılmış kaynağın boş DOI değerini de korur. Aynı projede `lower(btrim(doi))` tekildir. Farklı projelerde aynı DOI kullanılabilir. DOI metni saklanırken harf biçimi ve çevre boşlukları korunur.

DOI, URL veya ikisi birlikte kullanılabilir. URL için açık `http://` veya `https://` şeması ve bir ana makine gerekir. DNS adları ASCII veya Punycode biçiminde, IPv6 adresleri köşeli ayraçla kullanılabilir. Komutlar URL kullanıcı bilgisi, kontrol karakterleri, ters eğik çizgi ve kodlanmış otorite ayraçlarını reddeder. DOI boş olamaz veya kontrol karakteri içeremez. Geçiş mevcut kaynak içeriğini korur. Yeni düzenleme sonucu güncel konum kurallarını karşılamalıdır. Eski bir geçersiz URL, aynı düzenlemede geçerli bir URL ile değiştirilebilir veya DOI varsa kaldırılabilir.

## L1 yetki ve audit

`rh_command` LOGIN ve BYPASSRLS yetkisi olmayan yordam sahibidir. FORCE RLS etkin kalır. Kaynakta yalnız komutun kullandığı sütunlara iç izinler verilir. `rh_app` için doğrudan INSERT, UPDATE ve DELETE kapalıdır. Yordamlar aktör, oluşturucu veya DOI değişikliği için düzenleme parametresi kabul etmez.

`research_resource_created` ve `research_resource_edited` olayları kaynak türünü, kaynak kimliğini, aktörü ve zamanı içerir. `new_data` yalnız `project_id` ve `edit_version` içerir, `old_data` boştur. Başlık, DOI, URL ve not olay gövdesine girmez. Kaynak ile audit çağıranın aynı işleminde commit veya rollback olur. Önceki beş iş denetim sözleşmesi ve RH-019 rıza geçmişi korunur.

| SQLSTATE | Durum |
|---|---|
| `42501` | Aktör, proje veya kaynak kapsamı uygun değil |
| `22023` | Geçersiz başlık, konum veya beklenen sürüm |
| `23505` | Aynı proje içinde normalize DOI çakışması |
| `P2001` | `rh020_stale_resource` eski sürüm, `rh020_resource_identity` değişmez kimlik yazımı |
| `23514` | `rh020_resource_audit` geçersiz audit olayı |

İleri geçiş `0026_team_builder_context` üzerine `0027_library_resource_commands` revizyonunu ekler. Mevcut kaynaklar sürüm `1` ile açılır. Düzenleme sayacı iş verisi parmak izinin dışında kalır. L1 audit geçmişi oluşmuş veritabanında geriye geçiş reddedilir.

## L2 danışman komutları

| PostgreSQL imzası (IN parametreleri) | Çıktı | Olay |
|---|---|---|
| `sp_schedule_mentor_session(bigint, timestamptz)` | `session_id bigint`, `session_version bigint` | `mentor_session_scheduled` |
| `sp_reschedule_mentor_session(bigint, bigint, bigint, timestamptz)` | `session_version bigint` | `mentor_session_rescheduled` |
| `sp_complete_mentor_session(bigint, bigint, bigint, text)` | `session_version bigint` | `mentor_session_completed` |
| `sp_cancel_mentor_session(bigint, bigint, bigint)` | `session_version bigint` | `mentor_session_cancelled` |

İlk girdi proje kimliğidir. Mevcut oturumu değiştiren yordamlar sırasıyla oturum kimliğini ve pozitif beklenen sürümü alır. Zaman girdisi sonlu `timestamptz` olmalıdır. Tamamlama sırasında geri bildirim `NULL` veya en çok 4000 karakter olabilir. Yeni görüşme `scheduled` başlar. Yalnız bu durumdaki görüşmeler yeniden planlanabilir, tamamlanabilir veya iptal edilebilir. Tamamlama ve iptal tarih, proje, oturum ve danışman kimliklerini korur.

`rh_app` içindeki işlem aktörünün hesabı etkin, sistem rolü `advisor` ve hedef projedeki ataması güncel olmalıdır. `advisor_id` aktörden türetilir. RH-004 proje kilidi, atama sonlandırma ile oturum yazımlarını serileştirir. Komut, kilitten sonra hesabı, rolü ve atamayı yeniden doğrular. Beklenen sürüm ve `scheduled` durumu yazım koşuludur. Açık planlanmış görüşme kaldığında atama sonlandırma commit aşamasında reddedilir. `v_mentor_workload` iş yükünün kanonik kaynağıdır.

| SQLSTATE | Durum |
|---|---|
| `42501` | Etkin danışman, atama veya oturum kapsamı yok, ya da tamamlanmış geri bildirim projesi yetkisiz |
| `22023` | Sürüm, zaman veya geri bildirim uzunluğu geçersiz |
| `P2001` | `rh020_stale_mentor_session` eski sürüm, `ri_mentor_sessions_transition` terminal durum, `ri_mentor_sessions_active_advisor` çözümlenmemiş atama |
| `23514` | `rh020_mentor_audit` geçersiz danışman audit olayı |

## L2 geri bildirim ve denetim

`fn_completed_mentor_feedback(bigint)`, tek proje için `session_id`, `scheduled_at` ve `feedback` döndürür. Tamamlanmış oturumlarla sınırlıdır. Etkin proje üyesi, atanmış etkin danışman veya projeye bağlı fırsatın koordinatörü mevcut `work` kapsamıyla sorgulayabilir. Yetkisiz proje `42501` döndürür. Danışman, sonraki yazım için `session_version` değerini mevcut `mentor_sessions` RLS kuralı kapsamında kendi oturumlarından okuyabilir. Planlanmış ve iptal edilen eski kayıtların geri bildirimi proje sorgusunda görünmez.

Yazım yordamlarının sahibi `rh_command`, geri bildirim işlevinin sahibi `rh_report` rolüdür. İkisi de sabit arama yolu ve FORCE RLS altında çalışır. `rh_app` çağrıları yapabilir. Ham INSERT, UPDATE ve DELETE, rol yükseltme ve kimlik bilgisi okuyucusunun yordam çalıştırması kapalıdır.

Her olay kaynak türü `mentor_session`, oturum kimliği, aktör ve sunucu yazım zamanını içerir. `new_data` yalnız `project_id`, `status` ve `session_version` içerir. Denetleyici aktörü, oturumu, eyleme uygun son durumu, sürümü ve kaydın yazım zamanını doğrular. Geri bildirim ve özel notlar audit’e yazılmaz. Eski iş olayları ve L1 olayları kendi doğrulayıcılarından geçer. Bilinmeyen eylemler reddedilir.

`0028_mentor_session_commands`, `0027_library_resource_commands` üzerine eklenir. Mevcut oturumlar `session_version = 1` ve `changed_at = NULL` ile açılır. Her yazımda veritabanı sürümü ve audit zamanını yönetir. Bu teknik alanlar seed parmak izine katılmaz. Danışman audit geçmişi oluşmuşsa geriye geçiş reddedilir.

## L3.1 kimlik doğrulamalı kütüphane API’si

Tüm yollar `/api/v1` altındadır ve Bearer oturumu gerektirir.

| Yöntem ve yol | Sözleşme |
|---|---|
| GET `/projects/{project_id}/library-resources` | Başlık ve DOI araması, artan kaynak kimliği, sınırlı sayfalama, kaynak başına `edit_version` ve proje için `can_write` |
| POST `/projects/{project_id}/resources` | Başlık, DOI, URL ve not alır. `201` ile kaynak kimliği ve sürümü döndürür. |
| PATCH `/projects/{project_id}/resources/{resource_id}` | Beklenen sürüm, başlık, URL ve not alır. `200` ile yeni sürümü döndürür. DOI korunur. |

Kimlik ve sürüm değerleri pozitif ondalık metindir. Başlık, DOI, URL ve not sınırları sırasıyla 300, 512, 2048 ve 4000 karakterdir. Düzenlemede eksik veya `null` URL ve not ilgili alanı temizler. Yazımlar L1 yordamlarını çağırır. DOI çakışması ve eski sürüm `409` döndürür. `0029_library_version_read` yalnız `edit_version` okuma iznini mevcut RLS kapsamına ekler. Eski `GET /projects/{project_id}/resources` ve ortak yanıt şemaları korunur.

## L3.2 kimlik doğrulamalı danışman API’si

| Yöntem ve yol (`/api/v1` altında) | Sözleşme |
|---|---|
| GET `/mentor/assigned-projects` | Aktif danışmanın güncel atamalarındaki proje kimliği, başlık ve durum |
| GET `/mentor/managed-sessions` | Kendi oturumları, `session_version` ve `all` / `upcoming` filtresi |
| POST `/projects/{project_id}/mentor-sessions` | Planlanan zaman, `201`, oturum kimliği ve sürümü |
| PATCH `/projects/{project_id}/mentor-sessions/{session_id}/reschedule` | Beklenen sürüm, yeni zaman, `200` ve yeni sürüm |
| POST `/projects/{project_id}/mentor-sessions/{session_id}/complete` | Beklenen sürüm, isteğe bağlı 4000 karakterlik geri bildirim, `200` ve yeni sürüm |
| POST `/projects/{project_id}/mentor-sessions/{session_id}/cancel` | Beklenen sürüm, `200` ve yeni sürüm |
| GET `/projects/{project_id}/mentor-feedback` | Sayfalı tamamlanmış geri bildirim. Satırda yalnız `session_id`, `scheduled_at`, `feedback`. |

Zaman girdileri açık saat dilimi içeren RFC 3339 biçimindedir. L2’nin atama ve proje kuralları geçerlidir. Sayfalama varsayılan 25, en çok 100 satırdır. Yetkisiz geri bildirim okuması `404`, kapsam dışı yazım `403`, eski sürüm ve terminal yazımı `409` döndürür. Mevcut danışman listesi ve kanonik iş yükü sözleşmeleri korunur.

## L3.3 sözleşme ve kısıtlı başlangıç

`0030_library_runtime_contract` sürümlü kaynak okuma izninin güncel kısıtlı başlangıç için zorunlu olduğunu PostgreSQL katalog açıklamasında işaretler. Başlangıç, kurulu her RH-020 yordamının imzasını, sahibini, `SECURITY DEFINER` özelliğini, sabit arama yolunu, satır güvenliğini ve yürütme izinlerini doğrular. Hem `rh_app` hem de `rh_credential_reader` için ham yazım izinlerini reddeder. Eski revizyonların kendi rutin ve izin sözleşmeleri geçerliliğini korur. L3 HTTP doğrulaması yeni revizyonu kullanır.

Altı yeni yazım 64 KiB istek sınırını ve mevcut işlem yerel aktör bağını kullanır. İşlem başarı yanıtı doğrulandıktan sonra commit edilir ve otomatik tekrar yapılmaz. Eski yönetici audit uç noktası beş RH-013 olay tipini sunmaya devam eder. Yeni audit olayları PostgreSQL’de atomik olarak saklanır. [OpenAPI](evidence/RH-020/openapi.json) · [İşlem envanteri](evidence/RH-020/endpoint-inventory.json)

## L4.1 kütüphane okumaları

`/library`, oturumun erişebildiği projeleri listeler. `/library/:projectId` yetkili proje bağlamını ve kaynaklarını açar. Başlık veya DOI araması sunucuda çalışır. Her iki liste sunucunun `next_offset` değerini kullanır. Kaynak özeti yalnız ekranda gösterilen sayfayı sayar. Kimlikler ve sürümler metin olarak korunur.

## L4.2 kütüphane yazımları

Ekleme ve düzenleme, mevcut koleksiyon yanıtındaki `can_write` değerine bağlıdır. Yetki bilgisi eskidiğinde veya yenilenirken yazma düğmeleri kapanır. Gönderim hemen öncesinde izin sunucudan tekrar okunur. Başlık, DOI, bağlantı ve not sınırları HTTP sözleşmesiyle aynıdır. Düzenlemede DOI salt okunur. Kaynak kimliği ve beklenen sürüm ondalık metin olarak aktarılır.

Bir düzenleme çakıştığında taslak korunur. Kayıt geçerli aramada bulunamazsa en fazla üç ek sayfada kimliğiyle aranır. Yeni sürüm ancak kullanıcı güncel kaydı incelediğini onaylarsa kullanılır. Onaylanmış yazım sonucu, listenin yenilenme sonucu ve belirsiz yazım sonucu ayrı gösterilir. Yeniden okuma kaynak kimliği ve sürümünü karşılaştırır. Filtre dışında kalan kayda erişmek için arama ve sayfa sıfırlanabilir. Bağlantı kesintisi yazımın tekrar gönderilmesine yol açmaz.

Notlar ve başlıklar düz metindir. Geçerli DOI bağlantıları `doi.org` alanına gider. Yalnız doğrulanmış HTTP(S) kaynak bağlantıları açılabilir. Özel notlar oturum kapsamındaki sorgu önbelleğinde ve açık formun belleğinde kalır. [Arayüz test kanıtı](evidence/RH-020/progress.md)

## L5.1 Mentor Merkezi okumaları

`/mentors`, danışmanın güncel proje atamalarını ve kendi görüşmelerini ayrı koleksiyonlardan okur. Atama seçicisi yetkili sayfanın projelerini sunar. Görüşme filtresi `upcoming` veya `all` değerini sunucuya gönderir. İş yükü kartları kanonik API sayaçlarını kullanır. Danışman kendi satırını, koordinatör yetkili kapsamındaki danışman satırlarını görür.

`/mentors/:projectId`, yetkili proje bağlamında yalnız tamamlanmış görüşmelerin geri bildirimini düz metin olarak sunar. İki rota oturum gerektirir. Atama, görüşme, proje ve geri bildirim sayfaları sunucu ofsetlerini kullanır. Kimlikler ve sürümler ondalık metin olarak korunur. [L5.1 arayüz kanıtı](evidence/RH-020/progress.md)

## L5.2 Mentor Merkezi yazımları

Planlama güncel danışman atamasından seçilen projeyi kullanır. Yeniden planlama, tamamlama ve iptal yalnız danışmanın kendi planlanmış görüşmelerinde açılır. Her gönderimden önce atama ve görüşme kapsamı sunucudan tekrar denetlenir. Arama atamalar ve tüm görüşmeler için en fazla dörder sayfa okur. Yaklaşan filtresindeki bir görüşme için önce gösterilen sayfa kontrol edilir. Sayfa sınırında kimlik ve yetki doğrulanamazsa yazım gönderilmez. PostgreSQL yordamları nihai yetki ve eşzamanlılık denetimini yapar.

Tarih alanı `Europe/Istanbul` yerel saatini RFC 3339 UTC biçimine çevirir. Geçersiz ve birden fazla ana karşılık gelen tarihler reddedilir. Tamamlama ve iptal açık onay gerektirir. Tamamlama, boş veya en çok 4000 karakter geri bildirim kabul eder. Formda yetkili proje katılımcılarının tamamlanmış geri bildirimi görebileceği belirtilir.

Görüşme kimliği ve form açılırken görülen sürüm ondalık metin olarak korunur. Çakışmada taslak kalır. Yeni sürüm ancak kullanıcı güncel planlanmış kaydı incelediğini onayladığında kullanılır. Tamamlanmış veya iptal edilmiş görüşmeler terminaldir. Kapsam kaybı formu kapatır, ilgili görüşmeleri gizler ve yetkili sorguları yeniler.

Başarı yanıtından sonra yönetilen görüşmeler, kanonik iş yükü ve ilgili proje geri bildirimi sunucudan yeniden okunur. Görüşme kimliği ile dönen sürüm birlikte karşılaştırılır. Yaklaşan aralığının dışında kalan görüşme için tüm görüşmelere geçilebilir. Sunucu onayı, liste yenileme hatası ve kayıp yazım yanıtı ayrı gösterilir. Kayıp yazım yanıtında kontrol yalnız okuma yapar. Aynı tarih veya daha yüksek sürüm yazımın bu istemciden geldiğini kanıtlamaz. Taslaklar açık formun belleğinde kalır. [L5.2 arayüz kanıtı](evidence/RH-020/progress.md)

## Kapsam sınırları

Kaynak silme ve DOI değiştirme için ürün komutu bulunmaz. Takvim rezervasyonu ve danışman atama yönetimi ayrı iş akışlarıdır. Yönetici audit API’si özgün beş iş olayını sunar. Sayfalama sınırında güncel yetki doğrulanamazsa yazım engellenir. Yanıtı kaybolan yazımın hangi istemciye ait olduğu belirsiz kalabilir. Odaklı axe ve klavye kontrolleri tam erişilebilirlik sertifikasyonu kapsamına girmez.
