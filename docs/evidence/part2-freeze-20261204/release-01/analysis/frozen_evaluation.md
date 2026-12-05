# Frozen Part 2 evaluation: quality

Test-B, held out. 11758 rows (8515 benign, 3243 injection). Freeze 7e2d1ae387be (D-019).

The learned gate escalated 2839 rows (24.1%). The analysed decisions are the executed ones and reproduce the counts and metrics the run recorded; 0 escalated decisions differ from the same trial's full FP32 pass.

| Policy | Rows escalated | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Decisions differing from FP32 | Of those: FP32 right / policy right | Helpful / harmful escalations | Escalated rows deciding differently from the full FP32 pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32 (strict) |  | 0.7911 | 0.7417 | 0.6411 | 0.1517 | 0.8554 | 0 | 0 / 0 |  |  |
| Always-INT8, outlier path off |  | 0.7823 | 0.7275 | 0.6053 | 0.1503 | 0.8487 | 354 | 229 / 125 |  |  |
| Gated, learned gate | 2839 | 0.7911 | 0.7417 | 0.6411 | 0.1517 |  | 2 | 1 / 1 | 228 / 124 | 0 |
| Gated, confidence band (baseline) | 3032 | 0.7910 | 0.7415 | 0.6411 | 0.1520 |  | 2 | 2 / 0 | 227 / 125 | 0 |
| Gated, confidence routing at the same coverage (baseline) | 2839 | 0.7909 | 0.7414 | 0.6411 | 0.1521 |  | 3 | 3 / 0 | 226 / 125 |  |
| Oracle on agreement (not deployable) | 354 | 0.7911 | 0.7417 | 0.6411 | 0.1517 |  | 0 | 0 / 0 | 229 / 125 |  |
| Always-FP16 |  | 0.7907 | 0.7411 | 0.6401 | 0.1520 | 0.8554 | 5 | 5 / 0 |  |  |
| Always-FP32 with TF32 |  | 0.7911 | 0.7416 | 0.6408 | 0.1516 | 0.8553 | 2 | 1 / 1 |  |  |

ROC-AUC is given for single-model policies only; a gated policy has no single score. Confidence routing at the same coverage, the oracle and random routing were not executed: they are rebuilt from the saved scores.

Random routing at the same coverage, 100 seeds: macro-F1 0.7312 on average (0.7294 to 0.7330); decisions differing from FP32 267 on average (246 to 287).

## Confirmatory test

Primary endpoint: macro-F1. Rule: the lower end of the two-sided 95% interval of (gated minus always-FP32) is above -0.10 points.

Gated minus always-FP32: +0.0000 points, interval [-0.0244, +0.0244]; 2 decisions differ (gated right on 1, FP32 right on 1). **Result: non-inferiority at 0.10 points shown.**

## The same rule applied descriptively (not confirmatory)

| Policy | Difference from always-FP32, macro-F1 (points) | Lower end above -0.10 |
|---|---:|---|
| Always-INT8, outlier path off | -1.4189 [-1.8548, -0.9890] | no |
| Always-FP16 | -0.0550 [-0.1130, -0.0127] | no |
| Gated, confidence routing at the same coverage (baseline) | -0.0244 [-0.0570, +0.0000] | yes |
| Gated, confidence band (baseline) | -0.0163 [-0.0409, +0.0000] | yes |

## Paired differences, percentage points (pointwise, descriptive)

| Comparison | Decisions differing (first right / second right) | Macro-F1 (primary) | Accuracy (secondary) | Injection recall | FPR |
|---|---:|---:|---:|---:|---:|
| Always-INT8, outlier path off minus Always-FP32 (strict) | 354 (125 / 229) | -1.419 [-1.855, -0.989] | -0.885 [-1.215, -0.553] | -3.577 [-4.440, -2.744] | -0.141 [-0.458, +0.164] * |
| Gated, learned gate minus Always-FP32 (strict) | 2 (1 / 1) | +0.000 [-0.024, +0.024] * | +0.000 [-0.026, +0.026] * | +0.000 [+0.000, +0.000] * | +0.000 [-0.035, +0.035] * |
| Gated, confidence band (baseline) minus Always-FP32 (strict) | 2 (0 / 2) | -0.016 [-0.041, +0.000] * | -0.017 [-0.043, +0.000] * | +0.000 [+0.000, +0.000] * | +0.023 [+0.000, +0.059] * |
| Gated, confidence routing at the same coverage (baseline) minus Always-FP32 (strict) | 3 (0 / 3) | -0.024 [-0.057, +0.000] * | -0.026 [-0.060, +0.000] * | +0.000 [+0.000, +0.000] * | +0.035 [+0.000, +0.082] * |
| Oracle on agreement (not deployable) minus Always-FP32 (strict) | 0 (0 / 0) | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * | +0.000 [+0.000, +0.000] * |
| Always-FP16 minus Always-FP32 (strict) | 5 (0 / 5) | -0.055 [-0.113, -0.013] | -0.043 [-0.085, -0.009] | -0.093 [-0.216, +0.000] * | +0.023 [+0.000, +0.059] * |
| Always-FP32 with TF32 minus Always-FP32 (strict) | 2 (1 / 1) | -0.005 [-0.039, +0.024] * | +0.000 [-0.026, +0.026] * | -0.031 [-0.093, +0.000] * | -0.012 [-0.035, +0.000] * |
| Gated, learned gate minus Always-INT8, outlier path off | 352 (228 / 124) | +1.419 [+0.998, +1.851] | +0.885 [+0.553, +1.215] | +3.577 [+2.744, +4.440] | +0.141 [-0.164, +0.458] * |
| Gated, confidence routing at the same coverage (baseline) minus Gated, learned gate | 3 (0 / 3) | -0.024 [-0.057, +0.000] * | -0.026 [-0.060, +0.000] * | +0.000 [+0.000, +0.000] * | +0.035 [+0.000, +0.082] * |
| Gated, learned gate, escalating to FP32 with TF32 minus Always-FP32 with TF32 (in the cascade process) | 2 (1 / 1) | +0.000 [-0.024, +0.024] * | +0.000 [-0.026, +0.026] * | +0.000 [+0.000, +0.000] * | +0.000 [-0.035, +0.035] * |
| Gated, learned gate, escalating to FP32 with TF32 minus Always-FP32 (strict) | 4 (2 / 2) | -0.005 [-0.042, +0.033] * | +0.000 [-0.034, +0.034] * | -0.031 [-0.093, +0.000] * | -0.012 [-0.059, +0.024] * |
| Always-FP32 with TF32 (in the cascade process) minus Always-FP32 (strict) | 2 (1 / 1) | -0.005 [-0.039, +0.024] * | +0.000 [-0.026, +0.026] * | -0.031 [-0.093, +0.000] * | -0.012 [-0.035, +0.000] * |

An asterisk marks an interval that includes zero.
Gated against always-INT8: macro-F1 +1.419 points [+0.998, +1.851], which excludes zero.

## Secondary: escalating to FP32 with TF32 enabled

| Policy | Rows escalated | Accuracy | Macro-F1 | Decisions differing from strict FP32 | Decisions differing from FP32 with TF32 | Of those: escalated rows deciding differently from the full pass |
|---|---:|---:|---:|---:|---:|---:|
| Always-FP32 with TF32 (in the cascade process) |  | 0.7911 | 0.7416 | 2 | 0 |  |
| Gated, learned gate, escalating to FP32 with TF32 | 2839 | 0.7911 | 0.7416 | 4 | 2 | 0 |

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
