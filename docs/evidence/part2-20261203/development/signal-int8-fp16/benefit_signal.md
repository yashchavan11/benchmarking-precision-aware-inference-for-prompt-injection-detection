# Benefit signal check: INT8 first, FP16 on escalation

Eligible training (out of fold) and eligible validation only; fixed settings, nothing tuned; not the P2-C gate study.

## Eligible training, out of fold (18909 rows)

Escalation would help on 111 rows and hurt on 74. Accuracy: always-low 0.8608, always-high 0.8628, oracle 0.8667.

| Route rate | Random (expected net) | Confidence: helpful / harmful / net | Learned: helpful / harmful / net | Oracle net |
|---:|---:|---:|---:|---:|
| 1% | +0.4 | 41 / 29 / +12 | 28 / 20 / +8 | +111 |
| 2% | +0.7 | 69 / 51 / +18 | 60 / 36 / +24 | +111 |
| 5% | +1.8 | 105 / 72 / +33 | 97 / 62 / +35 | +111 |
| 10% | +3.7 | 111 / 74 / +37 | 108 / 73 / +35 | +111 |
| 20% | +7.4 | 111 / 74 / +37 | 110 / 74 / +36 | +111 |
| 30% | +11.1 | 111 / 74 / +37 | 111 / 74 / +37 | +111 |

## Eligible validation (1000 rows)

Escalation would help on 8 rows and hurt on 2. Accuracy: always-low 0.8630, always-high 0.8690, oracle 0.8710.

| Route rate | Random (expected net) | Confidence: helpful / harmful / net | Learned: helpful / harmful / net | Oracle net |
|---:|---:|---:|---:|---:|
| 1% | +0.1 | 1 / 1 / +0 | 3 / 2 / +1 | +8 |
| 2% | +0.1 | 4 / 2 / +2 | 6 / 2 / +4 | +8 |
| 5% | +0.3 | 6 / 2 / +4 | 7 / 2 / +5 | +8 |
| 10% | +0.6 | 8 / 2 / +6 | 8 / 2 / +6 | +8 |
| 20% | +1.2 | 8 / 2 / +6 | 8 / 2 / +6 | +8 |
| 30% | +1.8 | 8 / 2 / +6 | 8 / 2 / +6 | +8 |

## Is the direction of the change predictable?

Among rows where escalation changes correctness, ROC-AUC for helpful versus harmful (0.5 is chance). Training, out of fold (111 helpful and 74 harmful rows): learned model 0.511, 95% interval [0.420, 0.596]; confidence alone 0.480, [0.389, 0.560]. Validation has 8 helpful and 2 harmful rows, too few to read: learned model 0.125, confidence alone 0.312.

Closeness to the threshold predicts that the two treatments will disagree with ROC-AUC 0.987 (training) and 0.982 (validation).
