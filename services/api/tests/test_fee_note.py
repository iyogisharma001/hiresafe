"""The no-fee-information note: only a real statement about fees may hide it.

"Feel free", "free time", "paid internship" or a stipend "payment" say nothing about a fee the
student pays, so the note must still show. All sentences are synthetic.
"""

import pytest

from app.rules.checks import program_without_fee_info
from tests.rules_helpers import fired, report_for

FEE_NOTE = "This message doesn't say whether there's a fee. Ask before you register."

NOTE_SHOWS = [
    # English (required cases).
    "Join our internship program. Feel free to contact us.",
    "This is a paid internship program with a monthly stipend.",
    "Our training program includes free time for projects.",
    # Hinglish.
    "Hamara internship program hai, koi sawal ho to feel free to call.",
    "Ye paid internship program hai, har mahine stipend milega.",
    "Hamare training program mein projects ke liye free time bhi hai.",
    # Hindi.
    "यह एक सवैतनिक इंटर्नशिप कार्यक्रम है जिसमें हर महीने स्टाइपेंड का भुगतान होगा।",
    "हमारे प्रशिक्षण कार्यक्रम में मुफ्त भोजन और मुफ्त वाई-फाई मिलेगा।",
]

NOTE_HIDDEN_FREE_OR_NO_FEE = [
    "Our training program is free of cost.",
    "There is no fee for this program.",
    "Hamara training program bilkul free hai.",
    "Is program ki koi fees nahi hai.",
    "हमारा प्रशिक्षण कार्यक्रम पूरी तरह निःशुल्क है।",
    "इस कार्यक्रम के लिए कोई शुल्क नहीं है।",
]

NOTE_HIDDEN_FEE_MENTIONED = [
    "Program fee: applicable.",
    "Is program ki fees lagegi.",
    "इस कार्यक्रम के लिए शुल्क लागू है।",
]


@pytest.mark.parametrize("text", NOTE_SHOWS)
def test_note_still_shows_when_free_or_paid_is_not_about_a_fee(text: str) -> None:
    assert program_without_fee_info(text)
    report = report_for(text)
    assert report.fee_note == FEE_NOTE
    assert "We found no warning signs" not in report.summary


@pytest.mark.parametrize("text", NOTE_HIDDEN_FREE_OR_NO_FEE)
def test_note_hidden_when_the_program_says_it_is_free_or_has_no_fee(text: str) -> None:
    assert not program_without_fee_info(text)
    assert report_for(text).fee_note is None


@pytest.mark.parametrize("text", NOTE_HIDDEN_FEE_MENTIONED)
def test_note_hidden_when_fee_mentioned_handles_it(text: str) -> None:
    assert "FEE_MENTIONED" in fired(text)
    assert report_for(text).fee_note is None
