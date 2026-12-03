# Veritabanı

Alembic tek şema kurulum yoludur. RH-003 alan şemasını `0001_bootstrap` üzerine kurar. SQLAlchemy eşlemeleri `backend/app/db/models/` altındadır. RH-004, `0008_currency_codes` üzerine `0009_integrity`, `0010_work_integrity` ve `0011_finance_applications` revizyonlarını kurar. Üretim yetkilendirmesi RH-009 ve RH-010 kapsamındadır. [Veri sözlüğü](../docs/DATA_DICTIONARY.md) · [Yazım kuralları](../docs/DATA_INTEGRITY.md) · [Windows doğrulaması](../docs/evidence/RH-004-windows.md)

Depo kökünde, Compose servisleri çalışırken:

```bash
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
docker compose exec -T backend alembic -c ../database/alembic.ini check
docker compose exec -T db sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_schema.sql
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/schema
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/integrity
```

RH-005, Alembic head uygulanmış ayrı bir `researchhub_seed_` hedefinde sentetik alan verisi yükler. Şema kurulumunu Alembic yönetir. [Yükleme, doğrulama ve Windows kanıtı](../docs/SEED_DATA.md)

RH-006, `0012_business_procedures` ile beş iş prosedürü kurar. `inspect_procedures.sql` gerçek imzaları, yetkileri ve tanımları sorgular. `tests/procedures` paketi geçici PostgreSQL veritabanında CALL ve migration çevrimini sınar. [Sözleşme ve komutlar](../docs/STORED_PROCEDURES.md)

RH-007, `0013_reporting_views` ile sekiz raporlama görünümü kurar. `inspect_views.sql` sütun türlerini, bağımlılıkları, ACL’leri ve SQL tanımlarını sorgular. `tests/views` geçici veritabanında kurulum, geri dönüş, görünüm greni ve işlem görünürlüğünü sınar. [Rapor sözleşmeleri ve komutlar](../docs/DATABASE_VIEWS.md)

RH-008, `0014_business_functions` ile dört kanonik işlev kurar ve maskeli öğrenci görünümünü e-posta işlevine bağlar. `inspect_functions.sql` imza, volatilite, izin, SQL tanımı ve görünüm bağımlılıklarını sorgular. `tests/functions` geçici veritabanında hesap, maske, yetki ve görünümün geri dönüşünü sınar. [İşlev sözleşmeleri ve komutlar](../docs/USER_DEFINED_FUNCTIONS.md)

Katalog betiği oturumluk görünüm kullanır ve işlemi geri alır. Sürüm tablosunu ayrı gösterir. Alan tablolarının kolonlarını, kısıtlarını ve indekslerini, yerel tetikleyicileri ve iç bütünlük işlevlerini listeler. Katalog incelemesi geliştirici erişimiyle yürütülür.

Şema ve bütünlük testleri yetkili geliştirme bağlantısıyla `template0` üzerinden benzersiz geçici veritabanları oluşturur. Geri dönüş ve sentetik test yazımları bu veritabanlarında çalışır. RH-004 revizyonları mevcut veriyi önceden denetler ve ihlal durumunda hata ile geri alınır. Düzeltilecek veriyi ve ilgili kuralı inceleyip yeniden yükseltin. RH-004’ten RH-003’e dönüş tetikleyici, fonksiyon, ek CHECK ve kısmi indeksi kaldırır. Daha eski tablolama revizyonlarına dönüş ilgili tablolardaki veriyi de kaldırabilir. Normal geliştirme veritabanında yalnız ileri geçişi uygulayın.


## RH-009 yetki kurulumu

Küme düzeyindeki roller `provision_roles.sql` ile bir kez oluşturulur ve her çalıştırmada nitelikleri doğrulanır. Şema mülkiyeti, politika, ACL, komut ve rapor tanımları Alembic’te `0015_authorization_roles → 0016_row_security → 0017_authorized_commands → 0018_authorized_reports` sırasındadır. Başlangıç rolü, ileri geçiş ve seed için ayrı yönetim bağlantısıdır. Temel Compose hizmetleri açıkken aşağıdaki komutlar kullanılır.

```bash
docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/provision_roles.sql
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_authorization.sql
```

0014’e geri geçiş yalnız geçici DB’de sınandı. Küme rolleri diğer veritabanlarına ait olabileceği için kaldırılmaz. Kısıtlı uygulama, seed ve küme yöneticisi için farklı kimlik sözleşmesini izleyin. [Güvenlik ve izinler](../docs/AUTHORIZATION.md) · [Kurulum](../docs/DEVELOPMENT_SETUP.md)

## RH-010 maske ve audit

`0019_production_masking` kanonik maske görünümünü ve kaynak politikasını, `0020_audit_enforcement` geçmiş audit ön denetimini, iki tetikleyiciyi ve yönetici metadata raporunu ekler. Küme rol hazırlığı ve ileri Alembic akışı aynıdır. Katalog için `database/inspect_masking_audit.sql` kullanılır. Geri alma, geçici DB’de önceki tanım ve ACL’leri geri yükler ve mevcut audit satırlarını korur. Tarihsel ihlal durumunda önce ayrı kopyada sınıf ve adedi inceleyin. [Windows komutları](../docs/evidence/RH-010-windows.md) · [Olay sözleşmesi](../docs/MASKING_AND_AUDIT.md)

`0021_performance_indexes`, `0020_audit_enforcement` üzerine dört isteğe bağlı B-tree ekler. Standart indeks oluşturma tablo yazımlarını bekletebilir. Dolu ve yoğun bir DB’de bakım penceresi planlanmalıdır. Geri alma dört isteğe bağlı indeksi kaldırır ve geçici DB’de sınandı. 29 zorunlu indeks, 20 tablo ve yetki yapısı korunur. `database/inspect_performance.sql` tanımları, geçerlilik, PK/UNIQUE, boyut ve tarama sayısını listeler. [Aday kararları](../docs/evidence/RH-011/index-decisions.md) · [Doğrulama](../docs/evidence/RH-011.md)

`0022_authentication_access` iki küme rolü için ön denetim, ayrı credential şeması, dar işlev ACL’i ve bir FORCE RLS politikası ekler. Önce `database/provision_roles.sql` çalıştırılır. Yönetilen rollerin giriş bilgileri depo dışındadır. `database/inspect_authentication.sql` yalnız katalog ve ACL kayıtlarını okur. [Kimlik ve işletim sözleşmesi](../docs/AUTHENTICATION.md)

## RH-019 öneri kataloğu

`0023_recommendation_consent` için önce rol sağlama betiği çalıştırılır. `0024_recommendation_scoring` iki kanonik salt okuma işlevini ve bunların dar güvenlik geçitlerini ekler. Katalog çıktısı kişisel veri içermez.

```bash
docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/provision_roles.sql
docker compose exec -T backend alembic -c ../database/alembic.ini upgrade head
docker compose exec -T backend alembic -c ../database/alembic.ini current --check-heads
docker compose exec -T backend alembic -c ../database/alembic.ini check
docker compose exec -T db sh -ec 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < database/inspect_recommendations.sql
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q -s tests/recommendations
```

`0024 → 0023` rıza geçmişini korur. `0023 → 0022` kayıtlı rıza veya geçmiş varsa `23514` ile durur. Geçiş denemeleri tek kullanımlık veritabanları içindir. [Rıza ve puan sözleşmesi](../docs/TEAM_RECOMMENDATION.md)
