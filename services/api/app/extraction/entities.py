"""Find emails, URLs, domains, phones, UPI IDs and amounts with plain regular expressions.

Runs locally, before any LLM call. Patterns are best effort and tuned for Indian offers.
"""

import re
from dataclasses import dataclass
from typing import Literal

EntityKind = Literal["email", "url", "domain", "phone", "upi", "amount"]
Period = Literal["hour", "day", "week", "month", "year"]

FREE_EMAIL_DOMAINS = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "yahoo.com",
        "yahoo.co.in",
        "ymail.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "msn.com",
        "rediffmail.com",
        "aol.com",
        "icloud.com",
        "proton.me",
        "protonmail.com",
        "zohomail.in",
        "mail.com",
        "gmx.com",
    }
)

# Local part may already be masked as "[email]".
EMAIL_RE = re.compile(
    r"(?P<local>\[email\]|[A-Za-z0-9._%+\-]+)@(?P<domain>(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})"
)
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"'()]+")
# A bare domain such as nimbusanalytics.in, not part of an email or URL.
DOMAIN_RE = re.compile(
    r"(?i)(?<![@\w./-])(?:[a-z0-9-]+\.)+(?:com|in|co\.in|org|net|io|ai|co|info|biz|xyz|online|site|"
    r"tech|app|org\.in|net\.in)\b(?![\w@-])"
)
# UPI ID: handle@psp, where the provider part has no dot (unlike an email domain).
UPI_RE = re.compile(r"(?P<handle>\[upi\]|[A-Za-z0-9._-]{2,})@(?P<psp>[A-Za-z]{2,20})\b(?![.\w-])")
PHONE_RE = re.compile(r"(?<![\d+])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")

_NUMBER = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_SCALE = r"\s?(?:k|K|lakhs?|lacs?|L|hazaa?r|हजार|हज़ार)?"
_CURRENCY_BEFORE = r"(?:₹|Rs\.?|rs\.?|RS\.?|INR)\s?"
_CURRENCY_AFTER = r"\s?(?:rupees|rupay|rupaye|rupaiye|rupee|rs\.?|INR|रुपये|रुपए|रुपया|/-)"
_PERIOD_AFTER = (
    r"\s?(?:/|per|a|an|every|प्रति)\s?(?:month|mon|mo|week|wk|day|hour|hr|annum|year|माह|महीना|दिन|सप्ताह)\b"
    r"|\s?(?:p\.?m\.?|daily|weekly|monthly|roz|rozana|रोज़?|महीना)\b"
)
AMOUNT_RE = re.compile(
    rf"(?P<before>{_CURRENCY_BEFORE})(?P<num>{_NUMBER})(?P<scale>{_SCALE})"
    rf"|(?P<num2>{_NUMBER})(?P<scale2>{_SCALE})(?P<after>{_CURRENCY_AFTER})"
    rf"|(?<![\d,.])(?P<num3>{_NUMBER})(?P<scale3>{_SCALE})(?=(?:{_PERIOD_AFTER}))"
)

_PERIOD_PATTERNS: list[tuple[Period, re.Pattern[str]]] = [
    ("hour", re.compile(r"(?i)^\W{0,3}(?:/|per|an?|every)\s?(?:hour|hr)\b|^\s?hourly")),
    (
        "day",
        re.compile(r"(?i)^\W{0,3}(?:(?:/|per|a|every|प्रति)\s?(?:day|दिन)\b|daily|roz|rozana|रोज)"),
    ),
    ("week", re.compile(r"(?i)^\W{0,3}(?:(?:/|per|a|every|प्रति)\s?(?:week|wk|सप्ताह)\b|weekly)")),
    (
        "month",
        re.compile(
            r"(?i)^\W{0,3}(?:(?:/|per|a|every|प्रति)\s?(?:month|mon|mo|माह|महीना)\b|monthly|p\.?m\b"
            r"|महीना)"
        ),
    ),
    ("year", re.compile(r"(?i)^\W{0,3}(?:(?:/|per|a|every)\s?(?:annum|year)\b|annually|p\.?a\b)")),
]
_YEAR_HINT = re.compile(r"(?i)\b(?:ctc|annual|per annum|lpa)\b")


@dataclass(frozen=True)
class Entity:
    kind: EntityKind
    text: str
    start: int
    end: int
    # Domain for email/url/domain entities, provider for UPI IDs.
    domain: str | None = None
    # Amount in rupees and its period, for amount entities.
    value: int | None = None
    period: Period | None = None


def _scale_factor(scale: str) -> int:
    scale = scale.strip().lower()
    if scale == "k" or scale.startswith(("hazaar", "hazar", "हजार", "हज़ार")):
        return 1_000
    if scale.startswith(("lakh", "lac", "l")):
        return 100_000
    return 1


def _parse_amount(num: str, scale: str) -> int:
    return int(float(num.replace(",", "")) * _scale_factor(scale))


def _find_period(text: str, end: int, start: int) -> Period | None:
    after = text[end : end + 30]
    for period, pattern in _PERIOD_PATTERNS:
        if pattern.search(after):
            return period
    if _YEAR_HINT.search(text[max(0, start - 40) : end + 20]):
        return "year"
    return None


def find_amounts(text: str) -> list[Entity]:
    found: list[Entity] = []
    for m in AMOUNT_RE.finditer(text):
        num = m.group("num") or m.group("num2") or m.group("num3")
        scale = m.group("scale") or m.group("scale2") or m.group("scale3") or ""
        value = _parse_amount(num, scale)
        if value == 0:
            continue
        found.append(
            Entity(
                kind="amount",
                text=m.group(0).strip(),
                start=m.start(),
                end=m.end(),
                value=value,
                period=_find_period(text, m.end(), m.start()),
            )
        )
    return found


def find_entities(text: str) -> list[Entity]:
    """Return all entities found in the text, in order of position."""
    entities: list[Entity] = []
    email_spans: list[tuple[int, int]] = []
    for m in EMAIL_RE.finditer(text):
        domain = m.group("domain").lower()
        entities.append(Entity("email", m.group(0), m.start(), m.end(), domain=domain))
        email_spans.append((m.start(), m.end()))
    url_spans: list[tuple[int, int]] = []
    for m in URL_RE.finditer(text):
        url = m.group(0).rstrip(".,;:!?")
        host = re.sub(r"(?i)^(?:https?://)?(?:www\.)?", "", url).split("/")[0].split("?")[0]
        entities.append(Entity("url", url, m.start(), m.start() + len(url), domain=host.lower()))
        url_spans.append((m.start(), m.end()))

    def inside(start: int, spans: list[tuple[int, int]]) -> bool:
        return any(s <= start < e for s, e in spans)

    for m in DOMAIN_RE.finditer(text):
        if not inside(m.start(), email_spans + url_spans):
            entities.append(
                Entity("domain", m.group(0), m.start(), m.end(), domain=m.group(0).lower())
            )
    for m in UPI_RE.finditer(text):
        if not inside(m.start(), email_spans):
            entities.append(
                Entity("upi", m.group(0), m.start(), m.end(), domain=m.group("psp").lower())
            )
    for m in PHONE_RE.finditer(text):
        entities.append(Entity("phone", m.group(0), m.start(), m.end()))
    entities.extend(find_amounts(text))
    return sorted(entities, key=lambda e: e.start)


def is_free_email_domain(domain: str) -> bool:
    return domain.lower() in FREE_EMAIL_DOMAINS
