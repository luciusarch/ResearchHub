# RH-018 · Özgün Windows kabulü

Özgün `ResearchHub-RH-018-Windows-Evidence-1a783d671f9b.zip`: 796.505 bayt, SHA-256 `90d9a1c73143cd20dbb569f358d071eb05b822cf0d5824848a91a7d4cb7b5170`. 17 tekil güvenli girdi, CRC ve SHA-256 denetimleri başarılı. Altı UTF-8 metin ve 11 geçerli PNG, toplam 868.058 bayt. Sözleşme çıktısında 30 CRLF ve 68 ANSI dizisi korunur. Arşiv yerine özgün girdiler eklenir; çalışma ağacı, index ve commit baytları doğrulanır.

| Özgün girdi | Bayt | SHA-256 | Piksel |
|---|---|---|---|
| [api-contract-results.txt](api-contract-results.txt) | 1802 | `b81c5d3ef384013c0cd271ce216a4a323f372ad1a56be6cda9c5c3a056a11c7a` | — |
| [browser-results.txt](browser-results.txt) | 17012 | `61edd8355c5484fb89abd1624fe6132131547f1c69509c2fb833987de9761c90` | — |
| [catalog.txt](catalog.txt) | 1446 | `0eaeac1a2513ae297e37f30befb8566486aa75f1a0ba2c8dd4393106cfd264ea` | — |
| [commit.txt](commit.txt) | 41 | `863d22f27b8809641e9fca321720ca8a2f4e4ae9de098cf679b2a115d8d4262c` | — |
| [revision.txt](revision.txt) | 70 | `73611ca2210cec46a048ebf2df62cf0a09ec3f1e88698e7f3499bb9749045fd9` | — |
| [screenshots/rh018-approved.png](screenshots/rh018-approved.png) | 100891 | `4ca0fd66a07cc7d9a93ba08ee03077aa13d544810ec461ca97c068ed1cb6ef68` | 1440 × 1362 |
| [screenshots/rh018-center.png](screenshots/rh018-center.png) | 84638 | `5ef30af4af13e9d54a474f87d43de49dc748b6e4b5348bafb62e64c8cefb3a23` | 1440 × 900 |
| [screenshots/rh018-confirmation.png](screenshots/rh018-confirmation.png) | 128316 | `76afb5ed7a047a10c337c01a80d9e4da52d45c2e345769683806dd66abf299ac` | 1440 × 1778 |
| [screenshots/rh018-currency.png](screenshots/rh018-currency.png) | 76009 | `419305e26cf79584acc418bf68b91fbeb14e6b59ade0520b38a15b0231979069` | 1440 × 900 |
| [screenshots/rh018-expenses.png](screenshots/rh018-expenses.png) | 76914 | `41bcaf1d304079d70afa8f4db6e42c06b94ae7133e097ee113df2e1e0a1d90cd` | 1440 × 900 |
| [screenshots/rh018-fully-consumed.png](screenshots/rh018-fully-consumed.png) | 76347 | `e3e23125d4b2d2539d32f2597b62c33b3ae3f6fdc2beca8cbaaa2a3eae481314` | 1440 × 900 |
| [screenshots/rh018-insufficient.png](screenshots/rh018-insufficient.png) | 71631 | `d966e6a0a382402ff58c2010269703b43e67e0424d3ab938a4c5da77710eb425` | 1440 × 900 |
| [screenshots/rh018-mobile.png](screenshots/rh018-mobile.png) | 32189 | `cae70fe028b8a333726d11a851485c7af054700e9abc99ce860d260c82e41ba0` | 390 × 900 |
| [screenshots/rh018-reconciled.png](screenshots/rh018-reconciled.png) | 73877 | `fc0a0d2f9082f28885a0a77215724327e99234ab84b88830ad4e6a81665b8dc8` | 1440 × 900 |
| [screenshots/rh018-restricted.png](screenshots/rh018-restricted.png) | 53216 | `11112afcdeedf5b7066673441e13a9e3aabeb9387dfc0464595751ca7027f7a0` | 1440 × 900 |
| [screenshots/rh018-uncertain.png](screenshots/rh018-uncertain.png) | 73615 | `51cac5c11c603396023d0988a9e4235e826377f9ce3eafe6b5cd58126beeb36b` | 1440 × 900 |
| [services.txt](services.txt) | 44 | `326ab6542c603fd935bc9149434accec833c6c335a985f6982ab876865ae3a9a` | — |

## Testler ve karşılaştırma

Windows 13 Node (1270,5549 ms) ve 18 Chromium testi: 7/7 (19,2 sn), 3/3 (13,0 sn), 4/4 (20,7 sn), 2/2 (11,5 sn), 2/2 (6,8 sn). Toplam 71,2 sn; bulut 108,7 sn. Kontrollü performans karşılaştırması değildir. 401 benzersiz test korunur (258 backend, 112 Vitest, 13 Node, 18 Chromium). OpenAPI 31 istemci, 29 ürün, 2 kimlik, 30 korumalı işlem, drift 0.

