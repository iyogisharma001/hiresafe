"""GET /v1/status: is every part working? Shown on the website's /status page. No personal data."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.client_ip import request_client_ip
from app.core.config import get_settings
from app.core.rate_limit import INDIA
from app.db.models import Check, MaintenanceRun
from app.db.session import get_session

router = APIRouter(prefix="/v1/status", tags=["status"])

# A live worker reports every 10 seconds; retention runs every hour.
WORKER_SEEN_WITHIN = timedelta(seconds=60)
RETENTION_WITHIN = timedelta(hours=2)


class StatusResponse(BaseModel):
    status: Literal["ok", "problem"]
    database: Literal["ok", "not_reachable"]
    worker: Literal["alive", "not_running", "unknown"]
    retention: Literal["ok", "late", "unknown"]
    last_retention_run: datetime | None
    # Checks made since midnight in India that have not been deleted.
    checks_today: int | None
    ai_reading: Literal["on", "off"]
    # Whether this visitor's IP came from the hosting proxy's header. Never the IP itself.
    visitor_ip: Literal["proxy_header", "direct_connection"]


@dataclass(frozen=True)
class DatabaseFacts:
    worker_alive: bool
    last_retention_run: datetime | None
    checks_today: int


def read_database(session: Session, now: datetime) -> DatabaseFacts:
    heartbeat = session.execute(
        text("SELECT max(last_heartbeat) FROM procrastinate_workers")
    ).scalar_one()
    midnight = now.astimezone(INDIA).replace(hour=0, minute=0, second=0, microsecond=0)
    run = session.get(MaintenanceRun, "retention")
    today = select(func.count()).select_from(Check).where(Check.created_at >= midnight)
    return DatabaseFacts(
        worker_alive=heartbeat is not None and heartbeat > now - WORKER_SEEN_WITHIN,
        last_retention_run=run.last_run_at if run else None,
        checks_today=session.execute(today).scalar_one(),
    )


@router.get("", response_model=StatusResponse)
def get_status(
    request: Request, response: Response, session: Annotated[Session, Depends(get_session)]
) -> StatusResponse:
    response.headers["Cache-Control"] = "no-store"
    settings = get_settings()
    now = datetime.now(UTC)
    _, from_proxy = request_client_ip(request, settings)
    try:
        facts = read_database(session, now)
    except SQLAlchemyError:
        facts = None
    last = facts.last_retention_run if facts else None
    retention_ok = last is not None and last > now - RETENTION_WITHIN
    return StatusResponse(
        status="ok" if facts and facts.worker_alive and retention_ok else "problem",
        database="ok" if facts else "not_reachable",
        worker="unknown" if not facts else "alive" if facts.worker_alive else "not_running",
        retention="unknown" if not facts else "ok" if retention_ok else "late",
        last_retention_run=last,
        checks_today=facts.checks_today if facts else None,
        ai_reading="off" if settings.llm_provider == "fake" else "on",
        visitor_ip="proxy_header" if from_proxy else "direct_connection",
    )
