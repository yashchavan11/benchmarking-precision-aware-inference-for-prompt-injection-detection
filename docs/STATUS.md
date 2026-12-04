# Current project state and handoff

## Current state - P2-A in progress, December 3

**Snapshot.** Prepared December 3, 2026 (US Eastern), session S-20261203-01, Yash
directing with Claude Code assistance. Phase P2-A is open. All of this session's work is
on branch `yash/part2-gate-study`; `main` is unchanged at the Part 1 state, and no Part 1
result, threshold or evidence file was modified. Read D-015 first: it holds the working
rules (separate branch, nothing pushed to `main`, reasons before any big change, no
leakage through thresholds, verification of results).

**What is established** (development evidence only; Test-B unread, Test-A used only as
already-seen data):

| Finding | Record |
|---|---|
| INT8 is slow because of a fixed cost in each of its 196 quantized layers: 20% plain quantization, 29% outlier detection, 50% outlier handling | RES-010 |
| Batch one is overhead-bound for most requests; with batching FP16 reaches up to 4.5 times FP32, INT8 passes FP32 between 1,024 and 2,048 tokens per batch and never reaches FP16 | RES-011 |
| INT8 scores change with the other rows in a batch, by up to 0.3 logits | RES-011 |
| INT8's Test-A macro-F1 edge is a shifted operating point | RES-012 |
| On 18,909 training rows FP16 and FP32 decide the same, INT8 is 0.2 to 0.3 accuracy points worse, an oracle gate gains at most 0.3 to 0.4 points, and the direction of benefit is not predictable | RES-013 |
| On a CPU a different INT8 backend is 1.7 times faster than FP32 (exploratory) | RES-014 |
| The Part 1 jobs' `CUBLAS_WORKSPACE_CONFIG` setting adds about 11 ms to every batch-one request and changes no score | RES-015 |

Checks are V-055 through V-060. Evidence and regeneration commands:
[Part 2 development evidence](evidence/part2-20261203/README.md). 230 unit tests pass.

**Open decisions (Q-017).** Nothing in scope, method or frozen settings has changed.
Yash and, for shared methods, the team still have to choose: the Part 2 pair, scenario
and baselines; the threshold policy for comparing treatments; whether to build a
validated batched path; whether cost measurements keep the cuBLAS workspace setting; and
a compute budget. On December 3 Yash proposed a batched INT8-first cascade measured
against always-FP32, with FP16 disclosed and a projection for larger models; that
proposal is under review in Q-017 and is not adopted.

**Jobs.** No job is running that later work depends on. A synthetic layer-scaling sweep
for the larger-model projection was submitted as jobs 12387477 (smoke) and 12387478
(full) under `/scratch/chavan.yas/precision-aware-inference/part2-scale-20261203-01`; it
reads no checkpoint and no data. Check `sacct -j 12387477,12387478` and the `full-01`
folder there. December 3 compute so far: 2h13m43s of A100 time and 7m42s of 8-CPU time
(EXPERIMENT_REGISTER, R-P2-A-20261203-04).

**Reusable artifacts.** Paired FP32, FP16 and INT8 development scores with receipt in
`docs/evidence/part2-20261203/development/`; analysis and diagnostic scripts in
`scripts/` (new code stays out of `precision_benchmark/`, which is hash-locked to the
Part 1 plan); the Explorer environment, checkpoint and partitions listed under
"Reusable Explorer references" below.

| Order | Next bounded task | Recognizable completion condition |
|---|---|---|
| 1 | Yash decides Q-017 (with the team where a shared method changes). | A DECISIONS entry names the pair, scenario, baselines, threshold policy, cost-measurement environment and budget. |
| 2 | Close P2-A against the roadmap gate. | PHASE_RECORDS holds a P2-A closeout with targets, features, baselines, cost assumptions and the selection design. |
| 3 | P2-B and P2-C on development data under the chosen design. | Declared routing baselines and gate study recorded; nothing selected on Test-A; Test-B still sealed. |

Not merged and not reviewed by a teammate: the branch needs a human review before any of
it is integrated into `main`.

## December 1 snapshot - Part 1 complete

**P1-A through P1-E are complete. The next scientific phase is P2-A.** Job 12287348
completed in 50m02s on the matched A100, with 11,758 predictions in each of FP32, FP16
and INT8. RES-009, V-052 and EXP-011 register the results, verification and exposure.
All native jobs are finished. No active work reservations remain for this milestone.

- [Final Test-A handoff and figures](evidence/part1-20261201/README.md): held-out quality,
  paired intervals, calibration, error cases, full raw prediction/analysis archives and
  reproduction instructions. FP16 had the same aggregate macro-F1 as FP32, with ten
  different decisions. INT8 improved recall and increased FPR; its macro-F1 difference
  has a pointwise 95% interval spanning zero.
- [Development release packet](evidence/part1-20261130/README.md): all FP32 validation
  scores, threshold selection and all 18 matched A100 profiling trials. The exact frozen
  decision is linked in the December 1 quality packet.
