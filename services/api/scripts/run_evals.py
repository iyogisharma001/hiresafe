r"""Run the evaluation in two modes on the same examples and write evals/results/latest.md / .json.

Modes:
  rules_only      - pattern rules only; the LLM step returns nothing.
  rules_fake_llm  - pattern rules plus claims from the deterministic fake LLM.
A real-LLM mode comes with the real adapter, and only runs after the owner approves its cost.

Usage (from services/api): .venv\Scripts\python -m scripts.run_evals
"""

import json
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from app.analysis import analyze
from app.llm.base import LLMClient, LLMResult
from app.llm.fake import FakeLLM
from scripts.evals import (
    LEVELS,
    PRIVATE_DIR,
    RESULTS_DIR,
    Metrics,
    Prediction,
    compute_metrics,
    count_pct,
    load_all,
    mistakes,
)

HEADER = [
    "# HireSafe evaluation results",
    "",
    "**Synthetic results can reject the LLM but cannot approve it** (decision 42). The real LLM "
    "stays off until it has been tested on at least 10 real scams and 10 real genuine offers.",
    "",
    "**The fake LLM is a plumbing test** (decision 45): `rules_fake_llm` shows that the claim path "
    "works, not how good a real model would be. On the payment set, its held-out numbers are weak "
    "evidence (decision 46).",
    "",
    "All synthetic numbers are **rules only, synthetic data** and do not measure real-world or AI "
    "accuracy. Flagged = High or Medium.",
    "",
]


class NoLLM:
    """The LLM step returns no claims, so only the pattern rules run."""

    name = "none"
    requires_guard = False

    def complete(self, system: str, user: str) -> LLMResult:
        return LLMResult(text="{}")

    def max_cost_usd(self, system: str, user: str) -> float:
        return 0.0


MODES: dict[str, Callable[[], LLMClient]] = {
    "rules_only": NoLLM,
    "rules_fake_llm": FakeLLM,
}


def predict(rows: list[dict[str, Any]], llm: LLMClient) -> list[Prediction]:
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
                cost_usd=result.cost_usd,
                summary=result.report.summary,
                partial=result.report.partial,
            )
        )
    return preds


def _ids(ids: list[str]) -> str:
    return ", ".join(f"`{i}`" for i in ids) if ids else "none"


def _metrics_lines(m: Metrics) -> list[str]:
    return [
        f"- Examples: {m.count} ({m.scams} scam, {m.genuine} genuine)",
        f"- Scams flagged (recall): {count_pct(m.scams_flagged, m.scams)}",
        f"- Missed scams: {m.scams - m.scams_flagged} ({_ids(m.missed_scam_ids)})",
        f"- Flagged that are scams (precision): {count_pct(m.scams_flagged, m.flagged)}",
        f"- Genuine offers flagged (false alarms): {count_pct(m.genuine_flagged, m.genuine)} "
        f"({_ids(m.false_alarm_ids)})",
        f"- Genuine offers marked High: {count_pct(m.genuine_high, m.genuine)}",
        f"- High only: recall {count_pct(m.scams_high, m.scams)}, "
        f"precision {count_pct(m.scams_high, m.high)}",
        f"- Not enough information: {count_pct(m.not_enough_info, m.count)}",
        f"- Exact rule match with expected_rules: {count_pct(m.exact_rule_match, m.count)}",
        f"- Partial (rules only after an AI failure): {count_pct(m.partial, m.count)}",
        f"- Median time per check: {m.median_seconds * 1000:.1f} ms",
        f"- Cost: ${m.cost_per_check_usd:.4f} per check, "
        f"${m.cost_per_check_usd * 1000:.2f} per 1,000",
        "",
        "| Label \\ Level | " + " | ".join(LEVELS) + " |",
        "|---|" + "---|" * len(LEVELS),
        *[
            f"| {label} | " + " | ".join(str(row[level]) for level in LEVELS) + " |"
            for label, row in m.confusion.items()
        ],
        "",
    ]


