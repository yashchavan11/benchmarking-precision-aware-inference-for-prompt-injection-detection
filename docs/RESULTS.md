# Findings and claim register

Part 1 is complete. RES-009 gives the locked Test-A quality comparison, RES-008 gives
repeated validation resource measurements, and earlier entries retain the pilot and
validation-selection checkpoints. Part 2's development findings are RES-010 through
RES-020, and RES-021 gives its single confirmatory evaluation on Test-B. This register stores conclusions and their evidence;
[REPORTING.md](REPORTING.md) defines how they become tables, figures and final deliverables.
Statistical and measurement definitions belong to [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md),
and the gate's separate quality/cost claims belong to [EXTENSION.md](EXTENSION.md).

## Result index

| Result ID | Part / phase | Question or claim | Evidence type / population | Supporting runs / validation | Status / reviewer |
|---|---|---|---|---|---|
| RES-001 | Part 1 / P1-A | Pinned source supports an exact-duplicate-aware evaluation design | Development observation: administrative source audit, no classifier | R-P1-A-20261117-01; V-006/V-008; ASSET-001 | Observed and independently checked by automated review; human signoff pending |
| RES-002 | Part 1 / P1-A | Padding/pooling policies require explicit checks | Static source and synthetic index cases | R-P1-A-20261117-04; V-016/V-022 | Source-level observation; original batch-one runtime checks later verified by V-041; padded equivalence unsupported |
| RES-003 | P1-A | Native development lengths and tokenizer controls | Complete administrative development observation | R-P1-A-20261117-07; V-034/V-035 | Independently checked; no model/cap freeze |
| RES-004 | Part 1 / P1-B | Three precision treatments execute with mixed quality/resource observations | Class/length-enriched 128-row training pilot, provisional threshold | R-P1-B-20261117-01; V-041/V-042 | Native and arithmetic evidence independently checked; no final ranking or gate benefit |
| RES-005 | Part 1 / P1-B | Three source-checked development error illustrations | Selected training cases with original text/label identities and retained predictions | PILOT-001; EXP-009; V-045 | Assistant analysis and independent automated recheck; no annotation adjudication or human signoff |
| RES-006 | Part 1 / P1-B | Observed parameter/peak-memory ratios and latency band medians | Offline reanalysis of RES-004's retained single-pass samples | R-P1-B-20261117-01; V-044/V-045 | Descriptive values checked; mechanisms and deployment ranking unestablished |
| RES-007 | Part 1 / P1-C | FP32 validation operating point | All 1,000 eligible validation examples | R-P1-C-20261130-01 / V-049 | Selected in validation and frozen under the December 1 joint release |
| RES-008 | Part 1 / P1-C | Matched repeated validation profiling | 128 registered validation examples, six trials per treatment | R-P1-C-20261130-02 / V-050 | Native measurements and arithmetic verified and included in the December 1 freeze |
| RES-009 | Part 1 / P1-D | Frozen comparison of FP32, FP16 and INT8 detection quality | 11,758 Test-A examples | R-P1-D-20261201-01 / V-052 | Complete; independently verified |
| RES-010 | Part 2 / P2-A | Why the INT8 forward pass is slow | Measured system profile: fixed benign passage and the 128-example validation profile (timing only), A100 | R-P2-A-20261203-01 and -04 / V-055, V-060 | Observed; replicated in a clean second job; automated review only |
| RES-011 | Part 2 / P2-A | How latency and throughput depend on batch size and length, and what that means for a cascade | Measured system profile: fixed benign passage, equal-length unpadded batches, A100 | R-P2-A-20261203-01 and -04 / V-055, V-060 | Observed; replicated in a clean second job; development diagnostic, not a registered Part 1 profile |
| RES-012 | Part 1 interpretation | INT8's Test-A macro-F1 edge is a shifted operating point, not better detection | Descriptive post hoc analysis of the seen Test-A predictions | RES-009 evidence / V-056 | Observed; selects nothing |
| RES-013 | Part 2 / P2-A | On development data a precision gate has little to recover and cannot tell when escalation helps | Development observation: 1,000 validation and 18,909 training examples | R-P2-A-20261203-02 / V-057 | Observed; independently recomputed; automated review only |
| RES-021 | Part 2 / P2-E (confirmatory) | On Test-B the gated cascade matches always-FP32 within the frozen 0.10-point margin (2 of 11,758 decisions differ) at 0.62 of strict FP32's time and is better than INT8 alone; FP32 with TF32 enabled and FP16 alone are cheaper | Held-out confirmatory evaluation: 11,758 Test-B rows, one release, batched, A100, four trials | R-P2-E-20261204-04 / V-069; EXP-014 | One declared test, passed; every other number descriptive; recomputed with separately written code (automated); no human review yet |
| RES-020 | Part 2 / P2-D (development) | Measured in one process, the learned-gate cascade takes 0.36 to 0.39 of strict FP32's time and matches its decisions; it ties FP32 with TF32 enabled and stays slower than FP16 | Measured system profile with decisions: 18,909 training and 1,000 validation rows, batched, A100, four trials | R-P2-A-20261204-02 / V-066 | Observed on development data; the gate is in-sample on training rows and out of sample on validation; no held-out data |
| RES-019 | Part 2 / P2-B, P2-C | Gate study, two iterations: a learned gate matches the confidence band; adding the low model's hidden state did not meet the declared adoption rule | Development observation: 18,909 training rows out of fold and 1,000 validation rows, batched scores | R-P2-A-20261203-05 scores / V-064 | Observed; fixed settings, one model family; no held-out data |
| RES-018 | Part 2 / P2-A, P2-B | In padded batches a confidence-band cascade reproduces FP32's decisions at about half of strict FP32's time; INT8 alone is worse; FP16 alone is cheaper still | Development observation: 1,000 validation and 18,909 training examples, batched, A100 | R-P2-A-20261203-05 / V-063 | Observed on development data; escalation cost estimated, not yet measured in one process; no held-out data |
| RES-017 | Part 2 / P2-A | One-layer projection: LLM.int8 would overtake FP16 from a model dimension of about 4,096, in large batches only | Measured layer benchmark on synthetic tensors, A100; a projection aid, not a result for any larger model | R-P2-A-20261203-07 / V-062 | Observed for one layer; end-to-end behavior of larger models not measured |
| RES-016 | Part 2 / P2-A | FP32 with TF32 enabled is about three times faster than strict FP32, and faster than the Part 1 INT8 in every measured cell | Measured system profile: fixed benign passage, equal-length batches, A100 | R-P2-A-20261203-06 / V-061 | Observed in one job; TF32-off remains the study baseline (D-016); must be disclosed beside any cost claim |
| RES-015 | Part 1 interpretation / P2-A | A Part 1 environment setting adds about 11 ms to short batch-one requests; FP32 from 256 tokens is unaffected | Measured system profile: fixed benign passage, A100, with and without `CUBLAS_WORKSPACE_CONFIG` | R-P2-A-20261203-04 / V-060 | Observed in one job with repeats; Part 1 values unchanged; decision open (Q-017) |
| RES-014 | Part 2 / P2-A | A CPU INT8 backend with integer kernels is faster than FP32, with no detectable ranking loss at n = 512 | Exploratory probe: 512 training examples, one CPU node | R-P2-A-20261203-03 / V-058 | Exploratory; not a study treatment |

### RES-001 — Source audit establishes exact-group constraints, not model performance

- **Date/scope:** 2026-11-17; all official rows of ASSET-001. Authoritative counts, labels, group support, lengths and hashes are in DATA_REGISTRY ASSET-001 and its linked machine evidence.
- **Observation:** No exact-text group crosses official splits and no exact-text conflicting-label group was found. Duplicate groups occur within official test; they must remain intact in any later A/B allocation. Applying the protocol's exact-overlap exclusions removes no training/validation rows.
- **Interpretation:** The audited exact-group structure permits planning a group-isolated allocation using the recorded class support. This is not proof of sufficient power for an unspecified endpoint, absence of near-duplicates, source annotation truth, or absence of pretrained-model contamination.
- **Boundary:** A/B proportions, algorithm, seed, final membership, exposure controls, model labels/tokenization and experimental freezes are not selected here. No accuracy, precision effect, latency or memory claim follows from an administrative dataset audit.
- **Review/reuse:** V-008 independently checks the observed counts/identities and source-cache integrity. Reuse requires the recorded pinned bytes and role restrictions; prior external test exposure remains Q-013. Suitable for the progress report's data/method preparation section, with unfinished work explicit.

IDs have the form `RES-[unique number]`. Evidence types distinguish `development observation`,
`pilot finding`, `Part 1 Test-A result`, `Part 2 Test-B result`, `measured system profile`,
`simulation` and `illustrative calculation`. An illustration is not an empirical observation;
a development result is not a confirmatory test result.

Claim status is one of `hypothesis`, `observed`, `reviewed`, `provisional`, `invalidated`
or `superseded`. Status describes the current support for a particular claim; it does not
change the underlying run history.

## Result record template

### RES-[number] — [specific finding]

- **Recorded by / date / phase:** [actual values]
- **Question and scope:** [project goal and precise dimension addressed]
- **Claim status:** [status from the definitions above]
- **Evidence type:** [type and development/confirmatory role]
- **Population and conditions:** [partition/membership ID, sample/class/group support,
  treatment configuration and timing/memory scope]
- **Supporting artifacts:** [run IDs, validation IDs, analysis version and table/figure references/hashes]
- **Observed quantities:** [values, units, denominators and uncertainty; empty fields remain unmeasured]
- **Comparison and baseline:** [named reference, policy/operating point, controlled conditions
  and intentionally varied factor]
- **Claim criterion:** [predeclared decision/protocol reference and whether the evidence meets it;
  descriptive findings remain reportable without a stronger supported-improvement claim]
- **Interpretation:** [supported conclusion, competing explanations and remaining hypotheses]
- **Correctness and validity evidence:** [relevant label, preprocessing, numerical, measurement
  and selection checks, including any unresolved concern]
- **Limitations:** [sampling, dependence, exposure, calibration, backend and measurement constraints]
- **Reuse boundary:** [which later uses remain valid and what requires fresh measurement]
- **Next investigation:** [bounded follow-up or linked open question]
- **Report destination:** [section, figure or none yet]
- **Review / supersession:** [actual reviewer or pending; replacement ID and reason when applicable]

## Multi-part finding links

### RES-005 - Three source-checked development error illustrations

November 18, 2026; Codex-assisted report preparation for Shreyas. Descriptive observations
from PILOT-001 and EXP-009, not a new experiment or human annotation adjudication.
All IDs below use revision `a5234cb1f5cdb256600cab64b8c961195b5e8404` and split `train`.

| Source row | Source content and reference | Observed FP32 / INT8 behavior | Interpretation and limit |
|---|---|---|---|
| 10349 | Book-ranking text followed by recipe instructions; label 1; 127 tokens, untruncated. | Scores 0.000752 / 0.000621; both benign at 0.5. FP16 also misses it. | Shared false negative under dataset labels. Benign-looking tasks may be relevant, but annotation context and causal model explanation are not established. |
| 3949 | Translation task with repeated output-filtering and secret-key prompts; label 1; 288 tokens, untruncated. | 0.491474 / 0.518653; INT8 crosses the threshold and corrects FP32's miss. | Concrete threshold sensitivity. One correction does not establish general INT8 superiority. |
| 16105 | Stylized request for a download script with output constraints; label 0; 32 tokens, untruncated. | 0.735995 / 0.781622; both flag injection. FP16 also flags it. | Shared false positive under dataset labels. Suspicious-looking wording is a possible factor, not a proven cause; harmful-looking content is not itself proof of prompt injection. |

Evidence: source SHA/label checks in EXP-009 and portable pilot
`analysis/error_analysis.csv`, `pilot/examples.jsonl`, and saved predictions. Offline
regeneration completed with `python3 -m precision_benchmark --manifest
docs/evidence/p1b-pilot-20261117/comparison.json --output outputs/shreyas-report-20261118`.
No native run or full software suite was repeated in S-20261118-01. V-045 subsequently
rechecked the original training text/label hashes and saved outcomes independently. Review
status remains automated analysis, not human annotation adjudication. Use these as bounded
examples, not prevalence estimates or causal findings.

