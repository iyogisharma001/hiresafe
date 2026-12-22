"""Turn rule hits and a score into plain-language report text.

Describes signals, never guilt: "asks you to pay Rs 1,999", never "this company is a scam".
"""

from app.extraction.entities import find_amounts
from app.extraction.language import Language
from app.llm.schemas import Extraction
from app.report.models import Evidence, ExtractedDetails, NotVerified, Reason, Report
from app.rules.config import Ruleset
from app.rules.engine import RuleHit
from app.rules.scoring import RiskLevel, Score

LEVEL_LABELS: dict[RiskLevel, str] = {
    "high": "High risk",
    "medium": "Medium risk",
    "low": "Low risk",
    "not_enough_information": "Not enough information",
}

NO_SIGNALS_SUMMARY = (
    "We found no warning signs in this text, but we couldn't verify the company. "
    "Check its official website before sharing documents."
)

_HEADLINES = {
    "PAY_BEFORE_JOIN": "asks you to pay money before joining",
    "ASKS_SECRET": "asks for an OTP, PIN, CVV or password",
    "FREE_EMAIL": "uses a free email address while naming a company",
    "NO_INTERVIEW": "says you were selected without an interview",
    "EARLY_ID_DOCS": "asks for ID or bank documents before a verified offer",
    "UNREAL_PAY": "promises unusually high pay for the work",
    "PRESSURE": "pushes you to act within a very short time",
    "CHAT_ONLY": "runs hiring only on WhatsApp or Telegram",
    "POSSIBLE_PAYMENT": "may ask you to pay; check the highlighted line",
    "FEE_MENTIONED": "charges a fee but doesn't say how much",
    "TASK_EARNING": "pays per like, review, rating or task",
    "BUY_EQUIPMENT": "asks you to buy equipment from a seller they choose",
}

FEE_NOTE = "This message doesn't say whether there's a fee. Ask before you register."

LATE_PAYMENT_NOTE = (
    "Some fake internships ask for money only at the last step. "
    "Check again if they mention any payment."
)
CONFIRM_QUESTION = (
    "Before I continue, please confirm in writing: is there any fee, deposit or paid training "
    "at any stage?"
)

PARTIAL_REASONS = {
    "ai_invalid_output": (
        "The AI step did not return usable results, so this report uses rules only."
    ),
    "ai_daily_limit": "Today's limit for AI checks was reached, so this report uses rules only.",
    "ai_timeout": "The AI step took too long, so this report uses rules only.",
    "ai_paused": "The AI step is paused after repeated errors, so this report uses rules only.",
    "ai_error": "The AI step failed, so this report uses rules only.",
    "ai_rate_limited": "The AI service was busy, so this report uses rules only.",
    "ai_refused": "The AI service declined to read this text, so this report uses rules only.",
}

CHECKED = [
    "Requests for money: fees, deposits, kit, ID card or laptop charges",
    "Requests for an OTP, PIN, CVV or password",
    "A free email address used by someone naming a company",
    "Selection without an interview",
    "Requests for Aadhaar, PAN or bank details before joining",
    "Pay that is unusually high for the work",
    "Pressure and very short deadlines",
    "Hiring that runs only on WhatsApp or Telegram",
]

MASKING_NOTE = (
    "We hide phone numbers, email names, ID and account numbers, addresses and names where we can "
    "detect them before analysing the text. This is best effort and can miss some details."
)
DISCLAIMER = (
    "This is guidance based on warning signs in the text you pasted. It can be wrong in both "
    "directions. HireSafe does not know whether a company is genuine."
)

_HIGH_STEPS = [
    "Do not pay any money and do not share documents, OTPs, PINs or passwords.",
    "Contact the company only through the details on its official website, not the ones in this "
    "message.",
    "If you have already lost money, call the cybercrime helpline 1930 or report at "
    "https://cybercrime.gov.in.",
]
_MEDIUM_STEPS = [
    "Confirm the offer through the company's official website or a contact you already trust "
    "before sharing documents or paying anything.",
    "Never share an OTP, PIN, CVV or password with anyone.",
    "If you have already lost money, call the cybercrime helpline 1930 or report at "
    "https://cybercrime.gov.in.",
]
_CALM_STEPS = [
    "Check the company's official website and contact it directly before sharing documents.",
    "Genuine employers do not ask for money to hire you.",
]


def _headline(hit: RuleHit) -> str:
    if hit.rule_id == "PAY_BEFORE_JOIN":
        for span in hit.evidence:
            amounts = find_amounts(span.text)
            if amounts:
                return f"asks you to pay {amounts[0].text} before joining"
    return _HEADLINES[hit.rule_id]


