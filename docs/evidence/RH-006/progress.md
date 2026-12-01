# RH-006 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | `98df5569c083b6535f5d44121cfe6b41b47efd43` üzerinde `db/rh-006-procedures` açıldı. PR #9 ve RH-005 kapanış commit’i main geçmişinde. RH-002–005 ve AC-01–04 VERIFIED. |
| A | `e1c2eb5` uzak dala gönderildi. `0012_business_procedures` ve `researchhub.actor_id` işlem kapsamı kuruldu. PostgreSQL 18.6 üzerinde `0011 → 0012 → 0011 → 0012` doğrulandı, katalog beş prosedür gösterdi ve `CALL sp_create_project` bir OUT kimliği ile denetim olayı üretti. |
| B | Fonksiyonel, yetki, rollback, katalog ve dokuz gerçek yarış testi geçti. İncelemede `SET CONSTRAINTS ALL IMMEDIATE` altında proje yaratma hatası üretildi. Proje ve lider yazımı tek SQL ifadesine alındı ve düzeltme ayrı veritabanında sınandı. Geçici tablo gölgelemesi de reddedildi. CI adımı eklendi. |
| C | Birleşik regresyon, son katalog ve Windows kılavuzu hazırlanıyor. |
