# Project decision register

This register records the authority, rationale and lifecycle of project choices. It
separates approved scope from candidate methods and frozen experimental settings. The
current entries describe commitments and a working evaluation design; none establishes
experimental validation.

## Current decisions

| ID | Status / authority | Recorded decision | Governing detail |
|---|---|---|---|
| D-001 | User-approved project direction | Binary prompt-injection classification using Sentinel v2 and PromptShield. | Selected assets and scope in [README.md](../README.md). |
| D-002 | User-approved core study | Compare FP32 execution, FP16 execution and INT8 quantization of the same frozen checkpoint. | Treatment semantics and controlled comparisons in [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md). |
| D-003 | User-approved research priority | A learned selective higher-precision gate is a crucial, committed second research part requiring serious development, diagnosis and refinement. | Required research and evidence in [EXTENSION.md](EXTENSION.md). |
| D-004 | User-approved sequence | Complete Part 1, then develop Part 2, reusing valid functions and permitted results. | Phase dependencies and knowledge transfer in [ROADMAP.md](ROADMAP.md). |
| D-005 | User-approved working constraints | Preserve durable project context; support Windows, macOS and university-cluster work, with CUDA-dependent experiments on suitable cluster resources. Local setup/publication is not a prerequisite for independent useful work. | Session continuity and coordination in [AGENTS.md](../AGENTS.md); experimental comparability in RESEARCH_PROTOCOL. |
| D-006 | Sequential holdout design retained; concrete eligibility/allocation selected in D-008 | Designate disjoint Test-A for Part 1 and sealed Test-B for Part 2 before any Part 1 official-test model-performance inspection. | Group isolation, development-overlap exclusions and exposure rules in RESEARCH_PROTOCOL; identities and memberships in [DATA_REGISTRY.md](DATA_REGISTRY.md); construction in D-008/SPLIT-001 through SPLIT-004; test-release conditions remain; D-009 removes teammate-attestation waits and Q-013 retains exposure limits. |
| D-007 | Development conventions; not a confirmatory freeze | Shared evaluator interface and metric definitions. | Detailed record below; scientific review and real-run validity remain required. |
| D-008 | User-approved construction; test release pending | Exact 50/50 whole-group split and development eligibility. | Detailed record below; SPLIT-001 through SPLIT-004 / V-021; continuation amended by D-009. |
| D-009 | User-directed coordination amendment | Continue from verified artifacts without teammate-attestation waits; communicate overlap. | Detailed record below; no test-performance release or fabricated exposure history. |
| D-010 | User-approved CPU development route; completed | Bounded Explorer tokenizer/config audit with no test source/model/GPU. | R-P1-A-20261117-07 and V-034/V-035. |
| D-011 | User-approved aggregate official-test administration; completed | Total original token-length statistics/histogram only, no selection or performance release. | R-P1-A-20261117-08 and V-037/V-038. |
| D-012 | User-authorized progress-report pilot | Fixed 128 training examples and bounded same-GPU FP32/FP16/LLM.int8 feasibility execution. | Detailed conditions below; PILOT-001 and R-P1-B-20261117-01. No main-study freeze or test release. |
| D-013 | Shreyas-requested implementation candidate | Part 1 threshold rule, uncertainty and profiling design. | Detailed record below. |
| D-014 | User-approved Part 1 execution | Validation, profiling and the 3.5 GPU-hour Part 1 ceiling. | Detailed record below; RES-007 through RES-009. |
| D-015 | User-directed Part 2 working rules and diagnostic authorization | Part 2 work happens on a separate branch; diagnostics and development scoring may run; the Part 2 pair and scenario are **not yet decided**. | Detailed record below; R-P2-A-20261203-01 through -03. |
| D-016 | Part 2 scenario, pair and baselines: batched INT8-first cascade against strict FP32 | Yash's decision on December 3, with team agreement as he reported it: bulk batched scoring, INT8 first and FP32 on escalation, always-FP32 as the cost and quality reference, always-INT8 and always-FP16 reported beside it; the Part 1 cuBLAS and TF32 settings are kept. | Detailed record below; Q-017. The endpoint, margin, gate and freeze are still to be recorded before Test-B. |
| D-017 | Part 2 low model: INT8 with the LLM.int8 outlier path off | Yash's decision on December 4: the cascade's first stage is the Part 1 INT8 quantization with the outlier threshold set to 0. It is a different INT8 treatment from Part 1's and is labeled as such. | Detailed record below; RES-010, RES-018, RES-019. |
| D-018 | Part 2 gate: the learned agreement gate on score and length features | Yash's decision on December 4: the cascade's routing rule is the iteration-1 learned gate; the hidden-state gate is not pursued; the confidence band is reported as a baseline. | Detailed record below; RES-019. |
| D-019 | Part 2 freeze for the single Test-B evaluation | Every setting of the Test-B evaluation: outlier-off INT8 first, strict FP32 on escalation, the learned gate at its zero-differences threshold, confidence and random baselines, macro-F1 as the primary endpoint with a 0.10-point non-inferiority margin. Yash reported Shreyas's review and acceptance on December 4. | Detailed record below; RES-018 to RES-020; machine-readable freeze under `docs/evidence/part2-freeze-20261204/`. |
| D-020 | Merge of the Part 2 branch into `main` | Yash's decision on December 5: `yash/part2-gate-study` is merged into `main` with a merge commit after the final check V-070. No teammate review of the Part 2 code or of RES-021 is recorded, and the merge does not imply one. | Detailed record below. |

At adoption, D-006 proposed the sequential holdout design without a selected allocation.
D-008 now records Yash's concrete choice and SPLIT-001 through SPLIT-004 retain checked review-ready
memberships. D-009 now removes teammate-attestation waits; the required P1-C freeze still
precedes Test-A performance, and unknown exposure is reported as a limitation. Any necessary alternative requires a recorded rationale and the same honest
account of data exposure; an already exposed population cannot be made unseen by renaming
or repartitioning it.

