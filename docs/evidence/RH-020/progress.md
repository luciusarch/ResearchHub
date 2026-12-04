# RH-020 · L1 bulut doğrulaması

**IN_PROGRESS** · Dal `feat/rh-020-library-mentor` · Taban `124add3e1975ca6183b8cec967304a7a30ea2e68`.

4 Aralık 2026’da odaklı kontroller, mevcut sabit imajdan başlatılan yalıtılmış PostgreSQL 18.6 kümesindeki atılabilir veritabanlarında çalıştı. Mevcut backend imajı ve salt okunur kaynak bağlamaları kullanıldı. `rh_app` test oturumları gerçek PostgreSQL LOGIN ile açıldı. Geliştirme servisleri ve `researchhub_pgdata` volume’u kullanılmaya devam etti. Geliştirme veritabanı `0026_team_builder_context` revizyonunda kaldı.

```text
APP_ENV=testing python -m pytest -p no:cacheprovider -v -s --tb=short tests/library
12 passed, 1 warning
```

Uyarı, Starlette TestClient’ın mevcut httpx bağımlılığına ilişkin kullanım dışı bırakma bildirimiydi. [Odaklı test çıktısı](focused-results.txt)

| Kontrol | Gözlenen sonuç |
|---|---|
| Yetki ve değişmez kimlik | Gerçek kısıtlı lider LOGIN’i ekledi ve düzenledi. Geçmiş lider, üye, kapsam dışı aktör, pasif hesap ve aktif olmayan proje reddedildi. Lider değiştiğinde özgün oluşturucu kaldı. |
| DOI ve URL | Normalize DOI çakışması `23505` üretti. Başka projede aynı DOI kabul edildi. Üç URL-only kayıt birlikte saklandı. Geçersiz konumlar `22023` döndürdü. |
| Eşzamanlı yazım | `pg_blocking_pids` çakışmayı gösterdi. DOI yarışında bir kaynak ve bir audit kaldı. Düzenleme yarışında eski sürüm `P2001` aldı ve son sürüm `2` oldu. |
| Atomik audit ve izinler | Çağıran rollback’i ve denetleyicinin `23514` reddi, kaynak ve audit değişikliklerini geri aldı. `rh_app` doğrudan DML ve rol yükseltme denemelerinde reddedildi. |
| İleri geçiş | `0027_library_resource_commands` üzerine geçildi. 31 mevcut kaynak, beş iş audit olayı, iki rıza olayı ve DOI indeks tanımı korundu. `alembic current --check-heads` ve `alembic check` geçti. |

Katalog, 20 FORCE RLS alan tablosu, 87 public politika, 33 indeks, yedi yordam, dokuz rapor görünümü, yedi kanonik fonksiyon, 10 yönetilen rol ve bir FORCE RLS rıza tablosu gösterdi. L1, dört politika ve iki yordam ekledi.

Smoke profili, seed `42` ve `2026-12-03T00:00:00Z` referans anıyla taban imajında ve L1 kaynaklarında aynı parmak izini verdi.

```text
828a1b6c922027d204c355351d8b7818fd929032200aa4e9e814947c795e5660
```

Şema, bütünlük, yetkilendirme, audit, öneri, seed, çekirdek API ve kimlik doğrulama paketlerinde toplam 199 test geçti. `npm --prefix frontend run contract:check` OpenAPI farkı bulmadı. `npm --prefix frontend run contract:test` 19 testte geçti. Belge doğrulaması ve `git diff --check` başarılı oldu.

Danışman komutları, HTTP yazım API’leri ve tarayıcı iş akışı sonraki aşamalardadır. [L1 sözleşmesi](../../LIBRARY_MENTOR.md)
