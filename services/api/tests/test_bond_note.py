"""BOND_OR_PENALTY: an information note with 0 points. It never changes the level.

All sentences are synthetic.
"""

import pytest

from tests.rules_helpers import report_for

BOND_NOTE = (
    "This offer has a bond or repayment condition. Check the amount and duration before accepting."
)

BOND = [
    "You must sign a service bond of 2 years.",
    "Candidates who leave within 18 months will have to repay the training cost of Rs 1,50,000.",
    "A penalty of Rs 50,000 applies if you resign during the bond period.",
    "The joining bonus will be recovered if you leave within one year.",
    "2 saal ka bond sign karna hoga.",
    "1 saal se pehle chhodne par training ka kharcha wapas dena hoga.",
    "आपको दो साल का बॉन्ड भरना होगा।",
    "एक साल से पहले नौकरी छोड़ने पर प्रशिक्षण का खर्च लौटाना होगा।",
]

NO_BOND = [
    "No service bond.",
    "There is no bond or penalty for leaving early.",
    "Koi bond nahi hai.",
    "कोई बॉन्ड नहीं है।",
    "Build strong bonds with your team during the internship.",
    "Following your interview, we are glad to offer you a data analyst internship.",
]


@pytest.mark.parametrize("text", BOND)
def test_bond_or_repayment_gives_a_note_with_no_points(text: str) -> None:
    report = report_for(text)
    notes = {n.rule_id: n for n in report.info_notes}
    assert "BOND_OR_PENALTY" in notes
    assert notes["BOND_OR_PENALTY"].title == BOND_NOTE
    assert notes["BOND_OR_PENALTY"].points == 0
    assert notes["BOND_OR_PENALTY"].evidence
    assert "BOND_OR_PENALTY" not in {r.rule_id for r in report.reasons}


@pytest.mark.parametrize("text", NO_BOND)
def test_no_bond_gives_no_note(text: str) -> None:
    assert "BOND_OR_PENALTY" not in {n.rule_id for n in report_for(text).info_notes}


def test_the_note_never_changes_level_points_or_summary() -> None:
    plain = "Following your interview, we are glad to offer you a data analyst internship."
    with_bond = plain + " You must sign a service bond of 2 years."
    a, b = report_for(plain), report_for(with_bond)
    assert (b.level, b.points) == (a.level, a.points) == ("not_enough_information", 0)
    assert b.summary == a.summary
    assert b.reasons == []
