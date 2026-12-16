"""Fifteen genuine job-description lines, written after the candidate-actor fix and run once.

None of them should get Medium or High. Two did on that first run (#3 and #15); they are marked
xfail(strict=True): reported, not yet fixed. strict=True makes the suite fail as soon as one starts
passing, so the mark must then be removed.
"""

import pytest

from app.analysis import analyze
from app.extraction.masking import mask_text
from app.llm.fake import FakeLLM
from scripts.run_evals import NoLLM

KNOWN_MISS = pytest.mark.xfail(strict=True, reason="Known false alarm from the first run")

LINES = [
    pytest.param(
        "As a backend developer you will build REST APIs that let merchants accept UPI payments "
        "and issue refunds.",
        id="1-software-upi-api",
    ),
    pytest.param(
        "Implement OTP-based login and password reset flows for our mobile banking app.",
        id="2-fintech-otp-login",
    ),
    pytest.param(
        "QA engineer: write automation scripts that enter test card numbers, CVV and expiry "
        "on the checkout page.",
        id="3-qa-scripts-enter-cvv",
        marks=KNOWN_MISS,
    ),
    pytest.param(
        "Verify that users cannot submit the payment form without a valid PIN.",
        id="4-qa-pin-validation",
    ),
    pytest.param(
        "E-commerce operations intern: track orders, process returns and update stock "
        "when shoppers buy laptops or accessories.",
        id="5-ecommerce-shoppers-buy",
    ),
    pytest.param(
        "Coordinate with vendors to purchase packaging material for our warehouse.",
        id="6-ecommerce-vendors",
    ),
    pytest.param(
        "Fintech analyst: monitor daily deposit volumes and flag suspicious transactions.",
        id="7-fintech-deposits",
    ),
    pytest.param(
        "Content intern: write product reviews and comparison articles for our tech website; "
        "stipend Rs 12,000 per month.",
        id="8-content-reviews",
    ),
    pytest.param(
        "Social media intern: grow our Instagram page, reply to comments and report weekly likes, "
        "shares and subscriber growth.",
        id="9-social-likes",
    ),
    pytest.param(
        "Run paid ad campaigns on YouTube and track cost per subscriber.",
        id="10-social-paid-ads",
    ),
    pytest.param(
        "You will be given a company laptop; please complete the security training on day one.",
        id="11-company-laptop",
    ),
    pytest.param(
        "The selection process has two technical rounds and one HR round.",
        id="12-technical-rounds",
    ),
    pytest.param(
        "Support engineer: help customers who forget their password and need to reset "
        "their UPI PIN.",
        id="13-support-password",
    ),
    pytest.param(
        "Build a rewards feature where users earn points for every review they post.",
        id="14-rewards-feature",
    ),
    pytest.param(
        "Our interns get a monthly stipend of Rs 15,000 and the company pays the registration fee "
        "for the AWS certification exam.",
        id="15-company-pays-exam-fee",
        marks=KNOWN_MISS,
    ),
]


@pytest.mark.parametrize("line", LINES)
def test_genuine_job_line_is_not_flagged(line: str) -> None:
    for llm in (NoLLM(), FakeLLM()):
        report = analyze(mask_text(line).text, llm).report
        assert report.level not in ("high", "medium"), (llm.name, report.level, report.reasons)
