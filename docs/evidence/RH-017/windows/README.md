# RH-017 · Özgün Windows kabulü

## Kimlik ve bütünlük

Özgün `ResearchHub-RH-017-Windows-Evidence-8bc16ec16eb1.zip` arşivi 1.181.689 bayt, SHA-256 `20db1bdd456eb27c6317d99da1fe67991c7801afc2e383a945c26552792116e5`. Güvenli yollar, tekil girdiler, CRC ve ayrı SHA-256 değerleri denetlendi. Altı BOM’suz UTF-8 metin ve 14 geçerli PNG, toplam 1.279.037 bayt. Sözleşme çıktısında 30 CRLF ve 68 ANSI dizisi, diğer metinlerde LF korunur. Arşiv değil özgün girdiler depoya eklenir. Dar kapsamlı `.gitattributes` normalizasyonu engeller. Kapanış betiği çalışma ağacı, hazırlık alanı ve commit blob'larının özgün baytlarla eşleşmesini zorunlu tutar.

| Özgün girdi | Bayt | SHA-256 | Piksel |
|---|---:|---|---|
| [api-contract-results.txt](api-contract-results.txt) | 1801 | `0aa7a62b36911b0f8b54cd62f496fc7297e3c563bcb5bd847b50d373dea2a6ad` | — |
| [browser-results.txt](browser-results.txt) | 12152 | `1a767815c30a1d073e816764d2ac0716666f0d234f3aa4c9a2968608ea23f979` | — |
| [catalog.txt](catalog.txt) | 1446 | `0eaeac1a2513ae297e37f30befb8566486aa75f1a0ba2c8dd4393106cfd264ea` | — |
| [commit.txt](commit.txt) | 41 | `435e279a23e49e2e9f87d4159fa52f673180dab84712fe5643bec9aad548f04d` | — |
| [revision.txt](revision.txt) | 70 | `73611ca2210cec46a048ebf2df62cf0a09ec3f1e88698e7f3499bb9749045fd9` | — |
| [screenshots/rh017-create.png](screenshots/rh017-create.png) | 94402 | `5f28ef293c13ec5e67382a8ee56045a7fb1b4b09e43633be90cc5b364d331475` | 1440 × 1134 |
| [screenshots/rh017-created.png](screenshots/rh017-created.png) | 77627 | `39e65d1a8b39b0f7e4a3e2beb090a7a498dac1ed09dc2b02f58f6dae23df91fc` | 1440 × 900 |
| [screenshots/rh017-kanban-mobile.png](screenshots/rh017-kanban-mobile.png) | 25620 | `5508cbc13eecf773af934094d04a74c1bc3d5e1066f74654394609a58729bd96` | 390 × 900 |
| [screenshots/rh017-kanban.png](screenshots/rh017-kanban.png) | 147606 | `2ea1e914778c0d1e67750c0995bf9ff68e07574ce793e0859265e4464f9e575f` | 1440 × 2862 |
| [screenshots/rh017-linked.png](screenshots/rh017-linked.png) | 138276 | `c675ceeea73615b98369823bba0389f13a69fd94e8247ad73ed3e7be2a300de0` | 1440 × 1668 |
| [screenshots/rh017-member-added.png](screenshots/rh017-member-added.png) | 96556 | `4635a622cb46e45302aa2bad20e6fa5bda07acca00e2a2a4e109131d052ac600` | 1440 × 1134 |
| [screenshots/rh017-member-confirm.png](screenshots/rh017-member-confirm.png) | 98990 | `2789fe7fb300f62aaec0343af52ffd48724418ccb5258f9241a07c700571223b` | 1440 × 1202 |
| [screenshots/rh017-milestones.png](screenshots/rh017-milestones.png) | 73839 | `1b426d024d67906dd5c540cfaaba932c90be91bd497200d08bd02317aac35cc9` | 1440 × 900 |
| [screenshots/rh017-projects-mobile.png](screenshots/rh017-projects-mobile.png) | 29428 | `8f90ccea252189f20b999accb3adaba52de1cfeab1f35f856ee5f9b5537d71c9` | 390 × 900 |
| [screenshots/rh017-projects.png](screenshots/rh017-projects.png) | 72367 | `782f757e8aabeb7d8339c22c35c2cd8ddfb895f7c16e79c2506828ed78a2fdd7` | 1440 × 900 |
| [screenshots/rh017-skills.png](screenshots/rh017-skills.png) | 72490 | `191587c9433297a2329a39ffc9c004c04a88065c6209b055bc55f543529a5b80` | 1440 × 900 |
| [screenshots/rh017-task-done.png](screenshots/rh017-task-done.png) | 129638 | `79f1bdd2201eabdad53567a5c93ed5909722976ca1370c636a00507026020fb7` | 1440 × 1759 |
| [screenshots/rh017-task-stale.png](screenshots/rh017-task-stale.png) | 129222 | `5bbbc9e4eb3e14e8fa22763ac1eb57f835533ab9217858d26d4097887a3bf6e7` | 1440 × 1741 |
| [screenshots/rh017-workload.png](screenshots/rh017-workload.png) | 77422 | `d7f2c73f43a3ac4d6c895d421245b1aabe6c35f6325e60e8fedb62b536bec379` | 1440 × 900 |
| [services.txt](services.txt) | 44 | `326ab6542c603fd935bc9149434accec833c6c335a985f6982ab876865ae3a9a` | — |

