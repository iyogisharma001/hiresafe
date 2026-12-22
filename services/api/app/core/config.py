"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    # SQLAlchemy URL using the psycopg 3 driver.
    database_url: str = "postgresql+psycopg://hiresafe:hiresafe@localhost:5435/hiresafe"
    # Comma-separated list of origins allowed to call the API from a browser.
    cors_origins: str = "http://localhost:3000"
    # "fake" (default, no key, no cost) or "anthropic" (Anthropic's Haiku 5.5 model).
    # The real provider needs BOTH LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY.
    # Keep it off until decision 42 is met.
    llm_provider: str = "fake"
    anthropic_api_key: SecretStr | None = None
    llm_max_output_tokens: int = 2_000
    # Daily LLM spending cap in US dollars, and timeouts in seconds (decision 41).
    llm_daily_cap_usd: float = 0.25
    llm_call_timeout_s: float = 10.0
    llm_total_timeout_s: float = 20.0
    llm_breaker_failures: int = 5
    llm_breaker_pause_s: float = 600.0
    # Reports record an expiry date; the cleanup job that enforces it arrives in M2.
    report_retention_days: int = 30
    max_offer_chars: int = 20_000
    min_offer_chars: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def libpq_database_url(self) -> str:
        """Plain libpq URL (no SQLAlchemy driver suffix) for Procrastinate."""
        return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
