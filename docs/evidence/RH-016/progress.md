# RH-016 · Kontrol noktaları

## A · Sözleşme ve iş akışı

`main` `acf483a1ea71dbf6534bbd62ebd003ac3b7011d5`. RH-015 PR #28 ve #29 tabanda. Önceki 335 test envanteri devralındı. [Başarılı taban CI](https://github.com/luciusarch/ResearchHub/actions/runs/46911989057)

Yayımlanan fırsatlar sunucunun aktif fırsat görünümünden okunur. Açılış ve koşul metni ile saklanan durum bu projeksiyonda NULL. Sahip kapsamı ilgili koordinatörün RLS satırlarıyla sınırlı. Arama başlık ve düzenleyen, kategori ayrı kesin eşleşme. Gönderim yalnız proje kimliğiyle mevcut `sp_submit_application` çağrısına gider. Etkin lider, bağlı fırsat, sunucu saati ve kapasite veritabanında doğrulanır. [API](../../CORE_API.md) · [Yordam](../../STORED_PROCEDURES.md) · [Yetki](../../AUTHORIZATION.md)

Planlanan tarayıcı deneyi kısıtlı LOGIN, yalıtılmış sentetik ilişkiler, ayrı commit gözlemi ve gerçek 201, mükerrer, kapanış ve yetki reddi kanıtı kullanır. İstemci sonucun belirsiz olduğu yazımlarda yetkili okuma ile mutabakat sağlar.

## B · Fırsat Merkezi

Yayımlanan ve koordinatörün sahip olduğu kapsamlar ayrıldı. Başlık/düzenleyen araması, kesin kategori alanı ve 12 satırlık ofset sayfalama sunucuya bağlı. Ayrıntılar kanonik kimliği denetliyor. Yayın kapsamındaki NULL alanlar için açıklama var. TypeScript denetimi geçti. Başvuru adımları C’de.

## C · Başvuru ve kayıt takibi

Aday projeler eşleşen bağlı fırsat ve planlanan/aktif durumla sunulur. Seçimde etkin üyelik sayfası ve projeye filtrelenmiş başvuru okunur. Onaydan sonra güncel proje, üyelik ve mevcut başvuru tekrar denetlenir. Yazım yalnız ilgili proje kimliği ve boş nesneyle yapılır. 201 sonrası gerçek kayıt okunur. Başvuru listesi, durum ve proje filtresi, ayrıntı ve korunmuş kimlik geri dönüşü uygulandı. TypeScript denetimi geçti.

## D · İstemci güvenliği ve regresyon

11 yeni Vitest, önceki 57 testle birlikte geçti. Gerçek sözleşmeye sadık taklitlerle güncel liderlik, sayfalama sınırı, filtre sıfırlama, bigint, yetki reddi, mevcut başvuru, çift tıklama, 201 sonrası okunamayan ayrıntı, 409, kayıp yanıt mutabakatı ve eski oturum cevabı sınandı. TypeScript ve Vite başarılı. E’nin ilk tarayıcı denemesinde ortak sentetik üyelik ve uygulamanın normal giriş sınırı testleri etkiledi. İzolasyon düzeltmesi E’de.
