# RH-011 · Bağımsız Windows ve bulut karşılaştırması

Bu türetilmiş rapor, Windows arşivindeki özgün `phase=full` koşusunu ve PR #20’de birleştirilen bulut ölçümlerini karşılaştırır. Tablolardaki süreler her ortamın kendi başlangıç ve birleşik indeks yapılandırması içindeki ölçümlerdir. [Windows tam sonuçları](windows/full/benchmark-results.json) · [Bulut tam sonuçları](benchmark-results.json) · [Arşiv bütünlüğü](windows/README.md)

## Kapsam ve yeniden hesaplama

Sertleştirilmiş uygulama doğrulayıcısı Windows paketinde 240 bloğu kabul etti. Ek denetim her ortamda 78 okuma ve 12 yazma gzip dosyasını ayrı okuyarak 240 okuma bloğunu ve 12 yazma bloğunu yeniden hesapladı. Her kümede 14 baseline, 12 aday ve 14 birleşik okuma bloğu var. Aday bloklarından ikisi sayfa indeksinin Q01 ve Q01K yolları, ikisi Q09 için farklı audit indeksleri. Toplam 14 iş yükü ve 11 aday var. 78 Windows checkpoint dosyası ilgili ölçüm kaydı, envanter ve veri kümesiyle eşleşti. İki ısınma yapılandırmada bildiriliyor. Her blok için saklanan yedi planın 1.680 okuma ve 84 yazma gözlemi doğrudan incelendi. [Windows doğrulayıcı çıktısı](windows/benchmark-validation.txt)

Bağımsız hesapta ham süreler ondalık olarak ayrıştırıldı. Küçükten büyüğe sıralanmış yedi yürütme süresinden ilk, dördüncü ve son değer min, medyan ve maks olarak alındı. IQR altıncı ve ikinci değerlerin farkı. Planlama süresi için dördüncü değer kullanıldı. Tampon ve WAL medyanları yalnız kök plan düğümünden hesaplandı. Eksik sayaçlar NULL kaldı. Süre ve türetilmiş oran karşılaştırmalarında mutlak tolerans `1e-9`, göreli tolerans `1e-12` kullanıldı. Sayımlar, başvurulan dosyalar ve plan alanları birebir karşılaştırıldı. Hız oranı baseline medyanı / karşılaştırma medyanı. Yüzde azalma, medyan farkının baseline medyanına oranı. [Ham Windows plan örneği](windows/full/plans-large-skewed-optimized.json.gz) · [Ham bulut plan örneği](plans-large-skewed-optimized.json.gz)

Her deneyde sonuç sütunlarının adı ve PostgreSQL tip kimliği, satır sayısı ve sonuç SHA-256 değeri kendi baseline kaydıyla eşleşti. Etkin rol, aktör, yetki kapsamı ve parametre özeti de eşleşti. Windows ile buluttaki 240 eşdeğerlik kaydı ölçek, dağılım, yapılandırma ve iş yükü anahtarıyla karşılaştırıldı. Tüm kayıtlar eşleşti. Arşivler sonuç özetlerini ve planları içerir. Ayrı satır dökümleri saklanmadığı için bağımsız karşılaştırma bu özetlere dayanır. [Windows eşdeğerlik kayıtları](windows/full/query-equivalence.json) · [Bulut eşdeğerlik kayıtları](query-equivalence.json)

Windows Gözlemevi şema 1 çıktısının 240 satırı yeniden denetlendi. Plan düğümü alanları ilk ham plandan izin listesiyle çıkarıldığında aynı sonucu verdi. Baseline ve birleşik medyanlar, oranlar, tamponlar ve indeks boyutları ilgili kayıtlara bağlandı. UI çıktısında ham SQL, özel temas değerleri, erişim bilgileri ve filtre sabitleri bulunmadı. [Windows Gözlemevi özeti](windows/full/observatory-summary.json) · [Bulut Gözlemevi özeti](observatory-summary.json)

