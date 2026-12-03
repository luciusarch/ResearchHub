# RH-019 Paket A · Kontrol noktaları

## A1 · Rıza, keşif ve skor sözleşmesi

`main` = `0e0498233ba95fbd80877dbe17c3bdbc3da063fc`. PR #34 ve #35 birleşmiş. Bu SHA için 47129626034 başarılı. RH-018 VERIFIED ve başlangıç benzersiz envanteri 401.

Açık sürüm 1, yalnız kendi etkin öğrenci işlemi, sonlu veriliş/geri çekme zamanları ve örtük katılımı engelleyen NULL varsayılanlar tanımlandı. Ayrı özel ekleme geçmişi RH-010 iş olaylarını korur. Aktif lider öğrenci ve mevcut kapasite keşfi sınırlar. Özel NOLOGIN rolü ve dar şema erişimi mevcut kimlik ile çalışır. ADR-007 ağırlıkları ve 78,25 bağımsız örnek belgelendi. A2 şema ve yetki, A3 skorlama ve gerçek kabul bekliyor. [Sözleşme](../../TEAM_RECOMMENDATION.md) · [Başlangıç CI](https://github.com/luciusarch/ResearchHub/actions/runs/47129626034)

## A2 · Rıza yaşam döngüsü ve yetki

`0023_recommendation_consent`, üç nullable profil alanını, korunan ekleme geçmişini ve `rh_recommend` NOLOGIN sahibiyle beşeri kimliğe bağlı SQL girişlerini ekler. Tarihsel profil ve tercih düzenleme katılım sağlamıyor. PostgreSQL 18.6 üzerinde kısıtlı iki gerçek LOGIN ile sekiz rıza testi geçti. Eşzamanlı geri çekme/yeniden verme, işlem geri alması, mevcut iş audit sözleşmesi ve boş 0022↔0023 geçişi doğrulandı. Olay kaydı varken geri alma `23514` ile durdu. [Test çıktısı](consent-results.txt)
