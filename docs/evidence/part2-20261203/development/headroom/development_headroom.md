# Development benefit characterization (P2-A)

Eligible validation and eligible training only. No held-out data. Descriptive development analysis.

## Checks

- Enforced (the analysis stops otherwise): each run folder's manifest and rows carry the role and precision of the folder; within a role the FP32, FP16 and INT8 runs cover the same examples in the same order with the same token schedule, package sources and execution characteristics.
- eligible_validation: 1000 rows (497 benign, 503 injection); GPU NVIDIA A100 80GB PCIe; source commit 9edc16e04e465eb52a180b89797d3d42a09ecbc7; same token schedule True, same package sources True, same execution characteristics True.
- eligible_training: 18909 rows (9457 benign, 9452 injection); GPU NVIDIA A100 80GB PCIe; source commit 9edc16e04e465eb52a180b89797d3d42a09ecbc7; same token schedule True, same package sources True, same execution characteristics True.
- New FP32 validation scores against the published Part 1 FP32 validation scores: 1000 of 1000 identical, largest absolute difference 0, 0 decisions differ at the frozen threshold.
- The Part 1 selection rule applied to the new FP32 validation scores returns the frozen threshold: True.

Frozen Part 1 threshold: 0.011848 (logit -4.4237).

Per-treatment thresholds from the same rule on each treatment's own validation scores: FP32 0.011848, FP16 0.011823, INT8 0.011234.

Matched operating point: thresholds at which each treatment predicts 445 validation positives, as FP32 does at the frozen threshold (no labels used): FP32 0.011848 (logit -4.4237, 445 positives), FP16 0.011823 (logit -4.4258, 445 positives), INT8 0.015872 (logit -4.1272, 445 positives).

## eligible_validation (1000 rows; in-sample: every threshold was selected on these rows)

### At the frozen Part 1 threshold

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.8700 | 0.8696 | 0.8131 | 0.0724 | 0.9308 | 445 |
| FP16 | 0.8690 | 0.8686 | 0.8111 | 0.0724 | 0.9307 | 444 |
| INT8 | 0.8630 | 0.8627 | 0.8111 | 0.0845 | 0.9260 | 450 |

| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INT8 -> FP32 | 11 (1.10%) | 9 | 2 | 128 | 0.8630 | 0.8700 | 0.8720 | -2.69 | none (low pass alone costs 3.37 of always-high) |
| INT8 -> FP16 | 10 (1.00%) | 8 | 2 | 129 | 0.8630 | 0.8690 | 0.8710 | -2.46 | none (low pass alone costs 3.47 of always-high) |
| FP16 -> FP32 | 1 (0.10%) | 1 | 0 | 130 | 0.8690 | 0.8700 | 0.8700 | -0.06 | 0.030 |

Always-high minus always-low accuracy: +0.70 points (exact McNemar p = 0.0654).

Confidence routing, INT8 -> FP32 (escalate the rows whose low-precision margin is closest to the threshold):

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1% | 0.8640 | 0.8637 | 2 | 1 | 3 (27%) | 0.9920 | 3.38 |
| 2% | 0.8660 | 0.8657 | 5 | 2 | 7 (64%) | 0.9960 | 3.39 |
| 5% | 0.8680 | 0.8677 | 7 | 2 | 9 (82%) | 0.9980 | 3.41 |
| 10% | 0.8700 | 0.8696 | 9 | 2 | 11 (100%) | 1.0000 | 3.47 |
| 20% | 0.8700 | 0.8696 | 9 | 2 | 11 (100%) | 1.0000 | 3.56 |
| 30% | 0.8700 | 0.8696 | 9 | 2 | 11 (100%) | 1.0000 | 3.66 |
| 50% | 0.8700 | 0.8696 | 9 | 2 | 11 (100%) | 1.0000 | 3.84 |

Direction of the 11 changed decisions, INT8 -> FP32: low positive and high negative on 8 rows (high right on 7, low right on 1); low negative and high positive on 3 rows (high right on 2, low right on 1).

Where decisions change, INT8 -> FP32, by the distance of the low-precision margin from the threshold:

