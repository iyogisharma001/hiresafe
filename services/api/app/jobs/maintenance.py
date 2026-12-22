"""Database work behind the periodic tasks: deleting old data and finding stuck checks."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import CursorResult, delete, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Check, MaintenanceRun, RateLimit

# The longest rate-limit window is a day, so older rows count for nothing.
RATE_LIMIT_KEEP = timedelta(days=1)
# A check normally takes seconds. After this long without a job, it has lost its job.
ORPHAN_AFTER = timedelta(minutes=10)
# After this long, trying again is pointless: tell the student it failed.
GIVE_UP_AFTER = timedelta(hours=1)


def delete_expired(session: Session, now: datetime | None = None) -> int:
    """Delete expired checks (feedback goes with them) and old hashed IPs. Returns the checks."""
    moment = now or datetime.now(UTC)
    result = session.execute(delete(Check).where(Check.expires_at <= moment))
    session.execute(delete(RateLimit).where(RateLimit.window_start < moment - RATE_LIMIT_KEEP))
    record_run(session, "retention", moment)
    session.commit()
    return result.rowcount if isinstance(result, CursorResult) else 0


def record_run(session: Session, name: str, moment: datetime) -> None:
    session.execute(
        insert(MaintenanceRun)
        .values(name=name, last_run_at=moment)
        .on_conflict_do_update(index_elements=["name"], set_={"last_run_at": moment})
    )


def fail_check(session: Session, check_id: uuid.UUID) -> None:
    session.execute(
        update(Check)
        .where(Check.id == check_id, Check.status.in_(("queued", "running")))
        .values(status="failed", error_code="analysis_failed")
    )
    session.commit()


def find_orphans(session: Session, now: datetime | None = None) -> list[uuid.UUID]:
    """Unfinished checks with no waiting or running job. Fails the ones that are too old."""
    moment = now or datetime.now(UTC)
    rows = session.execute(
        text(
            """
            SELECT c.id, c.created_at FROM checks c
            WHERE c.status IN ('queued', 'running') AND c.created_at < :before
              AND NOT EXISTS (
                SELECT 1 FROM procrastinate_jobs j
                WHERE j.task_name = 'analyze_check' AND j.status IN ('todo', 'doing')
                  AND j.args ->> 'check_id' = c.id::text
              )
            """
        ),
        {"before": moment - ORPHAN_AFTER},
    ).all()
    retry: list[uuid.UUID] = []
    for check_id, created_at in rows:
        if created_at < moment - GIVE_UP_AFTER:
            fail_check(session, check_id)
        else:
            retry.append(check_id)
    return retry
