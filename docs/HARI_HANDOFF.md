# Hari: verified development resource handoff

**December 1 handoff:** Part 1 is complete. Use the [held-out results, effect intervals
and figures](evidence/part1-20261201/README.md) alongside the validation resource table
below. The first real benchmark is job 12287348. FP32 and FP16 gave identical aggregate
confusion counts, despite ten changed decisions. INT8 gained injection recall and increased
FPR; the primary macro-F1 interval includes zero. Keep the two populations labelled when
combining these tables for the presentation. The original November 30 packet below
preserves how the resource study was conducted.

Prepared for Hareeshwar Muthu Kumaran from the November 30 evidence. **FP32 validation
and all 18 A100 profiling trials are complete and independently checked.** The joint
Yash/Shreyas review and Test-A release were pending when this handoff was prepared;
[STATUS](STATUS.md) is authoritative for subsequent changes. This handoff requires no
new model execution to reproduce its tables or figure.

Start with the [team review packet](evidence/part1-20261130/README.md), then use the
resource evidence below for the resource section and later Part 1 interpretation.
The findings are RES-007/008 in [RESULTS](RESULTS.md), supported by V-049/050 in
[VALIDATION_LOG](VALIDATION_LOG.md). Record subsequent human review and analysis in
[CONTRIBUTIONS](CONTRIBUTIONS.md); receiving this packet does not establish that work.

## What is available

| Completed work | Population and output | Execution |
|---|---|---|
| FP32 validation | All 1,000 eligible validation examples: 497 benign, 503 injection; complete logits, scores and threshold candidates | Job **12268118**, exit 0:0, 3m26s |
| Repeated profiling | The same **128 distinct validation inputs** in every treatment/trial: 65 benign, 63 injection; 18 raw trial records | Job **12268119**, exit 0:0, 15m31s |

Both used NVIDIA A100 80GB PCIe hardware on d3233 with matching runtime and precision
settings. They used separate GPUs/allocations, and their early execution overlapped on
the same node. The executed source commit is
`5f393bd77c113d553bb356ec06a2d6d36ca7a048`. The preserved Explorer study root is
`/scratch/chavan.yas/precision-aware-inference/part1-20261130-01`;
use the exact path in the [review packet](evidence/part1-20261130/README.md) and
[experiment register](EXPERIMENT_REGISTER.md) when accessing the cluster.

The common input policy is unpadded batch one, right truncation at 1,024 tokens, with
the pinned Sentinel v2 checkpoint and PromptShield revision. FP32 uses strict FP32
with TF32/AMP disabled; FP16 retains documented FP32 operations; INT8 is bitsandbytes
LLM.int8 with threshold 6, FP16 residuals and an unquantized FP16 classification head.
Runtime details: PyTorch 2.9.1+cu126, Transformers 4.57.1, tokenizers 0.22.2,
bitsandbytes 0.48.2, accelerate 1.11.0 and eager attention. Exact identities and
device records are retained in the linked archives.

The FP32 validation rule selected **0.011848179623484612** by maximum macro-F1, then
lower FPR, then higher threshold, over 1,002 candidates. At that operating point:
461 TN, 36 FP, 94 FN, 409 TP; accuracy 87.0%, macro-F1 0.86965, injection recall 81.31%
and FPR 7.24%. These are selection-set results. The full-precision threshold and its
evidence are in [validation.json](evidence/part1-20261130/validation.json); preserve the
full value in code. FP16/INT8 profiling does not supply their full-validation quality
results. The eventual frozen Test-A comparison remains separate work.

## Resource results and denominators

Each precision has six fresh-process trials. Trial orders rotate
FP32/FP16/INT8 → FP16/INT8/FP32 → INT8/FP32/FP16, then repeat once. Every process
warms all 128 inputs twice before timing: 256 warm-up requests and 128 measured
requests per trial. Thus each precision has **768 timed requests, reusing 128 inputs**.
The subset has 93 distinct effective lengths, range 6–1,024, median 65.5, and one
truncated example. Repeated requests are not independent new data examples.

| Precision | Forward median / p95 ms | End-to-end median / p95 ms | Aggregate requests/s | Six trial rates: min–max | Trial-rate CV | Maximum allocated MiB |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 29.21 / 37.83 | 29.84 / 39.08 | 31.45 | 31.32–31.63 | 0.376% | 2,482.78 |
| FP16 | 31.10 / 31.70 | 31.82 / 32.67 | 31.32 | 31.02–31.54 | 0.593% | 1,321.42 |
| INT8 | 107.75 / 110.76 | 108.46 / 112.04 | 9.26 | 9.20–9.32 | 0.503% | 932.40 |

Latency quantiles pool 768 measured requests per precision; p95 is nearest rank.
Aggregate rate is **768 / sum of the six measured wall windows**, rather than inverse
median latency. CV is the sample standard deviation of the six trial rates divided
by their mean; it is descriptive variability, not a confidence interval. Per-trial
values, windows and memory baselines are in the `per_trial` array of the
[independent audit](evidence/part1-20261130/profile-independent.json).

End-to-end latency by effective input length, shown as **median / p95 milliseconds**:

| Effective tokens | Distinct inputs | Timed requests per precision | FP32 | FP16 | INT8 |
|---|---:|---:|---:|---:|---:|
| 1–128 | 98 | 588 | 29.79 / 30.34 | 31.73 / 32.36 | 107.76 / 110.24 |
| 129–512 | 25 | 150 | 30.16 / 39.14 | 32.05 / 32.59 | 110.30 / 112.07 |
| 513–1,024 | **5** | **30** | 62.83 / 95.73 | 33.22 / 34.31 | 114.39 / 120.69 |

