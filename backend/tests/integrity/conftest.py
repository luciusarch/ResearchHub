from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app.core.config import Settings

BASELINE = "0008_currency_codes"
PREFIX = "rh004_test_"
ALEMBIC_CONFIG = Path(__file__).resolve().parents[3] / "database" / "alembic.ini"


@pytest.fixture
def disposable_engine():
    settings = Settings()
    if settings.app_env != "testing":
        pytest.fail("Run integrity tests with APP_ENV=testing.")

    name = f"{PREFIX}{uuid4().hex}"
    admin = sa.create_engine(
        settings.database_url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        hide_parameters=True,
        connect_args={"connect_timeout": 5, "options": "-c statement_timeout=15000"},
    )
    try:
        with admin.connect() as connection:
            assert connection.scalar(sa.text("SHOW server_version_num")) == "180006"
            connection.exec_driver_sql(f'CREATE DATABASE "{name}" TEMPLATE template0')
        engine = sa.create_engine(
            settings.database_url.set(database=name),
            hide_parameters=True,
            connect_args={
                "connect_timeout": 5,
                "options": "-c statement_timeout=10000 -c lock_timeout=5000",
            },
        )
        try:
            yield engine
        finally:
            engine.dispose()
            with admin.connect() as connection:
                connection.exec_driver_sql(f'DROP DATABASE "{name}"')
    finally:
        admin.dispose()


def migration_config(connection):
    assert connection.engine.url.database.startswith(PREFIX)
    config = Config(str(ALEMBIC_CONFIG))
    config.attributes["connection"] = connection
    return config


@pytest.fixture
def integrity_engine(disposable_engine):
    with disposable_engine.connect() as connection:
        command.upgrade(migration_config(connection), "head")
    return disposable_engine


@pytest.fixture
def participants(integrity_engine):
    from .fixtures import add_user

    with integrity_engine.begin() as connection:
        return tuple(
            add_user(connection, f"{name}@example.invalid")
            for name in ("owner", "peer", "reserve", "visitor")
        )
