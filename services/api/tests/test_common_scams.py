"""Common scam types: secrets typed into forms, paid tasks, forced equipment purchases, and
"no technical round". All sentences are synthetic and written for these tests.
"""

import pytest

from tests.rules_helpers import fired, report_for


def check(rule: str, text: str, expected: bool) -> None:
    result = fired(text)
    assert (rule in result) is expected, f"{rule} expected={expected} got={sorted(result)}"


# --- 1. ASKS_SECRET: enter, fill in, type or submit a secret ------------------------------------

SECRET_TYPED = [
    "Enter the OTP sent to your phone in the form below to confirm your seat.",
    "Fill in your UPI PIN on the payment page to receive the stipend.",
    "Type your card CVV in the Google Form to verify your account.",
    "Submit your net banking password through this link for salary setup.",
    "Form mein apna OTP fill karo verification ke liye.",
    "Link par apna UPI PIN type karo, tabhi stipend aayega.",
    "चयन की पुष्टि के लिए फ़ॉर्म में अपना OTP दर्ज करें।",
    "स्टाइपेंड पाने के लिए लिंक पर अपना UPI PIN डालें।",
]

SECRET_NOT_ASKED = [
    "Enter the OTP to log in to our portal.",
    "Type the OTP on our website to sign in to your candidate account.",
    "Never enter your OTP in any form or link.",
    "Portal par login karne ke liye OTP enter karo.",
    "पोर्टल में लॉग इन करने के लिए OTP दर्ज करें।",
]


@pytest.mark.parametrize("text", SECRET_TYPED)
def test_secret_typed_into_a_form_fires(text: str) -> None:
    check("ASKS_SECRET", text, True)


@pytest.mark.parametrize("text", SECRET_NOT_ASKED)
def test_logging_in_or_a_warning_does_not_fire(text: str) -> None:
    check("ASKS_SECRET", text, False)


@pytest.mark.parametrize(
    "text",
    [
        "Share your UPI ID so that we can send the joining bonus.",
        "Fill in your bank account number and IFSC in the form to get selected.",
        "Apni UPI ID bhejo, bonus wahi aayega.",
        "चयन के लिए फ़ॉर्म में अपना बैंक खाता नंबर भरें।",
    ],
)
def test_upi_id_or_bank_details_are_early_docs_not_secrets(text: str) -> None:
    result = fired(text)
    assert "EARLY_ID_DOCS" in result
    assert "ASKS_SECRET" not in result


# --- 2. TASK_EARNING --------------------------------------------------------------------------

TASK_SCAMS = [
    "Earn Rs 50 for every YouTube video you like.",
    "Get paid Rs 300 per review: just write 5-star reviews on Google Maps.",
    "Simple work: rate hotels online and earn Rs 2,000 daily.",
    "Subscribe to channels and get Rs 30 per task, with payouts every evening.",
    "Deposit Rs 500 to unlock the VIP task level.",
    "Recharge your task wallet to activate the higher-paying tasks.",
    "Har like ke 40 rupay milenge, roz 1,500 tak kamao.",
    "Pehle Rs 300 deposit karo, phir tasks unlock honge.",
    "हर रिव्यू लिखने पर 100 रुपये कमाएं।",
    "टास्क अनलॉक करने के लिए पहले 500 रुपये जमा करें।",
]

GENUINE_CONTENT_WORK = [
    "Social media marketing intern: schedule posts and track likes for our brand. "
    "Stipend Rs 10,000 per month.",
    "Content writing intern: write product reviews for our blog, stipend Rs 8,000/month.",
    "App testing internship: test our Android app, rate each build and report bugs. "
    "Rs 12,000 per month.",
    "Please rate your interview experience at the end of the call.",
    "Activate your account on our internship portal to see your tasks for the week.",
    "Social media intern ka kaam: posts schedule karna aur likes track karna, "
    "stipend 9,000 per month.",
    "सोशल मीडिया इंटर्नशिप: पोस्ट बनाना और लाइक ट्रैक करना, स्टाइपेंड 10,000 रुपये प्रति माह।",
]


@pytest.mark.parametrize("text", TASK_SCAMS)
def test_paid_tasks_fire_critical(text: str) -> None:
    report = report_for(text)
    assert "TASK_EARNING" in {r.rule_id for r in report.reasons}
    assert report.level == "high"


@pytest.mark.parametrize("text", GENUINE_CONTENT_WORK)
def test_genuine_social_media_content_and_testing_work_does_not_fire(text: str) -> None:
    check("TASK_EARNING", text, False)


# --- 3. BUY_EQUIPMENT -------------------------------------------------------------------------

BUY_SCAMS = [
    "Purchase the work laptop from our authorised vendor through the link below; "
    "the cost will be reimbursed with your first salary.",
    "You must order the starter kit from our partner store before your joining date.",
    "Buy the headset and device kit only from this link: https://kitshop.example.in/buy",
    "Laptop hamare vendor se hi kharidna hoga, baad mein paisa wapas milega.",
    "जॉइनिंग से पहले दिए गए लिंक से ट्रेनिंग किट खरीदें।",
]

NOT_BUYING = [
    "We will ship a company laptop to your home address before day one.",
    "Please use your own laptop for the internship.",
    "The company will provide a laptop and headset on joining.",
    "You don't need to buy anything to join.",
    "Company aapko laptop bhejegi, kuch kharidna nahi hai.",
    "Apna laptop use kar sakte ho.",
    "कंपनी आपको लैपटॉप देगी।",
    "आप अपना लैपटॉप इस्तेमाल करें।",
]


@pytest.mark.parametrize("text", BUY_SCAMS)
def test_forced_purchase_from_a_chosen_vendor_fires_critical(text: str) -> None:
    report = report_for(text)
    assert "BUY_EQUIPMENT" in {r.rule_id for r in report.reasons}
    assert report.level == "high"


@pytest.mark.parametrize("text", NOT_BUYING)
def test_company_ships_or_own_laptop_does_not_fire(text: str) -> None:
    check("BUY_EQUIPMENT", text, False)


# --- 4. NO_INTERVIEW: no technical round ------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "There is no technical round for this role.",
        "Selection happens without any technical round.",
        "Koi technical round nahi hoga, seedha joining.",
        "इस पद के लिए कोई तकनीकी राउंड नहीं है।",
    ],
)
def test_no_technical_round_fires(text: str) -> None:
    check("NO_INTERVIEW", text, True)


@pytest.mark.parametrize(
    "text",
    [
        "There will be a technical round followed by an HR interview.",
        "Technical round ke baad HR interview hoga.",
        "तकनीकी राउंड के बाद एचआर इंटरव्यू होगा।",
    ],
)
def test_a_real_technical_round_does_not_fire(text: str) -> None:
    check("NO_INTERVIEW", text, False)
