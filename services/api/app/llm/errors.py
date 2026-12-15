"""Provider-neutral errors raised by LLM adapters.

Adapters raise these with short, fixed messages and `from None`, so no prompt, offer text,
response or key can reach a log through an exception or its traceback chain.
"""


class LLMTimeoutError(Exception):
    """The provider did not answer in time. Its cost is unknown."""


class LLMRateLimitError(Exception):
    """The provider rejected the request before running the model (HTTP 429)."""


class LLMProviderError(Exception):
    """Any other provider failure (5xx, auth, bad request, network)."""
