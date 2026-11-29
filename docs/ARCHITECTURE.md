# Önerilen mimari

Tarayıcı → HTTPS → FastAPI modüler monolit → Psycopg/SQLAlchemy işlem katmanı → PostgreSQL 18. React route bileşenleri, TanStack Query ile salt sunucu kaynaklarını önbellekler. FastAPI Pydantic doğrulaması, kimlik, hata çevirisi ve işlem sınırına sahiptir. PostgreSQL ilişkisel bütünlüğü, eşzamanlı iş kurallarını, görünür alanları ve toplulaştırmayı yürütür. Gözlemevi sabit rapor kimlikleriyle önceden tanımlı metaveri ve temizlenmiş kanıt dosyalarına ulaşır.

| Katman | RH-002'de doğrulanacak öneri |
|---|---|
| Veritabanı | PostgreSQL 18.x, SQL, PL/pgSQL, yerel RLS |
| API | Python 3.12, FastAPI 0.115+, Pydantic 2.x, SQLAlchemy 2.0.x, Psycopg 3.x, Alembic 1.x, Argon2id ve JWT |
| Web | Node 22 LTS (en az 22.12), React 19, TypeScript 5.x, Vite 7, Tailwind 4, React Router 7, TanStack Query 5, Recharts 3, Lucide, klavye destekli dnd-kit adayı |
| Kalite | Docker Compose v2, GitHub Actions, Pytest, uyumlu Vitest ve Playwright |

Paket sürümleri uyumluluk önerisidir. İmajlar, paketler ve CI sürümleri RH-002'de doğrulanıp sabitlenir. API ve DB ayrı servisler, frontend geliştirme sunucusu üçüncü süreçtir. Alembic revizyonları yerel nesneler dahil tek şema kaynağıdır.

[Tasarım kararları](architecture/README.md) · [Diyagramlar](diagrams/README.md) · [Veritabanı](DATABASE_DESIGN.md)
