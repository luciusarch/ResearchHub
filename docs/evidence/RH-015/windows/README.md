# RH-015 · Özgün Windows dashboard kanıtı

`ResearchHub-RH-015-Windows-Evidence-1b4acc25f44a.zip` arşivi **747.263 bayt**. SHA-256 `5a3b2924fd406af01517afef751cb427dd5113fc74d5cde0f97a7b9363e243ac`. 14 dosyanın toplam açılmış boyutu **784.220 bayt**. CRC, beklenen yollar ve girdi türleri denetlendi. Yinelenen ad, mutlak yol, üst dizine çıkan yol veya özel girdi bulunmadı. Güvenli çıkarımda yalnız ZIP yol ayırıcıları değiştirildi. ZIP’in kendisi sürüm kontrolüne eklenmedi.

Altı metin BOM’suz UTF-8. `api-contract-results.txt` 30 CRLF satır sonu ve 68 ANSI terminal kontrol dizisi taşıyor. Beş diğer metin LF kullanıyor. Karşılaştırmada satır sonu ve ANSI dönüşümü yalnız bellekteki kopyalarda uygulandı. Sekiz PNG özgün ölçülerinde çözümlendi. 14 ZIP girdisi, çalışma ağacı, Git hazırlık alanı ve commit blob’ları bayt bayt karşılaştırıldı. Bu dizinin Git nitelikleri CRLF, LF ve PNG baytlarını korur. Tablodaki SHA-256 değerleri özgün girdilerden hesaplandı.

| Özgün dosya | Bayt | SHA-256 | Biçim veya boyut |
|---|---:|---|---|
| [api-contract-results.txt](api-contract-results.txt) | 1798 | `ae6118ad9e13b65eb63a67c0eda11c255e208d56c004d43f1c9c88907347d525` | UTF-8 / CRLF ve ANSI |
| [browser-results.txt](browser-results.txt) | 3354 | `1b65447f837b921b0e190029eb7af3335d5a5470eed0a20efa04d16cf835667c` | UTF-8 / LF |
| [catalog.txt](catalog.txt) | 1446 | `0eaeac1a2513ae297e37f30befb8566486aa75f1a0ba2c8dd4393106cfd264ea` | UTF-8 / LF |
| [commit.txt](commit.txt) | 41 | `80b8a06e2d27974cf7f1372672eb1d3d7a48a195ce2c4c72ed34359ac854f4b0` | UTF-8 / LF |
| [revision.txt](revision.txt) | 70 | `73611ca2210cec46a048ebf2df62cf0a09ec3f1e88698e7f3499bb9749045fd9` | UTF-8 / LF |
| [screenshots/dashboard-collapsed.png](screenshots/dashboard-collapsed.png) | 87837 | `a86bf2bc919693ca7edca63666154941677d0efd776b58b751e7981197fa2a5b` | 1440 × 900 |
| [screenshots/dashboard-currency.png](screenshots/dashboard-currency.png) | 107270 | `7bcb64254ee863e2f971b09837395c093ad46909df3de9f7b025ff67a275267b` | 1440 × 900 |
| [screenshots/dashboard-desktop.png](screenshots/dashboard-desktop.png) | 149374 | `61741bd2e52e8c381fe9a4a5c26f3caeafa56cdbea99b24c39debfe6ff08d385` | 1440 × 1469 |
| [screenshots/dashboard-keyboard.png](screenshots/dashboard-keyboard.png) | 106741 | `68af9ebe61b1692533ef0e59c36efe6a3e3447e053d367b782b4ee717ce6f30a` | 1440 × 900 |
| [screenshots/dashboard-member-no-budget.png](screenshots/dashboard-member-no-budget.png) | 120370 | `c2dc57ffb4d7ae5ee1d1afacf705b5f54e4ca50b3a97db0f1208fb517592a2a1` | 1440 × 1295 |
| [screenshots/dashboard-mobile.png](screenshots/dashboard-mobile.png) | 36949 | `fd2e5358a2b15e1ddc82e6c9975707ec8fc0f8f47fd297c9b58c009b7aed4c76` | 390 × 844 |
| [screenshots/dashboard-mocked-refresh-error.png](screenshots/dashboard-mocked-refresh-error.png) | 99178 | `ee51afb536c477c88d4a66d949030224bc7a4e52323f016c8cab6c5551d5d78b` | 1440 × 900 |
| [screenshots/dashboard-tablet.png](screenshots/dashboard-tablet.png) | 69748 | `240c5bfcc7bc71d87c3a0ebe3ad98152ebb8956367ff6ad91e45e07df943aeef` | 768 × 900 |
| [services.txt](services.txt) | 44 | `326ab6542c603fd935bc9149434accec833c6c335a985f6982ab876865ae3a9a` | UTF-8 / LF |

