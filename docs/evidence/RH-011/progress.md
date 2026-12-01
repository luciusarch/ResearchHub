# RH-011 · İlerleme

Taban `e6942aa6b7c8e093cea00d6964aaca89a6ed2df1`, PR #19 ve RH-010 Windows kapanışını içeriyor. Dal `perf/rh-011-benchmarks`.

| Nokta | Durum | Geri kazanım |
|---|---|---|
| A | Deney protokolü, zorunlu indeks envanteri ve aday hipotezleri | `git log --grep='checkpoint A'` |
| B | 11 odaklı test geçti. Küçük dengeli smoke verisinde 1.000 görev, 134 audit olayı ve aynı mantıksal parmak izi görüldü. | `git log --grep="checkpoint B"` |
| C–F | Bekliyor | Son checkpoint ve geçerli ölçüm dosyalarını kontrol edin. |

Küme ayrı bir geçici PostgreSQL 18.6 konteyneridir. Canlı geliştirme veritabanı ve Docker volume’ları korunur.

A commit’i `4fe10322b4265ea0f28287e2db2a2854be822606`. Başlangıç kataloğunda 29 zorunlu indeks var. Smoke parmak izi `4369e790cb6e781e9c6b27c42a63472a7eddb2de7398de3bc8bb178ac2f0a4db`. Yerelde `/tmp/rh011/results/smoke` önceki sınırlı koşumun ayrı kanıtı. Tam koşuda 6 ayrı ölçek/dağılım ve her blokta 2+7 sorgu kullanılacak.