def _comparison(by_mode: dict[str, Metrics]) -> list[str]:
    modes = list(by_mode)
    rows: list[tuple[str, Callable[[Metrics], str]]] = [
        ("Missed scams", lambda m: f"{m.scams - m.scams_flagged} of {m.scams}"),
        ("False alarms (Medium or High)", lambda m: f"{m.genuine_flagged} of {m.genuine}"),
        ("Genuine marked High", lambda m: f"{m.genuine_high} of {m.genuine}"),
        ("Scams flagged", lambda m: count_pct(m.scams_flagged, m.scams)),
        ("Precision", lambda m: count_pct(m.scams_flagged, m.flagged)),
        ("Median time", lambda m: f"{m.median_seconds * 1000:.1f} ms"),
        ("Cost per 1,000 checks", lambda m: f"${m.cost_per_check_usd * 1000:.2f}"),
    ]
    lines = ["| Measure | " + " | ".join(modes) + " |", "|---|" + "---|" * len(modes)]
    for name, fn in rows:
        lines.append(f"| {name} | " + " | ".join(fn(by_mode[mode]) for mode in modes) + " |")
    return lines + [""]


def render(set_name: str, preds_by_mode: dict[str, list[Prediction]]) -> list[str]:
    lines = [f"## Set: {set_name}", ""]
    for split in ("tuning", "heldout"):
        subsets = {
            mode: [p for p in preds if p.split == split] for mode, preds in preds_by_mode.items()
        }
        if not any(subsets.values()):
            continue
        by_mode = {mode: compute_metrics(subset) for mode, subset in subsets.items()}
        lines += [f"### {set_name} / {split}: rules only vs rules + fake LLM", ""]
        lines += _comparison(by_mode)
        for mode, metrics in by_mode.items():
            lines += [f"#### {mode}", ""] + _metrics_lines(metrics)
            errors = mistakes(subsets[mode])
            lines.append(f"Mistakes ({mode}, {split}): {len(errors)} of {len(subsets[mode])}")
            lines.append("")
            for p, problems in errors:
                lines.append(
                    f"- `{p.id}` ({p.language}, {p.label}, got {p.level}): {'; '.join(problems)}"
                )
            lines.append("")
    return lines


def render_private(preds_by_mode: dict[str, list[Prediction]]) -> list[str]:
    """IDs, labels, levels and rule names only. Written to the git-ignored private folder."""
    modes = list(preds_by_mode)
    lines = [
        "# Private real-email results (git-ignored; never commit or quote)",
        "",
        "All rows are in the tuning split: the rules were designed from these emails.",
        "",
        "| ID | Label | " + " | ".join(modes) + " |",
        "|---|---|" + "---|" * len(modes),
    ]
    first = preds_by_mode[modes[0]]
    for i, p in enumerate(first):
        cells = []
        for mode in modes:
            q = preds_by_mode[mode][i]
            cells.append(f"{q.level} [{', '.join(q.fired_rules) or '-'}]")
        lines.append(f"| {p.id} | {p.label} | " + " | ".join(cells) + " |")
    lines.append("")
    for mode in modes:
        preds = preds_by_mode[mode]
        for label in ("paid_program", "unclear"):
            subset = [p for p in preds if p.label == label]
            if not subset:
                continue
            flagged = sum(p.level in ("high", "medium") for p in subset)
            counts = ", ".join(
                f"{level} {sum(p.level == level for p in subset)}" for level in LEVELS
            )
            lines.append(
                f"- {mode}, {label}: flagged {count_pct(flagged, len(subset))}; levels: {counts}"
            )
    return lines + [""]


def main() -> None:
    rows = load_all()
    report = list(HEADER)
    data: dict[str, Any] = {}
    private = [r for r in rows if r["set"] == "private"]
    if private:
        private_preds = {mode: predict(private, make()) for mode, make in MODES.items()}
        (PRIVATE_DIR / "results.md").write_text(
            "\n".join(render_private(private_preds)) + "\n", encoding="utf-8", newline="\n"
        )
        print(
            f"Private results: {len(private)} examples, written to the git-ignored private folder."
        )
    for set_name in ("core", "payment", "real"):
        subset = [r for r in rows if r["set"] == set_name]
        if not subset:
            report += [f"## Set: {set_name}", "", "No examples yet.", ""]
            continue
        preds_by_mode = {mode: predict(subset, make()) for mode, make in MODES.items()}
        report += render(set_name, preds_by_mode)
        data[set_name] = {
            mode: {
                "by_split": {
                    split: asdict(compute_metrics([p for p in preds if p.split == split]))
                    for split in ("tuning", "heldout")
                },
                "predictions": [asdict(p) for p in preds],
            }
            for mode, preds in preds_by_mode.items()
        }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "latest.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    (RESULTS_DIR / "latest.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print("\n".join(report))


if __name__ == "__main__":
    main()
