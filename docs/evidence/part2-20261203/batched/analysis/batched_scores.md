# Batched development scores (Part 2, D-016)

Eligible validation and eligible training only. No held-out data.

## Gates: batched scores against other scorings of the same rows

| Comparison | Rows | Largest margin difference (logits) | 99th percentile | Decisions differing at the frozen threshold |
|---|---:|---:|---:|---:|
| fp32/eligible_validation/tnone-pad0-s0 vs batch one | 1000 | 0.000033 | 0.000020 | 0 |
| fp32/eligible_validation/tnone-pad1024-s0 vs batch one | 1000 | 0.000044 | 0.000029 | 0 |
| fp32/eligible_validation/tnone-pad1024-s1 vs batch one | 1000 | 0.000044 | 0.000029 | 0 |
| fp32/eligible_validation/tnone-pad0-s0 vs tnone-pad1024-s0 | 1000 | 0.000038 | 0.000028 | 0 |
| fp32/eligible_validation/tnone-pad1024-s1 vs tnone-pad1024-s0 | 1000 | 0.000000 | 0.000000 | 0 |
| fp32/eligible_training/tnone-pad0-s0 vs batch one | 18909 | 0.000084 | 0.000028 | 0 |
| fp32/eligible_training/tnone-pad1024-s0 vs batch one | 18909 | 0.000084 | 0.000030 | 0 |
| fp32/eligible_training/tnone-pad1024-s1 vs batch one | 18909 | 0.000084 | 0.000030 | 0 |
| fp32/eligible_training/tnone-pad0-s0 vs tnone-pad1024-s0 | 18909 | 0.000081 | 0.000024 | 0 |
| fp32/eligible_training/tnone-pad1024-s1 vs tnone-pad1024-s0 | 18909 | 0.000029 | 0.000000 | 0 |
| fp16/eligible_validation/tnone-pad0-s0 vs batch one | 1000 | 0.041016 | 0.025391 | 0 |
| fp16/eligible_validation/tnone-pad1024-s0 vs batch one | 1000 | 0.041504 | 0.030273 | 2 |
| fp16/eligible_validation/tnone-pad1024-s1 vs batch one | 1000 | 0.041504 | 0.030273 | 2 |
| fp16/eligible_validation/tnone-pad0-s0 vs tnone-pad1024-s0 | 1000 | 0.047852 | 0.027344 | 2 |
| fp16/eligible_validation/tnone-pad1024-s1 vs tnone-pad1024-s0 | 1000 | 0.000000 | 0.000000 | 0 |
| fp16/eligible_training/tnone-pad0-s0 vs batch one | 18909 | 0.066406 | 0.027344 | 3 |
| fp16/eligible_training/tnone-pad1024-s0 vs batch one | 18909 | 0.054688 | 0.027344 | 3 |
| fp16/eligible_training/tnone-pad1024-s1 vs batch one | 18909 | 0.054688 | 0.027344 | 3 |
| fp16/eligible_training/tnone-pad0-s0 vs tnone-pad1024-s0 | 18909 | 0.060059 | 0.023438 | 2 |
| fp16/eligible_training/tnone-pad1024-s1 vs tnone-pad1024-s0 | 18909 | 0.043945 | 0.011719 | 0 |

## Passes

