# RH-020 · Araştırma Kütüphanesi ve Danışman Merkezi

RH-020 **IN_PROGRESS**. L1, Araştırma Kütüphanesi için PostgreSQL yazım komutlarını kapsar. Danışman komutları, HTTP yazım API’leri ve arayüz sonraki aşamalardadır. Yol haritasındaki RH-024 bağımlılığı korunur. [Yol haritası](../ROADMAP.md) · [L1 kanıtı](evidence/RH-020/progress.md)

## L1 komutları

| Yerel yordam | Girdiler | Çıktılar |
|---|---|---|
| `sp_create_research_resource` | Proje kimliği, başlık, DOI, URL, not | Kaynak kimliği ve ilk düzenleme sürümü `1` |
| `sp_edit_research_resource` | Proje kimliği, kaynak kimliği, beklenen sürüm, başlık, URL, not | Yeni düzenleme sürümü |

Çağrı, mevcut işlem yerel aktör bağlamında `rh_app` tarafından yapılır. Her iki yordam `READ COMMITTED` kullanır. Hesap etkin olmalı, proje `active` durumda bulunmalı ve aktör, bitiş tarihi olmayan `leader` üyeliğine sahip olmalıdır. Var olan ekip kilit sırası fırsat → proje olarak korunur. Hesap ve liderlik kilit beklemesinin ardından tekrar denetlenir. Düzenleme, kaynak satırını da kilitler ve beklenen sürümü güncel değerle karşılaştırır. Başarılı düzenleme sürümü bir artırır. `NULL` URL veya not, ilgili alanı kaldırır.

Oluşturucu işlem aktöründen gelir. Kaynak kimliği, proje kimliği, oluşturucu ve ilk DOI değeri saklanır. Bu kapsam, URL ile açılmış kaynağın boş DOI değerini de korur. Aynı projede `lower(btrim(doi))` tekildir. Farklı projelerde aynı DOI kullanılabilir. DOI metni saklanırken harf biçimi ve çevre boşlukları korunur.

DOI, URL veya ikisi birlikte kullanılabilir. URL için açık `http://` veya `https://` şeması ve bir ana makine gerekir. DNS adları ASCII veya Punycode biçiminde, IPv6 adresleri köşeli ayraçla kullanılabilir. Komutlar URL kullanıcı bilgisi, kontrol karakterleri, ters eğik çizgi ve kodlanmış otorite ayraçlarını reddeder. DOI boş olamaz veya kontrol karakteri içeremez. Geçiş mevcut kaynak içeriğini korur. Yeni düzenleme sonucu güncel konum kurallarını karşılamalıdır. Eski bir geçersiz URL, aynı düzenlemede geçerli bir URL ile değiştirilebilir veya DOI varsa kaldırılabilir.

## Yetki ve audit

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