## Commit ve CI kaynağı

Windows kabulü `e9a957d634f38de9fc07cfa2dc6b262b5c3a622f` üzerinde koştu. Uygulama teslim commit’i `c88131564b9bcecc9e95c71ed2199868ed3c1631`. İkisi arasındaki fark belge, kanıt ve CI ile sınırlı. PR #28’in birleşim commit’i ve bu kapanışın doğrulanan `main` tabanı `a1c529a7c45f917bf01d1ba0c3b9d505e6b423d7`. Birleşim ağacı uygulama teslim ağacıyla eşleşti. Özgün bulut deneyinde HEAD D (`5d0126b`) idi ve E kaynakları çalışma ağacındaydı. [Windows commit kaydı](commit.txt) · [Bulut test özeti ve kökeni](../test-summary.txt) · [Uygulama PR #28](https://github.com/luciusarch/ResearchHub/pull/28)

| GitHub Actions | Olay ve SHA | Development işi | Adımlar 22 / 23 / 24 |
|---|---|---|---|
| [46894411045](https://github.com/luciusarch/ResearchHub/actions/runs/46894411045) | PR #28 · `c881315` | `143506811739`, başarılı | Başarılı / başarılı / başarılı |
| [46896658296](https://github.com/luciusarch/ResearchHub/actions/runs/46896658296) | `main` push · `a1c529a` | `143514787380`, başarılı | Başarılı / başarılı / başarılı |
| [46905429080](https://github.com/luciusarch/ResearchHub/actions/runs/46905429080) | Kapanış PR #29 · `0d6a858` | `143546173697`, başarılı | Başarılı / başarılı / başarılı |

GitHub Actions metadata’sında üç adım sırasıyla RH-014 OpenAPI LF/CRLF ve semantik drift, RH-014 tarayıcı kabulü ve RH-015 canlı panel ile veritabanı değişimi kabulü. Arşivdeki sürüm ve sayılar Windows çalıştırıcısının özgün çıktılarından gelir.

## Sözleşme ve tarayıcı sonuçları

Windows OpenAPI işareti `RH014_API operations=31 products=29 auth=2 protected=30 drift=0`. Backend anlık görüntüsünde toplam 34 işlem var. Windows’ta özgün Node özeti **13 test, 13 geçti, 0 başarısız, 0 iptal, 0 atlandı, 0 todo**, süre **1068,9788 ms**. Geçen 11 RH-014 vakası LF’nin değişmeden kabulü, CRLF’nin baytları korunarak kabulü, alan, tip, enum, eksik işlem, işlem metadata’sı, sonda içerik ve boşluk drift’lerinin reddi, kaynak envanteri uyuşmazlığının reddi ve açık üretimde kanonik LF. İki RH-015 vakası sonlu seyrek durum sözlüğü üretimini ve sınırsız veya karışık sözlük reddini doğruladı. [Özgün sözleşme çıktısı](api-contract-results.txt)

Windows Chromium **159.0.8154.6**, **7 geçti (16,5 sn)**. Bulut Chromium **156.0.8078.79**, **7 geçti (29,0 sn)**. İki koşuda aynı sırada şu yedi senaryo başarılı oldu.

1. Lider ve üye kapsamı, kesin para birimleri, gerçek grafikler ve altı genişlik.
2. Yerel PostgreSQL prosedürüyle görev değişimi ve panelin elle yenilenmesi.
3. Taklit kesintiden sonra eski veri uyarısı ve gerçek HTTP ile toparlanma.
4. Klavyeyle giriş, öğrenci kabuğu, çıkış ve yenileme.
5. Yönetici rolü için izinli modül kabuğu.
6. Altı genişlik, mobil menü, odak dönüşü ve aynı kaynaklı sağlık aktarımı.
7. Pasifleştirilen hesabın gerçek 401 yanıtıyla özel oturumunun temizlenmesi.

| Karşılaştırma | Gözlem | Tam eşleşme |
|---|---:|---:|
| RH-015 | 16 | 15 |
| RH-014 | 15 | 14 |
| Toplam | 31 | 29 |

İki farklı satırın tek farkı Chromium sürümü. RH-015 dağılımı KPI 1, PROGRESS 1, FINANCE 1, AUTHZ 1, CHANGE 2, BROWSER 2, RESPONSIVE 6, A11Y 1 ve SECURITY 1. Süreler iki ayrı çalışma ortamını yansıtır. Benzersiz envanter 258 backend + 57 Vitest + 13 Node + 7 Playwright = **335**. Windows kanıtı bu envanterdeki 13 Node ve yedi Playwright testinin tekrarına aittir. [Windows tarayıcı çıktısı](browser-results.txt) · [Bulut tarayıcı çıktısı](../browser-results.txt) · [Bulut envanteri](../test-summary.txt)

## Yetki, finans ve görev değişimi

Lider **iki aktif proje**, **üç açık görev** ve **beş açık fırsat** gördü. Yayımlanmış fırsat önizlemesinde üç kayıt var. Üye bir proje ve bir açık görev gördü. Aynı projenin kanonik ilerlemesi iki hesapta da **1/4, %25,00**. Görev ayrıntısı görünürlüğü ile projenin yetkili tam ilerleme toplamı ayrı kapsamlardır. Üyenin görülebilir bütçe kaydı yoktu. Çıkış özel içeriği temizledi ve üye oturumuna liderin finans verisi taşınmadı.

Liderin TRY tahsisi **100,00**, onaylı gideri **57,75**, bekleyen gideri **2.000.000.000.079,98**, kalan tutarı **42,25**. USD için günlükte gözlenen bakiye **250,00**. Para birimleri ayrı gruplarda gösterildi. Bekleyen gider satırı bakiye hesabına ikinci kez uygulanmadı. Büyük bekleyen tutar sentetik bir hassasiyet sınaması. [KPI, yetki, finans ve oturum gözlemleri](browser-results.txt)

Yetkili liderin görev durum isteği `sp_update_task_status` ile commit oldu ve HTTP 200 döndü. `v_project_progress`, HTTP özeti ve React paneli **%25,00’dan %50,00’a** geçişi ölçtü. Panelin yenilenmesi klavyeyle tetiklendi. Özgün Windows işaretleri üç aşamadaki önce ve sonra değerleriyle **bir ilgili audit kaydını** içerir. Tamamlanan/uygun görevler **1/4 → 2/4**, açık görevler **3 → 2** olarak kaynak testin geçen assert’lerinde ve bulut deney kaydında doğrulanır. Açık görev sayısının 2 olması eski veri uyarısı ekranında da görülür. [Windows değişim işaretleri](browser-results.txt) · [Test kaynağı](../../../../frontend/e2e/dashboard.spec.ts) · [Bulut deney kaydı](../../RH-015.md)

Playwright özet isteğine yapay 503 enjekte etti. Panel son başarılı değeri ve zaman damgasını uyarıyla korudu. Toparlanma gerçek HTTP 200 ile doğrulandı. Bu senaryonun hata kaynağı tarayıcı enjeksiyonuydu. [Hata senaryosu çıktısı](browser-results.txt) · [Hata görseli](screenshots/dashboard-mocked-refresh-error.png)

## Erişilebilirlik ve görseller

360, 390, 768, 1024, 1280 ve 1440 px’de belge kaydırma genişliği viewport ile eşleşti ve iki grafik kabına sığdı. Para birimi seçimi klavyeyle çalıştı. Mobil menü açıldı ve Escape ile kapandı. Dashboard axe taramasında **0 ihlal**, **16 geçen kural gözlemi**, elle inceleme gerektiren `color-contrast` sonucu var. Özgün RH-014 taramalarında masaüstü giriş 20, masaüstü kabuk 23, mobil giriş 20 ve mobil menü 12 geçen kural gözlemi verdi. Dördünde de sıfır otomatik ihlal görüldü. İlk üçünde birer kontrast inceleme notu kaldı. Bu ölçüm Chromium ve otomatik axe kapsamındadır. Ekran okuyucu, diğer tarayıcı motorları ve tam WCAG değerlendirmesi ayrı doğrulama kapsamındadır. [Özgün axe ve viewport satırları](browser-results.txt)

| Görsel | Görsel inceleme |
|---|---|
| [Masaüstü](screenshots/dashboard-desktop.png) | Tam sayfada ResearchHub markası, 2/3/5 sayaçları, durum grafiği, kesin TRY tablosu, %25,00 ilerleme ve üç fırsat kartı görünür. |
| [Daraltılmış menü](screenshots/dashboard-collapsed.png) | Kenar menüsü simge düzeyine iner. Kart ve grafik yerleşimi korunur. |
| [Para birimi](screenshots/dashboard-currency.png) | USD seçimi odakta. Ayrı $250,00 bakiye görünür. |
| [Klavye](screenshots/dashboard-keyboard.png) | Yenile düğmesinin odak çerçevesi görünür. |
| [Üye](screenshots/dashboard-member-no-budget.png) | Tam sayfada bir görev, %25,00 ilerleme ve görüntülenebilir bütçe bulunmadığı bilgisi görünür. |
| [Mobil](screenshots/dashboard-mobile.png) | İki sütun KPI ve mobil menü düğmesi. Proje grafiği kartına sığar. |
| [Taklit 503](screenshots/dashboard-mocked-refresh-error.png) | Son başarılı verilerin gösterildiğini bildiren uyarı ve son güncelleme zamanı görünür. |
| [Tablet](screenshots/dashboard-tablet.png) | İki rapor kartı yan yana. Başlıklar dar alanda sarılır. |

Görsellerde kurgusal hesap adları, Türkçe etiketler ve mevcut marka görünümü tutarlı. Görsel incelemede kimlik bilgisi alanı veya açık kimlik bilgisi görülmedi. Metinler ve önerilen Git değişiklikleri JWT, Argon2 kodlaması, parola, imza anahtarı, yetkili bağlantı dizesi, özel fixture ve iletişim bilgisi örüntüleriyle tarandı. Paket yalnız özet ve PNG dosyaları içeriyor. `password_hash` katalogdaki sütun adıdır. Bu kontroller görülebilir içerik ve taranan örüntülerle sınırlı.

## PostgreSQL ve servisler

Windows ve bulut katalog, revizyon ve servis kayıtları bayt düzeyinde eşleşti. PostgreSQL **18.6**, dokuz yönetilen rol, sıfır rol üyeliği. Yalnız `rh_app` ve `rh_credential_reader` LOGIN. Yönetilen rollerde SUPERUSER, BYPASSRLS, INHERIT, CREATEDB, CREATEROLE ve REPLICATION kapalı. `rh_login.lookup_credential(text)` sahibi NOLOGIN `rh_credential_owner`. İşlev SECURITY DEFINER, sabit `search_path=pg_catalog, pg_temp` ve `row_security=on` ile çalışır. PUBLIC EXECUTE kapalı. Sahip rolünün `users` tablosunda `email`, `id`, `is_active` ve `password_hash` için devredilemez SELECT yetkisi var.

20 alan tablosunun 20’sinde FORCE RLS, 71 politika, 33 indeks, beş iş prosedürü, dokuz görünüm ve beş kanonik işlev. Alembic **`0022_authentication_access (head)`**, fark denetimi **`No new upgrade operations detected.`**. Backend, DB ve frontend sağlık çıktısında `healthy`. [Windows kataloğu](catalog.txt) · [Bulut kataloğu](../catalog.txt) · [Alembic](revision.txt) · [Servisler](services.txt)

## İlk Windows denemesi

Proje sahibinin bildirdiği sorun giderme kaydında ilk deneme tarayıcı açılmadan önce `Isolated bootstrap failed (1)` ile durdu. Tanı amaçlı frontend Docker derlemesinde `npm ci` adımı `ECONNRESET` ve `network aborted` bildirdi. Daha sonra doğrudan Docker Node imajından yapılan npm kayıt sunucusu bağlantı denemesi `PING` ve `PONG -2492ms` döndürdü. Sonraki başarılı kabul bu ZIP ile kanıtlandı. İlk hata ve tanı çıktılarının kaynağı sorun giderme kaydıdır. Arşiv başarılı koşuya aittir. Kesin ağ kök nedeni belirlenmedi. [Windows kılavuzu ve sorun giderme](../../RH-015-windows.md)
