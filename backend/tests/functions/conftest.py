from datetime import timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app.core.config import Settings
from app.seed.dataset import generate
from app.seed.loader import run_seed

BASELINE = "0013_reporting_views"
HEAD = "0014_business_functions"
PREFIX = "researchhub_seed_rh008_"
ALEMBIC_INI = Path(__file__).resolve().parents[3] / "database" / "alembic.ini"


@pytest.fixture
def function_engine(disposable_postgres):
    with disposable_postgres(PREFIX) as engine:
        yield engine


# Keep the existing historical object inventory assertions on the verified baseline.
def migrate(connection, revision=HEAD, *, downgrade=False):
    assert connection.engine.url.database.startswith(PREFIX)
    config = Config(str(ALEMBIC_INI))
    config.attributes["connection"] = connection
    move = command.downgrade if downgrade else command.upgrade
    move(config, revision)


@pytest.fixture
def migrated(function_engine):
    with function_engine.connect() as connection:
        migrate(connection)
    return function_engine


@pytest.fixture
def seeded(migrated):
    with migrated.connect() as connection:
        reference = connection.scalar(sa.text("SELECT clock_timestamp()")) - timedelta(days=1)
    settings = Settings(postgres_db=migrated.url.database)
    manifest = run_seed(migrated, settings, settings.postgres_db, generate("smoke", 42, reference), regression_baseline=True)
    return migrated, manifest