### D-008 — Approved P1-A eligibility and 50/50 whole-group construction

- **Date/authority/status:** 2026-11-17, America/New_York; Yash explicitly approved the 50/50 proposal and requested review-ready manifests during S-20261117-05. Construction design selected; human scientific review and P1-A closeout remain pending. This is not the P1-C benchmark freeze or a release of test performance.
- **Inputs/evidence:** ASSET-001 pinned source and V-008/V-011; exact proposal in `docs/evidence/p1a-partition-candidates-20261117.json`. No model output influenced the choice. Prior team exposure remains incompletely declared (Q-013).
- **Eligibility:** Apply the existing protocol's test-overlap-first, then validation-precedence exclusions. Verified current data exclude no rows: retain all 18,909 train and 1,000 validation rows, preserving original IDs/text/labels. No extra normalization, relabeling or deduplication.
- **Allocation:** Within each reference class, order whole exact-text SHA-256 groups by `SHA256(namespace + ':' + label + ':' + raw_text_sha256)` (ascending hex), then raw-text hash as collision tie-break. Literal namespace is `precision-aware-inference:p1a-ab-candidate:v1:20261117`. Select the prefix minimizing `abs(2 * prefix_rows - class_rows)`; ties prefer fewer A rows. B is the complement. Preserve original test source order in outputs. Do not change the namespace because it contains the word `candidate`.
- **Support/construction:** Each side 11,758 rows, 8,515 benign and 3,243 injection; A/B groups 11,657/11,702. V-019/V-021 independently verify these counts, complete coverage, group integrity and development isolation in SPLIT-001 through SPLIT-004. All 71 duplicate groups stay intact. Human scientific review remains pending.
- **Rationale/options:** 50/50 preserves equal class support for both committed research parts and 649 more positive examples in B than the reviewed 60/40 candidate. This is not a power guarantee; endpoints/effect sizes remain unspecified. 60/40 support remains historical candidate evidence, not selected membership.
- **Exposure controls:** Administrative ID/label/group use only. Development uses training/validation role manifests. Test-A performance awaits P1-C; default no Test-B predictions before P2-E after P2-D freeze. Record exposure and enforce roles in future loaders; public source files are not cryptographically sealed. Unknown prior exposure cannot be relabeled none.
- **Review/reconsideration (continuation amended by D-009):** Inspect actual output evidence before scientific reliance. Separate teammate exposure declarations/human signoff are not routine wait conditions; retain unknown history as a limitation. Conflicting new provenance or exposure requires impact assessment before evaluation. Near-duplicate/template and pretrained-contamination limitations remain. No previous empirical results exist to invalidate; D-006's working design is made concrete without changing the sequential scope.

## Coordination amendment

### D-009 - Coordination without teammate-attestation waits

- **Date/authority:** November 17, 2026, America/New_York; Yash explicitly clarified that teammates perform delegated work and push to GitHub, that overlapping choices/completed work must be conveyed to affected teammates, and that independent work should not wait on their interpretations or exposure statements.
- **Operational choice:** Continue from verified code/artifacts and independent automated evidence review. Human review remains accurately unperformed where applicable, but is not a routine continuation gate. Ask teammates through a draft for Yash only when a concrete deliverable or shared decision requires coordination. Do not assign new commitments or claim their work occurred without evidence.
- **Development authorization:** The approved D-008 training/validation memberships and independent checks may support administrative input preflight and subsequent permitted development work under the roadmap without a separate teammate attestation. A new development-access record identifies this disposition; historical access manifests remain unchanged. This does not authorize an expensive pilot, choose tokenizer/pooling settings, close P1-A, or release Test-A/Test-B performance.
- **Validity boundary:** Unknown external exposure remains an explicit limitation, not a proven absence of exposure. Any discovered leakage, invalid artifact or failed check pauses the affected dependent claim/work until assessed. Existing test-release freezes, selected assets, precision treatments, frozen detector and sequential learned-gate scope are unchanged.
- **Records affected:** AGENTS coordination guidance; current STATUS/Q-013 and prior human-review continuation wording. D-008 membership bytes and prior scientific results are not changed or invalidated. Earlier records retain the then-pending human-review description; D-009 supersedes its use as an automatic wait condition.
- **Review/credit:** Automated review is not relabeled as human scientific signoff. Applicable course disclosure/review requirements are not invented or waived. Commit authorship still does not establish human implementation or review.

## Runtime-route approval

### D-010 - Approved Explorer CPU tokenizer audit route

- **Authority/date:** November 17, 2026, America/New_York; Yash explicitly approved copying the reviewed 8.4 MB package to his existing Explorer account and running the CPU-only audit after the Windows native-library block.
- **Approved scope:** R-P1-A-20261117-07; CS5130 allocation, courses partition, one task/two CPUs, 8 GiB memory and a 20-minute maximum. Verified tokenizer/configuration files, training/validation data, code and provenance only. No GPU, model tensor payload, official-test source/membership data or credentials in the package.
- **Execution conditions:** Fresh private scratch run directory, reviewed stage-03 content/hashes, isolated environment on a compute node using the available Python 3.13.5 module and pinned audit dependencies. Local-only/offline tokenizer calls; no Windows policy change. Preserve failed attempts and monitor actual submitted jobs to verified completion.
- **Limits:** This approves the alternate runtime and bounded audit, not a model pilot, final study cap/pooling rule, threshold, Test-A/Test-B release or a scientific phase closeout. Existing evidence/claim boundaries and D-009 coordination remain unchanged.

## Administrative scope approval

### D-011 - Approved aggregate official-test token-length administration

