# ResearchHub

**From Ideas to Impact.**

ResearchHub, akademik araştırma, ekip oluşturma ve proje yönetimi için PostgreSQL tabanlı bir üniversite projesidir. RH-002 geliştirme ortamı PostgreSQL 18, FastAPI ve React durum ekranını Docker Compose ile başlatır.

Windows PowerShell'de depo kökünden çalıştırın.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d
docker compose ps
```

Durum ekranı `http://localhost:5173`, API belgeleri `http://localhost:8000/docs` adresindedir. Yerel ayarlar, migration ve test komutları [geliştirme kılavuzunda](docs/DEVELOPMENT_SETUP.md) yer alır.

- [Vizyon](docs/PROJECT_VISION.md), [gereksinimler](docs/REQUIREMENTS.md) ve [SRS](docs/SRS.md)
- [Mimari](docs/ARCHITECTURE.md), [veritabanı tasarımı](docs/DATABASE_DESIGN.md) ve [güvenlik](docs/SECURITY.md)
- [Kabul matrisi](docs/ACCEPTANCE_MATRIX.md), [yol haritası](ROADMAP.md) ve [proje durumu](docs/PROJECT_STATUS.md)
- [Araştırma denetimi](docs/RESEARCH_AUDIT.md) ve [kaynak manifestosu](docs/research/MANIFEST.md)

Alembic, RH-003’ün 20 alan tablosunu ve RH-004’ün PostgreSQL yazım kurallarını kurar. Compose servisleri hazır olduğunda depo kökünde `docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head` çalıştırın. [Veri sözlüğü](docs/DATA_DICTIONARY.md) · [Veritabanı bütünlüğü](docs/DATA_INTEGRITY.md) · [Windows doğrulaması](docs/evidence/RH-004-windows.md)

Geliştirme için sentetik araştırma verisi ve Windows kanıt adımları [RH-005 veri kılavuzunda](docs/SEED_DATA.md) yer alır. Yükleme ayrı bir PostgreSQL veritabanında gerçekleştirilir.

Oturum açıldıktan sonra yetkili projenin ekibi, Kanban görevleri ve araştırma bilgileri tek çalışma alanından izlenebilir. [Çalışma alanı](docs/PROJECT_WORKSPACE.md) · [Tarayıcı doğrulaması](docs/evidence/RH-017.md)

Yetkili aktörler proje bütçesini, gider kayıtlarını ve yerel gider onayını Bütçe Yönetimi ekranından kullanır. [Finans sözleşmesi](docs/BUDGET_MANAGEMENT.md)

Araştırma Kütüphanesi proje kaynaklarını, Mentor Merkezi danışman görüşmelerini ve tamamlanmış geri bildirimi sunar. İki modülün PostgreSQL, API ve Chromium kabulü bulutta tamamlandı. [Kullanım ve sözleşme](docs/LIBRARY_MENTOR.md) · [Bulut kanıtı](docs/evidence/RH-020.md) · [Windows kılavuzu](docs/evidence/RH-020-windows.md)

Lisans için [LICENSE](LICENSE) dosyasına bakın.

[RH-017 özgün Windows çalışma alanı ve Kanban doğrulaması](docs/evidence/RH-017/windows/README.md).

[RH-018 özgün Windows bütçe doğrulaması](docs/evidence/RH-018/windows/README.md).

[RH-019 özgün Windows ekip önerisi kabulü](docs/evidence/RH-019/windows/README.md).

RH-020 bağımsız Windows kabulü doğrulandı. [Windows kanıtı](docs/evidence/RH-020/windows/README.md)

RH-021 yetkili analitik ve başarı raporlarının bulut kabulünde 587 benzersiz test geçti. [Rapor sözleşmesi](docs/ANALYTICS.md) · [Bulut kanıtı](docs/evidence/RH-021.md) · [Windows PowerShell 5.1 kılavuzu](docs/evidence/RH-021-windows.md)

RH-021 bağımsız Windows kabulü doğrulandı. [Windows kanıtı](docs/evidence/RH-021/windows/README.md)

RH-022 Gözlemevi, yönetici oturumunda canlı katalog ve RH-011 deney arşivini ayrı API okumalarından sunar. [Sözleşme](docs/DATABASE_OBSERVATORY.md) · [Kabul kanıtı](docs/evidence/RH-022.md)

RH-022 bağımsız Windows kabulü, arşiv bütünlüğü ve bulut gözlem karşılaştırması doğrulandı. [Windows kanıtı](docs/evidence/RH-022/windows/README.md)

RH-023 Yönetim Merkezi, güncel admin rolüyle sınırlı hesap yönetimi ve audit metadata’sı sunar. Öz parola değişikliği Ayarlar ekranındadır. [Yönetim sözleşmesi](docs/ADMINISTRATION.md)

RH-023 bağımsız Windows kabulü, 111 mevcut test tekrarı, arşiv bütünlüğü ve 391 gözlemlik bulut karşılaştırması doğrulandı. [Windows kanıtı](docs/evidence/RH-023/windows/README.md)

RH-024 çekirdek uçtan uca bütünleşik kabul paketi (5 yeni Chromium, 3 yeni Node testi) PR #47 ve Main CI üzerinde başarıyla çalıştı; bağımsız Windows’ta 119 test tekrarı ve 412 gözlem karşılaştırması doğrulandı. 644 benzersiz envanterden güncel CI’da 643 test çalıştı; tam demo seed yeniden koşusu ve kapsam sınırlılıkları RH-025/RH-026’ya açıktır. Akademik kapanış PR ve Main CI nihai yayın kapılarıdır. [Sözleşme](docs/CORE_E2E_ACCEPTANCE.md) · [Kanıt](docs/evidence/RH-024.md) · [Windows doğrulaması](docs/evidence/RH-024/windows/README.md)
