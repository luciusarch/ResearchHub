# Veritabanı

Alembic tek şema kurulum yoludur. RH-003 alan şemasını `0001_bootstrap` üzerine kurar. SQLAlchemy eşlemeleri `backend/app/db/models/` altındadır. Üretim yetkilendirmesi RH-009 ve RH-010 kapsamındadır. [Veri sözlüğü](../docs/DATA_DICTIONARY.md) · [Migration grafiği, katalog ve Windows doğrulaması](../docs/evidence/RH-003.md)

Depo kökünde, Compose servisleri çalışırken:

```bash
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
docker compose exec -T backend alembic -c ../database/alembic.ini check
docker compose exec -T db sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_schema.sql
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/schema
```

Katalog betiği oturumluk görünüm kullanır ve işlemi geri alır. Sürüm tablosunu ayrı gösterir. Alan tablolarının kolonlarını, kısıtlarını ve indekslerini listeler. API hiçbir katalog sorgusu sunmaz.

Şema testleri yetkili yerel geliştirme bağlantısıyla `template0` üzerinden benzersiz bir `rh003_test_…` veritabanı oluşturur. Yıkıcı geri dönüş ve fixture yazıları bu veritabanında çalışır. Test sonunda geçici DB silinir. Domain revizyonlarının downgrade işlemleri o revizyondaki tabloları ve satırları kaldırır. Normal geliştirme veritabanında yalnız ileri geçişi uygulayın.
