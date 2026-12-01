# RH-006 ilerleme kaydı

| Aşama | Durum ve yeniden başlatma noktası |
|---|---|
| Taban | `98df5569c083b6535f5d44121cfe6b41b47efd43` üzerinde `db/rh-006-procedures` açıldı. PR #9 ve RH-005 kapanış commit’i main geçmişinde. RH-002–005 ve AC-01–04 VERIFIED. |
| A | `0012_business_procedures` ve `researchhub.actor_id` işlem kapsamı yazıldı. PostgreSQL 18.6 üzerinde `0011 → 0012 → 0011 → 0012` doğrulandı, katalog beş prosedür gösterdi ve `CALL sp_create_project` bir OUT kimliği ile denetim olayı üretti. |
| B | Pozitif, negatif, rollback ve yarış testleri sırada. |
| C | Kritik inceleme, 84 testlik regresyon, katalog ve Windows kılavuzu sırada. |
