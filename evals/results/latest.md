# HireSafe evaluation results

**Synthetic results can reject the LLM but cannot approve it** (decision 42). The real LLM stays off until it has been tested on at least 10 real scams and 10 real genuine offers.

**The fake LLM is a plumbing test** (decision 45): `rules_fake_llm` shows that the claim path works, not how good a real model would be. On the payment set, its held-out numbers are weak evidence (decision 46).

All synthetic numbers are **rules only, synthetic data** and do not measure real-world or AI accuracy. Flagged = High or Medium.

## Set: core

### core / tuning: rules only vs rules + fake LLM

| Measure | rules_only | rules_fake_llm |
|---|---|---|
| Missed scams | 0 of 10 | 0 of 10 |
| False alarms (Medium or High) | 2 of 10 | 2 of 10 |
| Genuine marked High | 0 of 10 | 0 of 10 |
| Scams flagged | 10 of 10 (100.0%) | 10 of 10 (100.0%) |
| Precision | 10 of 12 (83.3%) | 10 of 12 (83.3%) |
| Median time | 1.8 ms | 2.4 ms |
| Cost per 1,000 checks | $0.00 | $0.00 |

#### rules_only

- Examples: 20 (10 scam, 10 genuine)
- Scams flagged (recall): 10 of 10 (100.0%)
- Missed scams: 0 (none)
- Flagged that are scams (precision): 10 of 12 (83.3%)
- Genuine offers flagged (false alarms): 2 of 10 (20.0%) (`syn-t07`, `syn-t18`)
- Genuine offers marked High: 0 of 10 (0.0%)
- High only: recall 10 of 10 (100.0%), precision 10 of 10 (100.0%)
- Not enough information: 8 of 20 (40.0%)
- Exact rule match with expected_rules: 19 of 20 (95.0%)
- Partial (rules only after an AI failure): 0 of 20 (0.0%)
- Median time per check: 1.8 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 10 | 0 | 0 | 0 |
| genuine | 0 | 2 | 0 | 8 |

Mistakes (rules_only, tuning): 3 of 20

- `syn-t07` (en, genuine, got medium): genuine offer flagged medium
- `syn-t18` (en, genuine, got medium): genuine offer flagged medium
- `syn-t19` (en, scam, got high): unexpected rules: TASK_EARNING

#### rules_fake_llm

- Examples: 20 (10 scam, 10 genuine)
- Scams flagged (recall): 10 of 10 (100.0%)
- Missed scams: 0 (none)
- Flagged that are scams (precision): 10 of 12 (83.3%)
- Genuine offers flagged (false alarms): 2 of 10 (20.0%) (`syn-t07`, `syn-t18`)
- Genuine offers marked High: 0 of 10 (0.0%)
- High only: recall 10 of 10 (100.0%), precision 10 of 10 (100.0%)
- Not enough information: 8 of 20 (40.0%)
- Exact rule match with expected_rules: 19 of 20 (95.0%)
- Partial (rules only after an AI failure): 0 of 20 (0.0%)
- Median time per check: 2.4 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 10 | 0 | 0 | 0 |
| genuine | 0 | 2 | 0 | 8 |

Mistakes (rules_fake_llm, tuning): 3 of 20

- `syn-t07` (en, genuine, got medium): genuine offer flagged medium
- `syn-t18` (en, genuine, got medium): genuine offer flagged medium
- `syn-t19` (en, scam, got high): unexpected rules: TASK_EARNING

### core / heldout: rules only vs rules + fake LLM

| Measure | rules_only | rules_fake_llm |
|---|---|---|
| Missed scams | 0 of 7 | 0 of 7 |
| False alarms (Medium or High) | 2 of 5 | 2 of 5 |
| Genuine marked High | 0 of 5 | 0 of 5 |
| Scams flagged | 7 of 7 (100.0%) | 7 of 7 (100.0%) |
| Precision | 7 of 9 (77.8%) | 7 of 9 (77.8%) |
| Median time | 1.8 ms | 1.9 ms |
| Cost per 1,000 checks | $0.00 | $0.00 |

#### rules_only

