r"""Run the evaluation set and write evals/results/latest.md and latest.json.

Usage (from services/api): .venv\Scripts\python -m scripts.run_evals
"""

import json
from dataclasses import asdict
from typing import Any

from app.analysis import analyze
from app.core.config import get_settings
from app.llm.factory import get_llm_client
from scripts.evals import (
    LEVELS,
    RESULTS_DIR,
    Metrics,
    Prediction,
    compute_metrics,
    load_all,
    mistakes,
)

SYNTHETIC_LABEL = (
    "Rules only, synthetic data. The fake LLM reader was used; these numbers measure the rules on "
    "made-up examples and do not measure real-world or AI accuracy."
)


def predict(rows: list[dict[str, Any]]) -> list[Prediction]:
    llm = get_llm_client(get_settings())
    preds: list[Prediction] = []
    for row in rows:
        # Eval texts are already masked by the format's rules.
        result = analyze(row["text"], llm)
        preds.append(
            Prediction(
                id=row["id"],
                label=row["label"],
                level=result.report.level,
                language=row["language"],
                split=row["split"],
                expected_rules=row["expected_rules"],
                fired_rules=[r.rule_id for r in result.report.reasons],
                seconds=result.seconds,
                cost_inr=result.cost_inr,
                summary=result.report.summary,
            )
        )
    return preds


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _table(m: Metrics) -> list[str]:
    lines = [
        f"- Examples: {m.count} ({m.scams} scam, {m.genuine} genuine)",
        f"- Recall (scams flagged High or Medium): {_pct(m.recall)}",
        f"- Precision (flagged that are scams): {_pct(m.precision)}",
        f"- False-positive rate (genuine flagged): {_pct(m.false_positive_rate)}",
        f"- High only: recall {_pct(m.high_recall)}, precision {_pct(m.high_precision)}",
        f"- Not enough information rate: {_pct(m.not_enough_info_rate)}",
        f"- Exact rule match with expected_rules: {_pct(m.exact_rule_match_rate)}",
        f"- Median time per check: {m.median_seconds * 1000:.1f} ms",
        f"- Cost per check: Rs {m.cost_per_check_inr:.2f}",
        "",
        "| Label \\ Level | " + " | ".join(LEVELS) + " |",
        "|---|" + "---|" * len(LEVELS),
    ]
    for label, row in m.confusion.items():
        lines.append(f"| {label} | " + " | ".join(str(row[level]) for level in LEVELS) + " |")
    return lines


def render(preds: list[Prediction], source: str) -> list[str]:
    lines = [f"## {source.capitalize()} examples", ""]
    if source == "synthetic":
        lines += [f"**{SYNTHETIC_LABEL}**", ""]
    for split in ("tuning", "heldout"):
        subset = [p for p in preds if p.split == split]
        if not subset:
            continue
        lines += [f"### {split.capitalize()} split", ""] + _table(compute_metrics(subset)) + [""]
        errors = mistakes(subset)
        lines.append(f"Mistakes in the {split} split: {len(errors)}")
        lines.append("")
        for p, problems in errors:
            lines.append(
                f"- `{p.id}` ({p.language}, {p.label}, got {p.level}): {'; '.join(problems)}"
            )
        lines.append("")
    return lines


def main() -> None:
    rows = load_all()
    sources = {
        "synthetic": [r for r in rows if r["synthetic"]],
        "real": [r for r in rows if not r["synthetic"]],
    }
    report = ["# HireSafe evaluation results", ""]
    data: dict[str, Any] = {}
    for source, subset in sources.items():
        if not subset:
            report += [f"## {source.capitalize()} examples", "", "None yet.", ""]
            continue
        preds = predict(subset)
        report += render(preds, source)
        data[source] = {
            "label": SYNTHETIC_LABEL if source == "synthetic" else "real masked examples",
            "by_split": {
                split: asdict(compute_metrics([p for p in preds if p.split == split]))
                for split in ("tuning", "heldout")
            },
            "predictions": [asdict(p) for p in preds],
        }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "latest.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    (RESULTS_DIR / "latest.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print("\n".join(report))


if __name__ == "__main__":
    main()