- **Authority/date:** November 17, 2026, America/New_York; Yash explicitly approved the prepared 6.4 MB official-test source/code package and aggregate-only Explorer audit to finish the all-split source-length requirement.
- **Scope:** R-P1-A-20261117-08; fixed pinned PromptShield official test, exact verified tokenizer/assets/environment, two CPUs/8 GiB/five-minute maximum, no installation or GPU. Compute only total original token-length statistics and a sparse total histogram, plus source/support/provenance checks. No prompts, row identities/hashes, real token vectors, cap comparisons, A/B breakdowns or classifier results are exported.
- **Boundary:** This administrative exception does not release Test-A/Test-B to inference or gate development. Existing development/inference test-role guards are unchanged. Test statistics must not select development settings; RES-003's cap 1024 pilot proposal was made from development evidence before any official-test token statistics.
- **Completion:** Full 23,516-row source/support coverage and independent aggregate/hash/runtime review are required before relying on the result or closing the remaining P1-A audit gate. Model loading/precision/pooling logits and the pilot remain separate P1-B work.

## Choice status vocabulary

| Status | Meaning |
|---|---|
| User-approved scope | A project goal or boundary; implementation details and empirical outcomes are not predetermined. |
| Candidate | A concrete option available for investigation on permitted development data. |
| Chosen for pilot | An operational choice subject to revision after diagnostic evidence. |
| Frozen for evaluation | The choice and dependencies were recorded before the designated evaluation; later changes require a documented amendment and impact assessment. |
| Superseded | A historical choice retained with its replacement and affected runs/results identified. |

Numerical settings and method candidates are defined in ROADMAP and the applicable protocol.
Their presence there does not make them user-mandated constants or measured optima.

## Decision record schema

### D-[next unique number] — [short decision]

- **Date / author / reviewer:** [actual values]
- **Phase and status:** [phase ID and status from the vocabulary above]
- **Question:** [specific choice being made]
- **Options considered:** [relevant alternatives and their tradeoffs]
- **Selected choice and rationale:** [why it serves the research question]
- **Evidence:** [source, validation, run or result IDs; inference distinguished from observation]
- **Data available when decided:** [splits and exposure-log reference]
- **Fixed parameters/artifacts:** [exact settings, memberships and hashes when available]
- **Consequences and limitations:** [accuracy, cost, comparability and reproducibility effects]
- **Earlier records affected:** [none, or IDs requiring rerun, reanalysis or retraction]
- **Reconsideration condition:** [new evidence or condition that would justify review]
- **Supersedes / superseded by:** [record IDs if applicable]

## Amendment record

### D-007 — Development evaluator interface and metric conventions

- **Date / author / reviewer:** 2026-11-11, America/New_York; Codex implementing Shreyas's authorized evaluation task; second-contributor review pending.
- **Phase/status:** P1-B/P1-C component preparation on synthetic data; chosen for development, not a main-protocol freeze.
- **Choice:** Standard-library offline package and CLI using the JSON/JSONL v1 contract in ARCHITECTURE. Keep expected labels separate from inference rows; join by stable IDs; reject incomplete/incompatible runs. This enables independent work before real inference outputs exist.
- **Metric conventions:** Injection is class 1; score >= shared threshold is positive. Undefined denominators return null, never a fabricated perfect score. F1 is `2TP/(2TP+FP+FN)` (and the corresponding class-0 expression); macro-F1 averages the two only when both are defined. AUC gives ties half credit. Brier is mean squared injection-score error. Development ECE uses ten equal-width bins, lower-inclusive/upper-exclusive except the final bin includes 1; empty bins contribute zero and retain null means/count zero.
- **Paired interpretation:** Corrected/introduced errors refer to candidate versus FP32; correctness comes from reference labels. Accuracy delta is candidate minus FP32 in percentage points.
- **Exposure/threshold:** Only synthetic fixtures were used. The fixture's 0.5 threshold is illustrative, not a selected project threshold. No real inputs, source revisions or data partitions were audited or frozen.
- **Evidence:** V-001 and S-20261111-01. Tests cover hand-computed metrics, all paired outcomes, tied AUC via an independent pairwise calculation, input integrity and CLI integration.
- **Limits/follow-up:** Keep Test-A/Test-B disabled until the required freeze and uncertainty implementation. No resource-cost claims or automatic threshold selection. Primary endpoint and final calibration/uncertainty choices remain Q-005/Q-006. Review formulas, label orientation and source contracts before real use.
- **Prior evidence affected:** None; no empirical results existed.

A replacement decision retains the original rationale and states why it changed, what
final outcomes were already visible, and which downstream evidence remains valid.
Post-evaluation choices have the exploratory/confirmatory status defined by
RESEARCH_PROTOCOL; extra checks do not erase earlier exposure. A superseded decision is
history, not an instruction to repeat the obsolete method.

## D-012 - Authorized progress-report pilot and execution conditions

