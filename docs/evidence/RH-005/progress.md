# RH-005 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | `828f3e056ab412a781af6f03b013a0a3f522edce` üzerinde `db/rh-005-seed` açıldı. PR #7 ile RH-004 uygulaması ve Windows kapanışı main geçmişinde. RH-002–004 ve AC-01–04 VERIFIED. |
| Üretici | Smoke, demo ve scale üreticisi kurtarıldı. Aynı parametrelerle Python nesne eşitliği ve farklı seed ile içerik değişimi üç profilde doğrulandı. |
| Yükleme ve doğrulama | Ayrı DB adı, READ COMMITTED, tüm alan tablolarında sıralı kilit ve içerik karşılaştırması uygulandı. İlk PostgreSQL denemesinde FK sırası başvuru için gerekli lider ilişkisini öne almıyordu. Üreticinin iş bağımlılıklarını içeren sırası kullanıldı. Başvuru lider ilişkisi yazıldıktan sonra ekleniyor. |
| Test, inceleme ve teslim | Önceki 47 RH-004 testi ve frontend kontrolleri geçti. PostgreSQL 18.6 üzerinde `pytest -q -x -p no:cacheprovider tests/seed` ile 19 test geçti. Nihai imajla tam regresyon ve CLI demo kanıtı sırada. |
