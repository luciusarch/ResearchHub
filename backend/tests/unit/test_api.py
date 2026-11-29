import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import Settings

pytestmark = pytest.mark.anyio


@pytest.fixture
def settings():
    return Settings(
        app_env="testing",
        postgres_password="unused-unit-test",
        allowed_origins=["http://localhost:5173"],
    )


@pytest.fixture
async def unavailable_database(api_client, monkeypatch):
    app, _ = api_client

    def fail_connect():
        raise OperationalError(None, None, OSError("private diagnostic"))

    monkeypatch.setattr(app.state.engine, "connect", fail_connect)


async def test_liveness_is_independent_of_the_database(api_client, unavailable_database):
    _, client = api_client
    response = await client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


async def test_readiness_returns_safe_503_on_connection_failure(api_client, unavailable_database):
    _, client = api_client
    response = await client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


async def test_info_contains_only_application_metadata(api_client):
    _, client = api_client
    response = await client.get("/api/v1/info")
    assert response.status_code == 200
    assert response.json() == {"name": "ResearchHub", "version": "0.1.0"}


async def test_cors_only_allows_configured_origins(api_client):
    _, client = api_client
    allowed = await client.get("/health/live", headers={"Origin": "http://localhost:5173"})
    denied = await client.get("/health/live", headers={"Origin": "https://other.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in denied.headers