- **Date/authority:** November 17, 2026. After the concrete P1-B proposal, Yash supplied the actual course requirements and explicitly requested completion of his inference/quantization deliverable for the November 18 progress report. This authorizes the bounded development pilot and necessary secure full-checkpoint retrieval, CPU environment preparation and Explorer GPU execution; no repeated approval is required for routine implementation/checks within this scope.
- **Population:** 128 eligible training examples, 64 per class; within each class select 48 with original length <=512, eight with 513-1024, and eight above 1024 by deterministic hash order in namespace `precision-aware-inference:p1b-pilot:v1:20261117`, retaining source order for execution. Exact membership and artifact hashes are recorded before model execution. Tail enrichment makes this a feasibility/diagnostic sample, not a representative performance estimate.
- **Common task:** Pinned Sentinel v2 and PromptShield revisions unchanged; cap 1024 from pre-test development evidence, right truncation, original unpadded batch one, no chat template or manual special-token insertion, model PAD remains unset. Eager attention, one matched compatible CUDA device, evaluation/inference mode and frozen classifier. Verify actual finite two-logit outputs and synthetic final-token/EOS pooling. Unsupported padded batching remains rejected, not silently altered.
- **Precision/score:** Strict FP32 with unintended AMP/TF32 disabled; FP16; bitsandbytes LLM.int8 with outlier threshold 6, score head excluded from conversion and FP16 residual parameters. Verify actual module/storage/dtype/device treatment. Compute both-logit softmax in FP32 and select verified injection index 1. Common pilot threshold 0.5 is provisional, never validation-selected or a final freeze.
- **Runtime/budget:** Separate reproducible CUDA environment, preserving the complete audit environment; CPU preparation up to 20 minutes on 2 CPUs/16 GiB, followed by one compatible GPU up to 20 minutes on 4 CPUs/32 GiB. Target A100 on Explorer; verify actual allocation/runtime before reliance. Pinned initial dependency selection: torch 2.9.1 CUDA 12.6, transformers 4.57.1, tokenizers 0.22.2, bitsandbytes 0.48.2, accelerate 1.11.0. Full package lock and executed backend evidence govern reuse. Preserve failures and stop dependent work on failed checks; a scheduler limit does not guarantee completion.
- **Completion:** All 128 intended IDs in each of three complete compatible prediction/run artifacts; checked effective precision/scoring/input identities, regenerated preliminary comparison, reproducible setup/commands and an evidence-based team handoff. Pilot resource observations are feasibility measurements, not the final matched repeated profiling study.
- **Boundaries:** No official-test model use, final cap/threshold/endpoint/uncertainty freeze, gate work, submission or messages. Existing publication authorization covers properly completed reviewed code/record milestones. Main study choices still require their predeclared decisions.

**Runtime selection follow-up:** The planned A100 target had a late scheduler estimate. Before model outcomes, the same bounded task used an available compatible NVIDIA L40S in the sharing partition. All three treatments ran on that one allocated device; job 11959388 completed within the original 20-minute GPU ceiling. This changes the runtime target, not the data, model, treatment or evaluation design.

### D-013 — Part 1 implementation candidate, November 28

Shreyas requested completion of threshold selection, benchmark execution, paired uncertainty
and reliable profiling in six stable commits. Implement the existing protocol's macro-F1
candidate with unique-score plus endpoint search, ties preferring lower FPR then higher
threshold, using FP32 eligible-validation predictions only. Comparisons use score >= threshold.
This is a concrete executable candidate, not a selected numerical threshold or Test-A release.
Keep the verified cap 1024, unpadded batch one and existing precision policies. No padded-batch
claim is introduced. A machine-readable plan must precede validation; the eventual freeze
binds the plan, selected-threshold evidence, population and source identities. Test-B stays denied.
Runtime access and actual scientific execution remain to be established; no new empirical
result follows from implementing these components.

D-013 implementation details: primary endpoint macro-F1; uncertainty uses 2,000 paired,
class-stratified exact-text-cluster bootstrap draws with seed 20261128 and 95% pointwise
percentile intervals. Profiling uses a seeded hash-ranked 128-example validation subset,
two all-shape warm-up passes and six cyclically rotated trials per treatment. Batch one
retains verified pooling and avoids introducing a padded inference path. Continuous serial
throughput includes request-loop/checking overhead; loading and file I/O are excluded.
These settings require their recorded pre-run scientific decision, then the checked native
validation/review freeze before Test-A. Code completion does not constitute phase closeout.

### D-014 — Approval to start Part 1 validation and profiling, November 30

Before full validation or profiling outcomes were available, Yash approved the D-013
design and selected “Approve validation and profiling after push.” The primary endpoint
is macro-F1. FP32 validation chooses one threshold using the D-013 search and ties.
All modes use the same checkpoint, cap 1,024 and unpadded batch size one. The fixed
128-example validation profile uses two all-shape warm-up passes and six rotated trials
per precision. Paired class-stratified exact-text-group intervals use 2,000 draws and
seed 20261128.

The approved ceiling is 3.5 GPU-hours on matched Explorer A100s. The validation and
profiling requests have maxima of 30 and 60 minutes. The remaining two hours are the
ceiling for a subsequent Test-A stage. Yash and Shreyas review actual validation,
profiling and protocol evidence before Test-A release. Preserve failed attempts and
account for allocated runtime before retries. A change to the scientific configuration
or an unmatched-device fallback requires a new decision. The presentation target is
completion of P1-C, P1-D and P1-E. Learned-gate work follows the Part 1 closeout.

### D-015 — Part 2 working rules, diagnostics and development scoring, December 3

**Authority.** Yash, December 3, 2026, session S-20261203-01. He asked for the cause of
the INT8 slowdown to be established "by actually checking everything", for an account of
why the Part 1 results do not support the Part 2 cost premise, and for Part 2 to become a
solid research result.

**Working rules he set.**

- All work from this point happens on a branch other than `main`
  (`yash/part2-gate-study`). Nothing is pushed directly to `main`. The working branch is
  pushed after each substantial change.
- Existing Part 1 evidence stays unchanged. Part 1 may be revisited and runs may be
  repeated where needed, on the branch.
- Before any big change, the reasons are explained to Yash first. This is a team project.
- A changed threshold must come with a demonstration that no data leaked.
- Decisions and results are verified.
- Commits carry no assistant co-author line.

**What this authorizes, and what was run under it.** Diagnostic and development work that
changes no scope, method or frozen setting: the latency diagnostic
(R-P2-A-20261203-01), paired development scores on eligible training and validation with
the unchanged Part 1 treatments (R-P2-A-20261203-02), and a CPU feasibility probe
(R-P2-A-20261203-03). GPU time is accounted for in the experiment register. No held-out
data was read. Test-B stays sealed.

