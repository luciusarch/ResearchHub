# ResearchHub yol haritası

Süreler Europe/Istanbul saat dilimindedir. İç teslim 24 Aralık 2026, akademik son teslim 27 Aralık 2026 saat 23:59. S/M/L göreli karmaşıklıktır. Aynı tarih aralığındaki bağımsız görevlerin paralel yürütülebilmesi varsayılmıştır. Kapasite daralırsa Katman 2 ertelenir. Her satırın kabulü belirtilen kanıtla yapılır.

| Görev | Amaç / teslim | Bağımlılıklar | Öncelik / karmaşıklık | Önerilen dal | Kabul ve doğrulama | AC |
|---|---|---|---|---|---|---|
| RH-001 | Kaynak denetimi, mimari, sözlük | — | P1/L | docs/rh-001-project-foundation | 8 kaynak, 11 ADR ve 10 ölçüt belge denetimi | 01–10 |
| RH-002 | Compose, sabit sürümler ve servis iskeletleri | RH-001 | P1/M | infra/rh-002-development-environment | VERIFIED · [Compose, Windows ve GitHub Actions doğrulaması](docs/evidence/RH-002.md) | 03/10 |
| RH-003 | Şema ve Alembic revizyonları | RH-002 | P1/L | db/rh-003-schema | VERIFIED · [PostgreSQL 18, Windows ve GitHub Actions doğrulaması](docs/evidence/RH-003.md) | 01/02/03/04 |
| RH-004 | Kısıtlar ve yazma bütünlüğü | RH-003 | P1/L | db/rh-004-integrity | VERIFIED · PostgreSQL 18.6, 13 gerçek yarış senaryosu, Windows ve GitHub Actions. [RH-004 doğrulaması](docs/evidence/RH-004.md) | 03/04 |
| RH-005 | Deterministik sentetik tohum | RH-004 | P1/M | db/rh-005-seed | VERIFIED · 5.279 demo kaydı, Linux ve Windows’ta eşleşen mantıksal parmak izi, GitHub Actions. [RH-005 doğrulaması](docs/evidence/RH-005.md) | 03/05 |
| RH-006 | Beş prosedür | RH-004 | P1/L | db/rh-006-procedures | VERIFIED · PostgreSQL 18.6 üzerinde beş CALL ve dokuz yarış. Windows ve GitHub Actions doğrulandı. [RH-006 kanıtı](docs/evidence/RH-006.md) | 03/06 |
| RH-007 | Sekiz görünüm | RH-004 | P1/M | db/rh-007-views | VERIFIED · PostgreSQL 18.6 katalog, fan-out ve commit/rollback Windows ve bulutta doğrulandı. GitHub Actions başarılı. [RH-007 kanıtı](docs/evidence/RH-007.md) | 07 |
| RH-008 | Dört kanonik işlev | RH-007 | P1/M | db/rh-008-functions | VERIFIED · PostgreSQL 18.6 katalog, maske, işlem ve yetki kanıtları Windows ve bulutta eşleşti. GitHub Actions başarılı. [RH-008 kanıtı](docs/evidence/RH-008.md) | 08 |
| RH-009 | Roller, RLS ve işlem bağlamı | RH-006, RH-007, RH-008 | P1/L | db/rh-009-authorization | VERIFIED · PostgreSQL 18.6, 20 FORCE RLS tablosu, beş kısıtlı CALL, tam raporlar ve dokuz kilit yarışı. Windows kanıtı ve PR #16/main CI doğrulandı. [RH-009 kanıtı](docs/evidence/RH-009.md) | 09 |
| RH-010 | Maske, denetim ve ayrı sahipler | RH-009 | P1/M | db/rh-010-masking-audit | VERIFIED · Kanonik telefon maskesi, kapsamlı profil, salt eklemeli audit ve yönetici metadata raporu. Windows ve PR #18/main CI doğrulandı. [RH-010 kanıtı](docs/evidence/RH-010.md) | 09 |
| RH-011 | Benchmarks ve isteğe bağlı indeksler | RH-005, RH-009 | P1/M | perf/rh-011-benchmarks | VERIFIED · Üç ölçek, iki dağılım, Windows ve bulutta eşleşen 240 okuma bloğu, dört isteğe bağlı indeks. PR #20 ve main CI başarılı. [RH-011 kanıtı](docs/evidence/RH-011.md) | 05 |
| RH-012 | FastAPI ve kimlik | RH-009, RH-010 | P1/M | api/rh-012-authentication | VERIFIED · Windows ve bulutta gerçek giriş, ayrı LOGIN’ler, işlem yerel aktör, fiziksel havuz ve CORS test izolasyonu. [RH-012 kanıtı](docs/evidence/RH-012.md) | 09/10 |
| RH-013 | Temel API rotaları | RH-006, RH-007, RH-010, RH-012 | P1/L | api/rh-013-core-endpoints | VERIFIED · 29 korumalı ürün işlemi, beş yerel CALL, Windows’ta 20 odaklı test, bulutta 262 benzersiz test ve başarılı PR/main CI. [RH-013 kanıtı](docs/evidence/RH-013.md) | 06–10 |
| RH-014 | React temeli ve tasarım sistemi | RH-002, RH-013 | P1/M | web/rh-014-design-system | VERIFIED · Gerçek Türkçe oturum, Windows’ta dört Playwright testi, bayt korumalı kanıt ve 11 çapraz platform sözleşme testi. CI başarılı. [RH-014 kanıtı](docs/evidence/RH-014.md) | 10 |
| RH-015 | Dashboard ve navigasyon | RH-013, RH-014 | P1/M | web/rh-015-dashboard | VERIFIED · Windows ve bulutta gerçek PostgreSQL değişimiyle ilerleme %25,00 → %50,00, kapanış CI başarılı. [RH-015 kanıtı](docs/evidence/RH-015.md) | 07/10 |
| RH-016 | Fırsat ve başvuru | RH-013, RH-014 | P1/M | web/rh-016-opportunities-applications | VERIFIED · Windows ve bulutta gerçek 201, bir başvuru ve audit, mükerrer ve kapalı fırsat reddi. Kapanış CI başarılı. [RH-016 kanıtı](docs/evidence/RH-016.md) | 03/06/10 |
| RH-017 | Proje ve temel Kanban | RH-013, RH-014 | P1/L | web/rh-017-workspace | VERIFIED · Windows ve bulutta üç yerel yazım türü, kanonik ilerleme, iki oturumlu çakışma ve uygulama CI. [Kabul kanıtı](docs/evidence/RH-017.md) · [Windows](docs/evidence/RH-017/windows/README.md) | 03/06/10 |
| RH-018 | Bütçe ekranı | RH-013, RH-014 | P1/M | web/rh-018-budget | VERIFIED · Windows ve bulutta yerel gider onayı, kanonik bakiye, bütçe kilidi ve uygulama CI. Kapanış CI yayın kapısıdır. [Kabul kanıtı](docs/evidence/RH-018.md) · [Windows](docs/evidence/RH-018/windows/README.md) | 06/07/10 |
| RH-019 | Açıklanabilir ekip önerisi | RH-024 | P2/L | feat/rh-019-team-builder | VERIFIED · Windows ve bulutta açık rıza, 78,25 puan, kapsam ve ayrı üyelik audit’i doğrulandı. Kapanış CI yayın kapısıdır. [Sözleşme](docs/TEAM_RECOMMENDATION.md) · [Kanıt](docs/evidence/RH-019.md) · [Windows](docs/evidence/RH-019/windows/README.md) | 08/10 |
| RH-020 | Kaynak ve danışman | RH-024 | P2/M | feat/rh-020-library-mentor | VERIFIED · Bulut ve bağımsız Windows kabulü tamamlandı; kapanış CI yayın kapısıdır. [Sözleşme](docs/LIBRARY_MENTOR.md) · [Aşama kanıtları](docs/evidence/RH-020/progress.md) · [Windows](docs/evidence/RH-020/windows/README.md) | 03/07/10 |
| RH-021 | Gelişmiş analitik | RH-024 | P2/M | feat/rh-021-analytics | VERIFIED · Bulut ve bağımsız Windows kabulü tamamlandı; kapanış CI yayın kapısıdır. [Kanıt](docs/evidence/RH-021.md) · [Windows](docs/evidence/RH-021/windows/README.md) | 07/10 |
| RH-022 | Güvenli Gözlemevi | RH-011, RH-013, RH-014 | P1/M | feat/rh-022-observatory | VERIFIED · Bulut ve bağımsız Windows kabulü doğrulandı. Akademik kapanış CI kapısı açık. [Kanıt](docs/evidence/RH-022.md) | 01/04/05/09/10 |
| RH-023 | Yönetim | RH-013, RH-014 | P1/M | web/rh-023-administration | VERIFIED · Bulut, PR #45/Main CI ve bağımsız Windows kabulü doğrulandı. Akademik kapanış PR/Main CI kapısı açık. [Kanıt](docs/evidence/RH-023.md) · [Windows](docs/evidence/RH-023/windows/README.md) | 09/10 |
| RH-024 | Çekirdek uçtan uca | RH-015, RH-016, RH-017, RH-018, RH-022, RH-023 | P1/L | qa/rh-024-e2e | VERIFIED · Sınanan kapsam: PR #47/Main CI, 119 Windows test tekrarı ve 21/21 RH-024 gözlemi doğrulandı. Akademik kapanış PR/Main CI yayın kapısıdır; kalan UI, audit, demo seed ve gizlilik kapsamı RH-025/RH-026’ya açık. [Sözleşme](docs/CORE_E2E_ACCEPTANCE.md) · [Kanıt](docs/evidence/RH-024.md) · [Windows](docs/evidence/RH-024/windows/README.md) | 06/09/10 |
| RH-025 | Güvenlik, regresyon ve kabul testleri | RH-024 | P1/L | qa/rh-025-acceptance-tests | VERIFIED · Sınanan kapsam: 660 CI test geçişi, 135 Windows tekrarı, 12 doğrulayıcı, 10 SQL ve 80 HTTP performans isteği. Akademik kapanış PR/Main CI yayın kapısıdır; bağımlılık, gizlilik ve kalan UI kapsamı RH-026 açık. [Güvenlik](docs/SECURITY_ACCEPTANCE.md) · [Kanıt](docs/evidence/RH-025.md) · [Windows](docs/evidence/RH-025/windows/README.md) | 01–10 |
| RH-026 | Akademik denetim | RH-025 | P1/M | docs/rh-026-academic-audit | VERIFIED · Akademik minimum ve sınanan kapsam: 660 kanonik test kimliği, 52/52 kriter referansı, 10 kriter için kanıta dayalı karar, PR #52 ve Main CI #121 SUCCESS. Kapanış PR/Main CI yayın kapısıdır; açık riskler RH-027’ye devredilir. [Akademik denetim](docs/ACADEMIC_AUDIT.md) · [Kanıt](docs/evidence/RH-026.md) | 01–10 |
| RH-027 | Sunum ve nihai teslim | RH-026 | P1/M | docs/rh-027-delivery | Demo provası ve tekrar üretilebilir teslim kılavuzu | 01–10 |

## Takvim ve kritik yol

- **29 Kasım–6 Aralık.** RH-001–005, ardından RH-006–008'in çekirdeği. RH-014 kabuk paralel başlayabilir.
- **7–13 Aralık.** RH-006–010 ve RH-012–013. RH-011 ölçümü sentetik veri ve yetki sözleşmesiyle başlar.
- **14–20 Aralık.** RH-011 ve RH-015–018, RH-022–024. Sürükle bırak ve geniş raporları MVP dışına al.
- **21–24 Aralık.** RH-025–026, yalnız doğrulama ve MVP hataları. 24 Aralık iç teslim.
- **25–26 Aralık.** RH-027 son doğrulama ve sunum. 27 Aralık yalnız akademik teslim tamponu.

Kritik yol RH-001 → 002 → 003 → 004 → 006/007/008 → 009 → 010 → 013 → temel ekranlar → 024 → 025 → 026 → 027. RH-005 → 011 → 022 ve RH-014 → ekranlar birleşme kapılarıdır. RH-019–021 akademik teslimi bloke etmez.
