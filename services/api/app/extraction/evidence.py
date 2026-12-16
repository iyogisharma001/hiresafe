"""Keep only LLM claims that code can verify against the masked offer text.

Every claim's quote must appear exactly in the text. Payment claims have extra checks: payer and
receiver must differ; an amount must appear inside the quote; a claim without an amount must quote
a clear fee or payment request; and pay, stipend, CTC, bonus or insurance cover is never accepted as
the candidate paying. Failing claims are dropped and counted, never repaired.
"""

import re

from app.extraction.entities import find_amounts
from app.llm.schemas import Claim, Extraction, PaymentClaim
from app.rules.checks import has_payment_request


def _ok(claim: Claim, text: str) -> bool:
    return bool(claim.quote.strip()) and claim.quote in text


# Money the employer pays or provides: never the candidate paying, whatever a model claims.
_COMPENSATION = re.compile(
    r"(?i)\b(?:fixed pay|variable pay|base pay|gross pay|net pay|take[- ]home|in[- ]hand|ctc|"
    r"cost to company|stipends?|salary|salaries|wages?|package|bonus(?:es)?|incentives?|"
    r"allowances?|lpa|per annum|insurance|health cover|medical cover|gratuity|provident fund|"
    r"reimburs\w*)\b|वेतन|स्टाइपेंड|सैलरी|पैकेज|बोनस|बीमा"
)


# A fee word between the pay word and the amount means the amount is a fee after all.
_FEE_AFTER_PAY = re.compile(
    r"(?i)\b(?:fees?|deposit|charges?|registration|kit|course|training cost)\b|शुल्क|फीस|जमा"
)
_CLAUSE_BREAK = re.compile(r"[.;!?।]")


def _amount_is_compensation(quote: str, start: int, end: int) -> bool:
    before = " ".join(quote[:start].split()[-4:])
    after = " ".join(quote[end:].split()[:3])
    if _COMPENSATION.search(before) or _COMPENSATION.search(after):
        return True
    # "Fixed pay for the first 6 months: 20,000 INR", "Insurance (family floater) cover of
    # INR 3 lakhs": a pay word earlier in the same clause, with no fee word after it.
    clause = _CLAUSE_BREAK.split(quote[:start])[-1]
    pay_words = list(_COMPENSATION.finditer(clause))
    return bool(pay_words) and not _FEE_AFTER_PAY.search(clause[pay_words[-1].end() :])


def payment_claim_ok(claim: PaymentClaim, text: str) -> bool:
    if not claim.quote.strip() or claim.quote not in text:
        return False
    if claim.payer != "unclear" and claim.payer == claim.receiver:
        return False
    candidate_pays = claim.payer == "candidate"
    if candidate_pays and _COMPENSATION.search(claim.reason):
        return False
    if claim.amount_inr is not None:
        matches = [a for a in find_amounts(claim.quote) if a.value == claim.amount_inr]
        if candidate_pays:
            matches = [
                a for a in matches if not _amount_is_compensation(claim.quote, a.start, a.end)
            ]
        return bool(matches)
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
