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
