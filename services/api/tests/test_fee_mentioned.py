"""FEE_MENTIONED, the "no fee information" note, and PRESSURE on things the sender promises.

All sentences are synthetic and written for these tests.
"""

import pytest

from tests.rules_helpers import fired, report_for

FEE_TITLE = "This program charges a fee but doesn't say how much. Ask before you register."
FEE_NOTE = "This message doesn't say whether there's a fee. Ask before you register."

MUST_FIRE = [
    "Course Fee: Applicable as per the selected track.",
    "Training Charges - payable",
    "A small registration fee will apply for the first module.",
    "A nominal joining fee applies to all participants.",
    "Fees become payable once you pre-register on the portal.",
    "Fee structure applicable; details are shared after the form.",
    "Please check the applicable training fees before you apply.",
    "Use code SAVE20 to get 20% off the course fee.",
    "Mention the reference code to receive a 25% scholarship on the program cost.",
    "The internship fee varies by domain.",
    "Is program ki fees lagegi, details form bharne ke baad milengi.",
    "Registration ke baad fees deni hogi.",
    "इस कार्यक्रम के लिए शुल्क लागू है।",
    "पंजीकरण के बाद फीस देनी होगी।",
]

MUST_NOT_FIRE = [
    "There is no fee for this internship.",
    "Application fee: none.",
    "Application Fee - Not applicable",
    "No registration fee applies.",
    "Registration fee: Rs 0.",
    "Our consulting fees for clients are applicable as per contract.",
    "We charge our customers a nominal service fee.",
    "The company will reimburse your course fees.",
    "If anyone asks you for a registration fee, report it to us.",
    "Koi fees nahi hai.",
    "कोई शुल्क नहीं है।",
]


@pytest.mark.parametrize("text", MUST_FIRE)
def test_fee_without_amount_fires_medium(text: str) -> None:
    report = report_for(text)
    reasons = {r.rule_id: r for r in report.reasons}
    assert "FEE_MENTIONED" in reasons
    assert reasons["FEE_MENTIONED"].title == FEE_TITLE
    assert reasons["FEE_MENTIONED"].points == 20
    assert report.level in ("medium", "high")


def test_fee_mentioned_alone_is_medium() -> None:
    report = report_for("Course Fee: Applicable as per the selected track.")
    assert {r.rule_id for r in report.reasons} == {"FEE_MENTIONED"}
    assert (report.level, report.points) == ("medium", 20)


@pytest.mark.parametrize("text", MUST_NOT_FIRE)
def test_no_fee_clients_or_employer_paying_do_not_fire(text: str) -> None:
    assert "FEE_MENTIONED" not in fired(text)


def test_when_the_amount_is_stated_only_pay_before_join_counts() -> None:
    text = "Registration fee: applicable. Pay Rs 999 to confirm your seat."
    rules = {r.rule_id for r in report_for(text).reasons}
    assert "PAY_BEFORE_JOIN" in rules
    assert "FEE_MENTIONED" not in rules


# --- Programs that don't mention fees at all -------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Join our 3-month online training program with live projects and a certificate.",
        "Hamara online training program 2 mahine ka hai, certificate bhi milega.",
        "हमारा ऑनलाइन प्रशिक्षण कार्यक्रम दो महीने का है।",
    ],
)
def test_program_without_fee_info_says_so_instead_of_no_warning_signs(text: str) -> None:
    report = report_for(text)
    assert report.level == "not_enough_information"
    assert report.fee_note == FEE_NOTE
    assert report.summary == FEE_NOTE
    assert "We found no warning signs" not in report.summary


def test_program_with_another_signal_keeps_its_level_and_adds_the_note() -> None:
    report = report_for("Our internship program starts soon. Reply within 2 hours to join.")
    assert report.level == "not_enough_information"
    assert report.fee_note == FEE_NOTE
    assert "We found no warning signs" not in report.summary


@pytest.mark.parametrize(
    "text",
    [
        "Join our training program. There is no fee for students.",
        "Our training program is completely free of cost.",
    ],
)
def test_program_that_mentions_fees_gets_no_fee_note(text: str) -> None:
    report = report_for(text)
    assert report.fee_note is None


def test_ordinary_offer_without_program_words_is_unchanged() -> None:
    text = "Following your interview, we are glad to offer you a data analyst internship."
    report = report_for(text)
    assert report.fee_note is None
    assert report.summary.startswith("We found no warning signs")


# --- PRESSURE: deadlines the sender sets for itself are not pressure ---------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Your offer letter will be issued within 24 hours of selection.",
        "We will send the joining kit within 48 hours.",
        "Certificates are shared within 2 hours of completion.",
        "चयन के 24 घंटे के अंदर ऑफर लेटर भेजा जाएगा।",
    ],
)
def test_sender_promises_are_not_pressure(text: str) -> None:
    assert "PRESSURE" not in fired(text)


@pytest.mark.parametrize(
    "text",
    [
        "Reply within 2 hours.",
        "Complete the payment within 24 hours or the offer will be issued to someone else.",
        "Register within 12 hours to keep your seat.",
    ],
)
def test_deadlines_for_the_student_are_still_pressure(text: str) -> None:
    assert "PRESSURE" in fired(text)