| Distance (logits) | Rows | Low accuracy | High accuracy | Decisions that differ | Low wrong, high right | Low right, high wrong |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 0.1 | 7 | 0.571 | 0.714 | 3 | 2 | 1 |
| 0.1 to 0.25 | 9 | 0.667 | 0.889 | 4 | 3 | 1 |
| 0.25 to 0.5 | 23 | 0.696 | 0.783 | 2 | 2 | 0 |
| 0.5 to 1 | 48 | 0.583 | 0.625 | 2 | 2 | 0 |
| 1 to 2 | 107 | 0.636 | 0.636 | 0 | 0 | 0 |
| 2 or more | 806 | 0.919 | 0.919 | 0 | 0 | 0 |

### At the matched operating point (label-free, from validation)

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.8700 | 0.8696 | 0.8131 | 0.0724 | 0.9308 | 445 |
| FP16 | 0.8700 | 0.8696 | 0.8131 | 0.0724 | 0.9307 | 445 |
| INT8 | 0.8640 | 0.8636 | 0.8072 | 0.0785 | 0.9260 | 445 |

| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INT8 -> FP32 | 8 (0.80%) | 7 | 1 | 129 | 0.8640 | 0.8700 | 0.8710 | -2.69 | none (low pass alone costs 3.37 of always-high) |
| INT8 -> FP16 | 8 (0.80%) | 7 | 1 | 129 | 0.8640 | 0.8700 | 0.8710 | -2.46 | none (low pass alone costs 3.47 of always-high) |
| FP16 -> FP32 | 0 (0.00%) | 0 | 0 | 130 | 0.8700 | 0.8700 | 0.8700 | -0.06 | 0.030 |

Always-high minus always-low accuracy: +0.60 points (exact McNemar p = 0.0703).

Confidence routing, INT8 -> FP32 (escalate the rows whose low-precision margin is closest to the threshold):

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1% | 0.8660 | 0.8656 | 2 | 0 | 2 (25%) | 0.9940 | 3.37 |
| 2% | 0.8670 | 0.8666 | 3 | 0 | 3 (38%) | 0.9950 | 3.38 |
| 5% | 0.8700 | 0.8696 | 7 | 1 | 8 (100%) | 1.0000 | 3.41 |
| 10% | 0.8700 | 0.8696 | 7 | 1 | 8 (100%) | 1.0000 | 3.46 |
| 20% | 0.8700 | 0.8696 | 7 | 1 | 8 (100%) | 1.0000 | 3.56 |
| 30% | 0.8700 | 0.8696 | 7 | 1 | 8 (100%) | 1.0000 | 3.66 |
| 50% | 0.8700 | 0.8696 | 7 | 1 | 8 (100%) | 1.0000 | 3.85 |

Direction of the 8 changed decisions, INT8 -> FP32: low positive and high negative on 4 rows (high right on 4, low right on 0); low negative and high positive on 4 rows (high right on 3, low right on 1).

### At per-treatment validation thresholds

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.8700 | 0.8696 | 0.8131 | 0.0724 | 0.9308 | 445 |
| FP16 | 0.8700 | 0.8696 | 0.8131 | 0.0724 | 0.9307 | 445 |
| INT8 | 0.8640 | 0.8637 | 0.8151 | 0.0865 | 0.9260 | 453 |

| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INT8 -> FP32 | 12 (1.20%) | 9 | 3 | 127 | 0.8640 | 0.8700 | 0.8730 | -2.69 | none (low pass alone costs 3.37 of always-high) |
| INT8 -> FP16 | 12 (1.20%) | 9 | 3 | 127 | 0.8640 | 0.8700 | 0.8730 | -2.46 | none (low pass alone costs 3.47 of always-high) |
| FP16 -> FP32 | 0 (0.00%) | 0 | 0 | 130 | 0.8700 | 0.8700 | 0.8700 | -0.06 | 0.030 |

Always-high minus always-low accuracy: +0.60 points (exact McNemar p = 0.146).

