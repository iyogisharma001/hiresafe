"""Split text into sentences and clauses, and spot negation and warnings inside a clause.

A negation cancels only the clause it is in: in "We never charge any fee, only a refundable
deposit of Rs 2,000" the first clause is negated and the second is not.
"""

import re
from dataclasses import dataclass

# Sentence ends at . ! ? । or a newline, but not after common abbreviations such as "Rs." or "Pvt.".
_SENTENCE_END = re.compile(
    r"(?<!\bRs)(?<!\brs)(?<!\bPvt)(?<!\bLtd)(?<!\bCo)(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\bNo)(?<!\bSt)"
    r"(?<!\bMrs)(?<!\bInc)[.!?](?=\s|$)|[।\n]"
)
# Clause boundaries: commas not inside numbers, semicolons, colons, and contrast words.
_CLAUSE_BREAK = re.compile(
    r"(?<!\d),|,(?!\d)|;|:(?!\s?\[)|\s(?=(?:but|only|however|except|although|though|lekin|magar|"
    r"sirf|bas|kewal|balki|whereas)\b)|\s(?=(?:लेकिन|परंतु|केवल|सिर्फ|बल्कि)(?:\s|$))",
    re.IGNORECASE,
)

NEGATION = re.compile(
    r"(?i)\b(?:never|not|no|don't|dont|do not|doesn't|does not|won't|without|nahi|nahin|nhi|mat|"
    r"na|kabhi nahi|free of (?:cost|charge)|free)\b|n't\b|नहीं|मत|(?:^|\s)न(?:\s|$)|कभी नहीं"
    r"|निःशुल्क|मुफ्त"
)
# Phrases containing a negation word that do not negate the request itself.
_NOT_REAL_NEGATION = re.compile(r"(?i)\b(?:non[- ]refundable|not refundable|no refunds?)\b")
CONDITIONAL_OR_WARNING = re.compile(
    r"(?i)\b(?:if|agar|beware|report|fraud|scam|warning|caution|alert)\b|यदि|अगर|सावधान|सूचित"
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


def split_clauses(sentence: Span) -> list[Span]:
    spans: list[Span] = []
    start = 0
    for m in _CLAUSE_BREAK.finditer(sentence.text):
        span = _strip_span(sentence.text, start, m.start() if m.group(0).isspace() else m.end())
        if span:
            spans.append(Span(span.text, sentence.start + span.start, sentence.start + span.end))
        start = m.end() if not m.group(0).isspace() else m.start()
    span = _strip_span(sentence.text, start, len(sentence.text))
    if span:
        spans.append(Span(span.text, sentence.start + span.start, sentence.start + span.end))
    return spans


def is_negated(clause: str) -> bool:
    return bool(NEGATION.search(_NOT_REAL_NEGATION.sub(" ", clause)))


def is_conditional_or_warning(clause: str) -> bool:
    return bool(CONDITIONAL_OR_WARNING.search(clause))
