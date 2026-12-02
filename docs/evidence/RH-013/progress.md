# RH-013 · Kontrol noktaları

Taban `9b85d1afaac984160db61c42382a4803076f17ca` ve PR #22/#23 birleşmiş durumda. PostgreSQL 18.6, Alembic `0022_authentication_access`. Önceki test envanteri 238 backend ve 4 frontend. Dal `api/rh-013-core-endpoints`.

| Nokta | Durum |
|---|---|
| A · `de1d700` | Taban, RLS/ACL, yerel nesneler ve API sözleşmesi incelendi. Mevcut Alembic head korundu. |
| B · `ec60772` | Proje, fırsat ve ortak okuma sözleşmeleri uygulandı. |
| C · `d7a43cb` | Proje, ekip ve görev komutları ile imleçli görev okuması doğrulandı. |
| D · `b9238e6` | Başvuru, gider onayı ve finans okumaları doğrulandı. |
| E · `2c01ff3` | Raporlar, kapsamlı alt koleksiyon okumaları ve maskeli profil doğrulandı. |
| F · `709c194` | Yetki, işlem hataları, bağlantı ve dört HTTP yarışı doğrulandı. |
| G · `9fb9994` | Ayrı Compose ağındaki TCP kabulü, 262 testlik bulut regresyonu, kanıtlar ve CI adımı. |
| Windows kapanışı | PR #24 `7d860d3` ile birleşti. 15 özgün dosya, 20 odaklı test, gerçek TCP kabulü ve başarılı PR/main CI ile RH-013 VERIFIED. |

[Ürün sözleşmesi](../../CORE_API.md)

## B · Temel okuma

Kimlik doğrulama etkin modunda proje, alt koleksiyonlar ve fırsat uçları kaydoldu. Ürün kimlikleri metin ve hatalar RH-012 sözleşmesinde. Kısıtlı PostgreSQL LOGIN’le 2 odaklı test, 2,38 sn. Proje detayında üç skaler hesap, projeler RLS’si, 404 eşdeğerliği, açık fırsat ve sahibine özel görünürlük sınandı. C adımı görev sayfası ve ilk üç komut. [Sözleşme](../../CORE_API.md)

## C · Proje, ekip ve görev komutları

2 odaklı test, 3,05 sn. Ürün HTTP’sinde proje 201, üye 200, görev geçişi 200. Ayrı gözlem bağlantısında lider, üyelik, görev tamamlama zamanı ve audit kayıtları doğrulandı. Hatalı tarih, rol, limit, mükerrer üyelik ve eski beklenen durum reddedildi. İmzalı görev imleci ve tekrar sayfalama doğrulandı.

## D · Başvuru ve finans

2 odaklı test, 3,10 sn. Başvuru 201 ve masraf onayı 200, ayrı bağlantıda aktör ve audit doğrulandı. Mükerrer ve karar verilmiş kayıt 409, kapsam dışı 403/404. Bütçe 42,25 → 22,25 TRY, onaylı 77,75 TRY kanonik görünüm ve HTTP’de eşleşti.

## E · Kanonik rapor ve mahremiyet

2 odaklı test, 3,04 sn. Dokuz görünüm ve üç hesap işlevi ürün okumalarında kullanılıyor. Fan-out, 2.000.000.000.079,98 bekleyen toplamı, sıfır tahsis, maskeli öz profil, boş beceri ve audit kapsamı doğrulandı. Mentorluk, araştırma, beceri ve dashboard okumaları ekli. Katalog değişikliği yok.

## F · İşlem ve bağımsız doğrulama

Odaklı pakette 20 test, 40,77 sn. Dört HTTP yarışında iki `rh_app` PID’sinin PostgreSQL kilidi beklediği, bir kazanan/409 ve tek audit doğrulandı. Ertelenmiş 422, audit 422, geçersiz çıktı 500 ve bağlantı kaybı 503 işlemi geri aldı. İnceleme eski tarih ayrıştırıcısının epoch metnini kabul ettiğini gösterdi. Girdiler açık saat dilimli RFC 3339 ile sınırlandı. Audit hata fixture’ı başlangıçta alfabetik tetikleyici sırası nedeniyle doğrulamadan sonra çalışıyordu. Test kurulumu düzeltildi. F sonucu kaynak kod ve testlerde, çalışma zamanı kanıtı G’de.

## G · TCP kabulü, regresyon ve teslim

Ayrı ağda üç sağlıklı Compose servisiyle gerçek HTTP oturumu kullanıldı. Sentetik beş hesabın kimlik bilgileri izole test DB’sinde hazırlandı ve seed parmak izi önce kaydedildi. Komutlar, raporlar, kapsam reddi ve sağlık sonuçları kaydedildi. Paralel başlatılan ayrı `python -O` oturumu ilk toplu koşuda iki fixture’ın paylaşılan test rolü kilidini zaman aşımına uğrattı. Son birleşik koşu seri çalıştırıldı. [Ağ kabulü](runtime-results.txt) · [Regresyon](test-summary.txt) · [Windows kılavuzu](../RH-013-windows.md)

## Windows kabulü

`docs/rh-013-windows-verification` dalı doğrulanmış `main` birleşiminden açıldı. 4.260 baytlık ZIP’in 15 dosyasının CRC, SHA-256, UTF-8/CRLF ve Git blob denetimleri geçti. Odaklı Windows sonucu 20 test ve 19,24 saniye. 16 odaklı kayıt eşleşti, dört yarış yalnız PID alanında farklı. TCP sonucu ve katalog eşleşti. Uygulama ve birleşim CI adımları başarılı. AC-09 TESTED ve AC-10 PLANNED. [Özgün kanıt](windows/README.md) · [Birleşim CI](https://github.com/luciusarch/ResearchHub/actions/runs/46840528673)