| Pass | Batches | Median rows per batch | Padding share | Rows per second |
|---|---:|---:|---:|---:|
| fp32/eligible_validation/tnone-pad0-s0 | 294 | 2.0 | 0.0% | 77 |
| fp32/eligible_validation/tnone-pad1024-s0 | 10 | 56.0 | 19.3% | 99 |
| fp32/eligible_validation/tnone-pad1024-s1 | 10 | 56.0 | 19.3% | 96 |
| fp32/eligible_training/tnone-pad0-s0 | 859 | 4.0 | 0.0% | 109 |
| fp32/eligible_training/tnone-pad1024-s0 | 149 | 63.0 | 1.5% | 117 |
| fp32/eligible_training/tnone-pad1024-s1 | 149 | 63.0 | 1.5% | 116 |
| fp16/eligible_validation/tnone-pad0-s0 | 294 | 2.0 | 0.0% | 105 |
| fp16/eligible_validation/tnone-pad1024-s0 | 10 | 56.0 | 19.3% | 389 |
| fp16/eligible_validation/tnone-pad1024-s1 | 10 | 56.0 | 19.3% | 382 |
| fp16/eligible_training/tnone-pad0-s0 | 859 | 4.0 | 0.0% | 392 |
| fp16/eligible_training/tnone-pad1024-s0 | 149 | 63.0 | 1.5% | 465 |
| fp16/eligible_training/tnone-pad1024-s1 | 149 | 63.0 | 1.5% | 459 |
| int8/eligible_validation/t0-pad1024-s0 | 10 | 56.0 | 19.3% | 332 |
| int8/eligible_validation/t0-pad1024-s1 | 10 | 56.0 | 19.3% | 329 |
| int8/eligible_validation/t10-pad1024-s0 | 10 | 56.0 | 19.3% | 230 |
| int8/eligible_validation/t12-pad1024-s0 | 10 | 56.0 | 19.3% | 234 |
| int8/eligible_validation/t16-pad1024-s0 | 10 | 56.0 | 19.3% | 238 |
| int8/eligible_validation/t24-pad1024-s0 | 10 | 56.0 | 19.3% | 247 |
| int8/eligible_validation/t48-pad1024-s0 | 10 | 56.0 | 19.3% | 272 |
| int8/eligible_validation/t6.0-pad0-s0 | 294 | 2.0 | 0.0% | 31 |
| int8/eligible_validation/t6.0-pad1024-s0 | 10 | 56.0 | 19.3% | 221 |
| int8/eligible_validation/t6.0-pad1024-s1 | 10 | 56.0 | 19.3% | 218 |
| int8/eligible_validation/t6.0-pad1024-s2 | 10 | 56.0 | 19.3% | 218 |
| int8/eligible_validation/t6.0-pad1024-s3 | 10 | 56.0 | 19.3% | 218 |
| int8/eligible_validation/t6.0-pad1024-s4 | 10 | 56.0 | 19.3% | 218 |
| int8/eligible_validation/t8-pad1024-s0 | 10 | 56.0 | 19.3% | 226 |
| int8/eligible_training/t0-pad1024-s0 | 149 | 63.0 | 1.5% | 399 |
| int8/eligible_training/t0-pad1024-s1 | 149 | 63.0 | 1.5% | 397 |
| int8/eligible_training/t10-pad1024-s0 | 149 | 63.0 | 1.5% | 277 |
| int8/eligible_training/t12-pad1024-s0 | 149 | 63.0 | 1.5% | 283 |
| int8/eligible_training/t16-pad1024-s0 | 149 | 63.0 | 1.5% | 289 |
| int8/eligible_training/t24-pad1024-s0 | 149 | 63.0 | 1.5% | 299 |
| int8/eligible_training/t48-pad1024-s0 | 149 | 63.0 | 1.5% | 329 |
| int8/eligible_training/t6.0-pad0-s0 | 859 | 4.0 | 0.0% | 154 |
| int8/eligible_training/t6.0-pad1024-s0 | 149 | 63.0 | 1.5% | 265 |
| int8/eligible_training/t6.0-pad1024-s1 | 149 | 63.0 | 1.5% | 263 |
| int8/eligible_training/t6.0-pad1024-s2 | 149 | 63.0 | 1.5% | 263 |
| int8/eligible_training/t6.0-pad1024-s3 | 149 | 63.0 | 1.5% | 263 |
| int8/eligible_training/t6.0-pad1024-s4 | 149 | 63.0 | 1.5% | 262 |
| int8/eligible_training/t8-pad1024-s0 | 149 | 63.0 | 1.5% | 272 |

## INT8 outlier thresholds on eligible_validation

FP32 batched: accuracy 0.8700, macro-F1 0.8696, ROC-AUC 0.9308.
FP16 batched: accuracy 0.8690, macro-F1 0.8687, ROC-AUC 0.9307; 1 decisions differ from FP32; time 0.25 of FP32.

At the matched operating point (label-free, from validation):

| Pass | Outlier threshold | Layers with outliers | Time vs FP32 | Time vs FP16 | Accuracy | Macro-F1 | ROC-AUC | Differ from FP32 | FP32 right / INT8 right | FP32 minus INT8 accuracy (points) | McNemar p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t0-pad1024-s0 | 0 | 0 of 196 | 0.30 | 1.17 | 0.8620 | 0.8616 | 0.9304 | 12 | 10 / 2 | +0.80 | 0.0386 |
| t0-pad1024-s1 | 0 | 0 of 196 | 0.30 | 1.18 | 0.8620 | 0.8616 | 0.9304 | 12 | 10 / 2 | +0.80 | 0.0386 |
| t10-pad1024-s0 | 10 | 175 of 196 | 0.43 | 1.69 | 0.8580 | 0.8576 | 0.9279 | 14 | 13 / 1 | +1.20 | 0.00183 |
| t12-pad1024-s0 | 12 | 169 of 196 | 0.42 | 1.67 | 0.8600 | 0.8596 | 0.9285 | 10 | 10 / 0 | +1.00 | 0.00195 |
| t16-pad1024-s0 | 16 | 161 of 196 | 0.42 | 1.64 | 0.8640 | 0.8636 | 0.9292 | 6 | 6 / 0 | +0.60 | 0.0312 |
| t24-pad1024-s0 | 24 | 144 of 196 | 0.40 | 1.58 | 0.8600 | 0.8596 | 0.9300 | 12 | 11 / 1 | +1.00 | 0.00635 |
| t48-pad1024-s0 | 48 | 65 of 196 | 0.36 | 1.43 | 0.8620 | 0.8616 | 0.9276 | 14 | 11 / 3 | +0.80 | 0.0574 |
| t6.0-pad0-s0 | 6 | 177 of 196 | 3.24 | 12.73 | 0.8600 | 0.8596 | 0.9272 | 10 | 10 / 0 | +1.00 | 0.00195 |
| t6.0-pad1024-s0 | 6 | 181 of 196 | 0.45 | 1.76 | 0.8620 | 0.8616 | 0.9266 | 8 | 8 / 0 | +0.80 | 0.00781 |
| t6.0-pad1024-s1 | 6 | 181 of 196 | 0.45 | 1.78 | 0.8620 | 0.8616 | 0.9266 | 8 | 8 / 0 | +0.80 | 0.00781 |
| t6.0-pad1024-s2 | 6 | 181 of 196 | 0.45 | 1.79 | 0.8620 | 0.8616 | 0.9266 | 8 | 8 / 0 | +0.80 | 0.00781 |
| t6.0-pad1024-s3 | 6 | 181 of 196 | 0.45 | 1.79 | 0.8640 | 0.8636 | 0.9267 | 6 | 6 / 0 | +0.60 | 0.0312 |
| t6.0-pad1024-s4 | 6 | 181 of 196 | 0.45 | 1.79 | 0.8620 | 0.8616 | 0.9266 | 8 | 8 / 0 | +0.80 | 0.00781 |
| t8-pad1024-s0 | 8 | 177 of 196 | 0.44 | 1.72 | 0.8620 | 0.8616 | 0.9280 | 12 | 10 / 2 | +0.80 | 0.0386 |

