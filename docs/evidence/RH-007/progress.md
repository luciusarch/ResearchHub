# RH-007 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | Uzak `main` `438e370e14c68e9a964c365f5ef300bd0c37669e` PR #11 ve RH-006 kapanış commit’i `3f7e50c` içeriyor. RH-002–006, AC-01–04 ve AC-06 VERIFIED. Mevcut PostgreSQL 18.6 ve Alembic `0012` doğrulandı. |
| A | `0e4ed66` uzak dala gönderildi. `0013_reporting_views` sekiz yerel görünüm kuruyor. Katalog, izin ve migration çevrimini kapsayan üç test PostgreSQL 18.6 üzerinde geçti. |
| B | `ecf4bae` uzak dala gönderildi. Gerçek PostgreSQL’de 16 görünüm testi ve mevcut 113 backend testi geçti. Dört frontend testi, TypeScript, Vite derlemesi, Alembic head ve drift kontrolü geçti. Güncel geliştirme veritabanı `0013` revizyonunda. Mevcut CI akışına görünüm adımı eklendi. |
| C | `80dd7cd` uzak dala gönderildi. Dar sayısal tür taşması ve RLS altında kısmi bakiye yeniden üretildi. Sonuçlar PostgreSQL kataloğu, smoke görünüm sayımları ve işlem kayıtlarıyla arşivlendi. [Bulut kanıtı](../RH-007.md#bulut-doğrulaması) |
| Windows ve kapanış | PR #12, `b70432f` ile `main` dalında. PR koşusu `46627909237`, birleştirme koşusu `46636574252` ve görünüm testi adımı başarılı. Windows’ta 16 test 7,99 saniyede geçti. Sekiz özgün dosyanın CRC, SHA-256 ve Git indeks baytları doğrulandı. RH-007 ve AC-07 VERIFIED. [Windows kanıtı](windows/README.md) · [CI kaydı](../RH-007.md#github-actions) |
