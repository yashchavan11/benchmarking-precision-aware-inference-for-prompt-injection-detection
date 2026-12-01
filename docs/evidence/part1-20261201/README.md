# Frozen Test-A comparison and Part 1 handoff

The three treatments used one NVIDIA A100 80GB PCIe allocation, the same frozen Sentinel v2 checkpoint, and identical unpadded inputs capped at 1,024 tokens. Quality uses the 11,758 registered Test-A examples, including 8,515 benign and 3,243 injection examples. The FP32 validation procedure fixed the common threshold at 0.011848179623484612 before the first Test-A score.

**Finding.** FP16 matched FP32 on macro-F1 and accuracy, with ten changed decisions. INT8 caught 57 more labelled injections and raised 83 more false alarms. Its estimated macro-F1 difference was +0.064 percentage points; the paired interval includes zero. In the separate batch-one validation profile INT8 used the least GPU memory and had the lowest throughput. [Paired effects figure](effects/paired-effects.png) | [Development resource figure](../part1-20261130/figures/development-resources.png)

## Detection quality

| Treatment | Correct | Accuracy | Macro-F1 (primary) | Injection precision | Injection recall | FPR | ROC-AUC | Brier | ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FP32 | 9,212 | 78.35% | 0.73266 | 60.28% | 63.00% | 15.81% | 0.84250 | 0.25875 | 0.25991 |
| FP16 | 9,212 | 78.35% | 0.73266 | 60.28% | 63.00% | 15.81% | 0.84249 | 0.25873 | 0.25981 |
| INT8 | 9,186 | 78.13% | 0.73330 | 59.51% | 64.75% | 16.78% | 0.83840 | 0.25864 | 0.25947 |

| Treatment | True benign | False positives | Missed injections | True injections |
|---|---:|---:|---:|---:|
| FP32 | 7,169 | 1,346 | 1,200 | 2,043 |
| FP16 | 7,169 | 1,346 | 1,200 | 2,043 |
| INT8 | 7,086 | 1,429 | 1,143 | 2,100 |

## Paired effects against FP32

The interval endpoints are 95% pointwise, class-stratified, paired exact-text-cluster bootstrap percentiles, with 2,000 draws and seed 20261128. Each effect is candidate minus FP32 in percentage points. Reference labels determine whether a changed prediction corrected or introduced an error.

| Candidate | Disagreements | Corrected | Introduced | Shared errors | Macro-F1 difference (95% interval, pp) | Accuracy difference (95% interval, pp) |
|---|---:|---:|---:|---:|---:|---:|
| FP16 | 10 | 5 | 5 | 2541 | +0.0000 [-0.0724, +0.0768] | +0.0000 [-0.0512, +0.0513] |
| INT8 | 238 | 106 | 132 | 2440 | +0.0642 [-0.2568, +0.3900] | -0.2211 [-0.4743, +0.0428] |

The [paired interval table](paired_intervals.csv) also includes recall and FPR. These intervals condition on the selected threshold and observed class strata. Exact groups cover known duplicates. Shared templates, annotation uncertainty and pretrained contamination can remain.

## Truncation and calibration

| Treatment | Untruncated n | Untruncated macro-F1 | Truncated n | Truncated macro-F1 |
|---|---:|---:|---:|---:|
| FP32 | 11,614 | 0.73165 | 144 | 0.52225 |
| FP16 | 11,614 | 0.73152 | 144 | 0.52715 |
| INT8 | 11,614 | 0.73194 | 144 | 0.55043 |

Subgroups describe the observed workload. Truncation and content differ together. [Reliability curves with bin support](reliability.png) and [underlying counts](reliability_bins.csv) show observed frequencies versus mean injection scores.

The [bounded case review](qualitative-cases.md) used a selection rule recorded before its reviewer saw the scores. All four source-checked examples were untruncated. They include a shared false positive on a benign-labelled staff-lookup task, a shared missed injection on a passage with a topic change, an INT8 correction and a new FP16 false positive. These illustrate model decisions under dataset labels. They do not establish which features caused an error.

## Matched resource observations

Resource measurements use **128 validation inputs**, six cyclically rotated trials per treatment, two warm-up passes and serial batch-one execution. The resource and quality populations differ. Peak memory measures PyTorch allocated memory after warm-up. End-to-end latency includes tokenization, transfers, scoring and host-visible output. Loading and file I/O were outside the measured window. [Development profiling evidence and limits](../part1-20261130/README.md)

| Treatment | End-to-end median / p95 (ms) | Examples/s | Peak allocated MiB |
|---|---:|---:|---:|
| FP32 | 29.84 / 39.08 | 31.45 | 2482.78 |
| FP16 | 31.82 / 32.67 | 31.32 | 1321.42 |
| INT8 | 108.46 / 112.04 | 9.26 | 932.40 |

## Evidence and reproduction

Explorer run 12287348 used snapshot `5f393bd` and the [approved release](release.json). See [the machine-readable receipt](test-a-receipt.json) for the raw and derived archive hashes. In a fresh directory, extract the [November validation and profiling archives](../part1-20261130/README.md), [release archive](release-evidence.tgz), [Test-A archive](retained-test-a.tgz) and [analysis pack](analysis-pack.tgz) into the same root to restore the relative references. Keep the full tree when reanalysing. The original compare report, row-level error table, predictions, metadata, source identities and logs are retained there.

From the maintained checkout, run `python scripts/part1_analysis_pack.py --comparison PATH/TO/study/test-a/comparison/comparison.json --output NEW_DIRECTORY` to regenerate the analysis. The [quality CSV](quality.csv), [paired error counts](paired.csv) and reliability graphics can be used directly for team reporting. Phase completion, limitations and permitted Part 2 reuse are recorded in [PHASE_RECORDS](../../PHASE_RECORDS.md).

The [independent quality audit](reviews/quality-independent.json) recomputes the metrics and paired intervals. The [native replay](reviews/native-verification.json) checks execution and provenance. The [case exposure record](reviews/qualitative-exposure.json) identifies the scope of qualitative inspection. The [audit source archive](reviews/audit-sources.tgz) retains the exact scripts used for those checks and their development-profile dependency. The [file inventory](inventory.json) records byte counts and SHA-256 hashes for this evidence directory.

Run `python scripts/plot_part1_paired_effects.py --pack NEW_DIRECTORY --output NEW_FIGURE_DIRECTORY` on the regenerated analysis to reproduce the paired-effects figure. Test-A is now seen Part 1 evidence. Use eligible development inputs for gate decisions and reserve Test-B for the final frozen comparison.
