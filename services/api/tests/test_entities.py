import pytest

from app.extraction.entities import find_amounts, find_entities, is_free_email_domain
from app.extraction.language import detect_language


def kinds(text: str) -> list[str]:
    return [e.kind for e in find_entities(text)]


def test_finds_email_with_domain() -> None:
    [email] = [
        e for e in find_entities("Write to hr@nimbusanalytics.in today") if e.kind == "email"
    ]
    assert email.domain == "nimbusanalytics.in"


def test_finds_masked_email() -> None:
    [email] = [e for e in find_entities("Mail [email]@gmail.com now") if e.kind == "email"]
    assert email.domain == "gmail.com"


def test_finds_url_and_bare_domain_but_not_email_domain_twice() -> None:
    found = find_entities("Apply at https://careers.example.in/jobs or see nimbus.in. Mail a@b.com")
    assert [(e.kind, e.domain) for e in found if e.kind in ("url", "domain")] == [
        ("url", "careers.example.in"),
        ("domain", "nimbus.in"),
    ]


def test_upi_is_not_confused_with_email() -> None:
    assert kinds("Pay to rahul99@okaxis and mail rahul99@gmail.com") == ["upi", "email"]


@pytest.mark.parametrize(
    "phone", ["+91 98765 43210", "9876543210", "09876543210", "+91-98765-43210"]
)
def test_finds_indian_phone_numbers(phone: str) -> None:
    assert "phone" in kinds(f"Call {phone} now")


@pytest.mark.parametrize(
    ("text", "value", "period"),
    [
        ("Pay Rs 2,999 now", 2999, None),
        ("stipend of ₹15,000 per month", 15000, "month"),
        ("Earn Rs 45,000/week", 45000, "week"),
        ("3000 rupay roz kamao", 3000, "day"),
        ("annual CTC of Rs 4,20,000", 420000, "year"),
        ("Rs 1,000 per hour", 1000, "hour"),
        ("50,000 per week salary", 50000, "week"),
        ("1500 रुपये रजिस्ट्रेशन फीस", 1500, None),
        ("8,000 रुपये प्रति माह", 8000, "month"),
        ("Rs 45k monthly", 45000, "month"),
        ("Rs. 2 lakh", 200000, None),
    ],
)
def test_parses_amounts_and_periods(text: str, value: int, period: str | None) -> None:
    [amount] = find_amounts(text)
    assert amount.value == value
    assert amount.period == period


def test_plain_numbers_without_currency_are_not_amounts() -> None:
    assert find_amounts("Joining on 5 January at 10 am, room 204") == []


def test_free_email_domains() -> None:
    assert is_free_email_domain("Gmail.com")
    assert not is_free_email_domain("nimbusanalytics.in")


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Dear candidate, following your interview we are pleased to offer you the role.", "en"),
        ("आपका चयन बिना इंटरव्यू के डेटा एंट्री पद पर हो गया है।", "hi"),
        ("Aapka selection ho gaya hai, joining ke liye fees bharna hoga.", "hinglish"),
    ],
)
def test_detects_language(text: str, language: str) -> None:
    assert detect_language(text) == language
