r"""Import real, masked, consented examples into evals/data/real/real.jsonl.

Each input line needs: id, text (already masked), label, language, consent ("yes").
Optional: group (for near-duplicates; defaults to id) and expected_rules.
The split is assigned from the group, so near-duplicates stay together.

Usage (from services/api): .venv\Scripts\python -m scripts.import_evals path\to\file.jsonl
"""

import json
import sys
from pathlib import Path
from typing import Any

from scripts.evals import (
    REAL_DIR,
    InvalidExample,
    load_jsonl,
    split_for_group,
    unmasked_personal_data,
    validate,
)

TARGET = REAL_DIR / "real.jsonl"


def prepare(raw: dict[str, Any]) -> dict[str, Any]:
    row = {
        "id": raw.get("id"),
        "text": raw.get("text", ""),
        "label": raw.get("label"),
        "language": raw.get("language"),
        "source_type": "real",
        "synthetic": False,
        "consent": raw.get("consent"),
        "expected_rules": raw.get("expected_rules", []),
        "group": raw.get("group") or raw.get("id"),
    }
    row["split"] = split_for_group(str(row["group"]))
    validate(row)
    if unmasked_personal_data(row["text"]):
        raise InvalidExample(
            f"{row['id']}: personal data is still visible; mask it before importing"
        )
    return row


def import_file(source: Path, target: Path = TARGET) -> tuple[int, list[str]]:
    existing = {r["id"] for r in load_jsonl(target)} if target.exists() else set()
    added: list[dict[str, Any]] = []
    errors: list[str] = []
    for n, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = prepare(json.loads(line))
        except (InvalidExample, json.JSONDecodeError) as exc:
            errors.append(f"line {n}: {exc}")
            continue
        if row["id"] in existing:
            errors.append(f"line {n}: id {row['id']} already imported")
            continue
        existing.add(row["id"])
        added.append(row)
    if added:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8", newline="\n") as f:
            for row in added:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(added), errors


def main() -> None:
    added, errors = import_file(Path(sys.argv[1]))
    for error in errors:
        print("Skipped", error)
    print(f"Imported {added} examples into {TARGET}")


if __name__ == "__main__":
    main()
