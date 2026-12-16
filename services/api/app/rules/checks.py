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
    split_units,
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


# --- Who is acting --------------------------------------------------------------------------
# The scam rules are about what the candidate is asked to do. When customers, users or clients
# act ("customers buy laptops from our site", "users enter a PIN"), or the verb describes the
# product being built ("build a form where you enter a password"), it is ordinary job content.
_THIRD_PARTY = re.compile(
    r"(?i)\b(?:customers?|users?|end[- ]users?|clients?|buyers?|shoppers?|visitors?|consumers?|"
    r"merchants?|sellers?|people|members|patients|subscribers|players|grahak)\b"
    r"|ग्राहक|ग्राहकों|उपयोगकर्ता|उपयोगकर्ताओं|यूज़र|यूजर|लोग"
)
_RELATIVE = re.compile(
    r"(?i)\b(?:where|that|which|who|whom|so that|lets?|allows?|enables?)\b"
    r"|\b(?:jisme|jismein|jahan|jahaan|jisse|jinhe|jo)\b|जिसमें|जिससे|जहां|जहाँ|(?:^|\s)जो(?:\s|$)"
)
_BUILD = re.compile(
    r"(?i)\b(?:build|develop|design|create|implement|code|test|maintain|integrate|launch|"
    r"banao|banayein|likho)\b|बनाएं|बनाओ|विकसित|डिज़ाइन|डिजाइन"
)
_ACTOR_WINDOW = 8


def candidate_acts(text: str, verb_start: int) -> bool:
    """False when someone other than the candidate does the verb at verb_start."""
    before = text[:verb_start]
    if _THIRD_PARTY.search(" ".join(before.split()[-_ACTOR_WINDOW:])):
        return False
    relatives = list(_RELATIVE.finditer(before))
    if not relatives:
        return True
    head = before[: relatives[-1].start()]
    # "customers ki madad karenge jo ... order karte hain": the relative clause belongs to them.
    if _THIRD_PARTY.search(" ".join(head.split()[-4:])):
        return False
    return not _BUILD.search(head)