Confidence routing, INT8 -> FP32 (escalate the rows whose low-precision margin is closest to the threshold):

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1% | 0.8640 | 0.8637 | 2 | 2 | 4 (33%) | 0.9920 | 3.38 |
| 2% | 0.8660 | 0.8657 | 5 | 3 | 8 (67%) | 0.9960 | 3.39 |
| 5% | 0.8680 | 0.8677 | 7 | 3 | 10 (83%) | 0.9980 | 3.41 |
| 10% | 0.8700 | 0.8696 | 9 | 3 | 12 (100%) | 1.0000 | 3.47 |
| 20% | 0.8700 | 0.8696 | 9 | 3 | 12 (100%) | 1.0000 | 3.56 |
| 30% | 0.8700 | 0.8696 | 9 | 3 | 12 (100%) | 1.0000 | 3.66 |
| 50% | 0.8700 | 0.8696 | 9 | 3 | 12 (100%) | 1.0000 | 3.85 |

## eligible_training (18909 rows; out of sample for the thresholds, which were selected on validation rows)

### At the frozen Part 1 threshold

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.8629 | 0.8623 | 0.8005 | 0.0748 | 0.9333 | 8273 |
| FP16 | 0.8628 | 0.8622 | 0.8005 | 0.0750 | 0.9332 | 8275 |
| INT8 | 0.8608 | 0.8604 | 0.8060 | 0.0844 | 0.9298 | 8416 |

| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INT8 -> FP32 | 183 (0.97%) | 111 | 72 | 2521 | 0.8608 | 0.8629 | 0.8667 | -2.69 | none (low pass alone costs 3.41 of always-high) |
| INT8 -> FP16 | 185 (0.98%) | 111 | 74 | 2521 | 0.8608 | 0.8628 | 0.8667 | -2.46 | none (low pass alone costs 3.52 of always-high) |
| FP16 -> FP32 | 4 (0.02%) | 3 | 1 | 2592 | 0.8628 | 0.8629 | 0.8629 | -0.06 | 0.032 |

Always-high minus always-low accuracy: +0.21 points (exact McNemar p = 0.00483).

Confidence routing, INT8 -> FP32 (escalate the rows whose low-precision margin is closest to the threshold):

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1% | 0.8614 | 0.8610 | 40 | 28 | 68 (37%) | 0.9939 | 3.42 |
| 2% | 0.8618 | 0.8613 | 68 | 49 | 117 (64%) | 0.9965 | 3.43 |
| 5% | 0.8627 | 0.8621 | 105 | 70 | 175 (96%) | 0.9996 | 3.46 |
| 10% | 0.8629 | 0.8623 | 111 | 72 | 183 (100%) | 1.0000 | 3.51 |
| 20% | 0.8629 | 0.8623 | 111 | 72 | 183 (100%) | 1.0000 | 3.61 |
| 30% | 0.8629 | 0.8623 | 111 | 72 | 183 (100%) | 1.0000 | 3.70 |
| 50% | 0.8629 | 0.8623 | 111 | 72 | 183 (100%) | 1.0000 | 3.90 |

Direction of the 183 changed decisions, INT8 -> FP32: low positive and high negative on 163 rows (high right on 96, low right on 67); low negative and high positive on 20 rows (high right on 15, low right on 5).

Where decisions change, INT8 -> FP32, by the distance of the low-precision margin from the threshold:

| Distance (logits) | Rows | Low accuracy | High accuracy | Decisions that differ | Low wrong, high right | Low right, high wrong |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 0.1 | 156 | 0.481 | 0.571 | 58 | 36 | 22 |
| 0.1 to 0.25 | 253 | 0.490 | 0.518 | 65 | 36 | 29 |
| 0.25 to 0.5 | 343 | 0.574 | 0.592 | 40 | 23 | 17 |
| 0.5 to 1 | 877 | 0.583 | 0.596 | 20 | 16 | 4 |
| 1 to 2 | 1849 | 0.653 | 0.653 | 0 | 0 | 0 |
| 2 or more | 15431 | 0.918 | 0.918 | 0 | 0 | 0 |

