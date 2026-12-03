# INT8 versus FP32 on Test-A: operating point or detection quality?

Descriptive post hoc analysis of the published, already seen Part 1 Test-A predictions.
Nothing here selects a threshold or policy for any later evaluation.

| Policy | Predicted positive | Macro-F1 | Accuracy | Injection recall | FPR |
|---|---:|---:|---:|---:|---:|
| FP32 at the frozen threshold | 3389 | 0.732655 | 0.783467 | 0.629972 | 0.158074 |
| INT8 at the frozen threshold | 3529 | 0.733297 | 0.781255 | 0.647549 | 0.167821 |
| FP32 at INT8's number of predicted positives | 3529 | 0.737030 | 0.784317 | 0.653099 | 0.165708 |
| INT8 with its mean logit shift removed | 3359 | 0.727073 | 0.779554 | 0.618255 | 0.159014 |

INT8 minus FP32 logit margin: mean +0.1502, standard deviation 0.2423, positive on 75.7% of rows (benign +0.1741, injection +0.0874).

| Contrast (percentage points, 95% paired cluster bootstrap) | Estimate [interval] |
|---|---|
| Macro-F1, INT8 minus FP32, both at the frozen threshold | +0.064 [-0.257, +0.390] |
| Macro-F1, INT8 at the frozen threshold minus FP32 at the same number of positives | -0.373 [-0.662, -0.095] |
| Accuracy, INT8 at the frozen threshold minus FP32 at the same number of positives | -0.306 [-0.538, -0.077] |
| ROC-AUC, INT8 minus FP32 | -0.411 [-0.470, -0.350] |

At equal numbers of predicted positives from 1000 to 8000, INT8 has the higher macro-F1 at 0 of 21 grid points (mean difference -0.294 points).

Published frozen-threshold intervals reproduced exactly: {'macro_f1': True, 'accuracy': True, 'injection_recall': True, 'fpr': True}.
