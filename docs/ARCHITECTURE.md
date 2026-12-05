# Önerilen mimari

Tarayıcı → HTTPS → FastAPI modüler monolit → Psycopg/SQLAlchemy işlem katmanı → PostgreSQL 18. React route bileşenleri, TanStack Query ile salt sunucu kaynaklarını önbellekler. FastAPI Pydantic doğrulaması, kimlik, hata çevirisi ve işlem sınırına sahiptir. PostgreSQL ilişkisel bütünlüğü, eşzamanlı iş kurallarını, görünür alanları ve toplulaştırmayı yürütür. Gözlemevi sabit rapor kimlikleriyle önceden tanımlı metaveri ve temizlenmiş kanıt dosyalarına ulaşır.

| Katman | Mimari temel ve sonraki aşamalar |
|---|---|
| Veritabanı | PostgreSQL 18.x, SQL, PL/pgSQL, yerel RLS |
| API | Python 3.12, FastAPI 0.115+, Pydantic 2.x, SQLAlchemy 2.0.x, Psycopg 3.x, Alembic 1.x, Argon2id ve JWT |
| Web | Node 22 LTS (en az 22.12), React 19, TypeScript 5.x, Vite 7, Tailwind 4, React Router 7, TanStack Query 5, Recharts 3, Lucide, klavye destekli dnd-kit adayı |
| Kalite | Docker Compose v2, GitHub Actions, Pytest, uyumlu Vitest ve Playwright |

RH-002'nin doğrulanmış paket ve imaj sürümleri [doğrulama kaydında](evidence/RH-002.md) yer alır. API ve DB ayrı servisler, frontend geliştirme sunucusu üçüncü süreçtir. Alembic revizyonları yerel nesneler dahil tek şema kaynağıdır.

[Tasarım kararları](architecture/README.md) · [Diyagramlar](diagrams/README.md) · [Veritabanı](DATABASE_DESIGN.md)

## RH-002 geliştirme uygulaması

Compose üç servis başlatır. PostgreSQL 18, API ile paylaşılan iç veri ağında ve kalıcı bir volume üzerinde çalışır. FastAPI ve Vite ayrı bir ağda haberleşir. Ana makinede yalnız API ve Vite portları loopback'e açılır. Tarayıcı durum ekranı liveness ve PostgreSQL readiness isteklerini Vite proxy'si üzerinden gönderir.

Alembic, bağlantı ayarlarını API ile paylaşır. Geliştirici komutuyla önce `0001_bootstrap`, ardından RH-003 alan revizyonları uygulanır. `Base.metadata` 20 tablo eşlemesini kaydeder ve katalogla karşılaştırılır. [Kurulum kılavuzu](DEVELOPMENT_SETUP.md) ve [RH-002 doğrulaması](evidence/RH-002.md) sürüm pinlerini ve kontrolleri belgeler.

RH-022 için canlı katalog ve arşivlenmiş planlar aynı FastAPI dağıtımının korumalı Gözlemevi uçlarından okunur. Katalog `rh_app` bağlantısını, arşiv sabit SHA-256 ile doğrulanan paket verisini kullanır. [Sözleşme](DATABASE_OBSERVATORY.md)
