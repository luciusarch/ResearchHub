# RH-006 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | `98df5569c083b6535f5d44121cfe6b41b47efd43` üzerinde `db/rh-006-procedures` açıldı. PR #9 ve RH-005 kapanış commit’i main geçmişinde. RH-002–005 ve AC-01–04 VERIFIED. |
| A | `e1c2eb5` uzak dala gönderildi. `0012_business_procedures` ve `researchhub.actor_id` işlem kapsamı kuruldu. PostgreSQL 18.6 üzerinde `0011 → 0012 → 0011 → 0012` doğrulandı, katalog beş prosedür gösterdi ve `CALL sp_create_project` bir OUT kimliği ile denetim olayı üretti. |
| B | `ef3b215` uzak dala gönderildi. Fonksiyonel, yetki, rollback, katalog ve dokuz gerçek yarış testi geçti. İncelemede `SET CONSTRAINTS ALL IMMEDIATE` altında proje yaratma hatası üretildi. Proje ve lider yazımı tek SQL ifadesine alındı ve düzeltme ayrı veritabanında sınandı. Geçici tablo gölgelemesi de reddedildi. CI adımı eklendi. |
| C | `aaba55d` uzak dala gönderildi. Bulutta 33 prosedür testi ve 80 backend regresyonu ile dört frontend testi geçti. TypeScript ve üretim derlemesi tamamlandı. Katalog, CALL ve dokuz yarış arşivlendi. Geliştirme veritabanı `0012` head’e ileri yükseltildi. [Bulut kanıtı](../RH-006.md#bulut-regresyonu) |
| Windows ve kapanış | PR #10, `144f14a` ile `main` dalında. PR koşusu `46619160162` ve birleştirme koşusu `46619573329` başarılı. Windows’ta 33 prosedür testi 18,95 saniyede geçti. Dokuz özgün dosyanın CRC ve Git indeks baytları doğrulandı. RH-006 ve AC-06 VERIFIED. [Windows kanıtı](windows/README.md) · [CI kaydı](../RH-006.md#github-actions) |
