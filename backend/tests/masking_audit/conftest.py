"""RH-010 tests reuse the disposable PostgreSQL 18.6 and seed harness."""
from datetime import timedelta

import pytest

from app.core.config import Settings
from app.seed.dataset import generate
from app.seed.loader import run_seed
from authorization.conftest import BASELINE, migrate

RH009_HEAD = "0018_authorized_reports"


@pytest.fixture
def privacy_database(disposable_postgres):
    with disposable_postgres("researchhub_seed_rh010_") as engine:
        with engine.connect() as db:
            migrate(db, BASELINE)
            reference = db.exec_driver_sql("SELECT clock_timestamp()").scalar_one() - timedelta(hours=1)
        settings = Settings(postgres_db=engine.url.database)
        manifest = run_seed(engine, settings, settings.postgres_db, generate("smoke", 42, reference),
                            regression_baseline=True)
        yield engine, manifest


@pytest.fixture
def privacy_dataset(privacy_database):
    engine, _ = privacy_database
    with engine.connect() as db:
        migrate(db)
    return privacy_database
