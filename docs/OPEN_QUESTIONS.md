# Open questions and blockers

Register of unresolved choices and uncertainties affecting concrete project work. An open
question is not a demonstrated failure. Resolved entries retain links to the decision or
evidence that answered them.

## Initial questions

| ID | Question | Resolution boundary | Current state |
|---|---|---|---|
| Q-001 | What exact model, tokenizer and dataset revisions are available, and what are their actual schemas and label mappings? | P1-A, before relying on predictions. | Resolved for P1-A input scope: ASSET-001/002 and V-034 through V-038 verify exact sources, native tokenizer/configuration, label orientation/head descriptor and all-source lengths. Full model loading, original batch-one pooling and three precision treatments are additionally verified by V-041; main-study choices remain P1-C. |
| Q-002 | What Test-A/Test-B allocation supplies adequate class support and duplicate isolation while preserving a useful untouched extension holdout? | Before any Part 1 official-test model-performance inspection; see D-006. | D-008 approved 50/50; review-ready memberships verified V-018–V-021. Independent construction review passed; D-009 removes teammate waits. Test-A released under the December 1 freeze. Test-B release remains pending for Part 2. |
| Q-003 | What duplicate/conflicting-label issues exist, and which development eligibility manifests remove held-out overlaps and separate gate fitting from validation selection? | Audit in P1-A; resolve exclusions and relevant sensitivity analyses before affected fitting/evaluation. | Exact audit completed (V-008): no cross-split overlaps/conflicts; 71 duplicate groups within test. Projection removes no development rows. D-008 construction now applies exact grouping/eligibility (V-021); unperformed human review and residual near-duplicate limits remain documented; D-009 permits independent continuation. |
| Q-004 | Which preprocessing and common execution conditions produce a valid, feasible three-precision comparison? | Development investigation in P1-B; P1-C freeze. | D-014 freezes cap 1,024, original unpadded batch one, and matched A100 treatments verified in validation and profiling. |
| Q-005 | Which quality metric is primary, and which shared-threshold selection rule reflects the intended comparison? | Selection from documented candidates before P1-C freeze. | D-014 selects macro-F1 and the FP32-validation search and tie rule. RES-007/V-049 establish the unique selection. The December 1 P1-C release freezes 0.011848179623484612. |
| Q-006 | What profiling and uncertainty budget is adequate for stable, interpretable results? | Pilot in P1-B; main-plan freeze in P1-C. | D-014 selects the repeated profiling budget and paired group bootstrap. RES-008/V-050 verify all 18 trials and document their limits. The December 1 review released the paired Test-A evaluation. |
| Q-007 | Which low/high precision pair offers useful recoverable-error headroom and measured cost differences? | P2-A, using development evidence. | Resolved by D-016 and D-017 (December 3 and 4): INT8 with the outlier path off first, strict FP32 on escalation, in padded batches. Evidence RES-010, RES-011, RES-013, RES-018. Test-B outcome: RES-021. |
| Q-008 | Which permitted features and learned-gate family predict net benefit beyond simple confidence routing? | P2-C development and diagnostic iterations. | Resolved by D-018 (December 4): logistic regression on six score and length features. It matched the confidence band on development data (RES-019) and on Test-B (RES-021); the hidden-state gate did not meet its declared adoption rule. No feature set was found that beats confidence routing. |
| Q-009 | What accuracy tolerance, cost budget or tradeoff objective selects the gate's operating point? | Before final policy selection and Test-B exposure. | Resolved by D-019 items 4 and 7 (December 4): the gate threshold with zero decisions differing from FP32 out of fold; macro-F1 non-inferiority to always-FP32 at 0.10 points. |
| Q-010 | Which residency/loading scenario is practical, and does measured complete cascade cost support the desired claim? | P2-D, before the final evaluation freeze. | Resolved for the resident scenario (D-016, D-019 item 1): both models loaded in one process, memory reported; on-demand loading is not claimed. Measured cost: RES-020 (development), RES-021 (Test-B). It supports a saving against strict FP32 only; FP32 with TF32 enabled and FP16 alone are cheaper. |
| Q-011 | What protected validation-selection arrangement is needed after repeated exploration? | Before extensive Part 2 tuning; candidate arrangements include training-only cross-validation or a fixed validation partition. | Resolved (D-018, D-019): the gate and its threshold come from out-of-fold training scores; validation fixed the low model's matched operating point and served as an out-of-sample check; Test-A selected nothing; Test-B was read once after the freeze (EXP-014). |

