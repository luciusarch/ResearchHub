# Backend

FastAPI uygulaması liveness, PostgreSQL readiness ve uygulama bilgisi uçlarını sağlar. Bağımlılıklar `requirements.in` dosyasında sabitlenir. Hash'li kilit dosyasını depo kökünden aşağıdaki komutla güncelleyin, ardından Compose imajını tekrar derleyip testleri çalıştırın.

```sh
uv pip compile backend/requirements.in --python-version 3.12 --universal --generate-hashes -o backend/requirements.txt
```

[Kapsayıcı, yapılandırma ve test komutları](../docs/DEVELOPMENT_SETUP.md)