- [Part 1 closeout and transfer](PHASE_RECORDS.md#p1-e-closeout---transfer-to-the-learned-gate-study-december-1):
  reusable components, populations, provenance, failure/uncertainty limits, missing
  paired development predictions and full-cascade measurements. Test-A is seen and
  may not be reused for gate training, tuning or fresh confirmation. Test-B stays protected.

Hareeshwar's A100 profiling review is complete (V-053). The [December 2 speaker notes](REPORTING.md#december-2-presentation---final-resource-interpretation-hareeshwar)
use separate sources for quality and cost. [V-054](VALIDATION_LOG.md#v-054---maintenance-and-portable-evidence-replay)
records the read-only receipt verification and replay of the published evidence.

For the presentation use the Test-A quality results and the separately scoped validation
resource measurements. For the full project, next propose the bounded P2-A development
headroom investigation before selecting a precision pair or launching experiments.
Prior snapshots below preserve the context of earlier milestones.

## November 18 progress report checkpoint

The team assembled `CS5130_Progress_Report_Updated_v3.pdf` for the November 18 deadline.
The three-page report covers the four requested sections. Its classification results,
resource table, qualitative cases and plotted data agree with the registered pilot.
Yash handles submission. The repository records the review but has no submission receipt.

| Work | Evidence and handoff |
|---|---|
| Data and preprocessing | P1-A closed. [Viraj's handoff](DATASET_PREPROCESSING_HANDOFF.md) collects audit and split evidence. The shared preprocessing helper and Shreyas's provenance fix follow the native pilot in Git history. |
| Inference | P1-B closed for the verified unpadded batch-one pilot. D-012, PILOT-001 and V-039 through V-043 document all 384 predictions and their scope. |
| Evaluation | RES-004 records the quality results. RES-005 and EXP-009 document the three development error examples included in the report. |
| Resources | RES-006 and V-044 document Hareeshwar's offline analysis and length breakdown using the same native timings. V-045 records the follow-up checks. |
| Repository | The five team commits through `46ee768` were integrated by fast-forward. Git history identifies the subsequent review-fix commit. |
| Next research phase | P1-C decisions on the main protocol are pending. The threshold of 0.5 and the cap of 1,024 belong to the development pilot. Both test populations remain protected. |

## November 18 continuation and reusable artifacts (historical)

Read the P1-B closeout, D-012, PILOT-001, RES-004 including its recheck follow-up, V-039 through V-045 and REPORTING before
continuing. The [portable team bundle](evidence/p1b-pilot-20261117/comparison.json) includes
all 384 predictions, reference IDs/labels/lengths, native precision/pooling evidence, package
provenance, raw feasibility samples, complete analysis and the exact executed code package.
It supports offline reanalysis without weights, raw data, credentials or GPU access. USAGE
contains reproducible inference and analysis commands. Bundle integrity must survive Git
checkout; its exact bytes are protected by .gitattributes and the bundle inventory.

Ignored original artifacts remain under `outputs/pilot-20261117/`: preparation-01,
checkpoint-01, environment-01, stages 01/02, attempt-01, analysis-01 and review. Earlier audit
failures, superseded packages and the detached sibling review checkout remain preserved.
No native pilot attempt failed; pre-execution hardening and the unused first stage are
retained without implying they generated model results.

Reusable Explorer references (not the sole durable evidence):
- Inference environment: `/scratch/chavan.yas/precision-aware-inference/pilot-env-20261117-01/inference-env`.
- Full checkpoint/config: `/scratch/chavan.yas/precision-aware-inference/pilot-checkpoint-20261117-01/`.
- Completed run: `/scratch/chavan.yas/precision-aware-inference/pilot-run-20261117-01/project/`.
- Tokenizer and eligible training sources/partitions remain in tokenizer-audit runroot04;
  prior complete CPU audit environment remains in runroot03. Exact identities are registered
  in DATA_REGISTRY and the execution record. Verify access/hash compatibility before reuse;
  do not reinstall/redownload merely because the conversation or checkout changes.

| Order | Next bounded task | Recognizable completion condition |
|---|---|---|
| 1 | Use the reviewed v3 progress report for the course handoff. | Yash can submit the reviewed PDF. Record a submission only if confirmed. |
| 2 | Prepare the P1-C decision packet from the development evidence. | Present the proposed endpoint, validation threshold rule, preprocessing, uncertainty plan, profiling design and budget for Yash's approval. |
| 3 | Carry out approved validation work, then freeze Part 1 before Test-A. | A traceable freeze and compatible validation outputs are required before the Test-A benchmark. Complete Part 1 before the learned-gate study and Test-B release. |

[V-043](evidence/p1b-recheck-20261117.json) rechecks the original pilot. V-045 covers the
report-era test counts and the resource validator. Repeated, shape-aware profiling and
end-to-end throughput remain future experiments. The pilot's forward timer and GPU memory
peak have different boundaries, as documented in RES-004 and RES-006.

No further scientific experiment is silently authorized by completing the report pilot.
Unknown prior external exposure, annotation truth, near-duplicates and pretrained
contamination remain disclosed limits. Automated reviews are not human signoff. No effective
context-window claim is made.

## Continuation fields for subsequent snapshots

The current snapshot and immediate continuation above are replaced as work advances.
These field definitions supply the additional detail needed when actual artifacts and
execution exist; they are not completed work records.

| Field | Information needed for a reliable continuation |
|---|---|
| Snapshot provenance | Preparer, actual date/timezone, phase and session ID. |
| Changes since prior snapshot | Brief changes with links to the chronological session entry and affected decisions/evidence. |
| Reusable artifacts | Durable location, version/hash where relevant, compatible configuration, data membership and exposure status. |
| Ownership and reserved work | Owner, bounded task, affected files/interfaces and other contributors' work to preserve. |
| Partial edits and jobs | Actual system and process/job IDs; queued/running/interrupted state; saved checkpoint; output/log references; safe verification or resume action. |
| Uncertainty | Verified blockers separately from open hypotheses, with question IDs and the next useful investigation. |
| Next actions | Ordered bounded tasks, normally up to three, with the specific records/artifacts they depend on. |
| Required checks and review boundary | What must be verified, which downstream action depends on it, and what evidence establishes completion. |
| Next-phase transfer | The preceding phase closeout and its reusable outputs, limitations, invalidated evidence and required follow-up. |
