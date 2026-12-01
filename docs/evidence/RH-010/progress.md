# RH-010 · İlerleme

Taban `78076cef3236a27ce8215764cb0d085694c46f9b`, PR #17 ve RH-009 kapanış commit’ini içerir. Dal `db/rh-010-masking-audit`.

| Nokta | Durum | Geri kazanım |
|---|---|---|
| A | Maske sözleşmesi ve PostgreSQL uygulaması. PostgreSQL 18.6 üzerinde 18 maske testi geçti. | `git log --grep='checkpoint A'` |
| B | 3 kapsam, katalog ve geçiş testi geçti. Rol reddi, kısıtlı oturum kimliğiyle yeniden doğrulandı. | `git log --grep="checkpoint B"` |
| C | Beş olayın doğrulaması, salt ekleme ve yönetici raporu. Üç audit güvenlik testi. | `git log --grep="checkpoint C"` |
| D | Beş CALL ve olay, rollback, savepoint, tarihsel kayıt ve 9 kilit yarışı doğrulandı. RH-009 ret testi yeni doğrulama sırasına uyarlandı. | `git log --grep="checkpoint D"` |
| E | 185 regresyon, 29 yeni test ve 9 yarışın ham çıktısı. Katalog ve PowerShell kılavuzu hazır. CI ve Windows açık. | `git log --grep="checkpoint E"` | | Son tamamlanan noktayı ve çalışma ağacını inceleyin. |

Mevcut geliştirme veritabanı ve imajlar korunur. PostgreSQL 18.6 kontrolleri ayrı geçici Docker kümesinde çalışır. [Güven sınırı](../../MASKING_AND_AUDIT.md)

A commit’i `c1db05c`. İlk B denetimi yalnız etkin rolü değiştirdiği için yönetim oturumu rol değiştirebildi. Test, PostgreSQL oturum kimliğini kısıtlayacak biçimde düzeltildi ve `42501` gözlendi.

B commit’i `743ca08`. Audit raporunun ilk testinde seçilen koordinatör aynı zamanda yöneticiydi. Negatif vaka yönetici rolü taşımayan koordinatöre bağlandı. Çok rollü yönetici pozitif vaka olarak kaldı.

C commit’i `2c25f21`. Geçersiz olay türü artık RLS kontrolünden önce yük doğrulayıcısında `23514` ile reddediliyor. Yanlış aktörün `42501` reddi ayrıca sınandı.

D commit’i `c014efe`. Tam teslim commit’i yukarıdaki E sorgusuyla bulunur. Boş kurulum ve geçici geçiş turunu [bulut kanıtından](../RH-010.md), ileri Windows geçişini [PowerShell kılavuzundan](../RH-010-windows.md) izleyin.
