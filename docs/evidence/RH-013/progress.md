# RH-013 · Kontrol noktaları

Taban `9b85d1afaac984160db61c42382a4803076f17ca` ve PR #22/#23 birleşmiş durumda. PostgreSQL 18.6, Alembic `0022_authentication_access`. Önceki test envanteri 238 backend ve 4 frontend. Dal `api/rh-013-core-endpoints`.

| Nokta | Durum |
|---|---|
| A | Taban, RLS/ACL, yerel nesneler ve API sözleşmesi incelendi. Çalışma zamanı migration gereksinimi görülmedi. |
| B–G | Uygulama ve doğrulama sırada. |

Commit’i `git log --grep="checkpoint A"` ile bulun. Sonraki adım temel okuma uçları, sabit bağlama ve sayfalama. [Ürün sözleşmesi](../../CORE_API.md)
