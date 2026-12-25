import asyncio

import procrastinate
import pytest
from procrastinate.testing import InMemoryConnector
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.jobs.app import app
from app.jobs.tasks import analyze_check, ping


@pytest.fixture(autouse=True)
def no_periodic_tasks(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests start a worker without the test database; maintenance must not run in it."""
    monkeypatch.setattr(app.periodic_registry, "periodic_tasks", {})


def test_ping_task_returns_pong() -> None:
    assert ping("hello") == "pong: hello"


def test_worker_runs_a_deferred_ping_job() -> None:
    connector = InMemoryConnector()
    with app.replace_connector(connector) as test_app:
        ping.defer(message="hello")
        test_app.run_worker(wait=False)
    statuses = [job["status"] for job in connector.jobs.values()]
    assert statuses == ["succeeded"]


def test_job_can_be_queued_in_real_postgres(database_url: str) -> None:
    conninfo = (
        make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)
    )

    async def defer() -> int:
        connector = procrastinate.PsycopgConnector(conninfo=conninfo)
        with app.replace_connector(connector) as test_app:
            async with test_app.open_async():
                return await ping.defer_async(message="from test")

    # Selector loop: psycopg async cannot use the Windows default (Proactor) loop.
    job_id = asyncio.run(defer(), loop_factory=asyncio.SelectorEventLoop)
    engine = create_engine(database_url)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT task_name, status FROM procrastinate_jobs WHERE id = :id"),
            {"id": job_id},
        ).one()
    engine.dispose()
    assert row.task_name == "ping"
    assert row.status == "todo"


def test_analyze_check_job_is_queued_with_a_lock(database_url: str) -> None:
    conninfo = (
        make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)
    )
    check_id = "00000000-0000-4000-8000-000000000001"

    async def defer() -> int:
        connector = procrastinate.PsycopgConnector(conninfo=conninfo)
        with app.replace_connector(connector) as test_app:
            async with test_app.open_async():
                return await analyze_check.configure(queueing_lock=check_id).defer_async(
                    check_id=check_id
                )

    job_id = asyncio.run(defer(), loop_factory=asyncio.SelectorEventLoop)
    engine = create_engine(database_url)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT task_name, queueing_lock FROM procrastinate_jobs WHERE id = :id"),
            {"id": job_id},
        ).one()
    engine.dispose()
    assert (row.task_name, row.queueing_lock) == ("analyze_check", check_id)
