"""Pruebas de arranque, healthchecks (live/ready) y pagina web inicial."""

from fastapi.testclient import TestClient

from app.main import create_app
from app.routes.health import get_health_service
from app.services.health_service import HealthService


class FakeHealthRepository:
    """Repositorio simulado para probar estados ok y degradados sin filtrar secretos."""

    def __init__(self, db_ok: bool, redis_ok: bool) -> None:
        self._db_ok = db_ok
        self._redis_ok = redis_ok

    def check_database(self) -> bool:
        return self._db_ok

    def check_redis(self) -> bool:
        return self._redis_ok


def test_health_live_returns_alive() -> None:
    app = create_app()
    client = TestClient(app)

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive", "service": "ifcd107-web"}


def test_health_ready_returns_200_when_dependencies_ok() -> None:
    app = create_app()
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        FakeHealthRepository(db_ok=True, redis_ok=True)
    )
    client = TestClient(app)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


def test_health_ready_returns_503_when_database_unavailable_without_secrets() -> None:
    app = create_app()
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        FakeHealthRepository(db_ok=False, redis_ok=True)
    )
    client = TestClient(app)

    response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body == {
        "status": "not_ready",
        "checks": {"database": "unavailable", "redis": "ok"},
    }
    raw_text = response.text.lower()
    assert "password" not in raw_text
    assert "postgresql://" not in raw_text
    assert "traceback" not in raw_text


def test_health_ready_returns_503_when_redis_unavailable() -> None:
    app = create_app()
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        FakeHealthRepository(db_ok=True, redis_ok=False)
    )
    client = TestClient(app)

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "ok", "redis": "unavailable"},
    }


def test_web_index_renders_login_stub_and_status() -> None:
    app = create_app()
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        FakeHealthRepository(db_ok=True, redis_ok=True)
    )
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "Keycloak + MFA" in response.text
    assert "ready" in response.text
    assert "eyJ" not in response.text
