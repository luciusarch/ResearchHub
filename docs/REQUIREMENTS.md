# Gereksinimler

| Kimlik | Modül ve beklenen sonuç | Katman |
|---|---|---|
| FR-01 | Dashboard, aktif proje, yaklaşan son tarih, açık fırsat, ekip, görev, bütçe ve görünür son etkinliği gösterir | 1 |
| FR-02 | Fırsat merkezi, kategori ve durum filtreleri, koşullar, başvuru süresi ve kapasite sunar | 1 |
| FR-03 | Ekip oluşturucu, beceri açığı, uygunluk, açıklanabilir ve tamamlayıcı aday sıralaması gösterir | 2 |
| FR-04 | Proje alanı, üyelik, atama, öncelik, kilometre taşı, durum ve etkinlik yönetir. Sürükle bırak Katman 2 | 1 |
| FR-05 | Araştırma kütüphanesi, proje kaynağı, bağlantı, DOI, not ve arama sunar | 2 |
| FR-06 | Mentor merkezi, danışman ataması, görüşme, geri bildirim ve iş yükü sunar | 2 |
| FR-07 | Bütçe, tahsis, masraf kategorisi, onay, kalan tutar ve geçmiş sunar | 1 |
| FR-08 | Başvuru merkezi, mükerrerliği engeller, durum, değerlendirme puanı ve geri bildirim sunar | 1 |
| FR-09 | Analiz, ilerleme, iş yükü, sonuç, beceri ve harcama kırılımı sunar | 2 |
| FR-10 | Gözlemevi, onaylı ilişkileri, kısıtları, rutinleri, indeksleri, planları, deney ve akademik kanıtları gösterir | 1 |
| FR-11 | Yönetim, hesap durumu, rol, maskeleme ve denetim olaylarını erişim kapsamıyla yönetir | 1 |

Katman 1 ayrıca ilişkisel şema, kısıtlar, yerel SQL nesneleri, kimlik, veritabanı yetkisi, sentetik veri, otomatik DB testleri ve performans kanıtını içerir. Katman 3 animasyon, tüm ekranların iki dilde tamamlanması, koyu tema, ileri öneriler, entegrasyonlar ve ayrıntılı performans panolarıdır. [Kabul matrisi](ACCEPTANCE_MATRIX.md) akademik sözleşmedir.

Kaynak 01 §4 ve §8 izlenebilirliği: FR-001 kimlik, FR-013 yönetim kapsamına alınmıştır. FR-002 → FR-01, FR-003 → FR-02, FR-004/005 → FR-04, FR-006 → FR-05, FR-007 → FR-06, FR-008 → FR-07, FR-009 → FR-08, FR-010 → FR-03, FR-011 → FR-09, FR-012 → FR-10, FR-013 → FR-11. FR-001 güncel FR-11 altında kimlik ve erişimle uygulanır. BR-001/002/003 sırasıyla bakiye, tekillik ve tarih sözleşmelerine, BR-004/005/006 yetki, aktif başvuru penceresi ve sentetik veri kurallarına karşılık gelir.

RH-013, proje/fırsat, görev, ekip, başvuru, bütçe, araştırma ve mentor alanlarının kısıtlı okuma ve beş yazma sözleşmesini uygular. Açık ürün iş akışları ilgili öğelerin sonraki arayüz veya komut görevlerindedir. [Ürün API sınırları](CORE_API.md)

RH-014, FR-001 kimlik ve FR-11 erişim yönlendirmesi için gerçek tarayıcı girişine dayanan ön yüz temelini sunar. FR-01 ana panel kabuğu, hesap ve sağlık bağlantılarıyla başlar. İş metrikleri ve modül kabulü ilgili ön yüz görevlerindedir. [Ön yüz temeli](FRONTEND_FOUNDATION.md)
