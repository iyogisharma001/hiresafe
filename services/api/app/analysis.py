"""The full check for one masked offer: extract claims, run rules, score, build the report."""

import time
from dataclasses import dataclass

from app.extraction.entities import find_entities
from app.extraction.language import detect_language
from app.llm.base import LLMClient
from app.llm.extract import ExtractionOutcome, extract_claims
from app.llm.guard import Guard
from app.report.builder import build_report
from app.report.models import Report
from app.rules.checks import program_without_fee_info
from app.rules.config import Ruleset, load_ruleset
from app.rules.engine import run_rules
from app.rules.scoring import score


@dataclass(frozen=True)
class AnalysisResult:
    report: Report
    seconds: float
    cost_usd: float


def analyze(
    masked_text: str,
    llm: LLMClient | None,
    ruleset: Ruleset | None = None,
    guard: Guard | None = None,
) -> AnalysisResult:
    """Analyse text that has ALREADY been masked. Never pass raw offer text here.

    With llm=None no claims are read and the report is rules only (not partial).
    """
    started = time.perf_counter()
    ruleset = ruleset or load_ruleset()
    entities = find_entities(masked_text)
    outcome = (
        extract_claims(llm, masked_text, guard)
        if llm is not None
        else ExtractionOutcome(None, 0, 0, 0.0)
    )
    hits = run_rules(masked_text, entities, outcome.extraction, ruleset)
    # No positive verifications exist before M2 (official-site lookup).
    scored = [h.rule_id for h in hits if ruleset.rules[h.rule_id].severity != "info"]
    result = score(scored, ruleset, positive_verifications=0)
    report = build_report(
        masked_text=masked_text,
        language=detect_language(masked_text),
        hits=hits,
        score=result,
        ruleset=ruleset,
        extraction=outcome.extraction,
        partial=outcome.partial if llm is not None else False,
        partial_reason=outcome.failure_reason,
        reader=llm.name if llm is not None else "none",
        fee_unknown=program_without_fee_info(masked_text),
    )
    return AnalysisResult(report, time.perf_counter() - started, outcome.cost_usd)
