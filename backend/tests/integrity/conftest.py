from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

BASELINE = "0008_currency_codes"
PREFIX = "rh004_test_"
ALEMBIC_CONFIG = Path(__file__).resolve().parents[3] / "database" / "alembic.ini"


@pytest.fixture
def disposable_engine(disposable_postgres):
    with disposable_postgres(PREFIX) as engine:
        yield engine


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
