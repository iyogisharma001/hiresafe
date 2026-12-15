"""Provider-neutral LLM interface. Every adapter (fake or real) implements LLMClient."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMResult:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    # Real cost of this call in US dollars (provider prices and the daily cap are in dollars).
    cost_usd: float = 0.0
    # Why generation stopped, when the provider says ("end_turn", "max_tokens", "refusal").
    stop_reason: str | None = None


class LLMClient(Protocol):
    name: str
    # True for every paid provider: it must only run inside the spending guard.
    requires_guard: bool

    def complete(self, system: str, user: str) -> LLMResult:
        """Send one prompt and return the raw text of the reply."""
        ...

    def max_cost_usd(self, system: str, user: str) -> float:
        """The most this call could cost, reserved against the daily cap before it runs."""
        ...