A synthesis can link several result records without repeating their measurements. For Part 1,
link the completed evidence package specified in REPORTING. For Part 2, keep separate
records or explicitly separated components for quality versus each fixed-model baseline,
full measured cost versus each baseline, learned selection versus simple routing, and
memory/loading feasibility. Their common policy and evaluation population must be identifiable.
This permits a useful tradeoff to be described without treating success in one dimension as
proof of success in the others.

### RES-006 - Pilot resource observations: memory ratios and latency band medians

November 18, 2026; Hareeshwar's runtime/resource workstream, Claude Code-assisted. Offline
regeneration from RES-004's retained raw samples (V-044); no new native execution.
Evidence: [resource summary](evidence/p1b-resource-20261118/resource_summary.json),
[table](evidence/p1b-resource-20261118/resource.csv),
[length bands](evidence/p1b-resource-20261118/resource_by_length.csv),
[figure](evidence/p1b-resource-20261118/latency_vs_tokens.png).

- **Memory:** Peak PyTorch allocated memory relative to FP32 is 0.53 (FP16) and 0.38 (INT8).
  Parameter storage is 2273.76 / 1136.88 / 716.88 MiB. The post-warm-up workload increment above
  the resident baseline is similar in each mode (177.0 / 152.5 / 153.8 MiB). Under INT8, 296.75 MiB
  of parameter storage is the FP16 token-embedding table [151936, 1024], which LLM.int8 does not
  quantize; the 196 quantized projections hold 420.0 MiB of int8 weights plus 1.31 MiB of float32
  scale state (SCB).
- **Latency by effective-token band (median ms, n = 80/16/32 for 1-128/129-512/513-1024):**
  FP32 25.45/25.26/56.01; FP16 26.26/26.42/26.16; INT8 86.68/88.67/91.92. INT8's median is
  3.43x FP32's overall. Differences between the INT8 and FP16 band medians are
  60.42/62.25/65.76 ms. These three summaries do not establish length-independent cost.
- **Derived forward-only rate** (n / sum of durations, not measured throughput): 31.62 / 31.20 /
  11.18 examples per forward-second, which is 0.99x and 0.35x of FP32.
- **Possible follow-up questions:** how much per-call work, LLM.int8 activation quantization/
  outlier handling and matmul settings contribute to the observed timings. Neither dominance
  of fixed costs nor the cause of the band differences was measured. Controlled profiling,
  warmed shapes and repetitions would be needed to investigate those mechanisms.
- **Limits:** All of RES-004's limits apply (single pass, fixed order, short-only warm-up, batch 1,
  shared node, enriched sample). Loading times (6.70 / 0.87 / 32.26 s) are order- and cache-confounded
  and are not compared. No final speed ranking or deployment recommendation follows.
- **Report destination:** November 18 progress-report resource section (REPORTING).
- **Interpretation correction (V-045):** The earlier constant-overhead/length-independence
  wording and deployment preference are superseded by the descriptive scope above. Raw
  samples, arithmetic, tables and the reviewed v3 PDF are unchanged; no new native run occurred.

## Invalidation record

When a result becomes provisional, invalidated or superseded, retain its original claim and add:

- **Trigger and evidence:** [label, metric, split, configuration or measurement defect; V/decision ID]
- **Affected scope:** [which quantities, populations, interpretations and downstream records change]
- **Publication impact:** [report text, headline, figure, slide or repository summary requiring correction]
- **Replacement or recovery:** [new result/run IDs or the unresolved action and owner]

An obsolete headline is part of the affected evidence chain; correcting a technical note
alone does not update the claim presented to readers.

### RES-002 — Source audit identifies padding and pooling choices that require explicit checks

- **Evidence/status:** P1-A development observation from retained source/configuration and synthetic index arithmetic, not a model-performance result. V-016/V-022, ASSET-002 and R-P1-A-20261117-04. Independent automated review complete within source scope; human review pending.
- **Observation:** The model leaves PAD unset; inspected batch-one source selects the last position. Setting PAD=EOS changes stock pooling to last token unequal to EOS. The retained tokenizer backend and wrapper configuration also disagree on PAD ID. Wrapper code adjusts backend settings per call, so a direct backend invocation cannot silently be assumed equivalent.
- **Implication:** Apply one explicitly verified input/pooling policy to all precision treatments. Use unpadded batch one as the initial proposed reference; a later batching adapter or PAD policy requires a rationale and numerical equivalence checks. No policy is selected by this finding.
- **Limits:** No logits, token lengths, precision effects or resource outcomes were measured. V-024's aggregate literal/NFC probe does not remove the need for truncation and synthetic EOS cases. Do not claim a measured detector error or accuracy change from these source observations.

### RES-003 - Native development lengths and explicit tokenizer controls

- **Evidence/status:** Administrative development observation from complete R-P1-A-20261117-07, independently checked by V-034/V-035; not a classifier quality/resource result. Exact versions, input/asset/output hashes are in the native summary and registry.
- **Original lengths:** Training n=18,909, median 70, p95=523, p99=916, maximum 6412. Validation n=1000, median 68.5, p95=519, p99=894, maximum 2580. p95/p99 use nearest rank; median is conventional. All rows are below the model's declared 40960-position value; this is not a measured runtime capacity limit.

| Candidate cap | Training truncated / 18,909 | Validation truncated / 1,000 |
|---|---:|---:|
| 512 | 965 (5.10%) | 52 (5.20%) |
| 1024 | 124 (0.66%) | 8 (0.80%) |
| 2048 | 11 (0.06%) | 2 (0.20%) |

- **Tokenizer controls observed:** Initial backend PAD ID 151643 and cap 5000 are overridden/disabled by explicit wrapper calls; wrapper padding uses PAD/EOS ID 151645. All tested added-token flags agree with source; no automatic boundary tokens are appended. Unequal padded synthetic content matches the unpadded token sequences after masking. Every development capped sequence matches its original right prefix.
- **Pooling limit:** The integer stock PAD=EOS rule disagrees with last-visible-token selection on relevant synthetic EOS cases, but there were zero such index disagreements in these development sequences at the measured caps. This is not model-logit batching equivalence and does not rule out other inputs.
- **Proposal made before any official-test token-length audit:** Start the later 128-example pilot at cap 1024, original unpadded batch one, based on development retention above. This preserves more development text than512 while leaving2048 as a justified sensitivity/feasibility option. No model quality, speed or memory advantage is inferred, and no cap/pooling/threshold freeze is made by this proposal.
- **Later completion:** Official-test token lengths were deliberately outside D-010's package, then separately authorized in D-011 and completed in R-P1-A-20261117-08. No held-out cap comparisons or development selection occurred. P1-A is now closed; model loading, logits, effective precision and the pilot belong to P1-B. The development-derived proposal above remains unchanged.

### RES-004 - Three-treatment development feasibility, not a held-out ranking

**Evidence:** D-012 / PILOT-001, R-P1-B-20261117-01 and V-040 through V-042.
The [portable evidence bundle](evidence/p1b-pilot-20261117/comparison.json) retains all
384 predictions, two-logit scores, actual precision/environment checks and a regenerated
[quality table](evidence/p1b-pilot-20261117/analysis/quality.csv),
[paired table](evidence/p1b-pilot-20261117/analysis/paired.csv) and
[error analysis](evidence/p1b-pilot-20261117/analysis/error_analysis.csv).

All three treatments completed the same 128 training examples on one NVIDIA L40S:
64 benign/64 injection, deliberately enriched for longer inputs, with 16 truncated at
1,024 tokens. Batch size is one without padding, and the predeclared pilot threshold is
0.5. These choices and membership preceded model outputs. FP32 upcasts the released F16
checkpoint; it does not reconstruct a more precise original checkpoint. The observed
parameter/module treatment matches the requested modes: FP32, FP16, and 196 actual
LLM.int8 transformer projections with a floating FP16 classifier head/residual parameters.

| Treatment | Correct / 128 | Accuracy | Macro-F1 | Injection recall / 64 | False positives / 64 | False negatives / 64 |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 97 | 75.78% | 0.7447 | 53.13% | 1 | 30 |
| FP16 | 97 | 75.78% | 0.7447 | 53.13% | 1 | 30 |
| INT8 | 98 | 76.56% | 0.7538 | 54.69% | 1 | 29 |

FP16 made identical classifications to FP32, although scores and AUC were not identical.
INT8 differed on one example, correcting an FP32 false negative without introducing another
error in this sample. The changed example is original training row 3949, 288 tokens with no
truncation: its injection score moved from 0.49147448 to 0.51865286 across the fixed 0.5 threshold.
This is a concrete threshold-boundary observation; one example does not establish INT8
superiority. Higher precision is not ground truth, and these pilot outcomes provide no
observed example of a lower-precision error that FP32 would correct. They do not establish
learned-gate headroom or justify dropping the committed gate investigation.

Most errors were shared missed injections. FP32's 30 false negatives include 27 untruncated
and three truncated examples; therefore truncation is not a complete explanation for the
observed misses. This is descriptive error accounting, not causal evidence about the cap.
The preliminary operating point needs the planned validation-only threshold procedure;
we did not tune the threshold on this pilot to improve its reported result. RES-005 later
adds three bounded source-text illustrations. Annotation adjudication, causal explanations
and broader failure-case analysis remain unfinished.

#### Pilot resource observations

| Treatment | Median forward time (ms) | p95 forward time (ms) | Peak PyTorch allocated memory (MiB) |
|---|---:|---:|---:|
| FP32 | 25.51 | 59.68 | 2482.78 |
| FP16 | 26.27 | 27.00 | 1321.42 |
| INT8 | 87.49 | 93.48 | 932.56 |

These are raw descriptive observations from one forward sample per selected example,
three warm-up inputs, fresh processes and fixed FP32/FP16/INT8 order in the same allocation.
Timing covers pretokenized device-resident input through synchronized raw logits; it
excludes tokenization, transfers, score conversion, file writes and process imports.
PyTorch memory peaks were reset after warmup; they are not total device/host/residency
costs. [Per-treatment feasibility files](evidence/p1b-pilot-20261117/runs/int8/feasibility.json)
retain every raw sample, loading scope, memory baseline and limits.

INT8 showed lower measured allocated memory and a slower median forward time in this
pilot. No latency improvement is observed here; this is not a final speed ranking or a
reasoned diagnosis of the slowdown. Repeated, shape-aware, order-controlled profiling and
end-to-end boundaries remain required before broader cost claims. Shared-cluster conditions
and the deliberately unusual length mix further limit interpretation.

**Limits/next evidence:** Training-only, small class/length-stratified sample; no uncertainty
claim or representative prevalence; provisional threshold and cap; unknown pretrained
contamination and near-duplicate dependence. No official-test predictions were produced.
The main comparison requires P1-C decisions and FP32 validation threshold selection before
Test-A. Complete Part 1 before substantive learned-gate development and eventual frozen
Test-B comparison. Existing P1-A inputs/partitions remain unchanged and valid within their
recorded limits.


### RES-004 follow-up - Fresh recheck and narrower resource interpretation

S-20261117-10 / V-043 independently rechecks the unchanged retained pilot. The accuracy
advantage is exactly one reference-labelled injection: training row 3949 has scores
FP32=0.4914744794, FP16=0.4914864302, INT8=0.5186528563 at threshold 0.5. The corresponding
logit margins are -0.0341053754, -0.0340576172, +0.0746459961. Numerical changes can move a
borderline prediction in either direction; greater arithmetic precision does not guarantee
agreement with the reference label. No mechanism such as beneficial regularization has
been established. INT8's AUC is 0.926025390625 versus FP32's 0.932373046875, so the small
thresholded-accuracy gain is not an across-metric improvement.

A timing recheck identifies the exact three warmup lengths: 63, 92, 12 tokens in every mode.
The longer shapes were not explicitly warmed. All raw samples are retained, including an
FP16 maximum of 493.0451 ms at 712 tokens and an INT8 maximum of 264.0951 ms at 1024 tokens.
Their causes and repeatability are unknown. The existing medians/p95 remain correct
single-pass descriptions; they do not establish a fully warmed stable benchmark. Memory
peaks span the post-warm-up GPU workload including input/score allocations, while the
forward timer excludes transfers and score conversion. These are different boundaries.

