# RH-022 · Windows arşiv bütünlüğü düzeltmesi

Başlangıç tabanı PR #42'nin main merge commit'i `494f8b2d1b3a3b3c0b06cc136c3d1a62cb6e9f3a`. Sonradan yazılan `9fb1e0ec5477f7b20a422c8622e857ce087a72f3` kılavuz ve betik değişikliği bu tabana cherry-pick ile alındı. Düzeltme kabul commit'i `86807d719da64066cc876e40b6cd2555335c7dee`. [Windows kılavuzu](../../RH-022-windows.md)

## Bildirilen Windows koşusu

PowerShell 5.1, akıllı kesme işareti içeren hata iletisini ayrıştıramadı. Kullanıcının geçici kopyasında akıllı kesmeler kaldırıldı ve parser başarılı oldu. Node sözleşme testleri, bağımlılık kurulumu ve derleme tamamlandı. İzole PostgreSQL koşusunda 15 test geçti, iki test başarısız oldu ve bir uyarı görüldü. Chromium aşaması başlamadı. Buradaki kayıt, kullanıcının bildirdiği sonuçların özetidir. Özgün özel Windows logları teslim edilmedi.

## Önce ve sonra

Linux'taki ayrı Git checkout'larında autocrlf `true`, `false` ve `input` olarak denendi. Düzeltme öncesi `true` koşusunda Git, özgün LF dosyalarını CRLF olarak checkout etti. RH-011 bulut özetinin bozulmuş çalışma ağacı blob'u `4d4fb8dd1ed21b8e10cb37000ffbdbe6aeff2154`, özgün blob'u `ab7709cc566306c1cf815f1a1bf89d149e52b355` idi. Gerçek PostgreSQL 18.6 ve FastAPI test istemcisi, iki özgün başarısızlığı yeniden üretti. İki istek de güvenli tanılama eklenen ikinci koşuda HTTP 503 ve `evidence_unavailable` verdi. [Checkout ve hash karşılaştırması](checkouts.txt) · [Backend karşılaştırması](backend-comparison.txt)

Düzeltmeden sonra üç checkout ayarında da arşivler özgün baytları korudu. 273 dosyanın Git blob doğrulaması, paket SHA-256 doğrulaması, iki RH-011 manifest denetimi ve `package_observatory.py --check` geçti. 480 senaryo korundu. RH-011 ağacı ve paket dosyalarının 290 Git girdisi başlangıç tabanıyla aynıdır. Mevcut deney kayıtlarında daha önce güncellenen bulut `progress.md` anlatısı, mevcut paketleme kuralı gereği ölçüm girdileri denetimine dahil edilmez.

Düzeltilmiş `autocrlf=true` checkout'unda 18 odaklı backend testi geçti. İçeriği değiştirilmiş geçerli JSON, eksik dosya ve bozuk arşivler reddedildi. Geçerli arşiv, rol iptali sonrası mevcut token ile 403, pasif kullanıcıyla 401 ve temiz plan koşulları geçti. Alembic 0031 head ve şema farkı yok. Runtime SHA-256 kontrolü aynen korundu.

## Çalıştırıcı ve loglar

Kılavuz Windows PowerShell 5.1 parser adımını içerir. Linux PowerShell 7 parser sonucu ayrı kaydedildi. UTF-8 BOM korundu ve akıllı tek ve çift tırnaklar çalıştırıcıdan çıkarıldı. Git blob ve arşiv SHA-256 doğrulaması npm ve Chromium'dan önce çalışır. [Linux parser sonucu](parser.txt)

Başarısız pytest/Playwright dosyaları yalnız izinli tanılama satırlarını yayımlar. İki yeni Node testi kesilmiş token örneği, Authorization satırı, DSN, parola ve güvenli test/HTTP tanılaması ayrımını denetler. Özgün özel koşu çıktıları geçici yerel dizinde tutuldu. İlk paralel Vitest koşusunda mevcut kütüphane rota testinin bekleme süresi doldu. Test kodu değiştirilmeden tek worker ile tam koşu tekrarlandı. Bağımsız Windows kabulü ve akademik kapanış açık.

## Son Linux regresyonu

614 benzersiz test geçti. 370 backend, 173 Vitest, 34 Node ve 37 Chromium. Önceki 611 kimlik korundu ve üç yeni kimlik eklendi. Son koşularda başarısız veya atlanan test yok. Backend bir Starlette uyarısı verdi. Demo seed ve RH-011 smoke çalıştı. Chromium sonuçlarının sekiz doğrulayıcısı geçti. [Regresyon özeti](regression.txt) · [Benzersiz test envanteri](test-inventory.json) · [Tarayıcı doğrulayıcıları](browser-validation.txt) · [Gözlemler](browser-observations.txt)
