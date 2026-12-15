"""Claude Haiku 5.5 adapter. Off by default; see app.llm.factory for how it is switched on.

- Runs only inside the spending guard (require_guard), so every attempt is reserved against the
  daily cap. The SDK's own retries are off for the same reason, and its timeout matches ours.
- Uses structured outputs (a JSON schema) so the reply is JSON; Pydantic still validates it.
- Never logs the key, prompt, offer text or response. SDK and HTTP loggers are held at WARNING.
"""

import logging
from typing import Any

import anthropic

from app.llm.base import LLMResult
from app.llm.errors import LLMProviderError, LLMRateLimitError, LLMTimeoutError
from app.llm.guard import require_guard
from app.llm.prices import CLAUDE_HAIKU_5_5, Prices
from app.llm.schemas import Extraction

# The SDK logs full request options (including the prompt) at DEBUG; never let that through.
for _name in ("anthropic", "httpx", "httpx2", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

# Message framing and the structured-output instructions the API adds. Generous on purpose.
_OVERHEAD_TOKENS = 1_024
_UNSUPPORTED_SCHEMA_KEYS = {
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "minItems",
    "maxItems",
    "default",
    "title",
}


def _strict(node: Any) -> Any:
    """Make a Pydantic JSON schema acceptable to structured outputs.

    Removes constraints the API does not support (our Pydantic model re-checks them) and closes
    every object with additionalProperties: false.
    """
    if isinstance(node, dict):
        out = {k: _strict(v) for k, v in node.items() if k not in _UNSUPPORTED_SCHEMA_KEYS}
        if out.get("type") == "object":
            out["additionalProperties"] = False
        return out
    if isinstance(node, list):
        return [_strict(v) for v in node]
    return node


OUTPUT_SCHEMA: dict[str, Any] = _strict(Extraction.model_json_schema())


def max_input_tokens(*texts: str) -> int:
    """A safe upper bound: at most one token per UTF-8 byte, plus fixed overhead.

    Hindi in Devanagari takes 3 bytes per character, so this also covers text that tokenizes
    poorly. The schema is sent with every request, so it is counted too.
    """
    schema_bytes = len(str(OUTPUT_SCHEMA).encode("utf-8"))
    return sum(len(t.encode("utf-8")) for t in texts) + schema_bytes + _OVERHEAD_TOKENS


class ClaudeHaikuLLM:
    name = "anthropic"
    requires_guard = True

    def __init__(
        self,
        api_key: str,
        *,
        timeout_s: float,
        max_output_tokens: int = 2_000,
        prices: Prices = CLAUDE_HAIKU_5_5,
        http_client: anthropic.DefaultHttpxClient | None = None,
    ) -> None:
        self.prices = prices
        self.max_output_tokens = max_output_tokens
        # max_retries=0: every attempt must pass through the spending cap.
        self._client = anthropic.Anthropic(
            api_key=api_key,
            max_retries=0,
            timeout=timeout_s,
            http_client=http_client,
        )

    def __repr__(self) -> str:  # never show the key
        return f"ClaudeHaikuLLM(model={self.prices.model!r})"

    def max_cost_usd(self, system: str, user: str) -> float:
        tokens = max_input_tokens(system, user)
        if tokens > self.prices.max_input_tokens_at_this_price:
            raise ValueError("Input too long for the configured price tier.")
        return self.prices.cost_usd(tokens, self.max_output_tokens)

    def complete(self, system: str, user: str) -> LLMResult:
        require_guard()
        try:
            response = self._client.messages.create(
                model=self.prices.model,
                max_tokens=self.max_output_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                # Extraction is simple: no thinking tokens, low effort.
                thinking={"type": "disabled"},
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
                },
            )
        except anthropic.APITimeoutError:
            raise LLMTimeoutError("provider timeout") from None
        except anthropic.RateLimitError:
            raise LLMRateLimitError("provider rate limit") from None
        except anthropic.APIStatusError as exc:
            raise LLMProviderError(f"provider error {exc.status_code}") from None
        except anthropic.APIError:
            raise LLMProviderError("provider error") from None
        usage = response.usage
        cost = self.prices.cost_usd(
            usage.input_tokens or 0,
            usage.output_tokens or 0,
            getattr(usage, "cache_read_input_tokens", 0) or 0,
            getattr(usage, "cache_creation_input_tokens", 0) or 0,
        )
        text = next((b.text for b in response.content if b.type == "text"), "")
        return LLMResult(
            text=text,
            input_tokens=usage.input_tokens or 0,
            output_tokens=usage.output_tokens or 0,
            cost_usd=cost,
            stop_reason=response.stop_reason,
        )
