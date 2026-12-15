"""Choose the LLM adapter from settings."""

from app.core.config import Settings
from app.llm.base import LLMClient
from app.llm.fake import FakeLLM


def get_llm_client(settings: Settings) -> LLMClient:
    if settings.llm_provider == "fake":
        return FakeLLM()
    # The real provider is chosen after the full flow works (see docs/DECISIONS.md).
    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider!r}")
