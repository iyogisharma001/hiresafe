import json
from pathlib import Path

import pytest

from scripts.evals import (
    PAYMENT_FILE,
    SYNTHETIC_FILE,
    InvalidExample,
    Prediction,
    compute_metrics,
    count_pct,
    load_all,
    load_jsonl,
    mistakes,
    split_for_group,
    validate,
)
from scripts.import_evals import import_file


def pred(
    label: str, level: str, expected: list[str] | None = None, fired: list[str] | None = None
) -> Prediction:
    return Prediction("x", label, level, "en", "heldout", expected or [], fired or [], 0.01, 0.0)


def test_synthetic_set_is_valid_and_large_enough() -> None:
    rows = load_jsonl(SYNTHETIC_FILE)
    assert len(rows) >= 30
    assert {r["language"] for r in rows} == {"en", "hi", "hinglish"}
    assert all(r["synthetic"] and r["source_type"] == "synthetic" for r in rows)
    assert {r["split"] for r in rows} == {"tuning", "heldout"}
    groups: dict[str, set[str]] = {}
    for r in rows:
        groups.setdefault(r["group"], set()).add(r["split"])
    assert all(len(splits) == 1 for splits in groups.values())


def test_metrics_treat_high_and_medium_as_flagged() -> None:
    m = compute_metrics(
        [
            pred("scam", "high"),
            pred("scam", "medium"),
            pred("scam", "not_enough_information"),
            pred("genuine", "medium"),
            pred("genuine", "not_enough_information"),
        ]
    )
    assert m.recall == pytest.approx(2 / 3)
    assert m.precision == pytest.approx(2 / 3)
    assert m.false_positive_rate == pytest.approx(1 / 2)
    assert m.high_recall == pytest.approx(1 / 3)
    assert m.high_precision == 1.0
    assert m.not_enough_info_rate == pytest.approx(2 / 5)
    assert m.confusion["scam"]["medium"] == 1
    assert (m.scams_flagged, m.scams, m.genuine_flagged, m.genuine) == (2, 3, 1, 2)
    assert m.missed_scam_ids == ["x"]
    assert m.false_alarm_ids == ["x"]


def test_mistakes_list_label_and_rule_errors() -> None:
    errors = mistakes(
        [
            pred("scam", "not_enough_information", ["PRESSURE"], []),
            pred("genuine", "medium", [], ["FREE_EMAIL"]),
            pred("scam", "high", ["ASKS_SECRET"], ["ASKS_SECRET"]),
        ]
    )
    assert len(errors) == 2
    assert errors[0][1] == [
        "missed scam (level not_enough_information)",
        "rules not fired: PRESSURE",
    ]
    assert errors[1][1] == ["genuine offer flagged medium", "unexpected rules: FREE_EMAIL"]


def test_split_for_group_is_stable() -> None:
    assert split_for_group("group-a") == split_for_group("group-a")
    splits = {split_for_group(f"g{i}") for i in range(50)}
    assert splits == {"tuning", "heldout"}


def test_validate_rejects_real_example_without_consent() -> None:
    row = {
        "id": "r1",
        "text": "x",
        "label": "scam",
        "language": "en",
        "source_type": "real",
        "synthetic": False,
        "consent": "no",
        "expected_rules": [],
        "split": "tuning",
        "group": "r1",
    }
    with pytest.raises(InvalidExample, match="consent"):
        validate(row)


def test_import_rejects_unmasked_data_and_keeps_groups_together(tmp_path: Path) -> None:
    source = tmp_path / "in.jsonl"
    lines = [
        {
            "id": "a1",
            "text": "Pay Rs 500 fee to [upi]@ybl",
            "label": "scam",
            "language": "en",
            "consent": "yes",
            "group": "g1",
        },
        {
            "id": "a2",
            "text": "Pay Rs 500 fee now to [upi]@ybl",
            "label": "scam",
            "language": "en",
            "consent": "yes",
            "group": "g1",
        },
        {
            "id": "a3",
            "text": "Call me on 9876543210",
            "label": "scam",
            "language": "en",
            "consent": "yes",
        },
        {"id": "a4", "text": "Fine offer", "label": "genuine", "language": "en", "consent": "no"},
    ]
    source.write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    target = tmp_path / "real.jsonl"
    added, errors = import_file(source, target)
    assert added == 2
    assert any("personal data" in e for e in errors)
    assert any("consent" in e for e in errors)
    rows = load_jsonl(target)
    assert {r["split"] for r in rows if r["group"] == "g1"} == {split_for_group("g1")}
    assert all(r["synthetic"] is False and r["source_type"] == "real" for r in rows)
    again, errors = import_file(source, target)
    assert again == 0


def test_counts_are_shown_next_to_percentages() -> None:
    assert count_pct(9, 10) == "9 of 10 (90.0%)"
    assert count_pct(0, 0) == "0 of 0 (n/a)"


def test_payment_set_is_valid_and_loaded_with_its_set_name() -> None:
    rows = load_jsonl(PAYMENT_FILE)
    assert len(rows) == 40
    assert {r["split"] for r in rows} == {"tuning", "heldout"}
    assert all(r["synthetic"] for r in rows)
    sets = {r["set"] for r in load_all()}
    assert {"core", "payment"} <= sets
