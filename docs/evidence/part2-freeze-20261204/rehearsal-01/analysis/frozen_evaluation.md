# Frozen Part 2 evaluation: quality

REHEARSAL on eligible_validation (development data, not a held-out result). 1000 rows (497 benign, 503 injection). Freeze 7e2d1ae387be (D-019).

The learned gate escalated 127 rows (12.7%). The analysed decisions are the executed ones and reproduce the counts and metrics the run recorded; 0 escalated decisions differ from the same trial's full FP32 pass.

| Policy | Rows escalated | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Decisions differing from FP32 | Of those: FP32 right / policy right | Helpful / harmful escalations | Escalated rows deciding differently from the full FP32 pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32 (strict) |  | 0.8700 | 0.8696 | 0.8131 | 0.0724 | 0.9308 | 0 | 0 / 0 |  |  |
| Always-INT8, outlier path off |  | 0.8620 | 0.8616 | 0.8052 | 0.0805 | 0.9304 | 12 | 10 / 2 |  |  |
| Gated, learned gate | 127 | 0.8700 | 0.8696 | 0.8131 | 0.0724 |  | 0 | 0 / 0 | 10 / 2 | 0 |
| Gated, confidence band (baseline) | 132 | 0.8700 | 0.8696 | 0.8131 | 0.0724 |  | 0 | 0 / 0 | 10 / 2 | 0 |
| Gated, confidence routing at the same coverage (baseline) | 127 | 0.8700 | 0.8696 | 0.8131 | 0.0724 |  | 0 | 0 / 0 | 10 / 2 |  |
| Oracle on agreement (not deployable) | 12 | 0.8700 | 0.8696 | 0.8131 | 0.0724 |  | 0 | 0 / 0 | 10 / 2 |  |
| Always-FP16 |  | 0.8690 | 0.8687 | 0.8131 | 0.0744 | 0.9307 | 1 | 1 / 0 |  |  |
| Always-FP32 with TF32 |  | 0.8690 | 0.8686 | 0.8111 | 0.0724 | 0.9308 | 1 | 1 / 0 |  |  |

ROC-AUC is given for single-model policies only; a gated policy has no single score. Confidence routing at the same coverage, the oracle and random routing were not executed: they are rebuilt from the saved scores.

Random routing at the same coverage, 100 seeds: macro-F1 0.8626 on average (0.8606 to 0.8656); decisions differing from FP32 11 on average (8 to 12).

## Confirmatory test

Primary endpoint: macro-F1. Rule: the lower end of the two-sided 95% interval of (gated minus always-FP32) is above -0.10 points.

Gated minus always-FP32: +0.0000 points, interval [+0.0000, +0.0000]; 0 decisions differ (gated right on 0, FP32 right on 0). **Result: non-inferiority at 0.10 points shown.**

No decision differs, so the bootstrap interval is [0, 0] and the frozen rule gives this verdict at any sample size. Supplement, not part of the frozen rule: with 1000 exact-text groups and none differing, the share of groups whose decision differs is below 0.3682% at one-sided 97.5% confidence. If that many decisions (4) all differed in the most harmful way, macro-F1 would fall by 0.4069 points, which is OUTSIDE the 0.10-point margin.

## The same rule applied descriptively (not confirmatory)

| Policy | Difference from always-FP32, macro-F1 (points) | Lower end above -0.10 |
|---|---:|---|
| Always-INT8, outlier path off | -0.8022 [-1.5004, -0.1985] | no |
| Always-FP16 | -0.0989 [-0.2975, +0.0000] | no |
| Gated, confidence routing at the same coverage (baseline) | +0.0000 [+0.0000, +0.0000] | yes |
| Gated, confidence band (baseline) | +0.0000 [+0.0000, +0.0000] | yes |

## Paired differences, percentage points (pointwise, descriptive)