## Altı mantıksal veri kümesi

Tohum 42, referans `2026-01-01T00:00:00+00:00`, veri üretici sürümü 1. Altı kümenin tümünde 20 tablonun sayımı, görev durum ve son tarih histogramları, en yüklü proje ve audit sayıları eşleşti. PostgreSQL geçici veritabanı adı ve OID’si fiziksel koşuya özgü.

| Ölçek / dağılım | Görev | En yüklü proje | Audit satırı | Windows ve bulut SHA-256 |
|---|---:|---:|---:|---|
| Küçük dengeli | 1.000 | 125 | 134 | `4369e790cb6e781e9c6b27c42a63472a7eddb2de7398de3bc8bb178ac2f0a4db` |
| Küçük çarpık | 1.000 | 385 | 144 | `b7bbd2c8d270f8f1a1c0474b80a64e7ab7c0f8ffd6515e382974825a73f4a8b2` |
| Orta dengeli | 10.000 | 102 | 940 | `fd6d459e304cefaa3a464da356197407475709e23d794f607ffd4b4bd0e6060e` |
| Orta çarpık | 10.000 | 3.070 | 1.182 | `a576b0e68cc53ebc11a4edfefe6b0343231b93ce10637e174efd4f8c40738b83` |
| Büyük dengeli | 100.000 | 101 | 9.059 | `45fa6b372a80bdb59d4fb3ee6e90f32858883cc8525af853681c2e2b5c28a517` |
| Büyük çarpık | 100.000 | 30.069 | 11.598 | `0bf8b2383191925b508b9485927112d0d7a76eee340f9e631877f8a8fbb0d433` |

## Görev sayfası ve diğer okumalar

| Q01 görevi / dağılımı | Windows medyan ms, önce → sonra | Bulut medyan ms, önce → sonra |
|---|---:|---:|
| 1.000 dengeli | 9,912 → 2,065 | 12,199 → 4,484 |
| 1.000 çarpık | 34,611 → 2,291 | 33,485 → 3,715 |
| 10.000 dengeli | 8,880 → 2,347 | 13,970 → 2,626 |
| 10.000 çarpık | 300,281 → 2,086 | 322,921 → 2,629 |
| 100.000 dengeli | 17,119 → 2,140 | 17,851 → 2,576 |
| 100.000 çarpık | 3.050,602 → 2,244 | 3.251,557 → 2,989 |

Büyük çarpık Q01 Windows’ta 1.359,4483× hız oranı ve %99,92644 azalma gösterdi. Baseline min–maks 2.870,862–3.253,355 ms ve IQR 254,971 ms. Birleşikte min–maks 2,172–2,287 ms ve IQR 0,049 ms. Planlama medyanı 0,098 → 0,067 ms. Bulutta min–maks 2.913,305–3.436,283 → 2,554–5,228 ms, IQR 282,611 → 1,662 ms ve planlama medyanı 0,131 → 0,092 ms. [Windows baseline planı](windows/full/plans-large-skewed-baseline.json.gz) · [Bulut baseline planı](plans-large-skewed-baseline.json.gz)

İki ortamda da yedi baseline planının tamamı sıralamaya 30.069 satır veren `Seq Scan → Sort (top-N heapsort) → Limit` yolunu, birleşik planların tamamı `ix_rh011_tasks_project_updated` üzerinden 25 satır alan `Index Scan → Limit` yolunu kullandı. Kök shared hit medyanı her iki ortamda **694.081 → 603**. Shared read ve temp read/write medyanları sıfır. Bu eşleşme, sorgunun mantıksal blok erişimindeki azalmayı destekler. Fiziksel disk okumaları ve uygulama geneli için bu örnekten bir hız oranı çıkarılamaz. [Windows birleşik planı](windows/full/plans-large-skewed-optimized.json.gz) · [Bulut birleşik planı](plans-large-skewed-optimized.json.gz)

