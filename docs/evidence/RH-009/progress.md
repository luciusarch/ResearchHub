# RH-009 · İlerleme kaydı

Taban `25121bc`, PR #15 ve `3e34375611a7c6a24cf96fb9bf2f7860e2c44c77` birleşimini içeriyor. Dal `db/rh-009-authorization`.

| Nokta | Durum ve kanıt | Geri kazanım |
|---|---|---|
| A | Güven sınırı, rol ayrımı ve tekrar çalıştırılabilir küme hazırlığı | `git log --grep='checkpoint A'` |
| B | PostgreSQL 18.6: rol hazırlığı iki kez çalıştı, boş DB 0016’ya yükseldi ve 9 gerçek rol/RLS testi geçti | `git log --grep="checkpoint B"` |
| C | 5 gerçek `rh_app` CALL sonucu ve 11 kapsam/bütünlük reddi iki testte doğrulandı | `git log --grep="checkpoint C"` |
| D | 3 gerçek rapor testi geçti. Kısmi kaynak görünürlüğünde %25,00 ilerleme, 42,25 TRY bakiye ve 85,00 puan | `git log --grep="checkpoint D"` |
| E | 32 yetkilendirme vakası geçti. Kısıtlı gerçek LOGIN, 9 kilit yarışı ve 4 katalog/geçiş testi. Gizli fırsat hata farkı ve ayrıcalıklı role beklenmedik üyelik kapatıldı. | `git log --grep="checkpoint E"` |
| F | 153 regresyon, 32 yetki testi, katalog, CI adımı ve Windows kılavuzu tamamlandı. | `9f8c208` |
| Kapanış | Windows 32/32, 23,34 s. Özgün 10 dosya doğrulandı. PR #16 ve main CI başarılı. RH-009 VERIFIED, AC-09 TESTED. | [Kanıt arşivi](windows/README.md) |

Tasarım ve ortam kimlikleri [yetkilendirme belgesinde](../../AUTHORIZATION.md). Küme rolleri ve veritabanı yerel nesneleri ayrı yaşam döngülerine sahiptir. Açık geliştirme servisleri korunmuştur.

A commit’i `e1a2802`. Test DB’si için doğrulanmış PostgreSQL imajı ve ayrı geçici Docker kümesi kullanıldı.

B commit’i `8ff8946`. Komutlar için güncellenen tetikleyiciler READ COMMITTED, önceki kilit sırası ve mevcut iş kurallarını korur. İşlem sonu kontrolleri, rol değiştirmeden commit eden gerçek `rh_app` yollarıyla çalıştırıldı.

C commit’i `fc4dfa0`. Rapor politikası yardımcıları çalışırken çağıran EXECUTE denetimiyle karşılaşıldı. Gerekli imzalara EXECUTE verildi ve özel şema USAGE kapalı tutuldu.

D commit’i `96f158f`. E için `tests/authorization` sonucu 32/32. Tam 149 backend regresyonu aynı geçici PostgreSQL kümesinde çalıştırıldı.

E commit’i `a0d06d5`. Uygulama commit’i `9f8c208949f41355e0657fcd2779a812c47914ed`, PR #16 birleştirmesi `f00ca57eabb3cd5f0bb56961e6362d294ff75ee7`. Windows kapanış dalı `docs/rh-009-windows-verification`. İleri kurulumdan önce rol betiğini çalıştırın. Geri alma testi için geçici DB kullanın. [Kanıt ve komutlar](../RH-009.md)
