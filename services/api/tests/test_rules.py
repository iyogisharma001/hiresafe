"""Positive, negative and tricky tests for every M1 rule, in English, Hindi and Hinglish."""

import pytest

from tests.rules_helpers import fired


def check(rule: str, text: str, expected: bool) -> None:
    result = fired(text)
    assert (rule in result) is expected, f"{rule} expected={expected} got={sorted(result)}"


# --- PAY_BEFORE_JOIN -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        # Required: a negation cancels only its own claim.
        "We never charge any fee, only a refundable security deposit of Rs 2,000",
        "You must pay Rs 500 for the training kit before joining.",
        "ID card charges of Rs 300 must be paid before joining.",
        "Laptop charges Rs 4,000 are payable in advance.",
        "No interview fee, but pay Rs 999 registration to confirm your seat.",
        "Pay Rs 200 to unlock your task account.",
        "Purchase the starter kit for Rs 1,250 to begin.",
        "A one-time onboarding fee of Rs 3,200 is required to issue your offer letter.",
        "Training kit ke liye 1,200 rupay jama karo.",
        "Registration ke liye 999 rupay rahul@ybl pe bhejo.",
        "Joining ke liye Rs 1,499 registration fees bharna hoga.",
        "आईडी कार्ड के लिए 300 रुपये शुल्क जमा करें।",
        "प्रशिक्षण किट के लिए 2,000 रुपये का भुगतान करना होगा।",
    ],
)
def test_pay_before_join_fires(text: str) -> None:
    check("PAY_BEFORE_JOIN", text, True)


@pytest.mark.parametrize(
    "text",
    [
        # Required: a warning about money is not a request for money.
        "If anyone asks you for money, report it to us.",
        "Agar koi paise maange to humein report karein.",
        "यदि कोई आपसे पैसे मांगे तो हमें सूचित करें।",
        "We never charge any fee.",
        "There is no fee of any kind.",
        "Your stipend of Rs 10,000 per month will be paid on the 1st.",
        "We will pay you Rs 15,000 per month.",
        "The company will reimburse your travel charges of Rs 2,000.",
        "Hum koi fees nahi lete.",
        "हम कोई शुल्क नहीं लेते।",
        "Please send your address so we can courier your joining kit.",
        "Training is free of cost for all interns.",
    ],
)
def test_pay_before_join_does_not_fire(text: str) -> None:
    check("PAY_BEFORE_JOIN", text, False)


def test_pay_before_join_tricky_negation_then_fee_in_hinglish() -> None:
    check(
        "PAY_BEFORE_JOIN",
        "Koi fees nahi hai, bas 1,999 rupay ka security deposit refundable hai.",
        True,
    )


def test_pay_before_join_non_refundable_is_not_a_negation() -> None:
    check("PAY_BEFORE_JOIN", "Pay Rs 499 registration fee, non-refundable.", True)


# --- ASKS_SECRET ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Please share the OTP sent to your mobile.",
        "Send us your UPI PIN to verify your account.",
        "Reply with your card CVV to receive the stipend.",
        "Please share your net banking password so we can deposit your bonus.",
        "Apna OTP bhejo verification ke liye.",
        "Apna ATM card number aur CVV bhejo.",
        "सत्यापन के लिए अपने मोबाइल पर आया OTP हमें भेजें।",
        "अपना UPI PIN बताएं।",
    ],
)
def test_asks_secret_fires(text: str) -> None:
    check("ASKS_SECRET", text, True)


@pytest.mark.parametrize(
    "text",
    [
        # Required.
        "Never share your OTP",
        "You will receive an OTP to log in to our portal.",
        "Send your address with PIN code",
        "Send your address with PIN code 110001",
        "Do not share your password with anyone.",
        "OTP kabhi share mat karna.",
        "अपना OTP किसी के साथ साझा न करें।",
        "Enter the OTP on our careers portal to log in.",
    ],
)
def test_asks_secret_does_not_fire(text: str) -> None:
    check("ASKS_SECRET", text, False)


def test_asks_secret_tricky_warning_then_request() -> None:
    check(
        "ASKS_SECRET", "Never share your OTP with strangers, but send it to our HR to verify.", True
    )


# --- FREE_EMAIL ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Orbit Infotech Pvt Ltd is hiring. Mail hr.orbit@gmail.com",
        "Selected for Data Entry at MegaMart India. Contact megamart.hr@yahoo.com",
        "Chotu Chai Co. ki taraf se offer. Email chotuchai@gmail.com",
    ],
)
def test_free_email_fires(text: str) -> None:
    check("FREE_EMAIL", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "Nimbus Analytics Pvt Ltd: write to careers@nimbusanalytics.in",
        "Hi, my personal email is someone@gmail.com",
    ],
)
def test_free_email_does_not_fire(text: str) -> None:
    check("FREE_EMAIL", text, False)