**Implementation constraint adopted.** `precision_benchmark/` is hash-locked to the Part 1
plan: adding or editing any file there makes the Part 1 plan, freeze and runs fail
validation. New Part 2 code therefore lives in `scripts/` and imports the package
unchanged.

**Not decided here. Each needs Yash's decision, and the first three a team decision.**

1. The Part 2 low/high pair and deployment scenario (Q-007, Q-010). The evidence in
   RES-010 through RES-014 shows the INT8-first premise cannot hold on a GPU with this
   library. Options are in Q-017.
2. Any new quantization backend or hardware target. README places additional quantization
   families outside the initial scope.
3. Any amendment to the shared-threshold rule for Part 2 returned predictions
   (RESEARCH_PROTOCOL). RES-012 shows why the shared threshold confounds a treatment's
   score shift with its detection quality.
4. A Part 2 GPU or CPU budget.

**Unchanged.** D-001 through D-014, the frozen Part 1 threshold, all Part 1 results and
their evidence, the Test-A and Test-B roles, and the frozen detector.


### D-016 — Part 2 scenario, pair and baselines: batched INT8-first cascade, December 3

**Authority.** Yash, December 3, 2026, session S-20261203-01, after reading RES-010
through RES-015 and the design review recorded in Q-017. He reported that his teammates
agreed to the batched pipeline. That agreement is recorded as reported by Yash; no
separate teammate statement is in the repository.

**Decided.**

1. **Scenario.** Bulk batched scoring on one A100 with both models resident. This is the
   regime where the INT8 treatment costs less per row than FP32 (RES-011). It was chosen
   after the December 3 measurements, and the report has to say so and show the batch
   sizes where the cascade loses, including batch one.
2. **Pair.** INT8 first; FP32 on escalation.
3. **Cost baseline.** Always-FP32, strict FP32 with TF32 disabled as in Part 1, which is
   also the framework default.
4. **Quality comparison.** The cascade against always-INT8 and always-FP32. Matching
   FP32 is acceptable if the cascade is faster than always-FP32. Always-INT8 has to be
   worse than the cascade for the gate to be worth having, and that is checked rather
   than assumed.
5. **FP16.** Reported in the results as the faster single-precision option on this GPU,
   with the measured mechanism (RES-010) and the LLM.int8 paper's own account of small
   models (SOURCES) as the explanation.
6. **Route rate.** Not fixed at 5%. The escalation band is to be set so that the cascade
   reproduces FP32's decisions, about 10% on the batch-one evidence of RES-013, and
   re-derived on batched scores.
7. **cuBLAS workspace setting.** Kept as in Part 1 for every Part 2 arm. Yash's reason:
   it does not change the comparison. Recorded qualification: the setting adds about
   11 ms per forward call on overhead-bound inputs and is not neutral between treatments
   (INT8 pays it at every length, FP32 almost nothing from 256 tokens; RES-015). It
   shifts ratios at batch one and matters little in large batches, which is where Part 2
   is measured.
8. **Outlier settings.** Explore which LLM.int8 outlier thresholds raise speed without
   hurting quality. Any threshold other than 6.0 is a different INT8 treatment from
   Part 1's, is selected on development data only, and is labeled as such.
9. **Larger-model projection.** Wanted in the report. It is to be built from measured
   components and labeled as a projection (Q-017, condition 9).

**What this changes.** For Part 2 only, a validated padded batched path replaces the
unpadded batch-one contract of D-013 and D-014, which stay in force for Part 1. The
batch-one headroom of RES-013 is development background, not evidence for the batched
system; batched development scores are collected for that (R-P2-A-20261203-05). New code
stays in `scripts/` (D-015).

**Unchanged.** D-001 through D-015, every Part 1 result and its evidence, the frozen
threshold, the Test-A and Test-B roles, and the working rules of D-015.

**Still to be decided and recorded before Test-B is touched.** The primary endpoint and
the non-inferiority margin for "matches FP32"; the threshold rule for returned INT8
predictions; the INT8 outlier threshold, if it is changed; the batching policy and its
Test-B manifest; the gate family and the escalation rule; the cost statistic and trial
count; and who reviews the freeze. The conditions listed in Q-017 are the checklist.


### D-017 — Part 2 low model: INT8 with the outlier path off, December 4

**Authority.** Yash, December 4, 2026, session S-20261203-01, after reading RES-018.

**Decided.** The first stage of the Part 2 cascade is INT8 with the LLM.int8 outlier
threshold set to 0 after loading, so no layer takes the mixed-precision outlier path.
Everything else about the treatment is as in Part 1: the same checkpoint, the same
bitsandbytes 8-bit quantization of the same 196 projection layers, the same preprocessing.
The second stage stays strict FP32 (D-016).

**Yash's reasons.** The Part 1 to Part 2 transition in the report is the December 3
study: it found that the outlier path is the main reason for INT8's low throughput
(RES-010), which is why it is turned off. Results are to show that FP32 alone takes more
time, that INT8 alone has worse quality, and that the gated version is faster than FP32
alone and better than INT8 alone. FP16 is explained with the LLM.int8 paper and the
layer scaling study (RES-017).

**Qualifications recorded with the decision** (from the evidence; they constrain the
wording, not the choice):

1. "Turning the outlier path off degrades INT8's quality" is likely but not established
   against the threshold-6.0 INT8. At the matched operating point the outlier-off model
   is 0.12 to 0.19 accuracy points lower in all five comparisons (paired p from 0.02 to
   0.15); at the frozen threshold it is slightly higher (p = 0.38), and its ROC-AUC is
   slightly higher. What is established: both are below FP32, and the outlier-off model
   differs from FP32 on more decisions (232 against 151), so the gate has more to
   correct and escalates more rows (RES-018).
