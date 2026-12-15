"""Provider-neutral LLM interface. Every adapter (fake or real) implements LLMClient."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMResult:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    # Estimated cost of this call in Indian rupees.
    cost_inr: float = 0.0


class LLMClient(Protocol):
    name: str

    def complete(self, system: str, user: str) -> LLMResult:
        """Send one prompt and return the raw text of the reply."""
        ...
