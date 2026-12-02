# RH-013 · Ürün API sözleşmesi

## Mimari ve kapsam

Tüm ürün yolları `/api/v1` altında, kimlik doğrulaması etkin çalışma modunda kaydolur. Doğrulanmış bearer subject ve güncel aktif hesap, RH-012’nin işlem yerel aktör bağıyla aynı kısıtlı `rh_app` bağlantısında kullanılır. Beş yazma yolu PostgreSQL `CALL` ile çalışır. Yanıt modeli açık işlem içinde doğrulanır ve başarı cevabı bağımlılık işlemi commit ettikten sonra gönderilir. Audit olayı prosedürün işlemine aittir. Katalog sözleşmesi `0022_authentication_access`. [Yetki](AUTHORIZATION.md) · [Prosedürler](STORED_PROCEDURES.md) · [Raporlar](DATABASE_VIEWS.md)

| Ürün alanı | Yollar ve PostgreSQL sınırı |
|---|---|
| Fırsatlar | Liste/detay için aktif fırsat görünümü. Sahipli koordinatör kapsamı ayrı seçim. |
| Projeler | Liste/detay ve üyelik/beceri/milestone alt listeleri. Proje erişimi ve her alt kaynak kendi RLS’siyle doğrulanır. |
| Proje yazımı | Proje oluşturma ve üye ekleme yerel prosedürler. İstemci oluşturucu veya lider belirleyemez. |
| Görev | Proje görev listesi, görev detayı ve durum geçiş prosedürü. Üye yalnız yetkili görev satırlarını görür. |
| Başvuru | Liste/detay ve proje üzerinden gönderim. Taslak değerlendirme alanları projeksiyon dışında. |
| Finans | Kanonik bütçe özeti ve yetkili bütçe üzerinden görünen gider satırları. Onay yerel prosedür. |
| Rapor | İlerleme, ekip yükü, başarı, dashboard. Tam kanonik toplamlar ile görünür detay sayaçları ayrı. |
| Araştırma ve mentor | Kaynak listesi, danışman yükü ve öz görüşmeler. Dış URL’ler yalnız veri olarak döner. |
| Beceri ve mahremiyet | Beceri kataloğu, öz beceri, maskeli ilişkili öğrenci profili, yönetici audit metadata. |

Ürün JSON kimlikleri kanonik onluk bigint dizgileridir. `auth/me` önceki sözleşmesini korur. Parasal alanlar kesirli sayısal metindir. Liste zarfları `items`, `has_more`, `next_offset` ve `next_cursor` taşır. Diğer listeler 25 varsayılan, en fazla 100 satır ve sınırlı offset kullanır. Görev listesi `updated_at DESC, id DESC` anahtarına göre ilerler. Her sayfa ayrı güncel işlemde görünürlük uygular.

Gider koleksiyonu bütçe/proje bağını mevcut `budgets` RLS’siyle çözer. Bütçe kapsamına giremeyen aktör bu proje koleksiyonunda 404 alır. Başka bir görünür kapsama ait olmayan bütçe ve eksik bütçe aynı hata sözleşmesini kullanır. Araştırma/mentor yazımları RH-020, öneri/aday keşfi RH-019 ve ek görev/başvuru/finans mutasyonları ilgili ürün modüllerinin komut sözleşmelerinde ele alınır.