def _summary(
    score: Score, hits: list[RuleHit], ruleset: Ruleset, fee_note: str | None = None
) -> str:
    if not hits:
        return fee_note or NO_SIGNALS_SUMMARY
    ordered = sorted(hits, key=lambda h: -ruleset.rules[h.rule_id].points)
    more = len(ordered) - 1
    extra = f", and {more} more warning sign{'s' if more > 1 else ''}" if more else ""
    text = f"{_headline(ordered[0])}{extra}"
    if score.level == "not_enough_information":
        return (
            f"Not enough information: one minor sign ({text}), and we couldn't verify the company. "
            "Check its official website before sharing documents."
        )
    return f"{LEVEL_LABELS[score.level]}: {text}."


def _payment_warning(hits: list[RuleHit]) -> str | None:
    for hit in hits:
        if hit.rule_id != "PAY_BEFORE_JOIN":
            continue
        for span in hit.evidence:
            amounts = find_amounts(span.text)
            if amounts:
                return f"This internship asks you to pay {amounts[0].text}."
        return "This internship asks you to pay."
    return None


def _next_steps(level: RiskLevel) -> list[str]:
    if level == "high":
        return _HIGH_STEPS
    if level == "medium":
        return _MEDIUM_STEPS
    return _CALM_STEPS


def _extracted(extraction: Extraction | None) -> ExtractedDetails:
    if extraction is None:
        return ExtractedDetails()

    def value(claim: object) -> str | None:
        return getattr(claim, "value", None)

    return ExtractedDetails(
        company=value(extraction.company),
        role=value(extraction.role),
        salary=value(extraction.salary),
        sender_domain=value(extraction.sender_domain),
        fees_requested=[c.quote for c in extraction.fees_requested],
        documents_requested=[c.quote for c in extraction.documents_requested],
        deadlines=[c.quote for c in extraction.deadlines],
    )


def build_report(
    *,
    masked_text: str,
    language: Language,
    hits: list[RuleHit],
    score: Score,
    ruleset: Ruleset,
    extraction: Extraction | None,
    partial: bool,
    reader: str = "ai",
    partial_reason: str | None = None,
    fee_unknown: bool = False,
) -> Report:
    fee_note = FEE_NOTE if fee_unknown else None
    info_hits = [h for h in hits if ruleset.rules[h.rule_id].severity == "info"]
    hits = [h for h in hits if ruleset.rules[h.rule_id].severity != "info"]

    def to_reason(hit: RuleHit) -> Reason:
        rule = ruleset.rules[hit.rule_id]
        return Reason(
            rule_id=hit.rule_id,
            severity=rule.severity,
            points=rule.points,
            title=rule.title,
            explanation=rule.explanation,
            evidence=[
                Evidence(quote=s.text, start=s.start, end=s.end, source=hit.source)
                for s in hit.evidence
            ],
        )

    info_notes = [to_reason(h) for h in info_hits]
    reasons = [
        Reason(
            rule_id=hit.rule_id,
            severity=ruleset.rules[hit.rule_id].severity,
            points=ruleset.rules[hit.rule_id].points,
            title=ruleset.rules[hit.rule_id].title,
            explanation=ruleset.rules[hit.rule_id].explanation,
            evidence=[
                Evidence(quote=s.text, start=s.start, end=s.end, source=hit.source)
                for s in hit.evidence
            ],
        )
        for hit in sorted(hits, key=lambda h: -ruleset.rules[h.rule_id].points)
    ]
    not_verified = [
        NotVerified(rule_id=rule.rule_id, title=rule.title, reason=rule.explanation)
        for rule in ruleset.rules.values()
        if not rule.active
    ]
    if partial:
        not_verified.insert(
            0,
            NotVerified(
                rule_id=None,
                title="AI reading of the offer",
                reason=PARTIAL_REASONS.get(
                    partial_reason or "", PARTIAL_REASONS["ai_invalid_output"]
                ),
            ),
        )
    return Report(
        level=score.level,
        level_label=LEVEL_LABELS[score.level],
        summary=_summary(score, hits, ruleset, fee_note),
        fee_note=fee_note,
        payment_warning=_payment_warning(hits),
        follow_up_note=LATE_PAYMENT_NOTE if not hits else None,
        confirm_question=CONFIRM_QUESTION if score.level != "high" else None,
        points=score.points,
        ruleset_version=ruleset.version,
        language=language,
        partial=partial,
        partial_reason=partial_reason if partial else None,
        analysis_mode=(
            "rules_only"
            if partial or reader == "none"
            else "test_reader_and_rules"
            if reader == "fake"
            else "ai_and_rules"
        ),
        reasons=reasons,
        info_notes=info_notes,
        checked=CHECKED,
        could_not_verify=not_verified,
        next_steps=_next_steps(score.level),
        extracted=_extracted(extraction),
        masked_text=masked_text,
        masking_note=MASKING_NOTE,
        disclaimer=DISCLAIMER,
    )