## Sözleşme, regresyon ve karşılaştırma

Windows'ta 13 Node testi (1126,3157 ms, 0 başarısız, 0 atlanan) ve 14 Chromium testi geçti. Tarayıcı grupları 7/7 (17,3 sn), 3/3 (12,4 sn), 4/4 (20,5 sn), toplam 50,2 sn. Bulut grupları 31,3 + 18,0 + 32,5 = 81,8 sn. Bunlar kontrollü performans karşılaştırması değildir. OpenAPI 31 istemci, 29 ürün, 2 kimlik ve 30 korumalı işlem, drift 0. Windows tekrarları benzersiz envanteri artırmaz: 258 backend + 93 Vitest + 13 Node + 14 Chromium = **378**.

| Gözlem | Tam eşleşme | Toplam |
|---|---:|---:|
| RH-014 | 14 | 15 |
| RH-015 | 15 | 16 |
| RH-016 | 37 | 38 |
| RH-017 | 77 | 78 |
| Toplam | 143 | 147 |

Dört fark yalnız Chromium sürümüdür: Windows 159.0.8154.6, bulut 156.0.8078.79. Katalog, revizyon, servis ve kabul commit'i metinleri bulut blob'larıyla bayt düzeyinde karşılaştırılır. [Windows tarayıcı çıktısı](browser-results.txt) · [Bulut tarayıcı çıktısı](../browser-results.txt) · [Sözleşme çıktısı](api-contract-results.txt)

## Yerel yazımlar ve negatif sonuçlar

