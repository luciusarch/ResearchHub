# RH-015 · Canlı araştırma paneli

Doğrulanan taban `4a3704268e1eaf5e963d391a7ce5225f2285df49`, RH-014 PR #26/#27 dahil. Taban 258 backend, 35 Vitest, dört Playwright ve 11 Node testi içerir. [Taban CI](https://github.com/luciusarch/ResearchHub/actions/runs/46888232990)

| Bölüm | Kaynak ve kapsam |
|---|---|
| Sayaç ve proje durumları | `get_dashboard_summary`. RLS görünür projeler ve açık görevler, başvuru penceresi için `v_active_opportunities`. |
| Proje ilerlemesi | `v_project_progress`, en çok beş proje, kimlik azalan sıra. Yetkili tam toplama ait. |
| Finans | `v_project_budget_summary`, para birimi grubu. Bakiye sunucuya ait, bekleyen ayrı. |
| Yaklaşan görevler | En çok beş görünür açık görev. Sunucu komut saati, ardından tarih ve kimlik artan sıra. |
| Fırsatlar | `list_opportunities`, yayımlanan kapsam, son tarihe ve kimliğe göre en çok üç satır. |
| Proje başlıkları | `get_project` ile özet satırlarına ait en çok 10 tekil kimlik. Başarısız okumada güvenli kimlik etiketi. |

Özetin SQL sorguları mevcut işlem sınırında birden çok komut kullanır. Panel görüntüleme ve manuel yenileme sunar. Özel veri RH-014 oturum nesli altında. Görev bağlantıları RH-017 proje kabuğuna, fırsat bağlantısı RH-016 modül kabuğuna gider. [API](CORE_API.md) · [Görünümler](DATABASE_VIEWS.md)

## İstemci ve doğruluk

OpenAPI üreticisi, durum alanını seyrek `Partial<Record<...>>` ve sonlu anahtarlı çalışma zamanı sözlüğü olarak tanımlar. Genel sabit alanlı nesne şemaları katı kalır. Güvenli olmayan tamsayı, tanımsız durum, negatif sayaç ve biçimsiz para reddedilir. RH-014 LF/CRLF ve salt okunur drift denetimi sürer. [Sözleşme deneyleri](evidence/RH-015/api-contract-results.txt)

Özet ve yayımlanan fırsatlar paralel, başlıklar görüntülenen kayıtlar geldikten sonra tekil anahtarla okunur. Üç fırsat ve en çok on başlık isteği sınırı var. Açık fırsat sayısı önizlemeden hesaplanmaz. Görev durumu ve gider yazımından sonraki standart invalidation ön ekleri panel anahtarlarını kapsar. Panelde elle yenileme ve başarılı yanıt zamanı yer alır. Ulaşım hatasında geçerli son veri açıkça eski olarak gösterilir. 403/404 veya geçersiz yanıt, etkilenen sorgunun eski payload’ını tanımlı bir terminal durumla değiştirir. 401 oturumu kapatır. Başlığın yetkisi kaybolursa yalnız özette zaten dönen kimlikle bağlantısız etiket gösterilir.

Bütçe seçimi oturum nesline bağlı yerel durumdur. Para birimleri ayrı ve sunucudan dönen iki ondalıklı dizgeler tablolarda kesin kalır. Yalnız çizim için onaylı pay ve tahsis BigInt alt birimine çevrilir. Oran kullanılabilir grafik aralığına sınırlandırılır ve en yakın baz puana yuvarlanır. Sıfır tahsiste grafik yerine bilgi görünür. Bekleyen tutar tablodaki ayrı satırdır. Kalan tutar sunucu alanından okunur.

İki grafik kesin değer tablosu taşır. Önizlemelerde Türkçe görev durumu, metinsel öncelik, yerel saat ve yetkili proje başlığı vardır. Animasyon kapalı. Sıfır yetkili değerler, boş proje veya bütçe ve ağ hatası ayrı durumlar. İş akışı yazımları ilgili ürün modüllerine bağlıdır.

Windows ve bulutta kısıtlı oturumların yetki kapsamı, TRY/USD değerleri ve klavyeyle yenilenen kanonik ilerleme eşleşti. Üye yalnız bir açık görev görürken yetkili proje toplamı yine 1/4. Liderin yetkili görev durum isteğinden sonra veritabanı, HTTP özeti ve arayüz %25,00’dan %50,00’a geçti. [Windows kabulü](evidence/RH-015/windows/README.md)

RH-018 Bütçe Yönetimi bağlantısı yetkili proje seçimine gider. Gider onayı ilgili proje bütçesini ve Dashboard para birimi toplamlarını mevcut özel sorgu anahtarlarıyla yeniler. [Finans akışı](BUDGET_MANAGEMENT.md)