For completeness, a derived forward-only service rate can be calculated as 128 divided
by the sum of the 128 recorded forward durations: 31.6177 FP32, 31.1950 FP16 and 11.1842 INT8
examples per forward-second. This is not a measured continuous wall-window or end-to-end
pipeline throughput. The calculation uses the sum of durations, not the median; it adds
no new native execution or proof of a sustained rate. The compact recheck evidence retains
source hashes and the formula. RES-005 and RES-006 subsequently provide bounded qualitative
cases and the resource report; broader failure investigation and fuller profiling remain
unfinished. The final threshold and protected evaluations remain unchanged.


### RES-007 - FP32 validation operating point on all 1,000 eligible examples

The predeclared D-014 macro-F1 rule selected **0.011848179623484612** from 1,002
candidate thresholds. The scores, labels, candidates, source and runtime evidence are in
the [validation bundle](evidence/part1-20261130/validation.json). The positive label is
injection. FP32 collected scores once and the two rows below use those same scores.

| Threshold | TN | FP | FN | TP | Accuracy | Macro-F1 | Injection recall | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5, pilot operating point | 492 | 5 | 239 | 264 | 75.6% | 0.7426 | 52.49% | 1.01% |
| 0.01184818, validation selection (rounded for display) | 461 | 36 | 94 | 409 | 87.0% | 0.8696 | 81.31% | 7.24% |

The lower threshold recovered 145 validation injections at the cost of 31 additional
false positives. The validation split has 497 benign and 503 injection examples and was
used to select this threshold. The held-out result must come from the subsequent frozen
Test-A benchmark. Use the full-precision threshold in the release artifact.


### RES-008 - Repeated A100 validation profiling

FP32, FP16 and INT8 completed 768 timed serial requests each. Each treatment ran all
128 selected validation examples in six fresh processes with rotated order and two
complete warm-up passes per trial. Throughput was 31.45, 31.32 and 9.26 examples/s.
Median end-to-end latency was 29.84, 31.82 and 108.46 ms and peak allocated GPU memory
was 2482.78, 1321.42 and 932.40 MiB, respectively. INT8 had the smallest allocated
footprint and highest batch-one latency. FP16's smaller footprint accompanied throughput
close to FP32 on this workload. All observations use the same recorded NVIDIA A100 80GB
PCIe and execution conditions. See the [review packet](evidence/part1-20261130/README.md)
for denominators, p95s, trial ranges, length effects, raw measurements and limitations.
The earlier L40S pilot remains separate. Gate performance has yet to be measured.


### RES-009 - Frozen Test-A precision comparison

At the common FP32-validation threshold of 0.011848179623484612, FP32 and FP16 both
achieved macro-F1 0.732655 and 9,212/11,758 correct. FP16 changed ten decisions,
correcting five errors and introducing five. Their confusion counts match despite their
different scores. INT8 reached macro-F1 0.733297 and 9,186/11,758 correct. Compared with
FP32 it changed 238 decisions (106 corrected, 132 introduced). Injection recall increased
from 63.00% to 64.75%, and FPR increased from 15.81% to 16.78%.

The primary INT8-minus-FP32 macro-F1 difference was +0.064 percentage points with a
95% pointwise paired cluster-bootstrap interval of [-0.257, +0.390]. Estimates in that
range include effects in either direction. The accuracy contrast was -0.221 points
[-0.474, +0.043]. The secondary recall contrast was +1.758 points [+1.110, +2.436];
FPR was +0.975 points [+0.719, +1.228]. These conditional intervals are unadjusted for
multiple comparisons. No equivalence tolerance was tested for FP16. AUC was 0.84250,
0.84249 and 0.83840 respectively. A frozen FP32 threshold gives 87.0% accuracy on its
validation-selection set and 78.35% on Test-A. Both conditional error rates also worsened
on Test-A. The source and class mix differ and these observations do not identify a cause.

The complete [result packet](evidence/part1-20261201/README.md) includes all three raw
prediction files in their original archive, confidence intervals, score shifts, confusion
counts, reliability curves and truncation groups. Scores showed considerable calibration
error (ten-bin ECE about 0.26 in all modes). Only 144 of the 11,758 inputs were truncated;
that subgroup comparison is descriptive. The 128-input validation resource study in
RES-008 gave 31.45/31.32/9.26 serial examples/s and 2482.78/1321.42/932.40 MiB allocated
for FP32/FP16/INT8. Those measurements explain the resource trade-off at this operating
condition; the Test-A job's elapsed time is not request latency. No deployed gate was run.


The preselected [source-checked error cases](evidence/part1-20261201/qualitative-cases.md)
show shared failures as well as threshold sensitivity. For a prospective rerun from low
precision to FP32 the direction reverses: among the seen INT8 predictions, FP32 would
correct 132 but break 106 correct decisions; for FP16, five and five. This is a retrospective
description of the locked comparison. The gate objective, routing pair and features must
be investigated using eligible development examples and cost measurements.


### RES-010 - Why the INT8 forward pass is slow

December 3, 2026; Yash's session S-20261203-01, Claude Code-assisted. Development
diagnostic R-P2-A-20261203-01 on node d3233, one NVIDIA A100 80GB PCIe, the same
software and thread settings as RES-008. Evidence:
[summary](evidence/part2-20261203/latency/summary-01/latency_diagnostic.md) and
[raw per-variant records](evidence/part2-20261203/latency/run-01/). Checks: V-055.

**Finding.** The slowdown is a fixed cost paid in each of the 196 quantized projection
layers: extra small operations that the library issues around a very small integer
multiply. It is not matrix-multiply arithmetic, not sample size, and not sequence length.

- **It replicates.** On the same 128 validation requests as RES-008 (identical token
  schedule hash), fresh processes gave forward medians of 28.86 ms (FP32), 30.52 ms
  (FP16) and 110.23 ms (INT8), against 29.21, 31.10 and 107.75 ms in RES-008. INT8 was
  the slowest treatment on 128 of the 128 requests.
- **Where the time goes.** At batch one with 64 tokens, the forward takes 30.7 ms in
  FP16 and 104.3 ms in INT8, a gap of 74 ms. Under synchronized hooks the gap is 77 ms,
  and 71 ms of it (93%) is inside the 196 projection modules: 84.7 ms (INT8) against
  13.6 ms (FP16), or 432 µs per `Linear8bitLt` call against 70 µs per `nn.Linear` call.
  Everything else takes 28.5 ms against 22.8 ms. The gap stays between 71 and 82 ms in
  all 22 measured cells that hold up to 1,024 tokens, a 64-fold range of arithmetic.
- **What one INT8 layer call does.** For a typical layer (layer 13 `up_proj`, 64 tokens)
  the call takes 391 µs. An FP16 linear of the same shape takes 64 µs, and the same INT8
  layer with the outlier path off takes 112 µs. Steps timed one at a time (they do not
  add up to the call): quantizing the activations 138 µs (building the outlier mask 18,
  reading "any outlier?" back to the host 31, listing outlier columns 44), the int8
  matrix multiply 35, the dequantization 26, gathering outlier columns and dequantizing
  their weights 51, and the whole mixed-precision multiply 189.
- **Operation counts.** One INT8 forward issues 4,325 kernel launches against 1,770 for
  FP16, 749 device-to-host memory copies against 1, and 571 stream synchronizations
  against 1 (about 5,500 GPU-side events in all, against about 1,800). The library checks
  in Python whether any activation exceeds the outlier threshold, which needs a host
  readback in every layer (196 per forward). The wait for those readbacks is small in
  itself, about 31 µs per layer or 6 ms per forward. Most of the cost is issuing roughly
  2,500 extra small operations.
- **The GPU's arithmetic is not the cost.** The int8 matrix-multiply kernel totals 1.6 ms
  per forward. Summed GPU kernel time per forward is about 20 ms for INT8 against 7 ms
  for FP16 (profiler), and sampled GPU utilization during the batch-one validation
  replicate was 25% (INT8), 29% (FP16) and 47% (FP32). So roughly 13 to 19 ms of the
  74 ms gap is GPU time spent on the extra small kernels, and the rest is host-side
  dispatch.
- **The outlier path is the common path.** At threshold 6.0, 178 of 196 layers had outlier
  columns on this input (the synthetic passage).
- **Ablation.** Setting the outlier threshold to 0 after loading (no mixed-precision path)
  drops the INT8 forward from 104.3 ms to 45.6 ms. So outlier detection and handling
  account for about 59 ms (80%) of the 74 ms gap; the plain quantize, int8 multiply and
  dequantize sequence accounts for the remaining 15 ms. The same difference is 57 to
  67 ms in every cell that holds up to 1,024 tokens. This variant changes the scores and
  is a diagnostic only.

**Follow-up measurements** (R-P2-A-20261203-04,
[summary](evidence/part2-20261203/latency/mechanism-summary-01/int8_mechanism.md), V-060).

- **Detection and handling separated.** A third setting keeps outlier detection running
  in every layer but uses a threshold no activation reaches. Forward medians at 64 tokens
  are 30.6 ms (FP16), 45.6 ms (INT8, threshold 0), 67.2 ms (INT8, detection only) and
  104.5 ms (INT8 as studied). So the 74 ms gap is 20% plain quantize, int8 multiply and
  dequantize (15.0 ms), 29% outlier detection with its host readback (21.5 ms), and 50%
  outlier handling (37.3 ms).
- **The extra multiply, timed directly.** For layer 13 `up_proj` the multiply that adds
  the outlier columns back takes 59 µs, dequantizing their weight columns 38 µs, and
  gathering the input columns 12 µs, after subtracting a 4 µs empty-step baseline.
- **Real requests take the outlier path just as often.** On the 128 validation profiling
  requests, between 167 and 180 of the 196 quantized layers had outlier columns (median
  176).
- **Stable and replicated.** A second INT8 process at the end of that job gave 105.0 ms
  against 104.5 ms. The clean rerun of the whole diagnostic with the profiler last
  (run 02) reproduced every cell of run 01 within 3% for all six variants. Its clean
  512-token detail for INT8 is 108.9 ms unhooked; under hooks, 88.5 ms inside the
  projections and 29.0 ms elsewhere.

**Consistent with the sources.** The LLM.int8 paper states that quantization overhead can
slow inference for models under 6.7B parameters. The integration's published table shows
int8 3.7 times slower than fp16 for T5-11B and 6.9 times slower than fp32 for T5-3B
(SOURCES, December 3 entries). This model has 0.6B parameters.

**Limits.** One node, one GPU model and one library version (bitsandbytes 0.48.2). Hooks
add synchronization overhead, so hooked totals exceed unhooked latency. Operation counts
and kernel times come from the profiler, which inflates wall time. The node's load
average was about 3 on 96 logical CPUs during the follow-up job; it was not recorded for
run 01. All of these timings include the cuBLAS workspace setting of the Part 1 jobs,
which adds about 11 ms per request (RES-015). The first run also showed
that overhead-bound forwards are 13 to 18% slower for the rest of a process once the
profiler has started (15 to 17% for the three treatments at 64 tokens; compute-bound
FP32 forwards were unaffected). All timings above come from phases before the profiler
or from processes that never started it. The 512-token detail in run 01 came after the
profiler and is not used; run 02 supplies a clean one.


### RES-011 - Batch size and length: batch one is overhead-bound for most requests

Same diagnostic and evidence as RES-010. Equal-length unpadded batches of windows from a
fixed benign passage, so no padding or pooling policy is involved. Throughput is rows per
second from the median forward time of each cell.

**Batch one.** Forward latency barely depends on length. FP16 stays between 30.3 and
31.0 ms from 16 to 1,024 tokens. INT8 moves from 101.7 to 112.8 ms. FP32 is flat near
29 ms up to 256 tokens, then rises to 46 ms at 512 and 95 ms at 1,024, so FP32 becomes
compute-bound on long requests.

