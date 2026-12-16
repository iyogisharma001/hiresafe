from dataclasses import replace

import pytest

from app.rules.config import RuleConfig, Ruleset, load_ruleset
from app.rules.scoring import score
from tests.rules_helpers import report_for


def test_ruleset_points_match_the_spec() -> None:
    rules = load_ruleset().rules
    assert {r: rules[r].points for r in rules} == {
        "PAY_BEFORE_JOIN": 100,
        "ASKS_SECRET": 100,
        "LOOKALIKE_DOMAIN": 40,
        "DOMAIN_MISMATCH": 20,
        "NEW_DOMAIN": 20,
        "FREE_EMAIL": 20,
        "NO_INTERVIEW": 20,
        "EARLY_ID_DOCS": 20,
        "UNREAL_PAY": 8,
        "PRESSURE": 8,
        "CHAT_ONLY": 8,
        "POSSIBLE_PAYMENT": 20,
        "FEE_MENTIONED": 20,
        "TASK_EARNING": 100,
        "BUY_EQUIPMENT": 100,
        "BOND_OR_PENALTY": 0,
    }
    assert load_ruleset().high_points == 60
    assert load_ruleset().medium_points == 20


def test_m2_rules_are_inactive_in_m1() -> None:
    rules = load_ruleset().rules
    assert not rules["LOOKALIKE_DOMAIN"].active
    assert not rules["DOMAIN_MISMATCH"].active
    assert not rules["NEW_DOMAIN"].active


@pytest.mark.parametrize(
    ("rule_ids", "level", "points"),
    [
        ([], "not_enough_information", 0),
        (["PRESSURE"], "not_enough_information", 8),
        (["PRESSURE", "CHAT_ONLY"], "not_enough_information", 16),  # two Lows never reach Medium
        (["PRESSURE", "CHAT_ONLY", "UNREAL_PAY"], "medium", 24),
        (["FREE_EMAIL"], "medium", 20),  # exactly 20
        (["FREE_EMAIL", "EARLY_ID_DOCS"], "medium", 40),  # required: 40 is Medium
        (["FREE_EMAIL", "EARLY_ID_DOCS", "PRESSURE", "CHAT_ONLY"], "medium", 56),
        (["FREE_EMAIL", "EARLY_ID_DOCS", "NO_INTERVIEW"], "high", 60),  # exactly 60, 3 Medium
        (["PAY_BEFORE_JOIN"], "high", 100),
        (["ASKS_SECRET"], "high", 100),
    ],
)
def test_levels_with_real_points(rule_ids: list[str], level: str, points: int) -> None:
    result = score(rule_ids, load_ruleset())
    assert (result.level, result.points) == (level, points)


def _custom(points: dict[str, tuple[str, int]]) -> Ruleset:
    base = load_ruleset()
    rules = {
        rule_id: RuleConfig(rule_id, sev, pts, True, rule_id, "")  # type: ignore[arg-type]
        for rule_id, (sev, pts) in points.items()
    }
    return replace(base, rules=rules)


@pytest.mark.parametrize(
    ("points", "level"),
    [
        ({"A": ("low", 19)}, "not_enough_information"),  # just below 20
        ({"A": ("low", 20)}, "medium"),  # exactly 20
        ({"A": ("medium", 30), "B": ("medium", 29)}, "medium"),  # 59, two Medium
        ({"A": ("medium", 30), "B": ("medium", 30)}, "high"),  # exactly 60, two Medium
        ({"A": ("high", 40), "B": ("low", 19)}, "medium"),  # 59 with a High rule
        ({"A": ("high", 40), "B": ("low", 20)}, "high"),  # exactly 60 with a High rule
        ({"A": ("medium", 50), "B": ("low", 20)}, "medium"),  # 70 but only one Medium, no High
        ({"A": ("low", 30), "B": ("low", 30)}, "medium"),  # 60 from Lows alone is not High
    ],
)
def test_threshold_boundaries(points: dict[str, tuple[str, int]], level: str) -> None:
    assert score(list(points), _custom(points)).level == level


def test_low_needs_a_positive_verification() -> None:
    assert score([], load_ruleset(), positive_verifications=1).level == "low"
    assert score(["PRESSURE"], load_ruleset(), positive_verifications=1).level == "low"
    assert score(["FREE_EMAIL"], load_ruleset(), positive_verifications=1).level == "medium"


def test_free_email_plus_early_docs_is_medium_end_to_end() -> None:
    report = report_for(
        "Hello from Orbit Infotech. Please send your Aadhaar card and bank account details "
        "to orbit.hr@gmail.com."
    )
    assert {r.rule_id for r in report.reasons} == {"FREE_EMAIL", "EARLY_ID_DOCS"}
    assert (report.level, report.points) == ("medium", 40)
