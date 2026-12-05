# RH-026 · Bağımlılık Güvenliği Denetimi

## 1. Frontend Bağımlılık Denetimi (`frontend/package-lock.json`)

- **Üretim çalışma zamanı (`npm audit --omit=dev --json`):** `0` güvenlik açığı (`info: 0, low: 0, moderate: 0, high: 0, critical: 0, total: 0`).
- **Tüm bağımlılıklar (`npm audit --json`):** `3` geliştirme (`devDependencies`) bulgusu (`1` orta, `2` kritik; kurulu `vitest@3.2.7`; düzeltme `isSemVerMajor: true` kırıcı `vitest@5.1.2` sürümünü gerektirir):

| Paket | Etkilenen Aralık | Önem | Doğrulanmış GHSA | Kapsam | Düzeltilmiş Sürüm / Karar |
| --- | --- | --- | --- | --- | --- |
| `tinypool` | `<=2.1.1` | Kritik | `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr` | Yalnız `devDependencies` (`vitest` worker) | `vitest@5.1.2` (major, kırıcı). Son kullanıcı tarayıcı paketine girmez; risksiz ilan edilmez. `npm audit fix --force` çalıştırılmadı; risk açık bırakıldı. |
| `vitest` | `0.0.95 - 4.1.10` | Kritik | `GHSA-82fw-gwwq-j7x9` | Yalnız `devDependencies` | `vitest@5.1.2` (major, kırıcı). Yalnız güvenilir CI/geliştirici test yürütücüsünde çalışır; açık risk. |
| `@vitest/mocker` | `<=4.1.11` | Orta | `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8` | Yalnız `devDependencies` | `vitest@5.1.2` (major, kırıcı). Üretim derlemesine dahil değildir; açık risk. |

## 2. Backend Python Bağımlılık Denetimi (`backend/requirements.txt`)

- `backend/requirements.txt` toplam **`38` sabit sürümlü, SHA-256 karma doğrulamalı** (`--require-hashes --only-binary=:all:`) PyPI paketi içerir.
- **Yöntem ve sınırlılık:** Geçici `python:3.12.14-slim-bookworm` konteynerinde `pip install pip-audit` bağımlılık çözümleyici çakışması nedeniyle başarısız olduğundan, `backend/requirements.txt` dosyasına dokunulmadan aynı OSV veri kaynağına (`https://api.osv.dev/v1/querybatch`, `ecosystem: PyPI`) doğrudan toplu sorgu gönderildi.
- **Sonuç:** `38 / 38` sabit pakette **`0` bilinen CVE/GHSA güvenlik açığı** (`total_pinned_packages: 38`, `vulnerable_findings: 0`).
- **Not:** OSV.dev sorgusu canlı anlık taramadır; gelecekte yeni CVE yayımlanması durumunda tekrarlanmalıdır.
