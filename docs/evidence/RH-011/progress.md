# RH-011 · İlerleme

Taban `e6942aa6b7c8e093cea00d6964aaca89a6ed2df1`, PR #19 ve RH-010 Windows kapanışını içeriyor. Dal `perf/rh-011-benchmarks`.

| Nokta | Durum | Geri kazanım |
|---|---|---|
| A | Deney protokolü, zorunlu indeks envanteri ve aday hipotezleri | `git log --grep='checkpoint A'` |
| B–F | Bekliyor | Son checkpoint ve geçerli ölçüm dosyalarını kontrol edin. |

Küme ayrı bir geçici PostgreSQL 18.6 konteyneridir. Canlı geliştirme veritabanı ve Docker volume’ları korunur.
