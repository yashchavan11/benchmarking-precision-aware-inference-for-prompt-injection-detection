# Current project state and handoff

## Current state - Part 2 frozen, Test-B release submitted (job 12412893), December 4

**Snapshot.** Prepared December 4, 2026, about 19:40 US Eastern, session S-20261203-01,
Yash directing with Claude Code assistance. All of this work is on branch
`yash/part2-gate-study`; `main` is unchanged at the Part 1 state, and no Part 1 result,
threshold or evidence file was modified. Read D-015 (working rules), D-016 (scenario),
D-017 (low model), D-018 (gate) and D-019 with its Amendment A1 (the freeze) first.

**The Part 2 design.** Bulk batched scoring on one A100. INT8 with the LLM.int8 outlier
path off scores every row; a learned gate (logistic regression on six score and length
features) selects rows for strict FP32, whose decision they take. Always-FP32 with TF32
disabled is the cost and quality reference. Always-INT8, always-FP16, always-FP32 with
TF32 enabled and a confidence band are reported beside it. The Part 1 cuBLAS setting is
kept. Yash reported his teammates' agreement to the batched design.

**What is established** (development evidence only; Test-B unread, Test-A used only as
already-seen data):

| Finding | Record |
|---|---|
| Why INT8 is slow: a fixed cost per quantized layer, 80% of it the outlier path | RES-010 |
| Batch one is overhead-bound; INT8 passes strict FP32 only in batches and never reaches FP16 | RES-011 |
| INT8's Test-A macro-F1 edge was a shifted operating point | RES-012 |
| At batch one the treatments decide alike; an oracle gate gains at most 0.3 to 0.4 points over FP32 | RES-013 |
| The Part 1 cuBLAS setting adds about 11 ms to short batch-one requests | RES-015 |
| FP32 with TF32 enabled is three times faster than strict FP32 | RES-016 |
| One-layer projection: LLM.int8 would overtake FP16 from a model dimension of about 4,096, in large batches | RES-017 |
| Padded batching is valid for FP32 and FP16; INT8 alone is worse than FP32; turning the outlier path off is the only outlier setting that buys much speed | RES-018 |
| A learned gate matches the confidence band; adding the low model's hidden state did not meet the declared rule | RES-019 |
| Measured in one process: the learned-gate cascade takes 0.36 to 0.39 of strict FP32's time and matches its decisions, ties FP32 with TF32 enabled, and is slower than FP16 | RES-020 |

Checks are V-055 through V-068. Evidence and regeneration commands:
[Part 2 development evidence](evidence/part2-20261203/README.md). 303 unit tests pass.
RES-014 (CPU probe) is exploratory and outside the chosen design.

**Freeze.** D-019 is accepted (Yash reported Shreyas's review on December 4) and
amended by A1 after three automated reviews of the release code (V-067). The freeze
record is `docs/evidence/part2-freeze-20261204/freeze-02.json`, SHA-256
`7e2d1ae387be385d1bef382b2017a1016967f93cc8576bc95e44d080fbdb63b5`, written from commit
`649eb97` and pinned in `scripts/release_pin.json`. It fixes every setting and the
hashes of the release scripts, the benchmark package, the gate file and the launcher.
`freeze.json` in the same folder is superseded and was never used. **Do not edit any
file the freeze hashes** (`heldout.FROZEN_SCRIPTS`, `precision_benchmark/`, the gate
file, `scripts/measure_cascade_cost.sbatch`): a change needs a new freeze record, a new
pin, a new rehearsal and an entry in D-019.

**Test-B release in progress.** Yash authorized the single release on December 4
(D-019, release authorization). The Test-B and Test-A identities, the summary and the
official test source were staged on the cluster and hash-checked (EXP-014), and job
12412893 was submitted once at 19:33 (R-P2-E-20261204-04). Until that job has run,
Test-B has not been read, tokenized or scored. **Do not submit the launcher's `release`
part again**: a second full release is refused by the marker, and only a recovery of
measurements without a complete record is allowed (checklist items 5 to 7 of the
register entry). This workstation holds the git-ignored official test source and
Test-B identities, so a frozen release command must never be run here; the run also
refuses any GPU that is not an A100 80GB and any launch outside the frozen launcher.

**Jobs.** Release job 12412893 on Explorer, pending when this was written; monitor with `squeue -j 12412893`, then read `release-01/sequence.txt`. The rehearsal of the frozen configuration on the 1,000
validation rows (R-P2-D-20261204-03, Slurm job 12403866) completed on December 4 in
12m09s and met its completion condition: six measurements complete, the frozen analysis
accepted them, 127 rows escalated and 0 decisions differing from FP32, as in RES-020.
An independent automated recomputation reproduced every number (V-068). Evidence:
`docs/evidence/part2-freeze-20261204/rehearsal-01/`. Code export and outputs on
Explorer: `/scratch/chavan.yas/precision-aware-inference/part2-frozen-20261204-02`
(`code/`, `rehearsal-01/`). Compute used before this job: 4h39m53s of A100 time across
20 jobs and 7m42s of 8-CPU time ([accounting](evidence/part2-20261203/slurm-accounting.txt));
this job: [accounting](evidence/part2-freeze-20261204/slurm-accounting.txt).

**Release expectations** (V-068). About 48 minutes of the launcher's 60-minute limit,
54 under pessimistic assumptions; the strict cascade, which carries the confirmatory
result, finishes first, after about 19 to 22 minutes. A job that reaches the limit
leaves the later measurements for the launcher's recovery list. The Test-B loader and
the two-policy branch of the run have been executed only with synthetic fixtures and
fake models. The queue for the A100s of d3233 was long on December 4: the rehearsal
waited 2h39m for a 30-minute request.

**Reusable artifacts.** Batch-one and batched development scores, the fitted gates and
the cost records, each with a receipt, under `docs/evidence/part2-20261203/`; scoring,
gate, cost, loader and analysis scripts in `scripts/` (new code stays out of
`precision_benchmark/`, which is hash-locked to the Part 1 plan); the Explorer
environment, checkpoint and partitions listed under "Reusable Explorer references" below.

| Order | Next bounded task | Recognizable completion condition |
|---|---|---|
| 1 | When job 12412893 has left the queue: check `release-01/sequence.txt` and the six records, apply checklist items 5 to 7 if a measurement has no complete record, download the text-free outputs, run `scripts/analyze_test_b.py --role test_b` and `scripts/summarize_cascade_cost.py`. | Six complete records and the frozen analysis's outputs, or a registered recovery. |
| 2 | Record the result: RESULTS entry, verification entry, register, EXP-014 completion, evidence archive with receipt, P2-D and P2-E phase records. | Each record written from the actual outputs, following checklist items 8 and 9. |
| 3 | Report and slides (F). | Tables and wording follow REPORTING, D-019 item 9 and item 9 of the release checklist. |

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
