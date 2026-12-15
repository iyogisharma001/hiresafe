"""Turn fired rules into a risk level. Deterministic: the LLM has no say here."""

from dataclasses import dataclass
from typing import Literal

from app.rules.config import Ruleset

RiskLevel = Literal["high", "medium", "low", "not_enough_information"]


@dataclass(frozen=True)
class Score:
    level: RiskLevel
    points: int
    critical: int
    high: int
    medium: int
    low: int


def score(fired_rule_ids: list[str], ruleset: Ruleset, positive_verifications: int = 0) -> Score:
    rules = [ruleset.rules[rule_id] for rule_id in fired_rule_ids]
    points = sum(rule.points for rule in rules)
    count = {
        sev: sum(1 for r in rules if r.severity == sev)
        for sev in ("critical", "high", "medium", "low")
    }

    level: RiskLevel
    if count["critical"] > 0 or (
        points >= ruleset.high_points and (count["high"] >= 1 or count["medium"] >= 2)
    ):
        level = "high"
    elif points >= ruleset.medium_points:
        level = "medium"
    elif positive_verifications > 0:
        level = "low"
    else:
        level = "not_enough_information"
    return Score(level, points, count["critical"], count["high"], count["medium"], count["low"])
