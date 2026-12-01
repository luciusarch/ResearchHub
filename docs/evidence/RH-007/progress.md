# RH-007 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | Uzak `main` `438e370e14c68e9a964c365f5ef300bd0c37669e` PR #11 ve RH-006 kapanış commit’i `3f7e50c` içeriyor. RH-002–006, AC-01–04 ve AC-06 VERIFIED. Mevcut PostgreSQL 18.6 ve Alembic `0012` doğrulandı. |
| A | `0e4ed66` uzak dala gönderildi. `0013_reporting_views` sekiz yerel görünüm kuruyor. Katalog, izin ve migration çevrimini kapsayan üç test PostgreSQL 18.6 üzerinde geçti. |
| B | `ecf4bae` uzak dala gönderildi. Gerçek PostgreSQL’de 16 görünüm testi ve mevcut 113 backend testi geçti. Dört frontend testi, TypeScript, Vite derlemesi, Alembic head ve drift kontrolü geçti. Güncel geliştirme veritabanı `0013` revizyonunda. Mevcut CI akışına görünüm adımı eklendi. |
| C | Dar sayısal tür taşması ve RLS altında kısmi bakiye yeniden üretildi. Sonuçlar PostgreSQL kataloğu, smoke görünüm sayımları ve işlem kayıtlarıyla arşivlendi. RH-007 ve AC-07 TESTED. Windows ve GitHub Actions koşuları bekleniyor. [Tam kanıt](../RH-007.md) · [Windows ZIP kılavuzu](../RH-007-windows.md) |
