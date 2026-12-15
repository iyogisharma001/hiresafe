# Evaluation

`data/synthetic.jsonl` holds 32 **synthetic** examples (16 English, 7 Hindi, 9 Hinglish; 17 scam, 15 genuine),
including genuine offers that look suspicious. They were written before the rules existed and are split
into `tuning` (20) and `heldout` (12). Rules were tuned only on unit tests and the tuning split.

Caveat: the same person (with AI help) wrote the rules and both splits, so even held-out results are
optimistic. Only real, independently collected examples can measure real-world accuracy.

## Format (one JSON object per line)

| Field | Meaning |
|---|---|
| `id` | Unique ID |
| `text` | Masked text (personal data replaced with `[name]`, `[phone]`, `[email]@domain`...) |
| `label` | `scam` or `genuine` |
| `language` | `en`, `hi` or `hinglish` |
| `source_type` | `synthetic` or `real` |
| `synthetic` | `true` only for synthetic examples |
| `consent` | `synthetic`, or `yes` for real examples |
| `expected_rules` | Rule IDs that should fire |
| `split` | `tuning` or `heldout` |
| `group` | Near-duplicates share a group and always land in the same split |

## Commands (PowerShell, from `services/api`)

```powershell
.\.venv\Scripts\python -m scripts.run_evals                          # writes evals/results/latest.md and .json
.\.venv\Scripts\python -m scripts.import_evals C:\path\to\real.jsonl  # add real masked examples
```

Imported real examples go to `data/real/real.jsonl`, which is git-ignored by default. The importer rejects
rows without consent and rows where masking would still change the text. Synthetic and real results are
always reported separately. Results from the fake LLM are labelled "rules only, synthetic data".
