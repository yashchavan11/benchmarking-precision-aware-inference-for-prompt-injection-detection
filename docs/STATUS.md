# Current project state and handoff

## Phase F technology audit — December 14

Shreyas's requested changes are local on `technology-reproducibility` from `e2cae53`.
Run `python3 reproduce.py` from the repository root to check the saved evidence.
The [audit](TECHNOLOGY_AUDIT.md) and [V-072](VALIDATION_LOG.md#v-072) record a
successful CPU run and the limitations. No GPU job is active. To verify fresh inference,
use the [validation rehearsal](USAGE.md#one-command-gpu-inference-and-reporting-rehearsal)
on a provisioned A100 and inspect its status, validation report and both cost summaries.
Test-A and Test-B remain closed. Hosted CI has been configured and awaits execution.

The earlier V-071 changes reached main at `2243058`. The revised report and deck
sources were included in the V-072 checks. Course submission status was not verified.

## Current state - both parts complete, Part 2 merged into `main`, December 5

**Snapshot.** Prepared December 5, 2026, session S-20261203-01, Yash directing with
Claude Code assistance. The Part 2 work was done on branch `yash/part2-gate-study` and
was merged into `main` on December 5 at Yash's direction (D-020, merge commit
`7b26afd`). No Part 1 result,
threshold or evidence file was modified. Read RES-021 (the Test-B result), D-019 with
its Amendment A1 (the freeze) and the Part 2 closeout in PHASE_RECORDS first; D-015 to
D-018 give the working rules, scenario, low model and gate.

**The Part 2 design.** Bulk batched scoring on one A100. INT8 with the LLM.int8 outlier
path off scores every row; a learned gate (logistic regression on six score and length
features) selects rows for strict FP32, whose decision they take. Always-FP32 with TF32
disabled is the cost and quality reference. Always-INT8, always-FP16, always-FP32 with
TF32 enabled and a confidence band are reported beside it.

**The Test-B result (RES-021, checks V-069).** One release, job 12412893, six
measurements complete on the first submission, nothing selected or rerun afterwards.

| Policy | Rows sent to FP32 | Macro-F1 | Decisions differing from FP32 | Time relative to strict FP32 (TF32 disabled) |
|---|---:|---:|---:|---:|
| Always-FP32, strict | all | 0.7417 | 0 | 1.00 |
| Always-INT8, outlier path off | none | 0.7275 | 354 | 0.29 |
| Gated, learned gate | 24.1% | 0.7417 | 2 | 0.62 |
| Gated, confidence band (baseline) | 25.8% | 0.7415 | 2 | 0.65 |
| Always-FP32 with TF32 enabled | all | 0.7416 | 2 | 0.33 |
| Always-FP16 | none | 0.7411 | 5 | 0.25 |

- The one declared test passed: gated minus always-FP32 macro-F1 is +0.000 points, 95%
  interval [-0.024, +0.024], inside the 0.10-point margin.
- The gated policy is 1.42 macro-F1 points better than INT8 alone [+1.00, +1.85].
- The saving exists only against strict FP32. FP32 with TF32 enabled and FP16 alone
  are cheaper than the cascade.
- The learned gate does about what the confidence band does.
- The gate escalated 24.1% of Test-B rows against 12.4% to 12.7% in development, so the
  saving is smaller than the 0.39 to 0.52 measured there (RES-020).

**Development findings behind it.**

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
| Measured in one process on development rows: the cascade takes 0.36 to 0.39 of strict FP32's time and matches its decisions | RES-020 |

Checks are V-055 through V-069. Evidence and regeneration commands:
[Part 2 development evidence](evidence/part2-20261203/README.md) and
`docs/evidence/part2-freeze-20261204/` (freeze, rehearsal, release). RES-014 (CPU probe)
is exploratory and outside the chosen design.

**Data exposure.** Test-A has been seen since December 1 (EXP-011) and Test-B since
December 4 (EXP-014). No untouched evaluation population remains. Any further analysis
of the Test-B records is exploratory and must be labeled so (D-019 item 10).

**Frozen files.** The freeze record is
`docs/evidence/part2-freeze-20261204/freeze-02.json`, SHA-256
`7e2d1ae387be385d1bef382b2017a1016967f93cc8576bc95e44d080fbdb63b5`, pinned in
`scripts/release_pin.json`. Keep the files it hashes unchanged (`heldout.FROZEN_SCRIPTS`,
`precision_benchmark/`, the gate file, `scripts/measure_cascade_cost.sbatch`): the
committed analysis commands verify those hashes, so an edit would stop RES-021 from
being regenerated. **Do not submit the launcher's `release` part again.** The release
is complete; the marker on the cluster refuses a second one. This workstation holds
the git-ignored official test source and Test-B identities, so a frozen release command
must never be run here.

**Jobs.** None running or queued. Release job 12412893 completed on December 4 in
49m07s; the rehearsal job 12403866 completed the same day in 12m09s. On Explorer,
`/scratch/chavan.yas/precision-aware-inference/part2-frozen-20261204-02` holds the code
export (`code/`), `rehearsal-01/`, `release-01/` with its archive, and the staged
inputs with the release marker (`inputs/`, EXP-014). A100 time used by this session:
5h41m09s across 22 jobs, plus 7m42s of 8-CPU time
([accounting through December 4, 01:53](evidence/part2-20261203/slurm-accounting.txt),
[rehearsal](evidence/part2-freeze-20261204/slurm-accounting.txt),
[release](evidence/part2-freeze-20261204/release-01/slurm-accounting.txt)).

**Final check.** V-070, December 5: in a fresh clone the 303 unit tests pass, every
result table with a documented offline command regenerates from the committed evidence,
and 113 claims in the slides, the report and the speaker script agree with the primary
evidence files. Scripts and outputs are in `docs/evidence/final-check-20261205/`.

**Deliverables.** The report (four pages on export) and the nine-slide deck are in
Yash's Claude account; REPORTING lists their sections, slides and sources. The checked
text of both is in `docs/evidence/final-check-20261205/deliverables/`. The repository
has the items the course sheet asks for: README.md, the package with its `__init__.py`,
modules and unit tests.

**Not reviewed by a teammate.** The Part 2 code, the freeze's release path and RES-021
have had automated review and recomputation only (V-069, V-070). Yash merged the branch
on December 5 (D-020). A teammate review is still open and is not implied by the merge.

| Order | Next bounded task | Recognizable completion condition |
|---|---|---|
| 1 | Submit by December 9: export the report as PDF and the deck as PowerPoint or PDF from Yash's Claude account, and submit them with the repository link. | The submitted files are the checked versions (REPORTING, V-070), and the report is at most four pages. |
| 2 | Each teammate confirms the sentence about their own contribution in the report. | Confirmed, or corrected in the report before submission. |
| 3 | A teammate reviews the Part 2 code and RES-021, with V-069, V-070 and the freeze (D-019). | A review recorded in CONTRIBUTIONS and VALIDATION_LOG with what was examined, or findings to fix. |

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
