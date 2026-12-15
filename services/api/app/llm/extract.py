"""Ask the LLM for claims, validate them, retry once, then verify every claim in code.

With a Guard, every call first reserves its maximum cost against the daily cap, runs under a
timeout, and is skipped while the circuit breaker is open. Any failure gives a rules-only result
with a reason, never a failed check.
"""

import json
import re
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError

from app.extraction.evidence import verify_evidence
from app.llm.base import LLMClient, LLMResult
from app.llm.errors import LLMRateLimitError, LLMTimeoutError
from app.llm.guard import CallTimeout, Guard, GuardRequiredError, call_with_timeout
from app.llm.prompts import EXTRACTION_SYSTEM_PROMPT, build_extraction_prompt
from app.llm.schemas import Extraction

MAX_ATTEMPTS = 2
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")

FailureReason = Literal[
    "ai_invalid_output",
    "ai_daily_limit",
    "ai_timeout",
    "ai_paused",
    "ai_error",
    "ai_rate_limited",
    "ai_refused",
]


@dataclass(frozen=True)
class ExtractionOutcome:
    # None when the model never returned usable output; the report is then rules only.
    extraction: Extraction | None
    attempts: int
    dropped_claims: int
    cost_usd: float
    failure_reason: FailureReason | None = None

    @property
    def partial(self) -> bool:
        return self.extraction is None


def _parse(text: str) -> Extraction:
    return Extraction.model_validate(json.loads(_CODE_FENCE.sub("", text.strip())))


def _call(
    client: LLMClient, prompt: str, guard: Guard | None, deadline: float
) -> tuple[LLMResult | None, FailureReason | None]:
    if guard is None:
        return client.complete(EXTRACTION_SYSTEM_PROMPT, prompt), None
    if not guard.breaker.allow():
        return None, "ai_paused"
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None, "ai_timeout"
    if guard.ledger.is_blocked():
        return None, "ai_daily_limit"
    max_cost = client.max_cost_usd(EXTRACTION_SYSTEM_PROMPT, prompt)
    reservation = guard.ledger.reserve(max_cost)
    if reservation is None:
        return None, "ai_daily_limit"
    try:
        result = call_with_timeout(
            client, EXTRACTION_SYSTEM_PROMPT, prompt, min(guard.call_timeout_s, remaining)
        )
    except (CallTimeout, LLMTimeoutError):
        # The real cost is unknown, so the full reservation stays spent.
        guard.ledger.settle(reservation, max_cost)
        guard.breaker.record_failure()
        return None, "ai_timeout"
    except LLMRateLimitError:
        # A 429 is rejected before the model runs, so nothing was spent.
        guard.ledger.settle(reservation, 0.0)
        guard.breaker.record_failure()
        return None, "ai_rate_limited"
    except Exception:
        guard.ledger.settle(reservation, max_cost)
        guard.breaker.record_failure()
        return None, "ai_error"
    guard.ledger.settle(reservation, result.cost_usd)
    return result, None


def extract_claims(
    client: LLMClient, masked_text: str, guard: Guard | None = None
) -> ExtractionOutcome:
    # Unknown clients are treated as paid: only explicit fakes may run without the guard.
    if guard is None and getattr(client, "requires_guard", True):
        raise GuardRequiredError(f"LLM client {client.name!r} needs the spending guard.")
    prompt = build_extraction_prompt(masked_text)
    deadline = time.monotonic() + (guard.total_timeout_s if guard else float("inf"))
    cost = 0.0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        result, failure = _call(client, prompt, guard, deadline)
        if result is None:
            return ExtractionOutcome(None, attempt, 0, cost, failure)
        cost += result.cost_usd
        if result.stop_reason == "refusal":
            # A refusal would repeat; stop here and use rules only.
            return ExtractionOutcome(None, attempt, 0, cost, "ai_refused")
        try:
            if result.stop_reason == "max_tokens":
                raise ValueError("output was cut off")
            extraction = _parse(result.text)
        except (ValueError, ValidationError):
            if guard:
                guard.breaker.record_failure()
            continue
        if guard:
            guard.breaker.record_success()
        verified, dropped = verify_evidence(extraction, masked_text)
        return ExtractionOutcome(verified, attempt, dropped, cost)
    return ExtractionOutcome(None, MAX_ATTEMPTS, 0, cost, "ai_invalid_output")
