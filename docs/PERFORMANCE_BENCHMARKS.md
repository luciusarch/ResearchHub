# RH-011 · PostgreSQL performans deneyleri

## Araştırma ve protokol

Araştırma, görev listesi, iş yükü, fırsat penceresi, gider toplamı ve ilgili uygulama sorgularında veri büyüklüğü ve dağılımına göre erişim yolu değişimini ölçer. Temel yapılandırma RH-010’da doğrulanan 29 zorunlu indeksi korur. Her aday tek başına oluşturulur ve birleşik yapılandırma ayrıca ölçülür. Kayıtlar planlama ve yürütme süresini ayrı tutar. Plan maliyeti PostgreSQL maliyet birimidir. Shared read, işletim sistemi önbelleğinden gelebilir. [Önceden belirlenmiş deney planı](PERFORMANCE_PLAN.md) · [Başlangıç kataloğu](evidence/RH-011/catalog.txt)

Görev sayıları 1.000, 10.000 ve 100.000. Her ölçek dengeli ve çarpık. Görev durumu ve son tarih histogramları, 20 alan tablosu sayımı ve PK sırasındaki gerçek kayıtların SHA-256 özeti makine kayıtlarına yazılır. Üretici RH-005’in sentetik proje ve ilişki kurulumunu kullanır. Ek görevler toplu, geçerli başlangıç durumunda eklenir ve mevcut tetikleyicilerle geçerli durumlarına taşınır. Tarihsel audit örneği sentetik aktif görev geçişlerinden üretilir. RH-010 ön denetimi bu geçmişi 0019’dan 0020’ye geçişte doğrular. Asıl RH-005 profilleri korunur.

Sabit tohum, UTC referans, parametre özeti, gerçek rol ve aktör, çıktı sırası, PostgreSQL ayarı ve veri özeti tüm eşleştirmelerde denetlenir. Fırsat penceresinin iki sınırı aynı UTC parametresine bağlanır. İki EXPLAIN ısınması ve yedi EXPLAIN ölçümü uygulanır. Ölçüm öncesi ve sonrası düz sorgu eşdeğerlik denetimi yapılır. Tüm adımlar önbelleği etkileyebilir. Tekil aday ve baseline blok sırası tohumla karıştırılmış, ölçek ve dağılım boyunca deterministik olarak döndürülmüştür. ANALYZE her yapılandırmadan önce tamamlanır.

Gerçek sorgu sonuçları kolon adı ve PostgreSQL tip OID’si ile, tam değerler ve NULL dahil özetlenir. Sıralanan sorguda sıra ve eşitlik bağlayıcısı korunur. Sıra gerektirmeyen sorguda çoklu küme korunur. Sayısal değerlerde yuvarlama yapılmaz. Yedi ölçümün tamamı kullanılır. IQR, ortadaki gözlemi dışarıda bırakan iki yarının medyanı farkıdır. Belirsiz payda NULL. Yedi örnekten anlamlılık iddiası çıkarılmaz.

## Yetki ve gözlem sözleşmesi

İş yükleri izin listeli SQL ve parametrik çalışma kullanır. Uygulama ölçümünde etkin ve oturum kimliği `rh_app`, aktör ise işlem yerel GUC. Q01 ve Q04 için yönetim karşılıkları lider/koordinatör kapsamını SQL ile açıkça yeniden kurar. Ölçülen fark sorgu ve rol farklarını içeren yetkili yol maliyeti. `fan_out` üzerinde %25,00 ilerleme, 57,75 TRY onaylı, 80,00 TRY bekleyen, 42,25 TRY kalan ve 85,00 yayımlanmış puan sınanır. Yetkisiz görev, ham temas/audit ve admin audit sayımı ayrıca sınanır. GUC güven sınırı ve RH-012 bağımlılığı devam eder.

Gözlemevi yalnız türetilmiş `observatory-summary.json` şema 1 alanlarına dayanmalıdır. İzinli düğümlerde tür, ilişki/indeks adı, maliyet, satır, döngü, bellek ve tampon bilgisi bulunur. Ham filtre ifadeleri, bağ değerleri ve serbest SQL aktarılmaz. Ham EXPLAIN artefaktları yerel sentetik kökeni olan ayrı gzip JSON dosyalarıdır. Her dosya SHA-256 envanteriyle doğrulanır.

