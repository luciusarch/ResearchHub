# Proje durumu

RH-001 mimari kararlar, veri sözlüğü, SQL sözleşmeleri ve akademik izlenebilirlik taslaklarını kapsar. Sekiz kaynak belge incelendi ve Markdown çıkarımı tamamlandı. Bulgular kararlarla eşlendi. [Manifesto](research/MANIFEST.md) · [Araştırma denetimi](RESEARCH_AUDIT.md) · [RH-001 doğrulaması](evidence/RH-001.md)

RH-002 **VERIFIED**. Sabit imaj ve paketlerle Compose ortamı, PostgreSQL 18 bağlantısı, API sağlık uçları, Alembic başlangıç revizyonu ve React durum ekranı bulut Linux ortamında doğrulandı. GitHub Actions başarıyla tamamlandı. Proje sahibinin Windows ekran görüntülerinde kesinti, toparlanma ve Alembic kaydının kalıcılığı doğrulandı. Beş PNG arşivlendi. [Kurulum kılavuzu](DEVELOPMENT_SETUP.md) · [RH-002 doğrulaması](evidence/RH-002.md) · [Windows kanıtları](evidence/RH-002/windows/README.md)

RH-003 **VERIFIED**. 20 tabloluk şema PostgreSQL 18.6 üzerinde sınandı. Windows Docker Desktop’ta bootstrap yükseltmesi, katalog, şema testleri ve servis sağlığı doğrulandı. PR #4 başı ve birleştirme commit’i için GitHub Actions başarılı. [RH-003 doğrulaması](evidence/RH-003.md) · [Windows kanıtları](evidence/RH-003/windows/README.md) · [Akademik kabul matrisi](ACCEPTANCE_MATRIX.md) · [Yol haritası](../ROADMAP.md)

RH-004 **VERIFIED**. Proje lideri ve kapasitesi, aktif atamalar, tarihler, durum geçişleri, bütçe ve başvuru bütünlüğü PostgreSQL yazım kurallarına alındı. PostgreSQL 18.6 üzerinde 47 bütünlük testi ve mevcut 18 regresyon testi geçti. Windows’ta 54 test geçti. PR #6 ve main birleştirme commit’i için GitHub Actions başarılı. [Test kanıtı](evidence/RH-004.md) · [Bütünlük sözleşmesi](DATA_INTEGRITY.md) · [Windows kanıtı](evidence/RH-004/windows/README.md)

RH-005 **VERIFIED**. PostgreSQL 18.6 üzerinde smoke, demo ve scale profilleri, güvenli tekrar yükleme ve atomik geri alma sınandı. Windows demo manifesti 5.279 kayıt ve bulutla aynı mantıksal parmak izini gösterdi. Bulutta 84 regresyon testi, Windows’ta 19 seed testi geçti. PR #8 ve main birleştirme commit’i için GitHub Actions başarılı. [Doğrulama kaydı](evidence/RH-005.md) · [Windows kanıtı](evidence/RH-005/windows/README.md)

RH-006 **VERIFIED**. PostgreSQL 18.6 üzerinde beş prosedür, beş denetim olayı ve dokuz eşzamanlılık sonucu Windows ve bulutta doğrulandı. Bulutta 117 test, Windows’ta 33 prosedür testi geçti. PR #10 ve `main` birleştirmesinin GitHub Actions koşuları başarılı. [RH-006 kanıtı](evidence/RH-006.md) · [Windows arşivi](evidence/RH-006/windows/README.md)

RH-007 **VERIFIED**. PostgreSQL 18.6 üzerinde sekiz görünümün katalog, `fan_out`, commit ve rollback sonuçları Windows ve bulutta eşleşti. Bulutta 133 test, Windows’ta 16 görünüm testi geçti. PR #12 ve `main` birleştirmesinin GitHub Actions koşuları başarılı. [RH-007 kanıtı](evidence/RH-007.md) · [Windows arşivi](evidence/RH-007/windows/README.md)

RH-008 **VERIFIED**. PostgreSQL 18.6 üzerinde dört işlevin katalog ve 23 sonuç kaydı Windows ve bulutta eşleşti. Bulutta 153 test, Windows’ta 20 işlev testi geçti. PR #14 ve `main` birleştirmesinin GitHub Actions koşuları başarılı. Açık rıza yaşam döngüsüne bağlı iki öneri işlevi RH-019 kapsamında. [RH-008 doğrulaması](evidence/RH-008.md) · [Windows arşivi](evidence/RH-008/windows/README.md)

RH-009 **VERIFIED**. PostgreSQL 18.6 üzerinde 7 rol, 20 FORCE RLS tablosu, 68 politika, beş kısıtlı CALL ve dokuz kilit yarışı Windows ve bulutta doğrulandı. Bulutta 153 regresyon ve 32 yetki testi, Windows’ta 32 yetki testi geçti. PR #16 ve main birleştirme koşularının RH-009 adımı başarılı. AC-09, üretim maskesi, audit ve doğrulanmış API aktör bağlamı için **TESTED**. [RH-009 kanıtı](evidence/RH-009.md) · [Windows arşivi](evidence/RH-009/windows/README.md)

