"""Run every active rule over the masked text and collect evidence."""

from dataclasses import dataclass

from app.extraction.entities import Entity
from app.llm.schemas import Extraction
from app.rules.checks import RULE_CHECKS, Context, pay_before_join
from app.rules.config import Ruleset
from app.rules.text import Span


@dataclass(frozen=True)
class RuleHit:
    rule_id: str
    evidence: list[Span]


def _llm_fee_evidence(ctx: Context) -> list[Span]:
    """LLM fee quotes count only if the PAY_BEFORE_JOIN rule itself accepts the quote."""
    if ctx.extraction is None:
        return []
    spans: list[Span] = []
    for claim in ctx.extraction.fees_requested:
        offset = ctx.text.find(claim.quote)
        if offset < 0:
            continue
        sub = Context(claim.quote, [], None, ctx.unreal_pay)
        for span in pay_before_join(sub):
            spans.append(Span(span.text, offset + span.start, offset + span.end))
    return spans


def run_rules(
    masked_text: str, entities: list[Entity], extraction: Extraction | None, ruleset: Ruleset
) -> list[RuleHit]:
    ctx = Context(masked_text, entities, extraction, ruleset.unreal_pay)
    hits: list[RuleHit] = []
    for rule_id, check in RULE_CHECKS.items():
        if not ruleset.rules[rule_id].active:
            continue
        evidence = check(ctx)
        if rule_id == "PAY_BEFORE_JOIN":
            evidence = evidence + _llm_fee_evidence(ctx)
        unique: dict[tuple[int, int], Span] = {}
        for span in evidence:
            unique.setdefault((span.start, span.end), span)
        if unique:
            hits.append(RuleHit(rule_id, sorted(unique.values(), key=lambda s: s.start)))
    return hits