The candidate settings and permitted data roles are defined in [ROADMAP.md](ROADMAP.md),
[RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md) and [EXTENSION.md](EXTENSION.md). This register
tracks whether questions have been resolved; it does not establish a competing method.

## Access and exposure follow-up

### Q-012 — Authorized access to the selected gated checkpoint

- **Raised/date/phase:** 2026-11-17, P1-A; local access audit requested by Yash.
- **Type/evidence:** Verified access blocker: public pinned model API/card/license return 200; configuration/tokenizer files return HTTP 401 without authentication (V-009).
- **Historical local state (S-20261117-03):** Yash now reports accepting model access. A new local check still found no configured Hub credential; the unauthenticated pinned config request returned 401 (V-010). Account acceptance and authenticated local retrieval are separate conditions. No token was displayed or saved to project artifacts.
- **Historical access check (S-20261117-05):** Resolved for authenticated asset access. Yash privately configured a read token using an explicitly authorized Python login alternative after Windows blocked the hf.exe launcher. All seven selected files and bounded header ranges were retrieved and verified (V-022), with no token in chat/project/Git. That check covered metadata and the header. V-039 records the later full-weight download.
- **Next action:** Reuse retained pinned assets and the fully verified checkpoint. Native Explorer tokenizer and three-treatment GPU execution are now verified (V-034/V-041); Windows policy remains unchanged. Do not repeat access acceptance or confuse historical unauthenticated 401s with authenticated access.
- **Independent work:** Administrative data audit and evaluator integration completed; environment inventory is retained. No substitution of a different classifier or silent relaxation of the access requirement.

### Q-013 — Prior external test exposure and final partition design

- **Raised/date/phase:** 2026-11-17, P1-A.
- **Known at the P1-A administrative checkpoint:** That work processed all splits administratively and viewed aggregate statistics; an incidental source-page view showed training snippets (EXP-002). No model performance or test prompts were displayed. Exact training/test overlap is zero; near-duplicate relationships and prior team access remain unknown.
- **Next action under D-009:** Continue from verified D-008 memberships and inspect incoming work/artifacts when pushed. Do not wait for or routinely solicit separate exposure attestations. Preserve unknown history; assess actual leakage if discovered and bound affected claims. No invented sealed-history claim or silent allocation change.
- **Earlier candidate evidence (now followed by approved D-008):** V-011 and `docs/evidence/p1a-partition-candidates-20261117.json` provide reproducible group-preserving 50/50 and 60/40 support proposals. Automated recommendation is 50/50 for equal support across both committed studies; no selection/freeze or power claim. Final eligibility, ratio/algorithm/seed and exposure controls require the requested team/user decision.
- **Status:** Yash reports no prior test inspection to his knowledge; this is not an independently verified history for every teammate. Authenticated asset access now succeeds (V-022/Q-012 resolved); Q-015 documents the Windows native-runtime block and the subsequently verified Explorer route. D-008 now selects the design and V-021 constructs review-ready memberships; human review remains unperformed but is not a continuation gate under D-009; test releases and empirical phase prerequisites remain unchanged.

## Question record schema

### Q-[next unique number] — [question]

- **Raised by / date / phase:** [actual values]
- **Type:** [design choice / scientific uncertainty / verified technical blocker]
- **Why it matters:** [dependent goal, claim or task]
- **Known evidence:** [source/evidence IDs]
- **Missing information:** [specific unknown]
- **Candidate answers:** [bounded alternatives and their tradeoffs]
- **Smallest useful investigation:** [permitted data, expected observation and cost]
- **Owner / resolution boundary:** [actual assignment or unassigned; relevant deadline or phase]
- **Status:** [open / investigating / resolved / deferred with reason]
- **Resolution:** [answer with decision, validation, run or result references]
- **Effect on existing work:** [what remains valid and what changes]
- **Blocker evidence, if applicable:** [attempted operation, conditions, observed failure and smallest reproduction]
- **Independent work, if blocked:** [useful actions that remain possible without the missing dependency]

### Q-014 — Explicit tokenizer and pooling semantics

