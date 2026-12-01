# RH-005 sentetik veri

RH-005, gerçek PostgreSQL şemasına kurgusal araştırma verisi yükleyen geliştirici komutudur. Bu veri, RH-006 işlem senaryoları, RH-007 raporları, RH-008 iş fonksiyonları ve daha sonraki gösterimler için ortak girdi sağlar. [Veri sözlüğü](DATA_DICTIONARY.md) · [Bütünlük kuralları](DATA_INTEGRITY.md)

| Profil | Kullanım | Parametre |
|---|---|---|
| `smoke` | Hızlı kurulum ve veri bütünlüğü kontrolleri | `--profile smoke` |
| `demo` | Akademik sunum ve arayüz geliştirmesi | `--profile demo` |
| `scale` | Rol ve beceri kataloglarını koruyarak smoke hacmini ölçekleme | `--profile scale --scale 2` gibi pozitif bir tam sayı |

PostgreSQL 18.6 üzerinde `smoke` için 402, `demo` için 5.279 ve `scale --scale 2` için 771 satır doğrulandı. Yükleme hacmi belleğe ve PostgreSQL işlem kaynaklarına bağlıdır. Tablo başına beklenen ve PostgreSQL üzerinde ölçülen satır sayıları, rol ve durum dağılımları, para birimleri ve adlandırılmış senaryolar JSON manifestinde yer alır. `audit_logs` ve `recommendation_profiles` tabloları boş bırakılır. [Ölçülen demo manifesti](evidence/RH-005/demo-manifest.json)

## Tekrar üretilebilirlik

Varsayılan rastgelelik tohumu `42`, varsayılan UTC referansı `2026-01-01T00:00:00Z` değeridir. Aynı profil, ölçek, tohum, referans ve üreteç sürümü eşdeğer mantıksal kayıtlar ve ilişkiler üretir. Tablolar adla, satırlar mantıksal birincil anahtarla ve sütunlar şema sırasıyla serileştirilir. PostgreSQL kimlikleri sıralı mantıksal kimliklerine, yabancı anahtarlar da aynı eşlemedeki karşılıklarına çevrilir. UTC tarihleri ISO biçiminde, Decimal değerleri kesir sonundaki gereksiz sıfırlar temizlenerek yazılır. Durumlar ve NULL değerler tüm alanlarla birlikte UTF-8 JSON’a girer. Parmak izi bu JSON’un SHA-256 özetidir. Hedef DB adı, işlem sonucu ve sunucu sürümü manifestin çalışma bilgileri olarak ayrı değerlendirilir. Ölçülen varsayılan demo parmak izi `5f76aaaa20ee506c819b96a7da24b5d4feb9652b6e8feae231806962597bd807` değeridir. [Demo manifesti](evidence/RH-005/demo-manifest.json)

Başvuru tarihi referans UTC anına sabitlenir. İlk yazım aralığı referans anında başlar ve 1.825 gün sonra biter. Başlangıç dahil, bitiş hariçtir. Varsayılan aralık `[2026-01-01T00:00:00Z, 2030-12-31T00:00:00Z)` olur. PostgreSQL’in gerçek saati ilk yükleme sırasında bu aralıkta olmalıdır. Fırsat önce açık oluşturulur, bağlı proje ve lider yazılır, başvuru geçerli durumda eklenir ve izinli geçişler uygulanır. Geçmiş senaryosu için fırsat daha sonra kapatılır. Bir referans tarihinin yükleme zamanına uymaması açık hata verir. Referans tarihini değiştirmek yeni bir veri kümesi oluşturur.

