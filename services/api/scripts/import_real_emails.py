r"""Import the owner's real masked emails into a private, git-ignored evaluation file.

Input fields (one JSON object per line): id, group, text, label ("paid_program" or "unclear"),
language, consent, plus optional notes (fee_quote, signals_seen, ...), kept only in the
private file. Nothing from these emails may be committed or quoted in code, tests, docs or PRs.

- Personal data: a row is refused if masking still finds phones, emails, UPI IDs, Aadhaar, PAN,
  account numbers or addresses. Possible names are re-masked (best effort) and counted.
- Splits: every row of a group lands in the same split. With --all-tuning (the default for this set,
  since rules are being designed from it) every row is "tuning".

Usage (from services/api):
  .venv\Scripts\python -m scripts.import_real_emails ..\..\evals\data\private\F.jsonl --all-tuning
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.extraction.masking import mask_text
from scripts.evals import PRIVATE_DIR, InvalidExample, split_for_group, validate

TARGET = PRIVATE_DIR / "real_emails.eval.jsonl"
HIGH_RISK = {"email", "upi", "pan", "phone", "aadhaar", "account", "address", "pin_code"}
NOTE_FIELDS = (
    "has_full_jd",
    "sender",
    "fee_stated_in_email",
    "fee_quote",
    "signals_seen",
    "recipient_had_applied",
    "fee_asked_later",
    "fee_amount",
)


def convert(raw: dict[str, Any], *, all_tuning: bool) -> tuple[dict[str, Any], dict[str, int]]:
    masked = mask_text(raw.get("text", ""))
    risky = {k: v for k, v in masked.counts.items() if k in HIGH_RISK}
    if risky:
        raise InvalidExample(f"{raw.get('id')}: personal data still visible ({sorted(risky)})")
    group = str(raw.get("group") or raw.get("id"))
    row: dict[str, Any] = {
        "id": raw.get("id"),
        "text": masked.text,
        "label": raw.get("label"),
        "language": raw.get("language"),
        "source_type": "real",
        "synthetic": False,
        "consent": raw.get("consent"),
        "expected_rules": raw.get("expected_rules", []),
        "split": "tuning" if all_tuning else split_for_group(group),
        "group": group,
        "notes": {k: raw[k] for k in NOTE_FIELDS if k in raw},
    }
    validate(row)
    return row, masked.counts


def import_file(source: Path, target: Path = TARGET, *, all_tuning: bool) -> list[str]:
    """Rewrite the target from the source. Returns one status line per row (IDs and counts only)."""
    rows: list[dict[str, Any]] = []
    report: list[str] = []
    seen: set[str] = set()
    for n, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row, counts = convert(json.loads(line), all_tuning=all_tuning)
        except (InvalidExample, json.JSONDecodeError) as exc:
            report.append(f"line {n}: skipped: {exc}")
            continue
        if row["id"] in seen:
            report.append(f"line {n}: skipped: duplicate id {row['id']}")
            continue
        seen.add(row["id"])
        rows.append(row)
        report.append(f"{row['id']}: imported to {row['split']} (re-masked: {counts or 'nothing'})")
    groups: dict[str, set[str]] = {}
    for row in rows:
        groups.setdefault(row["group"], set()).add(row["split"])
    if any(len(splits) > 1 for splits in groups.values()):
        raise InvalidExample("a group ended up in more than one split")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--all-tuning", action="store_true")
    parser.add_argument("--name", default="real_emails", help="output: private/<name>.eval.jsonl")
    args = parser.parse_args()
    target = PRIVATE_DIR / f"{args.name}.eval.jsonl"
    report = import_file(args.source, target, all_tuning=args.all_tuning)
    imported = sum(1 for line in report if "imported" in line)
    print(f"Imported {imported} of {len(report)} rows; skipped {len(report) - imported}.")
    for line in report:
        if "skipped" in line:
            print(line)
    print(f"Wrote {target.name} in the private folder (git-ignored)")
    sys.exit(0)


if __name__ == "__main__":
    main()
