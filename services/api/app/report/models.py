"""Report shape, stored as JSON and returned by the API."""

from typing import Literal

from pydantic import BaseModel

from app.extraction.language import Language
from app.rules.config import Severity
from app.rules.scoring import RiskLevel


class Evidence(BaseModel):
    quote: str
    # "pattern": found by the fixed rules. "ai": a verified AI claim the rules did not find.
    source: Literal["pattern", "ai"] = "pattern"
    # Character offsets into masked_text, for highlighting.
    start: int
    end: int


class Reason(BaseModel):
    rule_id: str
    severity: Severity
    points: int
    title: str
    explanation: str
    evidence: list[Evidence]


class NotVerified(BaseModel):
    rule_id: str | None
    title: str
    reason: str


class ExtractedDetails(BaseModel):
    """What the offer says, from verified LLM claims. Empty when AI extraction failed."""

    company: str | None = None
    role: str | None = None
    salary: str | None = None
    sender_domain: str | None = None
    fees_requested: list[str] = []
    documents_requested: list[str] = []
    deadlines: list[str] = []


class Report(BaseModel):
    level: RiskLevel
    level_label: str
    summary: str
    # "This internship asks you to pay ..." when PAY_BEFORE_JOIN fires; describes, never accuses.
    payment_warning: str | None = None
    # Shown when no rule fired: some scams ask for money only at the last step.
    follow_up_note: str | None = None
    # On every report that isn't High: a question the student can copy and send to the recruiter.
    confirm_question: str | None = None
    # Training or internship programs that say nothing at all about fees.
    fee_note: str | None = None
    points: int
    ruleset_version: str
    language: Language
    partial: bool
    # Why the AI step was skipped or failed, when partial (e.g. "ai_daily_limit").
    partial_reason: str | None = None
    # test_reader_and_rules: facts were read by the built-in fake reader, not a real AI model.
    analysis_mode: Literal["ai_and_rules", "test_reader_and_rules", "rules_only"]
    reasons: list[Reason]
    # Information notes (0 points), e.g. a bond. They never change the level or summary.
    info_notes: list[Reason] = []
    checked: list[str]
    could_not_verify: list[NotVerified]
    next_steps: list[str]
    extracted: ExtractedDetails
    masked_text: str
    masking_note: str
    disclaimer: str