2. Always-FP16 is faster than the gated version and is shown in the results (D-016).
   Always-FP32 with TF32 enabled is expected to be faster too, from the equal-length grid
   (RES-016) and the estimated cascade time; this is being measured on the same rows.
   Outlier-off INT8 alone is faster than TF32-enabled FP32 in large batches.
5. The outlier-off model's scores depend on a row's padded length (RES-018), so the
   batch plan is part of the treatment and has to be fixed in the Test-B manifest.
3. "INT8 has an advantage for larger models" is supported for one layer's multiply
   (RES-017 and the paper's Table 5) and not end to end (SOURCES, December 3).
4. Part 1's INT8 results (RES-008, RES-009) describe the threshold-6.0 treatment. The
   outlier-off treatment has development results only. Test-A is not used to select or
   tune anything about it.

**Unchanged.** D-001 through D-016 and every Part 1 result.

**Still to be decided before Test-B.** The escalation rule and band, the primary endpoint
and non-inferiority margin, the cost statistic and trial count, the batching manifest,
and the review of the freeze (D-016, Q-017).


### D-018 — Part 2 gate: the learned agreement gate on score and length features, December 4

**Authority.** Yash, December 4, 2026, session S-20261203-01, after reading both
iterations of RES-019.

**Decided.**

1. The cascade's routing rule is the learned gate of iteration 1: a regularized logistic
   regression that predicts "FP32 will decide differently" from six features of the low
   pass (distance of the margin from the low model's threshold, signed margin, squared
   distance, log token length, distance times log length, truncation flag). The fitted
   gate and its out-of-fold score thresholds are in
   `docs/evidence/part2-20261203/batched/gate-study-t0/gate.json`. This is the gate the
   cost measurements use and the gate to be frozen for Test-B.
2. The gate with hidden-state features (iteration 2) is not pursued. It did not meet the
   adoption rule declared before it was run, and no further iteration is planned.
3. The project reports the learned gate as its gate. Yash asked on December 4 that only
   the learned gate be reported. Recorded position of the session: the confidence band
   stays in the results as a baseline row, because README names confidence routing as a
   baseline of the study and RES-019 shows the learned gate performs the same as it.
   Removing that row is a decision for Yash and the team and has not been made here.

**Still to be decided before Test-B.** Which of the gate's score thresholds is frozen
(the out-of-fold thresholds for at most 0, 3 or 10 differing decisions are measured in
R-P2-A-20261204-02); the primary endpoint and non-inferiority margin; the batching
manifest; the cost statistic and trial count; and the review of the freeze (D-016,
Q-017).

**Unchanged.** D-001 through D-017 and every Part 1 result.


### D-019 — Part 2 freeze for the single Test-B evaluation, December 4

**Status.** Accepted. Yash decided items 4 and 6 on December 4, 2026 (session
S-20261203-01). He then reported that Shreyas had reviewed everything and accepted it,
which settles items 7 and 12 as proposed. That review is recorded as reported by Yash;
no separate statement from Shreyas is in the repository. The freeze is applied through
the machine-readable record `docs/evidence/part2-freeze-20261204/freeze.json`, which
carries these settings and the hashes of the release scripts; Test-B can be read only by
code that is given that file's SHA-256 (`scripts/heldout.py`). Everything here was
chosen on eligible training and validation data. Test-A selected nothing.

**1. Scenario and hardware.** Bulk scoring of a fixed set of requests on one NVIDIA A100
80GB, both models resident in one process, the Part 1 software environment (torch
2.9.1+cu126, transformers 4.57.1, bitsandbytes 0.48.2), eager attention,
`CUBLAS_WORKSPACE_CONFIG=:4096:8`, TF32 disabled.

**2. Treatments.**

| Role | Treatment |
|---|---|
| Low model | INT8: the Part 1 bitsandbytes 8-bit quantization of the 196 projection layers, with the LLM.int8 outlier threshold set to 0 after loading (D-017) |
| High model | FP32, strict (TF32 disabled), as in Part 1 |
| Reported single-model policies | Always-FP32 strict (reference), always-INT8 as above, always-FP16, always-FP32 with TF32 enabled |

**3. Batching, which is part of the treatment** (RES-020). `plan_batches` of
`scripts/score_batched.py`: rows ordered by token length and then by the SHA-256 of
`0:<example id>`; a batch closes when the longest row times the row count would exceed
16,384 tokens or 1,024 rows; left padding with token id 0, attention mask on the real
tokens, position ids starting at 0 at each row's first real token; the score head reads
the final position. The plan is computed over all Test-B rows at once and its SHA-256 is
recorded before any model runs. Escalated rows are batched by the same rule.

**4. Decision thresholds and the gate** (decided).

- FP32, FP16 and FP32 with TF32: the frozen Part 1 threshold on the injection score,
  0.011848179623484612.
- INT8 low model: 0.02134847454726696, the label-free matched point from validation
  (RES-018).
- Gate: the learned agreement gate of D-018, file
  `docs/evidence/part2-20261203/batched/gate-study-t0/gate.json`, SHA-256
  `3d87eecb9e899b0ed6d9403c2963afc5b3c7afedc16c73f959ff1a4005cab808`, gate name
  `learned_agreement`. A row is escalated when its gate score is at least
  -3.3468152847846575, the out-of-fold threshold for zero decisions differing from FP32
  (Yash, December 4). Development figures at this setting: 12.4% of training rows and
  12.7% of validation rows escalated; 0 decisions differing from FP32 on both; 0.39 of
  strict FP32's time on the training rows (RES-020). The realized Test-B route rate is an
  outcome, not a setting.

**5. Final decision rule.** A row that is escalated takes the FP32 decision; every other
row keeps the INT8 decision.

**6. Baselines for the gate** (decided: the confidence baseline stays).

- Confidence routing at matched coverage: escalate the same number of rows as the
  learned gate escalates on Test-B, taking those whose INT8 margin is nearest the INT8
  operating threshold.
- Confidence band of 1.5 logits, the development band of RES-020.
- Random routing at matched coverage: 100 seeded draws (seeds 0 to 99), mean and range.
- Oracle on agreement, as a nondeployable reference only.

**7. Quality analysis.** Macro-F1 is the primary endpoint, as in Part 1, with accuracy as
the named secondary; "matches FP32" is supported if the lower end of the two-sided 95%
interval of (gated minus always-FP32) is above -0.10 points. The margin is under a third of the development gap between
always-INT8 and FP32 (0.38 points), so always-INT8 is expected to fail it. Interval
procedure: the Part 1 paired, class-stratified, exact-text-cluster bootstrap with 2,000
draws and seed 20261205. Reported for every policy against always-FP32 and for the gated
policy against always-INT8: the paired difference with its interval, the count of
decisions that differ, helpful and harmful escalations, accuracy, macro-F1, injection
recall, FPR and ROC-AUC. An interval that spans zero is reported as spanning zero. The
comparison of the gated policy with always-INT8 is expected to be about 0.3 to 0.4
points and may not be resolved by Test-B's 11,758 rows; that will be said, not hidden.

**8. Cost analysis.** `scripts/measure_cascade_cost.py` on the Test-B rows: four trials
in balanced order; the statistic is the median of the summed synchronized forward time,
gate included, relative to always-FP32 in the same process; wall time, peak allocated
memory and every trial are reported. Always-FP16, always-FP32 with TF32 and always-INT8
alone are timed in their own processes on the same batches. A second cascade run
escalates to FP32 with TF32 enabled, for the comparison with always-FP32 with TF32.
Batch-one and 4,096-token development results (RES-020) are shown beside the Test-B
figures so the regime where the cascade loses is visible.

**9. What may be claimed.** Statements are scoped to this GPU, library version,
checkpoint and bulk-batched workload. Every cost sentence names "strict FP32 (TF32
disabled)". Always-FP16 and always-FP32 with TF32 enabled appear in the same table as the
gated policy. The learned gate is reported with the confidence baseline beside it. The
larger-model material (RES-017) is a labeled projection in the discussion.