| Büyük çarpık sorgu | Windows medyan ms | Bulut medyan ms | Shared hit medyanı, iki ortam |
|---|---:|---:|---:|
| Q01K sonraki sayfa | 3.048,126 → 2,142 | 3.479,950 → 2,376 | 693.506 → 603 |
| Q02 üye iş yükü | 916,076 → 897,078 | 1.030,928 → 927,682 | 243.998 → 241.516 |
| Q03 fırsat | 1,219 → 1,271 | 1,480 → 1,380 | 568 → 568 |
| Q04 gider | 0,397 → 0,185 | 0,662 → 0,240 | 164 → 41 |
| Q05 aktif üyelik | 0,220 → 0,224 | 0,388 → 0,272 | 34 → 34 |
| Q06 Kanban | 657,524 → 2,242 | 691,273 → 2,492 | 150.591 → 602 |
| Q09 audit metadata | 46,075 → 37,972 | 49,809 → 40,614 | 18.743 → 18.743 |

Sıcak projede Q02 Windows medyanı yalnız %2,07 azaldı ve IQR 35,326 → 132,747 ms büyüdü. Q03 ve Q05 Windows birleşik koşusunda biraz yavaşladı. Birleşik yapılandırmada audit indeksi yok ve Q09 tampon medyanı değişmedi. Gözlenen süre farkı bir audit indeksine bağlanamaz.

### Tekil adaylar

Aşağıdaki oranlar yalnız büyük çarpık kümede tek bir adayın kendi baseline medyanına göre azalmayı gösterir. Negatif değer süre artışıdır.

| Aday | İş yükü | Windows azalma | Bulut azalma |
|---|---|---:|---:|
| page | Q01 / Q01K | %99,91 / %99,92 | %99,90 / %99,86 |
| member | Q02 | %0,48 | %4,66 |
| opportunity | Q03 | −%23,22 | %0,95 |
| expense | Q04 | %34,01 | %65,86 |
| membership | Q05 | %10,91 | %51,03 |
| kanban | Q06 | %99,66 | %99,62 |
| application | Q07 | %19,75 | %30,61 |
| mentor | Q08 | %4,71 | %26,81 |
| audit_brin | Q09 | %16,80 | %9,42 |
| audit_btree | Q09 | %15,73 | %11,05 |
| skill | Q10 | −%8,43 | %3,26 |

Büyük dengeli Q02’nin tekil üye indeksiyle azalması Windows’ta %74,73 ve bulutta %74,01. Windows büyük dengeli audit BRIN adayı %6,64 yavaşladı. Aynı aday büyük çarpıkta %16,80 azalma gösterdiği halde tampon farkı 18.743 → 18.585. Dört indeks bulutun önceden sabitlenen seçim protokolüyle seçildi. Windows koşusu hem adayları hem de bu önceden seçilmiş birleşimi ölçtü. Örnekler istatistiksel anlamlılık iddiası desteklemiyor. [Özgün karar kaydı](index-decisions.md)

## Katalog, depolama ve yazma

Windows ve bulut head kataloglarındaki 33 satırın indeks adı, ilişki, erişim yöntemi, SQL tanımı, koşul, ifade, tekillik, PK, kısıt bağımlılığı, geçerlilik ve hazırlık alanları eşleşti. Başlangıçtaki 29 indeks her ölçüm yapılandırmasında korundu. Tekil aday bloğu yalnız kendi indeksini, birleşik blok yalnız `ix_rh011_tasks_project_updated`, `ix_rh011_tasks_member_state`, `ix_rh011_tasks_kanban` ve `ix_rh011_expense_budget_state` indekslerini ekledi. Boyut ve kullanım sayaçları ortamın fiziksel gözlemleri olarak ele alındı. [Windows head kataloğu](windows/catalog.txt) · [Bulut head kataloğu](catalog-head.txt) · [Bulut başlangıç kataloğu](catalog.txt)

