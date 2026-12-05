# RH-023 · Aşama kaydı

G1 tabanı f841d5027d2fa349616634b1c9be25de84e93c1f. RH-022 akademik kapanışından sonraki Main CI başarılı. [Yetki matrisi](../../ADMINISTRATION.md)

G2/G3, 0032 migration'ı, PostgreSQL definer komutları ve gerçek restricted HTTP testlerini kapsar. İlk odaklı koşuda startup ACL sorgusu, credential reader'ın public şemasında ad çözümlemeye çalıştı. OID temelli katalog denetimine geçildi. Tek rol testi, çift rollü koordinatör fixture'ı seçtiğinde yanlış önkoşulla başarısız oldu. Tek rollü sentetik hesap kullanıldı. İlk tam backend koşusunda eski SQL nesnesi envanteri yeni nesneleri içermiyordu. Yeni yordam ve audit tetikleyicisi açık beklentilere eklendi. Önceki nesne ve geri alma denetimleri korundu.

G4/G5, gerçek rol, hesap, oturum ve parola işlemlerini tarayıcıda sınar. İlk Chromium denemesinde rol görünümü seçicisi ayrıntı bölümüne daraltıldı. Rol ekleme ve audit SQL sorguları ilk denemede doğru değerleri verdi. App Vitest senaryosundaki eski Yönetim başlığı, gerçek Yönetim Merkezi ve hesap özeti beklentisine güncellendi. Başarı kayıtlarında parola sözcüğü içeren yeni senaryo başlığı güvenli kayıt filtresine takıldı ve başlık credential rotation olarak güncellendi.

Tarihsel RH-014 admin kabuğu testindeki planlanan modül beklentisi, aynı test kimliği ile canlı yönetim özeti denetimine geçirildi.

G6, 636 benzersiz test ve dokuz tarayıcı doğrulayıcısıyla tamamlandı. Eski RH-021 ve RH-022 Windows arşivleri doğrulayıcılarla tekrar okundu. RH-022’nin 273 arşiv blob’u ve 480 senaryosu korundu. [Bulut kabulü](../RH-023.md)

CI düzeltmesi: PR CI'ında `tsc --noEmit`, `administration.spec.ts` giriş yardımcısının birleşik dönüş tipini `headers` için reddetti (TS2322, dört satır). Hata yerelde yeniden üretildi. Açık `Promise<Record<string, string>>` dönüş tipi `6dda1eb3c62a195976438c82fdfa31b4f01e7583` ile eklendi. Yerel Windows doğrulamasında typecheck, 173 Vitest, 35 Node, üretim derlemesi, sözleşme denetimi, izole PostgreSQL üzerinde 16 odaklı yönetim backend testi ve beş RH-023 Chromium senaryosu geçti. Windows çalıştırıcısı `4312d4315c8106b953a7764066980cfd1ad03e98` ile yeni kabul commit'ine sabitlendi. PR #45 CI (`47511470967`) ve birleşim (`9207fede476ddd2207f09d72a9954aef800faffa`) sonrası Main CI (`47512323705`) başarıyla tamamlandı.

## Bağımsız Windows doğrulaması

`6dda1eb3c62a195976438c82fdfa31b4f01e7583` üzerinde bağımsız Windows PowerShell 5.1 kabulü (`2026-12-05`) tamamlandı: 129 arşiv dosyası, 128/128 manifest girdisi, 91/91 PNG, 111 mevcut test tekrarı (18 Gözlemevi backend, 16 Yönetim backend, 35 Node, 42 Chromium) ve 391 gözlem karşılaştırması (385 birebir, 6 beklenen ortam farkı, 0 açıklanamayan fark, 29/29 RH-023 birebir) doğrulandı. Akademik kapanış, PR birleşimi ve başarılı son Main CI sonrasında kesinleşir. [Windows kanıtı](windows/README.md) · [Karşılaştırma](windows/comparison.md)
