"""Evaluation helpers: load and validate examples, split them, and compute metrics."""

import hashlib
import json
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.extraction.masking import mask_text

REPO_ROOT = Path(__file__).resolve().parents[3]
EVALS_DIR = REPO_ROOT / "evals"
SYNTHETIC_FILE = EVALS_DIR / "data" / "synthetic.jsonl"
PAYMENT_FILE = EVALS_DIR / "data" / "payment_wording.jsonl"
# Synthetic example sets, by name. Each row gets a "set" field from this.
SYNTHETIC_SETS = {"core": SYNTHETIC_FILE, "payment": PAYMENT_FILE}
REAL_DIR = EVALS_DIR / "data" / "real"
# Real emails shared privately by the owner. Git-ignored; results are written here too, never to
# the committed results folder. Only "*.eval.jsonl" files in it are evaluation sets.
PRIVATE_DIR = EVALS_DIR / "data" / "private"
RESULTS_DIR = EVALS_DIR / "results"

# Real emails are labelled by what they are, not as scams: "paid_program" (states a fee) or
# "unclear" (doesn't say).
# "campus_posting": shared by the placement cell, not independently verified.
LABELS = {"scam", "genuine", "paid_program", "unclear", "campus_posting"}
REAL_CONSENT = {"yes", "recipient"}
LANGUAGES = {"en", "hi", "hinglish"}
SPLITS = {"tuning", "heldout"}
LEVELS = ["high", "medium", "low", "not_enough_information"]
REQUIRED = {
    "id",
    "text",
    "label",
    "language",
    "source_type",
    "synthetic",
    "consent",
    "expected_rules",
    "split",
    "group",
}


class InvalidExample(ValueError):
    pass


def validate(row: dict[str, Any]) -> None:
    missing = REQUIRED - row.keys()
    if missing:
        raise InvalidExample(f"{row.get('id', '?')}: missing fields {sorted(missing)}")
    if row["label"] not in LABELS:
        raise InvalidExample(f"{row['id']}: label must be scam or genuine")
    if row["language"] not in LANGUAGES:
        raise InvalidExample(f"{row['id']}: language must be one of {sorted(LANGUAGES)}")
    if row["split"] not in SPLITS:
        raise InvalidExample(f"{row['id']}: split must be tuning or heldout")
    if row["synthetic"] is not (row["source_type"] == "synthetic"):
        raise InvalidExample(
            f"{row['id']}: synthetic must be true exactly when source_type is synthetic"
        )
    if not row["synthetic"] and row["consent"] not in REAL_CONSENT:
        raise InvalidExample(f"{row['id']}: real examples need consent 'yes' or 'recipient'")
    if not isinstance(row["expected_rules"], list):
        raise InvalidExample(f"{row['id']}: expected_rules must be a list")


def unmasked_personal_data(text: str) -> bool:
    """True when masking would still change the text, i.e. personal data is left in it."""
    return mask_text(text).text != text


def split_for_group(group: str, heldout_percent: int = 20) -> str:
    """Stable split by group, so near-duplicates always land in the same split."""
    bucket = int(hashlib.sha256(group.encode()).hexdigest(), 16) % 100
    return "heldout" if bucket < heldout_percent else "tuning"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    for row in rows:
        validate(row)
    return rows


def load_all() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name, path in SYNTHETIC_SETS.items():
        rows.extend({**row, "set": name} for row in load_jsonl(path))
    if REAL_DIR.exists():
        for path in sorted(REAL_DIR.glob("*.jsonl")):
            rows.extend({**row, "set": "real"} for row in load_jsonl(path))
    if PRIVATE_DIR.exists():
        for path in sorted(PRIVATE_DIR.glob("*.eval.jsonl")):
            rows.extend({**row, "set": "private"} for row in load_jsonl(path))
    ids = [r["id"] for r in rows]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise InvalidExample(f"duplicate ids: {sorted(duplicates)}")
    return rows


@dataclass
class Prediction:
    id: str
    label: str
    level: str
    language: str
    split: str
    expected_rules: list[str]
    fired_rules: list[str]
    seconds: float
    cost_usd: float
    summary: str = ""
    partial: bool = False


