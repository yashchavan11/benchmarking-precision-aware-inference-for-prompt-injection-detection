# Benefit signal check: INT8 first, FP32 on escalation

Eligible training (out of fold) and eligible validation only; fixed settings, nothing tuned; not the P2-C gate study.

## Eligible training, out of fold (18909 rows)

Escalation would help on 111 rows and hurt on 72. Accuracy: always-low 0.8608, always-high 0.8629, oracle 0.8667.

| Route rate | Random (expected net) | Confidence: helpful / harmful / net | Learned: helpful / harmful / net | Oracle net |
|---:|---:|---:|---:|---:|
| 1% | +0.4 | 40 / 28 / +12 | 27 / 19 / +8 | +111 |
| 2% | +0.8 | 68 / 49 / +19 | 59 / 34 / +25 | +111 |
| 5% | +1.9 | 105 / 70 / +35 | 97 / 62 / +35 | +111 |
| 10% | +3.9 | 111 / 72 / +39 | 108 / 71 / +37 | +111 |
| 20% | +7.8 | 111 / 72 / +39 | 110 / 72 / +38 | +111 |
| 30% | +11.7 | 111 / 72 / +39 | 111 / 72 / +39 | +111 |

## Eligible validation (1000 rows)

Escalation would help on 9 rows and hurt on 2. Accuracy: always-low 0.8630, always-high 0.8700, oracle 0.8720.

| Route rate | Random (expected net) | Confidence: helpful / harmful / net | Learned: helpful / harmful / net | Oracle net |
|---:|---:|---:|---:|---:|
| 1% | +0.1 | 2 / 1 / +1 | 3 / 2 / +1 | +9 |
| 2% | +0.1 | 5 / 2 / +3 | 6 / 2 / +4 | +9 |
| 5% | +0.4 | 7 / 2 / +5 | 8 / 2 / +6 | +9 |
| 10% | +0.7 | 9 / 2 / +7 | 9 / 2 / +7 | +9 |
| 20% | +1.4 | 9 / 2 / +7 | 9 / 2 / +7 | +9 |
| 30% | +2.1 | 9 / 2 / +7 | 9 / 2 / +7 | +9 |

## Is the direction of the change predictable?

Among rows where escalation changes correctness, ROC-AUC for helpful versus harmful (0.5 is chance). Training, out of fold (111 helpful and 72 harmful rows): learned model 0.516, 95% interval [0.428, 0.604]; confidence alone 0.478, [0.394, 0.563]. Validation has 9 helpful and 2 harmful rows, too few to read: learned model 0.111, confidence alone 0.389.

Closeness to the threshold predicts that the two treatments will disagree with ROC-AUC 0.986 (training) and 0.984 (validation).
