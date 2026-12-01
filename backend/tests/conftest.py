import re
from contextlib import contextmanager
from uuid import uuid4

import pytest
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def disposable_postgres():
    """Return a factory for migrated test suites that need qualified database names."""

    @contextmanager
    def create_database(prefix):
        settings = Settings()
        if settings.app_env != "testing":
            pytest.fail("Run disposable PostgreSQL tests with APP_ENV=testing.")
        assert re.fullmatch(r"[a-z][a-z0-9_]{0,29}_", prefix)
        name = f"{prefix}{uuid4().hex}"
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
            try:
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
            finally:
                with admin.connect() as connection:
                    connection.exec_driver_sql(f'DROP DATABASE "{name}"')
        finally:
            admin.dispose()

    return create_database


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def api_client(settings):
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            yield app, client