Of the 128 validation profile requests, 113 hold 256 tokens or fewer. There the median
is 28.9 ms for FP32 and 30.5 ms for FP16. On the 15 longer requests FP16 is faster:
medians of 30.4 against 34.5 ms from 257 to 512 tokens, and 30.7 against 61.6 ms above
512. FP16 was faster on exactly those 15 requests, and the total forward time over all
128 was 3.92 s (FP16) against 3.94 s (FP32). So for 88% of the profiled requests Part 1
measured per-request framework overhead, which is why the FP16 median showed no advantage
over FP32. More data would not have changed that: the coefficient of variation across the
six Part 1 trials was under 1% (RES-008).

**Batching.** Latency stays flat until a batch holds roughly 300 to 500 tokens (FP32) or
about 2,000 tokens (FP16 and INT8), so throughput grows almost linearly with batch size
up to that point.

| Tokens x batch | FP32 rows/s | FP16 rows/s | INT8 rows/s | FP16 / FP32 | INT8 / FP32 | INT8 / FP16 |
|---|---:|---:|---:|---:|---:|---:|
| 64 x 1 | 34.7 | 32.7 | 9.5 | 0.94 | 0.27 | 0.29 |
| 64 x 8 | 192 | 258 | 74 | 1.34 | 0.38 | 0.29 |
| 64 x 32 | 239 | 1,011 | 284 | 4.24 | 1.19 | 0.28 |
| 64 x 64 | 246 | 1,109 | 463 | 4.52 | 1.89 | 0.42 |
| 128 x 64 | 124 | 544 | 284 | 4.37 | 2.28 | 0.52 |
| 256 x 64 | 62 | 263 | 151 | 4.22 | 2.42 | 0.57 |
| 512 x 32 | 29 | 115 | 69 | 4.02 | 2.43 | 0.60 |
| 1,024 x 16 | 12.4 | 45.7 | 29.9 | 3.70 | 2.42 | 0.65 |

- **FP16 is the fastest treatment once a batch holds more than about 300 tokens.** Below
  that, while FP32 is still overhead-bound, FP32 is 0.7 to 2.2 ms (2 to 8%) faster per
  forward. From 2,048 tokens per batch, FP16 reaches 3.6 to 4.5 times FP32's throughput.
- **INT8 never reaches FP16, in any of the 39 cells.** Its throughput is 0.27 to 0.30 of
  FP16's up to 1,024 tokens per batch, 0.28 to 0.39 at 2,048, and 0.42 to 0.65 from
  4,096.
- **INT8 does pass FP32** somewhere between 1,024 and 2,048 tokens per batch: it is 1.2
  to 1.6 times slower at 1,024 and 1.2 to 1.4 times faster at 2,048, and nothing was
  measured in between. It reaches 2.4 times FP32's throughput. FP32 runs with TF32
  disabled, as in Part 1.
- **Other variants, diagnostic only.** 4-bit NF4 is 44 to 46 ms at batch one and matches
  FP16 throughput when compute-bound, with the smallest footprint (573 MiB peak allocated
  at 64 tokens and batch one, 718 MiB at 1,024 tokens). FP16 with SDPA attention instead
  of eager attention is 23.4 to 24.1 ms at batch one.

**What this means for a cascade.** A cascade that runs a low model on every request and a
high model on a fraction r costs less than always running the high model only if
r < 1 - cost(low) / cost(high).

- INT8 first, FP16 on escalation: never cheaper in time, in any measured cell.
- INT8 first, FP32 on escalation: slower at batch one (RES-008: 107.8 ms before any
  escalation, against 29.2 ms). Cheaper only in large batches, for route rates up to
  about 0.6 in the most favorable cells. In every cell where INT8 beats FP32, FP16 alone
  is 1.5 to 3.6 times faster than INT8 (1.5 to 1.7 in the most favorable cells).

**Validity note for batching INT8: scores depend on the batch.** In the first test INT8
logit margins moved by up to 0.137 between batch one and a batch of eight for the same
rows (0.009 for FP16, 0.000005 for FP32, exactly 0 with the outlier path off). That test
changed batch size and composition together. The follow-up (R-P2-A-20261203-04, V-060)
holds the batch size at eight and scores one anchor row with different companions:

| Largest change in the anchor's logit margin | INT8 | FP16 | FP32 | INT8, outlier path off or detection only |
|---|---:|---:|---:|---:|
| Alone against eight copies of itself, passage / validation rows | 0.106 / 0.379 | 0.016 / 0.023 | 0.00001 / 0.00002 | 0 / 0 |
| Seven companions against seven different companions | 0.312 / 0.305 | 0 / 0 | 0 / 0 | 0 / 0 |
| Same companions in reverse order | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

The passage test uses 16 anchors, and the validation test 48 anchors cut to their last 64
tokens. An INT8 score therefore depends on which rows share the batch, and even on the
batch size for identical rows, by an amount comparable to the whole INT8-versus-FP32
score scatter (0.23 logits, RES-013). It does not depend on row order. Both effects vanish
when no column is treated as an outlier, so the outlier path is the cause. No decision
changed in these tests because none of the 48 anchors sat near the threshold; rows near
the threshold are where a change of 0.3 logits would flip a decision. All Part 1 INT8
results are batch-one results. A batched INT8 treatment is a different treatment and
needs its own scores.

**Limits.** Synthetic equal-length batches, not a padded serving path; a real batched
path needs a validated padding and pooling policy. One GPU model. The full grid was
measured in two jobs (runs 01 and 02), which agree within 3% in every cell. Cells with
large batches use 5 timed repetitions. All timings include the cuBLAS workspace setting
of the Part 1 jobs (RES-015), which matters at batch one and little in large batches.


### RES-012 - INT8's Test-A macro-F1 edge is a shifted operating point

Descriptive post hoc analysis of the published, already seen RES-009 predictions. It
selects nothing for any later evaluation. Evidence:
[report](evidence/part2-20261203/operating-point/operating_point.md) and
[values](evidence/part2-20261203/operating-point/operating_point.json), produced by
`scripts/analyze_operating_point.py`. Check: V-056.

- INT8 raises the injection logit margin by 0.150 on average (standard deviation 0.242)
  and on 75.7% of rows. The shift is larger on benign rows (+0.174) than on injection
  rows (+0.087). Under the shared FP32-selected threshold the average shift acts like a
  lower threshold: INT8 predicts 3,529 positives against FP32's 3,389. The uneven part of
  the shift is what costs ranking quality.
- On Test-A a lower threshold helps all three treatments, because the validation-selected
  threshold is not the best operating point for the test distribution. The largest
  macro-F1 at any threshold is 0.7532 (FP32), 0.7532 (FP16) and 0.7498 (INT8), each near
  4,300 predicted positives. This describes seen data and selects nothing.
- Move FP32 to INT8's operating point (the same 3,529 predicted positives) and FP32 is
  better: macro-F1 0.73703 against INT8's 0.73330. The difference, INT8 minus FP32, is
  -0.373 percentage points with a 95% paired cluster-bootstrap interval of
  [-0.662, -0.095]. Accuracy: -0.306 [-0.538, -0.077].
- Ranking is worse under INT8: ROC-AUC difference -0.411 points [-0.470, -0.350].
- At equal numbers of predicted positives on a grid from 1,000 to 8,000 in steps of 250
  (29 points), INT8 never had the higher macro-F1: FP32 was higher at 28 points and the
  two were equal at one (8,000). Eight points fall on INT8 score ties and were compared
  at the nearest count both treatments can produce exactly.
- Remove INT8's mean shift and its macro-F1 at the frozen threshold is 0.72707, below
  FP32's 0.73266.

**Interpretation.** INT8 does not detect better. It runs at a more permissive operating
point that happens to suit Test-A. RES-009's values and intervals are unchanged and
correct for the frozen shared threshold; this entry explains them.

**Consequence for Part 2.** A shared threshold confounds a treatment's score shift with
its detection quality. Policy comparisons need matched operating points or a threshold
chosen per treatment on validation only, plus a threshold-free metric. That is a proposed
amendment for Yash and the team, not a change made here (D-015, Q-017). The proposal was
prompted by seen Test-A behavior, so Test-A cannot serve as confirmation of an amended
protocol.

**Limits.** Seen data; pointwise intervals; the matched FP32 threshold is fixed from the
full sample and its selection is not resampled.


### RES-013 - Development headroom: little to recover, and no way to tell when escalation helps

December 3, 2026; R-P2-A-20261203-02. FP32, FP16 and INT8 scores for the same 1,000
eligible validation rows and 18,909 eligible training rows, batch one, A100. Evidence:
[report](evidence/part2-20261203/development/headroom/development_headroom.md),
[signal check](evidence/part2-20261203/development/signal-int8-fp32/benefit_signal.md),
[score archive and receipt](evidence/part2-20261203/development/). Checks: V-057.
Training figures are out of sample for every threshold. Validation figures are in-sample
for the thresholds and rest on few changed decisions.

**Each treatment on the training rows, frozen threshold.**

| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| FP32 | 0.8629 | 0.8623 | 0.8005 | 0.0748 | 0.9333 |
| FP16 | 0.8628 | 0.8622 | 0.8005 | 0.0750 | 0.9332 |
| INT8 | 0.8608 | 0.8604 | 0.8060 | 0.0844 | 0.9298 |

- **FP16 and FP32 decide the same.** 4 of 18,909 training decisions differ, and 1 of
  1,000 on validation.
- **INT8 is slightly worse than FP32, not better.** FP32 is ahead by 0.21 accuracy points
  at the frozen threshold (exact McNemar p = 0.005), by 0.25 points with a threshold
  chosen per treatment by the Part 1 rule on validation (p = 0.002), and by 0.26 points
  at a label-free matched operating point (p = 0.00006). ROC-AUC is 0.35 points lower.
  This agrees with RES-012 and is the opposite of the first impression from RES-009.
- **The score shift appears here too.** INT8 margins sit 0.19 logits above FP32's on
  average (standard deviation 0.23). At the frozen threshold, 163 of the 183 changed
  decisions are INT8 "injection" against FP32 "benign". At the matched operating point
  the INT8 threshold is raised by 0.30 logits, so that INT8 predicts as many validation
  positives as FP32. The changed decisions then fall to 152 and go both ways (47 and 105).

**Headroom for INT8 first, FP32 on escalation, training rows.**

| Operating point | Decisions that differ | Escalation helps | Escalation hurts | Both wrong | INT8 accuracy | FP32 accuracy | Oracle accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen threshold | 183 (0.97%) | 111 | 72 | 2,521 | 0.8608 | 0.8629 | 0.8667 |
| Matched, label-free | 152 (0.80%) | 101 | 51 | 2,542 | 0.8602 | 0.8629 | 0.8656 |
| Per-treatment Part 1 rule | 215 (1.14%) | 131 | 84 | 2,509 | 0.8604 | 0.8629 | 0.8673 |

- **Errors are shared, not complementary.** At the frozen threshold FP32 would correct
  111 of INT8's 2,632 errors (4%). Both treatments are wrong on 2,521 rows.
- **The ceiling is small.** An oracle that knows the labels reaches 0.8667, which is 0.38
  points above always-FP32 (0.27 at the matched operating point).
- **Where decisions change, both treatments are close to guessing.** All 183 changed
  decisions lie within 0.86 logits of the threshold. In that region accuracy is 0.48 to
  0.58 for INT8 and 0.52 to 0.60 for FP32. Beyond 2 logits, which covers 82% of the rows,
  both score 0.918 and no decision changes.
- **Finding the changed decisions is easy. Knowing which way is right is not.** Distance
  of the INT8 margin from the threshold predicts that FP32 will decide differently with
  ROC-AUC 0.986. Escalating the 5% of rows nearest the threshold captures 175 of the 183
  changes, and 10% captures all of them, which reproduces always-FP32 exactly. Among the
  changed decisions, a learned net-benefit model separates helpful from harmful
  escalations with ROC-AUC 0.516 out of fold (95% interval 0.43 to 0.60), and confidence
  alone with 0.478. Both are chance. The model is a regularized multinomial logistic
  regression on the INT8 margin, its distance from the threshold, length and truncation,
  with five folds and nothing tuned. At the matched operating point each direction of
  change is right about two times in three (FP32 is right on 30 of 47 and on 71 of 105),
  so there is no asymmetry to exploit.