| Ölçek / dağılım | Windows ek indeks baytı | Bulut ek indeks baytı | Windows yazma ms | Bulut yazma ms | WAL baytı Windows / bulut |
|---|---:|---:|---:|---:|---|
| Küçük dengeli | 180.224 | 180.224 | 0,087 → 0,111 | 0,147 → 0,228 | 189 → 501 / 189 → 503 |
| Küçük çarpık | 180.224 | 180.224 | 0,110 → 0,116 | 0,115 → 0,337 | 189 → 503 / 189 → 503 |
| Orta dengeli | 1.196.032 | 1.196.032 | 0,100 → 0,123 | 0,130 → 0,197 | 189 → 501 / 189 → 503 |
| Orta çarpık | 1.187.840 | 1.187.840 | 0,094 → 0,087 | 0,199 → 0,298 | 189 → 503 / 189 → 503 |
| Büyük dengeli | 11.280.384 | 11.280.384 | 0,084 → 0,088 | 0,154 → 0,194 | 189 → 501 / 189 → 503 |
| Büyük çarpık | 11.231.232 | 11.231.232 | 0,091 → 0,115 | 0,146 → 0,214 | 189 → 503 / 189 → 503 |

Windows büyük çarpıkta görev sıralama 4.079.616, atanan üye 1.581.056, Kanban 5.382.144 ve gider indeksi 188.416 bayt. Yazma medyanı %26,37 arttı ve kök shared hit 16 → 31 oldu. Önce/sonra min–maks 0,080–0,117 → 0,098–0,155 ms, IQR 0,027 → 0,025 ms. Orta çarpık Windows süresi ters yönde hareket ederken WAL arttı. İşlem bootstrap yetkisiyle tek görev zaman damgası güncellemesinin ölçümü ve ardından rollback içerir. Commit, eşzamanlı yazma kapasitesi ve üretim gecikmesi ölçülmedi. [Windows yazma planı](windows/full/write-large-skewed-optimized.json.gz) · [Bulut yazma planı](write-large-skewed-optimized.json.gz)

## Yetkili okuma, göç ve CI

Her iki ortamın altı kümesinde ilerleme %25,00, onaylanan gider 57,75 TRY, bekleyen 80,00 TRY, kalan 42,25 TRY ve yayımlanmış puan 85,00. Yetkisiz görev ve öğrenci audit erişiminde sıfır satır, korumalı sütunda `42501`, yöneticide audit görünürlüğü var. Üye olmayan öğrenciye görünen tek maskeli profil kendi yetkili öz kaydı. Uygulama yolundaki 12 iş yükü `rh_app` ile ölçüldü. Q01/Q01R ile Q04/Q04R çiftleri her kümede ve iki yapılandırmada aynı sonuç imzasını verdi. Yetkili ve kapsamı yönetim SQL’i ile yeniden kurulmuş yolun rolü ve sorgusu farklı. [Windows güvenlik ve referans kayıtları](windows/full/benchmark-results.json)

| Büyük çarpık karşılaştırma | Windows yetkili / yönetim, önce → sonra (ms) | Bulut yetkili / yönetim, önce → sonra (ms) |
|---|---:|---:|
| Q01 ve Q01R | 3.050,602 / 13,708 → 2,244 / 0,041 | 3.251,557 / 17,640 → 2,989 / 0,064 |
| Q04 ve Q04R | 0,397 / 0,285 → 0,185 / 0,052 | 0,662 / 0,364 → 0,240 / 0,079 |