At the frozen Part 1 threshold:

| Pass | Outlier threshold | Layers with outliers | Time vs FP32 | Time vs FP16 | Accuracy | Macro-F1 | ROC-AUC | Differ from FP32 | FP32 right / INT8 right | FP32 minus INT8 accuracy (points) | McNemar p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t0-pad1024-s0 | 0 | 0 of 196 | 0.30 | 1.17 | 0.8610 | 0.8608 | 0.9304 | 25 | 17 / 8 | +0.90 | 0.108 |
| t0-pad1024-s1 | 0 | 0 of 196 | 0.30 | 1.18 | 0.8610 | 0.8608 | 0.9304 | 25 | 17 / 8 | +0.90 | 0.108 |
| t10-pad1024-s0 | 10 | 175 of 196 | 0.43 | 1.69 | 0.8620 | 0.8617 | 0.9279 | 14 | 11 / 3 | +0.80 | 0.0574 |
| t12-pad1024-s0 | 12 | 169 of 196 | 0.42 | 1.67 | 0.8590 | 0.8587 | 0.9285 | 13 | 12 / 1 | +1.10 | 0.00342 |
| t16-pad1024-s0 | 16 | 161 of 196 | 0.42 | 1.64 | 0.8600 | 0.8597 | 0.9292 | 10 | 10 / 0 | +1.00 | 0.00195 |
| t24-pad1024-s0 | 24 | 144 of 196 | 0.40 | 1.58 | 0.8610 | 0.8607 | 0.9300 | 13 | 11 / 2 | +0.90 | 0.0225 |
| t48-pad1024-s0 | 48 | 65 of 196 | 0.36 | 1.43 | 0.8630 | 0.8627 | 0.9276 | 15 | 11 / 4 | +0.70 | 0.118 |
| t6.0-pad0-s0 | 6 | 177 of 196 | 3.24 | 12.73 | 0.8600 | 0.8597 | 0.9272 | 10 | 10 / 0 | +1.00 | 0.00195 |
| t6.0-pad1024-s0 | 6 | 181 of 196 | 0.45 | 1.76 | 0.8600 | 0.8597 | 0.9266 | 12 | 11 / 1 | +1.00 | 0.00635 |
| t6.0-pad1024-s1 | 6 | 181 of 196 | 0.45 | 1.78 | 0.8600 | 0.8597 | 0.9266 | 12 | 11 / 1 | +1.00 | 0.00635 |
| t6.0-pad1024-s2 | 6 | 181 of 196 | 0.45 | 1.79 | 0.8600 | 0.8597 | 0.9266 | 12 | 11 / 1 | +1.00 | 0.00635 |
| t6.0-pad1024-s3 | 6 | 181 of 196 | 0.45 | 1.79 | 0.8610 | 0.8607 | 0.9267 | 11 | 10 / 1 | +0.90 | 0.0117 |
| t6.0-pad1024-s4 | 6 | 181 of 196 | 0.45 | 1.79 | 0.8600 | 0.8597 | 0.9266 | 12 | 11 / 1 | +1.00 | 0.00635 |
| t8-pad1024-s0 | 8 | 177 of 196 | 0.44 | 1.72 | 0.8640 | 0.8637 | 0.9280 | 10 | 8 / 2 | +0.60 | 0.109 |

Confidence-band cascade, t0-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.021348):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 1.0% | 0.8640 | 0.8637 | 8 | 3 / 1 | 0.31 |
| 0.25 | 1.8% | 0.8650 | 0.8646 | 7 | 4 / 1 | 0.31 |
| 0.50 | 3.4% | 0.8680 | 0.8676 | 4 | 7 / 1 | 0.32 |
| 0.75 | 5.5% | 0.8680 | 0.8676 | 2 | 8 / 2 | 0.34 |
| 1.00 | 7.8% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.37 |
| 1.50 | 13.2% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.41 |
| 2.00 | 18.0% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.44 |
| 3.00 | 28.7% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.53 |

