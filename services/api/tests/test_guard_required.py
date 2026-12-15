"""Any LLM client that is not a fake must refuse to run without the spending guard."""

import pytest

from app.llm.base import LLMResult
from app.llm.extract import extract_claims
from app.llm.guard import GuardRequiredError, require_guard


class PretendRealLLM:
    """Stands in for a paid provider; it calls require_guard() like the real adapter does."""

    name = "pretend-real"
    requires_guard = True

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, system: str, user: str) -> LLMResult:
        require_guard()
        self.calls += 1
        return LLMResult(text="{}")

    def max_cost_usd(self, system: str, user: str) -> float:
        return 0.01


def test_extract_claims_refuses_a_real_client_without_a_guard() -> None:
    client = PretendRealLLM()
    with pytest.raises(GuardRequiredError):
        extract_claims(client, "Pay Rs 500 fee.")
    assert client.calls == 0


def test_a_real_client_refuses_direct_calls_outside_the_guard() -> None:
    client = PretendRealLLM()
    with pytest.raises(GuardRequiredError):
        client.complete("system", "user")


def test_evaluations_cannot_skip_the_guard_for_a_real_client() -> None:
    from scripts.run_evals import predict

    row = {
        "id": "x",
        "text": "Pay Rs 500 fee.",
        "label": "scam",
        "language": "en",
        "split": "tuning",
        "expected_rules": [],
    }
    with pytest.raises(GuardRequiredError):
        predict([row], PretendRealLLM())


def test_fake_clients_still_run_without_a_guard() -> None:
    from app.llm.fake import FakeLLM

    assert FakeLLM.requires_guard is False
    assert not extract_claims(FakeLLM(), "Pay Rs 500 fee.").partial