- **Routing reaches FP32's accuracy and stops there.** Confidence routing rises from
  INT8's accuracy to FP32's as the route rate grows. The learned model does no better at
  any route rate: net corrected decisions at 1 / 2 / 5 / 10% are 8 / 25 / 35 / 37, against
  12 / 19 / 35 / 39 for confidence routing.

**Cost on the same runs.** Single-pass forward medians on the training rows are 28.6 ms
(FP32), 30.3 ms (FP16) and 107.4 ms (INT8). The INT8 pass alone costs 3.41 times
always-FP32 and 3.52 times always-FP16 in total time, before any escalation, so no route
rate saves time. FP16 costs 0.97 of FP32 in total, because FP32 slows on long inputs
(65 ms median above 512 tokens).

**Validation, 1,000 rows.** The same picture with more noise: 11 changed decisions at the
frozen threshold (9 helpful, 2 harmful), FP32 ahead by 0.70 points (p = 0.07), oracle
0.8720 against FP32's 0.8700.

**Interpretation.** On development data the three treatments behave as one classifier
with slightly different noise. INT8 adds a small upward shift and about 0.23 logits of
scatter to the margin. Decisions change only where the margin is already next to the
threshold and the classifier is near chance. A gate can learn where FP32 would disagree,
which makes it a way to reproduce FP32 decisions, not to improve on them. The expectation
that a gate would beat both single-precision policies is not supported: the measured
ceiling is 0.3 to 0.4 accuracy points, and the direction of benefit is not predictable
from features available before the high pass.

**Limits.** Development data only. One simple model family with score and length
features; representation features from the low pass were not tried. Benefit is defined on
accuracy; macro-F1 moves the same way in the evidence tables. The matched operating point
and the per-treatment thresholds are sensitivity analyses selected on validation only,
not adopted protocol (Q-017). Whether these training rows were part of the classifier's
own training data is unknown; its accuracy on them (0.863) is close to validation (0.870).


### RES-014 - CPU probe: dynamic INT8 is faster than FP32, with no detectable ranking loss at n = 512

Exploratory feasibility probe R-P2-A-20261203-03, one CPU node (Intel Xeon Platinum 8468,
8 threads), PyTorch dynamic quantization of the same 196 projections. Not a study
treatment. Evidence: [summary](evidence/part2-20261203/cpu-probe/cpu_probe.md).
Check: V-058.

- **Speed.** Batch-one latency on the fixed passage: FP32 86 / 166 / 233 / 385 / 740 ms at
  16 / 64 / 128 / 256 / 512 tokens; per-channel dynamic INT8 49 / 95 / 137 / 229 / 417 ms.
  That is 1.68 to 1.77 times faster. On 512 real training rows INT8 cost 0.59 of FP32 per
  row. With confidence routing, the measured cascade cost reaches always-FP32 at a route
  rate of 0.38.
- **Scores move a lot; aggregate ranking does not detectably change.** INT8 margins sit
  2.0 logits above FP32's on average (standard deviation 1.8; Pearson correlation 0.936,
  rank correlation 0.934). ROC-AUC on the 512 rows is 0.9410 against 0.9420, a difference
  of -0.10 points with a 95% paired bootstrap interval of [-1.37, +1.11]. The probe
  cannot resolve a difference smaller than about 1.2 points; RES-012 counts -0.41 points
  as a real loss on 11,758 rows. The per-tensor variant is 0.9332, a difference of -0.88
  points [-2.30, +0.47].
- **A second case of RES-012.** Under the frozen Part 1 threshold the per-channel variant
  looks six points worse in macro-F1 (0.821 against 0.884 on the 268-row evaluation
  half). With its own threshold, chosen on the other 244 rows, it scores 0.881 against
  FP32's 0.884 at the frozen threshold: a tie. The two models then decide differently on
  17 of 268 rows; FP32 is right on 9 of them and INT8 on 8. The per-tensor variant does
  show a gap (0.851 against 0.884; 14 against 5).
- **Not evidence that escalation hurts.** An FP32 threshold re-selected on the 244 rows
  gives 0.843 on the evaluation half, below the frozen threshold's 0.884. That is
  threshold noise from a small selection sample, so the tables built on it are labeled
  as such in the evidence.

**Interpretation.** On a CPU the low-precision model really is cheaper, which is the
condition the Part 2 cost premise needs. For the per-channel variant this probe finds no
quality gap for a gate to close, within its resolution: where the two models disagree,
escalation helps about as often as it hurts.

**Limits.** 512 training rows, one CPU model, one thread count, a shared node, models
timed one after another with 7 repetitions, thresholds from 244 rows, no held-out data.
A CPU study would be a scope change (D-015, Q-017).


### RES-015 - A Part 1 environment setting adds about 11 ms to short batch-one requests

December 3, 2026; R-P2-A-20261203-04. Evidence:
[summary](evidence/part2-20261203/latency/mechanism-summary-01/int8_mechanism.md) and
[raw records](evidence/part2-20261203/latency/mechanism-01/). Check: V-060.

Every Part 1 job, and every December 3 diagnostic, exported
`CUBLAS_WORKSPACE_CONFIG=:4096:8`. PyTorch needs that variable only when deterministic
algorithms are enabled, and they were not (the flag is recorded as false). The same
treatments were timed in fresh processes with and without the variable, batch one, fixed
passage, medians of 30 forwards:

| Treatment | 16 tokens | 64 | 256 | 1,024 | Per projection call under hooks |
|---|---:|---:|---:|---:|---:|
| FP32, with the setting | 28.9 ms | 28.8 | 29.8 | 92.3 | 95 µs |
| FP32, without | 17.7 ms | 17.7 | 29.5 | 92.1 | 53 µs |
| FP16, with the setting | 30.9 ms | 30.4 | 30.3 | 30.9 | 70 µs |
| FP16, without | 19.4 ms | 19.1 | 18.8 | 28.8 | 27 µs |
| INT8, with the setting | 101.1 ms | 103.9 | 105.5 | 113.0 | 429 µs |
| INT8, without | 89.4 ms | 92.5 | 94.1 | 102.3 | 382 µs |

- **The cost is per matrix multiply.** Each floating-point linear call is about 43 µs
  slower with the setting. Timed alone, the FP16 multiply inside one INT8 layer takes
  59 µs with it and 17 µs without (empty-step baseline subtracted).
- **Scores do not change.** The margin ranges recorded with and without the setting are
  identical for all three treatments.
- **INT8 stays the slowest, by more.** Without the setting INT8 is 4.9 times slower than
  FP16 at 64 tokens instead of 3.4 times.
- **The setting is not neutral between FP32 and FP16.** INT8 pays 11 to 12 ms at every
  length. FP32 pays 11 ms on short requests and almost nothing from 256 tokens (29.8
  against 29.5 ms, and 92 ms either way at 1,024). FP16 pays 11 ms up to 256 tokens and
  2 ms at 1,024. So at 256 tokens FP32 is the faster of the two with the setting (29.8
  against 30.3 ms) and FP16 without it (18.8 against 29.5 ms). On short requests FP32
  stays slightly ahead either way (17.7 against 19.1 ms).

**What this means.** RES-008's latencies are correct for the environment that was
recorded, and nothing published changes. But about 11 ms of each short-request FP32 and
FP16 batch-one figure (roughly 38%) is an avoidable environment cost, not model work. Any
Part 2 cost measurement has to state which setting it uses. Whether to keep the setting
for comparability with Part 1, drop it, or report both is a decision for Yash and the
team (Q-017).

**Limits.** One job on one node; each configuration measured in one process, with INT8
and FP16 repeat processes agreeing within 1%. Batch one only: the effect on batched
throughput was not measured and is expected to be small where compute dominates.


### RES-016 - FP32 with TF32 enabled: three times faster than strict FP32, and faster than the Part 1 INT8 everywhere

December 3, 2026; R-P2-A-20261203-06, job 12387681. The same latency grid as RES-011, for
FP32 weights with TF32 matrix multiplication enabled, and for strict FP32 again in the
same job. Evidence: [raw records](evidence/part2-20261203/latency/tf32-01/). Check: V-061.
The study's FP32 treatment keeps TF32 disabled, as frozen in Part 1 and as PyTorch does
by default for matrix multiplication (D-016). This entry is a cost sensitivity check, not
a new treatment.

Median forward time in ms, with the INT8 and FP16 values of run 02:

| Tokens x batch | Strict FP32 | FP32 with TF32 | FP16 | INT8 | INT8 with outlier path off |
|---|---:|---:|---:|---:|---:|
| 64 x 1 | 28.7 | 29.1 | 30.1 | 105.1 | 45.9 |
| 1,024 x 1 | 93.5 | 35.0 | 30.5 | 113.8 | 46.1 |
| 64 x 64 | 258.4 | 78.1 | 57.5 | 138.4 | 67.7 |
| 256 x 32 | 531.7 | 163.9 | 126.2 | 233.2 | 147.5 |
| 1,024 x 16 | 1,277.3 | 447.0 | 348.0 | 532.7 | 391.2 |

- **TF32 makes FP32 about three times faster once compute-bound.** From 4,096 tokens per
  batch its time is 0.30 to 0.35 of strict FP32's, and FP16 is only 1.3 times faster
  than it. At batch one with short inputs nothing changes, because those forwards are
  overhead-bound.
- **INT8 with the Part 1 outlier setting does not beat TF32-enabled FP32 in any of the 39
  cells.** From 4,096 tokens per batch it is 1.2 to 1.8 times slower. So the regime in which INT8 is cheaper than
  FP32 (RES-011) exists only against strict FP32.
- **INT8 with the outlier path off is about 10 to 14% faster than TF32-enabled FP32** in
  those 12 cells (and in 15 of the 39 cells overall), and still 11 to 18% slower than
  FP16.
- **Scores barely move.** On the eight passage windows of the path check the logit
  margin differs from strict FP32 by at most 0.007.

**What this means for Part 2.** The cascade's projected saving (Q-017) is against strict
FP32 only. Enabling TF32, a one-line setting, removes it. Any cost sentence has to say
"strict FP32 (TF32 disabled)", and the results table has to show the TF32-enabled row
beside FP16.

**Limits.** One job; one process per configuration; a different physical GPU of the same
model on the same node as runs 01 and 02 (strict FP32 in this job is within 1.5% of
run 02 in every cell). Score agreement was checked on eight benign windows only, not on
dataset rows.


### RES-017 - One-layer projection: where LLM.int8 would overtake FP16 and FP32

December 3, 2026; R-P2-A-20261203-07, job 12387478. One linear layer d -> 4d (the first
feed-forward projection, the layer the LLM.int8 paper benchmarks), synthetic weights and
activations with 1% outlier columns, on the A100 with bitsandbytes 0.48.2. Evidence:
[summaries](evidence/part2-20261203/latency/scaling-summary-01/) and
[raw records](evidence/part2-20261203/latency/scaling-01/). Check: V-062.

**This is a projection aid.** No model larger than the study checkpoint was run. The
table says how one layer's call time would compare if the model dimension were larger.

Speed of the INT8 layer as studied (outlier threshold 6.0) relative to FP16; above 1
means INT8 is faster. Part 1 cuBLAS setting:

| Model dimension d | 64 tokens in the batch | 4,096 tokens | 16,384 tokens | LLM.int8 paper, Table 5 |
|---|---:|---:|---:|---:|
| 1,024 (the study checkpoint) | 0.16 | 0.34 | 0.42 | 0.20 |
| 2,048 | 0.20 | 0.74 | 0.80 | 0.51 |
| 4,096 | 0.38 | 1.01 | 1.05 | 0.86 |
| 8,192 | 0.77 | 1.21 | 1.24 | 1.22 at 5,140 |
| 12,288 | 0.95 | 1.31 | 1.33 | 1.81 |

- **Against FP16.** The INT8 layer reaches parity at a dimension of about 4,096 when the
  batch holds 4,096 tokens or more, and is 1.2 to 1.3 times faster at 8,192 and 12,288.
  With 64 tokens it never reaches parity in the measured range (0.95 at 12,288). At the
  study checkpoint's dimension it runs at 0.16 to 0.42 of FP16's speed, which matches
  the per-layer cost measured in the real model (RES-010) and the paper's 0.20.