Original P1-A question (see the P1-B resolution below): V-016/V-022/RES-002 establish the source-level PAD mismatch and EOS-sensitive pooling
choice. Verify actual wrapper behavior, NFC/special-token handling, explicit cap and
single-versus-padded agreement in an approved runtime. Proposed first reference is original
unpadded batch one; standard PAD=EOS or a mask-based adapter are unselected alternatives.
Do not silently change head pooling, strip delimiters, resize embeddings or substitute a
base tokenizer. No real outputs exist to invalidate; the pilot proposal must state these checks.

### Q-015 - Windows native block; approved Explorer CPU/GPU routes verified

Current disposition: the approved Explorer CPU tokenizer/configuration and GPU inference routes
are verified by V-034 through V-041. Windows itself remains blocked; its policy was not changed.
The following paragraph preserves the earlier local failure and conditions preceding authorization.

V-017 records `regex._regex` DLL import blocked while importing Transformers. The user
authorized the Python login alternative for the separate blocked hf.exe launcher; that
authorization does not remove the native-runtime block. No security policy was weakened or
blocked module retried through a substitute execution path. An approved executable runtime
(for example, provisioned university-cluster access) or user/administrator resolution is
needed before token-length and inference checks. Preserve the installed environment/logs;
do not reinstall blindly. Standard-library administrative construction and authenticated
HTTP/header retrieval have completed independently. CUDA/PyTorch/bitsandbytes feasibility
is still untested and no expensive experiment is authorized by an environment proposal.

### S-20261117-06 disposition of coordination and runtime dependencies

D-009 supersedes separate teammate review/exposure declarations as automatic wait
conditions. Q-013 remains an uncertainty to report and assess if new evidence arrives,
not a request to stop until each teammate answers. Communicate completed overlapping
work and shared settings to affected teammates; inspect their actual pushed contributions.
V-025 confirms Q-015 is a real enforced native-library block. It does not prevent the
standard-library input preflight now completed in V-026. No Viraj-specific missing code
or artifact is demonstrated to block the current work.

### Q-016 - Official-test length administration (resolved by D-011 / V-037 / V-038)

The initial native development run deliberately excluded official test, leaving its token
lengths as an explicit remaining P1-A requirement. Yash separately approved the total-only
administrative route in D-011. R-P1-A-20261117-08 completed all 23,516 source rows, and V-038
independently verified source/support, total histogram/statistics and runtime identity.
The all-split length requirement is complete; no inference guard or test-performance freeze
changed. The cap 1024 pilot proposal in RES-003 preceded any test-token statistics and remains
development-derived and unfrozen. No model result or cap choice follows from this audit.

Q-014 now includes verified original batch-one model/EOS pooling (V-041), while padded
equivalence remains unsupported. Q-015 includes verified approved Explorer CPU and GPU
routes; Windows itself remains blocked and its policy is unchanged. The P1-A closeout
below preserves the earlier state before that P1-B execution.

### P1-A closeout disposition - November 17

Q-001/Q-003 source/schema/label/group/eligibility/input-contract requirements are completed
within recorded audit limits. Q-002's construction is selected and verified by D-008;
performance release still awaits the proper freezes. Q-012 access and the approved CPU
portion of Q-015 are resolved; Windows itself is unchanged. D-011 and V-037/V-038 resolve
Q-016's all-split length requirement. Q-013 remains a disclosed unknown-history limitation
under D-009, not an attestation wait. Q-004/Q-014 now concern actual model/GPU/precision
and pooling checks in P1-B. No model-weight load, pilot configuration approval or final
threshold selection is inferred from P1-A completion.

### P1-B closeout disposition - November 17

Q-004 now has actual same-GPU FP32/FP16/LLM.int8 feasibility evidence and complete compatible
pilot predictions (V-041/V-042). Q-014 is resolved for original unpadded batch-one/EOS
pooling and explicit rejection of padded batches; a different batching/pooling policy
still needs validation if proposed. Q-015's approved Explorer GPU route now works with
recorded native versions and actual hardware; Windows policy remains unchanged.
Q-005/Q-006 remain open for the primary endpoint, final validation threshold rule,
uncertainty and repeated profiling decisions in P1-C. Pilot 0.5/cap 1024 and observed resource
samples do not close those choices. No Viraj-specific missing deliverable blocks the
completed inference/report contribution. Report assembly can use the portable bundle;
test releases and full learned-gate requirements remain unchanged.

## Part 2 design decision

### Q-017 - What should Part 2 claim, and against which baselines?