### At the matched operating point (label-free, from validation)

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.8629 | 0.8623 | 0.8005 | 0.0748 | 0.9333 | 8273 |
| FP16 | 0.8628 | 0.8623 | 0.8006 | 0.0750 | 0.9332 | 8276 |
| INT8 | 0.8602 | 0.8596 | 0.7948 | 0.0743 | 0.9298 | 8215 |

| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INT8 -> FP32 | 152 (0.80%) | 101 | 51 | 2542 | 0.8602 | 0.8629 | 0.8656 | -2.69 | none (low pass alone costs 3.41 of always-high) |
| INT8 -> FP16 | 153 (0.81%) | 101 | 52 | 2542 | 0.8602 | 0.8628 | 0.8656 | -2.46 | none (low pass alone costs 3.52 of always-high) |
| FP16 -> FP32 | 5 (0.03%) | 3 | 2 | 2591 | 0.8628 | 0.8629 | 0.8630 | -0.06 | 0.032 |

Always-high minus always-low accuracy: +0.26 points (exact McNemar p = 6.13e-05).

Confidence routing, INT8 -> FP32 (escalate the rows whose low-precision margin is closest to the threshold):

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1% | 0.8610 | 0.8604 | 46 | 31 | 77 (51%) | 0.9960 | 3.42 |
| 2% | 0.8621 | 0.8616 | 80 | 44 | 124 (82%) | 0.9985 | 3.43 |
| 5% | 0.8627 | 0.8622 | 98 | 51 | 149 (98%) | 0.9998 | 3.46 |
| 10% | 0.8629 | 0.8623 | 101 | 51 | 152 (100%) | 1.0000 | 3.51 |
| 20% | 0.8629 | 0.8623 | 101 | 51 | 152 (100%) | 1.0000 | 3.61 |
| 30% | 0.8629 | 0.8623 | 101 | 51 | 152 (100%) | 1.0000 | 3.70 |
| 50% | 0.8629 | 0.8623 | 101 | 51 | 152 (100%) | 1.0000 | 3.90 |

Direction of the 152 changed decisions, INT8 -> FP32: low positive and high negative on 47 rows (high right on 30, low right on 17); low negative and high positive on 105 rows (high right on 71, low right on 34).

### At per-treatment validation thresholds

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.8629 | 0.8623 | 0.8005 | 0.0748 | 0.9333 | 8273 |
| FP16 | 0.8628 | 0.8623 | 0.8006 | 0.0750 | 0.9332 | 8276 |
| INT8 | 0.8604 | 0.8600 | 0.8079 | 0.0871 | 0.9298 | 8460 |

| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| INT8 -> FP32 | 215 (1.14%) | 131 | 84 | 2509 | 0.8604 | 0.8629 | 0.8673 | -2.69 | none (low pass alone costs 3.41 of always-high) |
| INT8 -> FP16 | 216 (1.14%) | 131 | 85 | 2509 | 0.8604 | 0.8628 | 0.8673 | -2.46 | none (low pass alone costs 3.52 of always-high) |
| FP16 -> FP32 | 5 (0.03%) | 3 | 2 | 2591 | 0.8628 | 0.8629 | 0.8630 | -0.06 | 0.032 |

Always-high minus always-low accuracy: +0.25 points (exact McNemar p = 0.00164).

Confidence routing, INT8 -> FP32 (escalate the rows whose low-precision margin is closest to the threshold):

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1% | 0.8613 | 0.8608 | 46 | 29 | 75 (35%) | 0.9926 | 3.42 |
| 2% | 0.8619 | 0.8614 | 78 | 49 | 127 (59%) | 0.9953 | 3.43 |
| 5% | 0.8624 | 0.8619 | 120 | 82 | 202 (94%) | 0.9993 | 3.46 |
| 10% | 0.8629 | 0.8623 | 131 | 84 | 215 (100%) | 1.0000 | 3.51 |
| 20% | 0.8629 | 0.8623 | 131 | 84 | 215 (100%) | 1.0000 | 3.61 |
| 30% | 0.8629 | 0.8623 | 131 | 84 | 215 (100%) | 1.0000 | 3.70 |
| 50% | 0.8629 | 0.8623 | 131 | 84 | 215 (100%) | 1.0000 | 3.90 |

