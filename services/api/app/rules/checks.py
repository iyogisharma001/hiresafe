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
    is_conditional_or_warning,
    is_negated,
    split_clauses,
    split_sentences,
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


def _noun_verb_check(
    ctx: Context,
    noun: re.Pattern[str],
    verb: re.Pattern[str],
    *,
    skip_clause: Callable[[str], bool] | None = None,
) -> list[Span]:
    """Fire when a clause has the noun, its sentence has the verb, and neither clause is negated.

    The negation and warning checks look only at the clause with the noun and the clause with
    the verb, so "We never charge any fee, only a deposit of Rs 2,000" still fires on "deposit".
    """
    hits: list[Span] = []
    for sentence in ctx.sentences:
        clauses = split_clauses(sentence)
        verb_clauses = [c for c in clauses if verb.search(c.text)]
        for clause in clauses:
            if not noun.search(clause.text):
                continue
            if skip_clause and skip_clause(clause.text):
                continue
            candidates = [clause] if verb.search(clause.text) else verb_clauses
            fired = False
            for verb_clause in candidates:
                both = {clause.text, verb_clause.text}
                if any(is_negated(t) or is_conditional_or_warning(t) for t in both):
                    continue
                hits.append(clause)
                fired = True
                break
            if fired:
                continue
            # "Never share your OTP with strangers, but send it to our HR": a later clause asks
            # for the same thing by pronoun, so the warning does not cancel the request.
            for other in verb_clauses:
                refers_back = other.start > clause.start and _PRONOUN.search(other.text)
                blocked = is_negated(other.text) or is_conditional_or_warning(other.text)
                if refers_back and not blocked:
                    hits.append(other)
                    break
    return hits


_PRONOUN = re.compile(r"(?i)\b(?:it|them|this|that|ise|use|unhe)\b|इसे|उसे|वह")


# --- PAY_BEFORE_JOIN -----------------------------------------------------------------------

_FEE_NOUN = _rx(
    r"\b(?:fees?|deposit|charges?|registration|processing|onboarding fee|joining kit|starter kit|"
    r"training kit|kit|security amount|refundable amount)\b|शुल्क|फीस|जमा राशि|रजिस्ट्रेशन|किट"
)
_PAY_VERB = _rx(
    r"\b(?:pay|paying|payment|deposit|transfer|purchase|buy|bharna|bharo|bharein|jama|bhejo|bhejna|"
    r"bhejein|is required|required to)\b|भुगतान|जमा|भेजें|भरें|खरीद"
)
# The company pays the candidate, not the other way round.
_COMPANY_PAYS = _rx(
    r"\b(?:we|company|employer) (?:will |shall )?(?:pay|transfer|deposit|credit|reimburse|bear"
    r"|cover)|"
    r"\bpay you\b|reimburs|stipend|salary|\bctc\b|\bearn|bonus|vetan|वेतन|स्टाइपेंड|सैलरी"
)


def _has_amount_or_upi(text: str) -> bool:
    return bool(find_amounts(text)) or "[upi]@" in text


def pay_before_join(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        clauses = split_clauses(sentence)
        for clause in clauses:
            t = clause.text
            has_fee = bool(_FEE_NOUN.search(t))
            has_pay = bool(_PAY_VERB.search(t))
            has_money = _has_amount_or_upi(t)
            # A fee with an amount or a pay verb, or a pay verb with an amount.
            direct = (has_fee and (has_money or has_pay)) or (has_pay and has_money)
            # The amount may also sit in a neighbouring clause of the same sentence.
            nearby = has_fee and any(_has_amount_or_upi(c.text) for c in clauses)
            if not (direct or nearby):
                continue
            if _COMPANY_PAYS.search(t) or is_negated(t) or is_conditional_or_warning(t):
                continue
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
    return [s for s in ctx.sentences if _NO_INTERVIEW.search(s.text)]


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
        if _FEE_NOUN.search(sentence.text) and not _COMPANY_PAYS.search(sentence.text):
            continue
        for amount in find_amounts(sentence.text):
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
