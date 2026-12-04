# RH-020 · Bağımsız Windows kabulü

4 Aralık 2026 · PowerShell 5.1 · PostgreSQL 18.6 · Chromium 159.0.8154.6. Uygulama kabul commit’i `4c677ff5acc31cd5f5efcbade6dd2a999360d44c`. Bulut teslim commit’i `499b3d25aa3aee23e6f079d4fa005ef64074c97c`. PR #38 birleşim tabanı `1ac41346c3a2d0d4739bd6e449b285e583f48403`.

- 27/27 Chromium (20 önceki, 7 RH-020), 26/26 Node; TypeScript ve Vite derlemesi başarılı.
- 30 taşma kontrolü, 10 axe taraması (0 ihlal, 0 eksik), 2 klavye kontrolü. Odaklı axe taraması tam WCAG sertifikası değildir.
- 288 gözlem: 282 birebir, 5 Chromium sürümü ve 1 PostgreSQL PID farkı. RH-020 60/60 birebir. Altı metadata dosyası bulutla bayt düzeyinde aynı.
- Kütüphane 201/409/400, sürüm 1→2→3, kapsam kaybı ve tek istek/tek audit; mentor 0→1→2→2→1→0 kanonik iş yükü, terminal ve kapsam retleri, tamamlanmış geri bildirim.
- 563 benzersiz test envanteri korunur. Windows tekrarları yeni benzersiz test olarak sayılmaz. RH-024 bütünleşik kabulü ve RH-025 güvenlik kabulü açık.

## Özgün arşiv ve yayın kapsamı

`ResearchHub-RH-020-Windows-Evidence-20261204T151013Z-c8a1e144.zip` · 4334722 bayt · 83 dosya · açılmış 4775881 bayt · 62 PNG. SHA-256: `a2d4e9a5d611a2a5ce98d4438bb6b5d7e5c4dd2eb5675b111a73a66e8b6b3b10`. CRC ve özgün [envanter](archive-inventory.json) içindeki 82 hash doğrulandı. Windows ZIP yol ayraçları depoya aktarırken `/` biçimine çevrildi; dosya içerikleri değişmedi.

Özgün ZIP yerelde korunur. `browser-command.txt` içindeki iki kişisel yerel dizin yolu nedeniyle bu tek dosya yayımlanmadı. Ayrı [redakte edilmiş komut günlüğü](browser-command-redacted.txt) yalnız iki yolun yerini `[LOCAL_EVIDENCE_DIR]` ile değiştirir. Özgün envanter ve kalan 81 içerik dosyası (toplam 82 özgün dosya) bayt düzeyinde korunur. Özgün envanter, arşivin envanteridir; yayın klasörü için değil. [Yayın envanteri](publication-inventory.json) yayımlanan 83 kanıt dosyasının hashlerini ve özgün/derivatif durumunu içerir; README, öznitelik ve yayın envanterinin kendisi hariçtir.

[Chromium](browser-results.txt) · [Node](node-results.txt) · [Canlı OpenAPI](openapi-live.json) · [Katalog](catalog.txt) · [Kısıtlı runtime](runtime.txt) · [Doğrulayıcı](library-mentor-validation.txt) · [Kütüphane](screenshots/rh020-library-desktop.png) · [Mentor](screenshots/rh020-mentor-mobile.png)

Kapanış CI ve merge yayın kapılarıdır. AC-01–08 VERIFIED, AC-09 TESTED, AC-10 PLANNED.
