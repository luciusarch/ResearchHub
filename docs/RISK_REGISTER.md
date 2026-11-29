# Risk kaydı

| ID | Risk | Olasılık / etki | Yönetim ve sorumlu |
|---|---|---|---|
| R-01 | Araştırma sözleşmeleri çelişiyor ve bazı atıfların künyeleri belirsiz | Yüksek / yüksek | ADR ve bulgular gözden geçirilir, birincil kaynaklar RH-026’da kontrol edilir |
| R-02 | Uygulama DB rolü bağlamı taklit edebilir | Orta / yüksek | Backend ve DB ekibi erişimi sınırlar ve negatif test eder |
| R-03 | Bütçe/üyelik yarışı tutarsızlık yaratabilir | Orta / yüksek | DB ekibi ortak kilit sözleşmesini ve yarış testini uygular |
| R-04 | Sıkı Aralık takvimi ve harici bağımlılıklar | Yüksek / yüksek | Ekip Tier 2/3'ü MVP'den ayırır, 24 Aralık kesimi uygular |
| R-05 | Benchmark oynaklığı veya karşılaştırılamaz çıktılar | Orta / orta | QA sabit veri/sürüm ve denetimli ölçüm uygular |
| R-06 | PostgreSQL 18 ve paket/pool uyumu henüz doğrulanmadı | Orta / orta | RH-002 sürüm ve temiz kurulum doğrulaması |
| R-07 | Denetim olayları tanımlayıcı veya tutar içerir | Orta / yüksek | Sürüm öncesi saklama süresi, kapsam ve temiz kanıt onayı |
