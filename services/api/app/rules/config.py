"""Load the versioned ruleset from ruleset.toml."""

import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

# "info": a note with 0 points that never changes the level.
Severity = Literal["critical", "high", "medium", "low", "info"]

RULESET_PATH = Path(__file__).with_name("ruleset.toml")


@dataclass(frozen=True)
class RuleConfig:
    rule_id: str
    severity: Severity
    points: int
    active: bool
    title: str
    explanation: str


@dataclass(frozen=True)
class UnrealPayLimits:
    per_hour: int
    per_day: int
    per_week: int
    per_month_low_effort: int


@dataclass(frozen=True)
class Ruleset:
    version: str
    high_points: int
    medium_points: int
    rules: dict[str, RuleConfig]
    unreal_pay: UnrealPayLimits


@lru_cache
def load_ruleset(path: Path = RULESET_PATH) -> Ruleset:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rules = {
        rule_id: RuleConfig(
            rule_id=rule_id,
            severity=r["severity"],
            points=int(r["points"]),
            active=bool(r["active"]),
            title=r["title"],
            explanation=r["explanation"],
        )
        for rule_id, r in data["rules"].items()
    }
    return Ruleset(
        version=data["version"],
        high_points=int(data["thresholds"]["high_points"]),
        medium_points=int(data["thresholds"]["medium_points"]),
        rules=rules,
        unreal_pay=UnrealPayLimits(**data["unreal_pay"]),
    )