Raised December 3, 2026 (S-20261203-01). **Resolved.** Yash chose the batched variant
of option B described below (D-016, December 3), then the low model (D-017), the gate
(D-018) and the freeze with its endpoint and margin (D-019), reporting his teammates'
agreement and Shreyas's review. The ten conditions of the design review below were
carried into D-019, and the Test-B outcome is RES-021. The text below is kept as
written on December 3, when nothing had been adopted.

**Why this is open.** Part 2 was planned around two expectations: INT8 first would be
cheaper than higher precision, and a gate would recover quality by escalating some
requests. The December 3 evidence does not support either on this hardware and library.

- Cost (RES-010, RES-011): the INT8 forward is 3.4 times slower than FP16 at batch one
  and stays slower at every measured batch size. It passes FP32 only in large batches,
  where FP16 alone is faster still.
- Quality (RES-009, RES-012, RES-013): the treatments make nearly the same decisions.
  FP16 and FP32 differ on 4 of 18,909 training decisions; INT8 and FP32 on about 1%.
  Those rows sit next to the threshold, where both treatments are near chance. FP32 is
  right on about three of five of them, so INT8 is slightly worse (0.2 to 0.3 accuracy
  points), and which way a given change goes is not predictable from features available
  before the high pass (ROC-AUC 0.52). An oracle gate would gain at most 0.3 to 0.4 points
  over always-FP32. INT8's small macro-F1 edge on Test-A is a shifted operating point.

**Options.**

| Option | What Part 2 would claim | Main cost or risk |
|---|---|---|
| A. Test the original design and report it straight | Whether INT8-first escalation recovers quality or saves time, with always-FP16 added as a baseline and comparisons at matched operating points | Expected result is negative on both counts: on development data routing reaches FP32's quality at a 5 to 10% route rate but does not pass it, at 3.4 times FP32's time (RES-013). The contribution is the mechanism, the measured break-even condition and a clear recommendation. Fits the current scope and schedule. |
| B. Fidelity framing | How cheaply a cascade can reproduce the FP32 reference decisions (INT8 or FP16 first, FP32 on escalation), measured in a batched setting | Needs a validated padded-batching path. FP32 agreement has no value in itself, because FP32 is not more correct than FP16 (RES-009). |
| C. CPU scenario | INT8 with integer kernels first, FP32 on escalation, on CPU (RES-014) | Scope change: new quantization backend and hardware, new development and held-out scoring. The probe shows a real speedup. On 512 rows it finds no quality gap for a gate to close in the per-channel variant, with a resolution of about 1.2 ROC-AUC points. |
| D. Look for a low-precision variant with a real quality gap | A gate that recovers measurable quality | No such variant is also cheaper in time on the GPU (RES-011). Risks an open-ended quantization search, which README places out of scope. |

**Sub-decisions.**

1. **Baselines and pair.** Add always-FP16 to every Part 2 comparison. Decide whether
   the high-precision reference is FP32 (as first planned) or FP16 (the checkpoint's
   stored precision).
2. **Thresholds.** Three candidates, all selected on eligible validation only:
   (a) one shared FP32-selected threshold for all returned predictions (current
   protocol); (b) the same macro-F1 rule applied to each treatment's own validation
   scores; (c) a label-free matched operating point, where each treatment's threshold is
   set so that it predicts as many validation positives as FP32 does at the frozen
   threshold. RES-012 and RES-014 show how (a) turns a score shift into an apparent
   quality difference. On development data (b) did not equalize operating points,
   because the rule's choice on 1,000 rows is noisy and moved INT8's threshold the other
   way; (c) did (RES-013). Test-A cannot confirm whichever is chosen, because the
   question was prompted by seen Test-A behavior.
3. **Batched cost.** Decide whether to build and validate a padded batched path so the
   cascade's cost can be measured where batching applies, or to scope cost claims to
   batch one plus the equal-length sweep of RES-011.
4. **Budget.** Set a Part 2 GPU budget. December 3 usage is in the experiment register.
5. **cuBLAS workspace setting.** All Part 1 timings include
   `CUBLAS_WORKSPACE_CONFIG=:4096:8`, which adds about 11 ms to each batch-one request
   and changes no score (RES-015). Decide whether Part 2 cost measurements keep it for
   comparability with RES-008, drop it, or report both, and whether Part 1's report
   should carry a note or a sensitivity profile. Published Part 1 values stay as they
   are either way.

