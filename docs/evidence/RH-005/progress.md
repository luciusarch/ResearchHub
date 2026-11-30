# RH-005 ilerleme kaydı

| Aşama | Sonuç ve yeniden başlatma noktası |
|---|---|
| Taban | `828f3e056ab412a781af6f03b013a0a3f522edce`. PR #7 ile RH-004 uygulaması ve Windows kapanışı main geçmişinde. RH-002–004 ve AC-01–04 VERIFIED. |
| Üretici | Checkpoint `ca1b06ea9c72019e1a19fa092660c2468c2c2957` uzak dala gönderildi. Smoke, demo ve scale üretimi aynı parametreyle eşdeğer ve başka seed ile farklı. |
| Yükleme ve doğrulama | Checkpoint `c6ef837fcd046762c3575972de4f3bca5cdaf29c` uzak dala gönderildi. Başvuruya liderden önce yazma düzeltildi. Test kancası doğrulamadan önceye alındı ve bağlantı yönlendirmeleri reddedildi. |
| Regresyon | `pytest -q tests/seed`, 19 geçti. Birim, entegrasyon, şema, RH-004 ve frontend ile toplam 84 geçti. `alembic current --check-heads` ve `alembic check` başarılı. |
| Demo ve dokümantasyon | `python -m app.seed --profile demo --seed 42 --reference-time 2026-01-01T00:00:00Z`, yeni ve açıkça seçilmiş geçici hedefle çalıştı. 5.279 satır ve 79 sıfır ihlal. Aynı fingerprint ile tekrar, validate-only ve dry-run tamamlandı. Geçici hedef kaldırıldı. |
| Kalan kabul | RH-005 TESTED. PR/CI ve gerçek Windows kanıtı bekliyor. |

[Komutlar ve kanıt](../RH-005.md) · [Demo manifesti](demo-manifest.json) · [Test sonuçları](validation-results.txt)
