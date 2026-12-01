# Proje durumu

RH-001 mimari kararlar, veri sözlüğü, SQL sözleşmeleri ve akademik izlenebilirlik taslaklarını kapsar. Sekiz kaynak belge incelendi ve Markdown çıkarımı tamamlandı. Bulgular kararlarla eşlendi. [Manifesto](research/MANIFEST.md) · [Araştırma denetimi](RESEARCH_AUDIT.md) · [RH-001 doğrulaması](evidence/RH-001.md)

RH-002 **VERIFIED**. Sabit imaj ve paketlerle Compose ortamı, PostgreSQL 18 bağlantısı, API sağlık uçları, Alembic başlangıç revizyonu ve React durum ekranı bulut Linux ortamında doğrulandı. GitHub Actions başarıyla tamamlandı. Proje sahibinin Windows ekran görüntülerinde kesinti, toparlanma ve Alembic kaydının kalıcılığı doğrulandı. Beş PNG arşivlendi. [Kurulum kılavuzu](DEVELOPMENT_SETUP.md) · [RH-002 doğrulaması](evidence/RH-002.md) · [Windows kanıtları](evidence/RH-002/windows/README.md)

RH-003 **VERIFIED**. 20 tabloluk şema PostgreSQL 18.6 üzerinde sınandı. Windows Docker Desktop’ta bootstrap yükseltmesi, katalog, şema testleri ve servis sağlığı doğrulandı. PR #4 başı ve birleştirme commit’i için GitHub Actions başarılı. [RH-003 doğrulaması](evidence/RH-003.md) · [Windows kanıtları](evidence/RH-003/windows/README.md) · [Akademik kabul matrisi](ACCEPTANCE_MATRIX.md) · [Yol haritası](../ROADMAP.md)

RH-004 **VERIFIED**. Proje lideri ve kapasitesi, aktif atamalar, tarihler, durum geçişleri, bütçe ve başvuru bütünlüğü PostgreSQL yazım kurallarına alındı. PostgreSQL 18.6 üzerinde 47 bütünlük testi ve mevcut 18 regresyon testi geçti. Windows’ta 54 test geçti. PR #6 ve main birleştirme commit’i için GitHub Actions başarılı. [Test kanıtı](evidence/RH-004.md) · [Bütünlük sözleşmesi](DATA_INTEGRITY.md) · [Windows kanıtı](evidence/RH-004/windows/README.md)

RH-005 **VERIFIED**. PostgreSQL 18.6 üzerinde smoke, demo ve scale profilleri, güvenli tekrar yükleme ve atomik geri alma sınandı. Windows demo manifesti 5.279 kayıt ve bulutla aynı mantıksal parmak izini gösterdi. Bulutta 84 regresyon testi, Windows’ta 19 seed testi geçti. PR #8 ve main birleştirme commit’i için GitHub Actions başarılı. [Doğrulama kaydı](evidence/RH-005.md) · [Windows kanıtı](evidence/RH-005/windows/README.md)

RH-006 **TESTED**. `0012_business_procedures` ile beş yerel PostgreSQL prosedürü kuruldu. Bulutta 33 prosedür testi, dokuz gerçek işlem yarışı ve 84 mevcut regresyon testi geçti. Windows ve GitHub Actions doğrulaması bekleniyor. [Prosedür sözleşmesi](STORED_PROCEDURES.md) · [RH-006 kanıtı](evidence/RH-006.md)

Açık kararlar mimari onayı, veri saklama süresini, bağımsız proje onay yetkisini, çoklu çağrı desteğini ve tavsiye eşiği kalibrasyonunu kapsar.
