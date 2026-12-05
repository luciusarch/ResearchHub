# RH-025 bağımsız Windows kabulü — 2026-12-05

Özgün kullanıcı arşivi: `ResearchHub-RH-025-Windows-Evidence-20261205T193253Z-df5ebbd9-e8fa73727fca.zip`, 6.180.102 bayt, SHA-256 `86ae35fd018071e3aae04902808490bf0f573aaf48d880c08fee281af520d532`. İki yüklenen kopya aynı hash'e sahip. Python ile yan dosya, CRC, 140/140 manifest (141 toplam dosya), 96/96 PNG biçim bütünlüğü doğrulandı. Ham ZIP, günlükler ve PNG'ler depoya yüklenmez.

Uygulama kabul commit'i `e8fa73727fca40d55e2b68d03b230b8a500c17a2`; PR [#49](https://github.com/luciusarch/ResearchHub/pull/49) ve takip [#50](https://github.com/luciusarch/ResearchHub/pull/50), [CI #114](https://github.com/luciusarch/ResearchHub/actions/runs/47557404541) ve [Main CI #115](https://github.com/luciusarch/ResearchHub/actions/runs/47558662275) SUCCESS. Main `595640f7ee84fb38218473c92c651b088b4ffbc0`.

PowerShell 5.1, Node 22.23.5, npm 10.9.9, Docker Linux/Compose 5.1.3. PostgreSQL 18.6, Alembic 0032_secure_administration. 50 Chromium (17 grup), 42 Node, 18 Gözlemevi, 16 Yönetim, 9 güvenlik backend = 135 tekrar; 12 doğrulayıcı başarılı. Main CI loglarında 395 backend (tam demo testi dahil), 173 Vitest, 42 Node, 50 Chromium = 660 geçiş. Tarihsel 644 benzersiz envanter + 16 yeni kimlik raporlanmıştır; tüm backend/Vitest kimliklerinin yeni collect-only karşılaştırması yapılmamıştır.

RH-024 Windows ile karşılaştırılan 412 eski tarayıcı marker'ından 411 aynı, bir beklenen PID farkı (RH018_CONCURRENCY, iş sonucu aynı); 3 yeni marker ile toplam 415, açıklanamayan eski marker farkı 0. Üç yeni marker Main CI #115 ile birebir:
```
RH025_CACHE_ISOLATION created=201 detail_loaded=true xss_executed=0 leaked_project_ui=0 direct_read=404 user_b_own_loaded=true
RH025_SECURITY_E2E rec_count=2 rec_sql_match=true withdraw_excluded=true doi_race=201,409 doi_rows=1 doi_audit=1 lost_ui_reconciled=true lost_rows=1 lost_audit=1 anon=401 bad_limit=422
RH025_FINANCE_UI approve_http=200 sql_delta=15.00 budget_ui_match=true dashboard_match=true analytics_ui_match=true audit_delta=1
```
Gerçek Bütçe UI onayı 250→235 USD, audit 1. Dashboard API ve Analytics API/UI karşılaştırması mevcut; Dashboard UI finans tutarı doğrudan assertion değil. SQL–HTTP performans karşılaştırması proje ve kaynak sayıları (3=3, 3=3) ile sınırlı.

## Performans
Tam demo seed 42: 20 tablo beklenen/gözlenen envanteri eşit, kayıt doğrulama ihlalleri sıfır. Kullanıcı 310, proje 100, görev 1000, fırsat 40, gider 500, kaynak 300, mentor görüşmesi 180. Public index 1155072 bayt. 10 SQL (8 rh_app, 2 owner), 2 ısınma + 7 ölçüm; 5 HTTP endpoint × concurrency 1/4 × 8 = 80/80, hata 0. Ham sürelerden medyan ve nearest-rank P95 bağımsız hesaplandı, eşikler geçti. HTTP concurrency hash eşitliği beş endpointte mevcut. Aktör 2; koordinatör 286 ve danışman 251. Süreler ms, sentetik ortam ve küçük örneklem, üretim garantisi değil.

| SQL | Satır | Medyan | P95 |
| --- | ---: | ---: | ---: |
| P01 | 3 | 8.500 | 9.209 |
| P02 | 3 | 66.199 | 94.110 |
| P03 | 1 | 24.310 | 50.417 |
| P04 | 0 | 0.579 | 0.614 |
| P05 | 12 | 23.002 | 25.375 |
| P06 | 0 | 4.319 | 4.783 |
| P04b | 3 | 0.641 | 0.761 |
| P06b | 1 | 6.143 | 6.483 |
| P07 owner | 21 | 0.074 | 0.116 |
| P08 owner | 50 | 0.017 | 0.024 |

| HTTP | c1 medyan/P95 | c4 medyan/P95 |
| --- | --- | --- |
| Dashboard | 147.256/212.081 | 171.832/203.746 |
| Fırsatlar | 4.457/6.699 | 18.806/20.989 |
| Projeler | 10.974/13.387 | 19.643/26.007 |
| Analytics | 117.179/128.399 | 152.812/183.124 |
| Kaynaklar | 5.194/7.330 | 19.167/21.680 |

## Sınırlar
Üç yeni PNG görsel olarak incelendi; görünür sır veya gerçek kişisel veri saptanmadı. Finans PNG gerçek 250/15/235 USD gösteriyor; Kütüphane PNG sentetik kaynağı gösteriyor; özel proje PNG yükleme ekranıdır, detay yalıtımının tek başına görsel kanıtı değildir. 93 diğer PNG yeniden tekil incelenmedi; tarihsel 87 PNG açığı sürer. RH-024 iki Dashboard contrast marker'ı dahil toplam 8 tarihsel color-contrast inceleme marker'ı sürer. Eski token davranışı, Python CVE taraması, 3 npm dev bulgusu (2 kritik, 1 orta), 58 operasyonun tekil negatif kapsamı, görev/başvuru/manuel üyelik/kaynak düzenleme/mentor ve Dashboard UI bütünleşik açıkları RH-026'da izlenir. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED; nihai akademik değerlendirme RH-026. RH-025 kapanış PR ve son Main CI ile yalnız sınanan kapsamda kesinleşir.