- Bağımsız proje 20, fırsat 2'ye bağlı proje 21: iki gerçek 201, iki planning proje, iki etkin lider, iki audit. Klavye ile onay. İstanbul 10:30/17:45 girişlerinin UTC değerleri sırasıyla `2026-12-06T07:30:00.000Z` ve `2027-03-08T14:45:00.000Z`; DB eşit. Kapalı fırsat 403, geçersiz kapasite 422, fazladan proje/lider/audit sıfır. Bağlı proje RH-016 aday seçiminde görüldü.
- Etkin ekip 2 → 3, aday 1, HTTP 200, bir `member_added` audit ve geri okuma 200. Mükerrer, dolu ekip ve planning proje 409; olağan üye 403, kullanılamayan aday 404. Retlerde ek yazım sıfır. Kilometre taşı, beceri, iş yükü gerçek raporları okundu.
- İmleç ilk 12, ikinci 2, toplam 14 tekil görev; sunucu sırası, filtre ve yazım sonrası sıfırlama. Çapraz filtre/proje imleci 422. READ COMMITTED sayfaları ortak snapshot değildir.
- Görev `review → done` HTTP 200, uygun 4, tamamlanan 1 → 2, ilerleme %25 → %50; sunucu zaman damgası, tek audit, Dashboard ve iş yükü güncellendi. `done → review` HTTP 200, `completed_at` NULL, ilerleme %25, tek audit.
- Bayat `expected_status=review`, rakip `in_progress` commit'i sonrası 409; son durum `in_progress`, ek audit 0, UI güncel okuma. Lider dört, üye bir görev; kanonik uygun 4, tamamlanan 1, ilerleme %25. Kendi görevinde üye 200; üye iptali/arşivi, başka görev ve danışman yazımı 403; ilişkisiz okuma 404, danışman okuma 200; ret auditleri 0.
- Arşivleme HTTP 200, tarih korundu, uygun görev 4 → 3, ilerleme %25 → %0, tek audit. Yanıt kaybı Playwright enjeksiyonudur: gerçek upstream 200, tek PATCH, yetkili okumada review, gözlemci audit farkı 1, istemci açısından kesin atıf yok. Gerçek altyapı kesintisi iddia edilmez.

## Yerleşim ve erişilebilirlik

List, creation, workspace, team, milestones, skills, workload, kanban, task-detail ve conflict görünümü 360/390/768/1024/1280/1440 px: 60 ölçümde scrollWidth = viewport. Axe creation 21, kanban 22 geçen kural, iki taramada sıfır ihlal ve yeni otomatik açık inceleme maddesi yok. Önceki RH-014/15 kontrast inceleme sınırları devam eder. Tam WCAG, ekran okuyucu ve diğer tarayıcı motoru kabulü değildir.

14 PNG'nin tamamı açılıp bütünlük/boyut denetimi yapıldı ve karşılaştırmalı görsel inceleme gerçekleştirildi. Mobil Kanban yığılmış, masaüstü tam sayfa Kanban uzun sütun içeriyor. Görüntü dışında kalan içerik görsel olarak doğrulanmış sayılmaz. İncelenen metinlerde JWT, Argon2 kodlaması veya parola içeren PostgreSQL URL örüntüsü bulunmadı; bu tarama tüm sırların yokluğunun biçimsel ispatı değildir.

## Katalog ve GitHub

PostgreSQL 18.6, `0022_authentication_access` head, drift yok. 20 FORCE RLS tablo, 71 politika, 33 indeks, 5 yordam, 9 görünüm, 5 kanonik işlev, 9 yönetilen rol. Sadece rh_app ve rh_credential_reader LOGIN; ayrı kimlik bilgisi okuyucusu, yönetilen üyelik yok, yükseltilmiş rol yetkisi yok. Üç servis sağlıklı. Üretim uygulaması, migration, bağımlılık kilitleri ve API sözleşmesi değişmez.

- Uygulama kabul kaynağı `147c85ef7d51781335d1f16dda26b396f5ae417e`; son uygulama `aafa4b027377156add07fb3f4b281c8cfc8fa382`. Aralarındaki fark belge ve kanıtlar. [PR #32](https://github.com/luciusarch/ResearchHub/pull/32).
- Uygulama CI [47071118731](https://github.com/luciusarch/ResearchHub/actions/runs/47071118731) ve uygulama birleşimi `4bba91a8ccbb1c00a138b2dda55db8b0a3ac7e90` sonrası Main CI [47072213915](https://github.com/luciusarch/ResearchHub/actions/runs/47072213915) tamamlanmış başarılı; RH-017 adımı dahil. Ham CI günlükleri değil job/step metadata'sı doğrulanmıştır.
- Bu belge Windows kanıtı ve uygulama CI kapısını karşılayan kapanış önerisidir. Kapanış PR CI'sı ve merge sonrası main CI ayrıca doğrulanmalıdır; henüz sonuç iddia edilmez. AC-01–08 VERIFIED, AC-09 TESTED (RH-025), AC-10 PLANNED (bütünleşik kabul). Kazanılmış akademik puan iddiası yok.
