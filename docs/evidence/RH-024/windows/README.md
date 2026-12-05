# RH-024 · Bağımsız Windows kabulü

2026-12-05 bağımsız kullanıcı Windows PowerShell 5.1 koşusu, Node `v22.23.5`, Docker Linux ve Compose `v5.1.3` ile sabit `a7a81bd7e2fceaf99c4ef8d157e90ab66dfaf75d` uygulama commit'inde yapıldı. Arşivde commit ve HEAD aynı, git-status boş, üç servis sağlıklı. PostgreSQL 18.6, `0032_secure_administration`, şema farkı 0 ve iki kısıtlı LOGIN doğrulandı. Uygulama PR [#47](https://github.com/luciusarch/ResearchHub/pull/47), [PR CI #107](https://github.com/luciusarch/ResearchHub/actions/runs/47536123627) ve [Main CI #108](https://github.com/luciusarch/ResearchHub/actions/runs/47537589157) başarılı.

| Kategori | Başarılı test tekrarı |
| --- | ---: |
| Gözlemevi backend | 18 |
| Yönetim backend | 16 |
| Node | 38 |
| Chromium (16 grup) | 47 |
| Toplam | 119 |

10 kanıt doğrulayıcısının arşivlenmiş başarı çıktısı mevcut. İnceleme sırasında testler veya Node doğrulayıcıları tekrar yürütülmedi; özgün sonuçlar, manifest, SHA, PNG ve bulut karşılığı bağımsız olarak kontrol edildi. İki backend grubu birer uyarı verdi. 119 tekrar 644 benzersiz envantere eklenmez; güncel PR CI'da bir tam demo seed testi hariç 643 benzersiz test koştu. [Test kimliği envanteri](../final/test-inventory.json)

Özgün ZIP: `ResearchHub-RH-024-Windows-Evidence-20261205T155550Z-2e3a1ce1-a7a81bd7e2fc.zip`, 5.989.861 bayt; SHA-256 `60a6d31b1fb5ecaabec62add52fb814f89d109018518115d44f304c7d7b5cee1`. Yüklenen SHA yan dosyasıyla eşleşme, ZIP CRC, 132 üye, 131/131 manifest boyut ve SHA-256, 93/93 PNG yapısal bütünlük doğrulandı. Manifest karşılaştırmasında yalnız Windows/Linux yol ayraçları normalleştirildi. Özgün manifest SHA-256 `5e3ed5419f7329618255e604f340dfa8366bf7c03f74665c40d796cdc72e4339`. İki yeni ekran (1440×900 Dashboard ve 360×900 Projelerim) görsel olarak incelendi; görünür parola veya token yok, kurgu verileri kullanılıyor. Diğer 91 PNG için bu incelemede kapsamlı görsel gizlilik denetimi yapılmadı; RH-023'ün 87 eski PNG açık notu da korunur. Ham arşiv, tam manifest, ham günlükler ve görüntüler bu PR'a yüklenmez. Kullanıcıda özgün ZIP ve yan dosya saklanmalıdır; yayımlanan hash, gözlem ve doğrulama kayıtları özgün arşivi tanımlar, arşiv içeriğinin GitHub'da yerini tutmaz. [SHA-256](ResearchHub-RH-024-Windows-Evidence-20261205T155550Z-2e3a1ce1-a7a81bd7e2fc.zip.sha256) · [Doğrulama](validation.json)

Canlı katalog: 20 FORCE RLS tablo, 98 politika, 33 indeks, 14 yordam, 9 görünüm, 9 kanonik işlev, 10 yönetilen rol ve 1 korumalı rıza tablosu. OpenAPI 58 ürün, 60 istemci, 63 toplam işlem, semantik fark 0. Tarihsel RH-011/RH-022 arşivi 273 blob ve 480 senaryo ile korunmuştur; yeni üç ölçekli benchmark yoktur.

Tam regresyonun 21 RH-024 gözlemi PR CI ile birebir eşleşti. Görev %50→25→50; gider onayı 10,00 TRY, bakiye 22,25→12,25 ve audit 1; danışman iş yükü 0→1. 12 yerleşim kontrolü ve dört axe taraması, sıfır otomatik ihlal; iki Dashboard taramasında renk kontrastı inceleme işareti var. [Gözlemler](observations.txt) · [Cloud–Windows karşılaştırması](comparison.md)

Sınanan kapsam ve açık kabul maddeleri [RH-024 kanıtında](../../RH-024.md) belirtilmiştir. Akademik kapanış PR CI ve birleşim sonrası Main CI nihai yayın kapılarıdır. RH-025–RH-027 açıktır.
