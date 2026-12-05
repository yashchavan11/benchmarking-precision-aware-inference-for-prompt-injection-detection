# Integrated cascade cost on development rows

Batches of up to 16384 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: strict FP32. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 3 trials; times are medians of the summed synchronized forward times, and a gated time includes the gate itself.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## eligible_training (18909 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 161.50 | 1.00 | 1.00 | 3.00 | 3.99 | 0.8629 | 0.8623 | 0, 0, 0 | n/a |
| Always-FP32 with TF32 enabled | n/a | 53.80 | 0.33 | 0.34 | 1.00 | 1.33 | 0.8628 | 0.8623 | 3 | 5138 |
| Always-FP16 | n/a | 40.45 | 0.25 | 0.25 | 0.75 | 1.00 | 0.8628 | 0.8623 | 3 | 3609 |
| Always-INT8, outlier threshold 0 | 0.0% | 47.07 | 0.29 | 0.29 | 0.87 | 1.16 | 0.8591 | 0.8585 | 232, 232, 232 | n/a |
| Gated, confidence band 1.0 logits (baseline) | 8.3% | 59.26 | 0.37 | 0.37 | 1.10 | 1.47 | 0.8628 | 0.8623 | 9, 9, 9 | 5885 |
| Gated, confidence band 1.5 logits (baseline) | 13.0% | 65.24 | 0.40 | 0.41 | 1.21 | 1.61 | 0.8628 | 0.8623 | 1, 1, 1 | 5885 |
| Gated, confidence band 2.0 logits (baseline) | 17.9% | 71.51 | 0.44 | 0.45 | 1.33 | 1.77 | 0.8629 | 0.8623 | 0, 0, 0 | 5885 |

## eligible_validation (1000 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 10.11 | 1.00 | 1.00 | 2.96 | 4.00 | 0.8700 | 0.8696 | 0, 0, 0 | n/a |
| Always-FP32 with TF32 enabled | n/a | 3.41 | 0.34 | 0.34 | 1.00 | 1.35 | 0.8690 | 0.8686 | 1 | 4544 |
| Always-FP16 | n/a | 2.53 | 0.25 | 0.25 | 0.74 | 1.00 | 0.8690 | 0.8687 | 1 | 3069 |
| Always-INT8, outlier threshold 0 | 0.0% | 2.97 | 0.29 | 0.30 | 0.87 | 1.18 | 0.8620 | 0.8616 | 12, 12, 12 | n/a |
| Gated, confidence band 1.0 logits (baseline) | 7.8% | 4.31 | 0.42 | 0.43 | 1.26 | 1.70 | 0.8700 | 0.8696 | 0, 0, 0 | 4156 |
| Gated, confidence band 1.5 logits (baseline) | 13.2% | 5.26 | 0.52 | 0.52 | 1.54 | 2.08 | 0.8700 | 0.8696 | 0, 0, 0 | 5191 |
| Gated, confidence band 2.0 logits (baseline) | 18.0% | 5.38 | 0.53 | 0.53 | 1.58 | 2.13 | 0.8700 | 0.8696 | 0, 0, 0 | 4483 |

Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): passed in every trial.

