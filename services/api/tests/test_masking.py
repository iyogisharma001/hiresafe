import pytest

from app.extraction.masking import mask_text


@pytest.mark.parametrize(
    ("raw", "masked"),
    [
        ("Mail rahul.sharma99@gmail.com", "Mail [email]@gmail.com"),
        ("Pay to rahul99@okaxis", "Pay to [upi]@okaxis"),
        ("Call +91 98765 43210", "Call [phone]"),
        ("Aadhaar 2345 6789 0123 please", "Aadhaar [aadhaar] please"),
        ("PAN ABCDE1234F", "PAN [pan]"),
        ("Account 123456789012345", "Account [account]"),
        ("Address: 12 MG Road, Pune 411001", "Address: [address]"),
        ("Send your PIN code 110001", "Send your PIN code [pin]"),
        ("Dear Priya Sharma, welcome", "Dear [name], welcome"),
        ("Hi Rahul, thanks", "Hi [name], thanks"),
        ("This is Anita from Glowbit Labs", "This is [name] from Glowbit Labs"),
        ("प्रिय राहुल, आपका चयन हुआ", "प्रिय [name], आपका चयन हुआ"),
        (
            "See https://x.example.in/apply?phone=9876543210",
            "See https://x.example.in/apply?[query]",
        ),
    ],
)
def test_masks_personal_data(raw: str, masked: str) -> None:
    assert mask_text(raw).text == masked


@pytest.mark.parametrize(
    "text",
    [
        "Dear Candidate, welcome",
        "Hi Team, the stipend is Rs 15,000 per month",
        "Annual CTC of Rs 420000 at Nimbus Analytics Pvt Ltd",
        "Visit nimbusanalytics.in or mail [email]@nimbusanalytics.in",
        "प्रिय उम्मीदवार, स्वागत है",
    ],
)
def test_keeps_companies_domains_amounts_and_generic_greetings(text: str) -> None:
    assert mask_text(text).text == text


def test_counts_what_was_masked() -> None:
    result = mask_text("Dear Priya, call 9876543210 or mail p@gmail.com")
    assert result.counts == {"name": 1, "phone": 1, "email": 1}


def test_masking_is_idempotent() -> None:
    once = mask_text("Dear Priya, call 9876543210, pay to priya@ybl, mail p@gmail.com").text
    assert mask_text(once).text == once
