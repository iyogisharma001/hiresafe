from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_session
from app.main import create_app
from tests.conftest import RecordingQueue


def test_health_is_ok_and_has_request_id(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert len(response.headers["X-Request-ID"]) == 32


def test_ready_is_ok_when_database_answers(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_503_error_object_when_database_is_down() -> None:
    # Port 1 has nothing listening, so the connection fails quickly.
    engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )
    factory = sessionmaker(bind=engine)

    def broken_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    app = create_app(job_queue=RecordingQueue())
    app.dependency_overrides[get_session] = broken_session
    with TestClient(app) as test_client:
        response = test_client.get("/ready")
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "not_ready"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_unknown_route_returns_consistent_error_object(client: TestClient) -> None:
    response = client.get("/no-such-page")
    assert response.status_code == 404
    body = response.json()
    assert set(body["error"]) == {"code", "message", "request_id"}
    assert body["error"]["code"] == "not_found"


def test_cors_allows_only_configured_origin(client: TestClient) -> None:
    allowed = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    blocked = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in blocked.headers