20 alan tablosunda FORCE RLS, 70 politika, maske, salt eklemeli audit ve tam yetkili toplamlar için katalog ve regresyon testleri dayanak. Dolu test DB’sindeki migration testi politika, kısıt, görünüm, tetikleyici, rutin ve veri özetini yükseltme ve geri alma boyunca karşılaştırıyor. Aynı test, öğrenci yerine yanlış yönetici aktörü verilirse güvenlik gözleminin reddedildiğini doğruluyor. Bu incelemede de Windows kanıtının geçici bir kopyasında bir aday aktörü değiştirildi. Kontrol toplamları yeniden hesaplandıktan sonra sertleştirilmiş doğrulayıcı kaydı `Benchmark context or result mismatch` ile reddetti. Uygulama incelemesinde doğrulama ayrıca `python -O` altında sınandı. Arşivdeki iş yükü istatistikleri performans kanıtıdır, yetki kabulü katalog ve regresyon sonuçlarıyla birlikte değerlendirilir. [FORCE RLS testi](../../../backend/tests/authorization/test_policy.py) · [Migration testi](../../../backend/tests/performance/test_migration.py) · [Python optimizasyonu incelemesi](../../PERFORMANCE_BENCHMARKS.md#inceleme)

Windows geliştirme DB’si komut öncesi ve sonrası `0021_performance_indexes (head)` bildirdi ve Alembic drift denetimi temiz. Yükseltme, downgrade ve yeniden yükseltme kanıtı 12 odaklı testten gelir. Temiz kurulum ayrı CI şema adımında boş DB’den head’e geçişle sınandı. [Windows önce](windows/revision-before.txt) · [Windows sonra](windows/revision-after.txt) · [Windows test çıktısı](windows/performance-tests.txt) · [Temiz kurulum testi](../../../backend/tests/schema/test_schema.py)

PR #20 uygulama koşusu 46742778599 ve `4aa181ea97936649c107c2153a57c0bfbd908d18` main koşusu 46743870331 tamamlandı ve sonuç `success`. İkisinde de RH-011 smoke/opsiyonel indeks migration adımı, backend birim/entegrasyon, şema, bütünlük, seed, prosedür, görünüm, işlev, yetki, maske/audit, frontend ve sağlık adımları başarılı. Arşivlenmiş CI iş günlüklerinin indirilmesi `Forbidden` döndürdü. Sonuçlar GitHub iş ve adım metaverisinden doğrulandı. CI sınırlı smoke koşar. Bulutun 214 mevcut + 12 yeni testi, Windows’un 5,83 saniyede geçen 12 odaklı testi ve deneyin 1.764 plan gözlemi ayrı sayımlardır. [PR CI](https://github.com/luciusarch/ResearchHub/actions/runs/46742778599) · [Main CI](https://github.com/luciusarch/ResearchHub/actions/runs/46743870331)

## Ortam ve yorum sınırları

Her iki koşu PostgreSQL 18.6, Linux x86-64 ve Docker kullandı. 15 PostgreSQL ayarı birebir eşleşti. Paylaşılan tampon 128 MB, çalışma belleği 4 MB, blok 8.192 bayt, JIT açık ve I/O zamanlaması kapalı. Benchmark şeması iki ortamda `0020_audit_enforcement`. Windows WSL2 çekirdeği `6.6.87.2-microsoft-standard-WSL2`, runner’a görünen 16 CPU ve cgroup değerleri `cpu.max=max 100000`, `memory.max=max`. Docker VM 16 CPU ve 3.961.720.832 bayt (~3,69 GiB) bildirdi. Bu VM değeri runner cgroup limitinden ayrı bir gözlem. Altı küme, 8 GiB önerisinin altında tamamlandı.

Bulut çekirdeği `6.18.64`, runner’a görünen beş CPU, dört CPU eşdeğeri kota ve 32 GiB cgroup limiti. Bulut ölçümünde geçici PostgreSQL için tmpfs ayrıca Docker üzerinden gözlendi. Ayrı PostgreSQL konteyner kotası gözlenmedi. Her iki makine kaydında host CPU modeli ve doğrudan depolama alanı bilinmiyor. Windows PostgreSQL depolama ortamı için ek ölçüm yok. Mutlak ortam süreleri donanım, depolama, önbellek ve çalışma sırasından etkilenir. Sonuçların geçerlilik alanı bu sentetik, sıcak önbellekli PostgreSQL deneyidir. [Windows ortamı](windows/full/environment.json) · [Docker VM kaydı](windows/docker-resources.txt) · [Bulut ortamı](environment.json)
