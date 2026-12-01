# RH-005 Windows doğrulaması

1 Aralık 2026 tarihli PowerShell arşivi, `main` birleştirme commit’i `403abaa6ad15d4bb2efde5c07ede6ba73fcc7444` üzerinde alınan demo yüklemesini, doğrulamayı, seed testlerini ve servis sağlığını belgeliyor. [PR #8](https://github.com/luciusarch/ResearchHub/pull/8)

## Özgün dosyalar

| Dosya | Kodlama | Kanıt |
|---|---|---|
| [commit.txt](commit.txt) | UTF-8 BOM, CRLF | Windows’ta çalıştırılan birleştirme commit’i |
| [revision.txt](revision.txt) | UTF-16 LE, CRLF | Alembic `0011_finance_applications (head)` |
| [demo-manifest.json](demo-manifest.json) | UTF-8, LF | Demo yüklemesi, `outcome: loaded` |
| [validation.json](validation.json) | UTF-8, LF | Kurulu veri kümesinin doğrulanması, `outcome: validated` |
| [seed-tests.txt](seed-tests.txt) | UTF-16 LE, CRLF | `19 passed in 12.16s` |
| [health.txt](health.txt) | UTF-16 LE, CRLF | Sağlıklı backend, PostgreSQL ve frontend kapsayıcıları. Backend canlılık `alive`, backend hazırlık ve frontend proxy `ready`. |

ZIP’in CRC denetimi geçti. Altı dosya arşivle bayt düzeyinde eşleşir. Kodlama ve satır sonları özgün biçimleriyle saklandı. Mahremiyet incelemesinde sentetik senaryo bilgileri, ayrılmış `researchhub.example` adresleri ve yerel servis çıktıları incelendi. Paylaşılan dosyalarda kimlik bilgisi, erişim belirteci veya kişisel kullanıcı dizini saptanmadı.

## Demo ve bulut karşılaştırması

| Ölçüm | Windows ve bulut |
|---|---|
| PostgreSQL / Alembic | 18.6 / `0011_finance_applications` |
| Profil / üretici sürümü / tohum | `demo` / `1` / `42` |
| UTC referans zamanı | `2026-01-01T00:00:00Z` |
| Toplam kayıt / alan tablosu | **5.279 / 20** |
| Bağımsız SQL denetimleri / ihlal | **79 / 0** |
| Adlandırılmış senaryo girdileri | **18** |

Beklenen ve ölçülen sayımlar 20 tablonun tamamında eşleşti. Sayımlar, dağılımlar ve senaryo girdileri manifestte yer alır. Windows yükleme manifesti bulut yükleme manifestiyle bayt düzeyinde aynıdır. İki Windows JSON dosyasında yalnızca `outcome` değeri `loaded` ile `validated` arasında değişir. Her üç manifestte mantıksal veri kümesi SHA-256 parmak izi aynıdır.

```text
5f76aaaa20ee506c819b96a7da24b5d4feb9652b6e8feae231806962597bd807
```

Windows kanıtı **12,16 saniyede geçen 19 seed testini** kapsar. Buluttaki **84 regresyon testi** ayrı koşumda kaydedildi. Servis günlükleri sağlık yanıtlarının değerlerini gösterir. CI, kullanılan commit’ler ve kapanış durumu doğrulama kaydında yer alır. [Bulut demo manifesti](../demo-manifest.json) · [Bulut test çıktısı](../validation-results.txt) · [Kapanış kaydı](../../RH-005.md)
