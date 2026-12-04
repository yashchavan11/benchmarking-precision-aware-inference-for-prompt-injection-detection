# Integrated cascade cost on development rows

Batches of up to 16384 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: strict FP32. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 4 trials; times are medians of the summed synchronized forward times, and a gated time includes the gate itself.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## eligible_training (18909 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 163.25 | 1.00 | 1.00 | 3.03 | 4.04 | 0.8629 | 0.8623 | 0, 0, 0, 0 | 5138 |
| Always-FP32 with TF32 enabled | n/a | 53.80 | 0.33 | 0.33 | 1.00 | 1.33 | 0.8628 | 0.8623 | 3 | 5138 |
| Always-FP16 | n/a | 40.45 | 0.25 | 0.25 | 0.75 | 1.00 | 0.8628 | 0.8623 | 3 | 3609 |
| Always-INT8, outlier threshold 0 | 0.0% | 47.61 | 0.29 | 0.30 | 0.88 | 1.18 | 0.8591 | 0.8585 | 232, 232, 232, 232 | 3219 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 12.4% | 64.16 | 0.39 | 0.40 | 1.19 | 1.59 | 0.8629 | 0.8623 | 0, 0, 0, 0 | 5885 |
| Gated, learned gate (threshold for at most 3 differing, out of fold) | 11.0% | 62.38 | 0.38 | 0.39 | 1.16 | 1.54 | 0.8629 | 0.8624 | 3, 3, 3, 3 | 5885 |
| Gated, learned gate (threshold for at most 10 differing, out of fold) | 7.7% | 58.83 | 0.36 | 0.36 | 1.09 | 1.45 | 0.8628 | 0.8623 | 9, 9, 9, 9 | 5885 |
| Gated, confidence band 1.5 logits (baseline) | 13.0% | 65.98 | 0.40 | 0.41 | 1.23 | 1.63 | 0.8628 | 0.8623 | 1, 1, 1, 1 | 5885 |

## eligible_validation (1000 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 10.30 | 1.00 | 1.00 | 3.02 | 4.07 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 4544 |
| Always-FP32 with TF32 enabled | n/a | 3.41 | 0.33 | 0.33 | 1.00 | 1.35 | 0.8690 | 0.8686 | 1 | 4544 |
| Always-FP16 | n/a | 2.53 | 0.25 | 0.25 | 0.74 | 1.00 | 0.8690 | 0.8687 | 1 | 3069 |
| Always-INT8, outlier threshold 0 | 0.0% | 3.01 | 0.29 | 0.30 | 0.88 | 1.19 | 0.8620 | 0.8616 | 12, 12, 12, 12 | 2680 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 12.7% | 5.40 | 0.52 | 0.53 | 1.58 | 2.13 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 5885 |
| Gated, learned gate (threshold for at most 3 differing, out of fold) | 11.3% | 5.13 | 0.50 | 0.50 | 1.50 | 2.03 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 5708 |
| Gated, learned gate (threshold for at most 10 differing, out of fold) | 7.3% | 4.24 | 0.41 | 0.41 | 1.24 | 1.67 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 4954 |
| Gated, confidence band 1.5 logits (baseline) | 13.2% | 5.32 | 0.52 | 0.52 | 1.56 | 2.10 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 5191 |

Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): passed in every trial.