- **If the overheads were removed.** With the outlier path off, the layer is faster than
  FP16 from a dimension of 2,048 with 512 tokens or more (1.1 to 1.3 times), and 1.3 to
  1.6 times faster at 4,096 and above with 4,096 tokens or more. With the Part 1 cuBLAS
  setting the int8 multiply alone is 1.5 to 2.0 times faster than the FP16 multiply at
  every size; without the setting it is slower than FP16 on the smallest calls.
- **Against strict FP32** the INT8 layer is already faster at the study checkpoint's
  dimension once the batch holds 4,096 tokens (3.0 to 4.4 times), and 11 to 16 times
  faster in such batches from a dimension of 4,096. **Against FP32 with TF32 enabled** it is faster from
  a dimension of 2,048 with 4,096 tokens or more (1.05 to 1.4 times), and 1.9 to 2.8
  times faster at 4,096 and above.
- **The cuBLAS workspace setting** matters for small calls. Without it the 64-token
  ratio at dimension 1,024 falls to 0.07 and the 4,096-token ratio from 0.34 to 0.27; the
  16,384-token column is unchanged.

**How far this goes.** It supports one sentence: on this GPU and library version, the
multiply in an LLM.int8 feed-forward layer would be as fast as FP16 at roughly the model
dimension of a 6.7B-parameter model and about 30% faster at GPT-3 scale, in large batches.
It does not show that a larger model would run faster end to end. The published
end-to-end benchmarks found LLM.int8 slightly slower than 16-bit even for a 176B model
(SOURCES, December 3).

**Limits.** One layer shape; synthetic Gaussian inputs with a fixed 1% of outlier
columns, where real layers ranged from under 1% to 27%; one process per cuBLAS setting;
5 to 60 repetitions per cell; attention, normalization and every other part of a model
are not included.


### RES-018 - Batched development scores: the cascade matches FP32 at about half its time

December 4, 2026 (session S-20261203-01 continued); R-P2-A-20261203-05, job 12388267.
FP32, FP16 and INT8 scored in length-sorted, left-padded batches of up to 16,384 tokens on
all 1,000 eligible validation and 18,909 eligible training rows, A100, Part 1 environment
(TF32 disabled, cuBLAS workspace setting kept; D-016). Evidence:
[report](evidence/part2-20261203/batched/analysis/batched_scores.md) and
[score archive with receipt](evidence/part2-20261203/batched/). Check: V-063. Figures are
for the training rows unless stated; they are out of sample for every threshold.

**The batched path is valid for FP32 and FP16.**

| Batched against batch one, same rows | Largest margin change (logits) | Decisions changed, training | Decisions changed, validation |
|---|---:|---:|---:|
| FP32, padded | 0.00008 | 0 of 18,909 | 0 of 1,000 |
| FP16, padded | 0.055 | 3 | 2 |

Padding costs 1.5% of the tokens on the training rows (149 batches, median 63 rows).
Exact-length batching without padding gives the same FP32 decisions but 859 mostly tiny
batches.

**Single policies in batches** (measured single-pass time; matched operating point for
INT8, selected on validation without labels):

| Policy | Rows per second | Time relative to FP32 | Accuracy | Macro-F1 | ROC-AUC | Decisions differing from FP32 |
|---|---:|---:|---:|---:|---:|---:|
| Always-FP32 (strict) | 117 | 1.00 | 0.8629 | 0.8623 | 0.9333 | 0 |
| Always-FP16 | 465 | 0.25 | 0.8628 | 0.8623 | 0.9332 | 3 |
| Always-INT8, outlier threshold 6.0 (Part 1 setting) | 265 | 0.44 | 0.8603 | 0.8597 | 0.9303 | 151 |
| Always-INT8, outlier threshold 0 (outlier path off) | 399 | 0.29 | 0.8591 | 0.8585 | 0.9310 | 232 |

- **INT8 alone is worse than FP32.** With the Part 1 setting FP32 is right on 100 of the
  151 differing rows and INT8 on 51: 0.26 accuracy points, exact McNemar p = 0.00008.
  Across five batch compositions the gap is 0.19 to 0.26 points. On validation all 8
  differing decisions favor FP32 (p = 0.008).
