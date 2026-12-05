# RH-024 · Cloud–Windows gözlem karşılaştırması

PR CI #107 ([job 145723838372](https://github.com/luciusarch/ResearchHub/actions/runs/47536123627/job/145723838372)) gerçek logundaki tarayıcı bölümünden ve özgün Windows ZIP'in `browser-results.txt` dosyasından koşu sırasıyla 412 `RHxxx_` satırı alındı. Log zaman damgaları ve satır sonları ayıklandı. Karşılaştırma tüm gözlem metnini kapsar; iş değerleri normalleştirilmez. Yalnız Chromium sürüm alanı ve PostgreSQL süreç kimlikleri platform alanı olarak normalleştirilmiştir; bu koşuda Chromium sürümleri zaten birebir aynıdır.

| Kategori | Adet |
| --- | ---: |
| Birebir | 411 |
| Beklenen ortam farkı | 1 |
| Açıklanamayan fark | 0 |
| Karşılaştırılamayan | 0 |
| RH-024 birebir | 21 / 21 |

Tek fark `RH018_CONCURRENCY` satırında PID çifti: cloud `855,1006`, Windows `1337,1490`. Kalan alanlar (201/409 değil, bu bütçe yarışının 200/409 HTTP sonucu, tek onay, tek bekleyen, 87,75 toplam, 12,25 bakiye, audit 1) eşleşir. 5 Chromium sürüm alanı aynı `159.0.8154.6` değerindedir.

LF ile birleştirilmiş sıralı satırların (son LF hariç) SHA-256 değerleri:

- Windows ham: `198ec96ce954eb98d2689117aef194ecef9ce32b56283a8743afeccd6c819764`
- Cloud ham: `499009c45bf2da2c6526ac755fdf34249031394c6a77520f7e2a52512b6d945a`
- İki tarafta normalleştirilmiş: `017afc3b855b38ba6a7f692ea6d0cc42e57295bf598f280da9cafc0383c1dbde`
- 21 RH-024 satırı, normalleştirme gerekmeksizin iki tarafta: `e77fdec8308b78b617adf5cd040231b3f0b9da062183c0bf4979d9a70b39d4d9`

[RH-024 gözlem kaydı](observations.txt), PR CI gerçek RH-024 satırlarından oluşturuldu ve Windows'tan alınan sıralı 21 satırla SHA-256 eşleşmesi doğrulandı. Tüm 412 ham gözlem özgün ZIP ve GitHub Actions loglarında kalır; burada özet ve hash karşılaştırması yayımlanır. Süre, ekran piksel eşitliği veya yeni benchmark performans ölçümü yapılmış sayılmaz.

Tam koşuda RH-021 sonrası dinamik başlangıç değerleri odaklı testten farklıdır: ilerleme 50.00→25.00→50.00, bakiye 22.25→12.25, onay 10.00, audit 1, danışman iş yükü 0→1. Bu değerler bulut ve Windows'ta aynıdır. RH-024'ün iki renk kontrastı inceleme işareti ve [açık kapsam maddeleri](../../RH-024.md) korunur. [Makinece okunur sonuçlar](validation.json)
