"""Deterministic fake LLM. Needs no key and no network.

It reads the offer with simple patterns and answers in the same JSON shape a real model must use.
It is not smart: it exists so the full flow and the tests run without a provider. Results from it
measure the rules, not real AI accuracy.
"""

import json
import re
import time
from typing import Any, Literal

from app.extraction.entities import EMAIL_RE, URL_RE, find_amounts
from app.llm.base import LLMResult
from app.llm.prompts import offer_from_prompt

FakeMode = Literal[
    "normal", "invalid_json", "extra_field", "wrong_quote", "fail_once", "slow", "error"
]

_SENTENCE_RE = re.compile(r"[^.!?\n।]+[.!?।]?")
_COMPANY_RE = re.compile(
    r"\b(?:[A-Z][\w&.]*\s+){0,3}(?:&\s+)?[A-Z][\w&.]*\s+"
    r"(?:Pvt\.?\s+Ltd\.?|Private Limited|Ltd\.?|Limited|LLP|Inc\.?|Technologies|Solutions|Labs|"
    r"Services|Systems|Software|Analytics|Infotech|Studios?|Robotics|Foods|Logistics|Edtech|Co\.|"
    r"Consultancy|Textiles)"
)
_COMPANY_LABEL_RE = re.compile(r"(?i)\bcompany\s*[:\-]\s*(?P<name>[A-Z][\w&. ]{2,60}?)(?=[.,\n]|$)")
_ROLE_RE = re.compile(
    r"(?i)\b(?:role|position|post) of (?P<a>[A-Za-z ]{3,40}?)(?=\s+(?:with|at|in|for)\b|[.,])"
    r"|\bas (?:an? )?(?P<b>[A-Z][A-Za-z ]{2,40}?)(?=\s+(?:at|in|with|for)\b|[.,])"
    r"|\bfor (?:an? |the )?(?P<c>[A-Za-z ]{3,40}?) (?:internship|job|role|position)\b"
)
_SALARY_WORDS = re.compile(r"(?i)stipend|salary|ctc|earn|kamao|वेतन|स्टाइपेंड|pay of|package")
_FEE_WORDS = re.compile(r"(?i)\bfees?\b|deposit|charges?|registration|purchase|शुल्क|फीस|जमा|भुगतान")
_DOC_WORDS = re.compile(
    r"(?i)aadhaar|aadhar|\bpan\b|bank|passbook|cheque|ifsc|college id|आधार|पैन|बैंक|पासबुक"
)
_DEADLINE_WORDS = re.compile(
    r"(?i)within|\bby\b|today|tonight|hours?|valid|tak\b|aaj|kal|deadline|आज|घंटे|तक"
)
_INTERVIEW_WORDS = re.compile(r"(?i)interview|इंटरव्यू|साक्षात्कार")


# Payment reading for the fake. A stand-in only: it shows the claim path works, not how good a
# real model would be (see docs/DECISIONS.md, decision 45).
# Cue words come only from the tuning split and earlier tests, never from held-out examples.
_CANDIDATE_PAYS = re.compile(
    r"(?i)\b(?:pay|cover|arrange|contribution|contribute|invest|clear|fees?|"
    r"charges?|deposit|security|kharcha|kharch|uthana|le lo|lagenge|lagega|dena|bharo|jama)\b"
    r"|शुल्क|फीस|खर्च|योगदान|भुगतान करें|जमा करें|उठाना"
)
_EMPLOYER_PAYS = re.compile(
    r"(?i)\b(?:stipend|salary|ctc|allowance|credited|reimburse|we will pay|we pay|company pays|"
    r"provided by the company|milega|milegi|degi|dega|denge|earn|kamao)\b"
    r"|स्टाइपेंड|वेतन|देगी|वापस करेगी|मिलेगा|कमाएं"
)
_FAKE_NEGATION = re.compile(r"(?i)\b(?:no|never|not|nahi|nahin)\b|नहीं|निःशुल्क|मुफ्त")
_BEFORE = re.compile(
    r"(?i)\b(?:before|reserve|confirm|activate|unlock|offer letter|seat|pehle|proceed)\b|पहले|पक्की"
)
_AFTER = re.compile(r"(?i)\b(?:after joining|joining ke baad|first stipend)\b|के बाद")


def _nearest(pattern: re.Pattern[str], text: str, start: int, end: int) -> tuple[int, str] | None:
    best: tuple[int, str] | None = None
    for m in pattern.finditer(text):
        distance = start - m.end() if m.end() <= start else max(0, m.start() - end)
        if best is None or distance < best[0]:
            best = (distance, m.group(0))
    return best


