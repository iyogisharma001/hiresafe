"""Round 3 of PAY_BEFORE_JOIN: fee labels, "payment of", "must be paid", and the employer as payer.

Each case runs through the real masking and rules; must-fire cases also check the level is High.
"""

import pytest

from tests.rules_helpers import fired, report_for

MUST_FIRE = {
    "en": [
        "Registration fee: Rs 999 only.",
        "Registration Fee: Rs. 1,499",
        "Registration Fee -\nRs 1,499",
        "Complete the payment of Rs 1,499 to receive your offer letter.",
        "Rs 2,000 must be paid today to confirm your seat.",
        "Do not worry the Rs 1,500 fee is fully refundable.",
    ],
    "hinglish": [
        "Registration fees: sirf Rs 999.",
        "Registration fees sirf Rs 499 hai.",
        "Offer letter ke liye Rs 1,499 ki payment complete karo.",
        "Seat confirm karne ke liye aaj Rs 2,000 dene honge.",
        "Chinta mat karo Rs 1,500 ki fees puri refundable hai.",
        "Training kit ke Rs 1,200 lagenge.",
    ],
    "hi": [
        "रजिस्ट्रेशन फीस: केवल 999 रुपये।",
        "पंजीकरण शुल्क - 1,499 रुपये",
        "रजिस्ट्रेशन फीस सिर्फ 499 रुपये है।",
        "ऑफर लेटर पाने के लिए 1,499 रुपये का भुगतान पूरा करें।",
        "सीट पक्की करने के लिए आज 2,000 रुपये देने होंगे।",
        "चिंता मत कीजिए 1,500 रुपये की फीस पूरी तरह रिफंडेबल है।",
        "सिक्योरिटी के नाम पर 1,000 रुपये लगेंगे, जॉइनिंग के बाद लौटा देंगे।",
    ],
}

MUST_NOT_FIRE = {
    "en": [
        "The company will deposit Rs 15,000 in your bank account every month.",
        "We are happy to pay Rs 20,000 per month for this role.",
        "We will deposit your stipend of Rs 15,000 by the 5th.",
        "Registration fee: none.",
        "Registration fee: Rs 0.",
    ],
    "hinglish": [
        "Company har mahine aapke bank account me Rs 15,000 deposit karegi.",
        "Hum is role ke liye har mahine Rs 20,000 pay karenge.",
        "Hum aapka Rs 15,000 stipend 5 tarikh tak deposit kar denge.",
        "Registration fees: koi nahi.",
        "Registration fees: Rs 0.",
    ],
    "hi": [
        "कंपनी हर महीने आपके बैंक खाते में 15,000 रुपये जमा करेगी।",
        "हम इस पद के लिए हर महीने 20,000 रुपये का भुगतान करेंगे।",
        "हम 5 तारीख तक आपका 15,000 रुपये का स्टाइपेंड जमा कर देंगे।",
        "रजिस्ट्रेशन शुल्क: कोई नहीं।",
        "रजिस्ट्रेशन शुल्क: 0 रुपये।",
    ],
}


def _cases(table: dict[str, list[str]]) -> list[tuple[str, str]]:
    return [(lang, text) for lang, texts in table.items() for text in texts]


@pytest.mark.parametrize(("language", "text"), _cases(MUST_FIRE))
def test_candidate_payment_fires_high(language: str, text: str) -> None:
    report = report_for(text)
    assert "PAY_BEFORE_JOIN" in {r.rule_id for r in report.reasons}
    assert report.level == "high"


@pytest.mark.parametrize(("language", "text"), _cases(MUST_NOT_FIRE))
def test_employer_payment_or_no_fee_does_not_fire(language: str, text: str) -> None:
    assert "PAY_BEFORE_JOIN" not in fired(text)


NO_INTERVIEW_CASES = [
    ("hinglish", "Aapko koi interview dene ki zarurat nahi, bas apna Aadhaar aur PAN bhejo."),
    ("hi", "आपको कोई इंटरव्यू देने की ज़रूरत नहीं है, बस अपना आधार और पैन भेजें।"),
    ("en", "There is no need to appear for an interview; send your documents today."),
]


@pytest.mark.parametrize(("language", "text"), NO_INTERVIEW_CASES)
def test_no_need_to_attend_interview_fires(language: str, text: str) -> None:
    assert "NO_INTERVIEW" in fired(text)
