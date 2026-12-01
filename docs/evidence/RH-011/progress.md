# RH-011 · İlerleme

Taban `e6942aa6b7c8e093cea00d6964aaca89a6ed2df1`, PR #19 ve RH-010 Windows kapanışını içeriyor. Dal `perf/rh-011-benchmarks`.

| Nokta | Durum | Geri kazanım |
|---|---|---|
| A | Deney protokolü, zorunlu indeks envanteri ve aday hipotezleri | `git log --grep='checkpoint A'` |
| B | 11 odaklı test geçti. Küçük dengeli smoke verisinde 1.000 görev, 134 audit olayı ve aynı mantıksal parmak izi görüldü. | `git log --grep="checkpoint B"` |
| C | 6 veri kümesi, 156 okuma bloğu, 1.092 ölçüm, 6 baseline yazma bloğu. Örnek planlar ve SHA-256 envanteri yayımlandı. | `git log --grep="checkpoint C"` |
| D | Birleşik 84 okuma bloğu ve altı geri alınan yazma bloğu ölçüldü. Dört indeks seçildi, 0021 ve katalog doğrulandı. | `git log --grep="checkpoint D"` |
| E | 240 blok sıkılaştırılmış kanıt denetimini geçti. Aynı kontrol toplamlarıyla değiştirilen ölçüm aktörü artık reddediliyor. Yetki sınırları ve makine çıktısında mahremiyet incelendi. | `git log --grep="checkpoint E"` |
| F | 222 backend ve 4 frontend testi, Alembic head ve drift, Compose sağlığı, belge ve son kanıt denetimi | `git log --grep="checkpoint F"`. İlk teslimde Windows ve CI açıktı. |
| Kapanış | Windows tam koşusu, bağımsız ham plan ve arşiv denetimi, PR ve main CI başarılı. RH-011 ve AC-05 VERIFIED | [Windows karşılaştırması](windows-comparison.md) |

Küme ayrı bir geçici PostgreSQL 18.6 konteyneridir. Canlı geliştirme veritabanı ve Docker volume’ları korunur.

A commit’i `4fe10322b4265ea0f28287e2db2a2854be822606`. Başlangıç kataloğunda 29 zorunlu indeks var. Smoke parmak izi `4369e790cb6e781e9c6b27c42a63472a7eddb2de7398de3bc8bb178ac2f0a4db`. Yerelde `/tmp/rh011/results/smoke` önceki sınırlı koşumun ayrı kanıtı. Tam koşuda 6 ayrı ölçek/dağılım ve her blokta 2+7 sorgu kullanılacak.

B commit’i `918656bc0e5e14f2c683d734b1637f355cdf6fb7`. C artefaktları aynı dizinde `benchmark-results.json`, `plans-*.json.gz` ve `manifest.json`. Yerel `/tmp/rh011/results/candidates` veritabanı kimliklerini ve D için tekrar kullanılabilecek altı geçici DB kaydını içerir.

| Ölçek / dağılım | Görev | Mantıksal parmak izi |
|---|---:|---|
| small / balanced | 1000 | `4369e790cb6e781e9c6b27c42a63472a7eddb2de7398de3bc8bb178ac2f0a4db` |
| small / skewed | 1000 | `b7bbd2c8d270f8f1a1c0474b80a64e7ab7c0f8ffd6515e382974825a73f4a8b2` |
| medium / balanced | 10000 | `fd6d459e304cefaa3a464da356197407475709e23d794f607ffd4b4bd0e6060e` |
| medium / skewed | 10000 | `a576b0e68cc53ebc11a4edfefe6b0343231b93ce10637e174efd4f8c40738b83` |
| large / balanced | 100000 | `45fa6b372a80bdb59d4fb3ee6e90f32858883cc8525af853681c2e2b5c28a517` |
| large / skewed | 100000 | `0bf8b2383191925b508b9485927112d0d7a76eee340f9e631877f8a8fbb0d433` |

C commit’i `4a772f6ac48aa0f4860eb08919a331241f059ee0`. D commit’i `4abcd8af5c64897c006af2d00001e86c255989b2`. Birleşik sonuçlarda toplam 240 okuma bloğu (1.680 ölçüm) ve 12 yazma bloğu (84 ölçüm). [SHA-256 envanteri](manifest.json) · [Aday kararları](index-decisions.md)

E commit’i `2b150a312ade14c365dbf20b5af0739dbdf19032`. Odaklı 12 test 7,07 saniyede geçti. PowerShell kılavuzundaki smoke komutunun Linux eşdeğeri PostgreSQL 18.6 ile bir küçük dengeli kümede 14 blok ve manifest dışında 18 artefakt üretti. Tam bulut ölçümleri tekrar çalıştırılmadı. [Bulut kanıtı](../RH-011.md) · [Windows kılavuzu](../RH-011-windows.md)

Teslim incelemesinde Python optimizasyonu açıkken ölçüm yetki doğrulamasının atlandığı yeniden üretildi. Testteki geçici PostgreSQL, yanlış aktöre 134 audit satırı verirken eski denetim sıfır bildirdi. Çalışma zamanı kontrolleri açık hatalar veriyor ve SQL’den okunan gerçek değerleri yansıtıyor. Doğru ve yanlış rol, standart ve optimize çalışma modlarında sınandı. Son odaklı paket 12 test, 10,09 saniye. Ölçüm Python optimizasyonu kapalıyken yapıldı ve ölçüm blokları geçerli.

Kapanış tabanı `4aa181ea97936649c107c2153a57c0bfbd908d18`, uygulama `1cfe8a4f06afa7c24aa3d870198c0a759474d25a`. Windows ZIP’ten 185 özgün dosya ve 172 manifest girdisi doğrulandı. Altı kümede her ortam için 240 okuma ve 12 yazma bloğu yeniden hesaplandı. 12 Windows testi 5,83 saniyede geçti. Bulut manifesti birleşen commit’teki tarihsel dosya kümesini kapsar. [Windows envanteri](windows/artifact-inventory.tsv) · [Main CI](https://github.com/luciusarch/ResearchHub/actions/runs/46743870331)