Confidence-band cascade, t10-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.013147):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 1.1% | 0.8640 | 0.8637 | 8 | 6 / 0 | 0.44 |
| 0.25 | 2.3% | 0.8690 | 0.8687 | 3 | 11 / 0 | 0.46 |
| 0.50 | 3.9% | 0.8680 | 0.8677 | 2 | 11 / 1 | 0.47 |
| 0.75 | 6.0% | 0.8700 | 0.8696 | 0 | 13 / 1 | 0.48 |
| 1.00 | 8.7% | 0.8700 | 0.8696 | 0 | 13 / 1 | 0.51 |
| 1.50 | 13.7% | 0.8700 | 0.8696 | 0 | 13 / 1 | 0.54 |
| 2.00 | 18.9% | 0.8700 | 0.8696 | 0 | 13 / 1 | 0.58 |
| 3.00 | 29.7% | 0.8700 | 0.8696 | 0 | 13 / 1 | 0.66 |

Confidence-band cascade, t12-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.015087):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.9% | 0.8660 | 0.8656 | 4 | 6 / 0 | 0.43 |
| 0.25 | 1.7% | 0.8680 | 0.8676 | 2 | 8 / 0 | 0.43 |
| 0.50 | 3.5% | 0.8700 | 0.8696 | 0 | 10 / 0 | 0.46 |
| 0.75 | 6.3% | 0.8700 | 0.8696 | 0 | 10 / 0 | 0.48 |
| 1.00 | 8.4% | 0.8700 | 0.8696 | 0 | 10 / 0 | 0.50 |
| 1.50 | 12.9% | 0.8700 | 0.8696 | 0 | 10 / 0 | 0.54 |
| 2.00 | 17.3% | 0.8700 | 0.8696 | 0 | 10 / 0 | 0.56 |
| 3.00 | 28.3% | 0.8700 | 0.8696 | 0 | 10 / 0 | 0.65 |

Confidence-band cascade, t16-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.013915):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.6% | 0.8660 | 0.8656 | 4 | 2 / 0 | 0.42 |
| 0.25 | 1.6% | 0.8680 | 0.8676 | 2 | 4 / 0 | 0.43 |
| 0.50 | 3.5% | 0.8700 | 0.8696 | 0 | 6 / 0 | 0.45 |
| 0.75 | 5.9% | 0.8700 | 0.8696 | 0 | 6 / 0 | 0.47 |
| 1.00 | 8.4% | 0.8700 | 0.8696 | 0 | 6 / 0 | 0.49 |
| 1.50 | 12.9% | 0.8700 | 0.8696 | 0 | 6 / 0 | 0.53 |
| 2.00 | 18.2% | 0.8700 | 0.8696 | 0 | 6 / 0 | 0.56 |
| 3.00 | 29.1% | 0.8700 | 0.8696 | 0 | 6 / 0 | 0.65 |

Confidence-band cascade, t24-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.015968):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8630 | 0.8626 | 9 | 3 / 0 | 0.41 |
| 0.25 | 1.4% | 0.8660 | 0.8656 | 6 | 6 / 0 | 0.41 |
| 0.50 | 3.0% | 0.8700 | 0.8696 | 2 | 10 / 0 | 0.43 |
| 0.75 | 5.3% | 0.8710 | 0.8707 | 1 | 11 / 0 | 0.45 |
| 1.00 | 8.7% | 0.8700 | 0.8696 | 0 | 11 / 1 | 0.47 |
| 1.50 | 12.4% | 0.8700 | 0.8696 | 0 | 11 / 1 | 0.51 |
| 2.00 | 17.3% | 0.8700 | 0.8696 | 0 | 11 / 1 | 0.55 |
| 3.00 | 29.1% | 0.8700 | 0.8696 | 0 | 11 / 1 | 0.64 |

Confidence-band cascade, t48-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.015948):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.9% | 0.8670 | 0.8666 | 9 | 5 / 0 | 0.37 |
| 0.25 | 1.3% | 0.8670 | 0.8666 | 9 | 5 / 0 | 0.37 |
| 0.50 | 3.8% | 0.8690 | 0.8686 | 5 | 8 / 1 | 0.39 |
| 0.75 | 5.9% | 0.8700 | 0.8696 | 2 | 10 / 2 | 0.42 |
| 1.00 | 8.3% | 0.8700 | 0.8696 | 0 | 11 / 3 | 0.44 |
| 1.50 | 13.3% | 0.8700 | 0.8696 | 0 | 11 / 3 | 0.48 |
| 2.00 | 18.2% | 0.8700 | 0.8696 | 0 | 11 / 3 | 0.51 |
| 3.00 | 30.0% | 0.8700 | 0.8696 | 0 | 11 / 3 | 0.61 |

