# Integrated cascade cost on development rows

Batches of up to 4096 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: strict FP32. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 2 trials; times are medians of the summed synchronized forward times, and a gated time includes the gate itself.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## eligible_training (18909 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 169.74 | 1.00 | 1.00 | 2.97 | 3.80 | 0.8629 | 0.8623 | 0, 0 | n/a |
| Always-FP32 with TF32 enabled | n/a | 57.25 | 0.34 | 0.34 | 1.00 | 1.28 | 0.8627 | 0.8621 | 4 | 3014 |
| Always-FP16 | n/a | 44.65 | 0.26 | 0.27 | 0.78 | 1.00 | 0.8628 | 0.8622 | 4 | 1779 |
| Always-INT8, outlier threshold 0 | 0.0% | 49.16 | 0.29 | 0.29 | 0.86 | 1.10 | 0.8593 | 0.8587 | 231, 231 | n/a |
| Gated, confidence band 1.0 logits (baseline) | 8.3% | 60.29 | 0.36 | 0.36 | 1.05 | 1.35 | 0.8628 | 0.8623 | 9, 9 | 3761 |
| Gated, confidence band 1.5 logits (baseline) | 13.0% | 66.95 | 0.39 | 0.40 | 1.17 | 1.50 | 0.8628 | 0.8623 | 1, 1 | 3761 |
| Gated, confidence band 2.0 logits (baseline) | 17.9% | 73.39 | 0.43 | 0.44 | 1.28 | 1.64 | 0.8629 | 0.8623 | 0, 0 | 3761 |

## eligible_validation (1000 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 9.28 | 1.00 | 1.00 | 2.99 | 3.85 | 0.8700 | 0.8696 | 0, 0 | n/a |
| Always-FP32 with TF32 enabled | n/a | 3.10 | 0.33 | 0.34 | 1.00 | 1.29 | 0.8690 | 0.8686 | 1 | 3014 |
| Always-FP16 | n/a | 2.41 | 0.26 | 0.26 | 0.78 | 1.00 | 0.8690 | 0.8686 | 1 | 1779 |
| Always-INT8, outlier threshold 0 | 0.0% | 2.65 | 0.29 | 0.29 | 0.86 | 1.10 | 0.8600 | 0.8596 | 14, 14 | n/a |
| Gated, confidence band 1.0 logits (baseline) | 8.0% | 3.59 | 0.39 | 0.39 | 1.16 | 1.49 | 0.8690 | 0.8686 | 1, 1 | 3585 |
| Gated, confidence band 1.5 logits (baseline) | 12.8% | 3.85 | 0.41 | 0.42 | 1.24 | 1.60 | 0.8690 | 0.8686 | 1, 1 | 3761 |
| Gated, confidence band 2.0 logits (baseline) | 18.0% | 4.42 | 0.48 | 0.48 | 1.43 | 1.83 | 0.8700 | 0.8696 | 0, 0 | 3761 |

Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): passed in every trial.

