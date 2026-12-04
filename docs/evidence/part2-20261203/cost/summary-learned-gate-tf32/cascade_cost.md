# Integrated cascade cost on development rows

Batches of up to 16384 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: FP32 with TF32 enabled. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 4 trials; times are medians of the summed synchronized forward times, and a gated time includes the gate itself.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## eligible_training (18909 rows)

| Policy | Route rate | Forward time (s) | Time vs always-FP32 with TF32 enabled | Wall time vs always-FP32 with TF32 enabled | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-FP32 with TF32 enabled, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32 with TF32 enabled | n/a | 54.01 | 1.00 | 1.00 | 1.00 | 1.34 | 0.8628 | 0.8623 | 0, 0, 0, 0 | 5138 |
| Always-FP16 | n/a | 40.45 | 0.75 | 0.75 | 0.75 | 1.00 | 0.8628 | 0.8623 | 6 | 3609 |
| Always-INT8, outlier threshold 0 | 0.0% | 47.13 | 0.87 | 0.87 | 0.87 | 1.17 | 0.8591 | 0.8585 | 231, 231, 231, 231 | 3219 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 12.4% | 52.49 | 0.97 | 0.97 | 0.97 | 1.30 | 0.8628 | 0.8623 | 2, 2, 2, 2 | 5885 |
| Gated, learned gate (threshold for at most 3 differing, out of fold) | 11.0% | 51.93 | 0.96 | 0.96 | 0.96 | 1.28 | 0.8629 | 0.8623 | 5, 5, 5, 5 | 5885 |
| Gated, learned gate (threshold for at most 10 differing, out of fold) | 7.7% | 50.79 | 0.94 | 0.94 | 0.94 | 1.26 | 0.8628 | 0.8623 | 8, 8, 8, 8 | 5885 |
| Gated, confidence band 1.5 logits (baseline) | 13.0% | 53.10 | 0.98 | 0.98 | 0.98 | 1.31 | 0.8628 | 0.8623 | 2, 2, 2, 2 | 5885 |

## eligible_validation (1000 rows)

| Policy | Route rate | Forward time (s) | Time vs always-FP32 with TF32 enabled | Wall time vs always-FP32 with TF32 enabled | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-FP32 with TF32 enabled, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32 with TF32 enabled | n/a | 3.42 | 1.00 | 1.00 | 1.00 | 1.35 | 0.8690 | 0.8686 | 0, 0, 0, 0 | 4544 |
| Always-FP16 | n/a | 2.53 | 0.74 | 0.74 | 0.74 | 1.00 | 0.8690 | 0.8687 | 2 | 3069 |
| Always-INT8, outlier threshold 0 | 0.0% | 2.95 | 0.86 | 0.87 | 0.86 | 1.17 | 0.8620 | 0.8616 | 11, 11, 11, 11 | 2680 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 12.7% | 3.76 | 1.10 | 1.10 | 1.10 | 1.49 | 0.8690 | 0.8686 | 0, 0, 0, 0 | 5885 |
| Gated, learned gate (threshold for at most 3 differing, out of fold) | 11.3% | 3.64 | 1.06 | 1.07 | 1.06 | 1.44 | 0.8690 | 0.8686 | 0, 0, 0, 0 | 5708 |
| Gated, learned gate (threshold for at most 10 differing, out of fold) | 7.3% | 3.36 | 0.98 | 0.98 | 0.98 | 1.33 | 0.8690 | 0.8686 | 0, 0, 0, 0 | 4954 |
| Gated, confidence band 1.5 logits (baseline) | 13.2% | 3.72 | 1.09 | 1.09 | 1.09 | 1.47 | 0.8690 | 0.8686 | 0, 0, 0, 0 | 5191 |

Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): passed in every trial.

