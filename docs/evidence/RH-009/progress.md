# RH-009 · İlerleme kaydı

Taban `25121bc`, PR #15 ve `3e34375611a7c6a24cf96fb9bf2f7860e2c44c77` birleşimini içeriyor. Dal `db/rh-009-authorization`.

| Nokta | Durum ve kanıt | Geri kazanım |
|---|---|---|
| A | Güven sınırı, rol ayrımı ve tekrar çalıştırılabilir küme hazırlığı | `git log --grep='checkpoint A'` |
| B–F | Bekliyor | Var olan çalışmayı koru ve ilk eksik adımdan devam et. |

Tasarım ve ortam kimlikleri [yetkilendirme belgesinde](../../AUTHORIZATION.md). Küme rolleri ve veritabanı yerel nesneleri ayrı yaşam döngülerine sahiptir. Açık geliştirme servisleri korunmuştur.
