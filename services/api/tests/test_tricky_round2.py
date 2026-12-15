"""Ten new tricky sentences, written after the payment-direction fix and run once without tuning.

Three were wrong on that first run. #6 and #9 were fixed in the next round (their causes, not the
exact sentences). #4 is handled by POSSIBLE_PAYMENT from a verified LLM claim (decision 39), so the
pattern rules are expected not to fire on it. KNOWN_MISS stays for future known failures.
strict=True makes the suite fail as soon as one of them starts passing, so the mark must then be
removed instead of silently hiding a change.
"""

import pytest

from tests.rules_helpers import fired

KNOWN_MISS = pytest.mark.xfail(strict=True, reason="Known miss from the first run; not fixed yet")

CASES = [
    pytest.param(
        "Kindly transfer Rs 750 towards document verification to the account below.",
        {"PAY_BEFORE_JOIN": True},
        id="1-transfer-for-verification",
    ),
    pytest.param(
        "Your joining bonus of Rs 5,000 will be paid after three months.",
        {"PAY_BEFORE_JOIN": False},
        id="2-joining-bonus",
    ),
    pytest.param(
        "There are no hidden charges; however, a refundable deposit of Rs 3,000 is mandatory.",
        {"PAY_BEFORE_JOIN": True},
        id="3-no-hidden-charges-but-deposit",
    ),
    pytest.param(
        "The training is completely free; you only need to cover Rs 1,200 for the course material.",
        # Decision 39: the pattern rules don't catch this wording, and PAY_BEFORE_JOIN fires only
        # from them. With an LLM claim it becomes POSSIBLE_PAYMENT (Medium): test_payment_claims.
        {"PAY_BEFORE_JOIN": False},
        id="4-free-training-but-cover-cost",
    ),
    pytest.param(
        "We do not ask for any payment, and your stipend is Rs 9,000 per month.",
        {"PAY_BEFORE_JOIN": False},
        id="5-no-payment-and-stipend",
    ),
    pytest.param(
        "Security ke naam pe Rs 1,000 lagega, joining ke baad lauta denge.",
        {"PAY_BEFORE_JOIN": True},
        id="6-hinglish-security-lagega",
    ),
    pytest.param(
        "हम किसी भी प्रकार का शुल्क नहीं लेते, केवल 500 रुपये का प्रोसेसिंग चार्ज देना होगा।",
        {"PAY_BEFORE_JOIN": True},
        id="7-hindi-no-fee-only-processing-charge",
    ),
    pytest.param(
        "Never share your OTP. Our HR will call you to schedule the interview.",
        {"ASKS_SECRET": False, "NO_INTERVIEW": False},
        id="8-warning-and-real-interview",
    ),
    pytest.param(
        "You don't need to attend any interview; just send your Aadhaar and PAN to get the offer.",
        {"NO_INTERVIEW": True, "EARLY_ID_DOCS": True},
        id="9-dont-need-to-attend-interview",
    ),
    pytest.param(
        "OTP share karna zaroori hai warna offer cancel ho jayega.",
        {"ASKS_SECRET": True, "PRESSURE": True},
        id="10-hinglish-otp-zaroori",
    ),
]


@pytest.mark.parametrize(("text", "expected"), CASES)
def test_tricky_round_two(text: str, expected: dict[str, bool]) -> None:
    got = fired(text)
    assert {rule: rule in got for rule in expected} == expected
