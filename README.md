# Benchmarking Precision Aware Inference for Prompt Injection Detection

**Course:** CS5130  
**Team:** Shreyas Shukla, Viraj Paradkar, Yash Chavan, and Hareeshwar Muthu Kumaran

## Overview

This project studies how numerical precision affects the quality and cost of a pretrained
prompt-injection detector. It has two sequential research parts:

1. Compare **FP32, FP16 and INT8** execution of the same frozen classifier on matched inputs.
2. Develop a **learned escalation gate** that decides when a lower-precision prediction
   warrants an additional higher-precision pass.

The central question is whether selective escalation can recover useful classification
quality while costing less than running higher precision on every input. Higher precision
is a comparison baseline, not ground truth: a rerun can correct an error, leave the outcome
unchanged, or introduce an error. Reference labels determine correctness.

Both parts are complete. In short, with the numbers and their limits under
[Findings](#findings):

- The three precisions detect equally well, but the INT8 treatment was the slowest: 9.3
  requests per second against 31.5 for FP32 on single requests.
- The slowdown is a fixed cost in every quantized layer, most of it the outlier-handling
  path of LLM.int8. It is not integer arithmetic.
- With that path turned off, an INT8-first cascade with a learned gate matched always-FP32
  on held-out data (2 of 11,758 decisions differ) at 0.62 of the forward time of FP32
  with TF32 disabled.
- FP16 alone, and FP32 with TF32 enabled, were cheaper still on the GPU used.

## Model, data and precision treatments

| Component | Study choice |
|---|---|
| Classifier | [`rogue-security/prompt-injection-jailbreak-sentinel-v2`](https://huggingface.co/rogue-security/prompt-injection-jailbreak-sentinel-v2), a Qwen3-0.6B-based sequence classifier. Its classification weights remain frozen throughout both studies. |
| Dataset | [`hendzh/PromptShield`](https://huggingface.co/datasets/hendzh/PromptShield), with benign/injection labels and official training, validation and test splits. |
| FP32 | Execute an FP32 representation derived from the released checkpoint. Upcasting cannot recover precision lost before release. TF32 is disabled; the results call this strict FP32. |
| FP16 | Execute the same checkpoint in half precision, recording operations that retain another precision. |
| INT8 | Apply bitsandbytes **LLM.int8()** to that checkpoint. This is a mixed-precision treatment; it does not make every operation integer arithmetic. |
| INT8, first stage of Part 2 | The same quantization with the LLM.int8 outlier threshold set to 0 after loading, which removes the mixed-precision outlier path. It is a different treatment from the Part 1 INT8 and is reported separately. |
| Learning | Train the escalation gate while keeping the detector frozen; no detector or base-model fine-tuning. |

Exact revisions, label mappings, source hashes and access conditions are recorded in the
[data registry](docs/DATA_REGISTRY.md). Model and dataset references are collected in
[SOURCES](docs/SOURCES.md). Publisher-reported performance is background information,
not a reproduced result of this project.

## Part 1: controlled precision benchmark

The benchmark examines four aspects of the precision tradeoff:

- **Classification quality:** accuracy, macro-F1, class-specific precision and recall,
  false-positive/false-negative rates, and ranking quality.
- **Prediction stability:** disagreements, corrected and introduced errors, and score
  changes relative to a shared classification threshold.
- **Confidence and input effects:** calibration, input length, truncation and proximity
  to the decision boundary.
- **Resources:** latency, throughput, loading, model storage and peak memory under
  matched workloads and execution conditions.

Comparisons use stable example identities, the same checkpoint and tokenizer, common
preprocessing and a shared threshold selected from FP32 validation predictions. Paired
analysis and uncertainty estimates account for comparisons on the same examples. Nominal
bit width alone does not establish a speedup, memory saving or accuracy loss.

The [research protocol](docs/RESEARCH_PROTOCOL.md) defines the controls, metrics,
uncertainty procedures and measurement boundaries.

## Part 2: learned selective escalation

The escalation design first runs the lower-precision detector and computes permitted signals, such as
its score, logit margin or input-length information. A trained gate then either returns
that prediction or requests a higher-precision pass and returns the resulting prediction.
Gate inputs must be available before the higher-precision pass; reference labels and
higher-precision outputs can form training targets but cannot become deployed gate inputs.

As built, the system is a two-stage detector for bulk scoring on one GPU with both models
loaded:

1. **INT8 with the outlier path off** scores every prompt, in length-sorted, left-padded
   batches of up to 16,384 tokens.
2. **The learned gate** predicts whether FP32 would decide differently. It is a regularized
   logistic regression on six features of the INT8 pass: the score's distance from the
   decision threshold and its square, the signed score, the log of the token count, the
   product of distance and log token count, and a truncation flag.
3. **FP32** scores the selected prompts again, and its decision replaces the INT8 decision.

The gate was fitted, and its threshold chosen, on training and validation data only. The
treatments, thresholds, gate, batch plan and one confirmatory test were fixed in a hashed
freeze record before Test-B was read, and Test-B was scored once.

The study includes benefit characterization, gate fitting, diagnostic iterations and
baseline comparisons. Baselines include always-low, always-high, confidence routing and
random routing at comparable coverage or cost. An oracle is used only as a nondeployable
headroom reference. The learned gate is evaluated as an implemented system, including its
feature and routing overhead, both applicable model passes, loading/transfers and combined
memory requirements.

| Claim | Required comparison |
|---|---|
| Better classification quality | Learned routing versus lower precision alone on the same inputs. |
| Lower inference cost | The complete cascade versus higher precision alone. |
| Quality close to higher precision | Routed quality versus always-high under a predeclared tolerance and assessment. |
| Useful learned selection | Learned routing versus simple routing policies at fair coverage or cost. |
| Memory advantage | Measured combined peak memory under the stated residency/loading scenario. |

These are separate empirical questions. A smaller low-precision model does not establish
that a two-model cascade uses less memory, and an estimated cost curve does not establish
a measured runtime saving. The [extension specification](docs/EXTENSION.md) defines the
learning targets, candidate features, investigation strategy and claim criteria.

## Evaluation design

Part 1 is completed before substantive learned-gate development. Training and validation
data support development and selection. PromptShield's official test split is divided
50/50 by whole exact-text groups into two project-defined populations:

- **Test-A:** the locked precision benchmark and its subsequent error analysis.
- **Test-B:** final evaluation of the frozen learned gate and its baselines.

After Part 1, Test-A is seen evidence and cannot supply fresh confirmation or gate-fitting
data for Part 2. All final policies are compared on the same Test-B examples. Duplicate
isolation, exclusions, exposure limits and release conditions follow the research protocol;
exact memberships and provenance are in the data registry. Results are reported as
evaluations of these subsets, not of the entire official test split.

## Findings

All measurements are on one NVIDIA A100 80GB. Every finding, with its intervals, checks
and limits, is in [RESULTS](docs/RESULTS.md); the entries named below are the main ones.

**Part 1: same quality, INT8 slowest** (RES-008, RES-009). Single requests, with quality
on the 11,758 prompts of Test-A:

| Treatment | Requests per second | Median latency (ms) | Peak GPU memory (MiB) | Macro-F1 on Test-A |
|---|---:|---:|---:|---:|
| FP32 | 31.45 | 29.84 | 2,483 | 0.7327 |
| FP16 | 31.32 | 31.82 | 1,321 | 0.7327 |
| INT8 | 9.26 | 108.46 | 932 | 0.7333 |

The INT8-minus-FP32 macro-F1 difference was +0.064 percentage points, with a 95% interval
of -0.257 to +0.390.

**Why INT8 was slow** (RES-010, RES-011). At batch one an INT8 forward pass takes about
104 ms against 31 ms for FP16, and the gap stays between 71 and 82 ms from 16 to 1,024
tokens. About 80% of it is outlier detection and handling in each of the 196 quantized
layers; the 8-bit multiply itself takes 1.6 ms per forward pass. The LLM.int8 authors
report slowdowns for models under 6.7B parameters, and this model has 0.6B.

**Part 2: the gated cascade on held-out data** (RES-021). The 11,758 prompts of Test-B,
in batches of up to 16,384 tokens. Time is summed forward time relative to strict FP32
(TF32 disabled):

| Policy | Prompts sent to FP32 | Precision | Recall | Macro-F1 | Decisions differing from FP32 | Time |
|---|---:|---:|---:|---:|---:|---:|
| Always-FP32, strict (reference) | all | 0.6167 | 0.6411 | 0.7417 | 0 | 1.00 |
| Always-INT8, outlier path off | none | 0.6053 | 0.6053 | 0.7275 | 354 | 0.29 |
| Gated, learned gate | 24.1% | 0.6167 | 0.6411 | 0.7417 | 2 | 0.62 |
| Gated, confidence band (baseline) | 25.8% | 0.6164 | 0.6411 | 0.7415 | 2 | 0.65 |
| Always-FP32 with TF32 enabled | all | 0.6168 | 0.6408 | 0.7416 | 2 | 0.33 |
| Always-FP16 | none | 0.6160 | 0.6401 | 0.7411 | 5 | 0.25 |

- The one test declared before the evaluation passed: the gated policy's macro-F1 is
  within 0.10 points of always-FP32's. The difference is +0.000 points, with a 95%
  interval of -0.024 to +0.024.
- INT8 alone was 1.42 macro-F1 points below FP32 and missed 116 more injections. The gate
  escalated 352 of the 354 prompts on which the two models disagree.
- The saving exists only against strict FP32. FP32 with TF32 enabled and FP16 alone were
  cheaper than the cascade and stayed within 5 decisions of strict FP32.
- The learned gate did about what a fixed confidence band did, and the cascade reproduces
  FP32, errors included. It does not beat FP32.
- At batch one the cascade is slower than strict FP32 (1.56 to 1.65 times its time on
  development data, RES-020), and it holds both models in memory.

These results hold for one checkpoint, one dataset, one GPU model and bulk batched
scoring. Only the gated-against-FP32 interval is confirmatory; the other figures are
descriptive.

## Scope and research deliverables

The study retains the selected classifier and dataset, three precision treatments, frozen
detector, sequential benchmark and substantive learned-gate investigation. Additional
detectors, datasets, quantization families, base-model fine-tuning or leaderboard comparisons
are outside the initial scope.

The research deliverables are:

- A controlled benchmark with complete prediction coverage, paired quality analysis,
  uncertainty, calibration/error analysis and measured resources.
- A trained and investigated gate with appropriate baselines, a frozen selection procedure,
  held-out evaluation and measured full-system costs.
- Reproducible code, manifests and analyses linking claims to evidence, including failures,
  unfavorable results and limitations.
- A report, presentation, references and accurate contribution statement, as specified in
  [REPORTING](docs/REPORTING.md).

Detailed methods and experimental settings are maintained in the protocol and
[roadmap](docs/ROADMAP.md). Documented findings are collected in [RESULTS](docs/RESULTS.md).

## Quickstart

Use Python 3.10 or newer. From the repository root:

```sh
python -m pip install numpy
python -m unittest discover -s tests -v
python -m precision_benchmark --manifest tests/fixtures/synthetic/comparison.json --output outputs/synthetic-demo
```

Use `python3` if that is your Python command. The second command runs the unit tests. The
package and most tests need only the standard library; the Part 2 analysis modules need
NumPy, and tests that depend on an optional package are skipped when it is missing. The
third command runs the **offline evaluator**. It does not execute the detector or estimate
Sentinel's performance: it reads eight invented examples and writes `report.md`,
`quality.csv`, `paired.csv`, `error_analysis.csv` and `results.json`. Choose a new output
directory for each invocation.

The held-out Part 2 tables can be rebuilt from the committed, text-free records, without a
GPU, model weights or the dataset:

```sh
mkdir -p outputs/test-b-replay
tar -xzf docs/evidence/part2-freeze-20261204/release-01/release-01.tgz -C outputs/test-b-replay
python scripts/analyze_test_b.py --freeze docs/evidence/part2-freeze-20261204/freeze-02.json --cascade outputs/test-b-replay/release-01/cascade-strict-fp32 --cascade-tf32 outputs/test-b-replay/release-01/cascade-fp32-tf32 --single outputs/test-b-replay/release-01/single-fp16 outputs/test-b-replay/release-01/single-fp32-tf32 outputs/test-b-replay/release-01/single-int8 outputs/test-b-replay/release-01/single-fp32 --role test_b --output outputs/test-b-analysis
```

This writes `frozen_evaluation.md` and `frozen_evaluation.json`, which match the copies in
`docs/evidence/part2-freeze-20261204/release-01/analysis/`.

See [USAGE](docs/USAGE.md) for dependencies, authentication, audit commands, input
requirements and the Part 2 commands, and [ARCHITECTURE](docs/ARCHITECTURE.md) for the
saved-prediction interface. Running the detector needs a CUDA GPU and the pinned
environment of `requirements-inference.txt`; it is separate from the offline tools above.

## Repository guide

| Location | Purpose |
|---|---|
| `precision_benchmark/` | The Python package. It holds the Part 1 code: audits of the pinned model and dataset, population construction, input and tokenizer checks, batch-one inference and profiling, threshold selection, metrics, the paired bootstrap and reports. `python -m precision_benchmark` runs the offline evaluator. |
| `scripts/` | The Part 2 modules and the job launchers. Batched scoring (`score_batched.py`), the gate study (`study_gate.py`), the integrated cost measurement (`measure_cascade_cost.py`), guarded Test-B access (`heldout.py`), the frozen analysis (`analyze_test_b.py`, `summarize_cascade_cost.py`), the INT8 latency diagnostics, and helpers that verify or replay Part 1 evidence. The `.sbatch` files are Slurm launchers. Part 2 code is kept here so that the package stays identical to the version that produced the Part 1 results. |
| `tests/` | Unit tests (`test_*.py`) and synthetic fixtures for the package and the main Part 2 modules. |
| `docs/` | Methods, architecture, usage, provenance and research records. `docs/evidence/` holds the text-free result archives that the tables are built from. |
| `requirements-audit.txt`, `requirements-inference.txt` | Pinned dependencies for the audits and for GPU inference. |

Contributor procedures and pointers to project-tracking records are in [AGENTS.md](AGENTS.md).