**10. Release rule.** One release. Test-B is scored once per treatment under the frozen
batch plan. If a job fails before producing scores, the same configuration is rerun and
the failure is recorded. Anything changed after Test-B outcomes are seen is labeled
exploratory. Tokenizing Test-B to build the batch plan is an administrative access and is
logged in DATA_REGISTRY before any model runs.

**11. Release path.** `scripts/heldout.py` is the only Test-B loader for these scripts.
The existing guarded loader refuses held-out roles, and the hash-locked package's release
path covers Test-A only. The new loader verifies the freeze file before it opens any
population or source file, returns only verified Test-B rows, and is tested on synthetic
fixtures. The frozen configuration is first rehearsed on development rows
(`--rehearsal-role`), which does not open Test-B.

**12. Review.** Human review: Shreyas, as reported by Yash on December 4. Automated
reviews of the loader and of the analysis code are recorded separately and labeled as
automated; they support the human review and do not replace it.

**Amendment A1, December 4 (session S-20261203-01; evidence V-067).** Automated
reviews of the release code ran after the acceptance above: one of the release path,
then one of the analysis and one of access and operation. No selected setting changed:
the treatments, thresholds, gate and gate threshold, batching, baselines, primary
endpoint, margin and bootstrap of items 1 to 7 are as accepted. The amendment tightens
how the freeze is enforced, fixes reporting details the text above left open, and
changes what a frozen run does when one of its own checks fails. Shreyas's review
covered the settings; the code described here has had automated review only.

- *Enforcement (items 1, 3 and 11).* The release needs the explicit flag
  `--release-test-b`; a rehearsal needs `--rehearsal-role` with a development role; the
  two exclude each other and neither has a default. (The first review found that an
  empty rehearsal role would have run the real release. That path is closed and
  tested.) The freeze record now also fixes the hashes of the benchmark package and of
  the job launcher, and which runs exist: the cascade to strict FP32, the cascade to
  FP32 with TF32, and the four single-model policies. Its own SHA-256 is pinned in
  `scripts/release_pin.json`, which is read as data and never imported, so a different
  freeze cannot be substituted without a visible change of that file. Before Test-B is
  opened the run checks, in order: the freeze and its pin;
  `CUBLAS_WORKSPACE_CONFIG=:4096:8`; that no environment variable overrides TF32; that
  the script Slurm is executing is the frozen launcher; the model assets and
  checkpoint; the Part 1 software versions; and that the GPU is an A100 80GB. The
  loader measures that no Test-A identity is among the rows it returns. The launcher
  reads bytecode only from a new, empty directory. Three further refusals come after
  the rows are read and tokenized but before any model scores them: explicit position
  ids, the count of 196 quantized layers, and agreement of the gate file with the
  freeze. They depend only on the code, the assets and the environment, so a release
  from the same code export and environment as a completed rehearsal passes them.
- *On Test-B a frozen run does not stop on a check of its own scores.* During
  development the cascade stopped when an escalated row's margin differed from the same
  trial's full FP32 pass by more than 0.001 logits (strict FP32 only), or when
  escalated decisions differed in more than the larger of 2 rows and 0.5% of the
  escalated rows (both cascades). The review showed that on Test-B this would stop the
  run after the population had been scored, before the per-row scores were saved, and
  that an unchanged rerun would stop the same way. A frozen run now saves the per-row
  scores of the first trial before it checks anything, records a failed check and
  continues. The analysis works from the executed scores, counts the affected rows and
  prints a warning; the cost table does not, so the warning is repeated beside it when
  results are written. Outside a freeze the stop is kept, with the scores already
  saved. A rehearsal on validation rows still stops if escalating nothing or everything
  does not reproduce the single models; Test-B has no such check. Development headroom:
  the largest margin difference seen was 0.000045 logits (V-066).