Confidence-band cascade, t6.0-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.016810):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.9% | 0.8640 | 0.8636 | 6 | 2 / 0 | 0.45 |
| 0.25 | 1.8% | 0.8680 | 0.8676 | 2 | 6 / 0 | 0.46 |
| 0.50 | 3.3% | 0.8700 | 0.8696 | 0 | 8 / 0 | 0.47 |
| 0.75 | 5.4% | 0.8700 | 0.8696 | 0 | 8 / 0 | 0.50 |
| 1.00 | 7.8% | 0.8700 | 0.8696 | 0 | 8 / 0 | 0.51 |
| 1.50 | 12.4% | 0.8700 | 0.8696 | 0 | 8 / 0 | 0.56 |
| 2.00 | 16.7% | 0.8700 | 0.8696 | 0 | 8 / 0 | 0.58 |
| 3.00 | 28.7% | 0.8700 | 0.8696 | 0 | 8 / 0 | 0.68 |

Confidence-band cascade, t8-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.014814):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.6% | 0.8630 | 0.8626 | 9 | 2 / 1 | 0.44 |
| 0.25 | 1.9% | 0.8670 | 0.8666 | 3 | 7 / 2 | 0.45 |
| 0.50 | 3.7% | 0.8690 | 0.8686 | 1 | 9 / 2 | 0.47 |
| 0.75 | 5.5% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.49 |
| 1.00 | 8.2% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.51 |
| 1.50 | 12.7% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.56 |
| 2.00 | 17.7% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.58 |
| 3.00 | 29.1% | 0.8700 | 0.8696 | 0 | 10 / 2 | 0.67 |

## INT8 outlier thresholds on eligible_training

FP32 batched: accuracy 0.8629, macro-F1 0.8623, ROC-AUC 0.9333.
FP16 batched: accuracy 0.8628, macro-F1 0.8623, ROC-AUC 0.9332; 3 decisions differ from FP32; time 0.25 of FP32.

At the matched operating point (label-free, from validation):

| Pass | Outlier threshold | Layers with outliers | Time vs FP32 | Time vs FP16 | Accuracy | Macro-F1 | ROC-AUC | Differ from FP32 | FP32 right / INT8 right | FP32 minus INT8 accuracy (points) | McNemar p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t0-pad1024-s0 | 0 | 0 of 196 | 0.29 | 1.17 | 0.8591 | 0.8585 | 0.9310 | 232 | 152 / 80 | +0.38 | 2.64e-06 |
| t0-pad1024-s1 | 0 | 0 of 196 | 0.29 | 1.17 | 0.8590 | 0.8584 | 0.9310 | 233 | 153 / 80 | +0.39 | 1.99e-06 |
| t10-pad1024-s0 | 10 | 175 of 196 | 0.42 | 1.68 | 0.8617 | 0.8612 | 0.9306 | 183 | 103 / 80 | +0.12 | 0.104 |
| t12-pad1024-s0 | 12 | 169 of 196 | 0.41 | 1.64 | 0.8597 | 0.8591 | 0.9310 | 180 | 120 / 60 | +0.32 | 9.14e-06 |
| t16-pad1024-s0 | 16 | 163 of 196 | 0.40 | 1.61 | 0.8612 | 0.8608 | 0.9313 | 189 | 110 / 79 | +0.16 | 0.0288 |
| t24-pad1024-s0 | 24 | 146 of 196 | 0.39 | 1.56 | 0.8609 | 0.8604 | 0.9309 | 221 | 129 / 92 | +0.20 | 0.0153 |
| t48-pad1024-s0 | 48 | 65 of 196 | 0.36 | 1.41 | 0.8624 | 0.8619 | 0.9303 | 229 | 119 / 110 | +0.05 | 0.597 |
| t6.0-pad0-s0 | 6 | 179 of 196 | 0.76 | 3.02 | 0.8606 | 0.8601 | 0.9300 | 126 | 84 / 42 | +0.22 | 0.00023 |
| t6.0-pad1024-s0 | 6 | 180 of 196 | 0.44 | 1.75 | 0.8603 | 0.8597 | 0.9303 | 151 | 100 / 51 | +0.26 | 8.21e-05 |
| t6.0-pad1024-s1 | 6 | 180 of 196 | 0.45 | 1.77 | 0.8610 | 0.8603 | 0.9303 | 156 | 96 / 60 | +0.19 | 0.00491 |
| t6.0-pad1024-s2 | 6 | 180 of 196 | 0.45 | 1.77 | 0.8603 | 0.8597 | 0.9301 | 160 | 104 / 56 | +0.25 | 0.000183 |
| t6.0-pad1024-s3 | 6 | 180 of 196 | 0.44 | 1.76 | 0.8604 | 0.8598 | 0.9302 | 140 | 93 / 47 | +0.24 | 0.000126 |
| t6.0-pad1024-s4 | 6 | 180 of 196 | 0.45 | 1.77 | 0.8603 | 0.8597 | 0.9300 | 137 | 93 / 44 | +0.26 | 3.44e-05 |
| t8-pad1024-s0 | 8 | 177 of 196 | 0.43 | 1.71 | 0.8609 | 0.8603 | 0.9302 | 145 | 91 / 54 | +0.20 | 0.00267 |