The longest band contains only five distinct inputs. Its 30 timings do not provide
30 independent long-input cases. These band statistics describe request latency;
no separate continuous throughput window was measured for each band.

![Development serial throughput and allocated memory on A100 hardware](evidence/part1-20261130/figures/development-resources.png)

Use the [SVG](evidence/part1-20261130/figures/development-resources.svg) for a scalable
report figure, or the PNG above. Caption: **Matched development profiling on one
A100 80GB PCIe allocation, batch one. Each treatment reuses 128 validation inputs
across six cyclic trials. Rate bars show total requests divided by total measured
wall time; whiskers show the observed six-trial range, not confidence intervals.
Memory bars show the maximum post-warm-up allocated peak across trials.**

## Interpretation and measurement limits

- FP16's observed aggregate rate was close to FP32's, with **53.2%** of its allocated
  peak. Their trial-rate ranges overlap; no statistical equivalence claim is established.
- INT8 used **37.6%** of FP32's allocated peak and processed fewer requests per second
  in this workload. Lower nominal bit width did not establish a latency advantage.
- FP32's longer-input latency increased in this sample. Fixed overhead, quantization
  overhead or kernel behavior remain hypotheses without kernel-level profiling.
- Forward timing begins with device-resident tensors and ends at raw logits, with
  synchronization. End-to-end timing adds capped tokenization, transfers, score conversion
  and host-visible outputs. The continuous throughput window also includes loop/check
  overhead. Loading and file I/O are excluded from those windows.
- Memory covers PyTorch allocated/reserved GPU peaks after warm-up, including resident
  weights and measured request allocations. It excludes other device consumers, context
  memory and host RSS. The figure uses allocated memory; reserved peaks are separately
  retained as 2,662 / 1,372 / 1,000 MiB for FP32/FP16/INT8.
- These are batch-one serial measurements on this subset and allocation. No batching,
  concurrency, cold-cache loading, serialized INT8 size or full-cascade result is supplied.
  Shape warm-up and small observed trial variation do not prove absence of contention.
- Keep the November 17 L40S training pilot separate. Its input mix, hardware, warm-up
  and timing design differ; cross-run differences cannot be attributed to precision alone.

## Files and reproduction

Verify archive hashes, then extract both archives into one new directory while preserving
relative paths. The portable team copies below are the shared evidence; the Explorer path
is an additional location, subject to authorized access and retention.

| File | SHA-256 |
|---|---|
| [validation-evidence.tgz](evidence/part1-20261130/validation-evidence.tgz) | `fa11e98615ee0229786e7dbeb16d648e185854fe22cf0f532a46078d67a2d7da` |
| [profiling-evidence.tgz](evidence/part1-20261130/profiling-evidence.tgz) | `bcf59d4ca68b117c07c1c94ddcb302884a4f74ef1606e9d0f610b5c11ece06af` |
| `source.tgz` inside the validation archive | `f15f31d88eebbe5c310c8ba4178ec26baf8b34d4aa519d20c7403e73d6bfdd9a` |

After extraction, start at `study/validation/workflow.json` and
`study/profile/workflow.json`. The latter links all 18
`study/profile/trial-<0..5>-<fp32|fp16|int8>/trial.json` files. Each trial binds
`measurements.json`, environment, synthetic checks and precision evidence by hash.
`measurements.json` contains the 128 original timing samples, continuous wall window,
warm-up record, memory baseline and peaks. `study/profile/resource.json` and
`resource.csv` are the aggregate outputs. The [review packet](evidence/part1-20261130/README.md)
contains the exact plan/workflow digests and review instructions.

To regenerate the figure from the checked-in raw archive, use Python with Matplotlib
and a new output directory, from the repository root:

```sh
python scripts/plot_part1_development.py --output outputs/hari-development-figure
```

The generator verifies the archive/workflow/trial/measurement chain, recomputes all six
rates and the maximum memory for every treatment, and compares them with both published
resource summaries before plotting. It imports no inference package. The retained rendering
used Python 3.11.9 and Matplotlib 3.11.2; its computed inputs and source digests are in
[development-resource-inputs.json](evidence/part1-20261130/figures/development-resource-inputs.json).
The PNG was visually checked for legibility; length-band medians/p95s and denominators
were also rechecked against the raw archive when preparing this handoff.

## Planned handoff at the November 30 checkpoint

Hari can use the existing figure, per-trial records and interpretation above for the
resource section now. Coordinate any additional profiling proposal and budget before
running it. The current measurements already support the stated development-resource
comparison and do not need a GPU rerun to recreate a chart.

After the actual joint review and authorized frozen Test-A execution, receive the
freeze/review references, three complete compatible run manifests, comparison/report
and uncertainty outputs, actual job/environment records, and any failure/limitation notes
from the runtime/evaluation workstreams. Follow [USAGE](USAGE.md#full-part-1-study-validation-profiling-and-frozen-test-a)
on the preserved source snapshot; the reporting branch does not replace that snapshot.
Keep the resource population labeled **128 validation inputs** beside Test-A quality:
the resource timings were not measured over all Test-A examples. Update the final resource
interpretation with the actual quality comparison, then link the evidence in the P1-E
transfer record. Preserve the complete learned-gate study and its separate Test-B release.
