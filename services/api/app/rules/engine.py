"""Run every active rule over the masked text and collect evidence."""

from dataclasses import dataclass
from typing import Literal

from app.extraction.entities import Entity
from app.llm.schemas import Extraction
from app.rules.checks import RULE_CHECKS, Context, fee_mentioned, leaving_early_penalty
from app.rules.config import Ruleset
from app.rules.text import Span, is_warning

EvidenceSource = Literal["pattern", "ai"]


@dataclass(frozen=True)
class RuleHit:
    rule_id: str
    evidence: list[Span]
    # "pattern": found by the fixed rules. "ai": a verified LLM claim the patterns did not find.
    source: EvidenceSource = "pattern"


def _overlaps(span: Span, others: list[Span]) -> bool:
    return any(span.start < o.end and o.start < span.end for o in others)


def possible_payment(ctx: Context, pattern_payments: list[Span]) -> list[Span]:
    """Verified LLM payment claims where the candidate pays, that the pattern rules missed.

    Claims are already verified (exact quote, amount inside the quote). Negated claims, claims
    where the candidate receives the money, and claims inside warning sentences never count.
    If PAY_BEFORE_JOIN already covers the same text, only PAY_BEFORE_JOIN counts.
    """
    if ctx.extraction is None:
        return []
    spans: list[Span] = []
    for claim in ctx.extraction.payments:
        if claim.payer != "candidate" or claim.receiver == "candidate" or claim.negated:
            continue
        offset = ctx.text.find(claim.quote)
        if offset < 0:
            continue
        span = Span(claim.quote, offset, offset + len(claim.quote))
        sentences = [s for s in ctx.sentences if s.start <= offset < s.end]
        if is_warning(claim.quote) or any(is_warning(s.text) for s in sentences):
            continue
        # A penalty for leaving early belongs to BOND_OR_PENALTY, not POSSIBLE_PAYMENT.
        if leaving_early_penalty(claim.quote) or any(
            leaving_early_penalty(s.text) for s in sentences
        ):
            continue
        if _overlaps(span, pattern_payments):
            continue
        spans.append(span)
    return spans


def run_rules(
    masked_text: str, entities: list[Entity], extraction: Extraction | None, ruleset: Ruleset
) -> list[RuleHit]:
    ctx = Context(masked_text, entities, extraction, ruleset.unreal_pay)
    hits: list[RuleHit] = []
    pattern_payments: list[Span] = []
    for rule_id, check in RULE_CHECKS.items():
        if not ruleset.rules[rule_id].active:
            continue
        evidence = check(ctx)
        if rule_id == "PAY_BEFORE_JOIN":
            pattern_payments = evidence
        unique: dict[tuple[int, int], Span] = {}
        for span in evidence:
            unique.setdefault((span.start, span.end), span)
        if unique:
            hits.append(RuleHit(rule_id, sorted(unique.values(), key=lambda s: s.start)))
    fee_spans: list[Span] = []
    fee_rule = ruleset.rules.get("FEE_MENTIONED")
    # If the amount is stated anywhere (PAY_BEFORE_JOIN), "doesn't say how much" is not true.
    if fee_rule is not None and fee_rule.active and not pattern_payments:
        fee_spans = fee_mentioned(ctx)
        unique_fee = {(s.start, s.end): s for s in fee_spans}
        if unique_fee:
            hits.append(
                RuleHit("FEE_MENTIONED", sorted(unique_fee.values(), key=lambda s: s.start))
            )
    possible = ruleset.rules.get("POSSIBLE_PAYMENT")
    if possible is not None and possible.active:
        unique_ai: dict[tuple[int, int], Span] = {}
        for span in possible_payment(ctx, pattern_payments + fee_spans):
            unique_ai.setdefault((span.start, span.end), span)
        if unique_ai:
            evidence = sorted(unique_ai.values(), key=lambda s: s.start)
            hits.append(RuleHit("POSSIBLE_PAYMENT", evidence, source="ai"))
    return hits
