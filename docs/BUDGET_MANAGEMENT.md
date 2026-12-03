# Araştırma bütçe yönetimi

`/budgets` yetkili proje listesini başlık araması ve sunucu ofsetiyle sunar. Projelerin görünürlüğü seçim listesini belirler. Finans kapsamı seçilen projenin kendi yetkili okumalarıyla doğrulanır. `/budgets/:projectId` kanonik pozitif bigint metnini korur. Doğrudan bağlantı girişten sonra doğrulanmış dönüş yoluyla açılır. Dashboard bütçe yönetimine, yetkili proje çalışma alanı ilgili bütçe ayrıntısına bağlanır. [Ürün sözleşmesi](CORE_API.md)

| Görünüm veya eylem | Kaynak ve anlam |
|---|---|
| Kanonik özet | `GET /projects/{project_id}/budget` ve `v_project_budget_summary`. Tahsis, onaylı ve bekleyen tutarlar, kalan, kullanım ve para birimi. |
| Gider kayıtları | `GET /projects/{project_id}/expenses`. Ayrı satır yetkisiyle gerçek kategori, kimlik, tutar, durum ve tarihler. Sunucu `submitted_at DESC, id DESC` sırası, 12 satır ve `next_offset` kullanılır. |
| Onay | `POST /expenses/{expense_id}/approve` ve `CALL public.sp_approve_expense(...)`. Gövde boş nesnedir. Yanıt `expense_status` ve işlem anındaki `remaining_amount`. |

## Kesin tutarlar ve kapsam

İki kesirli tutar metinleri BigInt kuruş cinsinden doğrulanır. Tahsis = onaylı + kalan eşitliği ve PostgreSQL kullanım oranı denetlenir. Grafik geometrisine yalnızca 0–10.000 arası baz puan dönüştürülür. Görünür değerler ve erişilebilir açıklama özgün kesin tutarları gösterir. Bekleyen giderler ayrı tutulur. Reddedilen ve iptal edilen giderler onaylı harcama toplamına girmez. Sıfır tahsis sıfır kullanımla gösterilir. Gidersiz bütçe tahsisin tamamını, tam tüketilmiş bütçe sıfır kalan tutarı gösterir. 404 için erişilebilir bütçe bulunamadığı bildirilir. [Kanonik görünüm](DATABASE_VIEWS.md)

Her proje kendi bütçe para biriminde okunur. Dashboard portföy toplamlarını aynı para birimi içinde gösterir. İstemci farklı para birimlerini toplamaz. Bekleyen toplam tek gider alanının sayısal sınırını aşabilir. `2000000000079.98` sentetik hassasiyet deneyi bu sözleşmeyi sınar. Büyük tutarlar için kesin BigInt biçimleyicisi ve açık para birimi kodu kullanılır.

Etkin proje lideri, yetkili tam bütçe raporuyla yalnızca kendi giderlerini aynı ekranda görebilir. Fırsatın güncel koordinatörü bağlı projenin yetkili raporunu ve giderlerini görür. Olağan üye, danışman, ilgisiz koordinatör ve yönetici rolü tek başlarına finans kapsamı sağlamaz. Bir bütçe kapsamının 404 dönmesi, kaynak yokluğu ile yetki sınırını aynı yanıt altında tutar. Gider projeksiyonu talep eden veya karar veren kişi, not ve fatura alanları içermez. [Satır yetkisi](AUTHORIZATION.md)

## Onay ve işlem sonuçları

Koordinatör rolü ve bağlı fırsatın güncel yetkili `owned` okuması birlikte doğrulandığında bekleyen satır onaya hazırlanabilir. Önce güncel gider ve bütçe okunur. Onayda proje, gider kimliği, kategori, para birimi, tutar, son okunan bakiye ve tahmini bakiye gösterilir. Tahmin PostgreSQL'in yetki, kendi talebini onaylama yasağı ve kapasite kontrolüne bağlıdır. Bağımsız proje için onay düğmesi açılmaz.

Prosedür READ COMMITTED altında fırsat sahipliğini paylaşım kilidiyle sabitler, ardından bütçe ve gideri kilitler. Tahsis yeterliliği kilitlerden sonra tekrar hesaplanır. Gider, karar aktörü, PostgreSQL karar zamanı ve tek `expense_approved` olayı aynı işlemde yazılır. İki ayrı 30,00 TRY gider 42,25 TRY bakiye için yarıştığında sadece biri commit edebilir. Aynı onayın yeniden gönderilmesi ve beklemeyen gider, yerel durum kuralıyla reddedilir. [Yerel yordam](STORED_PROCEDURES.md) · [Bütünlük](DATA_INTEGRITY.md)

Bilinen HTTP 200 işlem sonucunu saklar. Geri okuma aksarsa başarılı commit bilgisi korunur. Güncel yetkili bakiye, daha eski onay yanıtıyla değiştirilmez. 409 genel çakışma metni ve güncel yetkili okumayı gösterir. 403 önceki finans görünümünü kapatır ve yeniden açmak için yeni yetkili okuma gerekir. Ağ yanıtı belirsizse istemci tekrar POST göndermez. Gideri en çok üç yetkili onaylı sayfada arar ve yeni raporu okur. Onaylı satır bulunması görünen durumu kanıtlar. Belirli isteğe kesin atıf için işlem ve audit kanıtı gerekir.

Yazım beklerken eşzamanlı istemci eylemi önlenir. Oturum nesli değiştiğinde eski özel sorgular ve mutasyon yanıtları yeni hesaba aktarılmaz. Bütçe, giderler, proje ve Dashboard ilgili oturum kapsamında yenilenir. [Oturum modeli](FRONTEND_FOUNDATION.md)

Kayıtlar dar ekranda kartlara döner. Girişler, filtre, sayfalama ve iki aşamalı onay klavyeyle çalışır. Kullanım çubuğu erişilebilir kesin oran taşır. Kayıtlı `rejected` görünür. Ürün komutu yalnız onaydır. Gider oluşturma, düzenleme, silme, ret ve iptal, tahsis ve para birimi değişimi ile bağımsız proje onayı mevcut komut kapsamının dışındadır. [Bulut kabulü](evidence/RH-018.md) · [Windows kılavuzu](evidence/RH-018-windows.md)

## Windows kabulü

13 Node ve 18 Chromium testi geçti. Finansal sonuçlar ve bütçe kilidi bulutla eşleşti. [Windows karşılaştırması](evidence/RH-018/windows/README.md)
