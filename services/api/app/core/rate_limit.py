"""Rate limits, counted in Postgres so restarts and parallel requests can't get around them."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.client_ip import rate_limit_subject, request_client_ip
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.session import get_session

INDIA = timezone(timedelta(hours=5, minutes=30))
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
# Stands for all visitors together.
SITE = "site"


@dataclass(frozen=True)
class Limit:
    bucket: str
    allowed: int
    window: timedelta


@dataclass(frozen=True)
class Blocked:
    limit: Limit
    retry_at: datetime


# One statement, so parallel requests are counted one after another by the row lock. The window
# starts at the first request and restarts only once it has ended.
_COUNT = text(
    """
    INSERT INTO rate_limits AS r (bucket, subject, window_start, count)
    VALUES (:bucket, :subject, :now, 1)
    ON CONFLICT (bucket, subject) DO UPDATE SET
        count = CASE WHEN r.window_start <= :expired THEN 1 ELSE r.count + 1 END,
        window_start = CASE WHEN r.window_start <= :expired THEN :now ELSE r.window_start END
    RETURNING count AS used, window_start
    """
)


def check_limits(
    session: Session, subject: str, limits: Sequence[Limit], now: datetime | None = None
) -> Blocked | None:
    """Count one request against each limit in turn. Stops at the first limit already used up."""
    moment = now or datetime.now(UTC)
    for limit in limits:
        row = session.execute(
            _COUNT,
            {
                "bucket": limit.bucket,
                "subject": subject,
                "now": moment,
                "expired": moment - limit.window,
            },
        ).one()
        session.commit()
        if row.used > limit.allowed:
            return Blocked(limit, row.window_start + limit.window)
    return None


def format_retry_time(retry_at: datetime) -> str:
    """For example "4:36 PM on 22 December (India time)", rounded up to the next minute."""
    local = retry_at.astimezone(INDIA)
    if local.second or local.microsecond:
        local = local.replace(second=0, microsecond=0) + timedelta(minutes=1)
    hour = local.hour % 12 or 12
    half = "AM" if local.hour < 12 else "PM"
    return f"{hour}:{local:%M} {half} on {local.day} {local:%B} (India time)"


def _error(message: str, blocked: Blocked) -> ApiError:
    wait = max(1, math.ceil((blocked.retry_at - datetime.now(UTC)).total_seconds()))
    return ApiError(
        429,
        "rate_limited",
        f"{message} You can try again after {format_retry_time(blocked.retry_at)}.",
        headers={"Retry-After": str(wait)},
        retry_at=blocked.retry_at,
    )


def _subject(request: Request, settings: Settings) -> str:
    address, _ = request_client_ip(request, settings)
    return rate_limit_subject(address, settings)


def limit_new_check(request: Request, session: Session) -> None:
    settings = get_settings()
    blocked = check_limits(
        session,
        _subject(request, settings),
        [
            Limit("check-hour", settings.rate_limit_checks_per_hour, HOUR),
            Limit("check-day", settings.rate_limit_checks_per_day, DAY),
        ],
    )
    if blocked:
        raise _error(
            f"Too many checks from your internet connection (the limit is {blocked.limit.allowed} "
            f"{'an hour' if blocked.limit.window == HOUR else 'a day'}). People on the same Wi-Fi "
            "or mobile network may share this limit.",
            blocked,
        )
    # Counted last, so someone already blocked can't use up the site's checks.
    blocked = check_limits(
        session, SITE, [Limit("site-day", settings.rate_limit_site_checks_per_day, DAY)]
    )
    if blocked:
        raise _error("HireSafe has reached its daily limit for everyone.", blocked)


def limited(
    bucket: str, allowed: Callable[[Settings], int], window: timedelta
) -> Callable[..., None]:
    """A route dependency for the simpler limits."""

    def dependency(request: Request, session: Annotated[Session, Depends(get_session)]) -> None:
        settings = get_settings()
        blocked = check_limits(
            session, _subject(request, settings), [Limit(bucket, allowed(settings), window)]
        )
        if blocked:
            raise _error("Too many requests from your internet connection.", blocked)

    return dependency


limit_reads = limited("read", lambda s: s.rate_limit_reads_per_minute, timedelta(minutes=1))
limit_deletes = limited("delete", lambda s: s.rate_limit_deletes_per_hour, HOUR)
limit_feedback = limited("feedback", lambda s: s.rate_limit_feedback_per_hour, HOUR)
