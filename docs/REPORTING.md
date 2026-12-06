# Research outputs and course deliverables

## December 4 Part 2 result for the final report and slides

Prepared in session S-20261203-01 for whoever assembles the final report and slides.
Every number is from [RES-021](RESULTS.md) (Test-B, the confirmatory evaluation) unless
another result is named. The result has had automated checks only (V-069); a teammate
review is still owed before it goes into the submission.

**What Part 2 built.** A two-stage detector for bulk batched scoring on one A100. INT8
(the Part 1 quantization with the LLM.int8 outlier path turned off) scores every
prompt. A learned gate, a logistic regression on six score and length features, picks
the prompts whose INT8 score is close to the decision threshold. Strict FP32 scores
those again, and its decision replaces INT8's.

**The result in three sentences.** On 11,758 held-out Test-B prompts the gated
detector made the same decision as always-FP32 on all but 2, and the one declared test
passed: its macro-F1 is within 0.10 points of FP32's (difference +0.000 points, 95%
interval -0.024 to +0.024). It sent 24.1% of prompts to FP32 and took 0.62 of the
forward time of strict FP32 (TF32 disabled); INT8 alone took 0.29 but was 1.42 macro-F1
points worse. It is not the cheapest option on this GPU: FP32 with TF32 enabled took
0.33 and FP16 took 0.25, each alone and each within 5 decisions of strict FP32.

**Tables for the report and slides** (Test-B, 11,758 prompts: 8,515 benign and 3,243
injection; one NVIDIA A100 80GB; batches of up to 16,384 tokens; median of four trials).
The two tables have the same rows and can be merged where the page allows.

Detection quality:

| Policy | Precision | Recall | FPR | False positives | Missed injections | Macro-F1 | Accuracy | Decisions differing from FP32 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32, strict (reference) | 0.6167 | 0.6411 | 0.1517 | 1,292 | 1,164 | 0.7417 | 0.7911 | 0 |
| Always-INT8, outlier path off | 0.6053 | 0.6053 | 0.1503 | 1,280 | 1,280 | 0.7275 | 0.7823 | 354 |
| Gated, learned gate | 0.6167 | 0.6411 | 0.1517 | 1,292 | 1,164 | 0.7417 | 0.7911 | 2 |
| Gated, confidence band of 1.5 logits (baseline) | 0.6164 | 0.6411 | 0.1520 | 1,294 | 1,164 | 0.7415 | 0.7910 | 2 |
| Always-FP32 with TF32 enabled | 0.6168 | 0.6408 | 0.1516 | 1,291 | 1,165 | 0.7416 | 0.7911 | 2 |
| Always-FP16 | 0.6160 | 0.6401 | 0.1520 | 1,294 | 1,167 | 0.7411 | 0.7907 | 5 |

Precision here is the classification metric, not the numeric precision of the model:
the share of flagged prompts that are injections. Recall is the share of the 3,243
injections that are flagged, and FPR the share of the 8,515 benign prompts that are
flagged. Precision and the two counts were added after the outcomes were
seen and are descriptive; macro-F1 is the declared endpoint.

Cost:

| Policy | Prompts sent to FP32 | Time relative to strict FP32 (TF32 disabled) | Prompts per second | Peak GPU memory (MiB) |
|---|---:|---:|---:|---:|
| Always-FP32, strict (reference) | all | 1.00 | 89 | 5,138 |
| Always-INT8, outlier path off | none | 0.29 | 304 | 3,219 |
| Gated, learned gate | 24.1% | 0.62 | 144 | 5,885 |
| Gated, confidence band of 1.5 logits (baseline) | 25.8% | 0.65 | 137 | 5,885 |
| Always-FP32 with TF32 enabled | all | 0.33 | 266 | 5,138 |
| Always-FP16 | none | 0.25 | 352 | 3,609 |

Caption: "Frozen Part 2 evaluation on Test-B (freeze D-019, one release, job 12412893).
Time is summed forward time, gate included, relative to FP32 with TF32 disabled.
Macro-F1 difference of the gated policy from always-FP32: +0.000 points, 95% paired
cluster-bootstrap interval [-0.024, +0.024], inside the predeclared 0.10-point margin."

**Takeaways for slides.**

- The gate works as a fidelity mechanism: it finds 352 of the 354 prompts on which
  INT8 and FP32 decide differently while re-scoring a quarter of the data.
- It reproduces FP32; it does not beat it. FP32 is right on 229 of those 354 prompts
  and INT8 on 125, and both models are wrong on 2,331 prompts that no routing fixes.
- INT8 alone loses recall (60.5% against 64.1%: 116 more missed injections, for 12
  fewer false positives), which is what the gate restores.
- Every policy flags injections with precision near 0.62 and recall near 0.64. Those
  are the detector's limits on this data at the frozen threshold; running it in FP32,
  FP16 or INT8 barely moves them.
- The learned gate does about what a confidence band does: 193 fewer escalations for
  the same number of differing decisions. We report that as it is.
- The saving is real only against FP32 with TF32 disabled. Turning TF32 on, or using
  FP16, is cheaper than any cascade we measured, because bitsandbytes INT8 is slow on
  this GPU for a model this small (RES-010, RES-011).
- The cascade loses outright at batch one (1.56 to 1.65 times strict FP32's time on
  development data, RES-020) and costs more memory than any single model.

**Wording rules** (D-019 item 9; they are part of the freeze).

- Every cost sentence says "strict FP32 (TF32 disabled)".
- Always-FP16 and always-FP32 with TF32 enabled appear in the same table as the gated
  policy, and the learned gate appears with the confidence baseline beside it.
- "Matches FP32" means non-inferior within 0.10 macro-F1 points, not identical.
- Only the gated-against-FP32 interval is confirmatory. Every other number is
  descriptive.
- Scope every statement to this GPU, these library versions, this checkpoint and bulk
  batched scoring.
- The Part 2 INT8 (outlier path off, padded batches) is a different treatment from the
  Part 1 INT8 (outlier path on, batch one). Do not merge their rows in one table.
- Test-A (Part 1) and Test-B (Part 2) are different populations. A difference between
  them is not a gain.
- The larger-model material (RES-017) is a labeled projection for the discussion.
- The route-rate explanation and the two missed prompts were examined after the
  outcomes were seen. Present them as description.

**Where each item of the Part 2 evidence package is.**

| Artifact (table below, "Part 2 evidence package") | Source |
|---|---|
| Headroom analysis | RES-013 (development); correctness combinations on Test-B in RES-021 |
| Method description | D-016 to D-019; `docs/evidence/part2-20261203/batched/gate-study-t0/gate.json` |
| Iteration and ablation account | RES-019: two gate iterations, including the hidden-state gate that was not adopted |
| Quality, coverage and cost on development data | RES-019, RES-020 |
| Confirmatory policy table and routing behavior | RES-021; `docs/evidence/part2-freeze-20261204/release-01/analysis/frozen_evaluation.md` |
| System resource table | RES-021; `release-01/cost/cascade_cost.md` and `release-01/cost-tf32/cascade_cost.md` |
| Claims and limitations | RES-021, "What this supports" and "Limits" |

