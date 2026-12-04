# RH-021 · SVG kontrast incelemesi

A3.3 ve A4 koşularında analitik özetinin 360 ve 1440 piksel taramalarında birer `color-contrast` inceleme işareti görüldü. Her işaret bir axe kuralını temsil eder. Bu kural 360 pikselde 7, 1440 pikselde 9 SVG etiketini listeler. Kategori etiketleri için `imgNode`, tek rakamlı ölçek etiketleri için `shortTextContent` gerekçesi bildirildi. Axe’ın bu düğümler için rapor ettiği hesaplanmamış `0` değeri, renk oranı ölçümü olarak kullanılmadı.

## Ölçüm

Chromium’da `.analytics-overview .analytics-chart` içindeki eksen etiketlerinin hesaplanmış SVG `fill` değeri `rgb(102, 102, 102)` (`#666666`). CSS `color` değeri `rgb(22, 40, 65)` iken harfleri SVG dolgu boyuyor. `fill-opacity` 1 ve ataların `opacity` değeri 1. Grafik bölgesi, SVG ve etiket arka planları saydam. Etiket konumunda görülen ilk opak katman `section.card.workflow-card.analytics-overview` ve beyaz (`#FFFFFF`). Bu katmanlarda arka plan görseli bulunmadı. Grafik görünür alana kaydırıldığında düğümlerin ortasındaki katmanlar ve iki PNG, çubukların etiketlerin arkasından geçmediğini doğruladı.

Tüm etiketler 16 CSS px (12 pt) ve 400 ağırlıkta. WCAG 2.1 AA 1.4.3 normal metin eşiği 4,5:1. Büyük metin eşiği 3:1 bu etiketlere uygulanmaz. sRGB bağıl parlaklıkları 0,132868 ve 1,000000. `(1,000000 + 0,05) / (0,132868 + 0,05)` sonucunda **5,74:1** elde edildi. Tablodaki her etiket eşiği geçti.

| Genişlik | Axe seçicisi | Metin | İşlev |
| --- | --- | --- | --- |
| 360 | `tspan[x="143"][dy="0.71em"]` | Aktif | Durum kategorisi |
| 360 | `tspan[x="241.1171875"][dy="0.71em"]` | Arşivlendi | Durum kategorisi |
| 360 | `text[y="165"][text-anchor="end"] > tspan[dy="0.355em"]` | 0 | Proje sayısı ölçeği |
| 360 | `text[y="125"][text-anchor="end"] > tspan[dy="0.355em"]` | 1 | Proje sayısı ölçeği |
| 360 | `text[y="85"] > tspan[dy="0.355em"]` | 2 | Proje sayısı ölçeği |
| 360 | `text[y="45"] > tspan[dy="0.355em"]` | 3 | Proje sayısı ölçeği |
| 360 | `text[y="12"][text-anchor="end"] > tspan[dy="0.355em"]` | 4 | Proje sayısı ölçeği |
| 1440 | `tspan[x="191.5"][dy="0.71em"]` | Planlanıyor | Durum kategorisi |
| 1440 | `tspan[x="444.5"][dy="0.71em"]` | Aktif | Durum kategorisi |
| 1440 | `tspan[x="697.5"][dy="0.71em"]` | Tamamlandı | Durum kategorisi |
| 1440 | `tspan[x="950.5"][dy="0.71em"]` | Arşivlendi | Durum kategorisi |
| 1440 | `text[text-anchor="end"][y="165"] > tspan[dy="0.355em"]` | 0 | Proje sayısı ölçeği |
| 1440 | `text[y="125"][text-anchor="end"] > tspan[dy="0.355em"]` | 1 | Proje sayısı ölçeği |
| 1440 | `text[y="85"] > tspan[dy="0.355em"]` | 2 | Proje sayısı ölçeği |
| 1440 | `text[y="45"] > tspan[dy="0.355em"]` | 3 | Proje sayısı ölçeği |
| 1440 | `text[y="12"][text-anchor="end"] > tspan[dy="0.355em"]` | 4 | Proje sayısı ölçeği |

Metin dışı grafik öğeleri ayrı değerlendirildi. Çubuğun dolgu rengi `#2563EB` ve beyaz grafik alanına oranı **5,17:1**. Bu karşılaştırma, anlam taşıyan grafik öğeleri için 3:1 eşiğini geçer. Eksen çizgileri sayıları ayırt etmek için zorunlu değildir. Durum ve sayıların tamamı grafik altındaki HTML tanım listesinde yer alır.

Üç odaklı senaryo iki tanı koşusunda da geçti. Tanı sırasında yalnız test kaydı ve ikinci koşuda görünür alana kaydırma ile iki ek ekran görüntüsü eklendi. Son regresyon temiz uygulama commit’inde yürütüldü. Özgün axe inceleme işaretleri korundu. Sonuç yalnız incelenen grafik ve renk çiftlerini kapsar. [İlk ham ölçüm](contrast-diagnostic.txt) · [Görünür katman ölçümü](contrast-render.txt) · [360 piksel](contrast-screenshots/rh021-chart-contrast-360.png) · [1440 piksel](contrast-screenshots/rh021-chart-contrast-1440.png) · [WCAG 2.1](https://www.w3.org/TR/WCAG21/#contrast-minimum)
