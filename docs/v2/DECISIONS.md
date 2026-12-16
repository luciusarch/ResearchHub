# Kararlar (v2)

Mimari ADR'ler [docs/architecture](../architecture) altındadır ve geçerlidir.

| No | Karar | Gerekçe |
| --- | --- | --- |
| D-01 | Yeni UI çatısı yok; yerel CSS ve mevcut Tailwind | Bağımlılık ve risk artmaz |
| D-02 | Token'lar düz `:root` içinde, `@theme` dışında | Tailwind kullanılmayan tema değişkenlerini atabilir |
| D-03 | Palet ve anlamsal katman ayrı; koyu tema ertelendi | Gelecekte tek katman geçersiz kılınır |
| D-04 | Kontrol kenarlığı `#73849D` | Eski `#AEBED1` 3:1 altında kalıyordu |
| D-05 | v2 belgeleri `docs/v2` altında; tarihsel akademik kanıt ve teslim manifesti dosyaları değiştirilmez | CI, manifestteki dosyaların özetlerini doğrular |