- *Quality analysis (item 7).* The learned gate and the confidence band are analysed
  from the decisions the run executed: an escalated row takes the score its escalation
  pass returned, and the result must reproduce the counts and metrics the run recorded.
  Confidence routing at matched coverage, random routing and the oracle were not
  executed; they are rebuilt from the saved scores and labeled so. ROC-AUC is reported
  for single-model policies only, because a gated policy has no single score. There is
  one confirmatory test, the rule of item 7; every other interval is descriptive. If
  no decision differs, the bootstrap interval is [0, 0] at any sample size, so the
  report adds, outside the frozen rule, the exact one-sided 97.5% bound on the share of
  exact-text groups whose decision could differ and the worst-case change of macro-F1
  at that share, compared with the margin. With TF32 a row's score depends on its
  batch; escalated rows whose escalation pass and full pass decide differently are
  counted separately from rows the gate did not escalate.
- *Cost analysis (item 8).* The statistic is a ratio of medians: the median over the
  four trials of a policy's summed forward time, divided by the median for always-FP32
  in the cascade process. The lowest and highest per-trial ratio are reported beside
  it. Always-FP32 strict is also timed alone in its own process, so there are six
  measurements: two cascades and four single models. A single-model ratio compares two
  processes and is labeled so.
- *Release rule (item 10).* The six measurements run in a fixed order in one job and
  stop at the first failure. A full release writes a marker beside the staged Test-B
  identities; the launcher refuses a second full release from the same inputs. A
  measurement that has no complete record is rerun unchanged through the launcher's
  measurement list, which requires that marker and refuses an empty or malformed list;
  its partial output is kept and, where it holds scores, compared with the rerun. A
  measurement with a complete record is never rerun; that last rule is procedural and
  rests on the run register, as does the rule that a release record counts only if it
  sits in a launcher output directory beside the launcher's own files: the launcher
  identity reaches the run as an environment variable, which shows an honest operator
  used the frozen launcher and cannot prove it. The marker is written before the
  output directory is made, so a submission that fails before any measurement starts
  still leaves it; the first release is then the measurement list naming all six. If a
  secondary record cannot be produced, the analysis
  runs without it only with `--allow-missing-secondary` and stamps the output
  incomplete; the confirmatory test uses the strict cascade alone. The job's time limit
  is 60 minutes, the most the `sharing` partition allows. Rows of the official test
  file, Test-A and Test-B together, average 161.7 tokens after the 1,024-token cap
  against about 125 for development rows (the text-free length audit of November 17),
  so the expected runtime is about 43 minutes, not the 35 a row count suggests. The
  measurement the analysis does not need, always-FP32 alone, runs last.
- *Staging.* The cluster's development directories hold no held-out file. The Test-B
  and Test-A identities, the population summary and the official test source are
  staged in a separate release directory, and that access is logged in DATA_REGISTRY
  before the release job is submitted.

**Freeze record.** `docs/evidence/part2-freeze-20261204/freeze-02.json`, written from
commit `649eb97` on December 4, SHA-256
`7e2d1ae387be385d1bef382b2017a1016967f93cc8576bc95e44d080fbdb63b5`, pinned in
`scripts/release_pin.json`. It is first used for the rehearsal on validation rows. If
the rehearsal or a review requires a change to a frozen file before Test-B is read, a
new freeze record is written, this one is kept, and the supersession is recorded here.

*Superseded, never used:* `freeze.json` (SHA-256 `e7c4f35e…0900`, from commit
`57c3c47`). Its launcher asked for 90 minutes, which the partition rejects; the launcher
now asks for 60. Nothing else differs between the two records, and no job ran under
the first.

**Release authorization, December 4.** The rehearsal under `freeze-02.json` met its
completion condition and an independent automated recomputation reproduced it (V-068).
Yash was given the review findings, the limits of the rehearsal and the expected run
time, and was told that the release code had changed after Shreyas's review (Amendment
A1). He authorized the single Test-B release: "yes, run the Test-B release. i confirmed
with my teammates". The teammates' confirmation is as Yash reported it; the record
holds no separate statement from them. No frozen file changed between the freeze
record and this authorization.

**Unchanged.** D-001 through D-018, every Part 1 result and its evidence, and the
frozen Part 1 threshold.

### D-020 — Merge `yash/part2-gate-study` into `main`, December 5

**Authority.** Yash, December 5, 2026, session S-20261203-01: "Merge the branch we
created into main."

**Decided.** The Part 2 branch is merged into `main` with a merge commit. The default
branch of the public repository then holds the Part 2 code, evidence and records that
the final report links to. The branch's commits stay in the history as they are.

**State at the merge.** `main` had not moved since the branch was created (commit
`9612119`, December 1), so there is no conflict. Against `main` the branch adds files
under `scripts/`, `tests/` and `docs/`, and changes README, `.gitattributes` and
records under `docs/`. It changes no file in `precision_benchmark/` and no existing
script or test. The final check V-070 passed before the merge.

**What the merge does not establish.** No teammate review of the Part 2 code or of
RES-021 is recorded. That review stays open (STATUS) and is not implied by the merge.

**Carried out.** December 5, 2026: merge commit `7b26afd`, with parents `9612119`
(`main`) and `1163899` (the branch), pushed to `main`. The merged tree is identical to
the branch tip. In a fresh clone of the merged `main` the 303 unit tests pass and the
regeneration and claim checks of V-070 have no failure.

**Unchanged.** D-001 through D-019, every result and its evidence, and the freeze. For
later work the rule stays: work on a branch, and no direct push to `main` without a
decision.
