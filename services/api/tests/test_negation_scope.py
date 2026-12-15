"""Negation and warnings must apply to the request itself, not to words elsewhere in the clause.

Covers ASKS_SECRET, NO_INTERVIEW and EARLY_ID_DOCS in English, Hinglish and Hindi.
"""

import pytest

from tests.rules_helpers import fired

CASES: list[tuple[str, str, bool]] = [
    # ASKS_SECRET: "if", "free" or "salary" elsewhere must not cancel the request.
    ("ASKS_SECRET", "Share your OTP if you want to get the job.", True),
    ("ASKS_SECRET", "Send your UPI PIN to receive a free laptop.", True),
    ("ASKS_SECRET", "Share the OTP to get your first salary credited.", True),
    ("ASKS_SECRET", "Job chahiye to apna OTP bhejo.", True),
    ("ASKS_SECRET", "Free laptop ke liye apna UPI PIN batao.", True),
    ("ASKS_SECRET", "अगर नौकरी चाहिए तो अपना OTP भेजें।", True),
    ("ASKS_SECRET", "मुफ्त लैपटॉप के लिए अपना UPI PIN बताएं।", True),
    # ASKS_SECRET: warnings and negated requests.
    ("ASKS_SECRET", "If anyone asks for your OTP, report it to us.", False),
    ("ASKS_SECRET", "Agar koi aapka OTP maange to humein report karein.", False),
    ("ASKS_SECRET", "यदि कोई आपसे OTP मांगे तो हमें सूचित करें।", False),
    ("ASKS_SECRET", "OTP kisi ko mat bhejo.", False),
    ("ASKS_SECRET", "OTP मत भेजें।", False),
    # NO_INTERVIEW: negated or warning sentences must not fire.
    ("NO_INTERVIEW", "We never select anyone without an interview.", False),
    ("NO_INTERVIEW", "No one is hired without an interview at our company.", False),
    ("NO_INTERVIEW", "Beware of messages that say you are selected without an interview.", False),
    ("NO_INTERVIEW", "Hum bina interview ke kisi ko select nahi karte.", False),
    ("NO_INTERVIEW", "हम बिना इंटरव्यू के किसी का चयन नहीं करते।", False),
    # NO_INTERVIEW: a negation in another clause does not cancel it.
    (
        "NO_INTERVIEW",
        "You are selected without an interview, so there is no need to prepare.",
        True,
    ),
    ("NO_INTERVIEW", "Aapka selection bina interview ke ho gaya hai, koi tension nahi.", True),
    # EARLY_ID_DOCS: "if", "free" or "salary" elsewhere must not cancel the request.
    ("EARLY_ID_DOCS", "Send your Aadhaar and PAN if you want the offer letter.", True),
    ("EARLY_ID_DOCS", "Send your Aadhaar card for free registration.", True),
    ("EARLY_ID_DOCS", "Share your bank details to receive your salary advance.", True),
    ("EARLY_ID_DOCS", "Offer letter chahiye to Aadhaar aur PAN bhejo.", True),
    ("EARLY_ID_DOCS", "Free registration ke liye apna Aadhaar bhejo.", True),
    ("EARLY_ID_DOCS", "अगर ऑफर लेटर चाहिए तो अपना आधार और पैन भेजें।", True),
    # EARLY_ID_DOCS: warnings and negated requests.
    ("EARLY_ID_DOCS", "If anyone asks for your Aadhaar before an offer, report it to us.", False),
    ("EARLY_ID_DOCS", "Aadhaar kisi ko mat bhejo jab tak offer letter na mile.", False),
    ("EARLY_ID_DOCS", "अपना आधार किसी को न भेजें।", False),
]


@pytest.mark.parametrize(("rule", "text", "should_fire"), CASES)
def test_negation_and_warnings_are_scoped(rule: str, text: str, should_fire: bool) -> None:
    result = fired(text)
    assert (rule in result) is should_fire, f"{rule} expected={should_fire} got={sorted(result)}"
