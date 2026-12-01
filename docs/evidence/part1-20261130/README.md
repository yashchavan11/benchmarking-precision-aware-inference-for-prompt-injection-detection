# Part 1 validation and profiling review packet

**November 30 development packet.** The subsequent [December 1 release record](../part1-20261201/release.json) identifies the approved freeze and the human-review reference. Executed code commit `5f393bd77c113d553bb356ec06a2d6d36ca7a048`. Both jobs ran on NVIDIA A100 80GB PCIe hardware with matching model, precision settings, runtime and source identities.

## Validation decision to review

[Job 12268118](validation.json) finished in 3m26s. FP32 scored all 1,000 eligible validation examples, 497 benign and 503 injection. The D-014 threshold rule selected **0.011848179623484612** from 1,002 candidates, uniquely maximizing macro-F1. At that threshold there were 461 TN, 36 FP, 94 FN and 409 TP. Accuracy was 87.0%, macro-F1 was 0.86965, positive recall was 81.31% and FPR was 7.24%. The same scores at the pilot threshold of 0.5 missed 239 injections with five false positives. Consider whether the selection follows the predeclared rule and the accuracy/false-alarm tradeoff is described accurately. Test-A will estimate performance of the frozen operating point. [Independent validation check](validation-independent.json)

## Resource evidence to review

[Job 12268119](profiling.json) finished in 15m31s. Each of six rotated trials per treatment used the same 128 validation examples (65 benign, 63 injection, one truncated), with two full warm-up passes. This gives 768 timed requests per treatment across 93 distinct effective input lengths. Median/p95 here pool requests. Rate divides total requests by the sum of six continuous serial wall windows. The memory column is the maximum PyTorch allocated peak after warm-up across six trials. [Raw summary CSV](resource.csv)

| Treatment | Forward median / p95 (ms) | End-to-end median / p95 (ms) | Serial examples/s | Range of trial rates | Peak allocated MiB |
|---|---:|---:|---:|---:|---:|
| FP32 | 29.21 / 37.83 | 29.84 / 39.08 | 31.45 | 31.32-31.63 | 2482.78 |
| FP16 | 31.10 / 31.70 | 31.82 / 32.67 | 31.32 | 31.02-31.54 | 1321.42 |
| INT8 | 107.75 / 110.76 | 108.46 / 112.04 | 9.26 | 9.20-9.32 | 932.40 |

INT8 reduced allocated memory and processed fewer examples per second under these conditions. FP16 throughput was close to FP32 with about 53% of its peak allocated memory. These timings apply to this validation subset, batch one and serial requests on this hardware. Initialization is excluded. Early validation and profiling overlapped on the same node on separate GPUs. The peak allocator measurement excludes other device consumers and host memory. Repetitions share inputs. The [independent profiling check](profile-independent.json) gives per-trial ranges, length bands, source identities and limits.

## Files, reproduction and human review

Extract [validation-evidence.tgz](validation-evidence.tgz) and [profiling-evidence.tgz](profiling-evidence.tgz) into the same new directory. Preserve the relative paths. The validation archive includes the approved plan, 1,000 reference records and predictions, all candidate thresholds, source archive and launch logs. The profiling archive contains 18 trial manifests, raw measurements, worker logs, Slurm accounting and software checks. The original Explorer directory is `/scratch/chavan.yas/precision-aware-inference/part1-20261130-01`. See the Full Part 1 section of [USAGE](../../USAGE.md) for the release and reproduction commands.

| Reviewed item | SHA-256 |
|---|---|
| Plan | `ff565a328e66309d9f4d90cd3007d85dea10416e6d5bb056792473350fb5a5c7` |
| Completed validation workflow | `e97923e26a4f89fc7f84a6c157ee39904059e6b7f901afb2f0323bc4f0cca41b` |
| Completed profiling workflow | `4c2d21dcc620bec7f57234d913c72b2bec294eaa8cfdac535398e523f43322d6` |
| Validation archive | `fa11e98615ee0229786e7dbeb16d648e185854fe22cf0f532a46078d67a2d7da` |
| Profiling archive | `bcf59d4ca68b117c07c1c94ddcb302884a4f74ef1606e9d0f610b5c11ece06af` |

Both reviewers should inspect the threshold selection, native precision and scoring checks, the 18 matched profiling trials, and the stated limitations. Record their actual joint decision against these three plan/workflow digests before creating the freeze. No release approval is included in the archives. Test-B remains reserved for the subsequent learned-gate study.
