"""Pay, stipend, CTC and insurance cover are never accepted as the candidate paying.

A real LLM could make the same mistake the fake made on campus postings; code must reject it.
"""

from typing import Any

import pytest

from app.extraction.evidence import payment_claim_ok
from app.llm.schemas import PaymentClaim


def candidate_pays(quote: str, amount: int | None, reason: str = "payment") -> PaymentClaim:
    data: dict[str, Any] = {
        "payer": "candidate",
        "receiver": "employer",
        "amount_inr": amount,
        "reason": reason,
        "stage": "unclear",
        "negated": False,
        "quote": quote,
    }
    return PaymentClaim.model_validate(data)


REJECT = [
    ("Fixed pay: Rs 4,50,000 per annum.", 450000, "pay"),
    ("Variable pay of Rs 50,000 based on performance.", 50000, "pay"),
    ("CTC: Rs 6,00,000 for the first year.", 600000, "ctc"),
    ("Stipend Rs 15,000 per month during the internship.", 15000, "stipend"),
    ("Insurance cover of Rs 5,00,000 for you and your family.", 500000, "cover"),
    ("Salary Rs 30,000 per month after confirmation.", 30000, "salary"),
    ("Joining bonus of Rs 25,000 in the first month.", 25000, "bonus"),
    ("Fixed pay Rs 35,000 per month hai, variable alag se.", 35000, "pay"),
    ("वेतन 25,000 रुपये प्रति माह होगा।", 25000, "वेतन"),
    ("Health insurance cover of Rs 3,00,000 is provided.", 300000, "insurance"),
]

KEEP = [
    ("Pay Rs 999 registration fee to confirm your seat.", 999, "fee"),
    ("You only need to cover Rs 1,200 for the course material.", 1200, "cover"),
    ("Training kit ke liye 1,200 rupay jama karo.", 1200, "kit"),
    ("Pay the registration fee to continue.", None, "fee"),
]


@pytest.mark.parametrize(("quote", "amount", "reason"), REJECT)
def test_pay_words_are_never_the_candidate_paying(quote: str, amount: int, reason: str) -> None:
    assert not payment_claim_ok(candidate_pays(quote, amount, reason), quote)


@pytest.mark.parametrize(("quote", "amount", "reason"), KEEP)
def test_real_candidate_payments_are_still_accepted(
    quote: str, amount: int | None, reason: str
) -> None:
    assert payment_claim_ok(candidate_pays(quote, amount, reason), quote)


def test_employer_paying_a_stipend_is_still_a_valid_claim() -> None:
    quote = "Stipend Rs 15,000 per month during the internship."
    claim = PaymentClaim.model_validate(
        {
            "payer": "employer",
            "receiver": "candidate",
            "amount_inr": 15000,
            "reason": "stipend",
            "stage": "unclear",
            "negated": False,
            "quote": quote,
        }
    )
    assert payment_claim_ok(claim, quote)