**Recommendation recorded for Yash on December 3 (not adopted).** Option A, with
always-FP16 added as a baseline, the matched operating point (c) as the primary quality
comparison and the shared frozen threshold (a) reported beside it for continuity with
Part 1, cost claims scoped to batch one plus the RES-011 sweep, and one Test-B release
after the gate and every threshold are frozen. Reasons: it keeps the committed
learned-gate study, needs no new treatment or hardware, and the development evidence
already explains the expected outcome. Option C is the only setting found where the cost
premise holds, and could be added as a second, clearly separate scenario if the team
wants one and the budget allows.

**Yash's proposed direction, December 3 (under review; not adopted).** A variant of
option B: batched inference, INT8 first with FP32 on escalation, cost compared with
always-FP32, quality compared with always-INT8 and always-FP32, where matching FP32 is
enough if the cascade is faster than FP32. FP16 would be disclosed as faster, with the
measured mechanism and the LLM.int8 paper as the explanation, and a projection would show
when INT8 could overtake FP32 and FP16 in a larger model.

What the existing measurements project for it (equal-length synthetic batches, INT8 on
all rows plus FP32 on a 5 to 10% escalated sub-batch; a projection, not a measured
cascade): no saving at 2,048 tokens per batch (1.01 to 1.25 of always-FP32), 0.64 to
0.78 at 4,096, 0.51 to 0.58 at 8,192 and 0.49 to 0.55 at 16,384. The same cascade costs
2.0 to 4.5 times always-FP16. Both models resident need 3.3 to 8.3 GiB against 2.4 to
5.1 GiB for FP32 alone.

An independent automated design review judged the proposal not defensible as worded and
defensible as a conditional result if these hold:

1. Always-FP16 is a row in every results table and named in every headline sentence. On
   the training rows FP16 alone agrees with FP32 on 99.98% of decisions; the cascade at a
   5% route rate reaches 99.96%.
2. Cost is measured, not projected: a validated padded batched path, real request
   lengths, the actual escalated sub-batches, both models resident, memory reported, and
   every batch budget shown, including batch one and 2,048 tokens where the cascade
   loses. The report says the batched regime was chosen after the December 3
   measurements, and names the workload (bulk scoring, not per-request guarding).
3. Development scores are collected again under a frozen batching policy, because INT8
   scores depend on the batch (RES-011). The batch-one headroom in RES-013 is not
   evidence for the batched system. A re-batching test reports how often an INT8
   decision and a cascade decision change with batch composition.
4. "Matches FP32" is a predeclared non-inferiority test on one primary endpoint, with a
   margin small enough that always-INT8 is expected to fail it.
5. The gate, the escalation band and every threshold are selected on training rows with
   cross-validation; validation is used once as a check; the band is an absolute margin
   width, not a quantile of the evaluation set; everything is frozen before Test-B.
6. A learned gate is still trained and reported beside confidence, random and oracle
   routing, including the expected null.
7. FP32 is labeled strict FP32 (TF32 disabled, as frozen in Part 1), and FP32 with TF32
   enabled is reported as a sensitivity row. If that row is as fast as INT8, the
   "faster than FP32" headline is dropped. Measured on December 3 (RES-016): FP32 with
   TF32 enabled is faster than INT8 in every cell, so the headline has to read "faster
   than strict FP32 (TF32 disabled)" and the TF32-enabled row has to be shown.
8. One cuBLAS workspace setting is chosen for every arm (sub-decision 5).
9. Any larger-model projection is labeled a hypothetical, built from measured
   components, and placed in the discussion. The sources support INT8 overtaking FP16
   for one layer's multiply from model dimension 5,140, and do not support it end to end
   (SOURCES, December 3). A one-layer sweep on this GPU is queued (jobs 12387477 and
   12387478).
10. The team agrees to the scenario, the padded path (it replaces the frozen unpadded
    batch-one contract of D-013 and D-014), the endpoint and margin, and the threshold
    rule before any run feeds a claim. Fallback: option A, if the padded path does not
    reproduce FP32 batch-one decisions within one working day.

**Next investigative action if no option is chosen yet.** P2-B and P2-C on development
data, which every option needs: the declared routing baselines and the gate study on the
paired development scores, including representation features from the low pass, which
RES-013 did not try.