@dataclass
class Metrics:
    count: int
    scams: int
    genuine: int
    # Counts behind every percentage (decision 43).
    scams_flagged: int
    genuine_flagged: int
    flagged: int
    scams_high: int
    genuine_high: int
    high: int
    not_enough_info: int
    exact_rule_match: int
    partial: int
    recall: float | None
    precision: float | None
    false_positive_rate: float | None
    high_recall: float | None
    high_precision: float | None
    not_enough_info_rate: float
    exact_rule_match_rate: float
    median_seconds: float
    cost_per_check_usd: float
    missed_scam_ids: list[str] = field(default_factory=list)
    false_alarm_ids: list[str] = field(default_factory=list)
    confusion: dict[str, dict[str, int]] = field(default_factory=dict)


def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def compute_metrics(preds: Iterable[Prediction]) -> Metrics:
    preds = list(preds)
    scams = [p for p in preds if p.label == "scam"]
    genuine = [p for p in preds if p.label == "genuine"]

    def flagged(p: Prediction) -> bool:
        return p.level in ("high", "medium")

    tp = sum(flagged(p) for p in scams)
    fp = sum(flagged(p) for p in genuine)
    high_tp = sum(p.level == "high" for p in scams)
    high_fp = sum(p.level == "high" for p in genuine)
    confusion = {
        label: {
            level: sum(1 for p in preds if p.label == label and p.level == level)
            for level in LEVELS
        }
        for label in ("scam", "genuine")
    }
    return Metrics(
        count=len(preds),
        scams=len(scams),
        genuine=len(genuine),
        scams_flagged=tp,
        genuine_flagged=fp,
        flagged=tp + fp,
        scams_high=high_tp,
        genuine_high=high_fp,
        high=high_tp + high_fp,
        not_enough_info=sum(p.level == "not_enough_information" for p in preds),
        exact_rule_match=sum(sorted(p.fired_rules) == sorted(p.expected_rules) for p in preds),
        partial=sum(p.partial for p in preds),
        recall=_ratio(tp, len(scams)),
        precision=_ratio(tp, tp + fp),
        false_positive_rate=_ratio(fp, len(genuine)),
        high_recall=_ratio(high_tp, len(scams)),
        high_precision=_ratio(high_tp, high_tp + high_fp),
        not_enough_info_rate=(
            sum(p.level == "not_enough_information" for p in preds) / len(preds) if preds else 0.0
        ),
        exact_rule_match_rate=(
            sum(sorted(p.fired_rules) == sorted(p.expected_rules) for p in preds) / len(preds)
            if preds
            else 0.0
        ),
        median_seconds=statistics.median([p.seconds for p in preds]) if preds else 0.0,
        cost_per_check_usd=(sum(p.cost_usd for p in preds) / len(preds)) if preds else 0.0,
        missed_scam_ids=[p.id for p in scams if not flagged(p)],
        false_alarm_ids=[p.id for p in genuine if flagged(p)],
        confusion=confusion,
    )


def mistakes(preds: Iterable[Prediction]) -> list[tuple[Prediction, list[str]]]:
    """Every prediction that got the label wrong or fired different rules than expected."""
    out: list[tuple[Prediction, list[str]]] = []
    for p in preds:
        problems: list[str] = []
        is_flagged = p.level in ("high", "medium")
        if p.label == "scam" and not is_flagged:
            problems.append(f"missed scam (level {p.level})")
        if p.label == "genuine" and is_flagged:
            problems.append(f"genuine offer flagged {p.level}")
        missing = sorted(set(p.expected_rules) - set(p.fired_rules))
        extra = sorted(set(p.fired_rules) - set(p.expected_rules))
        if missing:
            problems.append(f"rules not fired: {', '.join(missing)}")
        if extra:
            problems.append(f"unexpected rules: {', '.join(extra)}")
        if problems:
            out.append((p, problems))
    return out


def count_pct(num: int, den: int) -> str:
    """'9 of 10 (90.0%)'; always show the counts next to the percentage (decision 43)."""
    if den == 0:
        return f"{num} of 0 (n/a)"
    return f"{num} of {den} ({num / den * 100:.1f}%)"
