"""GET /v1/status: what the owner checks after a deployment. No personal data."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api import status as status_module
from app.db.models import Check, MaintenanceRun
from app.db.session import get_session
from app.main import create_app
from tests.conftest import RecordingQueue


@pytest.fixture(autouse=True)
def clean(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        for table in ("procrastinate_jobs", "procrastinate_workers", "maintenance_runs", "checks"):
            session.execute(text(f"DELETE FROM {table}"))  # noqa: S608
        session.commit()


def test_everything_working(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    ran = datetime.now(UTC) - timedelta(minutes=30)
    with session_factory() as session:
        session.execute(text("INSERT INTO procrastinate_workers DEFAULT VALUES"))
        session.add(MaintenanceRun(name="retention", last_run_at=ran))
        session.commit()
    client.post("/v1/checks", json={"text": "Pay Rs 2,999 registration fee within 2 hours."})
    response = client.get("/v1/status")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert datetime.fromisoformat(body.pop("last_retention_run")) == ran
    assert body == {
        "status": "ok",
        "database": "ok",
        "worker": "alive",
        "retention": "ok",
        "checks_today": 1,
        "ai_reading": "off",
        "visitor_ip": "direct_connection",
    }


def test_dead_worker_and_late_retention_are_reported(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    with session_factory() as session:
        session.execute(
            text(
                "INSERT INTO procrastinate_workers (last_heartbeat) "
                "VALUES (now() - interval '5 minutes')"
            )
        )
        session.add(
            MaintenanceRun(name="retention", last_run_at=datetime.now(UTC) - timedelta(hours=3))
        )
        session.commit()
    body = client.get("/v1/status").json()
    assert (body["status"], body["worker"], body["retention"]) == ("problem", "not_running", "late")


def test_today_means_the_day_in_india(session_factory: sessionmaker[Session]) -> None:
    # 20:00 UTC on the 21st is already 01:30 on the 22nd in India.
    now = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)
    with session_factory() as session:
        for created in (
            datetime(2026, 12, 21, 20, 0, tzinfo=UTC),
            datetime(2026, 12, 21, 18, 0, tzinfo=UTC),
        ):
            session.add(
                Check(
                    id=uuid.uuid4(),
                    status="complete",
                    source_type="text",
                    deletion_token_hash="0" * 64,
                    created_at=created,
                    expires_at=now + timedelta(days=30),
                )
            )
        session.commit()
        assert status_module.read_database(session, now).checks_today == 1


def test_database_down_is_reported_not_crashed() -> None:
    engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )

    def broken_session() -> Iterator[Session]:
        with sessionmaker(bind=engine)() as session:
            yield session

    app = create_app(job_queue=RecordingQueue())
    app.dependency_overrides[get_session] = broken_session
    with TestClient(app) as test_client:
        response = test_client.get("/v1/status")
    assert response.status_code == 200
    body = response.json()
    assert (body["status"], body["database"]) == ("problem", "not_reachable")
    assert (body["worker"], body["retention"], body["checks_today"]) == ("unknown", "unknown", None)