def test_free_email_tricky_company_domain_and_gmail_both_present() -> None:
    # A company email plus a recruiter's Gmail still counts: the Gmail is a signal to check.
    check("FREE_EMAIL", "Glowbit Labs, hr@glowbit.in, or ping me at glowbit.hr@gmail.com", True)


# --- NO_INTERVIEW --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "You have been directly selected without any interview.",
        "No interview needed.",
        "You are hired as a Remote Assistant, no interview required.",
        "Aapka selection bina interview ke ho gaya hai.",
        "Interview ki zarurat nahi.",
        "आपका चयन बिना इंटरव्यू के हो गया है।",
    ],
)
def test_no_interview_fires(text: str) -> None:
    check("NO_INTERVIEW", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "Following your interview on 3 December, we are pleased to offer you the role.",
        "There is no interview fee.",
        "Kal ke interview ke baad hum aapko offer de rahe hain.",
        "आपके इंटरव्यू के बाद हमें खुशी है।",
    ],
)
def test_no_interview_does_not_fire(text: str) -> None:
    check("NO_INTERVIEW", text, False)


# --- EARLY_ID_DOCS -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Please send your Aadhaar card, PAN card and bank account details "
        "to generate your offer letter.",
        "Share your bank passbook and cancelled cheque to confirm selection.",
        "Apna Aadhaar aur PAN bhejo, tabhi offer milega.",
        "अपना आधार कार्ड और बैंक पासबुक की फोटो भेजें।",
    ],
)
def test_early_id_docs_fires(text: str) -> None:
    check("EARLY_ID_DOCS", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "Please bring your PAN card on joining day.",
        "Bank details and your PAN will be collected during onboarding on your first day.",
        "Joining ke din PAN card le aana.",
        "Do not send your Aadhaar to anyone over chat.",
        "जॉइनिंग के दिन अपना पैन कार्ड साथ लाएं।",
    ],
)
def test_early_id_docs_does_not_fire(text: str) -> None:
    check("EARLY_ID_DOCS", text, False)


def test_early_id_docs_tricky_later_stage_and_early_request() -> None:
    text = "Submit your PAN at joining. Also send your Aadhaar now to block your seat."
    check("EARLY_ID_DOCS", text, True)


# --- UNREAL_PAY ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Earn Rs 45,000/week for 2 hours a day.",
        "Earn Rs 1,000 per hour liking YouTube videos.",
        "Ghar baithe data entry karke 3000 rupay roz kamao.",
        "Part time typing work, salary Rs 60,000 per month.",
    ],
)
def test_unreal_pay_fires(text: str) -> None:
    check("UNREAL_PAY", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "Your stipend will be Rs 15,000 per month.",
        "Annual CTC of Rs 12,00,000 for Senior Engineer.",
        "Full-time Senior Data Scientist, Rs 1,50,000 per month.",
        "Stipend 10,000 per month hai.",
    ],
)
def test_unreal_pay_does_not_fire(text: str) -> None:
    check("UNREAL_PAY", text, False)


def test_unreal_pay_tricky_fee_amount_is_not_pay() -> None:
    check("UNREAL_PAY", "Pay Rs 2,000 per week as training fee.", False)


# --- PRESSURE ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Reply within 2 hours.",
        "This offer is valid for 24 hours.",
        "Limited seats, register today.",
        "Aaj hi join karo warna seat chali jayegi.",
        "Kal tak bhejna.",
        "आज ही भुगतान करें।",
        "नहीं तो ऑफर रद्द हो जाएगा।",
    ],
)
def test_pressure_fires(text: str) -> None:
    check("PRESSURE", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "Please accept the offer by 22 December.",
        "Please reply by Friday.",
        "Offer letter Monday tak bhej denge.",
        "There is no rush, take your time to decide.",
    ],
)
def test_pressure_does_not_fire(text: str) -> None:
    check("PRESSURE", text, False)


# --- CHAT_ONLY -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Contact on WhatsApp only.",
        "Contact only on Telegram.",
        "Sirf WhatsApp pe contact karein.",
        "Your interview will be on Telegram chat.",
        "संपर्क केवल टेलीग्राम पर।",
    ],
)
def test_chat_only_fires(text: str) -> None:
    check("CHAT_ONLY", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "Thanks for the call. Send your college ID on WhatsApp.",
        "You can reach me by email or on WhatsApp.",
        "We use WhatsApp for quick updates; interviews are on Google Meet.",
    ],
)
def test_chat_only_does_not_fire(text: str) -> None:
    check("CHAT_ONLY", text, False)