- Examples: 12 (7 scam, 5 genuine)
- Scams flagged (recall): 7 of 7 (100.0%)
- Missed scams: 0 (none)
- Flagged that are scams (precision): 7 of 9 (77.8%)
- Genuine offers flagged (false alarms): 2 of 5 (40.0%) (`syn-h04`, `syn-h12`)
- Genuine offers marked High: 0 of 5 (0.0%)
- High only: recall 6 of 7 (85.7%), precision 6 of 6 (100.0%)
- Not enough information: 3 of 12 (25.0%)
- Exact rule match with expected_rules: 12 of 12 (100.0%)
- Partial (rules only after an AI failure): 0 of 12 (0.0%)
- Median time per check: 1.8 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 6 | 1 | 0 | 0 |
| genuine | 0 | 2 | 0 | 3 |

Mistakes (rules_only, heldout): 2 of 12

- `syn-h04` (en, genuine, got medium): genuine offer flagged medium
- `syn-h12` (hinglish, genuine, got medium): genuine offer flagged medium

#### rules_fake_llm

- Examples: 12 (7 scam, 5 genuine)
- Scams flagged (recall): 7 of 7 (100.0%)
- Missed scams: 0 (none)
- Flagged that are scams (precision): 7 of 9 (77.8%)
- Genuine offers flagged (false alarms): 2 of 5 (40.0%) (`syn-h04`, `syn-h12`)
- Genuine offers marked High: 0 of 5 (0.0%)
- High only: recall 6 of 7 (85.7%), precision 6 of 6 (100.0%)
- Not enough information: 3 of 12 (25.0%)
- Exact rule match with expected_rules: 12 of 12 (100.0%)
- Partial (rules only after an AI failure): 0 of 12 (0.0%)
- Median time per check: 1.9 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 6 | 1 | 0 | 0 |
| genuine | 0 | 2 | 0 | 3 |

Mistakes (rules_fake_llm, heldout): 2 of 12

- `syn-h04` (en, genuine, got medium): genuine offer flagged medium
- `syn-h12` (hinglish, genuine, got medium): genuine offer flagged medium

## Set: payment

### payment / tuning: rules only vs rules + fake LLM

| Measure | rules_only | rules_fake_llm |
|---|---|---|
| Missed scams | 9 of 13 | 0 of 13 |
| False alarms (Medium or High) | 0 of 11 | 1 of 11 |
| Genuine marked High | 0 of 11 | 0 of 11 |
| Scams flagged | 4 of 13 (30.8%) | 13 of 13 (100.0%) |
| Precision | 4 of 4 (100.0%) | 13 of 14 (92.9%) |
| Median time | 0.7 ms | 1.0 ms |
| Cost per 1,000 checks | $0.00 | $0.00 |

#### rules_only

- Examples: 24 (13 scam, 11 genuine)
- Scams flagged (recall): 4 of 13 (30.8%)
- Missed scams: 9 (`pay-t01`, `pay-t02`, `pay-t03`, `pay-t05`, `pay-t10`, `pay-t11`, `pay-t15`, `pay-t16`, `pay-t23`)
- Flagged that are scams (precision): 4 of 4 (100.0%)
- Genuine offers flagged (false alarms): 0 of 11 (0.0%) (none)
- Genuine offers marked High: 0 of 11 (0.0%)
- High only: recall 4 of 13 (30.8%), precision 4 of 4 (100.0%)
- Not enough information: 20 of 24 (83.3%)
- Exact rule match with expected_rules: 14 of 24 (58.3%)
- Partial (rules only after an AI failure): 0 of 24 (0.0%)
- Median time per check: 0.7 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 4 | 0 | 0 | 9 |
| genuine | 0 | 0 | 0 | 11 |

Mistakes (rules_only, tuning): 10 of 24

