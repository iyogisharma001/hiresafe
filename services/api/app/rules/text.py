"""Split text into sentences and clauses, and spot negation and warnings.

Negation is scoped to the words right around one claim: in "We never charge any fee, only a
refundable deposit of Rs 2,000" the fee is negated and the deposit is not.
"""

import re
from dataclasses import dataclass

# Sentence ends at . ! ? । or a newline, but not after common abbreviations such as "Rs." or "Pvt.".
_SENTENCE_END = re.compile(
    r"(?<!\bRs)(?<!\brs)(?<!\bPvt)(?<!\bLtd)(?<!\bCo)(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\bNo)(?<!\bSt)"
    r"(?<!\bMrs)(?<!\bInc)[.!?](?=\s|$)|।"
    # A line break ends a sentence, except right after a label such as "Registration Fee -".
    r"|(?<![:\-–])(?<![:\-–] )\n"
)
# Clause boundaries: commas not inside numbers, semicolons, colons, and contrast words.
_CLAUSE_BREAK = re.compile(
    r"(?<!\d),|,(?!\d)|;|:(?!\s?\[)|\s(?=(?:but|only|however|except|although|though|lekin|magar|"
    r"sirf|bas|kewal|balki|whereas)\b)|\s(?=(?:लेकिन|परंतु|केवल|सिर्फ|बल्कि)(?:\s|$))",
    re.IGNORECASE,
)

# Strong breaks only. A fee label and its amount stay together across ":", "-", "only", "sirf":
# "Registration fee: Rs 999 only", "Registration fees sirf Rs 499 hai".
_STRONG_BREAK = re.compile(
    r"(?<!\d),|,(?!\d)|;|\s(?=(?:but|however|except|although|though|lekin|magar|balki|whereas)\b)"
    r"|\s(?=(?:लेकिन|परंतु|बल्कि)(?:\s|$))",
    re.IGNORECASE,
)

# Negation is scoped to the words around one claim, never the whole clause, so in
# "Pay Rs 999 if you want the job" or "Pay Rs 1,999 and get a free laptop" nothing is negated.
# English negators come before the word they negate ("never share", "no fee").
_NEG_BEFORE_EN = re.compile(
    r"(?i)\b(?:never|not|no|don't|dont|do not|doesn't|does not|didn't|won't|will not|cannot|can't|"
    r"without|zero|nobody|no one|none)\b|n't\b"
)
# Hindi and Hinglish negators can sit just before or just after ("mat bhejo", "share mat karna",
# "fees nahi", "साझा न करें", "मत भेजें").
_NEG_HI = re.compile(r"(?i)\b(?:nahi|nahin|nhi|mat|na)\b|नहीं|मत|(?:^|\s)न(?:\s|$)|कभी नहीं")
# Phrases containing a negation word that do not negate anything.
# Phrases containing a negation word that do not negate a claim: refund terms and reassurance
# ("Do not worry the Rs 1,500 fee is refundable", "chinta mat karo", "चिंता मत कीजिए").
_NOT_REAL_NEGATION = re.compile(
    r"(?i)\b(?:non[- ]refundable|not refundable|no refunds?|(?:do not|don't|dont|no need to) worry"
    r"|don't be (?:afraid|scared)|no tension|(?:tension|chinta|fikar|fikr) (?:mat|na) "
    r"(?:lo|lena|lijiye|karo|karein|kijiye|karna))\b"
    r"|(?:चिंता|फिक्र|टेंशन) (?:मत|न) (?:करें|करो|कीजिए|लें)|घबराएं नहीं|घबराइए नहीं|घबराओ मत"
)
# Sentences that warn about scams rather than make a request: a third party asking, or "report it".
_WARNING = re.compile(
    r"(?i)\b(?:if|in case|agar)\s+(?:anyone|anybody|someone|somebody|any person|any one|koi|kisi)\b"
    r"|\breport (?:it|this|that|them|such)\b|\breport (?:it )?to us\b|\bbeware\b"
    r"|\b(?:humein|hamein|hume) (?:report|batayein|bataye|batao)\b|\breport (?:karein|karo|kare)\b"
    r"|यदि कोई|अगर कोई|सावधान|हमें सूचित|शिकायत करें"
)


@dataclass(frozen=True)
class Span:
    text: str
    start: int
    end: int


def _strip_span(text: str, start: int, end: int) -> Span | None:
    chunk = text[start:end]
    lead = len(chunk) - len(chunk.lstrip())
    stripped = chunk.strip()
    if not stripped:
        return None
    return Span(stripped, start + lead, start + lead + len(stripped))


def split_sentences(text: str) -> list[Span]:
    spans: list[Span] = []
    start = 0
    for m in _SENTENCE_END.finditer(text):
        span = _strip_span(text, start, m.end())
        if span:
            spans.append(span)
        start = m.end()
    span = _strip_span(text, start, len(text))
    if span:
        spans.append(span)
    return spans


def split_clauses(sentence: Span, breaks: re.Pattern[str] = _CLAUSE_BREAK) -> list[Span]:
    spans: list[Span] = []
    start = 0
    for m in breaks.finditer(sentence.text):
        span = _strip_span(sentence.text, start, m.start() if m.group(0).isspace() else m.end())
        if span:
            spans.append(Span(span.text, sentence.start + span.start, sentence.start + span.end))
        start = m.end() if not m.group(0).isspace() else m.start()
    span = _strip_span(sentence.text, start, len(sentence.text))
    if span:
        spans.append(Span(span.text, sentence.start + span.start, sentence.start + span.end))
    return spans


def _words(text: str) -> list[str]:
    return _NOT_REAL_NEGATION.sub(" ", text).split()


def negated_around(text: str, start: int, end: int, *, hindi_after_words: int = 2) -> bool:
    """True if the words just around text[start:end] negate it.

    Looks at up to 4 words before for English negators, and up to 2 words before plus
    `hindi_after_words` words after for Hindi and Hinglish negators.
    """
    before = _words(text[:start])
    after = _words(text[end:])
    if _NEG_BEFORE_EN.search(" ".join(before[-4:])):
        return True
    if _NEG_HI.search(" ".join(before[-2:])):
        return True
    return bool(_NEG_HI.search(" ".join(after[:hindi_after_words])))


def split_units(sentence: Span) -> list[Span]:
    """Clauses split only at strong breaks, so a label and its value stay in one unit."""
    return split_clauses(sentence, _STRONG_BREAK)


def is_warning(sentence: str) -> bool:
    """True for sentences that warn about scams, like "If anyone asks you for money, report it"."""
    return bool(_WARNING.search(sentence))


def words_between(text: str, start: int, end: int) -> int:
    return len(text[start:end].split())
