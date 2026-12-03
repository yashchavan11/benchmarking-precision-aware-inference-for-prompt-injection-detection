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

| Model | ROC-AUC, all rows | Accuracy, own threshold | Macro-F1, own threshold | Macro-F1, frozen Part 1 threshold | Mean ms per row |
|---|---:|---:|---:|---:|---:|
| fp32_cpu | 0.9420 | 0.8433 | 0.8426 | 0.8843 | 266 |
| int8_dynamic_per_channel | 0.9410 | 0.8806 | 0.8805 | 0.8208 | 157 |
| int8_dynamic_per_tensor | 0.9332 | 0.8507 | 0.8507 | 0.8285 | 157 |

### int8_dynamic_per_channel first, FP32 on escalation (evaluation half, own thresholds)

Low costs 0.59 of high per row on these inputs; decisions differ on 24 of 268 rows (recoverable 7, harmful 17, both wrong 25).

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.8806 | 0.8805 | 0 | 0 | 0.9104 | 0.59 |
| 5% | 0.8769 | 0.8769 | 2 | 3 | 0.9291 | 0.64 |
| 10% | 0.8694 | 0.8694 | 3 | 6 | 0.9440 | 0.71 |
| 20% | 0.8619 | 0.8618 | 5 | 10 | 0.9664 | 0.83 |
| 30% | 0.8545 | 0.8541 | 6 | 13 | 0.9813 | 0.93 |
| 50% | 0.8507 | 0.8502 | 7 | 15 | 0.9925 | 1.13 |
| 100% | 0.8433 | 0.8426 | 7 | 17 | 1.0000 | 1.59 |

### int8_dynamic_per_tensor first, FP32 on escalation (evaluation half, own thresholds)

Low costs 0.59 of high per row on these inputs; decisions differ on 18 of 268 rows (recoverable 8, harmful 10, both wrong 32).

| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.8507 | 0.8507 | 0 | 0 | 0.9328 | 0.59 |
| 5% | 0.8657 | 0.8656 | 4 | 0 | 0.9478 | 0.65 |
| 10% | 0.8619 | 0.8618 | 5 | 2 | 0.9590 | 0.69 |
| 20% | 0.8619 | 0.8617 | 7 | 4 | 0.9739 | 0.80 |
| 30% | 0.8582 | 0.8578 | 8 | 6 | 0.9851 | 0.90 |
| 50% | 0.8470 | 0.8464 | 8 | 9 | 0.9963 | 1.11 |
| 100% | 0.8433 | 0.8426 | 8 | 10 | 1.0000 | 1.59 |