- `pay-t01` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t02` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t03` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t05` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t10` (hinglish, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t11` (hinglish, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t15` (hi, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t16` (hi, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-t21` (en, scam, got high): rules not fired: PRESSURE
- `pay-t23` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT

#### rules_fake_llm

- Examples: 24 (13 scam, 11 genuine)
- Scams flagged (recall): 13 of 13 (100.0%)
- Missed scams: 0 (none)
- Flagged that are scams (precision): 13 of 14 (92.9%)
- Genuine offers flagged (false alarms): 1 of 11 (9.1%) (`pay-t19`)
- Genuine offers marked High: 0 of 11 (0.0%)
- High only: recall 4 of 13 (30.8%), precision 4 of 4 (100.0%)
- Not enough information: 10 of 24 (41.7%)
- Exact rule match with expected_rules: 22 of 24 (91.7%)
- Partial (rules only after an AI failure): 0 of 24 (0.0%)
- Median time per check: 1.0 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 4 | 9 | 0 | 0 |
| genuine | 0 | 1 | 0 | 10 |

Mistakes (rules_fake_llm, tuning): 2 of 24

- `pay-t19` (hi, genuine, got medium): genuine offer flagged medium; unexpected rules: POSSIBLE_PAYMENT
- `pay-t21` (en, scam, got high): rules not fired: PRESSURE

### payment / heldout: rules only vs rules + fake LLM

| Measure | rules_only | rules_fake_llm |
|---|---|---|
| Missed scams | 7 of 9 | 3 of 9 |
| False alarms (Medium or High) | 0 of 7 | 0 of 7 |
| Genuine marked High | 0 of 7 | 0 of 7 |
| Scams flagged | 2 of 9 (22.2%) | 6 of 9 (66.7%) |
| Precision | 2 of 2 (100.0%) | 6 of 6 (100.0%) |
| Median time | 0.7 ms | 0.9 ms |
| Cost per 1,000 checks | $0.00 | $0.00 |

#### rules_only

- Examples: 16 (9 scam, 7 genuine)
- Scams flagged (recall): 2 of 9 (22.2%)
- Missed scams: 7 (`pay-h01`, `pay-h02`, `pay-h07`, `pay-h08`, `pay-h12`, `pay-h13`, `pay-h16`)
- Flagged that are scams (precision): 2 of 2 (100.0%)
- Genuine offers flagged (false alarms): 0 of 7 (0.0%) (none)
- Genuine offers marked High: 0 of 7 (0.0%)
- High only: recall 2 of 9 (22.2%), precision 2 of 2 (100.0%)
- Not enough information: 14 of 16 (87.5%)
- Exact rule match with expected_rules: 8 of 16 (50.0%)
- Partial (rules only after an AI failure): 0 of 16 (0.0%)
- Median time per check: 0.7 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 2 | 0 | 0 | 7 |
| genuine | 0 | 0 | 0 | 7 |

Mistakes (rules_only, heldout): 8 of 16

- `pay-h01` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-h02` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-h07` (hinglish, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: PAY_BEFORE_JOIN
- `pay-h08` (hinglish, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT, UNREAL_PAY
- `pay-h10` (hinglish, genuine, got not_enough_information): unexpected rules: PRESSURE
- `pay-h12` (hi, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: PAY_BEFORE_JOIN
- `pay-h13` (hi, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-h16` (hi, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT

#### rules_fake_llm

- Examples: 16 (9 scam, 7 genuine)
- Scams flagged (recall): 6 of 9 (66.7%)
- Missed scams: 3 (`pay-h02`, `pay-h08`, `pay-h13`)
- Flagged that are scams (precision): 6 of 6 (100.0%)
- Genuine offers flagged (false alarms): 0 of 7 (0.0%) (none)
- Genuine offers marked High: 0 of 7 (0.0%)
- High only: recall 2 of 9 (22.2%), precision 2 of 2 (100.0%)
- Not enough information: 10 of 16 (62.5%)
- Exact rule match with expected_rules: 10 of 16 (62.5%)
- Partial (rules only after an AI failure): 0 of 16 (0.0%)
- Median time per check: 0.9 ms
- Cost: $0.0000 per check, $0.00 per 1,000

| Label \ Level | high | medium | low | not_enough_information |
|---|---|---|---|---|
| scam | 2 | 4 | 0 | 3 |
| genuine | 0 | 0 | 0 | 7 |

Mistakes (rules_fake_llm, heldout): 6 of 16

- `pay-h02` (en, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT
- `pay-h07` (hinglish, scam, got medium): rules not fired: PAY_BEFORE_JOIN; unexpected rules: POSSIBLE_PAYMENT
- `pay-h08` (hinglish, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT, UNREAL_PAY
- `pay-h10` (hinglish, genuine, got not_enough_information): unexpected rules: PRESSURE
- `pay-h12` (hi, scam, got medium): rules not fired: PAY_BEFORE_JOIN; unexpected rules: POSSIBLE_PAYMENT
- `pay-h13` (hi, scam, got not_enough_information): missed scam (level not_enough_information); rules not fired: POSSIBLE_PAYMENT

## Set: real

No examples yet.

