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

## E · Chromium ve gerçek PostgreSQL kabulü

Kısıtlı Compose ortamında yedi önceki ve üç yeni test geçti. Ayrı RH-016 sentetik üyesi ilk koşuda görülen dashboard kapsam değişikliğini giderdi. İki Playwright grubu arasındaki API yeniden başlatması sürece ait giriş kotasını yalıttı. Ayrıntı gezinme vurgusu düzeltildi. Gerçek 201 sonrasında bir başvuru ve doğru aktör, varlık ve çifte ait bir audit görüldü. Mükerrer ve kapanmış çağrı 409, olağan üye 403 ve kapsam dışı ayrıntı 404. Yapay kayıp yanıtta gerçek upstream 201, bir istek, bir satır ve bir audit. 38 gözlem ve on görsel üretildi. Kısıtlı katalog, Alembic başı ve üç servis sağlığı doğrulandı.

## F · Tam regresyon ve teslim

349 benzersiz test, katalog ve 38 tarayıcı gözlemi arşivlendi. On sentetik ekran görüntüsü görsel olarak incelendi. CI mevcut tarayıcı adımlarını korur ve RH-016 kanıtları için ayrı doğrulayıcı çalıştırır. Windows tek kullanımlık çalışma ağacı ve sabit E commit’i ile paket üretir. [Bulut kabulü](../RH-016.md) · [Windows rehberi](../RH-016-windows.md)

## Windows A · Arşiv ve köken

PR #30, `121da9fe4efd31c489f0d931be9f63d43fc3db7f` olarak main’e birleşti. Uygulama kabulü `cd80cf8`, teslim `1ac3933`, boş CI tetikleyicisi `9af3f92`. İlk fark yalnız belge, kanıt ve CI. Tetikleyici ağacı ve birleşim ağacı teslim ağacıyla aynı. Uygulama CI #46937320508 ve #46938472292 ile tetikleyici CI #46938912443 başarılı. Özgün bulut koşusunda D HEAD ve çalışma ağacındaki E kaynakları kökeni korunuyor.

ZIP 668.149 bayt, SHA-256 `158ebee175eced29e4e93543b3f33e24934e5dce4659f61bd92da10199e91305`. 16 giriş toplam 715.279 bayt. CRC, girdi türleri, güvenli adlar, ayrı SHA-256, UTF-8 ve PNG boyutları doğrulandı.

## Windows B · Platform karşılaştırması ve görseller

Windows 13 Node ve 10 Chromium testi geçti. 69 işaretin 66’sı birebir, üç fark yalnız Chromium sürümü. Katalog, revizyon ve servis dosyaları bayt düzeyinde eşleşti. On PNG incelendi. Onay görselinin viewport sınırı, işlem işaretleri ve proje sahibinin ilk PowerShell oturum hatası belgelendi. [Windows ayrıntıları](windows/README.md)

## Windows C · Bayt koruması, akademik izlenebilirlik ve teslim

16 özgün dosya ZIP, çalışma ağacı, hazırlık alanı ve commit blob’larında eşleşti. `core.autocrlf=true` geçici checkout’unda özgün baytlar korundu. Belge bağlantıları, diff denetimi ve iki RH-016 tarayıcı kanıtı doğrulandı. Uygulama, birleşim ve kapanış kanıt commit’i CI kontrolleri geçtikten sonra RH-016 VERIFIED olarak kaydedildi. Benzersiz envanter 349. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED. [Kapanış PR](https://github.com/luciusarch/ResearchHub/pull/31) · [Kapanış CI](https://github.com/luciusarch/ResearchHub/actions/runs/46941152146)