def _active_verbs(clause: Span, verb: re.Pattern[str]) -> list[re.Match[str]]:
    """Verb matches the candidate is asked to do, not negated by the words right around them."""
    return [
        m
        for m in verb.finditer(clause.text)
        if not negated_around(clause.text, m.start(), m.end())
        and candidate_acts(clause.text, m.start())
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
# Decide who pays whom. The candidate is the payer when a unit (a clause split only at strong
# breaks, so "Registration fee: Rs 999 only" stays together) has one of:
#   A) a fee word next to an amount: "registration fee of Rs 1,500", "Rs 2,000 deposit",
#   B) an instruction to pay next to an amount: "Pay Rs 200", "999 rupay bhejo", "भुगतान करें",
#   C) "payment of <amount>" after an instruction: "Complete the payment of Rs 1,499",
#   D) an obligation after an amount: "Rs 2,000 must be paid", "Rs 2,000 dene honge", "lagenge".
# It does not count when the employer is the payer ("We are happy to pay Rs 20,000", "The
# company will deposit Rs 15,000"), when the fee itself is negated ("no fee"), or in a warning.
# Salary, earning, free, reimbursed or "if" elsewhere in the unit do not cancel a payment.

_FEE_WORD = _rx(
    r"\b(?:fees?|charges?|deposit|security amount|refundable amount|registration amount|"
    r"joining amount)\b|शुल्क|फीस|जमा राशि|चार्ज"
)
# Costs the employer usually reimburses; a charge for these is not a hiring fee.
_EXPENSE = _rx(
    r"\b(?:travel|relocation|accommodation|hotel|food|meal|commute|conveyance|internet|mobile|phone)"
    r"\s+(?:\w+\s+)?$|यात्रा\s+$"
)
# "deposit" used as a verb ("will deposit Rs 15,000", "deposit karegi") is not a fee.
_DEPOSIT_AS_VERB_BEFORE = _rx(r"\b(?:will|shall|would|can|to|we|they|company)\s+$")
_DEPOSIT_AS_VERB_AFTER = _rx(
    r"^\s+(?:your|in|into|it|the salary|the stipend|karegi|karega|karenge|kar|kiya|ki jayegi"
    r"|hoga|hogi)\b"
)
# Not followed by another Devanagari letter. The danda (U+0964, U+0965) may follow.
_HINDI_END = r"(?![\u0900-\u0963\u0966-\u097F])"
_PAY_VERB_EN = _rx(r"\b(?:pay|deposit|transfer|send|purchase|buy|remit)\b")
_PAY_VERB_HI = _rx(
    r"\b(?:pay|payment|bhugtan|transfer)\s+(?:karo|karein|karna|kijiye|kare|kar do|kar dijiye)\b"
    r"|\b(?:bharo|bharein|bharna|bhar do|bhariye|bhejo|bhejein|bhej do|bhejna|bhejiye)\b"
    r"|\bjama\s+(?:karo|karein|karna|kijiye|kare|kar do|karne)\b"
    rf"|(?:भुगतान|जमा|ट्रांसफर)\s+(?:करें|करना|कीजिए|करो|कर दें|करने){_HINDI_END}"
    rf"|(?:भरें|भरना|भरिए|भेजें|भेजो|भेजिए){_HINDI_END}"
)
_INSTRUCTION_BEFORE = _rx(
    r"(?:^|\b(?:please|kindly|must|to|and|but|so|or|then|now|just|first|simply|also)\s+)$"
    r"|\byou\s+(?:must|need to|have to|should|will have to|are required to)\s+$"
)
# C: "payment of <amount>" counts only after an instruction to the candidate.
_PAYMENT_OF = _rx(
    r"\b(?:complete|make|do|clear|submit|finish|process|initiate)\s+(?:the\s+|a\s+|your\s+)?"
    r"(?:\w+\s+)?payment\s+of\b"
    r"|\bpayment\s+(?:complete|puri|poori|done|clear)\s+(?:karo|karein|kijiye|kar do|kare)\b"
    rf"|भुगतान\s+(?:पूरा|पूर्ण)\s+(?:करें|करो|कीजिए|कर दें){_HINDI_END}"
)
# D: an obligation right after the amount.
_MUST_BE_PAID = _rx(
    r"^\s*(?:\w+\s+)?(?:must|has to|have to|needs to|need to|is to|are to|should) be paid\b"
    r"|^\s*(?:is|are) (?:payable|to be paid)\b"
    r"|^\s*(?:\w+\s+)?(?:dene|dena|bharne|bharna|jama karne|jama karna)"
    r" (?:honge|hoga|padenge|padega)\b"
    r"|^\s*(?:\w+\s+)?(?:lagega|lagenge|lagegi|lagta hai|lagte hain)\b"
    rf"|^\s*(?:\S+\s+)?(?:देने|देना|भरने|भरना|जमा करने|जमा करना) (?:होंगे|होगा|पड़ेंगे|पड़ेगा){_HINDI_END}"
    rf"|^\s*(?:\S+\s+)?(?:लगेंगे|लगेगा|लगेगी){_HINDI_END}"
)
# Who is talking about paying: the employer ("we", "the company") or the candidate ("you").
_EMPLOYER_SUBJECT = _rx(
    r"\b(?:we|the company|company|employer|our company|our team|organisation|organization|hum)\b"
    r"|कंपनी|(?:^|\s)हम(?:\s|$)"
)
_CANDIDATE_SUBJECT = _rx(r"\b(?:you|candidates?|aap|aapko)\b|आप|आपको")
_EMPLOYER_PAY_VERB = _rx(
    r"\b(?:pay|deposit|credit|transfer|give|send)\b|\b(?:denge|karegi|karega|karenge)\b"
    r"|करेगी|करेंगे|करेगा|देंगे"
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


def _employer_pays(text: str) -> bool:
    """True when the employer is the subject paying ("We are happy to pay", "Company ... karegi").

    The last subject named wins, so "We need you to pay Rs 500" is still the candidate paying.
    """
    employer = [m.start() for m in _EMPLOYER_SUBJECT.finditer(text)]
    if not employer or not _EMPLOYER_PAY_VERB.search(text):
        return False
    candidate = [m.start() for m in _CANDIDATE_SUBJECT.finditer(text)]
    # "aapke bank account me" names the candidate as receiver, not as subject.
    candidate = [c for c in candidate if not re.match(r"(?i)aapke|आपके|your", text[c:])]
    return max(employer) > max(candidate, default=-1)


def _asks_candidate(text: str, m: re.Match[str]) -> bool:
    """English pay verbs count only as instructions: "Pay Rs 200", "please pay", "you must pay"."""
    if re.match(r"\s+(?:you|to you)\b", text[m.end() :], re.IGNORECASE):
        return False
    return bool(_INSTRUCTION_BEFORE.search(text[: m.start()]))


def _is_fee_word(text: str, m: re.Match[str]) -> bool:
    if _EXPENSE.search(text[: m.start()]):
        return False
    deposit_as_verb = m.group(0).lower() == "deposit" and bool(
        _DEPOSIT_AS_VERB_BEFORE.search(text[: m.start()])
        or _DEPOSIT_AS_VERB_AFTER.search(text[m.end() :])
    )
    return not deposit_as_verb


def payment_mentions(text: str) -> list[tuple[int, int]]:
    """Spans in one unit where the candidate is asked to pay money."""
    if _employer_pays(text):
        return []
    money = _money_spans(text)
    found: list[tuple[int, int]] = []
    triggers = [m for m in _FEE_WORD.finditer(text) if _is_fee_word(text, m)]
    triggers += [m for m in _PAY_VERB_EN.finditer(text) if _asks_candidate(text, m)]
    triggers += list(_PAY_VERB_HI.finditer(text))
    triggers += list(_PAYMENT_OF.finditer(text))
    for trigger in triggers:
        for amount in money:
            if _near(trigger.start(), trigger.end(), amount, text):
                found.append((min(trigger.start(), amount.start), max(trigger.end(), amount.end)))
    for amount in money:
        if _MUST_BE_PAID.search(text[amount.end :]):
            found.append((amount.start, amount.end))
    return [(a, b) for a, b in found if not negated_around(text, a, b)]


def has_payment_request(text: str) -> bool:
    """A clear fee or a request for the candidate to pay, even without an amount.

    Used to verify LLM payment claims that name no amount.
    """
    if _employer_pays(text):
        return False
    if any(_is_fee_word(text, m) for m in _FEE_WORD.finditer(text)):
        return True
    if any(_asks_candidate(text, m) for m in _PAY_VERB_EN.finditer(text)):
        return True
    return bool(_PAY_VERB_HI.search(text) or _PAYMENT_OF.search(text))


def pay_before_join(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        # A penalty for leaving early is BOND_OR_PENALTY, not a fee to join.
        if is_warning(sentence.text) or leaving_early_penalty(sentence.text):
            continue
        for unit in split_units(sentence):
            if payment_mentions(unit.text):
                hits.append(unit)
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


# Typing a secret into their form or link is the same as sharing it: "enter the OTP in the form
# below", "fill in your UPI PIN on the payment page". Entering an OTP to log in is normal.
_ENTER_VERB = _rx(
    r"\b(?:enter|fill(?:\s+in|\s+up)?|type|submit|input|key\s+in|put)\b"
    r"|\b(?:fill|type|enter|daalo|dalo|daal do|likho)\s*(?:karo|karein|kijiye|kar do)?\b"
    r"|दर्ज कर[\u0900-\u097F]*|डालें|डालो|भरें|भरो|टाइप कर[\u0900-\u097F]*|लिखें"
)
_THEIR_FORM_OR_PURPOSE = _rx(
    r"\b(?:form|google form|link|page|below|reply|chat|whatsapp|confirm|verify|verification|"
    r"receive|stipend|salary|selection|activate)\b|फ़ॉर्म|फॉर्म|लिंक|पेज|पुष्टि|सत्यापन|स्टाइपेंड"
)
_LOGIN = _rx(r"\b(?:log\s?in|login|sign\s?in|signin)\b|लॉग इन|लॉगिन|साइन इन")


def _secret_typed_into_form(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        t = sentence.text
        if is_warning(t) or _LOGIN.search(t) or not _SECRET.search(t):
            continue
        if not _THEIR_FORM_OR_PURPOSE.search(t):
            continue
        if any(
            not negated_around(t, m.start(), m.end())
            and candidate_acts(t, m.start())
            and _secret_is_object(t, m)
            for m in _ENTER_VERB.finditer(t)
        ):
            hits.append(sentence)
    return hits


def _secret_is_object(t: str, verb: re.Match[str]) -> bool:
    """The secret must be what is typed: within 4 words of the verb and in the same clause
    ("apna OTP fill karo", "enter the OTP"), not across a "where / jahan / जहां" boundary
    ("OTP page ke test cases likho jahan users PIN enter karte hain")."""
    before_text = t[: verb.start()]
    after_text = t[verb.end() :]
    rel_before = list(_RELATIVE.finditer(before_text))
    if rel_before:
        before_text = before_text[rel_before[-1].end() :]
    rel_after = _RELATIVE.search(after_text)
    if rel_after:
        after_text = after_text[: rel_after.start()]
    before = " ".join(before_text.split()[-4:])
    after = " ".join(after_text.split()[:4])
    return bool(_SECRET.search(before) or _SECRET.search(after))


def asks_secret(ctx: Context) -> list[Span]:
    return _noun_verb_check(ctx, _SECRET, _SHARE_VERB) + _secret_typed_into_form(ctx)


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
    # "You don't need to attend any interview", "interview dene ki zarurat nahi": the negation is
    # part of the signal here, so it sits inside the pattern.
    r"|\b(?:don't|do not|won't|will not)\s+(?:need|have)\s+to\s+(?:attend|give|face|clear|take"
    r"|appear (?:for|in))\s+(?:any |an |the )?interview"
    r"|\bno need to (?:attend|give|face|clear|take|appear (?:for|in)) (?:any |an |the )?interview"
    r"|\binterview (?:dene|dena|attend karne) ki (?:koi )?(?:zarurat|jarurat|zaroorat) nahi"
    r"|(?:इंटरव्यू|साक्षात्कार) (?:देने|में शामिल होने) की (?:कोई )?(?:जरूरत|ज़रूरत|ज़रूरत) नहीं"
    # "No technical round": the negation is the signal, as above.
    r"|\bno (?:technical|tech|coding|aptitude) (?:round|test)s?\b"
    r"|\bwithout (?:any |a )?(?:technical|tech|coding) (?:round|test)"
    r"|\b(?:technical|tech|coding) (?:round|test) (?:is )?not (?:required|needed)"
    r"|\btechnical round nahi|कोई तकनीकी (?:राउंड|परीक्षा) नहीं|तकनीकी राउंड की (?:जरूरत|ज़रूरत) नहीं"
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
    r"cancelled cheque|ifsc|account number|upi id|upi address|vpa)|\[(?:pan|aadhaar|account)\]"
    r"|आधार|पैन|बैंक|पासबुक"
)
_SUBMIT_VERB = _rx(
    r"\b(?:send|share|provide|submit|upload|mail|email|forward|fill(?:\s+in)?|enter|bhejo|bhejein"
    r"|bhej do|de do|dijiye)\b"
    r"|भेजें|भेजो|भेज दें|दें|साझा कर|अपलोड|भरें"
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
            m for c in split_units(sentence) for m in _offset(payment_mentions(c.text), c, sentence)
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


# Something the sender promises to do within a time ("offer letter issued within 48 hours", "we
# will send it within a day") is not pressure on the student. English puts the verb before the
# time; Hindi and Hinglish put it after.
_SENDER_ACTS_BEFORE = _rx(
    r"\b(?:issued|sent|shared|delivered|processed|provided|released|dispatched|emailed|credited|"
    r"we will (?:send|share|issue|email|provide|process|release)|you will (?:receive|get))\b"
    r"(?:\W+\w+){0,5}\W+$"
)
_SENDER_ACTS_AFTER = _rx(
    r"^(?:\W+\S+){0,6}?\W+(?:भेजा जाएगा|भेज दिया जाएगा|जारी किया जाएगा|दिया जाएगा|"
    r"bhej diya jayega|bheja jayega|mil jayega|de diya jayega)"
)


def _student_deadline(text: str, m: re.Match[str]) -> bool:
    return not (
        _SENDER_ACTS_BEFORE.search(text[: m.start()]) or _SENDER_ACTS_AFTER.search(text[m.end() :])
    )


def pressure(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for s in ctx.sentences:
        if _NO_RUSH.search(s.text):
            continue
        if any(_student_deadline(s.text, m) for m in _PRESSURE.finditer(s.text)):
            hits.append(s)
    return hits


# --- FEE_MENTIONED -------------------------------------------------------------------------
# The program charges a fee but gives no amount: "Course fee: applicable", "a nominal fee applies",
# "fees payable after registration", "20% off the course fee". Not when there is no fee, the fee is
# a company's charge to its clients, the employer pays, or the sentence is a warning. If the amount
# is stated anywhere (PAY_BEFORE_JOIN), only PAY_BEFORE_JOIN counts (see app.rules.engine).

_FEE_N = r"(?:fees?|charges?|cost)"
_FEE_NO_AMOUNT = _rx(
    # Label with a non-amount value: "Course Fee: Applicable", "Training Charges - payable".
    r"\b(?:program(?:me)?|training|course|registration|enrol(?:l)?ment|joining|internship|tuition)"
    rf"\s+{_FEE_N}\s*(?:structure\s*)?[:\-–]?\s*(?:is\s+|are\s+)?"
    r"(?:applicable|applies|apply|payable|extra|charged|varies|vary)\b"
    r"|\bfee\s+structure\s*(?:is\s*)?applicable\b"
    # "A nominal joining fee applies", "a small registration fee will apply".
    r"|\b(?:nominal|small|minimal|token|one-time|minor)\s+(?:\w+\s+)?(?:fees?|charges?)\s+"
    r"(?:applies|apply|will apply|is charged|are charged|is applicable|are applicable|is payable)\b"
    # "Fees become payable once you pre-register".
    r"|\b(?:fees?|charges?)\s+(?:are\s+|is\s+|will be\s+|become\s+|becomes\s+)?"
    r"(?:applicable|payable|charged|collected|due)\s+(?:after|on|upon|at|once)\b"
    # "the applicable training fees".
    r"|\bapplicable\s+(?:program(?:me)?\s+|training\s+|course\s+)?(?:fees?|charges?)\b"
    # A discount on a fee that is never stated: "20% off the course fee".
    r"|\b\d{1,3}\s?%\s+(?:off\s+|(?:discount|scholarship|grant|waiver|concession)\s+"
    r"(?:on|in|off|for)\s+)"
    rf"(?:the\s+|your\s+)?(?:\w+\s+){{0,2}}(?:{_FEE_N}|price)\b"
    # "The internship fee varies by domain".
    r"|\b(?:fees?|cost)\s+(?:varies|vary|depends|depend)\b"
    # Hinglish and Hindi.
    r"|\bfees?\s+(?:lagegi|lagega|lagti hai|lagenge|apply hogi|applicable hai|deni hogi"
    r"|dena hoga)\b"
    r"|(?:शुल्क|फीस)\s+(?:लागू|लगेगा|लगेगी|लगेंगे|देना होगा|देनी होगी)"
)
_NO_FEE_VALUE = _rx(
    rf"{_FEE_N}\s*[:\-–]\s*(?:none|nil|zero|0\b|free|waived|n/?a\b|not applicable|nahi|कोई नहीं)"
)
_CLIENT_FEES = _rx(r"\b(?:clients?|customers?|businesses)\b")


def fee_mentioned(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        if is_warning(sentence.text):
            continue
        for unit in split_units(sentence):
            t = unit.text
            if _money_spans(t) or _NO_FEE_VALUE.search(t) or _CLIENT_FEES.search(t):
                continue
            if _employer_pays(t) or re.search(r"(?i)\breimburs", t):
                continue
            if any(not negated_around(t, m.start(), m.end()) for m in _FEE_NO_AMOUNT.finditer(t)):
                hits.append(unit)
    return hits


# --- Programs that say nothing about fees ----------------------------------------------------

_PROGRAM = _rx(
    r"\b(?:training|internship|upskilling|skills?\s+development|certification|certified|bootcamp|"
    r"placement)\s+(?:(?:&|and)\s+\w+\s+)?(?:program(?:me)?|initiative|course|drive)\b"
    r"|\b(?:this|the|our)\s+program(?:me)?\b|(?:प्रशिक्षण|इंटर्नशिप)\s+कार्यक्रम"
)
# Only real statements about a fee the student pays count as fee information. "Feel free",
# "free time", "paid internship" or a stipend "payment" say nothing about such a fee.
_FEE_NOUN_INFO = _rx(
    r"\b(?:fees?|charges?|tuition|deposit)\b"
    r"|\b(?:program(?:me)?|course|training|internship|enrol(?:l)?ment|registration)\s+(?:cost|price)\b"
    r"|शुल्क|फीस"
)
_FREE_OF_CHARGE = _rx(
    r"\bfree of (?:cost|charge)\b|\b(?:at\s+)?no (?:cost|charge)\b"
    r"|\b(?:is|are|it's|its|completely|totally|absolutely|entirely|bilkul)\s+free\b"
    r"(?!\s+(?:time|food|lunch|meals?|wi-?fi|snacks|parking|transport|of\s+mind))"
    r"|\bfree hai\b|\bfree\s+(?:program(?:me)?|course|training|internship)\b"
    r"|निःशुल्क|नि:शुल्क|मुफ्त\s+(?:है|हैं)"
)


def program_without_fee_info(text: str) -> bool:
    """A training or internship program that says nothing about a fee the student pays."""
    if not _PROGRAM.search(text):
        return False
    says_something = (
        _FEE_NOUN_INFO.search(text)
        or _FREE_OF_CHARGE.search(text)
        or has_payment_request(text)
        or any(_FEE_NO_AMOUNT.finditer(text))
    )
    return not says_something


# --- CHAT_ONLY -----------------------------------------------------------------------------

_APP = r"(?:whats\s?app|telegram|व्हाट्सएप|व्हाट्सऐप|टेलीग्राम)"
_ONLY = r"(?:only|sirf|keval|kewal|bas|just|केवल|सिर्फ)"
_CHAT_ONLY = _rx(
    rf"{_APP}\W+(?:\w+\W+){{0,3}}?{_ONLY}\b|{_ONLY}\W+(?:\w+\W+){{0,3}}?{_APP}"
    rf"|interview (?:will be )?(?:on|via|over|through) {_APP}|{_APP} (?:pe|par|pr|on) interview"
)


def chat_only(ctx: Context) -> list[Span]:
    return [s for s in ctx.sentences if _CHAT_ONLY.search(s.text)]


# --- TASK_EARNING ----------------------------------------------------------------------------
# Paid per like, review, rating, subscription or task, or paid daily for them, or asked to prepay
# to "unlock" tasks. A monthly stipend for social media, content or app-testing work is not this.

_TASK_ACTIVITY = _rx(
    r"\blik(?:e|es|ing)\s+(?:\w+\s+){0,2}(?:posts?|videos?|pages?|photos?|reels?)\b"
    r"|\b(?:posts?|videos?|pages?|photos?|reels?)\s+(?:you\s+)?like\b"
    r"|\b(?:writ(?:e|ing)|post(?:ing)?|giv(?:e|ing)|leav(?:e|ing))\s+(?:\d-star\s+|five-star\s+|"
    r"positive\s+|fake\s+)?(?:reviews?|ratings?)\b"
    r"|\brat(?:e|ing)\s+(?:\w+\s+)?(?:hotels?|products?|apps?|restaurants?|movies?|sellers?)\b"
    r"|\bsubscrib(?:e|ing)\s+(?:to\s+)?(?:\w+\s+)?(?:channels?|youtube)\b"
    r"|\bfollow(?:ing)?\s+(?:\w+\s+)?(?:accounts?|pages?|profiles?)\b"
    r"|\b(?:like|review|subscribe)\s+(?:karo|karne|karke|likho|likhne)\b|\bhar\s+(?:like|review)\b"
    r"|लाइक|रिव्यू|सब्सक्राइब|रेटिंग"
)
_UNIT = r"(?:tasks?|likes?|reviews?|ratings?|videos?|posts?|subscriptions?|channels?|follows?)"
_PER_TASK_PAY = _rx(
    rf"\b(?:per|for each|for every|each|every|a)\s+(?:\w+\s+)?{_UNIT}\b"
    rf"|\bhar\s+{_UNIT}\b|हर\s+(?:रिव्यू|लाइक|टास्क|वीडियो|पोस्ट)"
)
_DAILY_PAY = _rx(
    r"\b(?:earn|kamao|kamaye|kamaiye|get paid|income|payouts?|milenge)\b.{0,40}?"
    r"\b(?:daily|per day|a day|every day|every evening|roz|rozana)\b"
    r"|\b(?:daily|roz)\b.{0,30}?\b(?:earn|kamao|income)\b|कमाएं|कमाई|प्रतिदिन"
)
# Writing or reviewing for the company's own blog or site is ordinary content work.
_OWN_CONTENT = _rx(
    r"\b(?:for|on|in)\s+(?:our|the company's|the|company)\s+(?:own\s+)?(?:blog|website|site|"
    r"magazine|newsletter|publication)\b|\bhamare blog\b|\bblog ke liye\b|हमारे ब्लॉग"
)
_REVIEW_WORK = _rx(r"\b(?:reviews?|ratings?|review|likho|likhne)\b|रिव्यू|रेटिंग")
# The payment must be FOR unlocking tasks: "deposit Rs 500 to unlock the VIP task level",
# "deposit karo, phir tasks unlock honge", "टास्क अनलॉक करने के लिए ... जमा करें". "Pay", "level"
# and "upgrade" in one sentence ("we pay above entry level and help you upgrade") are not enough.
_TASK_NOUN = r"(?:tasks?|vip(?:\s+task)?|task\s+(?:level|wallet|account)s?|टास्क)"
_UNLOCK = r"(?:unlock|activate|upgrade|अनलॉक)"
# Whole words only: "payment link" is not "pay" (decision 64).
_PREPAY_VERB = r"(?:(?:pay|deposit|recharge|invest|jama|bharo)\b|जमा|भुगतान|रिचार्ज)"
_PAY_TO_UNLOCK = _rx(
    rf"(?P<v1>\b{_PREPAY_VERB}).{{0,50}}?\b(?:to|for|then|phir|so)\b.{{0,25}}?"
    rf"(?:{_UNLOCK}\b.{{0,30}}?{_TASK_NOUN}|{_TASK_NOUN}.{{0,15}}?{_UNLOCK})"
    rf"|(?:{_TASK_NOUN}.{{0,15}}?{_UNLOCK}|{_UNLOCK}\b.{{0,30}}?{_TASK_NOUN}).{{0,30}}?"
    rf"(?:के लिए|ke liye|\bby\b).{{0,40}}?(?P<v2>{_PREPAY_VERB}|paying|depositing|recharging)"
)


def _candidate_pays_to_unlock(t: str) -> bool:
    for m in _PAY_TO_UNLOCK.finditer(t):
        group = "v1" if m.group("v1") else "v2"
        start, end = m.span(group)
        if not negated_around(t, start, end) and candidate_acts(t, start):
            return True
    return False


def task_earning(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        t = sentence.text
        if is_warning(t):
            continue
        activities = [
            m
            for m in _TASK_ACTIVITY.finditer(t)
            if candidate_acts(t, m.start())
            and not (_REVIEW_WORK.search(m.group(0)) and _OWN_CONTENT.search(t))
        ]
        paid_tasks = activities and (
            (_PER_TASK_PAY.search(t) and _money_spans(t)) or _DAILY_PAY.search(t)
        )
        if paid_tasks or _candidate_pays_to_unlock(t):
            hits.append(sentence)
    return hits


# --- BUY_EQUIPMENT ---------------------------------------------------------------------------
# The candidate must buy a laptop or kit from a vendor or link the sender chooses, even with no
# amount and a promise of a refund. Not when the company ships it or the student uses their own.

_BUY = _rx(
    r"\b(?:buy|purchase|order|procure|kharid(?:na|o|ein|iye|ni)?|kharid\s+sak\w*|order\s+kar\w*)\b"
    r"|खरीद[\u0900-\u097F]*|ऑर्डर\s+कर[\u0900-\u097F]*"
)
_EQUIPMENT = _rx(
    r"\b(?:laptops?|(?:starter |training |joining |device )?kits?|devices?|headsets?|computers?|"
    r"phones?|tablets?|software licen[cs]es?)\b|लैपटॉप|किट|डिवाइस"
)
_CHOSEN_SOURCE = _rx(
    r"\bfrom\s+(?:our|the|this|a|an)?\s*(?:authori[sz]ed\s+|approved\s+|partner\s+|recommended\s+|"
    r"designated\s+|official\s+)?(?:vendors?|partners?|suppliers?|stores?|shops?|sellers?|dealers?|"
    r"links?|websites?|portals?)\b"
    r"|\b(?:through|via|using|on)\s+(?:the\s+|this\s+)?(?:link|website|portal|url)\b"
    r"|\bonly from\b|\bvendor\b|https?://|\b(?:is|ye|diye gaye)\s+link\b"
    r"|\b(?:hamare|is|iss|ye)\s+(?:vendor|store|shop|seller|website|dukaan)\s+se\b"
    r"|दिए गए लिंक|लिंक से|हमारे (?:विक्रेता|वेंडर|स्टोर|वेबसाइट|दुकान)"
)
_EQUIP_N = r"(?:laptops?|kits?|devices?|headsets?|computers?|phones?|tablets?|equipment)"
# Only the company providing the EQUIPMENT cancels the rule. "We will give you a full refund"
# does not: the candidate still pays first.
_COMPANY_PROVIDES = _rx(
    r"\b(?:we|we'll|company|the company|employer|hum)\s+(?:will\s+|shall\s+)?(?:ship|send|provide|"
    rf"give|issue|lend|deliver)\s+(?:you\s+|your\s+)?(?:\w+\s+){{0,3}}{_EQUIP_N}\b"
    rf"|\b{_EQUIP_N}\s+(?:\w+\s+){{0,3}}(?:will be|is|are)\s+(?:provided|shipped|given|issued|sent|"
    r"delivered)\b"
    r"|\bcompany\s+(?:aapko\s+)?(?:\w+\s+){0,2}(?:laptop|kit|device)\s+(?:degi|dega|bhejegi|bhejega)\b"
    r"|\blaptop\s+company ki taraf se milega\b"
    r"|कंपनी\s+(?:आपको\s+)?(?:\S+\s+){0,2}(?:लैपटॉप|किट|डिवाइस)\s+(?:देगी|देगा|भेजेगी)"
)


def buy_equipment(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    for sentence in ctx.sentences:
        t = sentence.text
        if is_warning(t) or _COMPANY_PROVIDES.search(t):
            continue
        if not (_EQUIPMENT.search(t) and _CHOSEN_SOURCE.search(t)):
            continue
        if any(
            not negated_around(t, m.start(), m.end()) and candidate_acts(t, m.start())
            for m in _BUY.finditer(t)
        ):
            hits.append(sentence)
    return hits


# --- BOND_OR_PENALTY (information note, 0 points) ------------------------------------------

# A bond as a contract, never a financial bond ("bond markets", "बॉन्ड बाज़ार").
_NOT_FINANCIAL = r"(?!\s*(?:markets?|yields?|funds?|prices?|trading|portfolios?|बाज़ार|बाजार))"
_BOND = _rx(
    r"\b(?:service|employment|training|job)\s+bond\b"
    + _NOT_FINANCIAL
    + r"|\bbond\s+(?:of|for|period|amount|agreement|duration)\b|\bsign\s+(?:a|the)\s+bond\b"
    r"|\b(?:\d+|ek|do|teen)\s*(?:years?|months?|saal|mahine)\s+(?:ka\s+)?bond\b"
    r"|\bservice\s+(?:agreement|contract)\b"
    r"|\b(?:repay|pay back|return)\s+(?:the\s+|your\s+)?(?:training|joining|relocation|onboarding|"
    r"certification)\s+(?:costs?|fees?|bonus|amount|expenses)\b"
    r"|\b(?:joining bonus|sign[- ]on bonus|training cost|relocation bonus)"
    r"\s+(?:is|are|will|shall|may)\s+(?:be\s+)?(?:recoverable|recovered|deducted|clawed back)\b"
    r"|\b(?:joining|relocation)\s+bonus\s+wapas\s+(?:dena|karna|lautana)\b"
    r"|\b(?:penalty|liquidated damages|claw\s?back)\b"
    r"|\b(?:kharcha|paisa|paise|amount)\s+wapas\s+(?:dena|karna|lautana)\b"
    r"|(?:बॉन्ड|बांड)" + _NOT_FINANCIAL + r"|सेवा\s+अनुबंध|जुर्माना|हर्जाना"
    r"|(?:खर्च|राशि|पैसे|रकम|बोनस)\s+(?:\S+\s+){0,2}(?:लौटाना|लौटानी|वापस\s+करना)"
)

# "Bond or Service Contract Details: 2 years - 300000". The value decides; "No" means no bond.
_BOND_LABEL = _rx(
    r"^\s*(?:(?:service\s+)?bond(?:\s+(?:or|ya|/)\s+service\s+(?:contract|agreement))?"
    r"|service\s+(?:agreement|contract)|(?:सेवा\s+)?(?:बॉन्ड|बांड)(?:\s+या\s+सेवा\s+अनुबंध)?"
    r"|सेवा\s+अनुबंध)(?:\s+details|\s+विवरण)?\s*(?:[:\-\u2013]\s*(?P<value>.*?))?\s*[.।]?\s*$"
)
_NO_VALUE = _rx(r"^(?:no|none|nil|na|n/a|not applicable|nahi|nahin|नहीं|लागू नहीं|कोई नहीं)\.?$")

# Leaving early costs the candidate money: a bond condition, not a fee to join.
_LEAVE_EARLY = _rx(
    r"\b(?:resign\w*|leave|leaving|quit\w*|exit\w*|terminat\w*|chhod\w*)\b.{0,40}?"
    r"\b(?:within|before|andar)\b"
    r"|\b(?:within|before)\b.{0,30}?\b(?:resign\w*|leave|leaving|quit\w*)\b"
    r"|\b(?:andar|pehle)\b.{0,30}?\b(?:resign|terminat\w*|chhod\w*)"
    r"|(?:भीतर|पहले|अंदर).{0,30}?(?:इस्तीफा|छोड़|सेवा\s+समाप्त|नौकरी\s+समाप्त)"
)
_LEAVE_COST = _rx(
    r"\b(?:liable to pay|have to pay|must pay|will pay|shall pay|pay back|repay|"
    r"dene honge|dena hoga|dena padega|bharna hoga)\b"
    r"|देने\s+होंगे|देना\s+होगा|देना\s+पड़ेगा|चुकाने\s+होंगे|भरने\s+होंगे"
)


def leaving_early_penalty(text: str) -> bool:
    """True for "If you resign within 12 months, you are liable to pay Rs 1,00,000"."""
    return bool(_LEAVE_EARLY.search(text) and _LEAVE_COST.search(text))


_DURATION_OR_AMOUNT = _rx(r"\d|\b(?:years?|months?|saal|mahine)\b|साल|महीने")
_TICKED = re.compile("[\u2611\u2612\u2713\u2714\u2705]")


def _bond_value_given(value: str) -> bool:
    """A same-line value: "2 years - 300000" counts; "No", or boxes nobody ticked, do not."""
    if not value or _NO_VALUE.match(value):
        return False
    return not ("\u2610" in value and not _TICKED.search(value))


def bond_or_penalty(ctx: Context) -> list[Span]:
    hits: list[Span] = []
    sentences = ctx.sentences
    for i, sentence in enumerate(sentences):
        t = sentence.text
        if is_warning(t):
            continue
        label = _BOND_LABEL.match(t)
        if label is not None:
            # A heading alone ("Service Bond") says nothing unless the next line gives a
            # duration or an amount; a value of "No" means no bond.
            value = (label.group("value") or "").strip()
            if value:
                if _bond_value_given(value):
                    hits.append(sentence)
            elif i + 1 < len(sentences):
                nxt = sentences[i + 1]
                if (
                    "\n" in ctx.text[sentence.end : nxt.start]
                    and _BOND_LABEL.match(nxt.text) is None
                    and _DURATION_OR_AMOUNT.search(nxt.text)
                    and not _NO_VALUE.match(nxt.text.strip())
                ):
                    hits.append(Span(ctx.text[sentence.start : nxt.end], sentence.start, nxt.end))
            continue
        if leaving_early_penalty(t) or any(
            not negated_around(t, m.start(), m.end(), hindi_after_words=3)
            for m in _BOND.finditer(t)
        ):
            hits.append(sentence)
    return hits


RULE_CHECKS: dict[str, RuleCheck] = {
    "PAY_BEFORE_JOIN": pay_before_join,
    "ASKS_SECRET": asks_secret,
    "FREE_EMAIL": free_email,
    "NO_INTERVIEW": no_interview,
    "EARLY_ID_DOCS": early_id_docs,
    "UNREAL_PAY": unreal_pay,
    "PRESSURE": pressure,
    "CHAT_ONLY": chat_only,
    "TASK_EARNING": task_earning,
    "BUY_EQUIPMENT": buy_equipment,
    "BOND_OR_PENALTY": bond_or_penalty,
}
