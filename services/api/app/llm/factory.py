"""Choose the LLM adapter from settings. The fake is the default; a real one needs two settings."""

from app.core.config import Settings
from app.llm.base import LLMClient
from app.llm.fake import FakeLLM


def get_llm_client(settings: Settings) -> LLMClient:
    if settings.llm_provider == "fake":
        return FakeLLM()
    if settings.llm_provider == "anthropic":
        if settings.anthropic_api_key is None or not settings.anthropic_api_key.get_secret_value():
            raise ValueError("LLM_PROVIDER=anthropic also needs ANTHROPIC_API_KEY.")
        from app.llm.anthropic_adapter import AnthropicHaikuLLM

        return AnthropicHaikuLLM(
            settings.anthropic_api_key.get_secret_value(),
            timeout_s=settings.llm_call_timeout_s,
            max_output_tokens=settings.llm_max_output_tokens,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider!r}")
