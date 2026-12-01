# RH-008 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | Uzak `main` `fc76b0dd4af74756e516972ad690d9d4ff000831`, PR #13 ve RH-007 kapanış commit’i `175b8fe` geçmişte. RH-002–007, AC-01–04, AC-06 ve AC-07 VERIFIED. PostgreSQL 18.6 ve `0013_reporting_views` doğrulandı. |
| A | `461a730` uzak dala gönderildi. `0014_business_functions` dört zorunlu işlevi kurdu. Rapor işlevleri kanonik görünümleri okuyor ve maskeli profil kanonik e-posta işlevini kullanıyor. Geçici PostgreSQL’de iki mevcut görünüm testi yeni head’de geçti. |
| B | `c652606` uzak dala gönderildi. 20 işlev testi PostgreSQL 18.6 üzerinde geçti. Sayısal ve NULL sonuçlar, Unicode, katalog, yetki reddi, geçici ilişki gölgelemesi, RLS, maskenin downgrade ile geri dönüşü ve işlem görünürlüğü sınandı. Mevcut CI akışına odaklı işlev adımı eklendi. |
| C | `5e7dcb4` uzak dala gönderildi. Açık rızanın verilmesi ve geri çekilmesi için uygulanabilir yaşam döngüsü ve yetkili aday kapsamı eksik. İki öneri işlevi RH-019’a bırakıldı. ADR-007 puanlama ve sıralama sözleşmesi geçerli. [Kapsam kararı](../../SQL_OBJECTS_PLAN.md#fonksiyonlar) |
| D | RH-007’nin önceki nesne envanteri ile dört yeni işlevin farkı ayrı denetlendi. Tam koşuda 129 backend, 4 frontend ve 20 işlev testi geçti. Alembic head, drift, TypeScript ve servis sağlığı doğrulandı. Gerçek PostgreSQL kataloğu ve SQL sonuçları arşivlendi. RH-008 ve AC-08 TESTED. [Bulut kanıtı](../RH-008.md) · [Windows Masaüstü ZIP kılavuzu](../RH-008-windows.md) |
