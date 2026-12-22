"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache
from ipaddress import IPv4Network, IPv6Network, ip_network

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    # SQLAlchemy URL using the psycopg 3 driver.
    database_url: str = "postgresql+psycopg://hiresafe:hiresafe@127.0.0.1:5435/hiresafe"
    # Comma-separated list of origins allowed to call the API from a browser.
    cors_origins: str = "http://localhost:3000"
    # "fake" (default, no key, no cost) or "anthropic" (Anthropic Haiku 5.5). The real provider needs
    # BOTH LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY. Keep it off until decision 42 is met.
    llm_provider: str = "fake"
    anthropic_api_key: SecretStr | None = None
    llm_max_output_tokens: int = 2_000
    # Daily LLM spending cap in US dollars, and timeouts in seconds (decision 41).
    llm_daily_cap_usd: float = 0.25
    llm_call_timeout_s: float = 10.0
    llm_total_timeout_s: float = 20.0
    llm_breaker_failures: int = 5
    llm_breaker_pause_s: float = 600.0
    # Run the job worker, with its periodic tasks, inside the API process (decision 78).
    run_worker_in_api: bool = False
    # The hourly retention task deletes reports this many days after they were made.
    report_retention_days: int = 30
    # Rate limits (decision 75). Per IP unless the name says "site".
    rate_limit_checks_per_hour: int = 20
    rate_limit_checks_per_day: int = 60
    rate_limit_site_checks_per_day: int = 500
    rate_limit_feedback_per_hour: int = 20
    rate_limit_deletes_per_hour: int = 30
    rate_limit_reads_per_minute: int = 240
    # Key for hashing client IPs. Production needs its own long random value.
    rate_limit_secret: SecretStr = SecretStr("development-only")
    # The one header the hosting proxy sets with the visitor's IP ("X-Real-IP" on Railway), and the
    # comma-separated networks that proxy connects from. The header is ignored for anyone else.
    client_ip_header: str = ""
    trusted_proxy_cidrs: str = ""
    max_offer_chars: int = 20_000
    min_offer_chars: int = 20

    @field_validator("client_ip_header")
    @classmethod
    def _header_clients_cannot_extend(cls, value: str) -> str:
        if value.strip().lower() in {"x-forwarded-for", "forwarded"}:
            raise ValueError("CLIENT_IP_HEADER must be a header the proxy overwrites, not a list.")
        return value.strip()

    @field_validator("trusted_proxy_cidrs")
    @classmethod
    def _valid_networks(cls, value: str) -> str:
        for part in filter(None, (p.strip() for p in value.split(","))):
            if ip_network(part).prefixlen == 0:
                raise ValueError("TRUSTED_PROXY_CIDRS must not cover the whole internet.")
        return value

    @property
    def trusted_proxy_networks(self) -> list[IPv4Network | IPv6Network]:
        parts = (part.strip() for part in self.trusted_proxy_cidrs.split(","))
        return [ip_network(part) for part in parts if part]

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
