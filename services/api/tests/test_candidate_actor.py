"""The scam rules fire only when the candidate is asked to act.

Customers, users, clients or the product being built doing something is ordinary job content.
All sentences are synthetic; English, Hinglish and Hindi.
"""

import pytest

from app.rules.config import load_ruleset
from tests.rules_helpers import report_for

CRITICAL = {r for r, c in load_ruleset().rules.items() if c.severity == "critical"}

NO_CRITICAL = [
    # English (required cases).
    "We pay above entry level and help you upgrade your skills.",
    "Content writer: write reviews of new gadgets for our blog, Rs 500 per post.",
    "Build the checkout flow that lets customers buy phones and laptops from our website.",
    "You will support customers who order devices from our store.",
    "Build a sign-up form where users enter a password and verify their email.",
    "Create test cases for the OTP page where users enter a PIN.",
    # Hinglish.
    "Hum market se zyada pay karte hain aur aapki skills upgrade karne mein madad karte hain.",
    "Content writer: hamare blog ke liye gadgets ke review likho, Rs 500 per post.",
    "Aisa checkout flow banao jisme customers website se phone aur laptop kharid sakein.",
    "Aap un customers ki madad karenge jo hamare store se devices order karte hain.",
    "Ek sign-up form banao jisme users password enter karke email verify karein.",
    "OTP page ke test cases likho jahan users PIN enter karte hain.",
    # Hindi.
    "हम अच्छा वेतन देते हैं और आपके कौशल को अपग्रेड करने में मदद करते हैं।",
    "कंटेंट राइटर: हमारे ब्लॉग के लिए नए गैजेट्स के रिव्यू लिखें, हर पोस्ट के 500 रुपये।",
    "ऐसा चेकआउट फ्लो बनाएं जिससे ग्राहक हमारी वेबसाइट से फोन और लैपटॉप खरीद सकें।",
    "आप उन ग्राहकों की मदद करेंगे जो हमारे स्टोर से डिवाइस ऑर्डर करते हैं।",
    "एक साइन-अप फ़ॉर्म बनाएं जिसमें उपयोगकर्ता पासवर्ड दर्ज करें और ईमेल सत्यापित करें।",
    "OTP पेज के लिए टेस्ट केस बनाएं जहां उपयोगकर्ता PIN दर्ज करते हैं।",
]

REFUND_STILL_BUYING = [
    "Buy the laptop from our vendor and we will give you a full refund.",
    "Laptop hamare vendor se kharido, hum aapko poora refund denge.",
    "लैपटॉप हमारे विक्रेता से खरीदें, हम आपको पूरा रिफंड देंगे।",
]


@pytest.mark.parametrize("text", NO_CRITICAL)
def test_customers_users_or_the_product_acting_is_not_a_scam_signal(text: str) -> None:
    report = report_for(text)
    critical = {r.rule_id for r in report.reasons} & CRITICAL
    assert critical == set()
    assert report.level != "high"


@pytest.mark.parametrize("text", REFUND_STILL_BUYING)
def test_a_refund_promise_does_not_cancel_buy_equipment(text: str) -> None:
    report = report_for(text)
    assert "BUY_EQUIPMENT" in {r.rule_id for r in report.reasons}
    assert report.level == "high"