| Grup | Birebir | Toplam |
|---|---:|---:|
| RH-014 | 14 | 15 |
| RH-015 | 15 | 16 |
| RH-016 | 37 | 38 |
| RH-017 | 77 | 78 |
| RH-018 | 59 | 61 |
| Toplam | 202 | 208 |

Beş Chromium sürüm kaydı (bulut 156.0.8078.79, Windows 159.0.8154.6) ve bir eşzamanlılık PID kaydı (923,1087 → 826,980) dışında tüm gözlemler eşleşir. Katalog, commit, revizyon ve servis blob’ları birebir denetlenir. [Windows çıktısı](browser-results.txt) · [Bulut çıktısı](../browser-results.txt) · [Sözleşme](api-contract-results.txt)

## Finansal kabul

- 20,00 TRY onay: HTTP 200, PostgreSQL karar zamanı ve doğru aktör, audit farkı 1. Tahsis 100,00; onaylı 57,75 → 77,75; bekleyen 26,00 → 6,00; kalan 42,25 → 22,25. Prosedür, DB, HTTP, UI ve Workspace eşit. Dashboard TRY kalan -20,00, USD değişmedi.
- 60,00 TRY onay 409, bekleyen durum ve 42,25 bakiye korundu, audit 0. Tam 42,25 onay 200, kalan 0,00, kullanım %100, audit 1. Mükerrer ve reddedilmiş gider 409, öz-onay ve bağımsız proje 403, yetkisiz lider/üye/danışman/ilişkisiz koordinatör/yönetici ve eksik hedef 403. Yetkisiz okuma 404. Retlerde ek audit yok.
- Eşzamanlı iki istek, iki farklı PID 826 ve 980, bütçe kilit zinciri, bir 200 ve bir 409, tek onay, tek bekleyen, tek audit, onaylı toplam 87,75, kalan 12,25. PID’ler ortam kimliğidir; hangi isteğin kazandığı iddia edilmez.
- Playwright gerçek upstream 200 yanıtını düşürdü; tek POST, yetkili geri okuma approved, 22,25 kalan, audit 1, istemci atfı belirsiz. Gerçek altyapı kesintisi iddia edilmez.
- Koordinatör 17 gideri 12+5 okudu, lider yalnız bir gider satırı ve aynı kanonik özet, olağan üye bütçe/gider 404. TRY/USD ayrı, FX yok. Büyük bekleyen toplam 2000000000079.98 doğru. Sıfır USD tahsisinde kullanım 0 ve grafik yok; gidersiz USD bütçe 250,00.

## Görsel ve güvenlik sınırları

Altı görünüm × altı genişlik = 36 taşmasız ölçüm. Axe özet ve onayda 20’şer geçen kural, sıfır ihlal, incomplete=-. Tam WCAG veya diğer tarayıcı motoru kabulü değildir. 11 PNG bütünlük ve boyut denetiminden geçti, karşılaştırmalı görsel inceleme yapıldı. Görünür bütçe çubuğu, mobil liste, yetkisiz boş durum ve belirsiz yanıt/geri okuma ekranları gözlendi. Tam sayfa onay görüntüsünde modal ayrıntısının görünürlüğü sınırlıdır; klavye ve onay kanıtı tarayıcı çıktısına dayanır. Metinlerde JWT, Argon2 ve parola içeren PostgreSQL URL örüntüsü bulunmadı; bu biçimsel sır yokluğu ispatı değildir.

## Katalog ve CI

PostgreSQL 18.6, Alembic 0022_authentication_access, drift 0; 20 FORCE RLS tablo, 71 politika, 33 indeks, 5 yordam, 9 görünüm, 5 kanonik işlev, 9 yönetilen rol; sadece rh_app ve rh_credential_reader LOGIN. Üç servis sağlıklı. Üretim kodu, şema ve bağımlılıklar değişmez.

Kabul kaynağı `f65d722385a6d2a43cc6e7a1e795d76a68b6f52c`, teslim `13413cc7b1768ec47ff6e31458aa8083cd885858`, uygulama merge `ccb1b378aabfc70e4fd3faa5f887559533a5915d`. [PR #34](https://github.com/luciusarch/ResearchHub/pull/34), [PR CI](https://github.com/luciusarch/ResearchHub/actions/runs/47121614818), [Main CI](https://github.com/luciusarch/ResearchHub/actions/runs/47123189632) başarılı; job ve step metadata doğrulandı. Kapanış PR ve merge sonrası main CI nihai yayın kapısıdır; henüz başarılı sayılmaz. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED. Kazanılmış akademik puan iddiası yok.
