"""Mask personal data before anything leaves the request or reaches an LLM.

Best effort: names in unusual places will be missed. Domains, company names and amounts are kept
because the checks need them. Every replacement is a fixed token such as "[phone]".
"""

import re
from collections import Counter
from dataclasses import dataclass, field

from app.extraction.entities import EMAIL_RE, PHONE_RE, UPI_RE

AADHAAR_RE = re.compile(r"(?<!\d)[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
ACCOUNT_RE = re.compile(r"(?<![\d,.])\d{9,18}(?![\d,])")
ADDRESS_LINE_RE = re.compile(r"(?im)\b(address|पता)\s*[:\-]\s*[^\n]+")
# Only numbers labelled as a PIN code: a bare 6-digit number could be a salary.
PIN_CODE_RE = re.compile(
    r"(?i)\b(?P<label>pin\s?code|pincode|pin)(?P<sep>\s*[:\-]?\s*)[1-9]\d{2}\s?\d{3}(?![\d,])"
)
URL_QUERY_RE = re.compile(r"(?i)(\bhttps?://[^\s?#]+)\?[^\s]*")

# Words that often follow a greeting but are not personal names.
_NOT_NAMES = {
    "candidate",
    "applicant",
    "sir",
    "madam",
    "team",
    "student",
    "students",
    "friend",
    "friends",
    "all",
    "user",
    "there",
    "everyone",
    "hr",
    "congratulations",
    "welcome",
}
_LATIN_NAME = r"[A-Z][a-z]+(?:\s[A-Z][a-z]+){0,2}"
_DEVANAGARI_NAME = r"[\u0900-\u097F]+(?:\s[\u0900-\u097F]+)?"
NAME_PATTERNS = [
    re.compile(
        rf"\b(?:Dear|Hi|Hello|Hey|Namaste|Mr\.?|Ms\.?|Mrs\.?|Dr\.?)\s+(?P<name>{_LATIN_NAME})"
    ),
    re.compile(rf"(?i:\bname\s*[:\-]\s*)(?P<name>{_LATIN_NAME})"),
    re.compile(rf"(?i:\bmy name is\s+)(?P<name>{_LATIN_NAME})"),
    re.compile(rf"(?i:\bthis is\s+)(?P<name>{_LATIN_NAME})(?=\s+(?:from|here)\b)"),
    re.compile(rf"(?i:\b(?:regards|thanks|sincerely|best),?\s*\n\s*)(?P<name>{_LATIN_NAME})"),
    re.compile(rf"(?:प्रिय|नमस्ते|श्री|श्रीमती|मेरा नाम)\s+(?P<name>{_DEVANAGARI_NAME})"),
]
_DEVANAGARI_NOT_NAMES = {"उम्मीदवार", "आवेदक", "छात्र", "मित्र", "साथी", "सर", "मैडम"}


@dataclass
class MaskResult:
    text: str
    counts: dict[str, int] = field(default_factory=dict)


def _mask_names(text: str, counts: Counter[str]) -> str:
    for pattern in NAME_PATTERNS:

        def replace(m: re.Match[str]) -> str:
            name = m.group("name")
            first = name.split()[0]
            if first.lower() in _NOT_NAMES or first in _DEVANAGARI_NOT_NAMES:
                return m.group(0)
            counts["name"] += 1
            start, end = m.span("name")
            return m.group(0)[: start - m.start()] + "[name]" + m.group(0)[end - m.start() :]

        text = pattern.sub(replace, text)
    return text


def mask_text(text: str) -> MaskResult:
    counts: Counter[str] = Counter()

    def token(kind: str, value: str) -> str:
        counts[kind] += 1
        return value

    # URL query strings can carry phone numbers or IDs.
    text = URL_QUERY_RE.sub(lambda m: token("url_query", m.group(1) + "?[query]"), text)
    text = EMAIL_RE.sub(
        lambda m: (
            m.group(0)
            if m.group("local") == "[email]"
            else token("email", "[email]@" + m.group("domain"))
        ),
        text,
    )
    text = UPI_RE.sub(
        lambda m: (
            m.group(0) if m.group("handle") == "[upi]" else token("upi", "[upi]@" + m.group("psp"))
        ),
        text,
    )
    text = PAN_RE.sub(lambda m: token("pan", "[pan]"), text)
    text = PHONE_RE.sub(lambda m: token("phone", "[phone]"), text)
    text = AADHAAR_RE.sub(lambda m: token("aadhaar", "[aadhaar]"), text)
    text = ACCOUNT_RE.sub(lambda m: token("account", "[account]"), text)
    text = ADDRESS_LINE_RE.sub(lambda m: token("address", m.group(1) + ": [address]"), text)
    text = PIN_CODE_RE.sub(
        lambda m: token("pin_code", m.group("label") + m.group("sep") + "[pin]"), text
    )
    text = _mask_names(text, counts)
    return MaskResult(text=text, counts=dict(counts))
