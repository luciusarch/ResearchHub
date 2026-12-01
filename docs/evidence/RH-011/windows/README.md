# RH-011 · Özgün Windows tam deney arşivi

Windows Docker Desktop koşusu `1cfe8a4f06afa7c24aa3d870198c0a759474d25a` üzerinde alındı. Kaynak ZIP 542.633 bayt ve SHA-256 değeri `326fb6150c63f60bc8a2749d29f0d32c3b5f3b9afc66e2414b3fbe58a7f33d11`. ZIP CRC denetimi geçti. [Uygulama PR #20](https://github.com/luciusarch/ResearchHub/pull/20)

Arşivin 185 özgün dosyası bu dizinde. Üst düzeyde 12 dosya, `full/` altında 173 dosya var. `full/` içindeki 172 manifest girdisi 78 okuma gzip planı, 12 yazma gzip planı, 78 checkpoint JSON’u ve dört JSON özetinden oluşur. `full/manifest.json` bu listenin dışındaki 173. dosyadır. Aşağıdaki TSV, 185 özgün girdinin tamamını, bayt uzunluklarını ve SHA-256 değerlerini listeler. README, TSV ve Git öznitelikleri kapanış sırasında üretildi. [Dosya envanteri](artifact-inventory.tsv) · [Özgün iç manifest](full/manifest.json)

ZIP’teki ters eğik çizgiler dosya yollarında normalleştirildi. Mutlak, sürücü nitelemeli, üst dizine çıkan, normal dosya dışındaki aygıt veya bağlantı türündeki ve yinelenen yollar denetlendi. Dosya içerikleri özgün UTF-8, CRLF ve gzip baytlarıyla çıkarıldı. ZIP, çıkarılan dosyalar, Git index blob’ları ve commit blob’ları 185 dosyanın tamamında bayt düzeyinde karşılaştırıldı. Tüm JSON dosyaları ayrıştırıldı ve 90 gzip dosyasının bütünlüğü açılarak doğrulandı. Açık metin, JSON ve açılmış gzip içerikleri erişim anahtarı, bağlantı dizesi, özel yol ve kişisel temas değeri açısından incelendi.

| Üst düzey dosya | Bayt | Gözlem |
|---|---:|---|
| [alembic-check.txt](alembic-check.txt) | 37 | `No new upgrade operations detected.` |
| [benchmark-log.txt](benchmark-log.txt) | 554 | Altı küme, her kümede 40 blok |
| [benchmark-validation.txt](benchmark-validation.txt) | 34 | `240 measurement blocks validated` |
| [catalog.txt](catalog.txt) | 6.055 | `0021_performance_indexes`, 33 indeks |
| [commit.txt](commit.txt) | 42 | Tam Git SHA |
| [docker-resources.txt](docker-resources.txt) | 32 | 16 CPU, 3.961.720.832 bayt |
| [health.json](health.json) | 99 | Backend canlı `alive`, backend hazır ve frontend proxy `ready` |
| [performance-tests.txt](performance-tests.txt) | 101 | `12 passed in 5.83s` |
| [revision-after.txt](revision-after.txt) | 33 | Komut sonrası `0021_performance_indexes (head)` |
| [revision-before.txt](revision-before.txt) | 33 | Komut öncesi `0021_performance_indexes (head)` |
| [role-provisioning.txt](role-provisioning.txt) | 83 | Yönetilen rol işlemi `COMMIT` ile tamamlandı |
| [services.txt](services.txt) | 875 | Üç sağlıklı servis, PostgreSQL 18.6 imajı |

Özgün Windows ölçümünde geliştirme DB’si başlangıçta zaten `0021` başındaydı. Benchmark’ın geçici DB’leri `0020` şemasında ölçüldü. Dolu geçici DB’nin `0020 → 0021 → 0020 → 0021` geçişi 12 odaklı test içindeki migration yaşam döngüsü testine dayanıyor. Boş DB’den alan şeması ve güncel head kurulumu ayrıca CI şema ve Alembic adımlarında doğrulandı. [Migration testi](../../../../backend/tests/performance/test_migration.py) · [Main CI](https://github.com/luciusarch/ResearchHub/actions/runs/46743870331)

Paket `phase=full`, tohum 42 ve `2026-01-01T00:00:00+00:00` referansıyla altı veri kümesinde 1.680 saklanmış okuma ve 84 saklanmış yazma planı içerir. İki ısınma yapılandırmada kayıtlıdır. Bağımsız istatistik hesabı saklanan yedi ölçümden yapılır. 12 Windows testi, 226 bulut testi ve ölçüm gözlemleri ayrı envanterlerdir. [Windows sonuçları](full/benchmark-results.json) · [Windows ortamı](full/environment.json) · [Bağımsız karşılaştırma](../windows-comparison.md)
