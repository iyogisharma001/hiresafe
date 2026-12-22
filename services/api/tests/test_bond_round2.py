"""BOND_OR_PENALTY wording found in campus postings, more pay wording, and leaving-early penalties.

All sentences are synthetic, written for these tests.
"""

from typing import Any

import pytest

from app.extraction.evidence import payment_claim_ok
from app.llm.schemas import PaymentClaim
from tests.rules_helpers import report_for
from tests.test_payment_claims import claim, report_with, rules

# --- BOND_OR_PENALTY must fire ----------------------------------------------------------------

BOND = [
    "A two-year service agreement applies after confirmation.",
    "Bond or Service Contract Details: 2 years - 300000",
    "Bond or Service Contract Details: 18 months",
    "The joining bonus is recoverable if you leave within one year.",
    "If you resign within 12 months, you are liable to pay Rs 1,00,000 to the company.",
    # Hinglish
    "Confirmation ke baad do saal ka service agreement lagu hoga.",
    "Bond ya Service Contract: 2 saal - 300000",
    "Ek saal ke andar chhodne par joining bonus wapas karna hoga.",
    "12 mahine ke andar resign kiya to company ko Rs 1,00,000 dene honge.",
    # Hindi
    "पुष्टि के बाद दो साल का सेवा अनुबंध लागू होगा।",
    "बॉन्ड या सेवा अनुबंध: 18 महीने",
    "एक साल के भीतर नौकरी छोड़ने पर जॉइनिंग बोनस वापस करना होगा।",
    "12 महीने के भीतर इस्तीफा देने पर आपको कंपनी को 1,00,000 रुपये देने होंगे।",
]

NO_BOND = [
    "Service Bond\nNo Service Bond",
    "There is no service agreement for full-time hires.",
    "Bond or Service Contract: No",
    "You will analyse bond markets.",
    # Hinglish
    "Service Bond\nKoi service bond nahi",
    "Full-time hires ke liye koi service agreement nahi hai.",
    "Bond ya Service Contract: Nahi",
    "Aap bond markets ka analysis karoge.",
    # Hindi
    "सेवा बॉन्ड\nकोई सेवा बॉन्ड नहीं",
    "पूर्णकालिक कर्मचारियों के लिए कोई सेवा अनुबंध नहीं है।",
    "बॉन्ड या सेवा अनुबंध: नहीं",
    "आप बॉन्ड बाज़ार का विश्लेषण करेंगे।",
]


def notes(text: str) -> set[str]:
    return {n.rule_id for n in report_for(text).info_notes}


@pytest.mark.parametrize("text", BOND)
def test_bond_wording_gives_the_note(text: str) -> None:
    assert "BOND_OR_PENALTY" in notes(text)


@pytest.mark.parametrize("text", NO_BOND)
def test_no_bond_wording_gives_no_note(text: str) -> None:
    assert "BOND_OR_PENALTY" not in notes(text)


# --- Pay wording is never the candidate paying ------------------------------------------------


def candidate_pays(quote: str, amount: int | None) -> PaymentClaim:
    data: dict[str, Any] = {
        "payer": "candidate",
        "receiver": "employer",
        "amount_inr": amount,
        "reason": "payment",
        "stage": "unclear",
        "negated": False,
        "quote": quote,
    }
    return PaymentClaim.model_validate(data)


PAY_WORDING = [
    ("Fixed pay for the first 6 months: 20,000 INR", 20000),
    ("fixed pay increases after 6 months", None),
    ("Insurance (family floater) cover of INR 3 lakhs", 300000),
    # Hinglish
    ("Pehle 6 mahine ke liye fixed pay: 20,000 INR", 20000),
    ("6 mahine ke baad fixed pay badh jayega", None),
    ("Insurance (family floater) ka cover INR 3 lakh tak hai", 300000),
    # Hindi
    ("पहले 6 महीनों के लिए निश्चित वेतन: 20,000 रुपये", 20000),
    ("6 महीने बाद फिक्स्ड पे बढ़ जाएगा", None),
    ("बीमा (फैमिली फ्लोटर) कवर 3 लाख रुपये तक", 300000),
]


@pytest.mark.parametrize(("quote", "amount"), PAY_WORDING)
def test_more_pay_wording_is_never_the_candidate_paying(quote: str, amount: int | None) -> None:
    assert not payment_claim_ok(candidate_pays(quote, amount), quote)


# --- A leaving-early penalty is BOND_OR_PENALTY, not a payment rule ---------------------------

PENALTY = [
    ("If you resign within 12 months, you are liable to pay Rs 1,00,000 to the company.", 100000),
    ("12 mahine ke andar resign kiya to company ko Rs 1,00,000 dene honge.", 100000),
    ("12 महीने के भीतर इस्तीफा देने पर आपको कंपनी को 1,00,000 रुपये देने होंगे।", 100000),
    (
        "Should an employee terminate the service within 18 months of joining, the employee shall"
        " be liable to pay Rs 4,00,000 to the company.",
        400000,
    ),
    ("18 mahine ke andar service terminate ki to company ko Rs 4,00,000 dene honge.", 400000),
    ("18 महीने के भीतर सेवा समाप्त करने पर कंपनी को 4,00,000 रुपये देने होंगे।", 400000),
]


@pytest.mark.parametrize(("text", "amount"), PENALTY)
def test_leaving_early_penalty_is_a_bond_note_not_a_payment(text: str, amount: int) -> None:
    report = report_with(text, [claim(text, amount_inr=amount, reason="penalty")])
    assert not {"POSSIBLE_PAYMENT", "PAY_BEFORE_JOIN"} & rules(report)
    assert "BOND_OR_PENALTY" in {n.rule_id for n in report.info_notes}
    assert report.points == 0


# --- A bond heading with its value on the next line; unticked checkboxes ----------------------

NEXT_LINE_BOND = [
    "Bond or Service Contract Details\n3 years - 5,00,000\nSalary Details",
    "Bond or Service Contract Details\n24 months",
    "Bond or Service Contract Details\nINR 40K for 2 years",
    "Bond ya Service Contract Details\n2 saal - 3,00,000",
    "बॉन्ड या सेवा अनुबंध विवरण\n2 साल - 3,00,000",
]

NEXT_LINE_NO_BOND = [
    "Bond or Service Contract Details\nSalary Details (per annum)",
    "Bond or Service Contract: No \u2610 Yes \u2610\n(If Yes, provide details):",
    "Bond ya Service Contract: Nahi \u2610 Haan \u2610",
    "बॉन्ड या सेवा अनुबंध: नहीं \u2610 हाँ \u2610",
]


@pytest.mark.parametrize("text", NEXT_LINE_BOND)
def test_bond_value_on_the_next_line_gives_the_note(text: str) -> None:
    assert "BOND_OR_PENALTY" in notes(text)


@pytest.mark.parametrize("text", NEXT_LINE_NO_BOND)
def test_heading_without_a_value_or_unticked_boxes_give_no_note(text: str) -> None:
    assert "BOND_OR_PENALTY" not in notes(text)
