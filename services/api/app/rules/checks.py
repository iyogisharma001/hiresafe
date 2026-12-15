"""The M1 rules. Each rule is one function that returns the evidence it found (empty = not fired).

Rules read the masked offer text directly, so they work even when the LLM fails. Patterns cover
English, Hindi and Hinglish. Every piece of evidence is an exact slice of the masked text.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from app.extraction.entities import EMAIL_RE, Entity, find_amounts, is_free_email_domain
from app.llm.schemas import Extraction
from app.rules.config import UnrealPayLimits
from app.rules.text import (
    Span,
    is_warning,
    negated_around,
    split_clauses,
    split_sentences,
    words_between,
)


@dataclass
class Context:
    text: str
    entities: list[Entity]
    extraction: Extraction | None
    unreal_pay: UnrealPayLimits
    sentences: list[Span] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.sentences = split_sentences(self.text)


RuleCheck = Callable[[Context], list[Span]]


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def _active_verbs(clause: Span, verb: re.Pattern[str]) -> list[re.Match[str]]:
    """Verb matches in the clause that are not negated by the words right around them."""
    return [
        m for m in verb.finditer(clause.text) if not negated_around(clause.text, m.start(), m.end())
    ]


def _noun_verb_check(
    ctx: Context,
    noun: re.Pattern[str],
    verb: re.Pattern[str],
    *,
    skip_clause: Callable[[str], bool] | None = None,
) -> list[Span]:
    """Fire when a clause names the thing (noun) and the sentence asks for it (verb).

    Negation counts only when it sits next to the verb ("never share", "mat bhejo"), so words
    like "if", "free" or "salary" elsewhere in the clause do not cancel a request. Sentences
    that warn about scams ("If anyone asks for your OTP, report it") never fire.
    """
    hits: list[Span] = []
    for sentence in ctx.sentences:
        if is_warning(sentence.text):
            continue
        clauses = split_clauses(sentence)
        for clause in clauses:
            if not noun.search(clause.text):
                continue
            if skip_clause and skip_clause(clause.text):
                continue
            if verb.search(clause.text):
                if _active_verbs(clause, verb):
                    hits.append(clause)
                    continue
                # The request here is negated ("Never share your OTP with strangers"), but a
                # later clause may ask for the same thing by pronoun ("but send it to our HR").
                for other in clauses:
                    if (
                        other.start > clause.start
                        and _PRONOUN.search(other.text)
                        and _active_verbs(other, verb)
                    ):
                        hits.append(other)
                        break
            elif any(_active_verbs(other, verb) for other in clauses if other is not clause):
                hits.append(clause)
    return hits


_PRONOUN = re.compile(r"(?i)\b(?:it|them|this|that|ise|use|unhe)\b|इसे|उसे|वह")


# --- PAY_BEFORE_JOIN -----------------------------------------------------------------------
# Decide who pays whom. A payment by the candidate is either:
#   A) a fee word next to an amount: "registration fee of Rs 1,500", "Rs 2,000 deposit", or
#   B) a request for the candidate to pay next to an amount: "Pay Rs 200", "999 rupay bhejo".
# Words about the employer paying (salary, earn, credited, reimbursed, free laptop) elsewhere in
# the clause do not cancel A or B. "Registration" or "deposit" without money is not a payment.

_FEE_WORD = _rx(
    r"\b(?:fees?|charges?|deposit|security amount|refundable amount|registration amount|"
    r"joining amount)\b|शुल्क|फीस|जमा राशि|चार्ज"
)
# Costs the employer usually reimburses; a charge for these is not a hiring fee.
_EXPENSE = _rx(
    r"\b(?:travel|relocation|accommodation|hotel|food|meal|commute|conveyance|internet|mobile|phone)"
    r"\s+(?:\w+\s+)?$|यात्रा\s+$"
)
# English: an instruction to the candidate. Checked with _asks_candidate below.
_PAY_VERB_EN = _rx(r"\b(?:pay|deposit|transfer|send|purchase|buy|remit)\b")
_PAY_VERB_HI = _rx(
    r"\b(?:pay|payment|bhugtan|transfer)\s+(?:karo|karein|karna|kijiye|kare|kar do|kar dijiye)\b"
    r"|\b(?:bharo|bharein|bharna|bhar do|bhariye|bhejo|bhejein|bhej do|bhejna|bhejiye)\b"
    r"|\bjama\s+(?:karo|karein|karna|kijiye|kare|kar do|karne)\b"
    r"|(?:भुगतान|जमा|ट्रांसफर)\s+(?:करें|करना|कीजिए|करो|कर दें|करने)|भरें|भरना|भरिए|भेजें|भेजो|भेजिए"
)
_INSTRUCTION_BEFORE = _rx(
    r"(?:^|\b(?:please|kindly|must|to|and|but|so|or|then|now|just|first|simply|also)\s+)$"
    r"|\byou\s+(?:must|need to|have to|should|will have to|are required to)\s+$"
)
_MAX_WORDS_APART = 6


@dataclass(frozen=True)
class _Money:
    start: int
    end: int


def _money_spans(text: str) -> list[_Money]:
    spans = [_Money(a.start, a.end) for a in find_amounts(text)]
    spans += [_Money(m.start(), m.end()) for m in re.finditer(r"\[upi\]@\w+", text)]
    return spans


def _near(a_start: int, a_end: int, b: _Money, text: str) -> bool:
    if a_end <= b.start:
        return words_between(text, a_end, b.start) <= _MAX_WORDS_APART
    return words_between(text, b.end, a_start) <= _MAX_WORDS_APART


def _asks_candidate(text: str, m: re.Match[str]) -> bool:
    """English pay verbs count only as an instruction: "Pay Rs 200", "please pay", "you must pay".

    "We will pay you" and "pay you" are the employer paying, so they do not count.
    """
    if re.match(r"\s+(?:you|to you)\b", text[m.end() :], re.IGNORECASE):
        return False
    return bool(_INSTRUCTION_BEFORE.search(text[: m.start()]))


def payment_mentions(text: str) -> list[tuple[int, int]]:
    """Spans in one clause where the candidate is asked to pay money."""
    money = _money_spans(text)
    found: list[tuple[int, int]] = []
    for fee in _FEE_WORD.finditer(text):
        if _EXPENSE.search(text[: fee.start()]):
            continue
        for amount in money:
            if _near(fee.start(), fee.end(), amount, text):
                found.append((min(fee.start(), amount.start), max(fee.end(), amount.end)))
    verbs = [m for m in _PAY_VERB_EN.finditer(text) if _asks_candidate(text, m)]
    verbs += list(_PAY_VERB_HI.finditer(text))
    for verb in verbs:
        for amount in money:
            if _near(verb.start(), verb.end(), amount, text):
                found.append((min(verb.start(), amount.start), max(verb.end(), amount.end)))
    return [(a, b) for a, b in found if not negated_around(text, a, b)]


def pay_before_join(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        if is_warning(sentence.text):
            continue
        for clause in split_clauses(sentence):
            if payment_mentions(clause.text):
                hits.append(clause)
    return hits


# --- ASKS_SECRET ---------------------------------------------------------------------------

_SECRET = _rx(
    r"\b(?:otp|one[- ]time password|cvv|upi pin|mpin|atm pin|passwords?|passcode)\b"
    r"|(?<!\[)\bpin\b(?!\s?-?code|\])|पासवर्ड|ओटीपी|पिन(?! कोड)"
)
_SHARE_VERB = _rx(
    r"\b(?:share|send|tell|give|provide|forward|bhejo|bhej do|bhejein|batao|bataiye|bataye|btao|"
    r"de do|dijiye|reply with)\b|भेजें|भेजो|भेज दें|बताएं|बताओ|बताइए|दें|साझा कर"
)


def asks_secret(ctx: Context) -> list[Span]:
    return _noun_verb_check(ctx, _SECRET, _SHARE_VERB)


# --- FREE_EMAIL ----------------------------------------------------------------------------

COMPANY_RE = re.compile(
    r"\b(?:[A-Z][\w&.]*\s+){0,3}(?:&\s+)?[A-Z][\w&.]*\s+"
    r"(?:Pvt\.?\s+Ltd\.?|Private Limited|Ltd\.?|Limited|LLP|Inc\.?|Technologies|Solutions|Labs|"
    r"Services|Systems|Software|Analytics|Infotech|Studios?|Robotics|Foods|Logistics|Edtech|Co\.|"
    r"Consultancy|Textiles|Enterprises|Industries|Group|Corporation|Corp\.?)"
    r"|\b(?:company|organisation|organization)\s*[:\-]\s*[A-Z][\w&.]+"
    r"|\b(?:at|with|from|join)\s+(?!The\b|Our\b|Your\b|Data\b|Home\b)[A-Z][a-z]+[A-Z]\w+"
)


def free_email(ctx: Context) -> list[Span]:
    free = [m for m in EMAIL_RE.finditer(ctx.text) if is_free_email_domain(m.group("domain"))]
    if not free:
        return []
    names_company = (ctx.extraction is not None and ctx.extraction.company is not None) or bool(
        COMPANY_RE.search(ctx.text)
    )
    if not names_company:
        return []
    return [Span(m.group(0), m.start(), m.end()) for m in free]


# --- NO_INTERVIEW --------------------------------------------------------------------------

_NO_INTERVIEW = _rx(
    r"\bwithout (?:any |an )?interview|\bno interview(?! fee)|\binterview (?:is )?not (?:required"
    r"|needed)"
    r"|\bno need (?:for|of) (?:an |any )?interview|\bdirect(?:ly)? (?:selected|selection|joining"
    r"|hiring)"
    r"|\bselected without (?:applying|application)|\bwithout (?:any )?(?:application|applying)"
    r"|\bbina (?:kisi )?interview|\binterview ki (?:koi )?(?:zarurat|jarurat|zaroorat) nahi"
    r"|\binterview nahi hoga|बिना (?:किसी )?(?:इंटरव्यू|साक्षात्कार)|(?:इंटरव्यू"
    r"|साक्षात्कार) की (?:कोई )?(?:जरूरत|ज़रूरत) नहीं"
    r"|सीधा चयन"
)


def no_interview(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        if is_warning(sentence.text):
            continue
        for clause in split_clauses(sentence):
            for m in _NO_INTERVIEW.finditer(clause.text):
                # "We never select anyone without an interview"; Hindi and Hinglish negate at
                # the end: "bina interview ke selection nahi hota".
                if negated_around(clause.text, m.start(), m.end(), hindi_after_words=8):
                    continue
                hits.append(sentence)
                break
            if hits and hits[-1] is sentence:
                break
    return hits


# --- EARLY_ID_DOCS -------------------------------------------------------------------------

_ID_DOC = _rx(
    r"\b(?:aadhaa?r|pan card|pan number|pan\b|bank (?:account|details|passbook|statement)|passbook|"
    r"cancelled cheque|ifsc|account number)|\[(?:pan|aadhaar|account)\]|आधार|पैन|बैंक|पासबुक"
)
_SUBMIT_VERB = _rx(
    r"\b(?:send|share|provide|submit|upload|mail|email|forward|bhejo|bhejein|bhej do|de do"
    r"|dijiye)\b"
    r"|भेजें|भेजो|भेज दें|दें|साझा कर|अपलोड"
)
_LATER_STAGE = _rx(
    r"\bon (?:the )?joining day|\bat (?:the time of )?joining|\bduring onboarding"
    r"|\bon your first day"
    r"|\bafter (?:you )?(?:accept|joining|join)|\bjoining ke din|\bwill be collected"
    r"|जॉइनिंग के दिन|ज्वाइनिंग के दिन"
)


def early_id_docs(ctx: Context) -> list[Span]:
    return _noun_verb_check(
        ctx, _ID_DOC, _SUBMIT_VERB, skip_clause=lambda t: bool(_LATER_STAGE.search(t))
    )


# --- UNREAL_PAY ----------------------------------------------------------------------------

_LOW_EFFORT = _rx(
    r"data entry|typing|part[- ]time|work from home|ghar baithe|like (?:youtube )?videos|liking|"
    r"\b[1-3] (?:hours?|ghante)|no experience|घर से|घर बैठे|डेटा एंट्री"
)


def unreal_pay(ctx: Context) -> list[Span]:
    limits = ctx.unreal_pay
    low_effort = bool(_LOW_EFFORT.search(ctx.text))
    hits: list[Span] = []
    for sentence in ctx.sentences:
        fees = [
            m
            for c in split_clauses(sentence)
            for m in _offset(payment_mentions(c.text), c, sentence)
        ]
        for amount in find_amounts(sentence.text):
            if any(a <= amount.start < b for a, b in fees):
                continue  # this amount is a fee the candidate pays, not pay
            value = amount.value or 0
            too_high = (
                (amount.period == "hour" and value >= limits.per_hour)
                or (amount.period == "day" and value >= limits.per_day)
                or (amount.period == "week" and value >= limits.per_week)
                or (
                    amount.period == "month" and low_effort and value >= limits.per_month_low_effort
                )
            )
            if too_high:
                hits.append(sentence)
                break
    return hits


def _offset(spans: list[tuple[int, int]], clause: Span, sentence: Span) -> list[tuple[int, int]]:
    shift = clause.start - sentence.start
    return [(a + shift, b + shift) for a, b in spans]


# --- PRESSURE ------------------------------------------------------------------------------

_PRESSURE = _rx(
    r"\bwithin (?:\d{1,2}|one|two|a few) (?:hours?|hrs?|minutes?|mins?)\b|\bwithin (?:a|one) day\b"
    r"|\b(?:by|before) (?:tonight|today|end of (?:the )?day|eod)\b|\btoday itself\b|\bimmediately\b"
    r"|\bright now\b|\basap\b|\blast chance\b|\boffer (?:will )?(?:expire|lapse|be cancell?ed"
    r"|be withdrawn)"
    r"|\b(?:seat|slot|offer|selection) will be (?:cancell?ed|given to|lost)|\blimited (?:seats"
    r"|slots)\b"
    r"|\burgent(?:ly)?\b|\bhurry\b|\bvalid (?:only )?for (?:\d{1,2}|24|48) hours\b"
    r"|\bregister today\b"
    r"|\bjoin today\b|\baaj hi\b|\baaj raat\b|\bkal tak\b|\bturant\b|\bjaldi\b|\bwarna\b"
    r"|\bseat (?:cancel|chali)|आज ही|तुरंत|नहीं तो|रद्द हो जाएगा|जल्दी|घंटे के (?:अंदर|भीतर)"
)
_NO_RUSH = _rx(r"\bno rush\b|\btake your time\b|\bno deadline\b|कोई जल्दी नहीं")


def pressure(ctx: Context) -> list[Span]:
    return [s for s in ctx.sentences if _PRESSURE.search(s.text) and not _NO_RUSH.search(s.text)]


# --- CHAT_ONLY -----------------------------------------------------------------------------

_APP = r"(?:whats\s?app|telegram|व्हाट्सएप|व्हाट्सऐप|टेलीग्राम)"
_ONLY = r"(?:only|sirf|keval|kewal|bas|just|केवल|सिर्फ)"
_CHAT_ONLY = _rx(
    rf"{_APP}\W+(?:\w+\W+){{0,3}}?{_ONLY}\b|{_ONLY}\W+(?:\w+\W+){{0,3}}?{_APP}"
    rf"|interview (?:will be )?(?:on|via|over|through) {_APP}|{_APP} (?:pe|par|pr|on) interview"
)


def chat_only(ctx: Context) -> list[Span]:
    return [s for s in ctx.sentences if _CHAT_ONLY.search(s.text)]


RULE_CHECKS: dict[str, RuleCheck] = {
    "PAY_BEFORE_JOIN": pay_before_join,
    "ASKS_SECRET": asks_secret,
    "FREE_EMAIL": free_email,
    "NO_INTERVIEW": no_interview,
    "EARLY_ID_DOCS": early_id_docs,
    "UNREAL_PAY": unreal_pay,
    "PRESSURE": pressure,
    "CHAT_ONLY": chat_only,
}