Üyelikler, görevler ve danışmanlık atamaları bağımlılık sırasıyla yazılır. Görev, görüşme, gider ve başvuru geçmişi izinli durum geçişleriyle oluşur. Bütçe hesabı kesin ondalık aritmetik kullanır. Her bütçenin tutarı kendi para biriminde yorumlanır. [RH-004 yazım sırası](DATA_INTEGRITY.md#rh-005-ve-rh-006-kullanım-sırası)

## Güvenli yükleme ve doğrulama

`--target` değeri `researchhub_seed_` önekli ayrı bir geliştirme veritabanı olmalı ve `POSTGRES_DB` ile eşleşmelidir. Önekten sonra küçük ASCII harf, rakam ve alt çizgi kabul edilir. Toplam ad uzunluğu en fazla 63 karakterdir. Komut `db`, `localhost`, `127.0.0.1` veya `::1` adresine, geliştirme ya da test ortamında bağlanır. Doğrudan bağlantı kullanılır. URL sorgu parametreleri ile `PGHOSTADDR` ve `PGSERVICE` bağlantı yönlendirmeleri reddedilir. Sunucu sürümü (PostgreSQL 18.6), gerçek veritabanı adı ve güncel Alembic `0012_business_procedures` revizyonu denetlenir.

İlk yükleme boş bir alan şemasında READ COMMITTED işleminde yapılır. Yirmi alan tablosu ve Alembic revizyon tablosu sıralı `SHARE ROW EXCLUSIVE` ile kilitlenir. Bu kilitler eşzamanlı veri yükleyicilerini ve alan yazımlarını sıraya alır. PostgreSQL kısıtları yükleme boyunca geçerlidir. Bağımsız SQL denetimleri ve DB kayıtlarından hesaplanan parmak izi, oluşturulan verinin doğrulanmasında kullanılır. Yükleme hatası alan satırlarının tamamını geri alır. Başarısız işlemlerde kimlik dizilerinde boşluk kalabilir.

Aynı tamamlanmış veri kümesi tekrar yüklenirse komut mevcut içeriği doğrular ve yeni kayıt yazmaz. Mevcut içeriği doğrulamak ve aynı yüklemeyi tekrarlamak canlı başvuru aralığı dışında da mümkündür. Kısmi, değiştirilmiş veya farklı veri içeren hedef reddedilir. Farklı bir referans, profil ya da tohum denemek için yeni bir hedef adıyla ayrı ve boş bir veritabanı oluşturun. Hedefin yalnız bu deneme için ayrıldığını ve başka çalışma verisi içermediğini doğrulayın.

Aşağıdaki örneği hazır Compose ortamında, depo kökünden ve yeni bir hedef adıyla çalıştırın.

```bash
(
  set -e
  target=researchhub_seed_demo
  docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" --maintenance-db=postgres --template=template0 "$1"' seed "$target"
  docker compose exec -T -e POSTGRES_DB="$target" backend alembic -c ../database/alembic.ini upgrade head
  docker compose exec -T -e APP_ENV=development -e POSTGRES_DB="$target" backend \
    python -m app.seed --target "$target" --profile demo --seed 42 --reference-time 2026-01-01T00:00:00Z
  docker compose exec -T -e APP_ENV=development -e POSTGRES_DB="$target" backend \
    python -m app.seed --target "$target" --profile demo --seed 42 --reference-time 2026-01-01T00:00:00Z --validate-only
)
```

`--dry-run` bağlantı bilgisi veya hedef gerektirmeden beklenen manifesti üretir. Örneğin `docker compose exec -T backend python -m app.seed --profile smoke --dry-run` çalıştırabilirsiniz. `--validate-only` aynı hedefe bağlanır ve kurulu veri kümesini beklenen içerikle karşılaştırır. Karşılaştırmada yüklemedeki profil, tohum, referans ve ölçek parametrelerini kullanın. Başarılı komutlar JSON çıktısı verir. İsteğe bağlı `--manifest` yolu JSON’u bir dosyaya da yazar.

## Mahremiyet ve adlandırılmış senaryolar

Kişiler, fırsatlar, başvurular, akademik sonuçlar ve araştırma içerikleri kurgusaldır. E-posta ve URL değerleri ayrılmış `researchhub.example` alan adını kullanır. Telefon alanları NULL’dır. `password_hash` alanındaki `!RH005-SYNTHETIC-NON-AUTHENTICATING!` değeri doğrulanabilir parola özeti biçiminde değildir. Kimlik doğrulama RH-012 kapsamında geçerli parola özetlerini ayrıca doğrulamalıdır. Oluşturulan DOI etiketleri kurgusal referanslardır.

Manifestteki `fixtures` bölümü, üretecin mantıksal kimliklerini ve senaryoya özgü beklenen sonuçları verir. Arama için adlandırılmış kaydın manifestteki alanlarını kullanın. `lookups` bölümündeki doğal anahtarları kullanarak gerçek DB identity değerlerini çözümleyin. Örneğin proje başlığını veya sentetik e-posta adresini sorgulayın.

| İleri çalışma | Örnek senaryolar |
|---|---|
| RH-006 işlemleri | `project_creator`, `spare_team`, `full_team`, `application_ready`, `expense_approval`, `budget_overflow` |
| RH-007 raporları | `empty_progress`, `fan_out`, `zero_allocation`, `expense_free_budget`, `fully_consumed_budget`, `advisor_without_sessions` |
| RH-008 fonksiyonları | `student_without_skills`, `empty_progress`, `fan_out`, `masking_profile` |
| RH-009 kapsam denetimi | `cross_project_access`, `masking_profile` |

Örneğin `fan_out` projesinde görev ilerlemesi uygun dört görevin biri tamamlandığı için %25, aktif üyelik sayısı 3, toplam üyelik sayısı 4’tür. Üç kilometre taşı ve üç kaynak bulunur. TRY bütçesi 100,00 olup 57,75 onaylı gider ve 42,25 kalan tutar beklenir. İki yayımlanmış değerlendirme için ortalama 85,00’dır. Üçüncü değerlendirme yayımlanmamıştır. Birden fazla çocuk kümesinin aynı anda birleştirilmesi durumunda bu değerler çoğalan satırları tespit etmek için kullanılabilir. [Ölçülen demo manifesti](evidence/RH-005/demo-manifest.json)

## Windows doğrulaması

Windows PowerShell’de ve depo kökünde çalıştırın. Docker Compose ortamında özel ayarlarınız varsa bağlantı noktalarını ve PostgreSQL kullanıcı adını `.env` ile eşleştirin. Mevcut Docker birimi içinde yalnız bu çalıştırmaya özgü yeni bir veritabanı açılır.

```powershell
git fetch origin db/rh-005-seed
git switch --track origin/db/rh-005-seed
git rev-parse HEAD
```

Dal zaten varsa ikinci komut yerine `git switch db/rh-005-seed` ve `git merge --ff-only origin/db/rh-005-seed` kullanın.

```powershell
$ErrorActionPreference = 'Stop'
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$Stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$Evidence = Join-Path $env:TEMP "researchhub-rh005-$Stamp"
New-Item -ItemType Directory -Path $Evidence | Out-Null
git rev-parse HEAD | Set-Content -Encoding utf8 (Join-Path $Evidence 'commit.txt')

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration failed.' }
docker compose build backend
if ($LASTEXITCODE -ne 0) { throw 'Backend build failed.' }
docker compose up -d --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Compose startup failed.' }

$DbUser = 'researchhub'
$Target = "researchhub_seed_demo_$Stamp"
docker compose exec -T db createdb -U $DbUser --maintenance-db=postgres --template=template0 $Target
if ($LASTEXITCODE -ne 0) { throw 'Disposable seed database creation failed.' }

docker compose exec -T -e "POSTGRES_DB=$Target" backend alembic -c ../database/alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Migration failed.' }
docker compose exec -T -e "POSTGRES_DB=$Target" backend alembic -c ../database/alembic.ini current --check-heads |
    Tee-Object -FilePath (Join-Path $Evidence 'revision.txt')
if ($LASTEXITCODE -ne 0) { throw 'Alembic head check failed.' }

$SeedOptions = @('--target', $Target, '--profile', 'demo', '--seed', '42',
    '--reference-time', '2026-01-01T00:00:00Z')
$ContainerManifest = "/tmp/$Target-manifest.json"
$ContainerValidation = "/tmp/$Target-validation.json"
docker compose exec -T -e APP_ENV=development -e "POSTGRES_DB=$Target" backend python -m app.seed @SeedOptions --manifest $ContainerManifest |
    Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Demo seed failed.' }
docker compose cp "backend:${ContainerManifest}" (Join-Path $Evidence 'demo-manifest.json')
if ($LASTEXITCODE -ne 0) { throw 'Could not copy the demo manifest.' }

docker compose exec -T -e APP_ENV=development -e "POSTGRES_DB=$Target" backend python -m app.seed @SeedOptions --validate-only --manifest $ContainerValidation |
    Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Seed validation failed.' }
docker compose cp "backend:${ContainerValidation}" (Join-Path $Evidence 'validation.json')
if ($LASTEXITCODE -ne 0) { throw 'Could not copy the validation manifest.' }

$Manifest = Get-Content -Raw -Encoding utf8 (Join-Path $Evidence 'demo-manifest.json') | ConvertFrom-Json
$Manifest.fingerprint
$Manifest.observed_counts | Format-List
$Manifest.distributions | ConvertTo-Json -Depth 6
docker compose exec -T -e APP_ENV=testing backend python -m pytest -q tests/seed |
    Tee-Object -FilePath (Join-Path $Evidence 'seed-tests.txt')
if ($LASTEXITCODE -ne 0) { throw 'Seed tests failed.' }

docker compose ps | Tee-Object -FilePath (Join-Path $Evidence 'health.txt')
if ($LASTEXITCODE -ne 0) { throw 'Compose service inspection failed.' }
$Live = (Invoke-RestMethod http://localhost:8000/health/live).status
$Ready = (Invoke-RestMethod http://localhost:8000/health/ready).status
$Proxy = (Invoke-RestMethod http://localhost:5173/health/ready).status
"Backend live: $Live", "Backend ready: $Ready", "Frontend proxy: $Proxy" |
    Tee-Object -FilePath (Join-Path $Evidence 'health.txt') -Append
if ($Live -ne 'alive' -or $Ready -ne 'ready' -or $Proxy -ne 'ready') {
    throw 'Service health did not meet expectations.'
}
Compress-Archive -Path (Join-Path $Evidence '*') -DestinationPath "$Evidence.zip"
"$Evidence.zip"
```

Windows doğrulama çıktıları kanıt arşivinde yer alır. [Windows kanıtı](evidence/RH-005/windows/README.md) Paylaşmadan önce ZIP içeriğini gözden geçirin. Pakette commit, migration revizyonu, manifest, doğrulama, test ve servis sağlık çıktıları bulunmalıdır. Sağlık uçları çalışan uygulama servisinin durumunu gösterir. Demo hedefinin içeriği ayrı manifest ve doğrulama çıktısıyla ölçülür.
