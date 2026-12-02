# RH-015 · Kontrol noktaları

## A · Taban ve sözleşme

`4a37042`, birleşen PR #26/#27 ve başarılı 46888232990 doğrulandı. Önceki benzersiz envanter 308. Eski gerçek istemci, dolu durum sözlüğünde `invalid_response` üretti. Sonlu anahtar sözlüğü üretimi ve katı çalışma zamanı eşlemesi uygulandı. 13 Node, 19 odaklı Vitest, TypeScript ve çevrimdışı drift kontrolü geçti. 31 istemci işlemi korundu. [Veri ve görsel kapsam](../../DASHBOARD.md) · [Sözleşme kanıtı](api-contract-results.txt)

## B · Canlı özet ve KPI

Oturum nesline bağlı, tembel yüklenen dashboard özetine dört KPI, yenileme, son başarılı zaman, yükleme, doğrulama ve yetki durumları bağlandı. Para birimleri ayrı. Terminal yetki sonucu eski yetkili payload yerine tanımlı durum saklar. Ön yüz regresyonu 45 Vitest ve TypeScript geçti. Ayrı PostgreSQL kümesinde mevcut 258 backend testi 213,56 sn’de geçti. [Veri kapsamı](../../DASHBOARD.md)

## C · Grafikler ve önizlemeler

Recharts proje durumları ve tahsis kullanımı, görünür kesin veri tabloları, kanonik ilerleme, yaklaşan görevler ve üç yayımlanan fırsat bağlandı. En çok on tekil proje başlığı okuması. Başarısız başlık okumaları güvenli kimlik etiketine düşer. Durum ve bütçe grafikleri animasyonsuz. Ön yüz 45 Vitest ve TypeScript geçti. Tarayıcı yerleşimi ve rol deneyleri E’de.

## D · Ön yüz sağlamlığı

57 Vitest geçti. 12 panel testinde boş ve sıfır, bağımsız hata, stale ve tarih, 403/404/401, önceki oturum yanıtı, StrictMode’da bir istek, bigint, başlık sınırı, kesin TRY/USD ve tam tüketim sınandı. Recharts ölçüsü birim testinde taklit edildi. Gerçek geometri E’de ayrı doğrulanacak.

## E · Kısıtlı tarayıcı ve canlı değişim

Dört RH-014 ve üç RH-015 Chromium testi geçti. Kısıtlı bağlantılarla iki sentetik hesap, kesin TRY/USD tutarları, altı genişlik ve taklit 503 sonrası gerçek 200 doğrulandı. `sp_update_task_status` commit’i sonrası DB, HTTP ve klavyeyle yenilenen arayüz %25,00 → %50,00 gösterdi. Bir audit kaydı görüldü. İlk koşularda PostgreSQL başlangıç görev durumu, CSS bildirimi ve gizli grafik odağı hataları yeniden üretildi ve düzeltildi. Axe yeniden çalıştırmada sıfır ihlal gösterdi.

## F · İnceleme, kanıt ve teslim

308 taban testi ve 27 yeni test bulutta geçti. 335 benzersiz test, çıktı türleri, erişilebilirlik incelemesi, sekiz Chromium görseli ve paket ölçümü arşivlendi. Üç sağlıklı Compose servisi, PostgreSQL 18.6 katalog sayıları ve `0022_authentication_access` doğrulandı. CI önceki tarayıcı altyapısını yeni senaryolarla paylaşır ve RH-015 gözlemlerini ayrı bir adımda denetler. [Kabul kanıtı](../RH-015.md) · [Windows tekrarı](../RH-015-windows.md)

## Windows A · Arşiv bütünlüğü ve kökeni

`main` tabanı `a1c529a7c45f917bf01d1ba0c3b9d505e6b423d7` ve PR #28 birleşimi doğrulandı. Windows kabul commit’i `e9a957d634f38de9fc07cfa2dc6b262b5c3a622f` ile uygulama teslim commit’i `c88131564b9bcecc9e95c71ed2199868ed3c1631` arasındaki değişiklikler belge, kanıt ve CI ile sınırlı. Önceki bulut koşusunun D HEAD ve E çalışma ağacı kökeni test özetinde kayıtlı. Uygulama PR ve birleşim CI koşuları başarılı. [Uygulama CI](https://github.com/luciusarch/ResearchHub/actions/runs/46894411045) · [Birleşim CI](https://github.com/luciusarch/ResearchHub/actions/runs/46896658296)

ZIP boyutu 747.263 bayt ve SHA-256 değeri `5a3b2924fd406af01517afef751cb427dd5113fc74d5cde0f97a7b9363e243ac`. 14 girdinin toplamı 784.220 bayt. CRC, bireysel SHA-256, güvenli yollar, UTF-8 ve PNG çözümleme doğrulandı. Özgün dosyalar güvenli yollarla çıkarıldı. Git nitelikleri bu dizindeki metin ve PNG baytlarını korur.

## Windows B · Karşılaştırma ve görsel inceleme

Windows’ta 13 Node testi (1068,9788 ms) ve yedi Chromium testi (16,5 sn) geçti. Bulutla 31 tarayıcı işaretinin 29’u aynı, iki fark yalnız Chromium sürümü. PostgreSQL katalog, revizyon ve servis çıktıları bayt düzeyinde aynı. Sekiz PNG senaryolarıyla eşleşti. Canlı görev değişimi, yetki farkı, para birimleri, altı genişlik, axe sınırları ve ilk Docker ağ olayı belgelenmiştir. [Windows envanteri ve inceleme](windows/README.md)

## Windows C · Bayt koruması, son doğrulama ve teslim

14 dosyada ZIP girdisi, çalışma ağacı, Git hazırlık alanı ve commit blob’u eşleşti. `core.autocrlf=true` geçici checkout’unda baytlar korundu. Belge bağlantıları, iki RH-015 tarayıcı kanıtı ve diff denetimleri geçti. Kapanış PR #29’un `0d6a858` kanıt commit’inde CI başarılı olunca RH-015 VERIFIED olarak kaydedildi. Benzersiz envanter 335, AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED. [Kapanış PR](https://github.com/luciusarch/ResearchHub/pull/29) · [Kapanış CI](https://github.com/luciusarch/ResearchHub/actions/runs/46905429080)