RH-010 **VERIFIED**. PostgreSQL 18.6 üzerinde maske ve audit katalogları, beş olay, yönetici metadata raporu ve dokuz yarışın sonuçları Windows ve bulutta eşleşti. Windows’ta 29 maske/audit ve 9 yarış testi, bulutta 214 benzersiz test geçti. PR #18 ve main CI başarılı. AC-09 **TESTED**, doğrulanmış API aktör bağlamı RH-012 kapsamında. [RH-010 kanıtı](evidence/RH-010.md) · [Özgün Windows arşivi](evidence/RH-010/windows/README.md)

RH-011 **VERIFIED**. PostgreSQL 18.6 üzerinde üç ölçek ve iki dağılım Windows ve bulutta tamamlandı. Altı veri kümesi, 240 okuma ve 12 yazma bloğu bağımsız olarak doğrulandı. `0021_performance_indexes` ile 29 zorunlu ve dört isteğe bağlı indeks katalogda eşleşti. Bulutta 226 benzersiz test, Windows’ta 12 odaklı test, PR #20 ve main CI başarılı. AC-05 **VERIFIED**. [Ölçüm raporu](PERFORMANCE_BENCHMARKS.md) · [Windows karşılaştırması](evidence/RH-011/windows-comparison.md)

RH-012 **VERIFIED**. Windows ve bulutta ayrı kısıtlı PostgreSQL LOGIN’ler, gerçek HTTP giriş, canlı hesap/rol, fiziksel bağlantı ve migration doğrulandı. Özgün Windows’ta 15 test, kapanışta CORS fixture düzeltmesiyle 16 odaklı test geçti. [Windows ve bulut kanıtı](evidence/RH-012.md)

RH-013 **VERIFIED**. 29 korumalı ürün işlemi, beş gerçek CALL, dokuz görünüm ve üç hesap işlevi kısıtlı PostgreSQL 18.6 bağlantısında doğrulandı. Windows’ta 20 odaklı test ve gerçek TCP kabulü, bulutta 262 benzersiz test geçti. Dört HTTP yarışında bir commit, bir 409 ve tek audit görüldü. PR #24 ve `main` birleşim CI’ı başarılı. AC-09 **TESTED** ve AC-10 **PLANNED**. [Ürün sözleşmesi](CORE_API.md) · [Windows ve bulut kanıtı](evidence/RH-013.md)

RH-014 **VERIFIED**. Türkçe React kabuğu ve gerçek kısıtlı Compose oturumu Windows ve bulutta doğrulandı. Özgün Windows’ta dört Playwright testi geçti. 11 yeni Node testi CRLF uyumunu ve gerçek sözleşme değişikliği reddini doğruladı. Benzersiz envanter 308. PR #26 birleşimi ve kapanış uyumluluk CI’ı başarılı. AC-09 **TESTED**, AC-10 **PLANNED**. [Kabul kanıtı](evidence/RH-014.md) · [Windows arşivi](evidence/RH-014/windows/README.md)

RH-015 **VERIFIED**. Windows ve bulutta kısıtlı PostgreSQL 18.6, FastAPI ve Chromium ile lider ve üye kapsamı, TRY/USD ve kanonik ilerleme eşleşti. Yetkili görev işlemi PostgreSQL, HTTP ve klavyeyle yenilenen panelde %25,00 → %50,00 gösterdi ve bir audit kaydı oluştu. Windows’ta 13 Node ve yedi Playwright testi geçti. Benzersiz envanter 335. Kapanış CI başarılı. AC-01–08 **VERIFIED**, AC-09 **TESTED**, AC-10 **PLANNED**. [Kabul kanıtı](evidence/RH-015.md) · [Özgün Windows arşivi](evidence/RH-015/windows/README.md) · [Kapanış CI](https://github.com/luciusarch/ResearchHub/actions/runs/46905429080)

RH-016 **TESTED**. Fırsat araması, sınırlı sayfalama ve yetkili başvuru takibi gerçek Chromium ile doğrulandı. Liderin yerel PostgreSQL yordamıyla gönderimi HTTP 201 ve birer satır/audit üretti. Mükerrer/kapalı 409, olağan üye 403. Toplam 349 benzersiz test. Windows kabulü bekleniyor. [Bulut kanıtı](evidence/RH-016.md) · [Windows komutları](evidence/RH-016-windows.md)

Açık kararlar mimari onayı, veri saklama süresini, bağımsız proje onay yetkisini, çoklu çağrı desteğini ve tavsiye eşiği kalibrasyonunu kapsar.
