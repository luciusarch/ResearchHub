# RH-019 · Özgün Windows kabulü

Arşiv `ResearchHub-RH-019-Windows-Evidence-70f6d55da10d.zip`, 186.615 bayt, SHA-256 `c1de089a3b9d60f7e2e8d3f8d0731550164e79079f3294ed76ddf340c6700b9a`. CRC, tekil güvenli yollar ve her girdinin SHA-256 değeri doğrulandı. Yedi özgün UTF-8 metin, üç PNG; toplam 218.016 bayt. Özgün ZIP girdileri yeniden yazılmaz. Sözleşme çıktısındaki 32 CRLF ve doğrulama çıktısındaki 8 CRLF korunur. [Kapanışta yeni çalıştırılan Node regresyonu](validator-regression.txt) özgün ZIP'in parçası değildir.

| Özgün girdi | Bayt | SHA-256 | Piksel |
|---|---:|---|---|
| [api-contract-results.txt](api-contract-results.txt) | 2020 | `b8e0072e56de43c1b9d1ad64a3d6dea121557fb4851a0f23981292c980d21c62` | — |
| [browser-results.txt](browser-results.txt) | 18743 | `32d37610c21b4c2181dcafb4cf403b3b9b0e7b624ec4ff0924da8e70da3eedbf` | — |
| [browser-validation.txt](browser-validation.txt) | 531 | `7c46efd251c9efa83d19c94367d54fe34a09daf37de06a7e92aa26fd84697d94` | — |
| [catalog.txt](catalog.txt) | 1533 | `a1969607285988a2054c3f4f0f1d7603575a251c8c2e8c80fd66f8ae5cd7ce57` | — |
| [commit.txt](commit.txt) | 41 | `c0f759c06e8c30ca9ade540263b6430a1c8237a05c83982954e07f6b636c893f` | — |
| [revision.txt](revision.txt) | 69 | `0eb2ef871ddf7bf96c8819045f3aab794fb2254540e6aa16c83bd49ed3456035` | — |
| [screenshots/rh019-consent-regranted.png](screenshots/rh019-consent-regranted.png) | 31852 | `3d4aad5b9bc1429300657da86edce146519878ba719a1625e00a263a0b3e326d` | 1132 × 682 |
| [screenshots/rh019-ranking-desktop.png](screenshots/rh019-ranking-desktop.png) | 104112 | `60e618f846b840a0ecfd3ddc4faca4954ad3f5b9daf7719cd6e42ae38a2291db` | 1440 × 1413 |
| [screenshots/rh019-ranking-mobile.png](screenshots/rh019-ranking-mobile.png) | 59071 | `3af93be567114c65d7f25c66ae5efc371bea6f6855752f549063a2ef9b3d0cbe` | 360 × 1599 |
| [services.txt](services.txt) | 44 | `326ab6542c603fd935bc9149434accec833c6c335a985f6982ab876865ae3a9a` | — |

## Windows ve bulut karşılaştırması

Windows Node 15/15 (1418,9436 ms), Chromium 20/20: 7+3+4+2+2+2; süreler 17,5+11,8+20,1+11,1+7,2+11,1 = 78,8 sn. Bulut Chromium toplamı 153,0 sn; ortam süreleri kontrollü performans kıyaslaması değildir. Özgün kabul envanteri 435 (286 backend, 114 Vitest, 15 Node, 20 Chromium); RH-011 benchmark smoke bu toplamın dışındadır. Kapanışta dört yeni Node doğrulayıcı regresyonu ile 19 Node ve 439 benzersiz test envanteri (435+4); eski tarayıcı testleri tekrar sayılmaz. [Bulut kabulü](../final/browser-results.txt)

| Grup | Birebir | Toplam |
|---|---:|---:|
| RH-014 | 14 | 15 |
| RH-015 | 15 | 16 |
| RH-016 | 37 | 38 |
| RH-017 | 77 | 78 |
| RH-018 | 59 | 61 |
| RH-019 | 20 | 20 |
| Toplam | 222 | 228 |

Beş Chromium sürüm kaydı 156.0.8078.79 → 159.0.8154.6; bir RH-018 eşzamanlılık kaydında iki PostgreSQL PID 1028,1109 → 841,993. Diğer alanlar değişmez. Dört katalog/commit/revizyon/servis blob'u birebir. Mobil PNG yüksekliği 1643 → 1599, genişlik 360; piksel eşitliği iddiası yok. Görsel hiyerarşi sade kalmıştır, tam görsel tasarım kabulü veya WCAG sertifikası değildir.

## Gerçek ürün kabulü

Tercih kaydı rıza sağlamadı. Sürüm 1, mükerrer no-op, geri çekme, geri çekme sonrası tercih düzenleme ve açık yeniden rıza ile `granted,withdrawn,granted` özel geçmişi atomik olarak eşleşti. PostgreSQL, HTTP ve UI 41,25 + 16,00 + 15,00 + 6,00 = 78,25; yetkisiz kapsam 404, limit 1/50 ve geçersiz 422. Rıza geri çekilen aday sonraki keşiften çıkarıldı. Elle üyelik ayrı yetkiyle 200 ve tek native audit; bu akış güncel öneri rızasını atomik denetlemez. Etkin üye yeniden rızadan sonra önerilmedi. Oturumlar yalıtıldı. 12 genişlik ölçümü taşmasız, dört axe taraması sıfır ihlal ve sıfır tamamlanmamış kural, klavye rıza ve üyelik onayı başarılı. Diğer aday uygunluk ayrıntıları bulut/backend kanıtındadır; Windows çıktısına ayrı deneyler atfedilmez.

PostgreSQL 18.6, `0026_team_builder_context`, drift 0, 20 alan FORCE RLS tablo, 83 public politika, 33 indeks, 5 yordam, 9 görünüm, 7 kanonik işlev, 10 yönetilen rol, 1 özel FORCE RLS rıza geçmişi, iki gerçek kısıtlı LOGIN. Üç servis sağlıklı. İstemci 38, ürün 36, kimlik 2, korumalı 37 işlem, OpenAPI toplam 41.

## Windows doğrulayıcı düzeltmesi

Özgün 20 Chromium testi başarılıydı; sabit kabul commit'indeki doğrulayıcı yalnız Linux `✓` ve `/` biçimini tanıdığı için Windows `ok` ve ters eğik çizgi biçiminde 0 yerine 2 başarı beklerken durdu. Geçici çapraz platform doğrulayıcı özgün kanıtı değiştirmeden beş doğrulayıcıyı tamamladı ve ZIP oluşturuldu. Kapanış, aynı dar düzeltmeyi kalıcı hale getirir; iki ayrı başarılı RH-019 test satırı aranır, eksik/tekrarlı/yanlış spec ve başarısız/atlanmış koşular ile değiştirilmiş skor reddedilir. [Kılavuz](../../RH-019-windows.md)

Kabul commit'i `cca5e1f4749a7b4d4118aaaefd868926e3ec27c1`, uygulama merge `d9183b3d82f4882c99b560de8182859cf106f544`. [PR #36](https://github.com/luciusarch/ResearchHub/pull/36), [PR CI](https://github.com/luciusarch/ResearchHub/actions/runs/47196474998) ve [Main CI](https://github.com/luciusarch/ResearchHub/actions/runs/47197983055) başarılı. Kapanış PR ve main CI nihai yayın kapılarıdır. Üretim kodu, migration, bağımlılık ve rol politikası değişmez; yalnız test aracı, test komutu, kanıt ve belge değişir. RH-024 bağımlılığı korunur; AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED.
