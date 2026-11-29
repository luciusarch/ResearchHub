import pytest
from sqlalchemy import text

from app.core.config import Settings

pytestmark = pytest.mark.anyio


@pytest.fixture
def settings():
    settings = Settings()
    if settings.app_env != "testing":
        pytest.fail("Run PostgreSQL integration tests with APP_ENV=testing.")
    return settings


async def test_readiness_uses_real_postgres(api_client):
    app, client = api_client
    response = await client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert app.state.engine.pool.checkedout() == 0


async def test_server_runs_postgresql_18(api_client):
    app, _ = api_client
    with app.state.engine.connect() as connection:
        version_number = connection.scalar(text("SHOW server_version_num"))
    assert int(version_number) // 10000 == 18


async def test_connection_returns_to_pool_after_exception(api_client):
    app, _ = api_client
    engine = app.state.engine
    with pytest.raises(RuntimeError, match="abort test transaction"):
        with engine.connect() as connection:
            backend_pid = connection.scalar(text("SELECT pg_backend_pid()"))
            connection.execute(text("SET LOCAL application_name = 'rh002_rollback_test'"))
            raise RuntimeError("abort test transaction")

    assert engine.pool.checkedout() == 0
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT pg_backend_pid()")) == backend_pid
        assert connection.scalar(text("SHOW application_name")) != "rh002_rollback_test"
    assert engine.pool.checkedout() == 0