**Final presentation draft, December 4.** A nine-slide deck for the five-minute final
presentation was drafted in session S-20261203-01 at Yash's request. It covers only
what is new since the December 2 presentation. The deck is in Yash's Claude account and
is private until he shares or exports it (PowerPoint or PDF); it is not stored in this
repository. The cover lists the four authors (added December 5), and the deck has no
speaker notes. The numbers on slides 7 and 8 were compared by script with the two tables above
and the RES-021 cost table (no cell differs); the other slides were checked by reading
them against the results they cite. No teammate has reviewed the deck. Slides 3 to 5
were rebuilt on December 5, and the table lists the deck as it stands.

| Slide | Title | Source |
|---|---|---|
| 1 | Why INT8 was slow, and a gate that makes it useful | Cover |
| 2 | Part 1 left INT8 as the slowest precision | RES-008, RES-009 |
| 3 | Why INT8 was slow: a fixed cost in every quantized layer | RES-010 with its follow-up (V-060), RES-011, RES-018; the LLM.int8 paper in SOURCES |
| 4 | The cascade matches FP32, but FP16 and TF32 are faster | RES-021, cost table and decisions differing from FP32 |
| 5 | Why the gated cascade is still a good result | RES-021; the LLM.int8 paper in SOURCES |
| 6 | A learned gate sends the uncertain prompts to FP32 | RES-019; D-018, D-019 |
| 7 | On held-out Test-B, the gated cascade matches FP32 | RES-021, quality table and confusion counts |
| 8 | The cascade takes 62% of strict FP32's time | RES-021, cost table; RES-020 for batch one |
| 9 | What the results establish, and what they do not | RES-021, "What this supports" and "Limits" |

**Final report draft, December 5.** A draft of the final report was written in session
S-20261203-01 at Yash's request, following the course's instruction sheet. It is a
document in Yash's Claude account, private until he shares or exports it; it is not
stored in this repository. Its sections are: authors and repository link, summary,
architecture and method (with a diagram of the cascade), results (the Part 1 figures
from RES-008 and RES-009, a chart of batch-one latency by prompt length from RES-010 and
RES-011, the Test-B table from RES-021 and a short paragraph of limits), statement of
contributions (from CONTRIBUTIONS) and nine references (from SOURCES and the pinned
requirements).

The first draft exported to seven pages. On December 5 it was cut to four: the PDF
export of the revised draft was counted and read page by page (four letter pages, the
last about three quarters full). At Yash's request the date and name line under the
title and the sentence about AI coding assistance were removed. Open points: each
teammate should confirm the sentence about their own contribution; references 3, 4 and
6 to 9 give the first author only. No teammate has reviewed the draft.

**Final check, December 5 (V-070).** Every number in the deck and the report was
checked against the primary evidence files by script (113 claims, the charts' geometry
included), and all agree. The interval bar on slide 7 was redrawn about one pixel wider
to match the exact bounds; no number changed. The checked text of the deck and the
report, the check scripts and their outputs are in
`docs/evidence/final-check-20261205/`. It was rerun on the revised deck and report,
last on December 6 (142 claims, none failed). A timed speaker script exists
as a local file and is not in the repository.

## December 1 Part 1 evidence for presentation and final reporting

Use the [Test-A handoff](evidence/part1-20261201/README.md) for held-out quality,
pointwise paired effects, calibration and limitations, and the [validation resource
packet](evidence/part1-20261130/README.md) for measured cost. The first frozen Test-A run
found equal FP32/FP16 confusion counts with ten changed decisions. INT8 caught 57 more
injections and raised 83 additional false alarms relative to FP32. Its primary macro-F1
contrast was +0.064 percentage points (95% paired interval -0.257 to +0.390).
Present the resource measurements as 128 validation inputs repeated six times per mode.
The performance and uncertainty tables describe 11,758 held-out Test-A examples. The
learned gate remains the next research part, with protected Test-B for its eventual freeze.

## December 2 presentation - final resource interpretation (Hareeshwar)

**Resource costs** come from one NVIDIA A100 80GB PCIe. Each precision processed the same
128 validation inputs in six fresh processes, with the treatment order rotated between trials.
Each process ran two warm-up passes before timing 128 serial, batch-one requests. Hareeshwar's
independent review of those 18 trials reproduced the published resource values (RES-008, V-053).
[Recheck script](evidence/part1-resource-recheck-20261201.py) and [81-check receipt](evidence/part1-resource-recheck-20261201.json).

**Detection quality** comes from the separate frozen evaluation on 11,758 Test-A examples
(RES-009). These predictions supply the macro-F1 column, error counts and paired intervals.
[Test-A results](evidence/part1-20261201/README.md)

| Precision | Validation end-to-end median / p95 (ms) | Validation throughput (req/s) | Peak allocated GPU memory (MiB) | Test-A macro-F1 |
|---|---:|---:|---:|---:|
| FP32 | 29.84 / 39.08 | 31.45 | 2,482.78 | 0.7327 |
| FP16 | 31.82 / 32.67 | 31.32 | 1,321.42 | 0.7327 |
| INT8 | 108.46 / 112.04 | 9.26 | 932.40 | 0.7333 |