At the frozen Part 1 threshold:

| Pass | Outlier threshold | Layers with outliers | Time vs FP32 | Time vs FP16 | Accuracy | Macro-F1 | ROC-AUC | Differ from FP32 | FP32 right / INT8 right | FP32 minus INT8 accuracy (points) | McNemar p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t0-pad1024-s0 | 0 | 0 of 196 | 0.29 | 1.17 | 0.8618 | 0.8616 | 0.9310 | 476 | 248 / 228 | +0.11 | 0.384 |
| t0-pad1024-s1 | 0 | 0 of 196 | 0.29 | 1.17 | 0.8619 | 0.8617 | 0.9310 | 475 | 247 / 228 | +0.10 | 0.409 |
| t10-pad1024-s0 | 10 | 175 of 196 | 0.42 | 1.68 | 0.8619 | 0.8615 | 0.9306 | 226 | 122 / 104 | +0.10 | 0.258 |
| t12-pad1024-s0 | 12 | 169 of 196 | 0.41 | 1.64 | 0.8601 | 0.8597 | 0.9310 | 240 | 146 / 94 | +0.28 | 0.000955 |
| t16-pad1024-s0 | 16 | 163 of 196 | 0.40 | 1.61 | 0.8611 | 0.8608 | 0.9313 | 261 | 147 / 114 | +0.17 | 0.0474 |
| t24-pad1024-s0 | 24 | 146 of 196 | 0.39 | 1.56 | 0.8627 | 0.8623 | 0.9309 | 276 | 140 / 136 | +0.02 | 0.857 |
| t48-pad1024-s0 | 48 | 65 of 196 | 0.36 | 1.41 | 0.8620 | 0.8617 | 0.9303 | 350 | 183 / 167 | +0.08 | 0.423 |
| t6.0-pad0-s0 | 6 | 179 of 196 | 0.76 | 3.02 | 0.8606 | 0.8602 | 0.9300 | 201 | 122 / 79 | +0.23 | 0.00296 |
| t6.0-pad1024-s0 | 6 | 180 of 196 | 0.44 | 1.75 | 0.8609 | 0.8604 | 0.9303 | 186 | 112 / 74 | +0.20 | 0.00651 |
| t6.0-pad1024-s1 | 6 | 180 of 196 | 0.45 | 1.77 | 0.8605 | 0.8601 | 0.9303 | 194 | 119 / 75 | +0.23 | 0.00194 |
| t6.0-pad1024-s2 | 6 | 180 of 196 | 0.45 | 1.77 | 0.8606 | 0.8602 | 0.9301 | 216 | 129 / 87 | +0.22 | 0.00516 |
| t6.0-pad1024-s3 | 6 | 180 of 196 | 0.44 | 1.76 | 0.8612 | 0.8608 | 0.9302 | 192 | 112 / 80 | +0.17 | 0.025 |
| t6.0-pad1024-s4 | 6 | 180 of 196 | 0.45 | 1.77 | 0.8607 | 0.8603 | 0.9300 | 197 | 119 / 78 | +0.22 | 0.00426 |
| t8-pad1024-s0 | 8 | 177 of 196 | 0.43 | 1.71 | 0.8605 | 0.8601 | 0.9302 | 216 | 130 / 86 | +0.23 | 0.00334 |

Confidence-band cascade, t0-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.021348):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.9% | 0.8599 | 0.8593 | 165 | 41 / 26 | 0.30 |
| 0.25 | 2.0% | 0.8611 | 0.8606 | 91 | 90 / 51 | 0.31 |
| 0.50 | 3.9% | 0.8623 | 0.8618 | 36 | 129 / 67 | 0.32 |
| 0.75 | 6.0% | 0.8627 | 0.8621 | 14 | 143 / 75 | 0.34 |
| 1.00 | 8.3% | 0.8628 | 0.8623 | 9 | 147 / 76 | 0.36 |
| 1.50 | 13.0% | 0.8628 | 0.8623 | 1 | 151 / 80 | 0.39 |
| 2.00 | 17.9% | 0.8629 | 0.8623 | 0 | 152 / 80 | 0.43 |
| 3.00 | 29.7% | 0.8629 | 0.8623 | 0 | 152 / 80 | 0.53 |

Confidence-band cascade, t10-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.013147):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8613 | 0.8608 | 122 | 27 / 34 | 0.43 |
| 0.25 | 1.9% | 0.8619 | 0.8614 | 60 | 64 / 59 | 0.44 |
| 0.50 | 3.9% | 0.8627 | 0.8621 | 14 | 94 / 75 | 0.45 |
| 0.75 | 6.0% | 0.8628 | 0.8622 | 6 | 99 / 78 | 0.47 |
| 1.00 | 8.3% | 0.8628 | 0.8622 | 2 | 101 / 80 | 0.48 |
| 1.50 | 13.0% | 0.8629 | 0.8623 | 0 | 103 / 80 | 0.52 |
| 2.00 | 18.0% | 0.8629 | 0.8623 | 0 | 103 / 80 | 0.56 |
| 3.00 | 29.0% | 0.8629 | 0.8623 | 0 | 103 / 80 | 0.65 |

