# RH-015 · Kontrol noktaları

## A · Taban ve sözleşme

`4a37042`, birleşen PR #26/#27 ve başarılı 46888232990 doğrulandı. Önceki benzersiz envanter 308. Eski gerçek istemci, dolu durum sözlüğünde `invalid_response` üretti. Sonlu anahtar sözlüğü üretimi ve katı çalışma zamanı eşlemesi uygulandı. 13 Node, 19 odaklı Vitest, TypeScript ve çevrimdışı drift kontrolü geçti. 31 istemci işlemi korundu. [Veri ve görsel kapsam](../../DASHBOARD.md) · [Sözleşme kanıtı](api-contract-results.txt)

## B · Canlı özet ve KPI

Oturum nesline bağlı, tembel yüklenen dashboard özetine dört KPI, yenileme, son başarılı zaman, yükleme, doğrulama ve yetki durumları bağlandı. Para birimleri ayrı. Terminal yetki sonucu eski yetkili payload yerine tanımlı durum saklar. Ön yüz regresyonu 45 Vitest ve TypeScript geçti. Ayrı PostgreSQL kümesinde mevcut 258 backend testi 213,56 sn’de geçti. [Veri kapsamı](../../DASHBOARD.md)

## C · Grafikler ve önizlemeler

Recharts proje durumları ve tahsis kullanımı, görünür kesin veri tabloları, kanonik ilerleme, yaklaşan görevler ve üç yayımlanan fırsat bağlandı. En çok on tekil proje başlığı okuması. Başarısız başlık okumaları güvenli kimlik etiketine düşer. Durum ve bütçe grafikleri animasyonsuz. Ön yüz 45 Vitest ve TypeScript geçti. Tarayıcı yerleşimi ve rol deneyleri E’de.

## D · Ön yüz sağlamlığı

57 Vitest geçti. 12 panel testinde boş ve sıfır, bağımsız hata, stale ve tarih, 403/404/401, önceki oturum yanıtı, StrictMode’da bir istek, bigint, başlık sınırı, kesin TRY/USD ve tam tüketim sınandı. Recharts ölçüsü birim testinde taklit edildi. Gerçek geometri E’de ayrı doğrulanacak.