## Veri kümeleri ve ölçüm kapsamı

| Ölçek / dağılım | Görev | Proje / üye / gider | Fırsat / başvuru | Audit olayı | En yüklü proje |
|---|---:|---:|---:|---:|---:|
| Küçük dengeli | 1.000 | 10 / 30 / 50 | 7 / 5 | 134 | 125 |
| Küçük çarpık | 1.000 | 10 / 30 / 50 | 7 / 5 | 144 | 385 |
| Orta dengeli | 10.000 | 100 / 300 / 500 | 52 / 50 | 940 | 102 |
| Orta çarpık | 10.000 | 100 / 300 / 500 | 52 / 50 | 1.182 | 3.070 |
| Büyük dengeli | 100.000 | 1.000 / 3.000 / 5.000 | 502 / 500 | 9.059 | 101 |
| Büyük çarpık | 100.000 | 1.000 / 3.000 / 5.000 | 502 / 500 | 11.598 | 30.069 |

Büyük ölçekte her görev durumunun sayısı iki dağılımda eşleşir. Dengeli ve çarpık kümelerde sırasıyla 14.430 ve 14.379 son tarihsiz görev bulunur. Tohum 42, referans anı 1 Ocak 2026 00.00 UTC. Veri oluşturma, indeks fiziği ve sonuç özetleri her küme için ayrı kaydedildi. Dört yönetim karşılaştırması her kümede eşdeğer sonuç verdi. 14 kayıtlı iş yükü, 11 tekil aday, 240 okuma bloğu (1.680 ölçüm), 12 geri alınan yazma bloğu (84 ölçüm). [Tam histogramlar ve sayımlar](evidence/RH-011/benchmark-results.json) · [İş yükü SQL'i](../backend/app/benchmark/registry.py) · [Altı parmak izi](evidence/RH-011/progress.md)

## Önce ve sonra

Süreler ms. İki uç ve IQR, yedi gözlemin tamamından hesaplandı. Hızlanma baseline medyanının birleşik medyana oranıdır.

| Q01 / dağılım | Baseline medyan [min–max] / IQR | Birleşik medyan [min–max] / IQR | Oran / azalma |
|---|---|---|---:|
| Küçük dengeli | 12,199 [11,018–13,389] / 1,889 | 4,484 [2,205–6,591] / 4,110 | 2,72× / %63,24 |
| Küçük çarpık | 33,485 [32,450–35,921] / 2,841 | 3,715 [3,011–5,697] / 1,048 | 9,01× / %88,91 |
| Orta dengeli | 13,970 [12,454–23,229] / 6,000 | 2,626 [2,192–3,809] / 0,863 | 5,32× / %81,20 |
| Orta çarpık | 322,921 [304,465–532,086] / 26,116 | 2,629 [2,069–7,557] / 1,150 | 122,83× / %99,19 |
| Büyük dengeli | 17,851 [17,376–22,462] / 3,507 | 2,576 [2,153–3,928] / 1,411 | 6,93× / %85,57 |
| Büyük çarpık | 3.251,557 [2.913,305–3.436,283] / 282,611 | 2,989 [2,554–5,228] / 1,662 | 1.087,84× / %99,91 |

Büyük çarpık Q01’in ilk ölçümünde baseline `Limit → Sort (top-N heapsort, 27 kB) → Seq Scan tasks` kullandı. Taramanın tahmini 21.567 ve döndürdüğü 30.069 satır. Birleşik planda `Limit → Index Scan ix_rh011_tasks_project_updated` aynı 25 satırı sıralama düğümü olmadan üretti. Üst düğüm medyan shared hit 694.081’den 603’e, planlama medyanı 0,131’den 0,092 ms’ye indi. Shared read ve geçici blok medyanları iki koşuda da sıfır. Tamponlar plan kökünden alınır, ebeveyn ve çocuk tekrar toplanmaz. [Ham baseline planları](evidence/RH-011/plans-large-skewed-baseline.json.gz) · [Ham birleşik planlar](evidence/RH-011/plans-large-skewed-optimized.json.gz)

| İş yükü | Büyük dengeli baseline → birleşik (ms) | Büyük çarpık baseline → birleşik (ms) | Büyük çarpık shared hit |
|---|---:|---:|---:|
| Q01K sonraki görev sayfası | 19,641 → 2,737 | 3.479,950 → 2,376 | 693.506 → 603 |
| Q02 üye iş yükü | 14,438 → 3,249 | 1.030,928 → 927,682 | 243.998 → 241.516 |
| Q03 fırsat penceresi | 1,583 → 1,607 | 1,480 → 1,380 | 568 → 568 |
| Q04 onaylı gider | 0,474 → 0,382 | 0,662 → 0,240 | 164 → 41 |
| Q05 aktif üyelik | 0,228 → 0,364 | 0,388 → 0,272 | 34 → 34 |
| Q06 Kanban | 12,924 → 2,162 | 691,273 → 2,492 | 150.591 → 602 |
| Q09 audit metadata | 36,562 → 37,278 | 49,809 → 40,614 | 18.743 → 18.743 |

Q02’nin büyük çarpık yükünde kazanç %10,01 ile sınırlı, IQR 36,081’den 162,572 ms’ye çıktı. Q05'in dengeli koşusunda 0,136 ms artış ve ters dağılımda 0,116 ms azalma var. Q09’da audit adayı tutulmadı ve tampon sayıları sabit kaldı. Birleşik süredeki değişim bir audit indeksine atfedilmiyor. Fırsat, audit, aktif üyelik, başvuru, danışman ve beceri adayları için ayrıntılı ret gerekçeleri ayrı tabloda. [Kararlar ve 11 DDL](evidence/RH-011/index-decisions.md) · [Tüm iş yüklerinin istatistik ve planları](evidence/RH-011/observatory-summary.json)

## Depolama, yazma ve yetki yolu

| Ölçek / dağılım | Birleşik ek indeks (bayt) | Tek görev yazma medyanı baseline → birleşik (ms) |
|---|---:|---:|
| Küçük dengeli | 180.224 | 0,147 → 0,228 |
| Küçük çarpık | 180.224 | 0,115 → 0,337 |
| Orta dengeli | 1.196.032 | 0,130 → 0,197 |
| Orta çarpık | 1.187.840 | 0,199 → 0,298 |
| Büyük dengeli | 11.280.384 | 0,154 → 0,194 |
| Büyük çarpık | 11.231.232 | 0,146 → 0,214 |

Büyük çarpık kümede görev sayfası 4.079.616, üye 1.581.056, Kanban 5.382.144 ve gider indeksi 188.416 bayt. Görev heap’i 20.430.848 bayt. Görev indeksleri 4.513.792’den 15.556.608 bayta (%244,6 ek), gider indeksleri 237.568’den 425.984 bayta (%79,3 ek) çıktı. Görev toplam ilişkisi (heap, TOAST ve indeksler) 36.028.416, gider toplam ilişkisi 1.499.136 bayt. Kurulum süreleri ve her indeks eklenirken ölçülen boyutlar JSON içindedir. PostgreSQL'in bildirdiği WAL medyanı altı koşulda 189’dan 503 bayta çıktı. Zaman, bootstrap kimliğiyle bir görevde `updated_at` güncellemesinin EXPLAIN yürütme süresi. Güncelleme geri alındı ve tüm tablo sayımları ile parmak izi aynı kaldı. Bu yol tek tip yazmayı ölçer ve commit, paralel yük veya gider yazma kapasitesi çıkarımı desteklemez. [İndeks boyutları ve süreler](evidence/RH-011/benchmark-results.json) · [Büyük çarpık yazma planları](evidence/RH-011/write-large-skewed-optimized.json.gz)

Büyük çarpık Q01 için yetkili yol ve aynı çıktıyı veren yönetim referansı baseline’da 3.251,557 / 17,640 ms, birleşik koşulda 2,989 / 0,064 ms. Q04 için 0,662 / 0,364 ve 0,240 / 0,079 ms. Çıktı özeti, aktör, rol, SQL parametre özeti ve bağlam konfigürasyonlar arasında doğrulandı. Yönetim ölçümü farklı SQL ve rol içerir. Altı kümede yetkisiz görev sayısı sıfır, öğrenci audit sayısı sıfır, ham temas sütunu reddi `42501`, kapsamlı yönetici audit görünürlüğü var. [Eşdeğerlik kayıtları](evidence/RH-011/query-equivalence.json)

## Geçerlilik sınırları

Küme PostgreSQL 18.6 ve Linux x86-64 Docker. Runner beş mantıksal CPU gördü, cgroup zaman kotası dört CPU ve bellek limiti 32 GiB. Geçici PostgreSQL PGDATA tmpfs üzerinde çalıştı. PostgreSQL için ayrı bir CPU/bellek kotası gözlenmedi. Host CPU modeli kaydedilemedi. Yapılandırmada shared buffers 128 MB, work mem 4 MB, JIT açık ve I/O zamanlaması kapalı. İki kanıt aşaması sıralı ölçüldü. Sıcak önbellek, ön denetim okumaları, ANALYZE örneklemesi, geri alınan yazımlar ve paylaşılan runner gürültüsü küçük farkları etkileyebilir. Sentetik veri, disk gecikmesi, soğuk önbellek, sunucu kapasitesi ve üretim trafiği hakkında genelleme yapılmasına izin vermez. Plan maliyeti ve tampon sayaçları duvar saati ölçümlerinden ayrı okunur. [Makine ayarları](evidence/RH-011/environment.json) · [PowerShell yeniden üretimi](evidence/RH-011-windows.md)

## İnceleme

İnceleme, CHECK ve zorunlu indeks kaybı, tekrar sayısı, sonuç sırası, aynı yetki ve parametreyle ölçüm, bağımlı tampon sayaçlarının çift sayımı ve plan alanlarında mahremiyet sızıntısını kapsadı. Kanıt doğrulayıcısında kontrol toplamları yeniden üretilmiş bir paketin aday aktörünü değiştirmesi fark edilmiyordu. Gerçek PostgreSQL smoke paketinin tek kaydı değiştirilerek kusur yeniden üretildi. Doğrulayıcı aday ve baseline için aktör, kapsam, rol, parametre ve veri sonucu bağlamını eşleştiriyor, ilk sadeleştirilmiş planı ve istatistikleri ham kayıttan yeniden kuruyor. Bu kusur toplanan ölçümleri etkilemedi. Yayımlanan 240 bloğun tümü sıkılaştırılmış doğrulamadan geçti.

Ayrı bir geçici PostgreSQL örneğinde Python optimizasyonu açıkken çalışma zamanı `assert` denetimlerinin atlandığı doğrulandı. Rolü değiştirilen denemede görünür 134 audit olayı varken eski denetim sıfır bildirdi. Yeni doğrulama Python optimizasyonundan bağımsız ve SQL’den okunan gerçek değerleri kaydediyor. Ölçüm koşuları standart Python modundaydı. Düzeltme zamanlanan sorguların dışında ve mevcut ölçümleri değiştirmiyor.

Görev sayfası ve Kanban’da sıralama + sınır sonrası geniş erişim ortadan kalktı. Q02 sıcak projede hâlâ geniş sayıda satır üzerinde yetki kontrolleri yapıyor. Tekil ve birleşik veriler aynı altı veritabanından geldi. 0021 göçü eklentileri aynı DDL ile kuruyor. Bütünlük, politika ve audit sonuçları, geçiş testi ve özel yetki testlerinde tekrar sınandı. [Ölçüm denetleyicisi](../backend/app/benchmark/evidence.py) · [Yaşam döngüsü testi](../backend/tests/performance/test_migration.py)

## Windows yeniden üretimi

Windows WSL2 altında 16 görünür CPU ve yaklaşık 3,69 GiB Docker VM belleğiyle tam deney tamamlandı. Altı mantıksal parmak izi ve 240 sonuç eşdeğerliği kaydı bulutla eşleşti. Büyük çarpık Q01 3.050,602 → 2,244 ms ve iki ortamda aynı 694.081 → 603 shared hit medyanını verdi. Windows tek görev yazması 0,091 → 0,115 ms ve 189 → 503 WAL baytı ölçtü. Bağımsız rapor altı veri kümesinin medyanlarını, olumsuz ve belirsiz aday sonuçlarını, yetkili yol karşılaştırmasını ve ölçüm sınırlarını içerir. RH-011 ve AC-05 VERIFIED. [Özgün Windows kanıtı](evidence/RH-011/windows/README.md) · [Bağımsız karşılaştırma](evidence/RH-011/windows-comparison.md)
