"""Keep only LLM claims whose quote appears exactly in the masked offer text."""

from app.llm.schemas import Claim, Extraction


def _ok(claim: Claim, text: str) -> bool:
    return bool(claim.quote.strip()) and claim.quote in text


def verify_evidence(extraction: Extraction, masked_text: str) -> tuple[Extraction, int]:
    """Return a copy with unverifiable claims removed, and how many were dropped."""
    dropped = 0
    updates: dict[str, object] = {}
    for name in Extraction.model_fields:
        value = getattr(extraction, name)
        if isinstance(value, Claim):
            if not _ok(value, masked_text):
                updates[name] = None
                dropped += 1
        elif isinstance(value, list):
            kept = [claim for claim in value if _ok(claim, masked_text)]
            dropped += len(value) - len(kept)
            updates[name] = kept
    return extraction.model_copy(update=updates), dropped