Confidence-band cascade, t12-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.015087):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8608 | 0.8602 | 103 | 49 / 28 | 0.42 |
| 0.25 | 1.9% | 0.8613 | 0.8607 | 56 | 77 / 47 | 0.43 |
| 0.50 | 3.8% | 0.8622 | 0.8617 | 18 | 105 / 57 | 0.44 |
| 0.75 | 5.9% | 0.8627 | 0.8621 | 4 | 116 / 60 | 0.46 |
| 1.00 | 8.0% | 0.8627 | 0.8622 | 3 | 117 / 60 | 0.47 |
| 1.50 | 12.7% | 0.8629 | 0.8623 | 0 | 120 / 60 | 0.51 |
| 2.00 | 17.4% | 0.8629 | 0.8623 | 0 | 120 / 60 | 0.55 |
| 3.00 | 28.5% | 0.8629 | 0.8623 | 0 | 120 / 60 | 0.64 |

Confidence-band cascade, t16-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.013915):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8619 | 0.8614 | 119 | 41 / 29 | 0.41 |
| 0.25 | 2.1% | 0.8619 | 0.8614 | 64 | 69 / 56 | 0.42 |
| 0.50 | 4.0% | 0.8623 | 0.8618 | 26 | 92 / 71 | 0.43 |
| 0.75 | 6.0% | 0.8626 | 0.8621 | 9 | 103 / 77 | 0.45 |
| 1.00 | 8.3% | 0.8628 | 0.8622 | 4 | 107 / 78 | 0.47 |
| 1.50 | 13.1% | 0.8628 | 0.8623 | 1 | 109 / 79 | 0.51 |
| 2.00 | 17.9% | 0.8629 | 0.8623 | 0 | 110 / 79 | 0.54 |
| 3.00 | 29.1% | 0.8629 | 0.8623 | 0 | 110 / 79 | 0.63 |

Confidence-band cascade, t24-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.015968):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8617 | 0.8611 | 149 | 43 / 29 | 0.40 |
| 0.25 | 2.0% | 0.8622 | 0.8616 | 77 | 84 / 60 | 0.41 |
| 0.50 | 3.8% | 0.8623 | 0.8618 | 30 | 109 / 82 | 0.42 |
| 0.75 | 5.8% | 0.8626 | 0.8620 | 8 | 122 / 91 | 0.44 |
| 1.00 | 8.1% | 0.8628 | 0.8622 | 2 | 127 / 92 | 0.45 |
| 1.50 | 12.8% | 0.8628 | 0.8623 | 1 | 128 / 92 | 0.49 |
| 2.00 | 17.4% | 0.8629 | 0.8623 | 0 | 129 / 92 | 0.53 |
| 3.00 | 28.3% | 0.8629 | 0.8623 | 0 | 129 / 92 | 0.61 |

Confidence-band cascade, t48-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.015948):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8623 | 0.8618 | 168 | 30 / 31 | 0.36 |
| 0.25 | 1.9% | 0.8622 | 0.8617 | 107 | 59 / 63 | 0.37 |
| 0.50 | 3.8% | 0.8627 | 0.8622 | 35 | 100 / 94 | 0.38 |
| 0.75 | 6.1% | 0.8627 | 0.8622 | 13 | 111 / 105 | 0.40 |
| 1.00 | 8.4% | 0.8628 | 0.8623 | 5 | 116 / 108 | 0.42 |
| 1.50 | 12.8% | 0.8629 | 0.8623 | 0 | 119 / 110 | 0.45 |
| 2.00 | 17.8% | 0.8629 | 0.8623 | 0 | 119 / 110 | 0.49 |
| 3.00 | 29.1% | 0.8629 | 0.8623 | 0 | 119 / 110 | 0.58 |

Confidence-band cascade, t6.0-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.016810):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.7% | 0.8612 | 0.8606 | 90 | 39 / 22 | 0.45 |
| 0.25 | 1.8% | 0.8620 | 0.8615 | 44 | 70 / 37 | 0.45 |
| 0.50 | 3.7% | 0.8626 | 0.8620 | 8 | 93 / 50 | 0.47 |
| 0.75 | 5.6% | 0.8628 | 0.8623 | 1 | 99 / 51 | 0.48 |
| 1.00 | 7.8% | 0.8628 | 0.8623 | 1 | 99 / 51 | 0.50 |
| 1.50 | 12.2% | 0.8629 | 0.8623 | 0 | 100 / 51 | 0.54 |
| 2.00 | 17.0% | 0.8629 | 0.8623 | 0 | 100 / 51 | 0.57 |
| 3.00 | 28.0% | 0.8629 | 0.8623 | 0 | 100 / 51 | 0.66 |

Confidence-band cascade, t8-pad1024-s0 first and FP32 on escalation (band around the INT8 operating threshold 0.014814):

| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.8% | 0.8614 | 0.8609 | 93 | 31 / 21 | 0.44 |
| 0.25 | 1.9% | 0.8622 | 0.8616 | 33 | 68 / 44 | 0.44 |
| 0.50 | 3.8% | 0.8626 | 0.8621 | 9 | 84 / 52 | 0.46 |
| 0.75 | 5.8% | 0.8629 | 0.8623 | 2 | 90 / 53 | 0.47 |
| 1.00 | 7.9% | 0.8628 | 0.8623 | 1 | 90 / 54 | 0.49 |
| 1.50 | 12.6% | 0.8629 | 0.8623 | 0 | 91 / 54 | 0.53 |
| 2.00 | 17.4% | 0.8629 | 0.8623 | 0 | 91 / 54 | 0.56 |
| 3.00 | 28.5% | 0.8629 | 0.8623 | 0 | 91 / 54 | 0.65 |

## Re-batching: the same rows with different batch companions

eligible_validation/int8 threshold 0, max pad 1024, 2 compositions, matched operating point: margin spread median 0.0000, 95th percentile 0.0000, maximum 0.0000 logits; 0 of 1000 rows (0.00%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 0 | 8 to 8 |
| 0.25 | 0 | 7 to 7 |
| 0.50 | 0 | 4 to 4 |
| 0.75 | 0 | 2 to 2 |
| 1.00 | 0 | 0 to 0 |
| 1.50 | 0 | 0 to 0 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

eligible_validation/int8 threshold 0, max pad 1024, 2 compositions, frozen threshold: margin spread median 0.0000, 95th percentile 0.0000, maximum 0.0000 logits; 0 of 1000 rows (0.00%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 0 | 20 to 20 |
| 0.25 | 0 | 15 to 15 |
| 0.50 | 0 | 8 to 8 |
| 0.75 | 0 | 4 to 4 |
| 1.00 | 0 | 2 to 2 |
| 1.50 | 0 | 0 to 0 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

eligible_validation/int8 threshold 6, max pad 1024, 5 compositions, matched operating point: margin spread median 0.0000, 95th percentile 0.2242, maximum 0.5908 logits; 2 of 1000 rows (0.20%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 1 | 5 to 6 |
| 0.25 | 0 | 2 to 2 |
| 0.50 | 0 | 0 to 0 |
| 0.75 | 0 | 0 to 0 |
| 1.00 | 0 | 0 to 0 |
| 1.50 | 0 | 0 to 0 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

eligible_validation/int8 threshold 6, max pad 1024, 5 compositions, frozen threshold: margin spread median 0.0000, 95th percentile 0.2242, maximum 0.5908 logits; 3 of 1000 rows (0.30%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 2 | 6 to 8 |
| 0.25 | 0 | 4 to 4 |
| 0.50 | 1 | 2 to 3 |
| 0.75 | 0 | 0 to 0 |
| 1.00 | 0 | 0 to 0 |
| 1.50 | 0 | 0 to 0 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

eligible_training/int8 threshold 0, max pad 1024, 2 compositions, matched operating point: margin spread median 0.0000, 95th percentile 0.0000, maximum 0.8672 logits; 3 of 18909 rows (0.02%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 3 | 164 to 165 |
| 0.25 | 3 | 91 to 94 |
| 0.50 | 3 | 36 to 37 |
| 0.75 | 0 | 14 to 14 |
| 1.00 | 0 | 9 to 9 |
| 1.50 | 0 | 1 to 1 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

eligible_training/int8 threshold 0, max pad 1024, 2 compositions, frozen threshold: margin spread median 0.0000, 95th percentile 0.0000, maximum 0.8672 logits; 7 of 18909 rows (0.04%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 8 | 392 to 396 |
| 0.25 | 6 | 295 to 299 |
| 0.50 | 5 | 153 to 154 |
| 0.75 | 0 | 58 to 58 |
| 1.00 | 2 | 21 to 21 |
| 1.50 | 0 | 4 to 4 |
| 2.00 | 0 | 1 to 1 |
| 3.00 | 0 | 0 to 0 |

eligible_training/int8 threshold 6, max pad 1024, 5 compositions, matched operating point: margin spread median 0.2069, 95th percentile 0.5226, maximum 1.6438 logits; 208 of 18909 rows (1.10%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 155 | 90 to 98 |
| 0.25 | 84 | 42 to 47 |
| 0.50 | 26 | 5 to 15 |
| 0.75 | 5 | 1 to 3 |
| 1.00 | 1 | 0 to 1 |
| 1.50 | 0 | 0 to 0 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

eligible_training/int8 threshold 6, max pad 1024, 5 compositions, frozen threshold: margin spread median 0.2069, 95th percentile 0.5226, maximum 1.6438 logits; 225 of 18909 rows (1.19%) change their INT8 decision.

| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |
|---:|---:|---:|
| 0.10 | 193 | 119 to 141 |
| 0.25 | 115 | 58 to 67 |
| 0.50 | 38 | 9 to 15 |
| 0.75 | 10 | 0 to 6 |
| 1.00 | 0 | 0 to 0 |
| 1.50 | 0 | 0 to 0 |
| 2.00 | 0 | 0 to 0 |
| 3.00 | 0 | 0 to 0 |

