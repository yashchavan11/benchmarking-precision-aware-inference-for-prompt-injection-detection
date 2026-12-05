# Integrated cascade cost of the frozen evaluation: Test-B, held out (freeze 7e2d1ae387be)

Batches of up to 16384 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: FP32 with TF32 enabled. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 4 trials.

A time is the median over trials of the summed synchronized forward time; a gated time includes the low pass, the gate itself and the escalation pass. A relative time is that median divided by the always-high median of the cascade process; the range is the lowest and highest per-trial ratio. A row marked "own process" was timed alone in a separate process, so its ratio compares two processes. For every row, "Time vs FP16" divides by the median of FP16's own process, and so does "Time vs FP32 with TF32" unless the cascade's own high model runs with TF32. The peak memory of the two always-rows of the cascade process is that model's peak in its own process, where it is alone on the GPU. "n/a" means the record needed for that cell was not supplied.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## test_b (11758 rows)

| Policy | Route rate | Forward time (s) | Time vs always-FP32 with TF32 enabled | Per-trial range | Wall time vs always-FP32 with TF32 enabled | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-FP32 with TF32 enabled, by trial | Of those: escalated rows deciding differently from the full pass, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32 with TF32 enabled (in the cascade process) | n/a | 44.29 | 1.00 | 1.00 to 1.00 | 1.00 | 1.00 | 1.32 | 0.7911 | 0.7416 | 0, 0, 0, 0 |  | 5138 |
| Always-FP32 strict (own process) | n/a | 132.05 | 2.98 | n/a | 2.96 | 2.98 | 3.95 | 0.7911 | 0.7417 | 2 |  | 5138 |
| Always-FP32 with TF32 enabled (own process) | n/a | 44.13 | 1.00 | n/a | 1.00 | 1.00 | 1.32 | 0.7911 | 0.7416 | 0 |  | 5138 |
| Always-FP16 (own process) | n/a | 33.43 | 0.75 | n/a | 0.76 | 0.75 | 1.00 | 0.7907 | 0.7411 | 7 |  | 3609 |
| Always-INT8, outlier path off (own process) | n/a | 38.63 | 0.87 | n/a | 0.87 | 0.87 | 1.16 | 0.7823 | 0.7275 | 354 |  | 3219 |
| Always-INT8, outlier threshold 0 (in the cascade process) | 0.0% | 38.84 | 0.88 | 0.87 to 0.88 | 0.88 | 0.88 | 1.16 | 0.7823 | 0.7275 | 354, 354, 354, 354 |  | 3219 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 24.1% | 53.15 | 1.20 | 1.19 to 1.20 | 1.20 | 1.20 | 1.59 | 0.7911 | 0.7416 | 2, 2, 2, 2 | 0, 0, 0, 0 | 5885 |
| Gated, confidence band 1.5 logits (baseline) | 25.8% | 54.45 | 1.23 | 1.22 to 1.23 | 1.23 | 1.23 | 1.63 | 0.7909 | 0.7414 | 3, 3, 3, 3 | 1, 1, 1, 1 | 5885 |

