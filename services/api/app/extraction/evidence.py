"""Keep only LLM claims that code can verify against the masked offer text.

Every claim's quote must appear exactly in the text. Payment claims have extra checks: payer and
receiver must differ; an amount must appear inside the quote; a claim without an amount must quote
a clear fee or payment request. Failing claims are dropped and counted, never repaired.
"""

from app.extraction.entities import find_amounts
from app.llm.schemas import Claim, Extraction, PaymentClaim
from app.rules.checks import has_payment_request


def _ok(claim: Claim, text: str) -> bool:
    return bool(claim.quote.strip()) and claim.quote in text


def payment_claim_ok(claim: PaymentClaim, text: str) -> bool:
    if not claim.quote.strip() or claim.quote not in text:
        return False
    if claim.payer != "unclear" and claim.payer == claim.receiver:
        return False
    if claim.amount_inr is not None:
        return any(a.value == claim.amount_inr for a in find_amounts(claim.quote))
    return has_payment_request(claim.quote)


def verify_evidence(extraction: Extraction, masked_text: str) -> tuple[Extraction, int]:
    """Return a copy with unverifiable claims removed, and how many were dropped."""
    dropped = 0
    updates: dict[str, object] = {}
    for name in Extraction.model_fields:
        value = getattr(extraction, name)
        if name == "payments":
            kept_payments = [c for c in value if payment_claim_ok(c, masked_text)]
            dropped += len(value) - len(kept_payments)
            updates[name] = kept_payments
        elif isinstance(value, Claim):
            if not _ok(value, masked_text):
                updates[name] = None
                dropped += 1
        elif isinstance(value, list):
            kept = [claim for claim in value if _ok(claim, masked_text)]
            dropped += len(value) - len(kept)
            updates[name] = kept
    return extraction.model_copy(update=updates), dropped
