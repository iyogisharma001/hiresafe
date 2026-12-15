"""Provider prices in US dollars per million tokens, with the date they were checked.

Source: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-12-15).
Update the date whenever a price changes.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Prices:
    model: str
    checked: str
    input_per_mtok: float
    output_per_mtok: float
    cache_read_per_mtok: float
    cache_write_5m_per_mtok: float
    # Above this many input tokens a different (higher) price applies; we never send that much.
    max_input_tokens_at_this_price: int

    def cost_usd(
        self,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> float:
        return (
            input_tokens * self.input_per_mtok
            + output_tokens * self.output_per_mtok
            + cache_read_tokens * self.cache_read_per_mtok
            + cache_write_tokens * self.cache_write_5m_per_mtok
        ) / 1_000_000


CLAUDE_HAIKU_5_5 = Prices(
    model="claude-haiku-5-5",
    checked="2026-12-15",
    input_per_mtok=0.10,
    output_per_mtok=0.50,
    cache_read_per_mtok=0.01,
    cache_write_5m_per_mtok=0.125,
    max_input_tokens_at_this_price=100_000,
)
