# RH-008 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | Uzak `main` `fc76b0dd4af74756e516972ad690d9d4ff000831`, PR #13 ve RH-007 kapanış commit’i `175b8fe` geçmişte. RH-002–007, AC-01–04, AC-06 ve AC-07 VERIFIED. PostgreSQL 18.6 ve `0013_reporting_views` doğrulandı. |
| A | `461a730` uzak dala gönderildi. `0014_business_functions` dört zorunlu işlevi kurdu. Rapor işlevleri kanonik görünümleri okuyor ve maskeli profil kanonik e-posta işlevini kullanıyor. Geçici PostgreSQL’de iki mevcut görünüm testi yeni head’de geçti. |
| B | `c652606` uzak dala gönderildi. 20 işlev testi PostgreSQL 18.6 üzerinde geçti. Sayısal ve NULL sonuçlar, Unicode, katalog, yetki reddi, geçici ilişki gölgelemesi, RLS, maskenin downgrade ile geri dönüşü ve işlem görünürlüğü sınandı. Mevcut CI akışına odaklı işlev adımı eklendi. |
| C | `5e7dcb4` uzak dala gönderildi. Açık rızanın verilmesi ve geri çekilmesi için uygulanabilir yaşam döngüsü ve yetkili aday kapsamı eksik. İki öneri işlevi RH-019’a bırakıldı. ADR-007 puanlama ve sıralama sözleşmesi geçerli. [Kapsam kararı](../../SQL_OBJECTS_PLAN.md#fonksiyonlar) |
| D | `34bcaeb` uzak dala gönderildi. RH-007’nin nesne envanteri ve dört yeni işlev ayrı denetlendi. Tam koşuda 129 backend, 4 frontend ve 20 işlev testi geçti. Alembic head, şema uyumu, TypeScript ve sağlık doğrulandı. PostgreSQL kataloğu ve SQL sonuçları arşivlendi. [Bulut kanıtı](../RH-008.md#bulut-koşumları) |
| Windows ve kapanış | PR #14, `a565591` ile `main` dalında. PR koşusu `46680899597`, birleştirme koşusu `46681429091` ve işlev testi adımı başarılı. Windows’ta 20 test 11,30 saniyede geçti ve 23 kayıt bulutla eşleşti. Sekiz özgün dosyanın CRC, SHA-256 ve Git blob’ları doğrulandı. RH-008 ve AC-08 VERIFIED. [Windows arşivi](windows/README.md) · [CI kaydı](../RH-008.md#github-actions) |
