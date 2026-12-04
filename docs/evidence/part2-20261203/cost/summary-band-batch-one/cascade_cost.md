# Integrated cascade cost on development rows

Batches of up to 16384 tokens and 1 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: strict FP32. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 2 trials; times are medians of the summed synchronized forward times, and a gated time includes the gate itself.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## eligible_validation (1000 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 | n/a | 31.50 | 1.00 | 1.00 | n/a | n/a | 0.8700 | 0.8696 | 0, 0 | n/a |
| Always-INT8, outlier threshold 0 | 0.0% | 46.53 | 1.48 | 1.47 | n/a | n/a | 0.8610 | 0.8606 | 13, 13 | n/a |
| Gated, confidence band 1.0 logits (baseline) | 8.0% | 49.03 | 1.56 | 1.55 | n/a | n/a | 0.8700 | 0.8696 | 0, 0 | 3230 |
| Gated, confidence band 1.5 logits (baseline) | 13.2% | 50.67 | 1.61 | 1.60 | n/a | n/a | 0.8700 | 0.8696 | 0, 0 | 3230 |
| Gated, confidence band 2.0 logits (baseline) | 18.0% | 52.12 | 1.65 | 1.65 | n/a | n/a | 0.8700 | 0.8696 | 0, 0 | 3230 |

Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): passed in every trial.

