# Integrated cascade cost of the frozen evaluation: Test-B, held out (freeze 7e2d1ae387be)

Batches of up to 16384 tokens and 1024 rows (length-sorted, left-padded (score_batched.py)). Low model: INT8 with outlier threshold 0 at operating threshold 0.021348. High model, for escalations and as the reference: strict FP32. GPU NVIDIA A100 80GB PCIe, cuBLAS workspace setting :4096:8, 4 trials.

A time is the median over trials of the summed synchronized forward time; a gated time includes the low pass, the gate itself and the escalation pass. A relative time is that median divided by the always-high median of the cascade process; the range is the lowest and highest per-trial ratio. A row marked "own process" was timed alone in a separate process, so its ratio compares two processes. For every row, "Time vs FP16" divides by the median of FP16's own process, and so does "Time vs FP32 with TF32" unless the cascade's own high model runs with TF32. The peak memory of the two always-rows of the cascade process is that model's peak in its own process, where it is alone on the GPU. "n/a" means the record needed for that cell was not supplied.

Allocated GPU memory after loading: low model alone 746 MiB, both models 3021 MiB.

## test_b (11758 rows)

| Policy | Route rate | Forward time (s) | Time vs always-strict FP32 | Per-trial range | Wall time vs always-strict FP32 | Time vs FP32 with TF32 | Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-strict FP32, by trial | Of those: escalated rows deciding differently from the full pass, by trial | Peak allocated (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-strict FP32 (in the cascade process) | n/a | 132.10 | 1.00 | 1.00 to 1.00 | 1.00 | 2.99 | 3.95 | 0.7911 | 0.7417 | 0, 0, 0, 0 |  | 5138 |
| Always-FP32 strict (own process) | n/a | 132.05 | 1.00 | n/a | 1.00 | 2.99 | 3.95 | 0.7911 | 0.7417 | 0 |  | 5138 |
| Always-FP32 with TF32 enabled (own process) | n/a | 44.13 | 0.33 | n/a | 0.34 | 1.00 | 1.32 | 0.7911 | 0.7416 | 2 |  | 5138 |
| Always-FP16 (own process) | n/a | 33.43 | 0.25 | n/a | 0.26 | 0.76 | 1.00 | 0.7907 | 0.7411 | 5 |  | 3609 |
| Always-INT8, outlier path off (own process) | n/a | 38.63 | 0.29 | n/a | 0.30 | 0.88 | 1.16 | 0.7823 | 0.7275 | 354 |  | 3219 |
| Always-INT8, outlier threshold 0 (in the cascade process) | 0.0% | 38.87 | 0.29 | 0.29 to 0.29 | 0.30 | 0.88 | 1.16 | 0.7823 | 0.7275 | 354, 354, 354, 354 |  | 3219 |
| Gated, learned gate (threshold for at most 0 differing, out of fold) | 24.1% | 81.61 | 0.62 | 0.61 to 0.62 | 0.62 | 1.85 | 2.44 | 0.7911 | 0.7417 | 2, 2, 2, 2 | 0, 0, 0, 0 | 5885 |
| Gated, confidence band 1.5 logits (baseline) | 25.8% | 85.56 | 0.65 | 0.64 to 0.65 | 0.65 | 1.94 | 2.56 | 0.7910 | 0.7415 | 2, 2, 2, 2 | 0, 0, 0, 0 | 5885 |

