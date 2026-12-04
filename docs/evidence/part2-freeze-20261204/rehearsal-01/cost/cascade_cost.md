# Integrated cascade cost: REHEARSAL of the frozen configuration on eligible_validation (development data; freeze 7e2d1ae387be)

Batches of up to 16384 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: strict FP32. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 4 trials.

A time is the median over trials of the summed synchronized forward time; a gated time includes the low pass, the gate itself and the escalation pass. A relative time is that median divided by the always-high median of the cascade process; the range is the lowest and highest per-trial ratio. A row marked "own process" was timed alone in a separate process, so its ratio compares two processes. For every row, "Time vs FP16" divides by the median of FP16's own process, and so does "Time vs FP32 with TF32" unless the cascade's own high model runs with TF32. The peak memory of the two always-rows of the cascade process is that model's peak in its own process, where it is alone on the GPU. "n/a" means the record needed for that cell was not supplied.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## eligible_validation (1000 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Per-trial range | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Of those: escalated rows deciding differently from the full pass, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 (in the cascade process) | n/a | 10.14 | 1.00 | 1.00 to 1.00 | 1.00 | 2.99 | 4.02 | 0.8700 | 0.8696 | 0, 0, 0, 0 |  | 4544 |
| Always-FP32 strict (own process) | n/a | 10.08 | 0.99 | n/a | 0.99 | 2.97 | 4.00 | 0.8700 | 0.8696 | 0 |  | 4544 |
| Always-FP32 with TF32 enabled (own process) | n/a | 3.40 | 0.33 | n/a | 0.34 | 1.00 | 1.35 | 0.8690 | 0.8686 | 1 |  | 4544 |
| Always-FP16 (own process) | n/a | 2.52 | 0.25 | n/a | 0.25 | 0.74 | 1.00 | 0.8690 | 0.8687 | 1 |  | 3069 |
| Always-INT8, outlier path off (own process) | n/a | 2.94 | 0.29 | n/a | 0.29 | 0.87 | 1.17 | 0.8620 | 0.8616 | 12 |  | 2680 |
| Always-INT8, outlier threshold 0 (in the cascade process) | 0.0% | 2.96 | 0.29 | 0.29 to 0.29 | 0.30 | 0.87 | 1.18 | 0.8620 | 0.8616 | 12, 12, 12, 12 |  | 2680 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 12.7% | 5.35 | 0.53 | 0.52 to 0.55 | 0.53 | 1.57 | 2.12 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 0, 0, 0, 0 | 5885 |
| Gated, confidence band 1.5 logits (baseline) | 13.2% | 5.24 | 0.52 | 0.51 to 0.52 | 0.52 | 1.54 | 2.08 | 0.8700 | 0.8696 | 0, 0, 0, 0 | 0, 0, 0, 0 | 5191 |

Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): passed in every trial.