| Comparison | Decisions differing (first right / second right) | Macro-F1 (primary) | Accuracy (secondary) | Injection recall | FPR |
|---|---:|---:|---:|---:|---:|
| Always-INT8, outlier path off minus Always-FP32 (strict) | 12 (2 / 10) | -0.802 [-1.500, -0.198] | -0.800 [-1.500, -0.200] | -0.795 [-1.590, -0.199] | +0.805 [-0.201, +2.012] * |
| Gated, learned gate minus Always-FP32 (strict) | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Gated, confidence band (baseline) minus Always-FP32 (strict) | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Gated, confidence routing at the same coverage (baseline) minus Always-FP32 (strict) | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Oracle on agreement (not deployable) minus Always-FP32 (strict) | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Always-FP16 minus Always-FP32 (strict) | 1 (0 / 1) | -0.099 [-0.298, +0.000] * | -0.100 [-0.300, +0.000] * | +0.000 [+0.000, +0.000] * | +0.201 [+0.000, +0.604] * |
| Always-FP32 with TF32 minus Always-FP32 (strict) | 1 (0 / 1) | -0.102 [-0.307, +0.000] * | -0.100 [-0.300, +0.000] * | -0.199 [-0.596, +0.000] * | +0.000 [+0.000, +0.000] * |
| Gated, learned gate minus Always-INT8, outlier path off | 12 (10 / 2) | +0.802 [+0.198, +1.500] | +0.800 [+0.200, +1.500] | +0.795 [+0.199, +1.590] | -0.805 [-2.012, +0.201] * |
| Gated, confidence routing at the same coverage (baseline) minus Gated, learned gate | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Gated, learned gate, escalating to FP32 with TF32 minus Always-FP32 with TF32 (in the cascade process) | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Gated, learned gate, escalating to FP32 with TF32 minus Always-FP32 (strict) | 1 (0 / 1) | -0.102 [-0.307, +0.000] * | -0.100 [-0.300, +0.000] * | -0.199 [-0.596, +0.000] * | +0.000 [+0.000, +0.000] * |
| Always-FP32 with TF32 (in the cascade process) minus Always-FP32 (strict) | 1 (0 / 1) | -0.102 [-0.307, +0.000] * | -0.100 [-0.300, +0.000] * | -0.199 [-0.596, +0.000] * | +0.000 [+0.000, +0.000] * |

An asterisk marks an interval that includes zero.
Gated against always-INT8: macro-F1 +0.802 points [+0.198, +1.500], which excludes zero.

## Secondary: escalating to FP32 with TF32 enabled

| Policy | Rows escalated | Accuracy | Macro-F1 | Decisions differing from strict FP32 | Decisions differing from FP32 with TF32 | Of those: escalated rows deciding differently from the full pass |
|---|---:|---:|---:|---:|---:|---:|
| Always-FP32 with TF32 (in the cascade process) |  | 0.8690 | 0.8686 | 1 | 0 |  |
| Gated, learned gate, escalating to FP32 with TF32 | 127 | 0.8690 | 0.8686 | 1 | 0 | 0 |

With TF32 enabled a row's score depends on the batch it is scored in. An escalated row can therefore decide differently in its escalation pass and in the full pass of the same process. Such rows are counted in the last column; they are rows the gate did escalate, not rows it missed.

## How to read this

- One confirmatory test: the gated policy against always-FP32 on the primary endpoint, at one-sided 2.5%.
- Shown means non-inferior within the margin, not equivalent or identical; not shown does not mean inferior.
- Every other interval is pointwise, unadjusted and descriptive.
- The TF32 cascade rows are secondary: their reference is FP32 with TF32 enabled, not the frozen high model.
- Exact-text groups do not account for undetected template or near-duplicate dependence.
- Percentile intervals are pointwise, not simultaneous or multiplicity-adjusted.
- Intervals condition on the frozen thresholds, the frozen gate and the observed class strata.
- An interval built on a handful of differing decisions is degenerate; read the counts beside it.