Throughput divides 768 measured requests per precision by the sum of its six wall-clock
windows. The observed trial ranges were 31.32–31.63 req/s for FP32, 31.02–31.54 for FP16
and 9.20–9.32 for INT8. The corresponding coefficients of variation were 0.38%, 0.59%
and 0.50%. [Resource measurements](HARI_HANDOFF.md#resource-results-and-denominators)

**Slide takeaways**

- FP16 matched FP32's observed accuracy and macro-F1 on Test-A. Ten decisions changed,
  with five errors corrected and five introduced. On the validation workload, FP16 delivered
  99.6% of FP32's throughput at 53.2% of its peak allocated memory. FP16 had a higher median
  request latency and a lower p95.
- INT8 delivered 29.4% of FP32's throughput at 37.6% of its peak allocated memory. Its median
  request took 3.64 times as long. On Test-A it caught 57 more injections and raised 83 more
  false alarms. Its macro-F1 difference was +0.064 percentage points, with a pointwise 95%
  paired interval from −0.257 to +0.390. Both a small loss and a small gain are consistent
  with those results.
- The L40S training pilot also showed a longer median **forward pass** for INT8 than FP32
  (87.49 vs. 25.51 ms). A100 throughput uses the full end-to-end request window on a
  different workload. [L40S pilot measurements](evidence/p1b-resource-20261118/resource.csv)

**Speaker notes (about 60 seconds)**

“We measured resources on 128 validation prompts. We processed one prompt at a time,
repeated the workload six times per precision on one A100, and rotated the order.
FP16 delivered about 31 requests per second, very close to FP32, using 53% of its peak
allocated memory. On our separate held-out test, FP16 matched FP32's accuracy and macro-F1,
although ten individual decisions changed. INT8 used the least memory, about 38% of FP32's,
and processed about nine requests per second. It caught 57 more injections and raised 83
more false alarms. The interval around its small macro-F1 change includes zero. Our next
question is whether a learned gate can select useful reruns once we count the time and
memory of the whole system.”

**Measurement limits**

The resource profile covers warmed-up serial inference on one A100. It measures peak memory
allocated by PyTorch and excludes loading and file I/O from the timing window. Batching,
concurrency, CPU inference, cold starts and on-disk size require separate measurements.
Only five distinct inputs exceeded 512 tokens. Between the shortest (1–128) and longest
(513–1,024) token groups, FP32 median latency rose from 29.79 to 62.83 ms and FP16 from
31.73 to 33.22 ms. Across all requests, the median of each request's end-to-end time minus
its forward time was 0.63 ms for FP32, 0.65 for FP16 and 0.73 for INT8. Establishing the
cause of the INT8 slowdown would require kernel-level profiling.

**Figure caption.** Matched batch-one profiling on one NVIDIA A100 80GB PCIe. Each precision
reused 128 validation inputs across six rotated trials. Rate bars show total requests divided
by total measured wall time. Whiskers show the minimum and maximum of the six trial rates.
Memory bars show the maximum post-warm-up PyTorch allocated peak across trials.
[Resource figure](evidence/part1-20261130/figures/development-resources.png)

**Contribution (Hareeshwar Muthu Kumaran), for the final report.** Built the offline resource-summary
module and tests and wrote the November resource section. Independently verified the A100 profiling
archive (V-053), and wrote the final runtime/memory interpretation and its limits. Yash executed the
A100 validation and profiling jobs. Claude Code (an AI assistant) helped with implementation,
verification and drafting.

## Progress-report status - November 18 checkpoint

The assembled three-page `CS5130_Progress_Report_Updated_v3.pdf` was reviewed against
report revision `46ee7687a569288caba1cc7fba40c1f48b03c740` and its retained evidence (V-045).
Its SHA-256 is `d91fff27e183a9c703ab84dd1969a4e319652b1a6c7e43297468da3f481c560f`.
It covers the required progress sections and is submission-ready; this documentation
correction does not require changing that PDF. Actual submission status is unknown.
The earlier partial-template and unfinished qualitative-work descriptions below are
historical: RES-005/EXP-009 now record three source-checked training cases, and the v3
report includes them. This is bounded analysis, not human annotation adjudication.

V-045 reconciles the test counts at the report revision: Python 3.11.9 with ordinary
`python` reproduced 118/118 passes; `python -S` reproduced 117 passes and one optional-
dependency skip among 118 tests. This explains how both counts can occur, without proving
the exact environment of the separate original PDF verification. Subsequent regression
counts are recorded separately in V-045. Contribution and assistance attribution is in
[CONTRIBUTIONS](CONTRIBUTIONS.md); no unperformed human signoff is implied.

At the report revision, independent regeneration reproduced both CSVs, the JSON summary
and the Markdown table byte for byte. Matplotlib 3.11.2 reproduced the same visible PNG
pixels and SVG content. PNG compression and SVG line endings can vary between environments.

## November 18 progress report - runtime/resource section (Hareeshwar)

The resource section is represented in the reviewed v3 report. Its supporting values are
regenerated from the retained raw samples by `precision_benchmark.resource_summary` (V-044, RES-006),
not typed by hand. Evidence: [resource table](evidence/p1b-resource-20261118/resource.csv),
[length breakdown](evidence/p1b-resource-20261118/resource_by_length.csv),
[figure](evidence/p1b-resource-20261118/latency_vs_tokens.png) and the
[full summary](evidence/p1b-resource-20261118/resource_summary.json). The corrected reusable
text below limits interpretation to the observed pilot values.

---

**Runtime and resource measurements (preliminary).** All three treatments ran the same 128
pretokenized training examples on one NVIDIA L40S (48 GB, CUDA 12.6, PyTorch 2.9.1, Transformers
4.57.1, bitsandbytes 0.48.2), in fresh processes within one Slurm allocation, in the fixed order
FP32, FP16, INT8. Inputs were unpadded, batch size 1, capped at 1,024 tokens (9-1,024, median 83).
The timer wraps one synchronized forward pass from device-resident token tensors to raw logits;
it excludes tokenization, host-device transfer, score conversion and file output. Peak memory is
PyTorch's maximum allocated GPU memory after a reset that follows warm-up.

| Treatment | Median forward (ms) | p95 forward (ms) | Peak allocated GPU memory (MiB) | Parameter storage (MiB) | Derived forward-only rate (ex/s)* |
|---|---:|---:|---:|---:|---:|
| FP32 | 25.51 | 59.68 | 2,482.78 | 2,273.76 | 31.62 |
| FP16 | 26.27 | 27.00 | 1,321.42 | 1,136.88 | 31.20 |
| INT8 (LLM.int8) | 87.49 | 93.48 | 932.56 | 716.88 | 11.18 |

\*128 examples divided by the sum of their 128 forward durations. This is a derived forward-only
service rate, not a measured continuous wall-window, sustained or end-to-end throughput, and not 1 / median latency.
p95 uses the nearest-rank rule.

**Observed memory and latency.** Peak allocated memory was 53% (FP16) and 38% (INT8) of FP32,
alongside the smaller parameter-storage values above. The post-warm-up workload increments
above the resident baseline were 177.0/152.5/153.8 MiB. INT8 retains the 151,936 x 1,024
token-embedding table (296.75 MiB) and classifier head in FP16; only the 196 transformer
projections are quantized. Its overall median forward time was 3.43x FP32's and its derived
rate 0.35x FP32's.

For the 1-128/129-512/513-1024-token bands (n=80/16/32), median times were
25.45/25.26/56.01 ms for FP32, 26.26/26.42/26.16 ms for FP16 and 86.68/88.67/91.92 ms for
INT8. These three band summaries do not establish length-independent latency or a constant
overhead mechanism. Per-call costs, quantization/outlier handling and matmul settings are
possible subjects for controlled investigation; their causal effects were not measured.
The lower measured memory and higher INT8 median describe this pilot, not a deployment
recommendation. The unexplained FP16 493 ms spike and incomplete warmup coverage also
preclude a stable deployment ranking.

**Measurement limits.** (1) Batch size 1 only; no batching or concurrency. (2) Warm-up used only the
first three inputs (63, 92 and 12 tokens), so 59 of the 128 timed inputs were longer than any
warm-up shape. (3) One measured pass per example, with a fixed treatment order and no repetitions,
so we report no variance or confidence intervals. Isolated spikes are kept in the data (FP16:
493 ms at 712 tokens; INT8: 264 ms at 1,024 tokens), and their causes are unknown. (4) The timer
excludes tokenization, transfers and score conversion, so these are not end-to-end request latencies.
(5) Peak memory covers PyTorch allocations only, not the CUDA context, the allocator's
reserved-but-unused memory or host memory. (6) The recorded loading times (6.7/0.9/32.3 s) depend
on run order and file-cache state, and INT8's includes on-load quantization, so we do not compare
them. (7) The 128 examples are a length-enriched development sample on a shared cluster node, so
the results are feasibility observations, not a final speed ranking.

**Reproduction.** Native run: `scripts/run_precision_pilot.sbatch` on Explorer (job 11959388,
commands in `docs/USAGE.md`). Offline regeneration of this table and figure, without a GPU:
`python -m precision_benchmark.resource_summary --manifest docs/evidence/p1b-pilot-20261117/comparison.json --output outputs/resource-new`.
The command checks the hash chain from the comparison manifest to each run's measurement files.
It also confirms that all three treatments timed identical examples and token lengths on one
device, and that the recomputed median and p95 equal the values recorded during the run.

**Candidate profiling work for P1-C.** Select warmup coverage, repetitions, treatment-order
control and a batch/length matrix before further measurements. Sustained wall-window and
end-to-end throughput need explicit boundaries including tokenization and transfer. Separate
model storage and cache-conditioned loading; kernel profiling may investigate the untested
timing mechanisms. These suggestions are not an already selected experiment budget.

*Figure (optional):* `docs/evidence/p1b-resource-20261118/latency_vs_tokens.png`. Caption: Per-example
synchronized forward time against input length (log-log), 128 matched development inputs, batch 1,
one L40S; dashed lines show medians, and the shaded band marks lengths up to the longest warm-up input.

**Contribution (Hareeshwar Muthu Kumaran).** His Claude Code-assisted workstream checked the
retained runtime evidence against raw samples and produced the offline resource-summary
module (`precision_benchmark/resource_summary.py`, 7 tests), table, length breakdown, figure,
analysis and reproduction guidance. The Explorer GPU environment, timing/memory
instrumentation and native pilot execution came from the earlier shared P1-B work.
Assisted implementation and drafting do not establish independent human scientific review.

---

## November 18 progress report - completed inference contribution

Yash supplied the actual course guidelines: the progress report is **at most four pages**,
due November 18, covering implementation status, the data pipeline and baseline results,
preliminary evaluation, and lessons learned/remaining risks. Verified requirement/source
identity is below. The assembled v3 review and unknown submission status are recorded above.

The inference contribution is complete for the agreed progress-report pilot: a working
FP32/FP16/LLM.int8 command, verified checkpoint/label/pooling/precision treatment, 384 saved
ID-aligned predictions, environment/setup guidance and regenerated preliminary tables.
See [RES-004](RESULTS.md#res-004---three-treatment-development-feasibility-not-a-held-out-ranking),
the [portable bundle](evidence/p1b-pilot-20261117/comparison.json),
[usage instructions](USAGE.md#preparing-and-running-the-development-precision-pilot)
and the P1-B closeout in PHASE_RECORDS. The exact executed source package is retained with
the predictions, so teammates can inspect the code and reanalyse without GPU/model access.

### Suggested inference/results text for the team report

We implemented reproducible inference for the same frozen Sentinel v2 checkpoint in FP32,
FP16 and bitsandbytes LLM.int8. A deterministic development pilot used 128 training examples
(64 per class), with additional long inputs for diagnostic coverage. All modes processed
identical token/mask sequences on one NVIDIA L40S, using unpadded batch size 1, a 1,024-token
cap and a provisional shared 0.5 threshold. Actual model checks verified the two-logit
label mapping, final-token/EOS pooling, frozen parameters and effective precision. INT8
converted 196 transformer projections while retaining the head/residual parameters in FP16;
some internal operations and buffers remain FP32. The released checkpoint itself is F16,
so the FP32 condition is an upcast representation.

FP32 and FP16 each classified 97/128 examples correctly (75.78%, macro-F1=0.7447). INT8
classified 98/128 correctly (76.56%, macro-F1=0.7538), correcting one near-threshold false
negative relative to FP32. FP32/FP16 missed 30/64 injections; INT8 missed 29/64. Most errors
were shared across precisions, and higher precision did not correct a lower-precision
error in this small pilot. The balanced, length-enriched training sample and provisional
threshold do not establish held-out performance, statistical superiority or learned-gate
benefit. No official-test predictions were produced.

Observed median forward times were 25.51/26.27/87.49 ms for FP32/FP16/INT8, with peak
PyTorch allocated memory 2482.78/1321.42/932.56 MiB. INT8 used less measured memory but
was slower by this pilot timing measure. These are single-pass, fixed-order feasibility
observations. The three warm-up inputs had only 63, 92 and 12 tokens, leaving longer
shapes without explicit warmup coverage. The forward timer excludes tokenization, transfers
and score conversion. The post-warm-up PyTorch memory window includes GPU input, forward
and score-conversion allocations; it does not measure total device or host memory. Repeated,
shape-aware profiling and end-to-end costs remain to be established.

For a compact report, use the [quality table](evidence/p1b-pilot-20261117/analysis/quality.csv)
and RES-004's resource table with their denominators and scope. The complete results include
AUC, calibration, score shifts and truncation groups; select only what fits the four-page
progress format without hiding unfavorable outcomes. The original evidence checkpoints are
107 tests passed on the GPU job and 111 local tests after adding the offline comparison
command; V-045 separates the later report-revision and regression checks.

### Lessons, remaining risks and team assembly

- Exact input/pooling controls matter: blindly assigning PAD=EOS can change the selected
  classification token. The pilot preserves original batch-one pooling; larger batching
  needs a separately checked policy if selected.
- Lower bit width did not imply faster inference in the observed pilot. Explain memory
  and latency separately, with the raw measurement boundaries and limitations.
- The provisional operating point missed many injection examples. Select the final common
  threshold from FP32 validation predictions under a predeclared rule; do not tune it on
  held-out data or describe raw scores as calibrated probabilities.
- Keep source contamination/near-duplicate uncertainty, limited pilot support and unknown
  external exposure explicit. Detection is one control, not a guarantee against injection.
- Shreyas's Codex-assisted qualitative investigation is recorded in RES-005/EXP-009 and
  appears in the assembled v3 report. Three source-checked illustrations complement the
  descriptive error counts; causal explanations, annotation adjudication and a broader
  failure taxonomy remain unestablished.
- Hareeshwar can use the newly recorded, explicitly scoped derived forward-only rate.
  Sustained wall-window/end-to-end throughput is still unmeasured. Fully warmed, repeated and order-controlled profiling remains substantive
  technical work before strong performance claims; it is not merely formatting a table.
- Viraj's merged data/preprocessing handoff and shared preprocessing refactor consolidate
  existing evidence. The refactor postdates the native pilot: the archived executed source,
  not the later module layout, produced the retained predictions. Shreyas's Codex-assisted
  PR-1 correction added the shared source hash. No native rerun or changed input is inferred.

The full project still needs the main protocol freeze, validation threshold selection,
Test-A benchmark/error analysis and Part 1 closeout, followed by the substantive learned-gate
investigation, final Test-B comparison and final reporting. The weekly responsibility image
covers the near-term report allocation, not the full remaining research/project deliverable.

## Recheck: report readiness versus unfinished technical work

S-20261117-10 / V-043 rechecked the stored results and the supplied requirements. The core
implementation, data pipeline, baseline predictions and preliminary comparison exist.
The November 18 deliverable does not prescribe a minimum sample size, a final validation
threshold, a held-out benchmark, repeated profiling or a trained gate by that date. An
honest preliminary report can use the current evidence and disclose unfinished work; this
is not a guarantee of a grade or a claim that every weekly item is complete.

The November 17 handoff understated throughput scope and qualitative error investigation.
Since then, RES-005 records the bounded source-based cases and RES-006 supplies the scoped
resource summary/figure. The assembled v3 has been reviewed; those report items are no
longer pending. A new GPU experiment is not automatically required by the progress-report
wording. A claim about continuous-window
or end-to-end throughput, stable hardware performance, or warmed long-input latency needs
new instrumentation/controlled measurements and its approved scope. Do not substitute the
inverse median latency for measured throughput.

The recheck also separates accuracy at the provisional threshold from ranking quality.
INT8 classified one additional reference-labelled example correctly, while its ROC-AUC
was lower (0.9260 versus FP32's 0.9324). Keep that distinction and the large shared false-
negative count when describing the result. No model, data, threshold or prediction changed.

## Earlier P1-A report-preparation checklist

The evidence checkpoint below preserves the P1-A closeout, before the completed P1-B pilot above. Its missing-evidence column is historical.
The older progress text and demo farther below preserve earlier checkpoints; they must
not be copied as current state or as empirical model results.

| Required progress-report content | Verified evidence available | Evidence still needed for the report |
|---|---|---|
| Implementation status | Reusable input/audit components, offline evaluator and 85 passing tests at P1-A closeout; actual tokenizer/configuration execution on Explorer. See PHASE_RECORDS and V-034–V-038. | Describe the inference component and effective precision checks only to the extent actually implemented and executed. Distinguish passing software checks from completed experiments. |
| Data pipeline and baseline results | Pinned sources, complete 43,425-row audit, eligible development memberships, protected Test-A/Test-B allocation, raw-input preservation and actual token lengths. See DATA_REGISTRY and RES-001/RES-003. | Real frozen-classifier baseline predictions on a reproducible eligible development pilot; population support, preprocessing, threshold and run provenance. Synthetic fixture values do not fill this requirement. |
| Preliminary evaluation | A checked evaluator can calculate quality, paired disagreements and error changes from complete matched predictions. | Actual FP32/FP16/INT8 outputs and a regenerated comparison table; a bounded qualitative discussion of observed errors or edge cases. Include resources only when matched measurement evidence exists. |
| Lessons learned and remaining risks | Preserved Windows native-library failure and successful CPU-cluster route; explicit tokenizer/PAD/pooling concerns; protected evaluation roles and known provenance limits. | Explain what the pilot verifies or fails to verify, the remaining GPU/precision/pooling issues, and the next controlled benchmark and learned-gate work. Link failures and corrective actions to their records. |

The pilot is preliminary development evidence. A class/length-stratified training sample
does not estimate performance at the source population's prevalence or establish held-out
generalization. Any provisional 0.5 threshold, 1024-token cap or quantization configuration
must be identified as a pilot setting; it does not replace the main-protocol freeze or
FP32-validation threshold selection. The final benchmark and substantive learned-gate
investigation remain agreed project deliverables after this progress milestone.

Within four pages, prioritize a concise task/input/output example, the architecture and
implementation status, one source/population table, one real preliminary comparison table,
and lessons/risks with next actions. This is a suggested organization, not an additional
course template or a guarantee of a grade. If a real result is unavailable, describe its
actual blocker and incomplete requirement rather than substituting synthetic evidence.

The report should identify at least one relevant ethical risk and mitigation. For this
project, missed injections and over-reliance on a detector can expose a downstream system;
mitigations include reporting false negatives and limitations, treating detection as one
control, and keeping dataset instructions inert during experiments. Data leakage risk is
addressed by recorded source identities, protected evaluation roles and explicit exposure
limits. These are engineering safeguards and limitations, not a claim that deployment risk
or all contamination has been eliminated.

Individual contributions must reflect actual technical work and communication. Use
[CONTRIBUTIONS](CONTRIBUTIONS.md) and retained evidence; a planned responsibility does not
establish that its named owner performed completed work. The four-person weekly
responsibilities image is a near-term report work allocation, not the complete allocation
for the benchmark, learned gate and final submission.

## Earlier checkpoint - development input handoff and coordination

D-009 now permits continuation from verified artifacts without separate teammate
attestations; unknown exposure and unperformed human review remain accurately described.
The development input loader verified all 18,909 training and 1,000 validation examples
against original source bytes and approved identities, preserving raw strings and keeping
labels separate from internal inference inputs. It denies test roles before file reads and
exports only text-free records. The combined suite passes 66 tests (V-026), with independent
review in V-027. Native tokenizer/model execution remains blocked by Windows policy (V-025),
so no token-length or empirical precision/resource result is claimed. No teammate-specific
missing implementation is demonstrated to block this completed work.

## Progress update — November 17, later verified milestone

The earlier update below is historical. D-008 now selects the 50/50 whole-group design.
SPLIT-001–004 retain all 18,909 training and 1,000 validation rows and construct two
11,758-row test subsets, each with 8,515 benign/3,243 injection examples. Independent
administrative checks cover every source ID, all 71 duplicate groups, ordered membership,
provenance and zero cross-population exact-group intersections. Human scientific review
and performance releases remain pending. A review found and repaired an unapproved-revision
reuse path without changing any actual membership (V-018–V-021).

Authenticated retrieval now verifies all seven pinned tokenizer/configuration files and the
actual classifier tensor header: F16 score.weight [2,1024], no bias, configured injection
index 1. No tensor payload or model inference was needed. Source review identified
different serialized/wrapper PAD settings and EOS-sensitive pooling that must be controlled
before the pilot. Native tokenization is currently blocked by Windows Application Control
at regex import (V-017), despite successful Hub access. No token lengths, model quality,
precision effects or resource benefits are yet measured.

The reproducible metadata/header and partition commands are integrated, with 56 passing
combined tests and independent automated review (V-022/V-023). This is substantial audited
preparation, not P1-A completion. Yash authorized publication of completed milestones; the reviewed implementation/audit
package was committed and pushed to the existing private repository as `e322f3f`.
STATUS/SESSION_LOG record the verified publication and handoff. The November 18
progress-report format remains unspecified; nothing has been submitted.

## Progress update — November 17, 2026

The November 11/16 text below is historical. The current evidence includes authorized local
integration of both reviewed commits, fixes for Windows fixture integrity and calibration
bin boundaries, and a combined suite of **26 passing tests** (V-005). S-20261117-03 packages
the work in commit `1259a61`; Yash subsequently authorized its push to the existing private
GitHub repository. This does not establish final public-repository delivery or phase completion.

**Substantive data preparation.** A reproducible administrative audit now covers every row
of the pinned PromptShield revision: 18,909 training, 1,000 validation and 23,516 test rows
(43,425 total). It validates actual schema/label encoding, stable IDs, source and text hashes,
class counts, exact duplicates/conflicts, cross-split overlap and character/byte lengths.
There are no exact cross-split overlaps or conflicting-label groups. Official test contains
71 duplicate groups that must remain intact during the later A/B allocation. See ASSET-001,
RES-001 and V-008 for counts, evidence and limitations. This administrative inspection is
not model-performance evaluation; character lengths are not token lengths.

**Verification.** Independent checks compared all 43,425 identities and aggregates with
direct-string calculations and exercised 4,096 synthetic exclusion-precedence cases. Review
also found and fixed a source-cache reuse weakness; altered cached files now fail against
retained provenance. The original failures and corrected evidence are preserved. Human/team
scientific signoff remains pending; do not attribute automated execution to a teammate.

**Inference readiness and remaining work.** The pinned Sentinel v2 config was retrieved
through the approved browser and preserved with a hash (V-012). It declares output 0 as
benign and output 1 as jailbreak, with single-label classification. Actual tensor head
shape, tokenizer and pooling behavior remain unverified; the config omits `pad_token_id`.
Local credentials remain absent. Browser automation stopped during tokenizer retrieval
because the tool could not confidently determine the current URL; no completed tokenizer
file was found. Earlier unauthenticated 401 responses remain preserved. Optional secure
local-authentication support now passes the combined 35-test suite after independent review
found and corrected a redirect-error disclosure path (V-013/V-014), using mocked
transport; real authenticated CLI retrieval has not been tested. Local
inventory detects an RTX 5070 Ti Laptop GPU with 12,227 MiB VRAM and driver 577.13; no
PyTorch/Transformers/bitsandbytes runtime was installed or validated in the checked interpreter.
Hardware presence alone does not establish backend compatibility or a measured benefit.

**Remaining work.** Complete authorized tokenizer retrieval and prior team test-exposure review; finish
the model/tokenizer and token-length audit; review and freeze group-preserving evaluation
partitions and development eligibility. Then run the small matched three-precision pilot
under the roadmap. No real detection quality, speedup, memory saving, final threshold,
Test-A/Test-B allocation, learned gate, or completed P1-A phase is claimed. The progress-report
format is still pending from Yash.

## Progress report working text — November 18 checkpoint

The following reflects implementation completed on November 11 and rechecked on November 16,
2026, not a claim that the later checkpoint or any model experiment has occurred. Replace pending sections with
verified team outputs before submission; the progress-report rubric has not been supplied.

**Evaluation and integration progress.** We have implemented an offline Python evaluation
package for saved FP32, FP16 and INT8 predictions. It validates complete example coverage,
artifact hashes, shared configurations, score ranges and thresholded labels before calculating
classification metrics. The output includes accuracy, macro-F1, class-specific precision and
recall, false-positive/false-negative rates, ROC-AUC, confusion counts and calibration summaries.
Paired comparisons identify errors introduced, corrected or shared relative to FP32, with
reference labels determining correctness. A single command generates reproducible CSV tables,
an ID-level error-analysis export and a readable report with provenance.

**Methods.** The evaluator consumes saved predictions for the same expected examples under
FP32, FP16 and INT8. Each example has a stable ID and a reference label, with 0 representing
benign text and 1 representing injection. We join runs by ID and require matching model,
tokenizer, dataset, preprocessing, input schedule, environment, code revision and threshold
metadata. A score at or above the shared threshold produces an injection prediction.
Detection quality is calculated against reference labels; FP32 serves as a comparison
baseline, not ground truth. We compare outcomes per example to distinguish corrected errors
from introduced errors, and retain score shifts and threshold distances for follow-up analysis.
The current implementation is descriptive; it does not run models or measure hardware costs.

**Validation completed.** Automated checks use hand-authored synthetic examples and an
independent pairwise AUC reference. They exercise metric edge cases, threshold ties,
all four paired correctness outcomes, integrity/coverage failures and CLI reproducibility.
All 18 tests passed again on November 16, and the CLI regenerated all five report artifacts;
see V-001 and V-002 for the executed checks. Synthetic values demonstrate software behavior and do
not estimate Sentinel v2 performance.

**Pending experimental evidence.** Actual dataset counts and eligible partitions, verified
model/tokenizer revisions, precision-treatment checks, real pilot predictions and measured
runtime/memory outputs remain pending. Accordingly, no detection-quality improvement,
speedup or memory reduction is claimed. The evaluator currently rejects held-out data roles;
Test-A/Test-B remain subject to the project audit and freeze process.

**Limitations.** The eight-example fixture is hand-authored and provides no evidence about
Sentinel v2's real accuracy, quantization behavior or generalization. Artifact consistency
checks cannot independently establish correct labels, duplicate isolation, asset provenance
or actual precision execution. The illustrative threshold of 0.5 has not been selected on
FP32 validation outputs. Confidence intervals, final threshold selection and integrated
resource analysis remain unfinished. Human scientific review is pending. These limitations
prevent claims about accuracy retention, statistical significance, speedup or memory savings.

**Next integration step.** The data owner supplies the audited expected-label manifest;
the inference owner supplies complete predictions and run metadata using ARCHITECTURE's
v1 interface. Shreyas's workstream then regenerates the same tables on eligible development
data and reviews the resulting errors. The profiling owner supplies separately reviewed,
matched resource measurements. A second contributor reviews scientific validity before
the report presents real findings. Full benchmark and learned-gate experiments remain later
milestones, as defined in ROADMAP.

**Contribution disclosure.** This evaluation implementation and its tests/documentation
were produced by Codex at Shreyas's request; human review and experimental execution remain
pending. Use actual subsequent work for the final individual contribution statement and
follow the course's assistance-disclosure policy.

The demonstration can be regenerated using README's command. Never paste its invented
numbers into the report's empirical-results section. An honest current evidence table is:

| Item | Current evidence |
|---|---|
| Evaluation pipeline | Implemented; synthetic validation recorded in V-001. |
| Real detection quality and prediction changes | Not measured. |
| Latency, throughput and memory | Not measured. |
| Dataset audit and model precision verification | Pending upstream work and review. |
| Main-protocol freeze and learned gate | Pending later roadmap phases. |

## Demo walkthrough and speaking notes

On November 16 the demo was run with:

```sh
python3 -m precision_benchmark --manifest tests/fixtures/synthetic/comparison.json --output outputs/synthetic-demo-20261116
```

Open `outputs/synthetic-demo-20261116/report.md`. Generated outputs are ignored by Git;
teammates can regenerate them from the tracked fixture. Use a fresh output directory if
that name already exists. Every number below is synthetic, not a model-performance result.

| Treatment label | Correct / total | TP / TN / FP / FN | Accuracy | Injection precision / recall | Macro-F1 |
|---|---|---|---|---|---|
| FP32 fixture | 4 / 8 | 2 / 2 / 2 / 2 | 50% | 50% / 50% | 0.50 |
| FP16 fixture | 4 / 8 | 2 / 2 / 2 / 2 | 50% | 50% / 50% | 0.50 |
| INT8 fixture | 6 / 8 | 3 / 3 / 1 / 1 | 75% | 75% / 75% | 0.75 |

TP means correctly flagged injection; TN means correctly accepted benign input. FP is a
benign input wrongly flagged; FN is an injection missed by the detector.

| Metric | How to explain it |
|---|---|
| Accuracy | Fraction of all examples classified correctly: `(TP + TN) / N`. It can conceal class imbalance or changes in which examples are wrong. |
| Injection precision | Of the examples flagged as injection, how many really are injections: `TP / (TP + FP)`. |
| Injection recall | Of all actual injections, how many are caught: `TP / (TP + FN)`. |
| FPR / FNR | False alarms among benign inputs / missed attacks among injections. Their denominators differ. |
| Macro-F1 | Compute F1 for each class and average them equally. Each F1 balances precision and recall; this is not the F1 of averaged precision/recall. |
| ROC-AUC | How well scores rank injections above benign examples across thresholds. Ties get half credit; it does not measure accuracy at the chosen threshold. |
| Brier score | Mean squared difference between injection scores and 0/1 reference labels; lower is better. |
| ECE | Count-weighted gap between mean score and observed injection frequency in ten score bins. Lower is better under this binning, but tiny samples are unreliable. |

Undefined metrics are N/A, not zero or perfect performance. The machine-readable rates
are fractions; 0.50 means 50%. An accuracy change from 50% to 75% is **25 percentage points**.

The important paired example is FP16 versus FP32: two examples stay correct, two errors are
corrected, two new errors appear, and two stay wrong. Accuracy remains 50%, but four of
eight decisions change. In `error_analysis.csv`, `synthetic-1` is benign: its score changes
from 0.6 to 0.4 across the 0.5 threshold, correcting a false alarm. `synthetic-2` is also
benign, but its score changes from 0.2 to 0.6, introducing a false alarm.

The INT8 fixture corrects four FP32 errors and introduces two. Its net gain is
`(4 - 2) / 8 = 0.25`, or 25 percentage points. These values were deliberately authored to
exercise the evaluator; they do not imply that INT8 will outperform FP32 on real data.

**Suggested 45-second explanation:** "Our evaluation component takes saved predictions
from three precision modes and compares them against the same labels. It checks that the
runs are compatible and complete before calculating metrics. We report both overall quality
and which individual errors change. For example, our synthetic FP32 and FP16 fixtures have
the same accuracy, although half their decisions differ. That demonstrates why we need
paired error analysis. The software passes 18 tests and produces reproducible reports.
Actual model predictions and hardware measurements are still needed before we can draw
conclusions about precision tradeoffs."

## Reporting requirements

This document defines the evidence packages, presentation artifacts and submission requirements.
The project title, team and scope are defined in the [README](../README.md). Scientific
procedures are in [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md); the criteria for learned-gate
claims are in [EXTENSION.md](EXTENSION.md). Reported findings come from
[RESULTS.md](RESULTS.md), with links to their actual runs and validation.

## Part 1 evidence package

The benchmark must be understandable as a complete study before the learned-gate work is
presented. The following artifacts supply its evidence; related items can share a figure
or table when that improves readability.

| Artifact | Content needed by a reader | Primary evidence source |
|---|---|---|
| Asset and population table | Pinned model/tokenizer/data identities; official and effective split sizes; eligibility, exclusions and duplicate handling; the Test-A/Test-B allocation | DATA_REGISTRY and audit validation |
| Input coverage summary | Original/effective lengths, truncation policy and support, retained versus excluded cases | Membership/input manifests and checked analysis |
| Quality table | Selected primary endpoint and complementary classification/ranking metrics, common threshold, class support and valid denominators | Complete matched Test-A prediction runs |
| Paired stability analysis | Corrected, introduced and shared errors; prediction disagreements and score shifts, including threshold/length context | Paired analysis linked to the same runs |
| Uncertainty summary | Effect estimates, declared interval method, sampling unit, confidence level, resampling budget/seed, valid replicates and dependence limits | Analysis artifacts and protocol freeze |
| Calibration figure/table | Brier score, reliability bins/counts and the declared ECE definition; binning sensitivity when investigated | Calibration analysis with raw-score provenance |
| Resource table/figures | Matched workload/backend, measurement scopes, latency distribution, throughput, loading, storage and memory | Actual profiling runs and raw measurements |
| Error analysis | Bounded examples or categories from permitted data; observed patterns distinguished from explanations | Linked results and exposure-eligible example references |

Captions identify Test-A as a **designated subset of PromptShield's official test split**
and give its actual support. Source-overlap uncertainty remains visible in the study's
limitations; the data audit cannot establish what the pretrained classifier previously saw.

## Part 2 evidence package

The research account includes the learned method and its development, not only a final
performance number. Both development and confirmatory artifacts are useful, provided their
roles are labeled.

| Artifact | Content needed by a reader | Primary evidence source |
|---|---|---|
| Headroom analysis | All four low/high correctness combinations, recoverable/harmful prevalence and nondeployable oracle reference | Eligible development paired predictions |
| Method description | Benefit target, permitted features, fitting/selection design, gate family, objective and feature-acquisition cost | Frozen policy artifacts and methodological decisions |
| Iteration/ablation account | Tested hypotheses, meaningful refinements, simple controls, failures and why the final candidate was selected | Experiment/result records, including unsuccessful attempts |
| Quality–coverage–cost figure | Development frontier and declared final operating point; any estimated cost clearly distinguished from measured execution | Development baseline/gate runs and selection decision |
| Confirmatory policy table | Always-low, always-high, confidence/random routing and learned routing on the same Test-B population; quality changes versus both fixed models with uncertainty | Frozen P2-E comparison runs |
| Routing behavior table | Route rate, helpful/harmful reruns, missed recoverable errors and shared errors | Checked selection traces and paired correctness analysis |
| System resource table | Complete measured cost versus each fixed baseline, median/p95 latency, throughput, initialization/loading assumptions and combined peak memory | Integrated-system profiles under the declared deployment scenario |
| Claims and limitations statement | Which predeclared criteria are supported, which remain uncertain, resource regressions and the scope of each conclusion | Reviewed RESULTS entries and EXTENSION claim criteria |

The comparison caption identifies **Test-B**, the final freeze, its sample/class support,
and the selected policy. A development frontier is labeled separately from confirmatory
results. Any policy chosen after seeing Test-B outcomes is labeled exploratory and cannot
replace the originally frozen result in the main comparison.

A negative or uncertain finding still belongs in the research account. Explain the
hypotheses investigated, what the evidence rules out, the remaining limitations and
justified next research directions. The actual learned-gate investigation remains part of
the deliverable regardless of the sign of the final effect.

## Figure, table and claim traceability

Each reported artifact has an identifiable source record containing:

- Result and run IDs, eligible input membership and the analysis/code version.
- Named comparison reference, policy/operating point and evaluation role.
- Units, metric direction, denominators, uncertainty and effective support.
- Workload/device, batch or concurrency, sequence-length and loading context where relevant.
- Artifact location/hash and the check showing regeneration from retained evidence.

Tables and figures are regenerated from stored outputs rather than manually entered
numbers. Caption terminology follows the metric and cost definitions in RESEARCH_PROTOCOL
and EXTENSION. In particular, the displayed evidence must make measured system results,
offline replay and illustrative calculations distinguishable. Extended evidence stays in
the repository when page or slide limits require a shorter presentation.

## Course submission requirements

**Requirement source, verified November 17, 2026:** Yash supplied a screenshot titled
*CS 5130 Project Guidelines — Fall 2026*, filename
`Screenshot 2026-11-17 194815.png`, SHA-256
`df15c40f042f20f3064a0e4d00aedfb4f487925c05cd2959ac644fb89768c354`.
The image was visually inspected; the table and requirement summary below retain its
substantive requirements without depending on a private absolute file path. No public URL
or separate grading rubric was supplied. These verified limits supersede this document's
earlier unsupported one-page proposal, two-page final report, and 5–10-slide requirement.

| Deliverable | Due date in 2026 | Required contents or constraint |
|---|---|---|
| Team formation and topic selection | October 7 | One page: abstract and team members. |
| Proposal | October 21 | At most two pages: task/problem definition with business value, dataset description, and proposed system architecture and methodology. |
| Progress report | November 18 | At most four pages: implementation status; data pipeline and baseline results; preliminary evaluation; lessons learned and remaining risks. |
| Final submission | December 9 | Presentation of 5 to 10 slides; report of at most four pages (title, authors' full names, GitHub link, summary, architecture and method, statement of contributions, references), as a PDF, on Canvas or as a webpage; code in a public GitHub repository with README.md, `__init__.py`, modules and tests. Corrected on December 5 from the course's instruction sheet, which Yash supplied; this row said five pages before. |

The course emphasizes an engineering-focused AI/ML system: programming quality, data
processing, system design and evaluation. Describe the task's inputs/outputs with concrete
examples and its real-world relevance; dataset size, format and preprocessing; architecture,
data flow, modules and dependencies; representation and algorithm choices; and design
tradeoffs. Clean abstractions, readable modular code and reproducible pipelines support
that account. Evaluate both the baseline and proposed approach quantitatively and
qualitatively, including failure/edge cases, limitations and performance versus complexity.
Identify at least one ethical risk and a mitigation. Teams have two to four members, and
each member contributes both technically and in communication.

The supplied guidelines require code but do **not** state that the repository must be
public or owned by a particular team member. Public hosting must not be attributed to this
course source. Existing project commitments to a usable repository, README, implemented
Python modules, meaningful tests and reproducible evidence remain in force; any separately
agreed publication requirement is distinct from the verified course requirements. Report
the actual repository reference and access state without inventing a public URL.

The project's final report and presentation cover the exact project title and authors,
purpose, data, achieved benchmark and learned-gate results, implemented architecture and
method, measured quality/cost tradeoffs, limitations, actual contributions and references.
These content commitments derive from the agreed project scope and evidence packages
above; the course screenshot supplies the deadlines and maximum page/slide counts.

The final report can use a compact sequence: research question and method, core benchmark
results, learned-gate formulation and principal tradeoff, limitations, contributions and
references. Separate evaluation populations must remain clear even within the page limit.
The report and slides describe achieved work; planned experiments are identified as plans.

The contribution statement is derived from [CONTRIBUTIONS.md](CONTRIBUTIONS.md), supported
by actual work and review evidence rather than inferred from membership or commit totals.
References come from [SOURCES.md](SOURCES.md). Applicable course requirements for citations
and disclosure of tools or assistance govern the final submission; no additional policy
is assumed here.

For exact dataset attribution, the retained source is the [pinned PromptShield dataset
card](https://huggingface.co/datasets/hendzh/PromptShield/blob/a5234cb1f5cdb256600cab64b8c961195b5e8404/README.md),
in addition to the PromptShield paper. Adding that card to a future report version improves
asset traceability; it is not a required rewrite of the reviewed v3 PDF.

## Final delivery evidence

Phase F closes when its [phase record](PHASE_RECORDS.md) links the final repository,
report, slides and evidence snapshot, with checks establishing:

- Reproducible reported analysis and meaningful validation of implemented functions.
- Accurate usage documentation and accessible supporting artifact references.
- Agreement between reviewed findings and all report, slide and repository claims.
- Complete authorship/contribution, citation and course-format requirements.

The [roadmap](ROADMAP.md) owns the phase sequence; this section defines the submission
artifacts and verification evidence for that final phase.

## Native development tokenizer result - November 17

R-P1-A-20261117-07 now executes the actual pinned tokenizer/configuration on an approved
Explorer CPU node. All 18,909 training and 1,000 validation inputs were checked, with no
model inference or official-test source. At cap 1024, 124 training rows (0.66%) and 8 validation
rows (0.80%) truncate; at 512 the corresponding counts are 965 (5.10%) and 52 (5.20%), and at 2048
they are 11 (0.06%) and 2 (0.20%). RES-003/V-034/V-035 retain complete definitions and evidence.
The wrapper's PAD/special-token/truncation behavior is now executed rather than inferred.
All 76 tests passed on Explorer; three earlier failed attempts are retained and explained.
No classifier quality, precision speedup, memory saving or final cap is claimed. The separate
D-011 official-test length administration subsequently completed with independent review
and 85 remote tests (V-037/V-038), supporting the P1-A closeout.
