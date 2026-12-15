"""Daily spending cap, timeouts, pause after failures, and the rules-only fallback."""

import itertools
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from sqlalchemy import Engine, create_engine

from app.analysis import analyze
from app.extraction.masking import mask_text
from app.llm.extract import extract_claims
from app.llm.fake import FakeLLM
from app.llm.guard import CircuitBreaker, Guard, SpendLedger, to_micro

OFFER = "Pay Rs 1,999 registration fee within 2 hours. Contact only on Telegram."
_days = itertools.count()


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    eng = create_engine(database_url, pool_size=25, max_overflow=5)
    yield eng
    eng.dispose()


@pytest.fixture
def day() -> date:
    """A distinct day per test, so tests never share a ledger row."""
    return date(2030, 1, 1) + timedelta(days=next(_days))


def ledger(engine: Engine, cap: float, day: date) -> SpendLedger:
    return SpendLedger(engine, cap, today=lambda: day)


def guard(
    engine: Engine,
    cap: float,
    day: date,
    call_timeout_s: float = 10.0,
    total_timeout_s: float = 20.0,
) -> Guard:
    return Guard(
        ledger(engine, cap, day),
        CircuitBreaker(),
        call_timeout_s=call_timeout_s,
        total_timeout_s=total_timeout_s,
    )


# --- Ledger --------------------------------------------------------------------------------


def test_default_cap_is_25_cents() -> None:
    from app.core.config import Settings

    assert Settings().llm_daily_cap_usd == 0.25


def test_reserve_and_settle_track_real_cost(engine: Engine, day: date) -> None:
    led = ledger(engine, 0.25, day)
    res = led.reserve(0.10)
    assert res is not None
    assert led.spend(day).reserved_usd == pytest.approx(0.10)
    led.settle(res, 0.03)
    spend = led.spend(day)
    assert spend.reserved_usd == 0
    assert spend.spent_usd == pytest.approx(0.03)
    assert spend.calls == 1


def test_reservation_over_the_cap_is_refused(engine: Engine, day: date) -> None:
    led = ledger(engine, 0.25, day)
    assert led.reserve(0.26) is None
    assert led.reserve(0.20) is not None
    assert led.reserve(0.06) is None
    assert led.reserve(0.05) is not None  # exactly at the cap is allowed


def test_settling_below_the_reservation_frees_room(engine: Engine, day: date) -> None:
    led = ledger(engine, 0.25, day)
    first = led.reserve(0.20)
    assert first is not None
    assert led.reserve(0.10) is None
    led.settle(first, 0.01)
    assert led.reserve(0.10) is not None


def test_settle_records_the_real_cost_even_above_the_reservation(
    engine: Engine, day: date, caplog: pytest.LogCaptureFixture
) -> None:
    """Overspending must be visible: record the real cost and warn (no offer text in the log)."""
    led = ledger(engine, 0.25, day)
    res = led.reserve(0.05)
    assert res is not None
    with caplog.at_level("WARNING", logger="app.llm.guard"):
        led.settle(res, 0.30)
    spend = led.spend(day)
    assert spend.spent_usd == pytest.approx(0.30)
    assert spend.reserved_usd == 0
    [record] = [r for r in caplog.records if r.levelname == "WARNING"]
    assert "more than reserved" in record.getMessage()


def test_calls_are_blocked_for_the_rest_of_the_day_once_the_cap_is_passed(
    engine: Engine, day: date
) -> None:
    led = ledger(engine, 0.25, day)
    res = led.reserve(0.05)
    assert res is not None
    led.settle(res, 0.30)
    assert led.reserve(0.0) is None
    assert led.reserve(0.000001) is None
    assert led.is_blocked() is True
    other_day = ledger(engine, 0.25, day + timedelta(days=1000))
    assert other_day.reserve(0.01) is not None


def test_rounding_up_to_micro_dollars() -> None:
    assert to_micro(0.0000001) == 1
    assert to_micro(0.25) == 250_000


def test_parallel_reservations_never_exceed_the_cap(engine: Engine, day: date) -> None:
    """40 reservations of $0.02 from 20 threads, released in two simultaneous waves, $0.25 cap."""
    led = ledger(engine, 0.25, day)
    barrier = threading.Barrier(20)

    def worker(_: int) -> bool:
        barrier.wait()
        return led.reserve(0.02) is not None

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(worker, range(40)))
    assert sum(results) == 12  # 12 x $0.02 = $0.24; a 13th would make $0.26
    assert led.spend(day).reserved_usd == pytest.approx(0.24)
    assert led.spend(day).reserved_usd <= 0.25