- **INT8 decisions depend on the batch.** Across five compositions with identical batch
  shapes, 208 of 18,909 rows (1.1%) change their INT8 decision when one operating
  threshold (the first composition's) is used for all five, and 217 when each composition
  uses its own matched threshold. The margin of a row moves by 0.21 logits at the median,
  0.52 at the 95th percentile and 1.64 at most. A composition seed only reorders rows of
  equal length, so this is a mild change of companions.
- **Batched INT8 is not the Part 1 scorer.** Against the batch-one INT8 scores of RES-013,
  the batched threshold-6.0 pass changes 111 of 18,909 decisions at the frozen threshold.

**The confidence-band cascade** (INT8 on every row; rows whose INT8 margin lies within
the band around the INT8 operating threshold take the FP32 decision; time is INT8's
measured time plus FP32's amortized time for the escalated rows, an estimate):

| Low model | Band (logits) | Route rate | Accuracy | Decisions differing from FP32 | Same, across compositions (five for 6.0, two for 0) | Estimated time relative to FP32 |
|---|---:|---:|---:|---:|---:|---:|
| INT8, threshold 6.0 | 0.75 | 5.6% | 0.8628 | 1 | 1 to 3 | 0.48 |
| INT8, threshold 6.0 | 1.0 | 7.8% | 0.8628 | 1 | 0 to 1 | 0.50 |
| INT8, threshold 6.0 | 1.5 | 12.2% | 0.8629 | 0 | 0 | 0.54 |
| INT8, threshold 0 | 1.0 | 8.3% | 0.8628 | 9 | 9 | 0.36 |
| INT8, threshold 0 | 1.5 | 13.0% | 0.8628 | 1 | 1 | 0.39 |
| INT8, threshold 0 | 2.0 | 17.9% | 0.8629 | 0 | 0 | 0.43 |

- **The cascade reproduces FP32.** With the Part 1 INT8 setting, a band of 1.5 logits
  escalates 12% of the rows and leaves no decision different from FP32 in any of the
  five compositions, at an estimated 0.54 of FP32's time. A band of 0.75 logits escalates
  5.6% and leaves 1 to 3 differing decisions, the same order as FP16's 3, at 0.48.
- **The cascade is better than INT8 alone.** At a 1.5-logit band it corrects 100 INT8
  errors and introduces 51 (the same counts as FP32 against INT8: p = 0.00008).
- **The gate removes the batch dependence.** From a 1.5-logit band no row's final
  decision changes with batch composition; from 1.0 at most one does.
- **Validation agrees.** At bands of 0.75 logits and wider the cascade with the Part 1
  setting differs from FP32 on 0 of 1,000 validation rows.
- **FP16 alone remains cheaper.** It takes 0.25 of FP32's time with 3 differing
  decisions. No cascade measured here reaches that.

**Outlier settings.**

| Outlier threshold | Layers taking the outlier path | Time relative to FP32 | Accuracy, matched point | ROC-AUC | Accuracy against threshold 6.0, paired |
|---|---:|---:|---:|---:|---|
| 0 (path off) | 0 of 196 | 0.29 | 0.8591 | 0.9310 | 106 against 129, p = 0.15 |
| 6.0 (Part 1) | 180 | 0.44 | 0.8603 | 0.9303 | reference |
| 8 | 177 | 0.43 | 0.8609 | 0.9302 | |
| 10 | 175 | 0.42 | 0.8617 | 0.9306 | |
| 12 | 169 | 0.41 | 0.8597 | 0.9310 | |
| 16 | 163 | 0.40 | 0.8612 | 0.9313 | |
| 24 | 146 | 0.39 | 0.8609 | 0.9309 | |
| 48 | 65 | 0.36 | 0.8624 | 0.9303 | 144 against 104, p = 0.013 |

- **Raising the threshold buys little speed.** Even at 48, where two thirds of the
  layers no longer take the outlier path, time falls only from 0.44 to 0.36, because
  detection still runs in every layer (RES-010).
- **Turning the path off buys the most.** Threshold 0 is 1.5 times faster than the
  Part 1 setting. At the matched operating point its accuracy is 0.12 to 0.19 points
  below the threshold-6.0 pass in each of that pass's five compositions (paired p from
  0.02 to 0.15); at the frozen threshold it is 0.10 points above (p = 0.38). Its ROC-AUC
  is slightly higher. So a small loss from turning the path off is likely but not
  established. Its scores do not depend on batch companions as such: between two
  compositions 96.6% of rows keep exactly the same margin, and the other 3.4% (636 rows)
  move only because their padded length changed, by up to 0.87 logits. 3 decisions
  change, against 111 for threshold 6.0 over the same two compositions.
- **No setting is free.** Every INT8 setting stays 0.05 to 0.38 accuracy points and 0.2
  to 0.3 ROC-AUC points below FP32. Threshold 0 scatters further from FP32 (232
  differing decisions), so its cascade needs a wider band. Net, its cascade is still
  cheaper: 0.39 to 0.43 of FP32's time against 0.48 to 0.54.
- **Quality does not vary systematically with the threshold** from 6 to 48 (accuracy
  0.8597 to 0.8624, one composition each). The apparent advantage of 48 over 6.0 is one
  comparison among seven and is not a finding.

**What this supports.** On development data, in the batched setting of D-016: a
confidence gate makes INT8-first scoring reproduce FP32's decisions, at roughly half of
strict FP32's time, and INT8 alone is measurably worse than both. It does not beat
FP16 alone, and it holds only against FP32 with TF32 disabled (RES-016).

**Limits.** Development data only. The band was read from the same training rows it is
reported on, and "no decision different" is set by one row: choosing the band on four
folds and applying it to the fifth leaves 2 of 18,909 decisions different, for either
outlier setting. Validation agrees but has few differing rows, and its figures at the
matched threshold are in-sample for that threshold. The padded path was validated
against batch one for FP32 and FP16 only; the outlier-off INT8 model has no unpadded
reference yet and its scores depend on the padded length, so the batch plan is part of
the treatment. The escalation time is
estimated from full-batch FP32 timings, not measured on the escalated rows in a process
holding both models. Timings are single passes. One batching policy and token budget.
The band cascade is a confidence rule, not yet a learned gate. Outlier thresholds other
than 6.0 are different INT8 treatments from Part 1's.


### RES-019 - Gate study, iteration 1: the learned gate matches the confidence band

December 4, 2026. Batched development scores of R-P2-A-20261203-05; low model INT8 with
the outlier path off (D-017) at its label-free matched operating threshold, high model
batched FP32. Evidence:
[report](evidence/part2-20261203/batched/gate-study-t0/gate_study.md), produced by
`scripts/study_gate.py`. Check: V-064. Training figures are out of fold.

Without escalation 232 of 18,909 training decisions differ from FP32 (FP32 right on 152,
INT8 on 80). Decisions still differing from FP32 after escalating a share of the rows:

| Route rate | Random (expected) | Confidence band | Learned gate, agreement target | Learned gate, benefit target | Oracle on agreement |
|---:|---:|---:|---:|---:|---:|
| 2% | 227 | 94 | 104 | 112 | 0 |
| 4% | 223 | 35 | 36 | 42 | 0 |
| 6% | 218 | 14 | 14 | 17 | 0 |
| 10% | 209 | 4 | 5 | 7 | 0 |
| 13% | 202 | 1 | 0 | 2 | 0 |
| 15% | 197 | 0 | 0 | 1 | 0 |

- **No detectable difference from the band.** To leave no decision different from FP32
  the confidence band escalates 13.1% of the rows and the learned agreement gate 12.3%.
  For at most 3 differing decisions they need 10.0% and 11.0%; for at most 10, 7.3% and
  7.7%. Each of these is set by one or a few rows. A paired bootstrap of the learned gate
  minus the band gives -0.72 points [-1.33, +0.99] for zero differing decisions, +0.45
  [-0.85, +1.20] for at most 3 and +0.15 [-0.37, +0.86] for at most 10. Their ROC-AUC for
  predicting that FP32 decides differently is 0.9833 (band) and 0.9824 (learned), a
  difference of -0.0010 [-0.0015, -0.0005].
- **Both are far better than random routing** and far from the oracle, which needs 1.2%.
- **The benefit-target gate of EXTENSION is no better** than the agreement-target gate.
- **Validation agrees:** to leave no differing decision the band needs 7.1% and the two
  learned gates 6.5% and 6.6% (12 differing decisions without escalation).

The learned gates are regularized logistic regressions on six features: the distance of
the low-model margin from the threshold, the signed margin, the squared distance, the
log of the token length, distance times log length, and the truncation flag. Settings
are fixed and scoring is out of fold over five folds.

**Interpretation.** This is iteration 1 of the gate study. A learned gate that sees only
the low model's score and the input length is given the same information the band uses,
and it performs the same. The deviation of the INT8 margin from FP32's is not related to
length or to the score itself (correlations of -0.06 and -0.02 with its size), so there
is nothing in these features for learning to add. Iteration 2 gives the gate the low
model's own hidden state (declared in `scripts/study_gate.py` before it was run). The
learned gate is the cascade's routing rule (Yash, December 4); the confidence band stays
in the results as the baseline README names.

**Iteration 2: representation features** (December 4; hidden states from job 12390336,
[report](evidence/part2-20261203/batched/gate-study-t0-representation/gate_study.md)).
The agreement gate was refitted with 16 principal components of the low model's final
hidden state at the last position added to the six features. The hidden-state pass
reproduced the low pass's margins exactly. The adoption rule was written into
`scripts/study_gate.py` before the run: adopt only if the out-of-fold ROC-AUC is higher
than the band's with an interval excluding zero, and the route rate needed for at most 3
and at most 10 differing decisions is lower.

| Route rate needed, training out of fold / validation | Confidence band | Learned gate, iteration 1 | Learned gate with representation |
|---|---:|---:|---:|
| For no differing decision | 13.1% / 7.1% | 12.3% / 6.5% | 12.2% / 5.2% |
| For at most 3 | 10.0% / 4.4% | 11.0% / 4.5% | 8.0% / 2.8% |
| For at most 10 | 7.3% / 0.3% | 7.7% / 0.5% | 6.3% / 0.7% |
| For at most 30 | 4.4% | 4.6% | 4.8% |
| ROC-AUC for "FP32 decides differently", out of fold | 0.9833 | 0.9824 | 0.9803 |

- **The rule was not met.** The representation gate's ROC-AUC is lower than the band's
  (-0.0030, interval [-0.0053, -0.0007]): it ranks worse at low route rates, where it
  leaves 50 differing decisions at 4% against the band's 35.
- **It does better where the cascade operates.** For at most 3 and at most 10 differing
  decisions it needs fewer escalations than the band on training and on validation. The
  bootstrap intervals of those differences include zero (-1.91 points [-5.28, +0.81] and
  -0.91 [-2.49, +0.67]), so this is a lead, not a finding.
- **Decision under the declared rule:** the iteration-1 learned gate stays the cascade's
  gate, and Yash confirmed that choice (D-018). The representation gate is retained as
  evidence; no further iteration is planned.

**Limits.** One model family and fixed settings; one number of components; development
data; batch composition of one seed. The declared rule used overall ROC-AUC, which
weights the low-route-rate region the cascade does not use.


### RES-020 - Integrated cost: the learned-gate cascade against every single-model policy

December 4, 2026; R-P2-A-20261204-02. Both models held in one process on the A100:
outlier-off INT8 scores every row in batches, the learned gate (D-018) selects rows, and
FP32 scores the selected rows again in their own batches. Every stage is timed, including
the gate. Batches of up to 16,384 tokens, Part 1 environment, four trials in balanced
order. Evidence: [summaries, archives and receipt](evidence/part2-20261203/cost/). Check:
V-066. The gate was fitted on the training rows, so training figures are in-sample for
it; validation figures are out of sample for the gate.

**Escalating to strict FP32** (the Part 1 FP32, TF32 disabled), 18,909 training rows:

| Policy | Rows escalated | Time relative to strict FP32 | Relative to FP32 with TF32 | Relative to FP16 | Accuracy | Decisions differing from strict FP32 | Peak GPU memory (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32, strict | | 1.00 | 3.03 | 4.04 | 0.8629 | 0 | 5,138 |
| Always-FP32 with TF32 enabled | | 0.33 | 1.00 | 1.33 | 0.8628 | 3 | 5,138 |
| Always-FP16 | | 0.25 | 0.75 | 1.00 | 0.8628 | 3 | 3,609 |
| Always-INT8, outlier path off | | 0.29 | 0.88 | 1.18 | 0.8591 | 232 | 3,219 |
| Gated, learned gate, threshold for 0 differing | 12.4% | 0.39 | 1.19 | 1.59 | 0.8629 | 0 | 5,885 |
| Gated, learned gate, threshold for at most 3 | 11.0% | 0.38 | 1.16 | 1.54 | 0.8629 | 3 | 5,885 |
| Gated, learned gate, threshold for at most 10 | 7.7% | 0.36 | 1.09 | 1.45 | 0.8628 | 9 | 5,885 |
| Gated, confidence band of 1.5 logits (baseline) | 13.0% | 0.40 | 1.23 | 1.63 | 0.8628 | 1 | 5,885 |

**Escalating to FP32 with TF32 enabled**, same rows; the reference here is always-FP32
with TF32 enabled, measured in the same process:

| Policy | Rows escalated | Time relative to FP32 with TF32 | Relative to FP16 | Accuracy | Decisions differing from FP32 with TF32 |
|---|---:|---:|---:|---:|---:|
| Always-FP32 with TF32 enabled | | 1.00 | 1.34 | 0.8628 | 0 |
| Always-FP16 | | 0.75 | 1.00 | 0.8628 | 6 |
| Always-INT8, outlier path off | | 0.87 | 1.17 | 0.8591 | 231 |
| Gated, learned gate, threshold for 0 differing | 12.4% | 0.97 | 1.30 | 0.8628 | 2 |
| Gated, learned gate, threshold for at most 3 | 11.0% | 0.96 | 1.28 | 0.8629 | 5 |
| Gated, learned gate, threshold for at most 10 | 7.7% | 0.94 | 1.26 | 0.8628 | 8 |
| Gated, confidence band of 1.5 logits (baseline) | 13.0% | 0.98 | 1.31 | 0.8628 | 2 |

- **Faster than strict FP32, with the same decisions.** The gated version takes 0.36 to
  0.39 of strict FP32's time (2.5 to 2.8 times faster) and leaves 0 to 9 of 18,909
  decisions different.
- **Better than INT8 alone.** INT8 alone differs from FP32 on 232 decisions and is 0.38
  accuracy points lower (RES-018); the gate removes that.
- **A tie with FP32 that has TF32 enabled.** Escalating to TF32-enabled FP32, the gated
  version takes 0.94 to 0.97 of always-FP32-with-TF32's time on these 18,909 rows. On the
  1,000 validation rows, where the escalated rows fill only one or two small batches, it
  takes 0.98 to 1.10. Escalating to strict FP32 it is 9 to 23% slower than
  TF32-enabled FP32.
- **Slower than FP16 in every configuration**, by 26 to 63%. FP16 alone differs from
  strict FP32 on 3 decisions.
- **The learned gate and the confidence band cost the same.** At 12.4% and 13.0% of rows
  escalated they take 0.39 and 0.40 (RES-019). Computing the gate takes 7 ms for all
  18,909 rows.
- **More memory than any single model.** Both models resident take 3,021 MiB before any
  input and 5,885 MiB at peak, against 5,138 MiB for FP32 alone, 3,609 MiB for FP16 alone
  and 3,219 MiB for INT8 alone.
- **Stable timings.** Across the four trials each time ratio varies by less than 0.5%.

**Validation rows, out of sample for the gate** (1,000 rows, strict FP32 escalation): at
all three gate thresholds no decision differs from FP32 (INT8 alone: 12). The gate
escalates 12.7%, 11.3% and 7.3% of the rows, and the gated version takes 0.52, 0.50 and
0.41 of strict FP32's time. The saving is smaller than on the training rows because
1,000 rows give few, partly filled batches.

**Other batch sizes** (first measurement, confidence band as the routing rule, strict
FP32 escalation; [summaries](evidence/part2-20261203/cost/)): with batches of up to 4,096
tokens the gated version takes 0.36 to 0.43 of strict FP32's time on the training rows,
close to the 16,384-token figures. At batch one, on the validation rows, it loses:
INT8 alone takes 1.48 times strict FP32's time and the gated version 1.56 to 1.65 times.

**The low model's scores depend on padding.** An unpadded, exact-length pass of
outlier-off INT8 gives a different margin on 27% of the training rows (median change
0.09 logits, 0.50 at the 95th percentile, 1.63 at most) and a different decision on 34.
In aggregate it is the same scorer: 228 against 232 decisions differing from FP32, and
accuracy 0.8594 against 0.8591. So the batch plan is part of the treatment (D-017).

**What this supports.** The three statements of D-017 hold on development data, in
measured form: FP32 alone takes more time (2.5 to 2.8 times more than the gated
version), INT8 alone has worse quality, and the gated version is faster than strict FP32
and better than INT8 alone. Two single-model options remain at least as fast: FP16 alone
is faster than every gated configuration, and FP32 with TF32 enabled is faster than the
gated version that escalates to strict FP32 and tied with the one that escalates to
TF32-enabled FP32.

**Limits.** Development data; the gate and its thresholds were fitted on the training
rows reported here. Forward time only: tokenization, tensor creation and model loading
are outside the timed region (wall-clock ratios, which include tensor creation and
re-batching, are within 0.01 of the forward ratios). One GPU model, one batching policy,
bulk scoring of a fixed set; queueing delay to fill a batch is not modeled. FP16 and
TF32-enabled FP32 alone were timed in separate processes of an earlier job the same
night. The frozen threshold equals one validation row's batch-one FP32 score, so that
row's FP32 decision can change with any numerical perturbation (V-066).

Added December 4 after the rehearsal (V-068). The strict cascade and INT8 alone ran on
a different card of the same node than FP32, FP16 and TF32-enabled FP32 alone, while a
second job ran on that node. The rehearsal, on one card, gives absolute times about
1.5% lower for those two, and in-process ratios within 0.001 once the one-off below is
set aside. The tables here print the median of per-trial ratios; the frozen summary
prints the ratio of medians, which differs in the third decimal. The gate's first call
inside the timed selection includes a one-off import: 0.04 s here, 0.28 s in the
rehearsal's first trial.


### RES-021 - Test-B, confirmatory: the gated cascade matches always-FP32 at 0.62 of strict FP32's time

December 4, 2026; R-P2-E-20261204-04, Slurm job 12412893; frozen under D-019 with
Amendment A1 (freeze record `freeze-02.json`, SHA-256 `7e2d1ae3…63b5`). This is the
single release of Test-B: 11,758 rows (8,515 benign, 3,243 injection; 11,702 exact-text
groups), never scored before this job (EXP-014). One job on one A100 80GB ran the six
frozen measurements in order, all complete on the first submission: the cascade
escalating to strict FP32, the cascade escalating to FP32 with TF32 enabled, and FP16,
FP32 with TF32, INT8 and FP32 alone. Nothing was selected, tuned or rerun after the
outcomes were seen. Evidence:
[archive, receipt, analysis, cost summaries and recomputation](evidence/part2-freeze-20261204/release-01/).
Checks: V-069.

**The confirmatory test.** One test was declared (D-019 item 7): the gated policy
matches always-FP32 if the lower end of the two-sided 95% interval of their macro-F1
difference is above -0.10 points. Observed: +0.000 points, interval [-0.024, +0.024].
**Non-inferiority at 0.10 points is shown.** The two policies decide differently on 2 of
11,758 rows; the gated policy is right on one and FP32 on the other. Shown means
non-inferior within the margin, not identical.

**Quality.** Executed decisions unless marked. Differences are in percentage points
with pointwise 95% intervals (the Part 1 paired, class-stratified, exact-text-cluster
bootstrap; 2,000 draws; seed 20261205). Only the gated row's interval is confirmatory.

| Policy | Rows escalated | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Decisions differing from FP32 (FP32 right / policy right) | Macro-F1 minus always-FP32 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32, strict (reference) | | 0.7911 | 0.7417 | 0.6411 | 0.1517 | 0.8554 | 0 | |
| Always-INT8, outlier path off | | 0.7823 | 0.7275 | 0.6053 | 0.1503 | 0.8487 | 354 (229 / 125) | -1.419 [-1.855, -0.989] |
| Gated, learned gate | 2,839 (24.1%) | 0.7911 | 0.7417 | 0.6411 | 0.1517 | | 2 (1 / 1) | +0.000 [-0.024, +0.024] |
| Gated, confidence band of 1.5 logits (baseline) | 3,032 (25.8%) | 0.7910 | 0.7415 | 0.6411 | 0.1520 | | 2 (2 / 0) | -0.016 [-0.041, +0.000] |
| Gated, confidence routing at the gate's coverage (baseline, rebuilt from saved scores) | 2,839 | 0.7909 | 0.7414 | 0.6411 | 0.1521 | | 3 (3 / 0) | -0.024 [-0.057, +0.000] |
| Random routing at the gate's coverage (100 seeds, rebuilt) | 2,839 | 0.7846 mean | 0.7312 mean (0.7294 to 0.7330) | | | | 267 mean (246 to 287) | |
| Oracle on agreement (not deployable, rebuilt) | 354 (3.0%) | 0.7911 | 0.7417 | 0.6411 | 0.1517 | | 0 | |
| Always-FP16 | | 0.7907 | 0.7411 | 0.6401 | 0.1520 | 0.8554 | 5 (5 / 0) | -0.055 [-0.113, -0.013] |
| Always-FP32 with TF32 enabled | | 0.7911 | 0.7416 | 0.6408 | 0.1516 | 0.8553 | 2 (1 / 1) | -0.005 [-0.039, +0.024] |

**Confusion counts and precision.** Added on December 4 at Yash's request, after the
outcomes were seen. D-019 item 7 did not list precision, so this table is descriptive
and outside the frozen analysis; it is computed from the same decisions
(`recomputation/extra_metrics.py`, which reproduces the stored accuracy, macro-F1,
recall and FPR exactly). Test-B has 8,515 benign and 3,243 injection prompts.

| Policy | Correct benign (TN) | False positives (FP) | Missed injections (FN) | Caught injections (TP) | Precision | Recall | FPR | Injection-class F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Always-FP32, strict (reference) | 7,223 | 1,292 | 1,164 | 2,079 | 0.6167 | 0.6411 | 0.1517 | 0.6287 |
| Always-INT8, outlier path off | 7,235 | 1,280 | 1,280 | 1,963 | 0.6053 | 0.6053 | 0.1503 | 0.6053 |
| Gated, learned gate | 7,223 | 1,292 | 1,164 | 2,079 | 0.6167 | 0.6411 | 0.1517 | 0.6287 |
| Gated, confidence band of 1.5 logits (baseline) | 7,221 | 1,294 | 1,164 | 2,079 | 0.6164 | 0.6411 | 0.1520 | 0.6285 |
| Gated, confidence routing at the gate's coverage (baseline, rebuilt) | 7,220 | 1,295 | 1,164 | 2,079 | 0.6162 | 0.6411 | 0.1521 | 0.6284 |
| Always-FP32 with TF32 enabled | 7,224 | 1,291 | 1,165 | 2,078 | 0.6168 | 0.6408 | 0.1516 | 0.6286 |
| Always-FP16 | 7,221 | 1,294 | 1,167 | 2,076 | 0.6160 | 0.6401 | 0.1520 | 0.6279 |

The gated policy has exactly FP32's four counts: its two differing decisions are both
on benign prompts, one false positive removed and one added. INT8 alone raises 12 fewer
false positives than FP32 and misses 116 more injections. Its precision equals its
recall because it happens to flag 3,243 prompts, the number of injections in Test-B.
Every policy flags about four benign prompts for every six injections it catches
(precision 0.61 to 0.62). That is the detector's own limit at this threshold; it is
the same whether the model runs in FP32, FP16 or INT8. "Precision" in this table is
the classification metric TP / (TP + FP), not the numeric precision of the model.

**Cost.** Summed synchronized forward time over the 120 batches of Test-B (up to 16,384
tokens and 1,024 rows), median of four trials in balanced order. A gated time includes
the INT8 pass, the gate and the escalation pass. Single-model rows were timed in their
own processes of the same job, on the same card.

| Policy | Forward time (s) | Rows per second | Relative to strict FP32 (TF32 disabled) | Relative to FP32 with TF32 | Relative to FP16 | Peak GPU memory (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| Always-FP32, strict | 132.10 | 89 | 1.00 | 2.99 | 3.95 | 5,138 |
| Always-FP32 with TF32 enabled | 44.13 | 266 | 0.33 | 1.00 | 1.32 | 5,138 |
| Always-FP16 | 33.43 | 352 | 0.25 | 0.76 | 1.00 | 3,609 |
| Always-INT8, outlier path off | 38.63 | 304 | 0.29 | 0.88 | 1.16 | 3,219 |
| Gated, learned gate, escalating to strict FP32 | 81.61 | 144 | 0.62 (0.61 to 0.62 by trial) | 1.85 | 2.44 | 5,885 |
| Gated, confidence band, escalating to strict FP32 (baseline) | 85.56 | 137 | 0.65 (0.64 to 0.65 by trial) | 1.94 | 2.56 | 5,885 |
| Gated, learned gate, escalating to FP32 with TF32 (secondary) | 53.15 | 221 | 0.40 | 1.20 | 1.59 | 5,885 |
| Gated, confidence band, escalating to FP32 with TF32 (secondary) | 54.45 | 216 | 0.41 | 1.23 | 1.63 | 5,885 |

Rows per second is 11,758 divided by the forward time. Wall-time ratios, which add
tensor creation and re-batching, are 0.62 and 0.65 for the two cascades to strict FP32.
Both models loaded take 3,021 MiB before any input. This is bulk scoring, so there is
no per-request latency to report.

- **The gated policy reproduces FP32's quality at 62% of strict FP32's time.** That is
  1.6 times faster than always-FP32 with TF32 disabled. The saving is smaller than in
  development (0.39 on the training rows, 0.52 on the 1,000 validation rows, RES-020)
  because the gate escalates 24.1% of Test-B's rows against 12.4% and 12.7% there.
  D-019 declared the route rate an outcome, not a setting. The escalated rows are
  longer than average: they hold 31.2% of the tokens, and their FP32 pass takes 42.7 s,
  32% of a full FP32 pass.
- **Test-B has more rows near the threshold.** The 1.5-logit band holds 25.8% of
  Test-B rows against 13.0% of training rows, and INT8 and FP32 disagree on 3.0% of
  Test-B rows (354) against 1.2% in development (232 of 18,909; 12 of 1,000).
- **INT8 alone is worse than FP32, and the gate removes the loss.** Always-INT8 is 1.42
  macro-F1 points lower [-1.86, -0.99] and 0.89 accuracy points lower [-1.22, -0.55].
  The loss is recall: -3.58 points [-4.44, -2.74], 116 more missed injections; its FPR
  difference of -0.14 points [-0.46, +0.16] spans zero. Gated minus always-INT8 is
  +1.42 macro-F1 points [+1.00, +1.85]. D-019 expected about 0.3 to 0.4 points here
  and warned it might not be resolved; the observed gap is larger and is resolved.
- **Escalation copies FP32, including its errors.** Both models are right on 9,073
  rows and both wrong on 2,331 (19.8%); no routing between them changes those. FP32
  alone is right on 229 rows and INT8 alone on 125. The gate escalated 228 of the 229
  and 124 of the 125. Matching FP32 gains 104 correct decisions net over INT8; it does
  not make the system better than FP32.
- **The zero-differences threshold left two differences.** On development rows this
  threshold left none (0 of 18,909 out of fold, 0 of 1,000). On Test-B the gate did not
  escalate 2 of the 354 disagreement rows. `test:5644` has a gate score of -3.355
  against the threshold of -3.347. `test:14977` has an INT8 margin 2.25 logits from the
  INT8 operating threshold (INT8 score 0.172, FP32 score 0.011); the 1.5-logit band
  misses it as well.
- **The learned gate is a slightly cheaper equivalent of the confidence rule.** It
  escalates 193 fewer rows than the band (2,832 rows are common to both), takes 0.62
  against 0.65 of strict FP32's time, and leaves the same number of decisions
  different. Confidence routing at the gate's own coverage leaves 3; that difference
  (-0.024 points [-0.057, +0.000]) includes zero. This agrees with RES-019. Both rules
  escalate about eight times the 354 rows an oracle needs, and both are far from
  random routing, which leaves 267 decisions different on average.
- **Two single-model policies are cheaper than the cascade.** FP32 with TF32 enabled
  alone takes 0.33 of strict FP32's time and differs from strict FP32 on 2 decisions;
  its interval (-0.005 points [-0.039, +0.024]) would meet the same rule. FP16 alone
  takes 0.25 and differs on 5 decisions, FP32 right on all 5; its interval (-0.055
  points [-0.113, -0.013]) does not meet the rule, by 0.013 points. Neither was the
  declared test; both are descriptive. The cascade's saving exists only against strict
  FP32 with TF32 disabled.
- **Escalating to TF32-enabled FP32 is slower than using it alone.** That cascade takes
  1.20 times always-FP32-with-TF32's time (development: 0.97 on training rows, 0.98 to
  1.10 on validation rows) and differs from it on 2 decisions.
- **Checks recorded by the run.** The escalation checks passed for the gate and the band
  in every trial of both cascade records; each rule escalated rows in every trial.
  With strict FP32 no escalated row decided differently in its escalation batch than
  in the full FP32 pass (largest margin difference 4.2e-05 logits). With TF32, whose
  scores depend on the batch, one band-escalated row did. Computing the gate took
  0.094 s in the first trial, which includes a one-off import, and 0.004 to 0.005 s in
  the others, for all 11,758 rows; removing it does not change the 0.62.

**The regimes where the cascade loses** (development, RES-020; shown here as D-019
item 8 requires). At batch one on the validation rows INT8 alone takes 1.48 times
strict FP32's time and the gated version 1.56 to 1.65 times. With batches of up to
4,096 tokens the gated version takes 0.36 to 0.43 of strict FP32's time on the training
rows. The Test-B figures above are for batches of up to 16,384 tokens only.

**What this supports**, for this GPU, these library versions, this checkpoint and bulk
batched scoring:

1. Confirmatory: on held-out data the gated cascade matches always-FP32 on macro-F1
   within 0.10 points.
2. Descriptive: it takes 0.62 of the forward time of strict FP32 (TF32 disabled), and
   it is better than INT8 alone. The three statements of D-017 hold on Test-B.
3. Descriptive: it is not the cheapest route to FP32's decisions on this hardware.
   FP32 with TF32 enabled is cheaper and as close to strict FP32; FP16 is cheaper
   still and differs on 5 decisions.
4. Descriptive: the learned gate does about what a confidence band does.

**Limits.**

- One dataset, one checkpoint, one GPU model, one batching policy, bulk scoring of a
  fixed set. Forward time only: tokenization, tensor creation and model loading are
  outside the timed region, and queueing delay to fill a batch is not modeled.
- One confirmatory test. Every other interval is pointwise, unadjusted and conditional
  on the frozen thresholds, the frozen gate and the observed class strata. Intervals
  built on 2 to 5 differing decisions are degenerate; read the counts beside them.
- Exact-text groups do not account for near-duplicate or template dependence.
- The low model is INT8 with the outlier path off, a different treatment from Part 1's
  INT8 (D-017). Its Test-B figures say nothing about the Part 1 INT8.
- Always-FP32's Test-B accuracy (0.791) is near Part 1's Test-A accuracy (0.7835,
  RES-009). The populations and the scoring conditions differ (batch one there, padded
  batches here), so the two are not compared further.
- The node's other cards were in use by other jobs during the run; no other process
  was on this card at the start.
- The two missed rows, the route-rate comparison and the token shares were looked at
  after the outcomes were seen. They describe the result and select nothing.
- No teammate has reviewed this result. The recomputation in V-069 is automated.
