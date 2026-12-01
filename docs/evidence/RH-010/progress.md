# RH-010 · İlerleme

Taban `78076cef3236a27ce8215764cb0d085694c46f9b`, PR #17 ve RH-009 kapanış commit’ini içerir. Dal `db/rh-010-masking-audit`.

| Nokta | Durum | Geri kazanım |
|---|---|---|
| A | Maske sözleşmesi ve PostgreSQL uygulaması. PostgreSQL 18.6 üzerinde 18 maske testi geçti. | `git log --grep='checkpoint A'` |
| B–E | Bekliyor | Son tamamlanan noktayı ve çalışma ağacını inceleyin. |

Mevcut geliştirme veritabanı ve imajlar korunur. PostgreSQL 18.6 kontrolleri ayrı geçici Docker kümesinde çalışır. [Güven sınırı](../../MASKING_AND_AUDIT.md)
