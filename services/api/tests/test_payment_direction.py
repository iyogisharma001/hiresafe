"""Who pays whom: PAY_BEFORE_JOIN must catch candidate-pays requests and ignore employer-pays text.

Each case runs through the real masking, rules and scoring.
"""

import pytest

from tests.rules_helpers import fired, report_for

MUST_FIRE_HIGH = {
    "en": [
        "Pay Rs 1,999 registration fee to start earning Rs 45,000 per week.",
        "Pay Rs 1,999 for registration and get a free laptop.",
        "Pay a deposit of Rs 2,000 which will be returned with your first salary.",
        "Registration fee of Rs 1,500 will be reimbursed after joining.",
        "Please pay Rs 999 registration fee if you want to confirm your seat.",
    ],
    "hinglish": [
        "Rs 1,999 registration fee bharo aur har hafte Rs 45,000 kamao.",
        "Registration ke liye Rs 1,999 pay karo aur free laptop pao.",
        "Rs 2,000 deposit jama karo, pehli salary ke saath wapas mil jayega.",
        "Rs 1,500 registration fee joining ke baad reimburse ho jayegi.",
        "Agar seat confirm karni hai to Rs 999 registration fee bharo.",
    ],
    "hi": [
        "1,999 रुपये रजिस्ट्रेशन फीस भरें और हर हफ्ते 45,000 रुपये कमाएं।",
        "रजिस्ट्रेशन के लिए 1,999 रुपये का भुगतान करें और मुफ्त लैपटॉप पाएं।",
        "2,000 रुपये की जमा राशि जमा करें, जो पहली सैलरी के साथ लौटा दी जाएगी।",
        "1,500 रुपये की रजिस्ट्रेशन फीस जॉइनिंग के बाद वापस कर दी जाएगी।",
        "अगर आप अपनी सीट पक्की करना चाहते हैं तो 999 रुपये रजिस्ट्रेशन फीस जमा करें।",
    ],
}

MUST_NOT_FIRE = {
    "en": [
        "Monthly payment of Rs 15,000 will be credited to your bank account.",
        "You will receive a payment of Rs 12,000 per month.",
        "Registration on our careers portal is required.",
        "Please deposit your documents at the HR desk on joining day.",
    ],
    "hinglish": [
        "Har mahine Rs 15,000 ki payment aapke bank account me credit hogi.",
        "Aapko har mahine Rs 12,000 ki payment milegi.",
        "Hamare careers portal pe registration zaroori hai.",
        "Joining ke din apne documents HR desk pe jama karein.",
    ],
    "hi": [
        "हर महीने 15,000 रुपये का भुगतान आपके बैंक खाते में जमा किया जाएगा।",
        "आपको हर महीने 12,000 रुपये का भुगतान मिलेगा।",
        "हमारे करियर पोर्टल पर रजिस्ट्रेशन ज़रूरी है।",
        "जॉइनिंग के दिन अपने दस्तावेज़ HR डेस्क पर जमा करें।",
    ],
}


def _cases(table: dict[str, list[str]]) -> list[tuple[str, str]]:
    return [(lang, text) for lang, texts in table.items() for text in texts]


@pytest.mark.parametrize(("language", "text"), _cases(MUST_FIRE_HIGH))
def test_candidate_pays_fires_and_is_high(language: str, text: str) -> None:
    report = report_for(text)
    assert "PAY_BEFORE_JOIN" in {r.rule_id for r in report.reasons}
    assert report.level == "high"


@pytest.mark.parametrize(("language", "text"), _cases(MUST_NOT_FIRE))
def test_employer_pays_or_no_money_does_not_fire(language: str, text: str) -> None:
    assert "PAY_BEFORE_JOIN" not in fired(text)
