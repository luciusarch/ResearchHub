from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.config import Config

from app.core.config import Settings


@pytest.fixture(scope="module")
def schema_engine():
    settings = Settings()
    if settings.app_env != "testing":
        pytest.fail("Run schema tests with APP_ENV=testing.")

    name = f"rh003_test_{uuid4().hex}"
    admin = sa.create_engine(
        settings.database_url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        hide_parameters=True,
    )
    try:
        with admin.connect() as connection:
            assert connection.dialect.server_version_info[0] == 18
            connection.exec_driver_sql(f'CREATE DATABASE "{name}" TEMPLATE template0')
        try:
            engine = sa.create_engine(
                settings.database_url.set(database=name), hide_parameters=True
            )
            try:
                yield engine
            finally:
                engine.dispose()
        finally:
            with admin.connect() as connection:
                connection.exec_driver_sql(f'DROP DATABASE "{name}"')
    finally:
        admin.dispose()


def migration_config(connection):
    assert connection.engine.url.database.startswith("rh003_test_")
    config = Config(str(Path(__file__).resolve().parents[3] / "database/alembic.ini"))
    config.attributes["connection"] = connection
    return config
