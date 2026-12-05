# RH-026 · Bağımlılık Güvenliği Denetimi

Makinece okunur kanıt dosyası: [dependency-audit.json](dependency-audit.json).

## 1. Frontend Bağımlılık Denetimi (`frontend/package-lock.json`)

- **Üretim çalışma zamanı (`npm audit --omit=dev --json`):** `0` güvenlik açığı (`total: 0`).
- **Tüm bağımlılıklar (`npm audit --json`):** `3` geliştirme (`devDependencies`) paketi (`1` orta, `2` kritik). Gerçek kurulu sürümler (`package-lock.json`): `vitest@3.2.7`, `tinypool@1.1.1`, `@vitest/mocker@3.2.7`. Düzeltme `isSemVerMajor: true` kırıcı `vitest@5.1.2` sürümünü gerektirir; `npm audit fix --force` çalıştırılmamıştır.
- **Resmi GitHub Advisory API Doğrulaması (`gh api /advisories/<GHSA>`):**

| GHSA | Resmi CVE | Resmi Önem | Paket / Kurulu Sürüm | Kapsam ve Karar |
| --- | --- | --- | --- | --- |
| `GHSA-5gmw-xhrv-c9v3` | `CVE-2026-104848` | `critical` | `tinypool@1.1.1` (`<=2.1.1`) | Yalnız `devDependencies`; üretim tarayıcı paketine girmez, risksiz ilan edilmez. Açık risk (`R-01`). |
| `GHSA-85c8-ppgw-ccpr` | `CVE-2026-104849` | `critical` | `tinypool@1.1.1` (`<=2.1.1`) | Yalnız `devDependencies`; kırıcı `vitest@5.1.2` gerektirir. Açık risk (`R-01`). |
| `GHSA-82fw-gwwq-j7x9` | `CVE-2026-84373` | `medium` (`npm`: `moderate`) | `vitest@3.2.7`, `@vitest/mocker@3.2.7` | Yalnız `devDependencies`. Açık risk (`R-01`). |
| `GHSA-qxg6-89mg-rqv8` | `CVE-2026-112949` | `medium` (`npm`: `moderate`) | `@vitest/mocker@3.2.7` | Yalnız `devDependencies`. Açık risk (`R-01`). |

## 2. Backend Python Bağımlılık Denetimi (`backend/requirements.txt`)

- **Dosya:** `backend/requirements.txt` (`38` sabit sürümlü, `--require-hashes --only-binary=:all:` PyPI paketi; tam SHA-256 ve paket listesi [dependency-audit.json](dependency-audit.json) içindedir).
- **Sorgu ve sonuç:** `https://api.osv.dev/v1/querybatch` (`HTTP 200`, `request_failed: false`, `total_packages: 38`, `total_findings: 0`).
- **Not:** OSV.dev sorgusu canlı anlık taramadır; başarısız/zaman aşımı durumunda sıfır açık olarak yorumlanmaz (`request_failed` alanı açıkça kaydedilir).
