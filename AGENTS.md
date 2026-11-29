# ResearchHub mühendislik kuralları

Amaç, öğrenciler ve akademisyenler için gerçek PostgreSQL verisine dayanan araştırma ve proje yönetimi sunmak ve [on akademik ölçütü](docs/ACCEPTANCE_MATRIX.md) kanıtlamaktır.

- Değişiklikten önce ilgili gereksinimleri, ADR'leri, SQL sözleşmelerini ve kabul kriterlerini okuyun. Görev kapsamını koruyun. Onaylı veritabanı sözleşmelerini sessizce değiştirmeyin.
- PostgreSQL 18, SQL/PLpgSQL, FastAPI, SQLAlchemy 2, Psycopg, Pydantic, Alembic, React, TypeScript, Vite ve Compose mimari temelidir. Tek dağıtılabilir API ve tek ilişkisel veritabanı kullanın. Sürümleri doğrulayın ve tekrar üretilebilir biçimde sabitleyin.
- `database/` sürümlemeli Alembic şemasının, `backend/` API'nin, `frontend/` arayüzün, `tests/` ortak doğrulamanın, `docs/` Türkçe akademik belgelerin evidir. İngilizce tanımlayıcı ve kod yorumları kullanın. SQL adları snake_case, prosedürler sp_, görünüm ve fonksiyonlar v_ ve fn_ önekli olsun.
- Alembic revizyonları tek şema kaynağıdır. ORM eşlemeleri ve elle yazılmış PostgreSQL SQL'i aynı sözleşmeyi izler. Akademik ölçütleri yalnız uygulama koduyla karşılamayın. Gerçek CREATE PROCEDURE/CALL, CREATE VIEW ve CREATE FUNCTION kullanın.
- En az yetki, RLS, minimum veri ve parametrik sorgular uygulayın. Tarayıcı kontrollü serbest SQL, üretim kişisel verisi ve sürüm kontrolünde sır kullanmayın. Sırları test çıktısına da yazmayın.
- API iş kurallarını ve eşzamanlılık davranışını gerçek PostgreSQL üzerinde olumlu ve olumsuz testlerle doğrulayın. Kanıt komutunu, revizyonu, sürümü, veri boyutunu ve gerçek sonucu kaydedin. Test, ölçüm, commit, zaman damgası veya kanıt uydurmayın. Kaynak atıflarını doğrulanabilir tutun.
- Dal biçimi `<tür>/rh-<no>-<kısa-ad>`, commit biçimi `<tür>(RH-<no>): <eylem>`. PR görev, değişiklik, doğrulama, risk ve varsa geçiş/geri alma adımlarını içersin. Doğrulanmamış değişiklikleri main'e birleştirmeyin.
- Tamamlanma için kabul kriterleri ve kanıtları incelenmiş, gerçek sınırlamalar yazılmış, [durum](docs/PROJECT_STATUS.md) ve [izlenebilirlik](docs/ACCEPTANCE_MATRIX.md) güncellenmiş olmalı. PLANNED, IN_PROGRESS, IMPLEMENTED, TESTED, VERIFIED ve BLOCKED aşamalarını gözleme göre ayırın.
- RH-001 belgeleme görevidir. Çalışma zamanı, SQL nesnesi ve proje yönetim entegrasyonu sonraki görevlere aittir.
