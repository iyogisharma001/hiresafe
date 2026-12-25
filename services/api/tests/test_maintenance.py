"""Retention, stuck-check recovery, and both running in a worker inside the API."""

import asyncio
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

import procrastinate
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Check, Feedback, MaintenanceRun, RateLimit
from app.db.session import get_engine
from app.jobs import tasks
from app.jobs import worker as worker_module
from app.jobs.app import app as jobs_app
from app.jobs.maintenance import delete_expired
from app.main import create_app

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
OFFER = "Selected without interview. Pay Rs 2,999 registration fee within 2 hours."


@pytest.fixture(autouse=True)
def clean(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        for table in ("procrastinate_periodic_defers", "procrastinate_jobs", "checks"):
            session.execute(text(f"DELETE FROM {table}"))  # noqa: S608
        for table in ("procrastinate_workers", "rate_limits", "maintenance_runs"):
            session.execute(text(f"DELETE FROM {table}"))  # noqa: S608
        session.commit()


def add_check(
    factory: sessionmaker[Session],
    status: str = "complete",
    expires_at: datetime | None = None,
    age: timedelta = timedelta(0),
) -> uuid.UUID:
    check = Check(
        id=uuid.uuid4(),
        status=status,
        source_type="text",
        deletion_token_hash="0" * 64,
        masked_text=OFFER,
        created_at=datetime.now(UTC) - age,
        expires_at=expires_at or datetime.now(UTC) + timedelta(days=30),
    )
    with factory() as session:
        session.add(check)
        session.commit()
    return check.id


def status_of(factory: sessionmaker[Session], check_id: uuid.UUID) -> str | None:
    with factory() as session:
        check = session.get(Check, check_id)
        return check.status if check else None


def wait_for(condition: Callable[[], bool], seconds: float = 15) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


# --- Retention ------------------------------------------------------------------------------


def test_expired_reports_and_their_feedback_are_deleted_and_others_kept(
    session_factory: sessionmaker[Session],
) -> None:
    old = add_check(session_factory, expires_at=NOW - timedelta(seconds=1))
    kept = add_check(session_factory, expires_at=NOW + timedelta(seconds=1))
    with session_factory() as session:
        session.add(Feedback(check_id=old, verdict="correct", comment="ok"))
        session.commit()
        assert delete_expired(session, now=NOW) == 1
        assert session.scalars(select(Feedback).where(Feedback.check_id == old)).all() == []
        run = session.get(MaintenanceRun, "retention")
        assert run is not None
        assert run.last_run_at == NOW
    assert status_of(session_factory, old) is None
    assert status_of(session_factory, kept) == "complete"


def test_hashed_ips_are_deleted_within_two_days(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        for name, hours in (("old", 25), ("current", 23)):
            session.add(
                RateLimit(
                    bucket="check-day",
                    subject=name,
                    window_start=NOW - timedelta(hours=hours),
                    count=1,
                )
            )
        session.commit()
        delete_expired(session, now=NOW)
        assert session.scalars(select(RateLimit.subject)).all() == ["current"]


def test_an_expired_report_is_gone_even_before_the_job_runs(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    expired = add_check(session_factory, expires_at=datetime.now(UTC) - timedelta(seconds=1))
    assert client.get(f"/v1/checks/{expired}").status_code == 404
    feedback = client.post(f"/v1/checks/{expired}/feedback", json={"verdict": "correct"})
    assert feedback.status_code == 404


def test_both_tasks_are_periodic() -> None:
    schedule = {
        task.task.name: task.cron for task in jobs_app.periodic_registry.periodic_tasks.values()
    }
    assert schedule == {"retention": "7 * * * *", "recover_stuck_checks": "*/5 * * * *"}


def test_database_errors_never_show_stored_values(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The worker logs exceptions; SQL values could be masked offer text."""
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    get_engine.cache_clear()
    with pytest.raises(ProgrammingError) as error, get_engine().connect() as conn:
        conn.execute(text("SELECT :value FROM no_such_table"), {"value": "private words"})
    assert "private words" not in str(error.value)
    get_engine().dispose()
    monkeypatch.undo()
    get_settings.cache_clear()
    get_engine.cache_clear()


# --- The worker inside the API --------------------------------------------------------------


@pytest.fixture
def api_with_worker(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[], TestClient]]:
    """The real app with RUN_WORKER_IN_API=true, real Postgres and the real job queue."""
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("RUN_WORKER_IN_API", "true")
    get_settings.cache_clear()
    get_engine.cache_clear()
    conninfo = (
        make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)
    )
    connector = procrastinate.PsycopgConnector(conninfo=conninfo)
    opened: list[TestClient] = []

    def start() -> TestClient:
        # psycopg async cannot use the default Windows event loop.
        client = TestClient(
            create_app(), backend_options={"loop_factory": asyncio.SelectorEventLoop}
        )
        client.__enter__()
        opened.append(client)
        return client

    with jobs_app.replace_connector(connector):
        yield start
        for client in opened:
            client.__exit__(None, None, None)
    get_engine().dispose()
    monkeypatch.undo()
    get_settings.cache_clear()
    get_engine.cache_clear()


def test_worker_inside_the_api_finishes_a_check(
    api_with_worker: Callable[[], TestClient],
) -> None:
    client = api_with_worker()
    check_id = client.post("/v1/checks", json={"text": OFFER}).json()["id"]
    assert wait_for(lambda: client.get(f"/v1/checks/{check_id}").json()["status"] == "complete")
    assert client.get(f"/v1/checks/{check_id}").json()["report"]["level"] == "high"


def test_retention_runs_when_the_api_starts(
    api_with_worker: Callable[[], TestClient], session_factory: sessionmaker[Session]
) -> None:
    old = add_check(session_factory, expires_at=datetime.now(UTC) - timedelta(days=1))
    api_with_worker()
    assert wait_for(lambda: status_of(session_factory, old) is None)


def test_retention_runs_on_schedule_inside_the_api(
    api_with_worker: Callable[[], TestClient],
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the periodic schedule may start it here: the run at startup is switched off."""

    async def nothing() -> None:
        return None

    monkeypatch.setattr(worker_module, "queue_startup_maintenance", nothing)
    old = add_check(session_factory, expires_at=datetime.now(UTC) - timedelta(days=1))
    jobs_app.periodic(cron="* * * * *", periodic_id="every-minute-test")(
        tasks.retention  # type: ignore[arg-type]
    )
    try:
        api_with_worker()
        assert wait_for(lambda: status_of(session_factory, old) is None)
        with session_factory() as session:
            count = "SELECT count(*) FROM procrastinate_periodic_defers WHERE task_name='retention'"
            assert session.execute(text(count)).scalar_one() >= 1
    finally:
        del jobs_app.periodic_registry.periodic_tasks[("retention", "every-minute-test")]


def test_a_check_whose_worker_died_is_finished_after_restart(
    api_with_worker: Callable[[], TestClient], session_factory: sessionmaker[Session]
) -> None:
    check_id = add_check(session_factory, status="running")
    with session_factory() as session:
        dead = session.execute(
            text(
                "INSERT INTO procrastinate_workers (last_heartbeat) "
                "VALUES (now() - interval '10 minutes') RETURNING id"
            )
        ).scalar_one()
        session.execute(
            text(
                "INSERT INTO procrastinate_jobs (queue_name, task_name, status, args, worker_id) "
                "VALUES ('default', 'analyze_check', 'doing', "
                "jsonb_build_object('check_id', CAST(:id AS text)), :worker)"
            ),
            {"id": str(check_id), "worker": dead},
        )
        session.commit()
    api_with_worker()
    assert wait_for(lambda: status_of(session_factory, check_id) == "complete")


def test_a_check_that_lost_its_job_is_queued_again(
    api_with_worker: Callable[[], TestClient], session_factory: sessionmaker[Session]
) -> None:
    check_id = add_check(session_factory, status="queued", age=timedelta(minutes=15))
    api_with_worker()
    assert wait_for(lambda: status_of(session_factory, check_id) == "complete")


def test_a_check_stuck_for_an_hour_is_marked_failed(
    api_with_worker: Callable[[], TestClient], session_factory: sessionmaker[Session]
) -> None:
    check_id = add_check(session_factory, status="running", age=timedelta(hours=2))
    api_with_worker()
    assert wait_for(lambda: status_of(session_factory, check_id) == "failed")


def test_worker_restarts_after_a_crash(monkeypatch: pytest.MonkeyPatch) -> None:
    starts: list[int] = []

    async def crash(**_: object) -> None:
        starts.append(1)
        if len(starts) == 3:
            raise asyncio.CancelledError
        raise RuntimeError("database went away")

    monkeypatch.setattr(jobs_app, "run_worker_async", crash)
    monkeypatch.setattr(worker_module, "RESTART_DELAY_S", 0)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(worker_module.run_worker_forever())
    assert len(starts) == 3