def test_parallel_llm_calls_stop_at_the_cap(engine: Engine, day: date) -> None:
    """12 checks in parallel, each costing $0.05, with a $0.25 cap: exactly 5 get the AI step."""
    g = guard(engine, 0.25, day)
    masked = mask_text(OFFER).text
    barrier = threading.Barrier(12)

    def worker(_: int) -> str | None:
        barrier.wait()
        outcome = extract_claims(FakeLLM(max_cost=0.05, delay_s=0.05), masked, g)
        return outcome.failure_reason

    with ThreadPoolExecutor(max_workers=12) as pool:
        reasons = list(pool.map(worker, range(12)))
    assert reasons.count(None) == 5
    assert reasons.count("ai_daily_limit") == 7
    spend = g.ledger.spend(day)
    assert spend.spent_usd == pytest.approx(0.25)
    assert spend.reserved_usd == 0
    assert spend.calls == 5


# --- Timeouts, errors and the pause after failures ------------------------------------------


def test_slow_call_times_out_and_keeps_its_full_reservation(engine: Engine, day: date) -> None:
    g = guard(engine, 0.25, day, call_timeout_s=0.1, total_timeout_s=1.0)
    outcome = extract_claims(FakeLLM(max_cost=0.04, delay_s=1.0), "Pay Rs 500 fee.", g)
    assert outcome.partial
    assert outcome.failure_reason == "ai_timeout"
    assert g.ledger.spend(day).spent_usd == pytest.approx(0.04)


def test_provider_error_gives_rules_only(engine: Engine, day: date) -> None:
    g = guard(engine, 0.25, day)
    outcome = extract_claims(FakeLLM("error", max_cost=0.01), "Pay Rs 500 fee.", g)
    assert outcome.failure_reason == "ai_error"


def test_breaker_opens_after_repeated_failures_and_closes_after_the_pause() -> None:
    now = [0.0]
    breaker = CircuitBreaker(failures=3, pause_s=600, clock=lambda: now[0])
    for _ in range(3):
        assert breaker.allow()
        breaker.record_failure()
    assert not breaker.allow()
    now[0] = 599
    assert not breaker.allow()
    now[0] = 600
    assert breaker.allow()


def test_success_resets_the_failure_count() -> None:
    breaker = CircuitBreaker(failures=2, pause_s=600, clock=lambda: 0.0)
    breaker.record_failure()
    breaker.record_success()
    breaker.record_failure()
    assert breaker.allow()


def test_open_breaker_skips_the_call(engine: Engine, day: date) -> None:
    g = guard(engine, 0.25, day)
    for _ in range(g.breaker.failures):
        g.breaker.record_failure()
    client = FakeLLM(max_cost=0.01)
    outcome = extract_claims(client, "Pay Rs 500 fee.", g)
    assert outcome.failure_reason == "ai_paused"
    assert client.calls == 0
    assert g.ledger.spend(day).calls == 0


def test_invalid_output_twice_counts_as_failures(engine: Engine, day: date) -> None:
    g = guard(engine, 0.25, day)
    outcome = extract_claims(FakeLLM("invalid_json", max_cost=0.01), "Pay Rs 500 fee.", g)
    assert outcome.failure_reason == "ai_invalid_output"
    assert g.ledger.spend(day).calls == 2


# --- The report falls back to rules only, with a reason --------------------------------------


@pytest.mark.parametrize(
    ("client_kwargs", "cap", "reason", "wording"),
    [
        ({"max_cost": 0.50}, 0.25, "ai_daily_limit", "Today's limit for AI checks was reached"),
        ({"max_cost": 0.01, "delay_s": 1.0}, 0.25, "ai_timeout", "took too long"),
    ],
)
def test_report_is_rules_only_with_a_reason(
    engine: Engine,
    day: date,
    client_kwargs: dict[str, float],
    cap: float,
    reason: str,
    wording: str,
) -> None:
    g = guard(engine, cap, day, call_timeout_s=0.1, total_timeout_s=1.0)
    report = analyze(mask_text(OFFER).text, FakeLLM(**client_kwargs), guard=g).report  # type: ignore[arg-type]
    assert report.partial
    assert report.partial_reason == reason
    assert report.analysis_mode == "rules_only"
    assert report.level == "high"  # the pattern rules still work
    assert wording in report.could_not_verify[0].reason
