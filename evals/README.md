# Evaluation

Two synthetic sets, both written before the code they test and both split into `tuning` and `heldout`:

- `data/synthetic.jsonl` ("core"): 32 examples (16 English, 7 Hindi, 9 Hinglish; 17 scam, 15 genuine),
  written before the M1 rules (20 tuning, 12 held-out).
- `data/payment_wording.jsonl` ("payment"): 40 examples (19 English, 11 Hindi, 10 Hinglish; 22 scam,
  18 genuine), written before the M1.5 payment-claim code (24 tuning, 16 held-out). Mostly indirect payment
  wording ("cover Rs 1,200", "contribution", "kharcha uthana") and employer-pays text.

The runner evaluates every example in two modes on the same text: `rules_only` and `rules_fake_llm`
(pattern rules plus claims from the deterministic fake LLM). The fake is a plumbing test, not a measure
of a real model. Synthetic results can reject an LLM but cannot approve it (docs/DECISIONS.md, 42).

Caveat: the same person (with AI help) wrote the rules, the fake and every split, so even held-out results
are optimistic. Only real, independently collected examples can measure real-world accuracy.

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
