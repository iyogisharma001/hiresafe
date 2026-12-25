"""Production settings, secure headers and the request size limit."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import create_app
from tests.conftest import RecordingQueue

GOOD = {
    "environment": "production",
    "database_url": "postgresql://hiresafe:a-long-random-password@db:5432/hiresafe",
    "cors_origins": "https://hiresafe.example",
    "rate_limit_secret": "r" * 40,
}


def settings(**changes: str) -> Settings:
    return Settings(_env_file=None, **{**GOOD, **changes})  # type: ignore[arg-type]


def test_good_production_settings_are_accepted() -> None:
    assert settings().is_production
    # Hosts give a plain postgresql:// address; ours needs the driver name.
    assert settings().database_url.startswith("postgresql+psycopg://hiresafe:")
    assert settings(database_url="postgres://u:long-password@h/d").database_url.startswith(
        "postgresql+psycopg://u:"
    )


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"database_url": "postgresql://hiresafe:hiresafe@db/hiresafe"}, "DATABASE_URL"),
        ({"database_url": "postgresql://hiresafe:change-me@db/hiresafe"}, "DATABASE_URL"),
        ({"cors_origins": "http://hiresafe.example"}, "CORS_ORIGINS"),
        ({"cors_origins": "*"}, "CORS_ORIGINS"),
        ({"cors_origins": ""}, "CORS_ORIGINS"),
        ({"rate_limit_secret": "development-only"}, "RATE_LIMIT_SECRET"),
        ({"client_ip_header": "X-Real-IP"}, "TRUSTED_PROXY_CIDRS"),
    ],
)
def test_unsafe_production_settings_stop_the_start(changes: dict[str, str], named: str) -> None:
    with pytest.raises(ValidationError) as error:
        settings(**changes)
    assert named in str(error.value)
    # The message must not print the password or secret into the logs.
    assert "a-long-random-password" not in str(error.value)
    assert "rrrr" not in str(error.value)


def test_a_local_production_run_may_use_localhost() -> None:
    assert settings(cors_origins="http://localhost:3100").is_production


@pytest.fixture
def production_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    for name, value in GOOD.items():
        monkeypatch.setenv(name.upper(), value)
    get_settings.cache_clear()
    with TestClient(create_app(job_queue=RecordingQueue())) as client:
        yield client
    monkeypatch.undo()
    get_settings.cache_clear()


def test_secure_headers_in_production(production_client: TestClient) -> None:
    headers = production_client.get("/health").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert headers["Strict-Transport-Security"] == "max-age=31536000"


def test_api_docs_are_closed_in_production(production_client: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert production_client.get(path).status_code == 404


def test_no_https_only_header_during_development(client: TestClient) -> None:
    assert "Strict-Transport-Security" not in client.get("/health").headers


def test_huge_requests_are_refused_before_they_are_read(client: TestClient) -> None:
    response = client.post("/v1/checks", content=b"x" * 300_000)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "too_large"


def test_huge_requests_without_a_length_are_refused_too(client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        for _ in range(30):
            yield b"x" * 10_000

    assert client.post("/v1/checks", content=chunks()).status_code == 413


def test_the_longest_allowed_hindi_offer_fits(client: TestClient) -> None:
    offer = "नौकरी का प्रस्ताव। " * 1040
    assert 19_000 < len(offer) < 20_000
    assert client.post("/v1/checks", json={"text": offer}).status_code == 202
