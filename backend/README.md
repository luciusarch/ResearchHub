# Backend

FastAPI uygulaması liveness, PostgreSQL readiness, uygulama bilgisi ve kısıtlı çalışma modunda giriş ile öz kimlik uçlarını sağlar. Bağımlılıklar `requirements.in` dosyasında sabitlenir. Hash'li kilit dosyasını depo kökünden aşağıdaki komutla güncelleyin, ardından Compose imajını tekrar derleyip testleri çalıştırın.

```sh
uv pip compile backend/requirements.in --python-version 3.12 --universal --generate-hashes -o backend/requirements.txt
```

[Kapsayıcı, yapılandırma ve test komutları](../docs/DEVELOPMENT_SETUP.md)

RH-012 için `compose.runtime.yaml` ayrı `rh_app` ve `rh_credential_reader` bağlantıları ile dışarıdan sağlanan imzalama anahtarını kullanır. `APP_ENV=testing python -m pytest -q -s tests/authentication` yalnız geçici DB’ler ve yapılandırılmamış rollerle çalışır. [Kimlik sözleşmesi](../docs/AUTHENTICATION.md) · [Windows komutları](../docs/evidence/RH-012-windows.md)

RH-013 ürün rotaları kimlik doğrulama etkin modunda kaydolur. Odaklı testler `APP_ENV=testing python -m pytest -q -s tests/core_api` ile geçici PostgreSQL’de yürür. [Ürün sözleşmesi](../docs/CORE_API.md) · [Windows ve Compose](../docs/evidence/RH-013-windows.md)