def fake_payments(text: str) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for sentence in _sentences(text):
        for amount in find_amounts(sentence):
            cand = _nearest(_CANDIDATE_PAYS, sentence, amount.start, amount.end)
            emp = _nearest(_EMPLOYER_PAYS, sentence, amount.start, amount.end)
            if cand is None and emp is None:
                continue
            candidate_pays = cand is not None and (emp is None or cand[0] <= emp[0])
            claims.append(
                {
                    "payer": "candidate" if candidate_pays else "employer",
                    "receiver": "employer" if candidate_pays else "candidate",
                    "amount_inr": amount.value,
                    "reason": (cand or emp or (0, "payment"))[1][:100],
                    "stage": "after_joining"
                    if _AFTER.search(sentence)
                    else "before_joining"
                    if _BEFORE.search(sentence)
                    else "unclear",
                    "negated": bool(_FAKE_NEGATION.search(sentence)) and candidate_pays,
                    "quote": sentence[:600],
                }
            )
    return claims[:20]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_RE.findall(text) if s.strip()]


def _sentence_with(text: str, needle: str) -> str:
    for sentence in _sentences(text):
        if needle in sentence:
            return sentence
    return needle


def _claim(value: str, quote: str) -> dict[str, str]:
    return {"value": value.strip()[:300], "quote": quote[:600]}


def fake_extract(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "links": [],
        "fees_requested": [],
        "documents_requested": [],
        "deadlines": [],
    }
    company = _COMPANY_RE.search(text) or _COMPANY_LABEL_RE.search(text)
    if company:
        name = company.group("name") if "name" in company.groupdict() else company.group(0)
        out["company"] = _claim(name, _sentence_with(text, company.group(0)))
    role = _ROLE_RE.search(text)
    if role:
        value = role.group("a") or role.group("b") or role.group("c") or ""
        out["role"] = _claim(value, _sentence_with(text, role.group(0)))
    email = EMAIL_RE.search(text)
    if email:
        out["sender_domain"] = _claim(email.group("domain").lower(), email.group(0))
    out["links"] = [_claim(m.group(0), m.group(0)) for m in URL_RE.finditer(text)][:20]
    for amount in find_amounts(text):
        sentence = _sentence_with(text, amount.text)
        if "salary" not in out and _SALARY_WORDS.search(sentence):
            value = f"{amount.text} per {amount.period}" if amount.period else amount.text
            out["salary"] = _claim(value, sentence)
    for sentence in _sentences(text):
        if _FEE_WORDS.search(sentence) and find_amounts(sentence):
            out["fees_requested"].append(_claim(sentence, sentence))
        if _DOC_WORDS.search(sentence):
            out["documents_requested"].append(_claim(sentence, sentence))
        if _DEADLINE_WORDS.search(sentence):
            out["deadlines"].append(_claim(sentence, sentence))
        if "interview_process" not in out and _INTERVIEW_WORDS.search(sentence):
            out["interview_process"] = _claim(sentence, sentence)
    for key in ("fees_requested", "documents_requested", "deadlines"):
        out[key] = out[key][:20]
    out["payments"] = fake_payments(text)
    return out


class FakeLLM:
    """Deterministic stand-in for a real model. Modes simulate bad model behaviour in tests."""

    name = "fake"
    requires_guard = False

    def __init__(
        self,
        mode: FakeMode = "normal",
        *,
        max_cost: float = 0.0,
        actual_cost: float | None = None,
        delay_s: float = 0.0,
    ) -> None:
        self.mode = mode
        self.calls = 0
        # The fake is free by default. Tests give it prices to exercise the spending cap.
        self.max_cost = max_cost
        self.actual_cost = max_cost if actual_cost is None else actual_cost
        self.delay_s = delay_s

    def max_cost_usd(self, system: str, user: str) -> float:
        return self.max_cost

    def complete(self, system: str, user: str) -> LLMResult:
        self.calls += 1
        if self.mode == "slow" or self.delay_s:
            time.sleep(self.delay_s or 5.0)
        if self.mode == "error":
            raise RuntimeError("simulated provider error")
        offer = offer_from_prompt(user)
        data = fake_extract(offer)
        if self.mode == "invalid_json" or (self.mode == "fail_once" and self.calls == 1):
            return LLMResult(
                text="Sure! Here is what I found: the offer looks fine.", cost_usd=self.actual_cost
            )
        if self.mode == "extra_field":
            data["risk_level"] = "low"
        if self.mode == "wrong_quote":
            data["company"] = _claim("Totally Real Corp", "This quote is not in the offer.")
        return LLMResult(text=json.dumps(data, ensure_ascii=False), cost_usd=self.actual_cost)
