# RH-002 Windows doğrulaması

Proje sahibinin 30 Kasım 2026'da paylaştığı beş Windows Docker Desktop ve tarayıcı ekran görüntüsü incelendi. Tarayıcı görüntüleri ön yüzün çalıştığını, API bağlantısının açık kaldığını ve veritabanı göstergesinin kesinti sırasında `Erişilemiyor`, toparlanma sonrasında `Bağlı` olduğunu gösteriyor. Sağlıklı sistem ve toparlanma etiketleri proje sahibinin dosya eşlemesine dayanıyor. Tarayıcı görüntülerinde çekim saati görünmüyor.

| Özgün dosya adı | Arşiv adı | Görüntüde gözlenen sonuç |
|---|---|---|
| `Ekran görüntüsü 2026-11-30 121606.png` | [01-system-healthy.png](01-system-healthy.png) · 1892 × 876 | ResearchHub ön yüzü `Çalışıyor`, API ve veritabanı `Bağlı`. |
| `Ekran görüntüsü 2026-11-30 121501.png` | [02-database-outage.png](02-database-outage.png) · 1890 × 878 | Ön yüz `Çalışıyor`, API `Bağlı`, veritabanı `Erişilemiyor`. |
| `Ekran görüntüsü 2026-11-30 122014.png` | [03-database-recovery.png](03-database-recovery.png) · 1897 × 850 | ResearchHub durum ekranı tekrar iki bağlantıyı da `Bağlı` gösteriyor. |
| `Ekran görüntüsü 2026-11-30 122107.png` | [04-database-persistence.png](04-database-persistence.png) · 1171 × 478 | `docker compose restart db` ve sağlık bekleme komutundan sonra `alembic_version` sorgusu bir `0001_bootstrap` satırı döndürüyor. Alembic `0001_bootstrap (head)` gösteriyor. |
| `Ekran görüntüsü 2026-11-30 122123.png` | [05-docker-services.png](05-docker-services.png) · 1183 × 616 | `docker compose ps` üç servisi `healthy` gösteriyor. Aynı terminalde `0001_bootstrap (head)` doğrulaması da görünüyor. |

Windows Compose çıktısında backend ve frontend sırasıyla `127.0.0.1:8000` ve `127.0.0.1:5173` üzerinde. DB satırı `postgres:18.6-bookworm` imajını ve yalnız kapsayıcı portu `5432/tcp` değerini gösteriyor. Gerçek PostgreSQL sunucu sürümü bulut Linux sorgusu ve GitHub Actions entegrasyon testiyle doğrulandı.

## Kanıt kapsamı

Windows görüntüleri tarayıcı durumlarını, yeniden başlatmayı, migration kaydının kalıcılığını ve Docker sağlık durumunu belgeliyor. HTTP durum kodları için bulut Linux ölçümleri kullanılır. O ölçümlerde kesinti sırasında readiness 503, liveness 200, toparlanmadan sonra readiness 200 döndü. Proje sahibinin ZIP arşivindeki beş görsel, tabloda verilen arşiv adlarıyla geldi. Geçerli PNG olarak açıldılar ve çözünürlükleri kontrol edildi. Dosyalar ZIP girdileriyle bayt düzeyinde eşleşiyor. Görüntülerde parola veya belirteç görülmedi.

GitHub Actions `Development checks`, PR #2 başı `5e33939` üzerinde başarıyla tamamlandı. Compose doğrulaması, kilitli kurulum, backend birim ve PostgreSQL entegrasyon testleri, Alembic, TypeScript, Vitest, Vite üretim derlemesi ve API proxy kontrolü bu koşunun kapsamındadır. [GitHub Actions koşusu](https://github.com/luciusarch/ResearchHub/actions/runs/46250741705) · [Bulut Linux kanıtı](../../RH-002.md)
