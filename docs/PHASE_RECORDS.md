# Phase completion records

This file is the evidence ledger for the phases defined in [ROADMAP.md](ROADMAP.md).
The linked roadmap section owns each phase's tasks, dependencies and completion criteria;
this record stores what actually happened and what the next phase can reuse. Current
session state and the next task are summarized in [STATUS.md](STATUS.md).

## Completion ledger

Part 1 is complete through P1-E. Part 2 is complete through P2-E and was merged into
`main` on December 5 (D-020), with automated review only: no teammate has yet reviewed
the Part 2 code or results. Phase F is ready for submission. A blank closeout reference
means no completion evidence is recorded, not that the requirements have passed.

| Phase and authoritative plan | Status | Closeout / evidence reference |
|---|---|---|
| [P1-A - Asset and data audit](ROADMAP.md#p1-a--asset-data-and-evaluation-design-audit) | Complete, 2026-11-17 | P1-A closeout below; V-008 through V-038 establish asset/data/input scope |
| [P1-B - Components and pilot](ROADMAP.md#p1-b--reusable-components-and-a-small-real-pilot) | Complete for unpadded batch-one pilot, 2026-11-17 | P1-B closeout below; D-012, V-039 through V-042, RES-004 and complete three-treatment bundle |
| [P1-C — Main-protocol freeze](ROADMAP.md#p1-c--analysis-implementation-and-main-protocol-freeze) | Complete, 2026-12-01 | D-014, V-049/V-050 and the P1-C closeout below |
| [P1-D — Main benchmark](ROADMAP.md#p1-d--main-benchmark-and-analysis) | Complete, 2026-12-01 | R-P1-D-20261201-01, RES-009 and V-052 |
| [P1-E — Part 1 closeout](ROADMAP.md#p1-e--part-1-closeout-and-knowledge-transfer) | Complete, 2026-12-01 | Part 1 transfer inventory below |
| [P2-A — Benefit and objective](ROADMAP.md#p2-a--benefit-characterization-and-research-objective) | Complete, 2026-12-04, on branch `yash/part2-gate-study` | Part 2 closeout below; RES-010 through RES-017, D-016, D-017; the December 3 interim record is kept |
| [P2-B — Routing baselines](ROADMAP.md#p2-b--transparent-routing-baselines) | Complete, 2026-12-04 | Part 2 closeout below; RES-018, V-063 |
| [P2-C — Learned-gate development](ROADMAP.md#p2-c--learned-gate-and-diagnostic-iterations) | Complete, 2026-12-04 | Part 2 closeout below; RES-019, D-018, V-064, V-065 |
| [P2-D — System and final freeze](ROADMAP.md#p2-d--integrated-system-full-cost-measurement-and-policy-freeze) | Complete, 2026-12-04 | Part 2 closeout below; RES-020, D-019 with Amendment A1, `freeze-02.json`, V-066 through V-068 |
| [P2-E — Confirmation](ROADMAP.md#p2-e--confirmatory-evaluation-and-tradeoff-interpretation) | Complete, 2026-12-04; human review pending | Part 2 closeout below; R-P2-E-20261204-04, RES-021, V-069, EXP-014 |
| [F — Final delivery](ROADMAP.md#f--reproducibility-and-final-delivery) | Ready for submission, 2026-12-05; submission and human review open | Phase F record below; V-070, D-020 |

## Phase closeout template

### [Phase ID] — [title]

- **Owner / reviewer / closeout date:** [actual values]
- **Status:** [not started / in progress / blocked / ready for review / complete / reopened]
- **Inputs read and reused:** [previous closeout, decision, asset, run and result references]
- **Acceptance criteria assessed:** [link to roadmap/protocol criteria and any approved amendment]
- **Outputs produced:** [artifact locations, versions/hashes and related record IDs]
- **Correctness and validity evidence:** [validation IDs; scope of established and unverified behavior]
- **Main findings:** [result IDs with uncertainty, or verified implementation findings]
- **Unresolved limitations:** [claim limitations, known issues and open-question IDs]
- **Data exposure at closeout:** [exposure-log reference and evaluation populations still protected]
- **Protocol or conclusion changes:** [decision IDs, invalidated runs/results and downstream effects]
- **Reusable work:** [functions/interfaces, audited inputs, prediction caches, configurations,
  analysis and profiling outputs; actual artifact references]
- **Reuse conditions:** [compatible settings/populations, assumptions and required revalidation;
  a result on one evaluation set is not automatically a result on another]
- **Required next-phase reads:** [specific record and artifact IDs sufficient to recover the context]
- **Next bounded task and owner:** [explicit task, or unassigned owner]
- **Completion decision:** [reviewer rationale, satisfied criteria and any remaining conditions]

The template describes fields to populate; placeholders are not evidence. The P1-E closeout
must cover the Part 1 transfer inventory specified in ROADMAP. Freeze-phase records must link
the exact frozen artifacts and applicable exposure record, not merely say that a freeze occurred.

## Reopening and supersession

When later evidence invalidates a closeout, change its ledger status to reopened and append
a reopening record containing the triggering finding, affected acceptance criteria,
downstream runs/results, recovery task and replacement evidence required. Preserve the
previous closeout with its superseded status and link the new record from it. An altered
frozen configuration cannot silently inherit the old result tables or completion decision.

## P1-A closeout - Asset, data and evaluation-design audit

- **Date/owner/review:** November 17, 2026, America/New_York; coordinating agent at Yash's request, with separate automated source, data, code, native-output and phase-evidence reviews. No unperformed human implementation/review is claimed. D-009 permits continuation without teammate attestations.
- **Status/decision:** Complete. The coordinating review accepts the independently supported [completion facts](evidence/p1a-closeout-20261117.json) and final checklist in `outputs/runtime-20261117/phase-review/p1a-final-assessment.md`. Earlier conditional assessments remain preserved; actual D-011 evidence resolved their remaining all-split token-length item.
- **Inputs:** README scope and D-001 through D-011; RESEARCH_PROTOCOL; ASSET-001/002; fixed source/data identities and exposures. No model performance influenced source eligibility or A/B construction.

| ROADMAP requirement | Evidence establishing completion |
|---|---|
| Resolve selected identities, access, schema, head labels and preprocessing requirements | ASSET-001/002, V-022, V-034/V-035: immutable data/model/tokenizer revisions, authenticated seven-file/header verification, actual native configuration and tokenizer behavior. Injection index 1 and two-row F16 head descriptor [2,1024] are established; full weight loading remains P1-B. |
| Audit all source rows, labels, groups, conflicts and lengths; implement eligibility | V-008/V-011, V-019/V-021, V-026/V-027, V-034 through V-038: all 43,425 original IDs/rows; exact-group isolation and no exclusions; all-split character/byte and token-length accounting. Raw sources/labels unchanged. |
| Construct Test-A/Test-B before model performance | D-008 and SPLIT-001 through SPLIT-004, independently checked: 11,758 rows per test subset, 8,515 benign/3,243 injection each, whole-group integrity and zero cross-population exact-group intersections. No outcome-driven allocation. |
| Specify administrative access, exposure and reserved evaluation protection | D-006/D-009/D-011; EXP-001 through EXP-007; fixed role/access manifests and early guarded development input loading. Official-test token processing was separately approved and aggregate-only. No classifier or test performance was accessed/released. |
| Define usable component/artifact contracts and next task | ARCHITECTURE v1, checked evaluator, hash-bound input loader and native audits. Exact expected IDs, label/score semantics, source hashes, role boundaries and failure/complete states support the P1-B proposal below. |

### Established facts and reuse inventory

- **Sources:** PromptShield `a5234cb1f5cdb256600cab64b8c961195b5e8404`; Sentinel/tokenizer `05ff9bfd1f28c5228e53121d5ee4427bb5205212`. Audited original files/header and source hashes are ASSET-001/002; full checkpoint payload/checksum/loading is still a P1-B prerequisite.
- **Populations:** `outputs/contract-20261117/partitions-v2/`, with compact summary/access/identity hashes in DATA_REGISTRY. Eligible training 18,909 and validation 1,000; Test-A/Test-B 11,758 each. D-009 development access SHA `83dde0502e9aca5cfd000c5f6ec9631602db9f03a334a2f1a42d9ac3adc3e79b`. Original v1, authority-guard failure and corrected v2 are retained; population bytes remain identical.
- **Native development:** R-P1-A-20261117-07 successful job 11955247, retrieved under `outputs/runtime-20261117/attempt-04/`. V-035 independently checks all 19,909 rows, synthetic behavior and summary arithmetic. RES-003 owns length/truncation observations and the prior development-only pilot proposal.
- **Native official-test administration:** R-P1-A-20261117-08 job 11956265, retrieved under `outputs/holdout-prep-20261117/attempt-01/`. V-038 checks complete 23,516-row total-only histogram/statistics, source/runtime/package identity and85-test evidence. This is administrative access, not an untouched-file or performance claim.
- **Environment:** Approved Explorer CPU route, Python 3.13.5, Transformers 4.57.1/tokenizers 0.22.2. Exact package lock and setup/reuse hashes retained. Native source hashes match the audited official library. Windows native policy remains unchanged; GPU/PyTorch/bitsandbytes operation is not established by CPU success.
- **Software:** Reusable evaluator, source/contract audits, development input loader, tokenizer audits and role checks.85 tests pass locally and on the final Explorer job within recorded conditions. Input/string preservation, explicit wrapper settings and complete coverage are checked; predictions are not yet produced.
- **Retention:** Source/row/job artifacts remain local and in private scratch with hashes/receipts. Compact safe evidence and reproducible code are in Git. Scratch is not the durable sole copy; another teammate's access to ignored files is not assumed. Preserve failed attempts and unchanged source snapshots rather than recreating evidence silently.

### Limits and unrun work transferred to P1-B

No classifier weights were fully downloaded or loaded, no logits/scores/predictions exist,
and no precision treatment or model resource measurement has executed. Header/configuration
and tokenizer evidence do not establish model pooling/position equivalence or finite
inference. Unknown prior external exposure, annotation truth, near-duplicate/template
dependence and pretrained contamination remain disclosed limits, not invented clean history.
Support counts are not a power guarantee. Main threshold/endpoint/uncertainty/profile choices
and the P1-C freeze remain later work. Test-A/Test-B releases and the sequential full learned-gate
study are unchanged. Complete Part 1 before substantive Part 2 work.

### Next bounded task

Prepare the proposed 128-example eligible-training pilot in all three treatments, using
the exact checkpoint, a common verified GPU/runtime, explicit shared tokenization and
original unpadded batch one. Candidate cap 1024 comes from RES-003 development evidence
recorded before official-test token statistics. Make the full-weight download/integrity,
GPU compatibility, precision/head policy, matched schedule, provisional scoring threshold,
budget, failure handling and output manifests concrete before model execution. Obtain the
required approval for this model/GPU task; the proposal is not a main-study freeze. The
pilot must verify actual model loading, finite complete outputs and effective precision,
not assume quality or speed benefits. Read this closeout, RES-003, ARCHITECTURE, Q-004/Q-014
and the common protocol before P1-B. No prerequisite to wait for a teammate is introduced.

## P1-B closeout - Reproducible three-precision development pilot

**Disposition:** Complete for the original unpadded batch-one feasibility configuration,
November 17,2026. D-012 authorized the bounded work; V-039 through V-042 and RES-004 provide
actual checks/results. Independent automated reviews are labeled as such, not human review.
No main-protocol freeze or final quality/cost claim follows from this closeout.

| ROADMAP completion requirement | Observed evidence |
|---|---|
| Same semantic classifier task in all three intended treatments | Full pinned checkpoint checksum; same 128 training IDs and actual token/mask schedule; complete finite FP32/FP16/LLM.int8 runs on one L40S allocation. |
| Effective precision, labels, head and device verified | Actual311-tensor inventory; two-logit benign/jailbreak orientation;196 executed INT8 projections with floating head/residuals; strict FP32 flags, eval/frozen state, common eager attention and device. |
| Relevant input/pooling/correctness checks | Exact capped-prefix/length checks; final-token hooks including EOS cases; empty/mask rejection; original padded-batch rejection; checked scoring and stable ID alignment. Padded equivalence remains unsupported, not silently assumed. |
| Deterministic pilot and initial feasibility observations | PILOT-001 membership precedes outputs;128/128 predictions in each mode; raw synchronized forward/loading/memory records. Resource limitations and unfavorable observations retained in RES-004. |
| Reproducible, independently checked outputs | Portable text-free bundle with exact executed source archive, run/artifact hashes, package lock/provenance, usage commands, offline assembly/reanalysis and independent arithmetic/native reviews.107 GPU-job tests; 111 final local tests including four new offline-only checks. |

**Retained inputs/outputs:** ASSET-001/002 and all P1-A populations remain unchanged.
The [portable bundle](evidence/p1b-pilot-20261117/comparison.json) supplies predictions and
analysis without requiring raw assets or GPU access. Registered ignored raw sources, model
weights, setup logs and prior failed/superseded audit evidence remain preserved. GPU job
11959388 and CPU setup 11959175 are complete; no pilot job remains active.

**Findings/limits transferred:** RES-004 records identical FP32/FP16 classifications,
one INT8 correction, shared false negatives, lower observed INT8 memory and slower pilot
median forward latency. No statistical superiority, end-to-end speedup or escalation
benefit is established. Cap1024/threshold 0.5/INT8 threshold 6/head policy are pilot settings;
main choices are not automatically frozen. Larger batches need a checked pooling policy
if selected. Near-duplicates, annotation truth, pretrained contamination, unknown external
exposure and small enriched-sample limits remain disclosed.

**Next bounded phase:** P1-C. Prepare a concrete decision packet for the main endpoint,
FP32-validation threshold objective/search/tie rule, common preprocessing/batch/quantization
policy, paired uncertainty and repeated profiling plan/budget. Ask Yash before these major
choices and further substantive experiments. After approval, perform the eligible validation
selection and required analysis/measurement checks, then freeze the complete Part 1 plan
before Test-A. Test-B remains reserved for the later frozen learned-gate study. The current
progress-report inference deliverable is complete; report assembly/presentation can proceed
without waiting for an unprovided teammate artifact.


## P1-C closeout - Joint review and freeze, December 1

D-014 fixed the primary endpoint, threshold selection, measurement schedule, per-stage
and total budgets, paired group-resampling method, source identity and protected roles.
RES-007/008 and V-049/050 establish the completed development work. Yash communicated
his endorsement and relayed Shreyas's approval for the published review packet, then
requested the real benchmark. The [release receipt](evidence/part1-20261201/release.json)
identifies the precise record; Shreyas's confirmation was reported by Yash. The operator
recomputed the complete validation and profiling chain on Windows and Explorer using
the pinned source before release and verified the registered Test-A membership hash.
The common threshold is 0.011848179623484612. P1-D uses the same checkpoint,
preprocessing, threshold, uncertainty design and matched execution characteristics.
The learned-gate study retains its independent Test-B release condition.


## P1-D closeout - Single frozen Test-A benchmark, December 1

Job 12287348 completed on its first submission, with 11,758/11,758 finite scored rows
in each of FP32, FP16 and bitsandbytes LLM.int8. Every comparison uses the same approved
checkpoint, identities, actual token schedule, A100 device/allocation and threshold.
The first complete result was retained. The release receipt, raw predictions, complete
run, corrected/introduced errors, calibration, truncation groups and all paired intervals
are in the [quality evidence packet](evidence/part1-20261201/README.md). RES-009 and V-052
link its empirical findings and independent verification. RES-008 supplies the separate
matched validation profiles. Test-A has now been seen and remains dedicated to Part 1.

## P1-E closeout - Transfer to the learned-gate study, December 1

| Transfer item | Reusable evidence and limits |
|---|---|
| Frozen detector inputs and scoring | ASSET-001/002, SPLIT-001 through -004, D-008/D-009/D-014, pinned source archive, checkpoint/tokenizer digests, batch-one prefix/pooling checks and index-1 softmax. Revalidate any changed preprocessing, batching, runtime or treatment. |
| Study results and failures | RES-007/008/009 and the Part 1 packet contain validation selection, held-out quality, shared and changed errors, calibration, length diagnostics, intervals and matched validation resource measurements. EXP-011 records the Test-A exposure. The three study jobs completed on their first attempts; earlier audit failures and archive-transport diagnostics remain documented. |
| Development predictions for P2-A | The FP32 validation run has all 1,000 eligible validation scores. The earlier balanced 128-row training pilot has three matched scores/logits per ID on the original L40S experiment. Reuse requires checking compatibility, role, raw logits/score semantics and the frozen threshold. Its performance at provisional 0.5 and its deliberately long-input-enriched population are separate from this study. |
| Missing development data | The 18 profiling trials export request measurements, not full FP16/INT8 validation prediction sets. Full matched eligible development predictions for gate headroom/targets still require a bounded approved workflow. The 11,758 paired Test-A rows are seen evidence and cannot supply missing training or selection data. |
| Timing, cost and feasibility | V-050 records batch-one latency, continuous throughputs, loading scope, hardware, length bands and allocator measurements for 128 validation inputs on A100. These are single-detector costs. Gate feature time, actual request routing, added model passes, residency/loading, transfers and combined peak memory must be measured for the implemented cascade. |
| Unresolved interpretation | Small or uncertain macro-F1 differences, shared false negatives, annotation truth, near-duplicate dependencies, pretrained contamination, uncalibrated scores and workload/hardware specificity limit claims. FP16 was close to FP32 in observed throughput; INT8 was slower. Faster or more accurate escalation has yet to be demonstrated. |
| Next bounded task | P2-A: use eligible development data only to quantify recoverable errors, harmful reruns, shared errors and possible coverage/cost trade-offs. Compare candidate low/high pairs on permitted development evidence before selecting the pair, target, features and evaluation plan. Follow EXTENSION and Q-007 through Q-011; Test-B remains for P2-E after policy freeze. |

Retain the [real quality comparison](evidence/part1-20261201/README.md),
[reviewed profiling evidence](evidence/part1-20261130/README.md), and V-049/V-050/V-052
as the shared handoff. A human decision on a new scientific scope or experiment budget
is still required before that Part 2 execution.


## P2-A interim record - December 3 (not a closeout)

Kept as written on December 3. P2-A has since closed; see the Part 2 closeout below.
On December 3 P2-A was open, and this record stated what its completion gate still needed.

| Roadmap requirement | State on December 3 | Evidence |
|---|---|---|
| Count recoverable errors, harmful reruns, neutral outcomes and shared errors | Done for the three candidate pairs on 18,909 training and 1,000 validation rows | RES-013 |
| Oracle headroom | Done: at most 0.3 to 0.4 accuracy points above always-FP32 | RES-013 |
| Break-even routing rates from measured costs | Done for batch one and for the equal-length batch sweep; no positive break-even for INT8 first at batch one | RES-011, RES-013 |
| Where benefit is concentrated | Done: within about one logit of the threshold, where both treatments are near chance; direction not predictable from score and length features | RES-013 |
| Bounded prior-art investigation | Done for the runtime and cascade sources checked on December 3; one cascade paper remains a lead only | SOURCES |
| Choose the low/high pair; define targets, features, objectives and the selection design | Not done. Needs Yash's decision and, for shared methods, the team's | Q-017, Q-007, Q-010 |
| Initial hypotheses and research iteration plan | Not done; depends on the choice above | Q-017 recommendation |

Small headroom is diagnosed here, as the roadmap requires, and does not cancel Part 2.
The learned-gate study remains committed. What the evidence changes is the expected
result and therefore which baselines and operating points make the comparison fair.

Reusable for later phases: the paired development scores and receipt in
`docs/evidence/part2-20261203/development/`, the analysis scripts in `scripts/`, and the
Explorer environment, checkpoint and partitions already registered for Part 1. Test-A is
seen data. Test-B has not been read.


## Part 2 closeout - P2-A through P2-E, December 4

- **Owner / reviewer / closeout date:** Yash directed session S-20261203-01, with Claude
  Code assistance; December 4, 2026. Yash reported his teammates' agreement to the
  design and Shreyas's review of the freeze settings (D-016, D-019). Reviews of code
  and results were automated (V-059, V-065, V-067, V-068, V-069). No teammate has
  reviewed the Part 2 code or the Test-B result.
- **Status:** complete on branch `yash/part2-gate-study`; not merged into `main`.

| Phase | Completion gate (ROADMAP) | What satisfies it |
|---|---|---|
| P2-A | Benefit semantics, available information, baseline policies, cost assumptions and selection data are explicit; small headroom is diagnosed | Headroom and its location: RES-013. Cost mechanism and batch dependence: RES-010, RES-011, RES-015 to RES-017. Scenario, pair and baselines: D-016. Low model: D-017. Prior art: SOURCES. The small headroom changed the claim from "recover quality" to "reproduce FP32's decisions at lower cost" (Q-017, resolved). |
| P2-B | The reference comparison is transparent and uses the correct populations and cost scopes | A confidence-band cascade against always-INT8 and always-FP32 on the same development rows, with the padded batch path validated against batch one: RES-018, V-063. Random routing and the oracle beside the band at each route rate: RES-019. |
| P2-C | A learned gate was trained and seriously investigated without Test-B-driven selection | Two iterations, each with a declared hypothesis: a logistic gate on score and length features, then the low model's hidden state, which did not meet its adoption rule: RES-019, V-064, V-065. Choice: D-018. Thresholds from out-of-fold training scores. |
| P2-D | The final policy freeze is recorded with Test-B sealed, and every overhead relevant to a claimed cost is included | Both models in one process with every stage timed, gate included: RES-020, V-066. Freeze: D-019 with Amendment A1, `docs/evidence/part2-freeze-20261204/freeze-02.json` (SHA-256 `7e2d1ae3…63b5`), pinned in `scripts/release_pin.json`. Release path reviewed and rehearsed on validation rows: V-067, V-068. Scope: resident models, forward time, bulk batches; loading is not claimed. |
| P2-E | A fresh contributor can reproduce the result and tell development choices, confirmatory findings and post hoc interpretation apart | One release of Test-B: R-P2-E-20261204-04, EXP-014. Result with the one confirmatory test separated from descriptive numbers and from post hoc observations: RES-021. Checks and recomputation: V-069. Archive, receipt and regeneration commands: `docs/evidence/part2-freeze-20261204/release-01/`. |

- **Main findings:** RES-021. On Test-B the gated cascade is non-inferior to
  always-FP32 on macro-F1 at the frozen 0.10-point margin (+0.000 points
  [-0.024, +0.024]; 2 of 11,758 decisions differ), takes 0.62 of the forward time of
  strict FP32 (TF32 disabled) and is 1.42 macro-F1 points better than INT8 alone. FP32
  with TF32 enabled (0.33) and FP16 (0.25) alone are cheaper. The learned gate does
  about what a confidence band does.
- **Unresolved limitations:** those listed in RES-021. One dataset, checkpoint, GPU
  model and batching policy; forward time only; the saving exists only against strict
  FP32; at batch one the cascade is slower than FP32 (RES-020).
- **Data exposure at closeout:** Test-A seen since December 1 (EXP-011). Test-B seen
  since December 4 (EXP-014). No untouched evaluation population remains.
- **Protocol or conclusion changes:** D-016 replaced the unpadded batch-one contract
  with padded batches for Part 2 only; D-017 made the Part 2 low model a different INT8
  treatment from Part 1's. No Part 1 result, threshold or evidence file changed.
- **Reusable work:** scripts in `scripts/` with tests in `tests/`; development scores,
  gates and cost records under `docs/evidence/part2-20261203/`; the freeze, rehearsal
  and release under `docs/evidence/part2-freeze-20261204/`.
- **Reuse conditions:** the frozen files must not be edited (STATUS). Any new analysis
  of the Test-B records is exploratory and is labeled so (D-019 item 10).
- **Required next-phase reads:** RES-021, RES-020, D-019 with Amendment A1, V-069,
  REPORTING.
- **Next bounded task and owner:** phase F, unassigned within the team: report and
  slides from RES-009 (Part 1) and RES-021 (Part 2), a teammate review of the Part 2
  branch, and the decision to merge it.
- **Completion decision:** the five gates are met on the evidence above, under
  automated review. Human review of the Part 2 code and results is a condition that
  remains open.

## Phase F - reproducibility and final delivery, December 5

- **Owner / reviewer / date:** Yash directed session S-20261203-01, with Claude Code
  assistance; December 5, 2026. Checks were automated (V-070). No teammate has reviewed
  the Part 2 code, RES-021, the report or the deck.
- **Status:** the repository, the report and the deck are ready; the submission itself
  and the teammates' confirmation of the contribution statement are open (STATUS).

| Completion gate (ROADMAP) | What satisfies it |
|---|---|
| Reported claims trace to valid evidence | 113 claims in the slides, the report and the speaker script recomputed from the primary evidence files: V-070, `docs/evidence/final-check-20261205/claims-output.txt`. README tables checked against the same sources. |
| Analysis can be reproduced | In a fresh clone, every result table with a documented offline command regenerates from the committed evidence, Part 1 and Part 2: V-070, `verify-output.txt`. Commands: README, USAGE and the evidence READMEs. |
| Method and limitations are understandable without earlier chats | README (design, findings, limits), RES-021 and its limits, the Part 2 closeout above, REPORTING. |
| Course requirements in REPORTING are satisfied | Public repository with README.md, `precision_benchmark/__init__.py`, modules and unit tests; report of four pages with the required sections; deck of nine slides. Submission is by the team. |

- **Merge:** `yash/part2-gate-study` was merged into `main` on December 5 (D-020, merge
  commit `7b26afd`).
- **Test-A and Test-B kept apart:** the report, the deck and the README present Part 1
  on Test-A and Part 2 on Test-B in separate tables and compare policies only within
  one population.
- **Residual limitations:** those of RES-021 and RES-009. The Part 2 results have had
  automated checks only.
