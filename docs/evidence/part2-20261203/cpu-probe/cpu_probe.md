# CPU INT8 feasibility probe

Exploratory feasibility probe on a CPU node; eligible training rows only; not a study result.

CPU: Intel(R) Xeon(R) Platinum 8468, 8 threads. torch 2.9.1+cu126. Quantized engine: x86.

## Batch-one latency (median ms) on a fixed benign passage

| Model | 16 tokens | 64 tokens | 128 tokens | 256 tokens | 512 tokens |
|---|---:|---:|---:|---:|---:|
| fp32_cpu | 86 | 166 | 233 | 385 | 740 |
| int8_dynamic_per_channel | 49 | 95 | 137 | 229 | 417 |
| int8_dynamic_per_tensor | 41 | 101 | 133 | 231 | 454 |
| int8_dynamic_per_channel speedup over FP32 | 1.73x | 1.74x | 1.71x | 1.68x | 1.77x |
| int8_dynamic_per_tensor speedup over FP32 | 2.11x | 1.65x | 1.76x | 1.67x | 1.63x |

## 512 training rows (selection half 244, evaluation half 268)

Own thresholds come from the selection half; accuracy and macro-F1 are on the evaluation half. The frozen Part 1 threshold (0.011848) was selected on validation rows with FP32 scores.

| Model | ROC-AUC, all rows | Accuracy, own threshold | Macro-F1, own threshold | Accuracy, frozen Part 1 threshold | Macro-F1, frozen Part 1 threshold | Mean ms per row |
|---|---:|---:|---:|---:|---:|---:|
| fp32_cpu | 0.9420 | 0.8433 | 0.8426 | 0.8843 | 0.8843 | 266 |
| int8_dynamic_per_channel | 0.9410 | 0.8806 | 0.8805 | 0.8246 | 0.8208 | 157 |
| int8_dynamic_per_tensor | 0.9332 | 0.8507 | 0.8507 | 0.8321 | 0.8285 | 157 |

### int8_dynamic_per_channel first, FP32 on escalation

All 512 rows: logit margin shift against FP32 mean +2.02 (standard deviation 1.82); margin correlation 0.936 (Pearson), 0.934 (rank). ROC-AUC difference -0.10 points, 95% interval [-1.37, +1.11] (paired row bootstrap within class, 2000 draws).

Evaluation half (268 rows), int8_dynamic_per_channel at its own selection-half threshold. Low costs 0.59 of high per row on these inputs. Route rate at which the cascade stops saving time: 0.41 as a uniform-cost bound, 0.38 measured with confidence routing.

#### FP32 at the frozen Part 1 threshold (not selected on these rows)

The frozen Part 1 threshold was selected on validation rows, not on these rows.

Decisions differ on 17 of 268 rows (recoverable 9, harmful 8, both wrong 23). Accuracy 0.8806 (low) against 0.8843 (FP32); macro-F1 0.8805 against 0.8843.

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.8806 | 0.8805 | 0 | 0 | 0.9366 | 0.59 |
| 5% | 0.8806 | 0.8806 | 3 | 3 | 0.9590 | 0.64 |
| 10% | 0.8881 | 0.8880 | 6 | 4 | 0.9739 | 0.71 |
| 20% | 0.8881 | 0.8881 | 8 | 6 | 0.9888 | 0.83 |
| 30% | 0.8918 | 0.8918 | 9 | 6 | 0.9925 | 0.93 |
| 50% | 0.8881 | 0.8881 | 9 | 7 | 0.9963 | 1.13 |
| 100% | 0.8843 | 0.8843 | 9 | 8 | 1.0000 | 1.59 |

#### FP32 at its own selection-half threshold (threshold-noise limited)

Limited by threshold noise: FP32's own threshold was selected on 244 rows and gives macro-F1 0.8426 on the evaluation half, against 0.8843 at the frozen Part 1 threshold. Not evidence that escalation hurts.

Decisions differ on 24 of 268 rows (recoverable 7, harmful 17, both wrong 25). Accuracy 0.8806 (low) against 0.8433 (FP32); macro-F1 0.8805 against 0.8426.

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.8806 | 0.8805 | 0 | 0 | 0.9104 | 0.59 |
| 5% | 0.8769 | 0.8769 | 2 | 3 | 0.9291 | 0.64 |
| 10% | 0.8694 | 0.8694 | 3 | 6 | 0.9440 | 0.71 |
| 20% | 0.8619 | 0.8618 | 5 | 10 | 0.9664 | 0.83 |
| 30% | 0.8545 | 0.8541 | 6 | 13 | 0.9813 | 0.93 |
| 50% | 0.8507 | 0.8502 | 7 | 15 | 0.9925 | 1.13 |
| 100% | 0.8433 | 0.8426 | 7 | 17 | 1.0000 | 1.59 |

### int8_dynamic_per_tensor first, FP32 on escalation

All 512 rows: logit margin shift against FP32 mean +1.92 (standard deviation 1.92); margin correlation 0.934 (Pearson), 0.931 (rank). ROC-AUC difference -0.88 points, 95% interval [-2.30, +0.47] (paired row bootstrap within class, 2000 draws).

Evaluation half (268 rows), int8_dynamic_per_tensor at its own selection-half threshold. Low costs 0.59 of high per row on these inputs. Route rate at which the cascade stops saving time: 0.41 as a uniform-cost bound, 0.40 measured with confidence routing.

#### FP32 at the frozen Part 1 threshold (not selected on these rows)

The frozen Part 1 threshold was selected on validation rows, not on these rows.

Decisions differ on 19 of 268 rows (recoverable 14, harmful 5, both wrong 26). Accuracy 0.8507 (low) against 0.8843 (FP32); macro-F1 0.8507 against 0.8843.

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.8507 | 0.8507 | 0 | 0 | 0.9291 | 0.59 |
| 5% | 0.8769 | 0.8769 | 7 | 0 | 0.9552 | 0.65 |
| 10% | 0.8843 | 0.8843 | 10 | 1 | 0.9701 | 0.69 |
| 20% | 0.8881 | 0.8881 | 12 | 2 | 0.9813 | 0.80 |
| 30% | 0.8918 | 0.8918 | 14 | 3 | 0.9925 | 0.90 |
| 50% | 0.8881 | 0.8881 | 14 | 4 | 0.9963 | 1.11 |
| 100% | 0.8843 | 0.8843 | 14 | 5 | 1.0000 | 1.59 |

#### FP32 at its own selection-half threshold (threshold-noise limited)

Limited by threshold noise: FP32's own threshold was selected on 244 rows and gives macro-F1 0.8426 on the evaluation half, against 0.8843 at the frozen Part 1 threshold. Not evidence that escalation hurts.

Decisions differ on 18 of 268 rows (recoverable 8, harmful 10, both wrong 32). Accuracy 0.8507 (low) against 0.8433 (FP32); macro-F1 0.8507 against 0.8426.

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.8507 | 0.8507 | 0 | 0 | 0.9328 | 0.59 |
| 5% | 0.8657 | 0.8656 | 4 | 0 | 0.9478 | 0.65 |
| 10% | 0.8619 | 0.8618 | 5 | 2 | 0.9590 | 0.69 |
| 20% | 0.8619 | 0.8617 | 7 | 4 | 0.9739 | 0.80 |
| 30% | 0.8582 | 0.8578 | 8 | 6 | 0.9851 | 0.90 |
| 50% | 0.8470 | 0.8464 | 8 | 9 | 0.9963 | 1.11 |
| 100% | 0.8433 | 0.8426 | 8 | 10 | 1.0000 | 1.59 |
