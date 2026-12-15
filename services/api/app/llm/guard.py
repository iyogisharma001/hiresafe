"""Spending cap, timeouts and a pause after repeated failures for LLM calls.

Every call reserves its maximum possible cost against today's cap in one atomic SQL statement,
then is settled to the real cost. Because the check and the reservation happen in the same
statement (Postgres locks the day's row), parallel workers can never push spend past the cap.
"""

import logging
import math
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import Engine, text

from app.llm.base import LLMClient, LLMResult

MICRO = 1_000_000
logger = logging.getLogger(__name__)

_RESERVE = text(
    """
    INSERT INTO llm_spend (day, reserved_micro, spent_micro, calls)
    SELECT :day, :amount, 0, 0 WHERE :amount <= :cap
    ON CONFLICT (day) DO UPDATE
        SET reserved_micro = llm_spend.reserved_micro + EXCLUDED.reserved_micro
        WHERE llm_spend.reserved_micro + llm_spend.spent_micro + EXCLUDED.reserved_micro <= :cap
    RETURNING day
    """
)
_SETTLE = text(
    """
    UPDATE llm_spend
    SET reserved_micro = reserved_micro - :reserved,
        spent_micro = spent_micro + :actual,
        calls = calls + 1
    WHERE day = :day
    """
)


def to_micro(usd: float) -> int:
    """Round up, so a reservation is never smaller than the real maximum."""
    return max(0, math.ceil(usd * MICRO - 1e-9))


@dataclass(frozen=True)
class Reservation:
    day: date
    micro: int


@dataclass(frozen=True)
class DaySpend:
    reserved_usd: float
    spent_usd: float
    calls: int


class SpendLedger:
    def __init__(
        self, engine: Engine, cap_usd: float, today: Callable[[], date] | None = None
    ) -> None:
        self.engine = engine
        self.cap_micro = to_micro(cap_usd)
        self.today = today or (lambda: datetime.now(UTC).date())

    def reserve(self, max_cost_usd: float) -> Reservation | None:
        """Reserve the maximum cost of one call, or return None if it would pass the cap."""
        day = self.today()
        amount = to_micro(max_cost_usd)
        with self.engine.begin() as conn:
            row = conn.execute(
                _RESERVE, {"day": day, "amount": amount, "cap": self.cap_micro}
            ).first()
        return Reservation(day, amount) if row else None

    def settle(self, reservation: Reservation, actual_usd: float) -> None:
        """Replace the reservation with the real cost, even when it is higher than reserved.

        Recording the real cost keeps overspending visible. Once a day's spend passes the cap,
        reserve() refuses every further call that day, including free ones.
        """
        actual = to_micro(actual_usd)
        with self.engine.begin() as conn:
            conn.execute(
                _SETTLE,
                {"day": reservation.day, "reserved": reservation.micro, "actual": actual},
            )
        if actual > reservation.micro:
            # Amounts and the day only: never offer text, prompts or keys.
            logger.warning(
                "LLM call cost %d micro-USD, more than reserved %d micro-USD (day %s)",
                actual,
                reservation.micro,
                reservation.day.isoformat(),
            )

    def is_blocked(self) -> bool:
        """True when today's settled spend has already passed the cap."""
        return self.spend(self.today()).spent_usd * MICRO > self.cap_micro

    def spend(self, day: date) -> DaySpend:
        with self.engine.connect() as conn:
            row = conn.execute(
                text("SELECT reserved_micro, spent_micro, calls FROM llm_spend WHERE day = :d"),
                {"d": day},
            ).first()
        if row is None:
            return DaySpend(0.0, 0.0, 0)
        return DaySpend(row[0] / MICRO, row[1] / MICRO, row[2])


@dataclass
class CircuitBreaker:
    """Pause LLM calls for `pause_s` seconds after `failures` failures in a row (per process)."""

    failures: int = 5
    pause_s: float = 600.0
    clock: Callable[[], float] = time.monotonic
    _count: int = 0
    _paused_until: float = 0.0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def allow(self) -> bool:
        with self._lock:
            return self.clock() >= self._paused_until

    def record_success(self) -> None:
        with self._lock:
            self._count = 0

    def record_failure(self) -> None:
        with self._lock:
            self._count += 1
            if self._count >= self.failures:
                self._paused_until = self.clock() + self.pause_s
                self._count = 0


class CallTimeout(Exception):
    pass


class GuardRequiredError(RuntimeError):
    """A paid LLM client was used without the spending guard."""


# True only inside call_with_timeout, which runs after the cap reservation.
_GUARDED: ContextVar[bool] = ContextVar("llm_guarded", default=False)


def require_guard() -> None:
    """Paid adapters call this first, so they cannot run outside the guard (e.g. in evals)."""
    if not _GUARDED.get():
        raise GuardRequiredError("This LLM client only runs inside the spending guard.")


@dataclass
class Guard:
    ledger: SpendLedger
    breaker: CircuitBreaker
    call_timeout_s: float = 10.0
    total_timeout_s: float = 20.0
    id: str = field(default_factory=lambda: uuid.uuid4().hex)


def call_with_timeout(client: LLMClient, system: str, user: str, timeout_s: float) -> LLMResult:
    """Run one call in a worker thread and stop waiting after `timeout_s` seconds."""
    pool = ThreadPoolExecutor(max_workers=1)
    context = copy_context()
    context.run(_GUARDED.set, True)
    future = pool.submit(context.run, client.complete, system, user)
    try:
        return future.result(timeout=max(timeout_s, 0.001))
    except FutureTimeout as exc:
        raise CallTimeout from exc
    finally:
        # Don't block on a stuck call; the provider SDK's own timeout ends it.
        pool.shutdown(wait=False, cancel_futures=True)
