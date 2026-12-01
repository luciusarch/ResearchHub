"""Run RH-009 with the disposable PostgreSQL 18.6 database harness."""

from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.core.config import Settings
from app.seed.dataset import generate
from app.seed.loader import run_seed

BASELINE = "0014_business_functions"
ROOT = Path(__file__).resolve().parents[3]


def migrate(connection, revision="head", *, downgrade=False):
    config = Config(str(ROOT / "database" / "alembic.ini"))
    config.attributes["connection"] = connection
    operation = command.downgrade if downgrade else command.upgrade
    operation(config, revision)


@pytest.fixture
def authorization_dataset(disposable_postgres):
    with disposable_postgres("researchhub_seed_rh009_") as engine:
        with engine.connect() as connection:
            migrate(connection, BASELINE)
        settings = Settings(postgres_db=engine.url.database)
        with engine.connect() as connection:
            reference = connection.exec_driver_sql("SELECT clock_timestamp()").scalar_one() - timedelta(hours=1)
        manifest = run_seed(engine, settings, settings.postgres_db, generate("smoke", 42, reference), regression_baseline=True)
        with engine.connect() as connection:
            migrate(connection)
        yield engine, manifest


@pytest.fixture
def authorization_engine(authorization_dataset):
    return authorization_dataset[0]


def actor(connection, identity, *, role="rh_app"):
    if role not in ("rh_app", "rh_observer"):
        raise ValueError(role)
    connection.exec_driver_sql(f"SET LOCAL ROLE {role}")
    if identity is not None:
        connection.exec_driver_sql(
            "SELECT pg_catalog.set_config('researchhub.actor_id', %s, true)", (str(identity),)
        )
    return connection.exec_driver_sql(
        "SELECT session_user, current_user"
    ).one()
