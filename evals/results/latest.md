# HireSafe evaluation results

## Synthetic examples

**Rules only, synthetic data. The fake LLM reader was used; these numbers measure the rules on made-up examples and do not measure real-world or AI accuracy.**

### Tuning split

- Examples: 20 (10 scam, 10 genuine)
- Recall (scams flagged High or Medium): 100.0%
- Precision (flagged that are scams): 83.3%
- False-positive rate (genuine flagged): 20.0%
- High only: recall 100.0%, precision 100.0%
- Not enough information rate: 40.0%
- Exact rule match with expected_rules: 100.0%
- Median time per check: 1.1 ms
- Cost per check: Rs 0.00

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 10 | 0 | 0 | 0 |
| genuine | 0 | 2 | 0 | 8 |

Mistakes in the tuning split: 2

- `syn-t07` (en, genuine, got medium): genuine offer flagged medium
- `syn-t18` (en, genuine, got medium): genuine offer flagged medium

### Heldout split

- Examples: 12 (7 scam, 5 genuine)
- Recall (scams flagged High or Medium): 100.0%
- Precision (flagged that are scams): 77.8%
- False-positive rate (genuine flagged): 40.0%
- High only: recall 85.7%, precision 100.0%
- Not enough information rate: 25.0%
- Exact rule match with expected_rules: 100.0%
- Median time per check: 0.9 ms
- Cost per check: Rs 0.00

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 6 | 1 | 0 | 0 |
| genuine | 0 | 2 | 0 | 3 |

Mistakes in the heldout split: 2

- `syn-h04` (en, genuine, got medium): genuine offer flagged medium
- `syn-h12` (hinglish, genuine, got medium): genuine offer flagged medium

## Real examples

None yet.

