# Correctness and validity evidence

### V-070 - Final check before the merge: regeneration, claims in the deliverables, repository

S-20261203-01, December 5. Branch `yash/part2-gate-study`, cloned fresh from GitHub at
commit `a521ad1` and then rerun on the working tree that was committed with this entry.
Python 3.11.9 with NumPy 2.4.6 on a Windows workstation; no GPU, model or dataset file
was used. Scripts, outputs and the checked text of the deliverables:
`docs/evidence/final-check-20261205/`.

- **Unit tests.** `python -m unittest discover -s tests` in the fresh clone: 303 tests,
  all pass, 1 skipped (the optional plotting test). Without NumPy 247 tests run and three
  Part 2 test modules fail to import; README and USAGE now say that NumPy is needed.
- **Test-B (RES-021).** The archive has the SHA-256 of the receipt and all 33 members
  match the checksum list. The frozen analysis and both cost summaries, regenerated with
  the receipt's commands, are identical to the committed files. The five recomputation
  scripts reproduce their committed outputs, the independent bootstrap of all 144
  interval numbers included. The frozen analysis verified the freeze, its pin and the
  frozen script hashes on this checkout, so no frozen file has changed.
- **Part 2 development (RES-010 to RES-020).** The commands of the evidence README were
  rerun. The latency summaries of both runs, the mechanism summary, the operating-point
  analysis, the CPU probe, the development headroom, the benefit signal, the batched
  scores and the gate study reproduce their committed files exactly, and the regenerated
  `gate.json` has the SHA-256 that the freeze names. The development cost summary
  differs in layout only: the script was extended before the freeze and now prints two
  more columns and own-process rows. All 160 cells of the committed table equal the
  regenerated ones. The evidence README now says so.
- **Part 1 (RES-007 to RES-009).** `stage_part1_evidence.py` restored the published
  archives. `part1_analysis_pack.py` reproduced the six committed tables (quality,
  paired counts, paired intervals, reliability bins, truncation groups, validation
  resources). `verify_part1_development.py` exited 0, and the resource receipt recheck
  passed its 81 checks.
- **Deliverables against the evidence.** `claims_check.py` recomputed 113 claims made in
  the nine slides, the report (text extracted from its exported PDF) and the speaker
  script. It reads the primary evidence files, not prose: the Part 1 tables, the latency
  grid, the 64-token detail, the outlier breakdown, the threshold sweep, the gate study
  table, the frozen analysis and the archived cost record. It also recomputes the
  geometry of every chart in the slides (bar widths, column heights, line points). All
  113 agree. Two numbers that no summary file stores were recomputed from raw records:
  the int8 multiply kernel time (8,224 microseconds over 5 profiled forwards, 1.6 ms
  each, from `latency/run-01/r1-int8.json`) and the INT8 decisions that change between
  two batch orders (111 with the outlier threshold at 6.0, 3 with the path off, from the
  batched score archive).
- **One correction.** On slide 7 the interval bar had been drawn from the rounded bounds
  of plus and minus 0.024 and sat about one pixel from the exact bounds (-0.0244,
  +0.0244). It was redrawn. No number on any slide or in the report changed.
- **README.** Rewritten to describe the completed study. Its two result tables were
  compared by script with the Part 1 CSV files and the report tables in REPORTING, and
  its quickstart commands were run as written in the fresh clone; the Test-B replay
  reproduces the committed analysis.
- **Links and course items.** All 413 relative links in the 61 markdown files resolve.
  The repository has what the course sheet lists: README.md with purpose, organization
  and usage examples, `precision_benchmark/__init__.py`, modules and unit tests.
- **Report and deck.** The report's PDF export has four pages. The deck has nine slides.
- **After the merge.** A fresh clone of the merged `main` (merge commit `7b26afd`)
  passed the unit tests again (303, 1 skipped), the regeneration check without the
  bootstrap (43 checks, none failed) and the claim check (110 claims, none failed; the
  three that read the speaker script are skipped because that file is not in the
  repository).

**Limits.** Automated, and run by the session that produced the deliverables; it is not
a human review. The checks rebuild tables from stored records. They do not run the
detector again, so no time or score was re-measured. The release directory on the
cluster was not inspected again.

### V-069 - The Test-B release: completeness, identity and recomputation

S-20261203-01, December 4. R-P2-E-20261204-04, job 12412893, node d3233, one NVIDIA A100
80GB PCIe (UUID `GPU-96058d34…`), code export of commit `5f29e52`, freeze record
`freeze-02.json`. Held-out data: Test-B, read under EXP-014. Result: RES-021. Evidence
for every point: `docs/evidence/part2-freeze-20261204/release-01/`.

- **One release, complete.** The launcher's `release` part was submitted once and
  never again; no recovery was needed. `sequence.txt` shows the six measurements in the
  frozen order, each with exit 0, in 49m07s of the 60-minute limit (V-068 projected
  48). `frozen-part.txt` reads "release all measurements". The marker file holds one
  line, naming this job and this output directory. Each `cost.json` has status
  complete, `held_out_release` true, no rehearsal role, the freeze hash
  `7e2d1ae3…63b5`, the launcher hash `5fec07d6…ed15` and the pin hash of the committed
  `scripts/release_pin.json`. Each measurement's log line reports no failed escalation
  check. The job recorded an empty `PYTHONPATH` and no other process on the card at
  start. The two Slurm log files are empty.
- **The rows scored are Test-B.** Every record's `input_evidence` carries the
  population, membership and ordered-identity hashes of the committed summary
  (`docs/evidence/p1a-partitions-20261117.json`), 11,758 validated rows, 8,515 benign
  and 3,243 injection, 11,702 exact-text groups, and "Test-A rows returned: 0" after
  checking 11,758 Test-A identities. Independently, the scored identities and text
  hashes were compared with those in the committed Part 1 Test-A packet and the Part 2
  development archive: no example identity and no exact text is shared with Test-A,
  training or validation (`recomputation/membership-output.txt`). The six examples
  files are byte-identical, and all six records carry one batch-plan hash.
- **Transfer.** The archive made on the cluster (SHA-256 `252a24be…2537`, 33 files) is
  the output directory as the job left it. Every file was checked after download
  against the checksum list made before it. All files are text-free: identities,
  labels, token counts, text hashes, scores and timings.
- **Frozen analysis.** `scripts/analyze_test_b.py --role test_b` accepted all six
  records (freeze, launcher and pin identity, file hashes, settings, software versions,
  cuBLAS setting, position ids) and printed no warning. Its own recomputation of the
  gate's and the band's selections equals the rows the cluster escalated (0 rows on a
  routing boundary). `zero_difference_supplement` is null because two decisions
  differ, so item 9's supplement wording does not apply.
- **Recomputation with separately written code.** The rehearsal reviewer's scripts
  (V-068), which import neither the analysis nor the summary code, were run on the
  Test-B records with only the role name changed
  (`recomputation/recompute_testb.py`, `boot_all_testb.py`, `md_check_testb.py`).
  They reproduce, with a largest difference of 0: all 16 quality numbers of the four
  executed cascade policies and their counts; the rebuilt baselines (confidence
  routing at the gate's coverage, the oracle, 100 seeds of random routing); ROC-AUC;
  the single-model metrics and confusion counts stored by the cluster; all 144
  bootstrap numbers of the 12 reported comparisons; every time, ratio and range of the
  cost summary; and every printed cell of the two Markdown tables that the check
  covers. The gate score recomputed from the gate file, the INT8 margin, the token
  count and the truncation flag selects exactly the 2,839 escalated rows; the nearest
  row is 0.00056 from the gate threshold. The batch plan rebuilt from lengths and
  identities has the recorded hash, and the rebuilt escalation plans have the recorded
  39 and 42 batches.
- **Scores agree across the six processes.** FP32 alone equals the strict cascade's
  full FP32 pass on every row, bit for bit. INT8 alone equals both cascades' INT8
  pass. FP32 with TF32 alone equals the TF32 cascade's full pass. In the strict
  cascade an escalated row's score differs from its full-pass score by at most
  2.6e-06 (130 of 2,839 rows are not bit-identical, because they sit in different
  batches), and no decision changes.
- **Regeneration.** The analysis and both cost summaries were regenerated from the
  committed archive in a new directory and are byte-identical to the stored outputs.
- **Written tables.** Every cell of RES-021's quality and cost tables was compared by
  script with the stored analysis and cost outputs: no difference. The confusion
  counts and precision added later the same evening come from
  `recomputation/extra_metrics.py`, which imports no project code and reproduces the
  stored accuracy, macro-F1, recall, FPR and predicted-positive counts of all seven
  policies exactly.
- **Timing conditions.** All six processes ran on one card in one job. Per-trial
  ratios of the gated policy range from 0.613 to 0.618. Other users' jobs ran on the
  node's other two cards throughout (`node-jobs-during-release.txt`).

Limits of these checks. The recomputation scripts were written by an automated
reviewer during the rehearsal and run here by the session that ran the release; no
second person or fresh reviewer has examined the Test-B result. They share the input
files with the analysis, so they cannot detect an error made on the cluster before the
scores were written; the cross-process score agreement and the rehearsal's agreement
with five earlier jobs (V-068) are the evidence for that part. The Markdown check
covers the quality and cost tables, not the paired-difference table, whose numbers
were compared in JSON form.

### V-068 - Rehearsal of the frozen path on validation rows

S-20261203-01, December 4. R-P2-D-20261204-03, job 12403866, node d3233, one NVIDIA A100
80GB PCIe, code export of commit `5f29e52`, freeze record `freeze-02.json`. Development
data only: 1,000 validation rows. No held-out file was in any directory given to the
job, and no release marker exists on the cluster.

- **The run.** `sequence.txt` shows the six measurements in the frozen order, each with
  exit 0, in 12m09s. Each `cost.json` has status complete and carries the freeze hash
  `7e2d1ae3…63b5`, the launcher hash `5fec07d6…ed15` (the launcher the freeze names),
  the pin hash of the committed `scripts/release_pin.json`, `held_out_release` false
  and the rehearsal role. The job recorded an empty `PYTHONPATH` and no other process
  on the GPU at start.
- **Transfer.** The archive made on the cluster (SHA-256 `480585f2…5c7f`, 35 files) was
  downloaded and every file checked against the checksum list made before download.
- **Frozen analysis.** `scripts/analyze_test_b.py --role eligible_validation` accepted
  all six records: freeze, launcher and pin identity, file hashes, settings, software
  versions, cuBLAS setting and position ids. It reports 127 rows escalated by the
  learned gate and 132 by the confidence band, and 0 executed decisions differing from
  always-FP32 for both, as in RES-020. Always-INT8 differs on 12 rows (FP32 right on
  10, INT8 right on 2). Its local recomputation of both selections equals the rows the
  cluster escalated. No escalated row decides differently from the same trial's full
  high pass, in either cascade record, in any trial.
- **Cost summary.** `scripts/summarize_cascade_cost.py` on the same records, beside the
  development measurement of the same rows (RES-020, validation table):

  | Policy | Forward time, rehearsal (s) | Development (s) | Relative to always-strict FP32, rehearsal | Development |
  |---|---:|---:|---:|---:|
  | Always-strict FP32 (in the cascade process) | 10.14 | 10.30 | 1.00 | 1.00 |
  | Always-INT8, outlier path off (in the cascade process) | 2.96 | 3.01 | 0.29 | 0.29 |
  | Gated, learned gate | 5.35 | 5.40 | 0.53 | 0.52 |
  | Gated, confidence band | 5.24 | 5.32 | 0.52 | 0.52 |
  | Always-FP16 (own process) | 2.52 | 2.53 | 0.25 | 0.25 |
  | Always-FP32 with TF32 (own process) | 3.40 | 3.41 | 0.33 | 0.33 |

  Peak allocated memory is identical to development for every policy. On 1,000 rows
  the gated policy takes about half of strict FP32's time, against 0.39 on the 18,909
  training rows: the few escalated rows of a small set fill their batches poorly
  (33,801 padded tokens for 13,016 real ones in the gate's escalation pass).

  Two cautions on this table. The committed development table predates the frozen
  summary and prints the median of per-trial ratios; the rehearsal prints the frozen
  statistic, the ratio of medians. Like for like (ratio of medians on both sides) the
  gated policy is 0.527 in the rehearsal and 0.524 in development, the band 0.516 and
  0.517, INT8 0.292 and 0.292. And the 0.527 holds a one-off: in trial 0 the gate's
  selection took 0.278 s against about 0.0005 s in the other trials, because the gate
  code is first imported inside the timed region. Without it the rehearsal gives
  0.524, as development does. The frozen code is left as it is. On Test-B the same
  one-off will sit in trial 0 of a gated time of tens of seconds; the selection time
  by trial will be shown beside the cost table.
- **Zero-difference supplement on a small set.** With 1,000 groups and none differing,
  the supplement reports that up to 4 decisions could differ at one-sided 97.5%
  confidence, worth 0.41 macro-F1 points in the worst case, outside the 0.10-point
  margin. This is the intended reading for a set of this size. It says nothing about
  Test-B, which has 11,702 groups. The supplement multiplies a share of groups by the
  number of rows, which is exact here (every group is one row). Test-B has 36 groups
  of more than one row, the largest of 8, so there the count of decisions is an
  approximation and will be stated as one.
- **Independent recomputation** (one automated reviewer, a Claude Code subagent, not
  human review; told to try to show the results wrong, with its own code and without
  the frozen analysis). It met every part of the completion condition from the raw
  files. Its own gate implementation selects exactly the 127 escalated rows (closest
  row 0.0021 from the threshold) and the band's 132. Every metric, count, cost ratio
  and all 144 bootstrap numbers of the frozen analysis reproduce. Running the frozen
  scripts itself gave byte-identical outputs. The per-row INT8 and strict FP32 scores
  are bit-identical to five earlier jobs, from four source commits and two physical
  A100 cards. It found the two cautions above and these limits:
  - Of the 32 escalation checks in the two cascade records, 16 are the two
    validation-only check policies, which pass trivially. The 16 that count are the
    gate and the band, in four trials of two records. All pass.
  - The rehearsal ran four policies per trial; the release runs two, without the
    validation-only checks. That branch and the Test-B loader ran only with synthetic
    fixtures and fake models (`tests/test_frozen_release.py`, `tests/test_heldout.py`,
    51 tests pass), not on a GPU with the frozen code.
  - The count of 0 differing decisions on validation rests on one row that sits
    9.5e-08 above the FP32 threshold (already in V-066). It is bit-reproducible, and it
    is specific to validation, where the threshold was chosen.
  - The development cascade reference ran on another card of the same node while a
    second job ran there; the rehearsal's absolute times are about 1.5% lower.
- **Release readiness.** A second automated reviewer, asked for what the rehearsal
  could not show, was cut off by a usage limit and returned nothing. The session did
  that review itself, so it is not independent:
  - Run time. A per-batch cost model (constant, rows × length, rows × length squared)
    fitted on the 149 development training batches of each precision reproduces the
    validation passes within 4%. Applied to a stand-in for Test-B built from the
    committed aggregate length histogram of the whole official test split (every
    second row in length order: 11,758 rows, 161.7 tokens on average, 120 batches),
    with the rehearsal's untimed overhead per process (289 s for the first, cold
    process, 31 to 53 s for the others) and a 30 s allowance per process for the
    larger input: about 48 minutes. With every row 10% longer and escalation passes
    twice as costly: about 54 minutes. The limit is 60, the partition's maximum. This
    replaces the 43 minutes of V-067. The strict cascade, which carries the
    confirmatory result, finishes after about 19 to 22 minutes. A job that reaches
    the limit leaves the later measurements for the launcher's recovery list.
  - Memory. Batches are capped at 16,384 padded tokens and 1,024 rows, so the peak
    does not grow with the number of rows: 5.9 GiB allocated on 18,909 training rows.
  - Loader. `heldout.load_test_b` verifies each file against the hash in the
    partition summary, whose own hash is pinned in the package. The committed copy
    `docs/evidence/p1a-partitions-20261117.json` has that hash, so the staged files
    can be checked against it before submission. Its row checks mirror the Part 1
    loader, which read the Test-A identities and the same official source file.

Evidence: `docs/evidence/part2-freeze-20261204/rehearsal-01/` (archive, receipt,
`analysis/`, `cost/`, `cost-tf32/`) and `runtime-projection/` (script and output,
regenerated from the committed archives). The reviewer's own scripts were scratch files
and are not kept; the numbers they produced are above.

### V-067 - Automated reviews of the Test-B release path and the frozen analysis

S-20261203-01, December 4. No GPU and no held-out file: the reviewers were told not to
open any official test file, and worked from the code, synthetic fixtures and text-free
development records. Reviewed commits `2a05dbe`, `f681075` and `9e4c4d8`; fixes in
`f681075`, `9e4c4d8` and `57c3c47`. All of this happened before the freeze record was
written (D-019, Amendment A1).

- **First review, release path.** One blocking defect: an empty `--rehearsal-role`
  value would have run the real Test-B release. Fixed with an explicit
  `--release-test-b` flag that excludes the rehearsal flag. Other findings, all fixed:
  the freeze attested itself, the benchmark package and the launcher were not frozen,
  the TF32 cascade was not a frozen choice, the analysis was not bound to the freeze
  and replayed decisions instead of using the executed ones.
- **Second review, analysis and record format.** No blocking or major finding. The
  reviewer drove the real `run()` with fake models for all six measurements and
  compared every key the analysis reads with what the run writes. It reproduced the
  Part 1 bootstrap exactly (largest absolute difference 0 on 3,000 rows in 1,669
  groups). On real development records its local recomputation selects exactly the
  rows the cluster escalated: 127 and 2,338 for the gate, 132 and 2,449 for the band.
  Four minor findings, fixed: escalation-pass disagreements are now recounted and
  shown; a zero-difference result is reported with what the sample size supports; the
  cost table says which ratios compare two processes; a secondary record that cannot
  be produced no longer blocks the confirmatory result.
- **Third review, access, freeze integrity and operation.** Four major findings, all
  fixed before the freeze. (1) The escalation check would have stopped a Test-B run
  after scoring and before the per-row scores were saved, and an unchanged rerun would
  have stopped the same way. Scores are now saved before any check, and a frozen run
  records a failed check and continues. (2) An empty recovery list would have run the
  whole release again. A malformed list is refused, and a full release leaves a marker
  that refuses a second one. (3) The time limit left two to three minutes of slack,
  because official-test rows average 161.7 tokens against about 125 in development. It
  is now the partition's maximum of 60 minutes against about 43 expected. (4) The
  tests of the release flag passed with the guard deleted, because another check
  refused first. Eight minor findings, fixed: TF32 environment overrides, software
  versions and launcher identity are checked before data is opened; bytecode is read
  only from a new directory; the pin is data, not an importable module; the launcher
  checks that it runs under Slurm.
- **Tests after the fixes.** Every refusal is tested with all other checks passing and
  its message asserted. A whole frozen run is driven with fake models, as a release
  and as a rehearsal. The launcher runs under a stub interpreter. A mutation check
  deleted 37 guards one at a time from the release script and the loader; the tests
  fail for every one. 303 unit tests pass.
- **Own checks.** The frozen analysis run on real validation records from RES-020
  reproduces the recorded counts (127 rows escalated, 0 decisions differing from FP32,
  no boundary difference between cluster and local arithmetic). The rewritten cost
  summary reproduces the committed development table.

- **Fourth review, of those fixes** (commits `9e4c4d8` to `5f29e52`, after the freeze
  record was written). All twelve fixes confirmed, with its own mutation run of 27
  deleted guards. Seven minor findings, none unsafe for Test-B and none fixed in code,
  because each fix would change a frozen file: the marker is written before steps that
  can still fail harmlessly; the launcher identity is an environment variable; three
  deterministic refusals come after tokenization; a foreign package named `scripts` on
  `PYTHONPATH` would replace the frozen modules; a failed marker write reads as "already
  started"; the cost table does not show a recorded failed check; two sentences of
  Amendment A1 were inexact (corrected). Each is handled by the submission checklist in
  the release's register entry.

Limits: automated reviewers, not human review; each round found defects the previous
one missed, so absence of findings is not proof. The Test-B loader can be exercised only
on synthetic fixtures before the release. Real GPU execution of the new code is first
tested by the rehearsal (R-P2-D-20261204-03).

### V-066 - Integrated cost measurement: replay, row-level checks and stability

S-20261203-01, December 4. R-P2-A-20261204-02, node d3233, one A100.

- **First measurement checked by replay.** Parts a and b (jobs 12389919 and 12389920)
  ran before the row-level check existed. Every recorded count of trial 0 was recomputed
  from the saved scores (routed rows, decisions differing from FP32, for each band and
  role). All match, except one decision on the validation rows of the 4,096-token run.
- **That exception is a row on the threshold, not a mapping error.** The frozen Part 1
  threshold (0.011848179623484612) is exactly the batch-one FP32 score of one validation
  row. In batches its margin is 0.000008 or 0.0000009 logits above the threshold,
  depending on the batch plan, so an escalation batch can put it on the other side. No
  training row changes its FP32 decision between batch plans.
- **Second measurement checked row by row.** Parts c and d (jobs 12390782 and 12391013,
  source commit `85bee75`) compare every escalated row with the same trial's full FP32
  pass. With strict FP32: no decision differs and the largest margin difference is
  0.000045 logits, in all four trials, both roles and all four routing rules. With TF32
  enabled, margins differ by up to 0.021 logits and 0 to 2 escalated decisions differ,
  which is TF32's own batch dependence.
- **Zero and full escalation.** On the validation rows, escalating nothing reproduces
  always-INT8 and escalating everything reproduces always-FP32, in every trial.
- **The low model is what the record says.** The outlier threshold was set on 196
  quantized layers, and always-INT8 reproduces the archived pass: 232 training and 12
  validation decisions differing from FP32 (RES-018).
- **The cost script scores rows exactly as the gate study does.** A unit test compares
  the two implementations of the gate score, with and without representation features.
- **Stable and consistent across jobs.** FP32 alone took 161.0 and 161.5 s in its own
  process, 161.5 to 161.6 s in part a and 163.2 to 163.3 s in part c; outlier-off INT8
  47.0 to 47.7 s in every setting. Each ratio varies by under 0.5% across trials.
- **Unpadded reference for the low model.** An exact-length pass of outlier-off INT8 was
  compared with the padded pass (RES-020).
- **Software.** 252 unit tests pass.

Limits: development data; forward time only; one node and GPU; FP16 and TF32-enabled
FP32 alone come from a different job of the same night than the learned-gate cascade;
automated review only.

### V-065 - Independent recomputation and audit of the batched pipeline (RES-015 to RES-019)

S-20261203-01, December 4. Two independent automated reviewers (Claude Code subagents,
not human review).

- **Recomputation.** One reviewer rebuilt RES-018 and RES-019 from the raw batched and
  batch-one score files with its own NumPy code, without reading the analysis scripts.
  Every table cell reproduced: the padding gate, the single-policy table, the paired
  counts and p-values, the band-cascade table with its across-composition ranges, the
  outlier-threshold table, and the confidence-band column and route rates of the gate
  study. Its own logistic gates were also no better than the band. One figure depended
  on an unstated convention: 208 rows change their INT8 decision across five
  compositions under one operating threshold, 217 under per-composition thresholds.
- **Audit.** A second reviewer read the scoring, gating, analysis and cost code and the
  records. It found no bug that changes a reported number. It did find that the cost
  script's two consistency checks could pass even if escalated results were attached to
  the wrong rows, which it demonstrated by mutation on archived scores.

**What changed as a result.**

- `scripts/measure_cascade_cost.py` now checks every routed row of every policy against
  the same trial's full FP32 pass (decision and margin) and stops on a disagreement;
  requires the outlier threshold to be set on exactly 196 layers and the GPU to be an
  A100; reports a cascade's peak memory over both of its stages; warms up on the shapes
  of the real batch plan; and runs an even number of trials in balanced order. The
  assembly step is a pure function with unit tests for empty, partial, full and
  wrongly mapped routing.
- RES-015 no longer says the cuBLAS setting costs every request 11 ms: FP32 from 256
  tokens is unaffected, so the setting is not neutral between treatments.
- RES-016 and RES-017 have corrected ranges and scoped statements.
- RES-018 states both conventions for the composition count, compares like with like
  (3 against 111 changed decisions over the same two compositions), says that outlier-off
  INT8 scores depend on the padded length, gives the cross-fitted leftover for the band,
  and notes that batched INT8 is not the Part 1 batch-one scorer (111 of 18,909 decisions
  differ).
- RES-019 is retitled as iteration 1 with a bootstrap interval, and no longer says the
  learned-gate question is closed.
- D-017's first qualification now reflects that the outlier-off model is lower than the
  threshold-6.0 model at the matched point in all five comparisons.

The additional figures were recomputed by the session before being recorded. The first
cost measurement (parts a and b) ran before these fixes and is checked by replay from
its saved scores before any of it is used.

### V-064 - Gate study: evaluation logic and consistency with the band cascade

S-20261203-01, December 4. `scripts/study_gate.py` on the batched scores of
R-P2-A-20261203-05. The evaluation function has a known-answer unit test (residual
differences, helpful and harmful counts, accuracy, and the route rate needed for a given
residual). The study loads passes through the same guarded loader as the batched
analysis. Its starting counts equal RES-018's for the same pass (232 differing decisions,
152 against 80, matched threshold 0.021348), and its confidence-band column agrees with
RES-018's band table at matching route rates (14 differing decisions at 6%, 1 at 13%).
Folds are assigned by a hash of the example id, scaling is fitted inside each fold, and
no setting was tuned. 248 unit tests pass. Limits: one feature set and model family;
development data only.

### V-063 - Batched scoring: padding gate, completeness and consistency with batch one

S-20261203-01, continued on December 4. R-P2-A-20261203-05, jobs 12388061 (smoke) and
12388267 (full), node d3233, source commit `5d33f0e`.

- **Padding gate passed.** FP32 scored in length-sorted, left-padded batches reproduces
  its archived batch-one scores on every development row: largest margin difference
  0.000084 logits, no decision change among 18,909 training and 1,000 validation rows.
  Exact-length batching gives the same result, and a second batch composition changes no
  FP32 decision. FP16 moves by at most 0.055 logits, with 3 and 2 decisions changed,
  which is its known batch-size rounding effect near the threshold (RES-011).
- **Position handling.** The model's forward accepts explicit position ids, so padded
  rows keep the positions they have unpadded. No pass produced a non-finite logit.
- **Complete.** All 40 passes ended complete: 6 for FP32, 6 for FP16 and 28 for INT8.
  The analysis refuses a pass whose manifest, role, precision, hashes, row order or run
  id do not match its folder.
- **Consistent with the batch-one study.** Batched FP32 accuracy, macro-F1 and ROC-AUC
  equal the batch-one values of RES-013, and the INT8 gap to FP32 is the same size
  (0.19 to 0.26 points in batches, 0.21 to 0.26 at batch one).
- **Consistent with the synthetic grid.** INT8 with the Part 1 setting takes 0.44 of
  FP32's time on real padded batches, against 0.41 to 0.54 in the equal-length grid from
  4,096 tokens per batch (RES-011). FP16 takes 0.25 in both.
- **Archive.** `batched-scores-full-01.tgz`, 15,100,613 bytes, SHA-256
  `7735d73addd9edf8eb6885c693cc3cf3231b202230124d375797b988347dafed`, identical on the
  cluster and locally; text-free.
- **Software.** 244 unit tests pass, including 8 for batch planning and padding and 5
  for the batched analysis helpers.

Limits: development data only; single-pass timings; the cascade's escalation time is an
estimate; the band cascade's figures are in-sample for the band on the training rows;
automated review only.

### V-062 - Layer scaling sweep: completeness and agreement with the model-level measurement

S-20261203-01. R-P2-A-20261203-07, jobs 12387477 (smoke) and 12387478 (full), node d3233,
source commit `04a186a`. Both full processes ended complete with all 20 cells measured and
no out-of-memory cell. The synthetic inputs produced exactly 1% outlier columns at every
dimension (10, 20, 41, 82, 123). The summary function has four known-answer unit tests.
Consistency check against the real model: at dimension 1,024 and 64 tokens the sweep
gives 394 µs for the INT8 layer and 65 µs for FP16, against 391 µs and 64 µs measured on
layer 13 `up_proj` of the checkpoint (RES-010). Limits: synthetic tensors; one process
per setting; one layer shape.

### V-061 - TF32 sensitivity run: same grid, same job, comparable device

S-20261203-01. R-P2-A-20261203-06, job 12387681, node d3233, source commit `04a186a`. Both
processes ended complete with no recorded error. The recorded flags show TF32 matrix
multiplication enabled in the sensitivity process and disabled in the strict FP32 process
of the same job. The job ran on a different physical A100 of the same node (UUID
`4ecb7684...`); its strict FP32 grid agrees with run 02 in all 39 cells (ratios 0.988 to
1.015), so the device change does not explain the TF32 effect. The INT8 and FP16 columns
of RES-016 come from run 02. Limits: one job; logit agreement checked on eight benign
windows only.

### V-060 - INT8 mechanism follow-up and clean rerun: completeness, stability and score invariance

S-20261203-01. R-P2-A-20261203-04: jobs 12376418 (smoke) and 12379531 (full), node d3233,
source commit `b9eabf9`. Clean rerun of R-P2-A-20261203-01: job 12374805, source commit
`8161dd7`.

- **Complete records.** All ten follow-up processes and all nine rerun processes ended
  with status complete and no recorded phase error. Every follow-up record carries the
  same script hashes, host and GPU (UUID `96058d34...`, the device of runs 01 and 02).
  No other process held the GPU at job start, and the node's load average was about 3 on
  96 logical CPUs.
- **Checked from the raw records, not only the summary.** The decomposition, the
  composition differences, the per-call costs and the outlier counts in RES-010, RES-011
  and RES-015 were read back from the per-process JSON files.
- **Stability.** Repeat processes at the end of the follow-up job gave 105.0 ms against
  104.5 ms (INT8) and 30.7 against 30.6 ms (FP16) at 64 tokens.
- **Rerun agrees with run 01.** With the profiler as the last phase, every one of the 39
  grid cells of each of the six variants is within 3% of run 01 (ratios 0.971 to 1.011).
  Validation replicates are now clean in both rounds: 28.6 and 28.8 ms (FP32), 30.2 and
  30.9 ms (FP16), 108.1 and 108.6 ms (INT8). The built-in before/after measurement again
  shows the slowdown that follows the profiler (INT8 104.6 to 121.7 ms), now after every
  timing phase.
- **The composition test is known-answer tested.** Four unit tests cover independence,
  dependence on the set of companions, dependence on order, and input guards.
- **The cuBLAS setting does not change scores.** For FP32, FP16 and INT8 the recorded
  margin ranges are identical with and without `CUBLAS_WORKSPACE_CONFIG`, on the passage
  and on the validation rows.
- **Control variants behave as designed.** With the outlier threshold at 0, or at a value
  no activation reaches, no layer reports an outlier column, the two variants return
  identical margins, and every composition difference is exactly 0.

Limits: one node and GPU; each configuration in one process apart from the two repeats;
the validation composition test uses rows cut to their last 64 tokens, none of them near
the threshold, so it measures score movement and not decision changes.

### V-059 - Independent recomputation and adversarial review of RES-010 to RES-014

S-20261203-01. Three independent automated reviewers (Claude Code subagents, not human
review) worked from the committed evidence without the summary scripts' output:

- **Recomputation.** One reviewer rebuilt every number in RES-010 and RES-011 with its
  own code from the nine raw records of run 01, the utilization samples and the Part 1
  profile. Thirty checks passed and no number disagreed after rounding. It confirmed that
  all nine records carry the script hash of commit `7b89092`, that every cell statistic
  recomputes from its samples, and that each 64-token figure precedes the profiler.
- **Attempt to refute the mechanism.** A second reviewer tried to break six claims
  (fixed per-layer overhead, outlier path as the main cost, not sample size or length or
  warm-up or order, batch one overhead-bound, INT8 never reaching FP16, batch dependence
  of INT8 scores). None was refuted; each held with a caveat.
- **Analysis audit.** A third reviewer re-derived RES-012 and RES-014 from the evidence
  with independent code, re-ran the committed functions (0 differing values), and looked
  for leakage paths. It found no held-out leakage and no number mismatch.

**What changed as a result.** No value was wrong. The corrections are wording and
robustness:

- RES-010 now states the hooked and unhooked gaps on separate bases, reports kernel
  launches, memory copies and synchronizations separately, says that readback waits are a
  small part of the cost, and gives the share of the gap that is GPU time.
- RES-011 no longer says every treatment is overhead-bound at batch one: FP32 is
  compute-bound above about 256 tokens (15 of the 128 profile requests). Ranges now
  include the transitional cells, and the batch-dependence note says that batch size and
  composition were confounded in the first test.
- RES-012 reports all 29 grid points (8 had been dropped silently because of INT8 score
  ties), adds FP16, and no longer stores Test-A label-optimal threshold values.
- RES-014 reports the ROC-AUC difference with an interval, and compares INT8 at its own
  threshold with FP32 at the frozen threshold (a tie) instead of with an FP32 threshold
  re-selected on 244 rows.
- `analyze_development_headroom.py` now refuses a run folder whose manifest or rows carry
  another role or precision, enforces pairing, labels validation figures as in-sample for
  the thresholds, and reports a measured cascade cost beside the uniform-cost bound.
- The orientation test is now asymmetric (it distinguishes missed injections from false
  alarms). 223 unit tests pass.

**Follow-up measurements registered** (`scripts/diagnose_int8_mechanism.py`): a
detection-only threshold variant to separate outlier detection from outlier handling, a
direct timing of the outlier multiply with an empty-step baseline, a fixed-batch-size
composition test on the passage and on validation requests, outlier counts on the
validation profile requests, load averages, and a run without the cuBLAS workspace
setting.

**Not verified by the review.** External-source statements (checked separately against
the sources, SOURCES December 3 entries), CPU-side contention on the shared node, and the
cause of the persistent slowdown after the profiler.

### V-058 - CPU INT8 probe: conversion and measurement checks

S-20261203-01. Exploratory probe R-P2-A-20261203-03 (jobs 12374052 smoke, 12374161 full,
node d3204, 8 CPUs, no GPU). The run record shows 196 projection modules converted to
`torch.ao.nn.quantized.dynamic.modules.linear.Linear` in both INT8 variants, the `score`
head left as `torch.nn.Linear`, the `x86` quantized engine, and a CPU with AVX512-VNNI.
The guarded loader supplied eligible training rows only; the 512 rows were chosen by a
fixed hash, not by any model output. Thresholds for the quality look were selected on
one hash half (244 rows) and applied to the other (268 rows). Limits: one node, one
thread count, single-pass per-row timings, small halves. This probe is not a treatment
validation.

Amended after V-059. The summary now reports FP32 at the frozen Part 1 threshold as the
comparison for INT8 at its own threshold, labels the tables that use an FP32 threshold
re-selected on 244 rows as threshold-noise limited, adds a class-stratified paired row
bootstrap (2,000 draws, seed 20261203) for the ROC-AUC difference, and names the
all-row statistics as such. All 256 values of the earlier summary are unchanged at their
new key paths, `probe.json` is byte-identical, and the reviewer's independent figures
agree (17 differing decisions, 9 recoverable, 8 harmful, accuracy 0.8806 against 0.8843).

### V-057 - Development score collection: validity, reproduction and recomputation

S-20261203-01. R-P2-A-20261203-02, jobs 12374405 (FP32, FP16) and 12374728 (INT8), node
d3233, source commit `9edc16e`.

- **Guarded input.** All rows came through the development loader: 1,000 eligible
  validation rows (497 benign, 503 injection) and 18,909 eligible training rows (9,457
  and 9,452). No held-out membership file was staged.
- **The pipeline reproduces Part 1 exactly.** The new FP32 validation scores equal the
  published Part 1 FP32 validation scores on 1,000 of 1,000 rows (largest difference 0),
  and the Part 1 selection rule applied to them returns the frozen threshold.
- **Pairing is enforced.** The analysis stops unless each run folder's manifest and rows
  carry the folder's role and precision, and unless the three treatments share examples,
  order, token schedule, package sources and execution characteristics. All held. The
  INT8 run came from a second job on the same node.
- **Accounting identities are enforced** in every pair analysis: the four correctness
  combinations cover every row, helpful minus harmful equals the net accuracy-count
  change, and oracle accuracy equals always-low plus recoverable errors.
- **Independent recomputation.** A separate NumPy script that uses no project code
  reproduced every RES-013 figure from the raw prediction files: treatment quality,
  changed decisions (183, 111, 72, 2,521), the matched threshold and its counts (152,
  101, 51), McNemar p-values, the distance bands, the routing counts and the cost ratios.
- **Archive.** `development-scores.tgz`, 5,922,796 bytes, SHA-256
  `9f87d10bf0e752c702d50c74320fca53475f9420fb5e70cbbcc979e37ca122c1`, identical on the
  cluster and locally; text-free.
- **Failure recorded.** A first download fired early after a dropped connection made the
  job-status query return nothing. It produced a partial archive without the INT8
  training scores. That archive was deleted on both sides before any analysis. The
  waiter now needs two successful scheduler queries and packages only when all six run
  manifests are complete.
- **Software.** 227 unit tests pass, including 20 for the analysis helpers.

Limits: development data only; automated review only; the signal check uses one simple
model family and is not the P2-C gate study.

### V-056 - Operating-point analysis reproduces the published Part 1 intervals

S-20261203-01. `scripts/analyze_operating_point.py` reads the published Test-A archive,
checks its length and SHA-256 against `test-a-receipt.json` and each prediction file
against the receipt, and reuses the Part 1 bootstrap design and random sequence. Its
frozen-threshold contrasts for INT8 minus FP32 equal the published
`paired_intervals.csv` values to within 1e-9 for all four metrics (macro-F1, accuracy,
injection recall, FPR). The confusion counts and ROC-AUC values equal RES-009.

A second, independent implementation (NumPy, different random generator, written before
the script) gave the same point estimates and intervals within 0.01 points: matched
operating-point macro-F1 difference -0.373 [-0.671, -0.099] against the script's
-0.373 [-0.662, -0.095]; ROC-AUC difference -0.411 [-0.472, -0.350] against
-0.411 [-0.470, -0.350].

Four known-answer unit tests cover this script's helper functions. Limits: descriptive
analysis of seen data; the matched threshold's own selection is not resampled.

Amended after V-059. The equal-count comparison now covers all 29 grid points: 21 at the
exact count and 8 at the nearest count both treatments can produce exactly, because INT8
has 7,324 distinct scores in 11,758 rows. INT8 is higher at none (FP32 at 28, equal at
one), which matches the reviewer's independent expected-value tie handling. Every
previously published value is unchanged except the grid size and the grid mean
(-0.29374 to -0.29441 points). The published-interval reproduction is still exact for all
four metrics. The matched FP32 threshold at 3,529 predicted positives remains in the
evidence as a description of seen data; no script reads it.

### V-055 - Latency diagnostic: comparability, replication and a measurement artifact

S-20261203-01. Diagnostic R-P2-A-20261203-01, job 12373822 (smoke 12368488), node d3233.

- **Same workload and environment as RES-008.** The timing-only validation replicate
  has token schedule SHA-256 `20b3f272e0c9cb51ea4a4f440bd252255eff2e478e41985a239e163e2fc4bdd9`,
  identical to the Part 1 profile. GPU name, GPU memory, CUDA and cuDNN versions and all
  package versions equal the Part 1 profile's environment record. The physical GPU differs
  (UUID `96058d34...`, the device used for Part 1 validation). No other process held the
  GPU at job start. All treatments are built by the unchanged Part 1 runner.
- **Replication.** Round-two fresh processes gave forward medians of 28.86 / 30.52 /
  110.23 ms (FP32 / FP16 / INT8) against RES-008's 29.21 / 31.10 / 107.75 ms: within 2.3%.
- **Stability.** Batch-one medians on the fixed passage changed by at most 2.2% between
  round one and round two.
- **Batched path.** For every variant the equal-length batched path used in the grid
  returns logits identical to the official batch-one call (maximum absolute difference 0).
- **Artifact found and handled.** Forward medians at 64 tokens were 15 to 17% higher
  after the operator profiler had run in the same process (FP16 30.7 to 35.3 ms, INT8
  104.3 to 122.3 ms). Reported timings use only phases before the profiler or processes
  that never started it. Round one's validation replicate and 512-token detail came
  after the profiler and are excluded. The script now profiles last. The clean rerun
  (job 12374805) confirmed every cell of run 01 within 3% (V-060).
- **Software.** 209 unit tests pass locally, including five for the development score
  collector and six for the analysis helpers.

Limits: hooks add synchronization overhead; profiler output is used for counts only;
one GPU model and node; automated review only.

### V-054 - Maintenance and portable evidence replay

S-20261201-03. The maintained V-053 verifier reproduced all 81 original checks and
compared the result with the retained receipt, excluding its generation timestamp.
Regression checks covered an explicit new receipt, refusal to overwrite an existing
file, and rejection of a changed scientific value. The published receipt retained
SHA-256 `18eabb8cbb807e3ecaea769472e037c6c63d939de77d69148cabfe38a32a68fe`.

Using the [staging and replay commands](USAGE.md), we restored the published pilot
and four Part 1 archives into separate fresh Windows workspaces. Reassembly reproduced
the pilot quality, paired, error and two resource tables. The full Test-A replay
reproduced the quality, paired, interval, reliability, truncation and validation
resource tables. All counts and text matched, numerical fields agreed within 1e-12,
and all four relative provenance references reopened with the recorded hashes. The
canonical benchmark package still matched the executed study snapshot.

The full local suite passed 198 tests. Cases include the Windows cross-volume preflight,
copying complete fixture inputs onto the test output volume, and failing closed on a
bad archive or an existing staging workspace. The real evidence replays ran on one
local NTFS volume after staging. All model predictions and timings were reused.

### V-053 - Hareeshwar's independent recheck of the A100 profiling archive

S-20261201-02, December 1, 2026. Hareeshwar's runtime/resource workstream, Claude Code-assisted.
[The stdlib script](evidence/part1-resource-recheck-20261201.py) reads
`part1-20261130/profiling-evidence.tgz` (SHA-256 `bcf59d4c...ece06af`, verified) in memory without
importing project code. It recomputes every resource statistic from the 18 raw `measurements.json`
files. [Output](evidence/part1-resource-recheck-20261201.json): 81/81 checks passed.

The checks confirm:
- every trial timed the same 128 inputs, lengths and order at batch size 1;
- every trial's recorded rate equals n / wall window;
- each trial ran two warm-up passes covering all 93 measured lengths;
- all 18 trials used one A100 and one allocation (12268119);
- start times show three distinct rotated orders, each used twice.

Forward and end-to-end median/p95, aggregate rates and peak allocated memory agree with
the corresponding columns of the archive's `resource.csv` within 1e-9. The observed
min/max trial rates were recomputed from the six raw windows per precision and agree
with the published handoff ranges to two decimals. In FP32, FP16 and INT8 order, the
six-trial rate coefficients of variation were 0.38%, 0.59% and 0.50%. The medians of the
per-request end-to-end minus forward times were 0.63, 0.65 and 0.73 ms. INT8 had
3.64 times FP32's median end-to-end latency and 0.294 times its aggregate rate.

Limits: arithmetic and consistency only. No new measurement, kernel profiling or check of the
native timer implementation beyond V-050.

On Hareeshwar's Windows checkout (repository on D:, system temp on C:), three tests
failed when constructing artifact references across drives. With TMP/TEMP on the
repository drive, the suite ran 193 tests with one optional skip and zero failures.
At that revision, real analysis and pilot-assembly commands also used the affected
relative-path writers. These failures occurred while assembling results offline.

### V-051 - Handoff tooling and synthetic rehearsal

On `yash/part1-handoff`, the development verifier rehashed the two published archives,
recomputed the 1,002 threshold candidates and the 18-trial resource summary, and compared
the scientific execution characteristics of validation and profiling. The selection and
resource results agreed with RES-007/008. The resource figure was regenerated from the
raw trials and visually inspected. Its image, vector graphic and numerical inputs
reproduced under the recorded Matplotlib version.

A separate temporary fixture used four invented validation rows, 18 simulated profile
trials and four invented Test-A rows per treatment. The rehearsal exercised the original
joint-review and freeze checks, all three workers, relocation, paired comparison and the
branch reporting tool. The synthetic approval fixtures were confined to the tests. An
additional render of the eight-row demonstration produced explicit synthetic labels,
ten calibration bins with support counts per treatment and readable PNG/SVG graphics.
No real Test-A result was generated in these checks. All 193 local tests passed, including
nine focused tests of the offline analysis supplement. The full-chain synthetic rehearsal
also exercised the supplement against the original validated fixture release on relocation.

### V-045 - November 18 report review and resource comparison regression

**Report revision.** At `46ee768`, Windows Python 3.11.9 ran 118 tests successfully with
the optional `requests` package available. Running the same suite with `python -B -S`
disabled site packages and yielded 117 passes and one skip. The skipped test exercises
real `requests` proxy/CA preparation. Both counts are reproducible for that revision.
V-044 gives the original team's Windows Python 3.13 result. The report author's exact
environment for the separate 117-plus-one run is unknown.

**Report artifacts.** The review used the v3 PDF identified in REPORTING, the original
training-only prediction bundle, EXP-009 and the native resource samples. The independent
V-043 verifier ran again and passed all 3,811 checks across 384 predictions. A separate
resource check reconstructed all 384 SVG points from the measured durations and effective
lengths. At the report revision, Matplotlib 3.11.2 on Python 3.11.9 regenerated the two
CSVs, JSON and Markdown byte for byte. The PNG had identical pixel values with different
compression, and SVG text matched after normalizing line endings. This result supports
the numerical and visible contents of the report.

**Validator defect and repair.** The previous summarizer accepted rehashed inputs with
incompatible token or timing contracts, missing allocation/device identities, or an
unsupported data role. It also inferred treatment order from a list of runs. Four tests
first reproduced these failures. The corrected loader now checks the D-012 comparison
role, the approved examples digest and expected run coverage before reading predictions.
It validates the linked population and predictions, token-schedule and environment digests,
precision/storage evidence, matching GPU and allocation, and consistent per-example timing,
warm-up and memory records. The figure uses validated hardware and sample metadata.

**Post-fix checks.** All 23 resource tests and all 134 repository tests passed. An independent
automated review checked rejection of a fully rehashed reference-label change before reading
predictions, normal sibling-relative paths from `pilot_compare`, and numerical equivalence.
Both the portable comparison and a freshly assembled comparison regenerated the resource
statistics. Against V-044, the CSV bytes, numerical JSON, decoded RGBA pixels and SVG text
(apart from line endings) match. The derived JSON and Markdown now refer readers to native
execution records for treatment order. Git revision `46ee768` retains the report-era wording.
The archived pilot evidence remains intact. No new GPU measurements were required.

## PR-1 preparation source-inventory regression - November 18, 2026

Codex reproduced the missing `precision_benchmark/preprocessing.py` hash in the
preparation manifest using the existing synthetic manifest test: expected the actual
SHA-256, observed `None`. Added that module to `pilot_data.build`'s source inventory.
The same assertion now passes. `python3 -m unittest discover -s tests -q` ran 111
tests: 110 passed, one optional `requests` test skipped. `git diff --check` passed.
No source selection, tokenization policy, saved prediction or native execution changed.
The check establishes complete inventory coverage for this newly imported module;
no new GPU run or human scientific review is claimed.

This log records the evidence supporting implementation correctness and research validity.
Development evaluator checks are recorded below. Planned checks and their expected outputs
do not count as performed validation.

Required properties come from the [research protocol](RESEARCH_PROTOCOL.md), the
[learned-gate checks](EXTENSION.md), the [artifact contracts](ARCHITECTURE.md), and each
[roadmap phase](ROADMAP.md). This log stores what was actually checked and what the evidence
establishes; it does not maintain a second copy of those requirements.

## Validation index

| Validation ID | Phase / target version | Property checked | Method / conditions | Outcome | Evidence / affected records | Reviewer |
|---|---|---|---|---|---|---|
| V-003 | Incoming `1d9f9ca` | Windows reproduction and calibration edges | Synthetic checks | Failed; preserved | outputs/review-20261117/; record below | Automated independent review; human signoff pending |
| V-004 | Local repaired incoming candidate | Portability and calibration repair | Fresh Git fixture checkout; independent arithmetic | Passed within scope | outputs/review-20261117/; record below | Automated independent review |
| V-005 | Main workspace at `1d9f9ca` plus local changes | Integration and combined suite | Python 3.11.9 / Windows | Passed: 26 tests | outputs/integration-20261117/ | Coordinating automated review |
| V-006 | Dataset audit-v2 | Counts, identities, groups and exclusion arithmetic | Direct-string independent recomputation | Passed within scope | dataset/independent-review-results.json under asset-audit output | Independent automated reviewer |
| V-007 | Initial dataset acquisition code | Reject altered unverified cache | Synthetic reproduction | Failed; preserved | dataset/independent-review-cache-probe.json | Independent automated reviewer |
| V-008 | Dataset audit-v3 and corrected acquisition | Administrative audit and cache integrity | Full identity/hash checks; 4,096 precedence cases; nine cache/parser checks | Passed within scope | docs/evidence/p1a-data-*.json; record below | Independent automated reviewer plus coordinating review |
| V-009 | Public pinned Sentinel metadata audit | Source identity/access and label-evidence sufficiency | HTTP outcomes, retained bytes/hashes, conservative parser tests | Inconclusive for full asset/label validity; access blocker verified | docs/evidence/p1a-model-metadata-20261117.json | Coordinating automated review |
| V-010 | Access recheck after user-reported acceptance | Availability to local Python process | Credential-presence check and pinned config HTTP request | Inconclusive for account access; local unauthenticated request returned 401 | docs/evidence/p1a-access-recheck-20261117.json | Local handoff verification |
| V-011 | Preserved handoff artifacts | 77 local integrity checks and unselected allocation support | No model execution | Passed within scope | p1a-retained-verification / partition-candidates evidence | Independent automated reviewer |
| V-012 | Pinned model config via browser | Granted access, retained bytes and configured label orientation | Authenticated Chrome; local hashing | Partial contract verified; tokenizer incomplete | p1a-browser-config evidence | Coordinating plus independent artifact review |
| V-013 | Initial auth implementation | Mock security/compatibility checks | 34 tests | Tests passed; later redirect-parser defect found | Initial manifest and V-014 failure | Independent automated review |
| V-014 | Corrected auth implementation | Redirect exception redaction and integration | Failing regression then 35 passing tests | Passed within exercised scope | p1a-auth-revalidation evidence | Focused independent recheck passed |
| V-015 | Browser tokenizer configs | File hashes and JSON mapping consistency | Passed for retained files | Tokenizer runtime unverified | p1a-tokenizer-configs/consistency evidence | Coordinating review |
| V-016 | Pinned Transformers source | Head/pooling/default semantics | Static review + seven integer cases | Passed within source scope | p1a-library-contract/sources/pooling-cases | Independent automated reviewer |
| V-017 | Audit environment | Installation/import readiness | pip check; actual import | Native runtime blocked by Application Control | p1a-runtime-blockers/environment | Coordinating observation |
| V-018 | Initial D-008 builder | Actual construction and synthetic cases | 41 tests; administrative outputs | Actual memberships complete; later reuse flaw | p1a-partitions-v1 | Automated implementation |
| V-019 | Initial actual memberships | Full IDs, method, isolation, hashes | Independent checker | Passed for approved source | p1a-partition-review-v1 | Independent automated reviewer |
| V-020 | Original builder reuse | D-008 revision authority | Synthetic alternate revision | Failed; preserved | p1a-partition-guard-failure | Independent reproduction |
| V-021 | Corrected builder | Revision rejection and membership compatibility | Failing regression repaired; 42 tests | Passed; population bytes unchanged | p1a-partition-guard-review/revalidation | Independent automated recheck |
| V-022 | Authenticated selected assets | Seven files and actual header | Bounded retrieval + independent parsing/hashes | Complete source/header audit; no model execution | p1a-authenticated-contract/asset-contract-review | Independent automated reviewer |
| V-023 | Integrated commands | Synthetic/mock suite and source identity | 56 tests + focused independent review | Passed within exercised scope | p1a-integrated-software | Independent automated code review |
| V-024 | NFC/delimiter probe | Administrative normalization collision support | Python UCD14 on pinned sources | No new collisions; not tokenization | p1a-normalization-probe | Coordinating automated probe |
| V-025 | Windows runtime block | Project Code Integrity/signature evidence | Read-only logs/files | Enforced block confirmed; no policy change | p1a-runtime-diagnosis | Coordinating diagnostic |
| V-026 | Development input loader | Hash/lineage/text alignment and protected-role denial | 10 new tests; 66 combined; two actual preflights | Complete for 19,909 development rows | p1a-input-preflight-execution | Automated implementation |
| V-027 | Input contract/preflight | Independent boundaries, identities and source hashes | 14 independent synthetic probes; actual export comparison | Passed within scope | p1a-input-independent/boundary-review | Independent automated reviewer |
| V-028 | Native tokenizer audit preparation | Mock/software/source checks and read-only runtime inventory | 76 tests; independent arithmetic/guards | Passed for preparation, not execution | p1a-tokenizer-software/code-review | Independent automated review |
| V-029 | Initial stage verifier | Integrity checks under optimization | Synthetic wrong-hash probe | Failed; preserved | p1a-stage-verifier-failure | Independent automated reviewer |
| V-030 | Corrected stage/job package | Explicit checks and exact payload | Normal/-O regression, archive inspection | Passed before transfer | p1a-tokenizer-stage-review | Independent automated review |
| V-031 | First two Slurm attempts | Cluster profile and working directory | Actual startup logs | Failed before setup; repaired without scientific change | execution-01/02 and retry reviews | Coordinating/independent review |
| V-032 | First installed cluster environment | Mock proxy isolation | Remote suite gate | 1/76 failed; native audit did not run | attempt-03 private logs | Actual failure preserved |
| V-033 | Proxy fixture and environment reuse | Hermetic mock/CA/proxy checks; no reinstall | Local and remote 76 tests | Passed; successful retry | p1a-proxy-fixture-revalidation | Independent review |
| V-034 | Actual development tokenizer/config | Full IDs, token controls and cap prefixes | Native Explorer CPU run | Complete for 19,909 rows | p1a-native-tokenizer-summary/checks | Automated execution |
| V-035 | Native development artifacts | Independent identity/aggregate/runtime checks | Retained outputs, no native rerun | Passed within scope | p1a-native-tokenizer-review/provenance | Independent automated review |
| V-036 | Aggregate test-length preparation | Fixed role/source and aggregate schema | 85 mock/software tests + package review | Passed for preparation | p1a-holdout-length-software/code-review | Independent automated review |
| V-037 | Actual official-test administration | Source/support and complete original lengths | Approved CPU job, 85 tests | Complete, no model/per-row output | p1a-official-test-token-lengths/execution | Automated execution |
| V-038 | Aggregate result and phase evidence | Independent histogram/identity/runtime/criteria | Retained aggregate review | Passed; P1-A closeout supported | p1a-official-test-length-review; PHASE_RECORDS | Independent + coordinating assessment |
| V-001 | P1-B/P1-C component preparation; source hashes in generated results.json | Metrics, pairing, artifact integrity and report generation | Python 3.13.3; synthetic fixtures; standard-library unittest | Passed: 18 tests | tests/; outputs/synthetic-demo/ (regenerable, ignored); S-20261111-01 | Second-contributor review pending |

### V-003 — Independent incoming-commit review, failures preserved

- **Performed by/date/phase:** Local automated metric and protocol reviewers at Yash's request; 2026-11-17, America/New_York. Independent software preparation/review; P1-A remains incomplete.
- **Target:** `df61690bbe90519599353add417ba746182fe5e3` and documentation follow-up `1d9f9ca4ef3752d56b04c662f4cac6b042feca4a`, compared with `ebc1f3f`. No production or held-out data.
- **Expected:** Existing 18 tests and documented demo succeed from a supported Windows checkout; calibration bins follow D-007 exactly.
- **Observed portability failure:** Python 3.11.9, Git 2.53.0.windows.2, existing system `core.autocrlf=true`. Fifteen tests passed; two errored and one failed on fixture SHA-256 mismatch. CLI returned 2. All eight committed JSON/JSONL fixtures had LF in Git and CRLF in the checkout; no attributes pinned bytes. The committed examples hash is `20e7be5333e2618c819a61fb6593cebbc55cb73d641cad837793196184a2e2aa`; checkout hash was `1022a165fb2cdb63a9904958f387bac84849bc35684e9886d8944c93ad320873`. Exact Git-blob LF snapshot passed all original tests and the demo on the same Python, isolating newline conversion as the cause.
- **Observed metric failure:** `int(score * 10)` placed `0.8999999999999999` in the bin starting at 0.9. With labels `[0,1]` and scores `[0.8999999999999999,0.9]`, observed ECE was approximately 0.4 instead of 0.5; bin-8/bin-9 counts were `[0,2]` instead of `[1,1]`. One of 29 exact/adjacent-edge probes failed. The new regression also failed before the correction; expected answers were not changed.
- **Other evidence:** Independent small-case checks passed for 18,720 metric cases and 4,680 paired comparisons. Documentation accurately distinguishes software evidence from real model findings. Phase-ledger wording is a minor coordination issue, not a completed-phase claim.
- **Retention/reproduction:** `outputs/review-20261117/capture_baseline.py`, `baseline-*.txt`, `baseline-results.json`, `upstream-lf/` (exact committed files), `metric-review-check.py`, `metric-review-boundaries-baseline.json`, and `boundary-regression-before-fix.txt`. Scripts use only local Git/files and synthetic fixtures; no dependency installation.
- **Impact:** V-001/V-002 remain historical evidence under their stated environments; they did not establish Windows portability or adjacent-float calibration behavior. The synthetic fixture's reported quality values are unaffected. No empirical run/result exists to invalidate. Future calibration outputs containing affected scores require regeneration with the correction.
- **Disposition:** The original review did not integrate or publish changes. Local correction and revalidation are V-004; subsequent authorized integration is V-005.

### V-004 — Local repair and independent revalidation

- **Target:** Local candidate modifies only `.gitattributes`, `precision_benchmark/evaluation.py`, and `tests/test_evaluation.py` for the implementation patch. Exact source/output hashes are in `outputs/review-20261117/candidate-results.json`.
- **Correction:** Pin LF for committed synthetic JSON/JSONL fixtures, retaining exact-byte hash checks and original hashes. Use explicit bin edges with `bisect_right`, preserving D-007's existing lower-inclusive convention. Add one regression test covering all nine boundaries, both adjacent floats, and the failing two-example ECE case. No scientific method or project setting was changed.
- **Procedure/outcome:** `python outputs/review-20261117/verify_candidate.py` freshly materialized all eight fixtures with Git and `core.autocrlf=true`; all bytes matched the original Git blobs. The existing 18 tests plus the new regression passed. Two CLI runs produced all five files byte-identically. `python outputs/review-20261117/metric-review-check.py outputs/review-20261117/metric-review-candidate-results.json` independently passed 18,720 metric cases, 4,680 paired comparisons and 29/29 edge probes; failing ECE became approximately 0.5.
- **Recovery note:** `git checkout-index --force` against already-materialized unchanged files did not rewrite their CRLF bytes. A fresh destination, then copying its verified bytes into this isolated checkout, completed revalidation. Adding attributes alone is not proof an old checkout's bytes were refreshed. Do not bypass checks or recalculate manifests to accept incidental newline conversion.
- **Evidence/review:** `outputs/review-20261117/candidate-results.json`, `candidate-tests.txt`, `candidate-demo-*.txt`, `metric-review-candidate-results.json`, `metric-review-candidate.md`, and `protocol-review.md`. Readable output: `outputs/review-candidate-demo-a/report.md`. Independent automated review is AI code review; human/team scientific signoff remains pending.
- **Limits:** Windows/Python 3.11.9 and synthetic data only in this session. No GPU/model execution, real eligibility/label audit, profiling, threshold selection, uncertainty implementation, or phase completion. No claims of error-free behavior outside the exercised scope.
- **Next:** Yash subsequently authorized local integration; see V-005. Reuse the evaluator for real development only after P1-A input/label/eligibility and treatment evidence are reviewed.

### V-001 — Development evaluator verification

- **Performed by/date:** Codex, at Shreyas's request; 2026-11-11, America/New_York.
- **Target:** `precision_benchmark/`, interface v1 (D-007); exact source hashes are retained in the generated `results.json`.
- **Executed:** `python3 -m unittest discover -s tests -v` — 18 tests passed on Python 3.13.3. `python3 -m precision_benchmark --manifest tests/fixtures/synthetic/comparison.json --output outputs/synthetic-demo` — exit 0; five output files generated. `git diff --check` — passed.
- **Independent arithmetic:** Six-example hand-calculated confusion matrix TN=2, FP=1, FN=1, TP=2 gives accuracy/macro-F1/AUC=2/3, FPR/FNR=1/3. Rank-based AUC agrees exactly with a pairwise reference over all 81 score assignments from {0, 0.5, 1} to two positives/two negatives. Floating-point hand calculations use unittest's default seven-decimal-place tolerance.
- **Edge checks:** Threshold equality; tied scores; endpoints/empty calibration bins; undefined metrics; single-class labels; empty/mismatched vectors; invalid labels and nonfinite/out-of-range/oversized scores. All four paired correctness outcomes are checked, including positive accuracy delta when the candidate corrects an FP32 error.
- **Integrity checks:** Missing/duplicate IDs, wrong reference labels/run IDs, incomplete runs, mismatched configuration and hashes, duplicate JSON keys, partial/inconsistent length metadata and held-out roles are rejected. Test-B rejection occurs before opening the examples file.
- **Integration checks:** Reordered prediction rows join correctly; two CLI runs yield byte-identical outputs under the same environment and invocation paths; report values match fixtures; existing output directories are preserved; CSV formula-like identifiers are escaped. The generated Markdown was inspected for labels, metric direction and unavailable-resource disclosure.
- **Evidence:** `tests/test_evaluation.py`, `tests/test_artifacts.py`, `tests/test_report.py`, `tests/fixtures/synthetic/`; README contains regeneration commands. Source and input SHA-256 values are emitted with each report.
- **Limits:** No real dataset or checkpoint, GPU execution, threshold selection, confidence intervals, or profiling was checked. Python versions other than 3.13.3 were not executed. Consistent metadata is not independent verification of the declarations. This is software evidence, not a completed P1-A/B/C phase or empirical finding.
- **Review:** A second contributor still needs to review scientific formulas, conventions, eligibility and real-run evidence under AGENTS.md. No human review is claimed.

### V-002 — November 16 demonstration and documentation verification

- **Performed by/date:** Codex at Shreyas's request; 2026-11-16, America/New_York.
- **Target:** Unchanged evaluator and fixtures from commit `df61690`; documentation preparation for the November 18 checkpoint.
- **Executed:** `python3 -m unittest discover -s tests -v` — all 18 tests passed. `python3 -m precision_benchmark --manifest tests/fixtures/synthetic/comparison.json --output outputs/synthetic-demo-20261116` — exit 0.
- **Observed:** Quality CSV reports 4/8 correct for FP32/FP16 fixtures and 6/8 for INT8. FP16 paired counts are two in each correctness category, with four disagreements and zero net accuracy change. INT8 has four corrected and two introduced errors, or +25 percentage points. Error rows confirm the example explanations in REPORTING.
- **Artifacts:** The five generated outputs are in `outputs/synthetic-demo-20261116/` (ignored, regenerable). `results.json` retains input/source hashes; fixtures remain tracked. These values are synthetic software demonstrations, not empirical model findings.
- **Scope:** Reconfirmed existing software behavior and prepared explanations. No real data, model execution, human review or hardware measurements. No implementation change or research-phase completion.

IDs have the form `V-[unique number]`. Outcomes are `passed`, `failed` or `inconclusive`.

### V-005 — Authorized local integration and combined checks

- **Date/target:** 2026-11-17; original main fast-forwarded from `ebc1f3f` to the already-reviewed `1d9f9ca` after Yash's explicit approval. Applied the reviewed portability/bin-boundary patch; no new commit or remote write.
- **Checks/outcome:** Fresh fixture materialization with `core.autocrlf=true` matched committed Git bytes. Original evaluator plus regression: 19 tests passed; demo generated all five outputs. After adding the administrative audit components, `python -m unittest discover -s tests -v` passed all 26 tests on Python 3.11.9 / Windows. Exact source/test hashes and complete logs are in `outputs/integration-20261117/all-tests-source-manifest.json` and `all-tests-after-audits.txt`; initial integration evidence is `verification.json`, `tests.txt`, and `demo/`.
- **Scope:** Correct local integration, synthetic arithmetic/artifact behavior and administrative audit validation. No actual model treatments, GPU kernels, tokenization, measured resource benefit or completed phase is established. Fixture contents/hashes and expected arithmetic were preserved.
- **Final artifact QA:** An initial documentation check detected CRLF in a copied compact review JSON snapshot. Normalized only the document snapshots to LF, verified unchanged parsed JSON values, and preserved original audit outputs. Final local links, JSON parsing/LF, tested source/test hashes, empty staging area and `git diff --check` passed; evidence is `outputs/integration-20261117/final-checks.json`.

### V-006 — Initial administrative data audit independently checked

- **Target/purpose:** ASSET-001 at pinned dataset revision; audit-v2 computes official-source statistics and protocol overlap projections, not a partition freeze.
- **Method/outcome:** Independent implementation compared original strings directly rather than reusing the audit's group hash calculations; verified every one of 43,425 identities, class/group/duplicate/conflict/length counts, raw/output hashes and projected memberships. Exhaustively checked 4,096 small synthetic exclusion-precedence arrangements. No arithmetic discrepancy found.
- **Evidence:** `outputs/asset-audit-20261117/dataset/independent-review-results.json`, its check script and `independent-review.md`; source snapshots retained. Tokenizer lengths, content-level label truth, near duplicates and prior exposure remain unverified.
- **Qualification:** Review also exposed a reusable cache-integrity weakness (V-007), corrected and revalidated in V-008. Current source downloads were not shown corrupted; earlier evidence is retained rather than silently discarded.

### V-007 — Unverified source cache accepted before repair

- **Expected:** Reusing pinned input files must detect changed bytes or missing provenance rather than assign arbitrary cached content to the requested source revision.
- **Observed:** A synthetic one-row cache with a plausible selected-source metadata ID/revision was accepted by the original acquisition routine without network access or an earlier integrity record. No real source file was modified in the reproduction.
- **Cause/evidence:** The routine skipped retrieval for existing files and generated new hashes without validating their origin. Reproduction and result are preserved as `outputs/asset-audit-20261117/dataset/independent-review-cache-probe.py` and `.json`.
- **Impact:** Future cache reuse could silently misidentify inputs. This finding does not establish that the actual original pinned downloads were wrong. Their retained hashes/counts remain checkable. Corrective action and final reusable code are V-008.

### V-008 — Final dataset audit and cache repair verified

- **Target:** `precision_benchmark/data_audit.py` SHA-256 `78abd494a4e4c913e82c68a4a3a7b58a500c467317e044fbb68369a779d4b5c6`; audit-v3, ASSET-001. `tests/test_data_audit.py` has four passing tests.
- **Correction:** Create a dataset/revision-bound source-integrity receipt after verified acquisition. Reuse checks all five retained source hashes. Existing unverified caches require explicit earlier provenance or a fresh pinned-byte comparison. Altered files are rejected and preserved; source duplicate JSON keys are rejected. Current receipt was bootstrapped from the retained verified prior audit provenance; original raw bytes were not changed.
- **Independent outcome:** Full 43,425-identity/direct-string aggregate and 4,096-case precedence verification passed again. Nine cache/parser checks passed: unverified-cache rejection, tampering of each of five files, wrong receipt revision, duplicate keys, and matching receipt acceptance. No network or real-file edits were used by those mutation checks.
- **Evidence:** Compact [aggregate review](evidence/p1a-data-review-20261117.json), [cache review](evidence/p1a-data-cache-review-20261117.json), [summary](evidence/p1a-data-summary-20261117.json), and [provenance](evidence/p1a-data-provenance-20261117.json). Full sources/check scripts/logs, versions v1/v2/v3, and identity manifests remain under `outputs/asset-audit-20261117/dataset/`; `execution.json` and `AUDIT_NOTES.md` give exact invocations and scope.
- **Limits/follow-up:** Administrative evidence only. EXP-002 documents incidental training-viewer exposure and exact-text propagation checks. Human scientific review, final eligibility/A-B grouping/access controls, token lengths, and model-label mapping remain pending. No holdout assignment or performance-guided choice occurred.

### V-010 — Account acceptance reported; local authentication still missing

- **Date/trigger:** 2026-11-17; Yash reports that he has agreed to the selected model's access requirements.
- **Observed:** No credential present in checked environment variables or standard/configured Hub token paths. A fresh request for `config.json` at the existing pinned model revision was therefore unauthenticated and returned HTTP 401. This does not test whether the approved account would succeed when authenticated.
- **Evidence:** [Safe access record](evidence/p1a-access-recheck-20261117.json); failure response retained at `outputs/handoff-20261117/config-access-response.txt` with its hash. No secret was printed or written to project files.
- **Continuation:** Establish authenticated local read access or an approved browser path; preserve Yash's acceptance statement and do not repeat the terms question without contrary evidence. Actual config/head/tokenizer validation remains pending; no weights or model outputs were accessed.

### V-009 — Public model metadata verified; private configuration unavailable

- **Target/method:** ASSET-002; `python -m precision_benchmark.model_audit --output outputs/asset-audit-20261117/model`. Resolved then re-queried the immutable selected-model revision; retained response bytes, statuses, timestamps, headers and SHA-256 values.
- **Observed:** Public API/card/license accessible; four pinned configuration/tokenizer requests returned 401. Eight response hashes and the source-code hash were independently verified in `root-independent-review.json`. Three unit tests validate immutable exact-repository identity and prevent API metadata/gated files from implying verified label orientation or runtime state.
- **Outcome/limits:** Public source identity/access condition established, full model/tokenizer audit inconclusive. Head shape, injection index, pooling, precision behavior and even actual successful checkpoint loading remain unverified. API F16/count metadata is provider declaration, not execution evidence. No credentials, weights or model predictions used; failure-body files are not usable configs.
- **Continuation:** Q-012 requires authorized access before fetching pinned configs. Do not substitute a base-model config, assume class index 1, accept license terms for the user, or call the empirical pipeline complete. Exact sources and outcomes are in [metadata summary](evidence/p1a-model-metadata-20261117.json).

A pass applies to the stated property and conditions, not automatically to other data,
backends, scales or measurement claims.

## Validation record template

### V-[number] — [check]

- **Performed by / date / phase:** [actual values]
- **Target and version:** [data manifest, metric implementation, model path, gate, run or report]
- **Property and source requirement:** [precise expected behavior and protocol/roadmap reference]
- **Method:** [independent reference, known-answer fixture, invariance check, audit,
  integration comparison or repeatability test]
- **Inputs and permitted split:** [fixture or audited input identity, exposure state and relevant grouping]
- **Conditions:** [implementation/backend, configuration and scale actually exercised]
- **Expected outcome and tolerance:** [chosen before comparing outputs, with rationale]
- **Observed outcome:** [actual values and passed / failed / inconclusive status]
- **Evidence location and integrity:** [artifact/hash or exact reproducible procedure]
- **What this establishes:** [scope of the evidence]
- **What it does not establish:** [unverified backend/scale, statistical assumption or missing system cost]
- **Affected runs/results:** [IDs, invalidation implications or none]
- **Failure/inconclusive diagnosis:** [smallest reproduction, confirmed cause versus hypothesis,
  correction attempted and unresolved concern; not applicable if passed]
- **Revalidation relationship:** [earlier failed check, corrected target version and new check ID]
- **Follow-up and owner:** [fix, investigation, repeat, review or complete]
- **Review evidence:** [actual reviewer and assessment, or pending]

A corrected implementation receives new validation evidence; the earlier failed record
remains available so its effect on dependent results can be traced.

### V-011 — Resumed evidence integrity and allocation-support review

- **Date/scope:** 2026-11-17, America/New_York; independent automated review during S-20261117-04, not human scientific signoff.
- **Observed:** 77 retained-evidence checks passed. Original seven package/five test hashes matched V-005 before this session's authentication edits; all five dataset source hashes, five audit-output hashes, receipt, 43,425 text-free identities/aggregates, eight original model responses, and V-010 response matched preserved evidence. No full dataset download or expensive experiment was repeated.
- **Evidence:** [retained verification](evidence/p1a-retained-verification-20261117.json); reproducible `outputs/resume-20261117/review/verify_retained.py` and `review.md`. Historical 26 tests were reused, not rerun at this point; new auth code is covered separately by V-013.
- **Candidate support:** [unselected allocation candidates](evidence/p1a-partition-candidates-20261117.json) evaluates one declared hash ordering at 50/50 and 60/40 using reference labels/groups only. Both keep duplicate groups intact; neither is a selected method, final membership artifact, power calculation or freeze. Script retained as `outputs/resume-20261117/review/partition_support.py`.
- **Limits:** Local consistency against retained provenance, not fresh remote attestation, annotation truth, near-duplicate independence or human review. No raw prompt/model-output display. Existing empirical evidence is unaffected; no empirical runs exist.

### V-012 — Approved browser access and retained pinned classifier configuration

- **Date/conditions:** 2026-11-17, America/New_York; Yash restored the Chrome window and reported readiness. Native browser UI showed the selected model's granted-access state. No agreement was accepted, credential extracted or new key created.
- **Observed:** The exact pinned `config.json` resolve URL rendered valid JSON. Browser Save As produced `Downloads/config.json`; an initial check of the intended audit destination failed because it had not been saved there. The actual 1,488-byte download was subsequently located and copied unchanged to `outputs/resume-20261117/model-browser/config.json`; SHA-256 `d54521222f0389dbc309f0dd1dc7392ded2e432c9bb9ec48133e2af1ed256728`.
- **Configuration evidence:** `Qwen3ForSequenceClassification`, `id2label` 0=`benign`, 1=`jailbreak`, `problem_type=single_label_classification`, declared `dtype=float16`, hidden size 1024, vocab size 151936, BOS 151643, EOS 151645 and maximum positions 40960. `num_labels`, `label2id` and `pad_token_id` are absent. This establishes configured orientation, not inspected head tensor shape or a validated runtime score transformation.
- **Evidence/provenance limits:** [browser/config receipt](evidence/p1a-browser-config-20261117.json) records the pinned URL, bytes/hash, observations and absent fields. Browser HTTP status, ETag and commit response headers were not captured; no status code is invented. No tokenizer or model weights are validated by this check.
- **Interruption:** Browser connector unavailable; native UI was used. After a tokenizer download attempt, Computer Use stopped because it could not determine the current browser URL on Windows with enough confidence to enforce policy. Browser interaction ceased. No completed tokenizer download was located. Earlier 401 responses remain unchanged.
- **Follow-up:** Retrieve/verify tokenizer files; inspect actual head metadata and selected library semantics; resolve padding explicitly and check single/padded execution during the pilot. Local Hub authentication remains absent; approved browser access is now independently observed. No inference or held-out performance was accessed.

### V-013 — Optional credential-safe metadata audit software

- **Date/target:** 2026-11-17; `precision_benchmark/model_audit.py` and `tests/test_model_audit.py`; exact tested hashes and Python version in [software verification](evidence/p1a-auth-software-20261117.json).
- **Change:** Explicit `--auth local` reads an existing configured Hub credential; `--auth prompt` requires hidden interactive input and does not save it. Default remains unauthenticated. Missing credentials fail before output creation/network requests. The implementation intends to confine requests/redirects to HTTPS `huggingface.co`, suppress credential-bearing error details and reject exact reflected credentials before persistence. Independent review found an exception-path gap despite these initial tests; see the failure below and V-014.
- **Observed:** All 34 tests passed (26 previous plus eight authentication checks). Initial targeted checks exposed two failures from eager home-directory evaluation with an explicit token path in a stripped Windows environment; the implementation was corrected and revalidated, with prior failure summary retained. Full log is `outputs/resume-20261117/auth-review/all-tests.txt`.
- **Limits/review:** Mocked transport and synthetic credentials only; no real authenticated CLI retrieval, token installation, tokenizer execution or scientific validity claim. Independent automated review demonstrated a malformed redirect-parser error containing a synthetic credential; this version is not accepted for real credential use. Correction/revalidation is V-014. No human scientific signoff or phase completion is implied. Historical V-005 remains evidence for its old source hashes, not the changed authentication module.

### V-014 — Redirect-parser disclosure regression and corrected authentication checks

- **Failure/affected version:** V-013's original 34-test evidence did not cover inherited urllib redirect parsing. Independent review found that a malformed bracketed-host Location could raise `ValueError` containing an echoed synthetic token before the custom URL validator ran. An invalid-port path had already been corrected concurrently; the inherited-parser path remained. No real secret was used or disclosed.
- **Preserved evidence:** [synthetic failure](evidence/p1a-auth-review-failure-20261117.json), `outputs/resume-20261117/review/auth-review-note.md`, and `outputs/resume-20261117/auth-review/redirect-regression-before-fix.txt`. The added regression failed before correction; expected redaction was not weakened.
- **Correction/check:** Sanitize both `OSError` and `ValueError` escaping `opener.open`. The regression invokes the inherited redirect handler through a fake opener and verifies generic failure without retaining a response. All 35 combined tests passed after correction; log `outputs/resume-20261117/auth-review/final-v2-all-tests.txt`, exact final hashes in [revalidation manifest](evidence/p1a-auth-revalidation-20261117.json).
- **Impact/limits:** V-013 remains historical initial-test evidence; current source is identified by V-014. This corrects credential-output handling, not a scientific metric/result. No real authenticated CLI request, credential installation, network-backed security attestation or model inference has run. Independent focused recheck passed: final source/test hashes match, the synthetic malformed redirect produces a generic error with no marker in message or rendered traceback, and no response file is written. [Independent evidence](evidence/p1a-auth-independent-review-20261117.json). Human scientific review remains pending.

### V-015 — Browser tokenizer configurations retained and checked

Three additional pinned files were saved through the approved browser: tokenizer config,
special-token map and added-token map. [Receipts](evidence/p1a-tokenizer-configs-20261117.json)
retain their bytes/hashes; [JSON checks](evidence/p1a-tokenizer-consistency-20261117.json)
verified all 26 added-token mappings and PAD/EOS ID151645 consistency among these files.
Browser automation stopped on current-URL confidence while opening the larger backend;
no further UI interaction occurred. Later authenticated retrieval (V-022) completed the
assets and matched these bytes. Browser-only evidence did not establish execution behavior.

### V-016 — Pinned library and pooling contract inspected

Transformers 4.57.1's tag resolved to commit `8cb5963cc22174954e7dca2c0a3320b7dc2f4edc`.
Twelve official files were retained with [source receipts](evidence/p1a-library-sources-20261117.json);
all installed file bytes [match](evidence/p1a-installed-sources-20261117.json). The release
is an audit candidate, distinct from the checkpoint's recorded 4.57.0.dev0.
[Static contract findings](evidence/p1a-library-contract-20261117.json) and seven
[integer pooling cases](evidence/p1a-pooling-cases-20261117.json) show that original
unset-PAD batch-one pooling selects the last array position, whereas stock PAD=EOS
pooling selects the last ID unequal to EOS and can skip genuine terminal EOS. A larger
batch with unset model PAD raises in this source. These are source/arithmetic checks,
not model runs. Mask-based pooling is only a candidate; no adapter/policy is selected.
Full notes/scripts are under `outputs/contract-20261117/library/`.

### V-017 — Audit environment installed; native execution blocked

The isolated `.venv` was created for the current audit, with versions in
[environment evidence](evidence/p1a-audit-environment-20261117.json). Installation logs
report success and `pip check` passed; the first PowerShell wrapper returned 1 after a pip
notice on stderr, so actual installed versions were verified without reinstalling.
`hf.exe auth login --help` was blocked by Windows Application Control. Yash explicitly
authorized the Python hidden-login alternative and completed it; its library imports work.
Importing `transformers.AutoConfig` separately failed at `regex._regex` with an Application
Control DLL block. [Observed failures](evidence/p1a-runtime-blockers-20261117.json) preserve
the exact operations and distinction. No security setting was changed or blocked native
library retried through another path. Dependent tokenizer/model execution remains paused.
Dependency resolution, installed source files and successful Hub access do not validate
CUDA, PyTorch, bitsandbytes, tokenization or inference.

### V-018 — Approved partition construction and initial software checks

`precision_benchmark.partition_data` constructs D-008 memberships from hash-bound,
text-free audit identities/provenance/receipt without reading prompts. Six synthetic tests
checked whole-group nearest-half ties, exclusion precedence, ordering, invalid identities,
source tampering, role boundaries and non-overwrite. The combined suite passed 41 tests.
Actual initial outputs and exact commands/hashes/logs are under
`outputs/contract-20261117/partitions/`; [original summary](evidence/p1a-partitions-v1-20261117.json).
The later decision/revision guard flaw is V-020; corrected source/outputs are V-021.

### V-019 — Independent approved-membership verification

[Independent review](evidence/p1a-partition-review-v1-20261117.json) checked all 43,425 IDs,
original fields/labels/order, complete accounting, zero exclusions, all exact-group
intersections, preservation of 71 test duplicate groups, hashes and precise D-008 ranked
prefix/nearest-half/fewer-A tie objective without importing the builder. Pending human
review/release was verified. This passes for the actual approved source and constructed
membership; it does not attest arbitrary future revisions or human scientific signoff.
Script/notes remain in `outputs/contract-20261117/partition-review/`.

### V-020 — Decision authority not initially bound to the approved revision

Coordinating review identified a reuse risk: the original builder accepted any internally
consistent revision while labeling the result D-008. An independent synthetic
[alternate-revision reproduction](evidence/p1a-partition-guard-failure-20261117.json)
confirmed that unapproved `b` repeated 40 times was accepted. No actual data file was
changed. The original source/tests and newly failing regression are retained under
`outputs/contract-20261117/partition-fix-evidence/`. Actual approved memberships are
unaffected; future authority claims required repair. V-021 supplies the correction.

### V-021 — Approved-revision guard repaired without changing membership

The builder now rejects a revision other than D-008's exact approved source before input
reads or output creation. Seven partition tests plus existing tests passed (42 total).
New construction `outputs/contract-20261117/partitions-v2/` retains exact commands and
source/test hashes in `execution.json`. All four population files, exclusions and access
manifest are byte-identical to v1; only summary code hashes changed. The independent
[post-fix probe](evidence/p1a-partition-guard-revalidation-20261117.json) and
[compatibility review](evidence/p1a-partition-guard-review-20261117.json) passed. Earlier
failure and v1 outputs are preserved. The current final combined integration is V-023.

### V-022 — Authenticated tokenizer assets and actual tensor header verified

After Yash privately configured a read token, a reviewed bounded retrieval helper fetched
seven pinned files and only two exact 206 header ranges. [Receipt](evidence/p1a-authenticated-contract-20261117.json)
and [file identities](evidence/p1a-model-file-identities-20261117.json) bind content to the
pinned revision. The helper's 14 mocked/synthetic checks and source hash are retained in
`outputs/contract-20261117/retrieval-helper/`. It caps selected files at 32 MiB total,
validates blob/LFS hashes, forbids full weight requests, strips cross-origin authorization,
preserves proxy/CA controls, and suppresses credential/provider error details.

Independent [asset review](evidence/p1a-asset-contract-review-20261117.json) recomputed
all file hashes/source identities, four browser-file comparisons, header length/extents,
shape/dtype totals and vocab/merge/added-token agreement. ASSET-002 owns the verified
values. Serialized PAD ID 151643 differs from wrapper PAD/EOS ID 151645; inspected wrapper code
resolves defaults per call, which must be checked in actual execution. A first wrapper
launch failed before network access because Windows could not resolve its relative
executable; an absolute executable path succeeded. No secret, signed URL, tensor payload
or model output was retained. Full weight integrity and native runtime remain unverified.

### V-023 — Integrated audit commands and publication candidate checked

The successful retrieval helper was integrated byte-for-byte as
`precision_benchmark/contract_audit.py`; its tests use the package import and allow the one
requests-specific check to skip when that optional dependency is absent. All 56 combined
tests passed in the audit `.venv`, with [exact source/test hashes](evidence/p1a-integrated-software-20261117.json)
and full log under `outputs/contract-20261117/integration/`. Independent code review
verified all 17 source/test hashes and the retained passing run, then passed 14 focused
contract tests; simulating unavailable requests passed 13 with the intended one skip.
No real credentials/network/native tokenization are used by these tests. Review notes are
`outputs/contract-20261117/final-code-review/review.md`. This is bounded software evidence,
not proof of defect-free behavior, runtime compatibility or human scientific approval.

### V-024 — Targeted NFC and development delimiter probe

The newly verified NFC tokenizer configuration motivated an administrative check using
Python Unicode database 14.0.0 on hash-verified original source bytes.
[Aggregate evidence](evidence/p1a-normalization-probe-20261117.json) found one training and
three test rows changed under Python NFC, with no new group collapse, cross-split NFC
overlap or conflicting-label group. Six training rows contain literal EOS; none of the
training/validation strings end exactly with it. No raw text or IDs were displayed.
This does not execute the Rust tokenizer, establish token lengths, rule out truncation
ending at EOS, or exclude other token-identical/near-duplicate inputs. Membership is
unchanged. Script/source hash: `outputs/contract-20261117/normalization_probe.py`.

Final publication QA for V-023 also checked local Markdown links, JSON parsing/LF, tested
source hashes and staged contents. An initial check found CRLF in five compact S-04 JSON
copies; only their outer line endings were normalized, parsed values verified unchanged,
and original ignored outputs/fixtures preserved. Receipt: `outputs/contract-20261117/compact-json-lf-repair.json`.
Canonical-record review found no scientific overclaim; D-006's current status now links
to D-008. The unsent Viraj draft was confirmed to reference actual constructed manifests.

### V-025 - Read-only confirmation of the Windows policy block

Project-filtered Code Integrity logs contain event 3077 for the regex native library and
hf launcher. Microsoft identifies 3077 as the enforced-policy block event. Both retained
files report Authenticode `NotSigned`; neither has a Zone.Identifier stream. These
observations support the recorded runtime failure, not a missing-package diagnosis or a
claim about policy ownership. [Safe diagnostic](evidence/p1a-runtime-diagnosis-20261117.json)
retains file hashes and source references; full local event details remain ignored under
`outputs/continuation-20261117/`. No binary was retried, unblocked, renamed or replaced,
and no policy was changed. Independent stdlib work remains possible.

### V-026 - Development input loader and full source preflight

`precision_benchmark/input_data.py` consumes the D-009 access amendment, the unchanged
D-008 parents, approved membership and original source. Only training/validation roles
are allowed; protected/unknown roles fail before any artifact read. Expected hashes,
fixed filenames, source split/position/ID, counts, label, text hash and character/byte
lengths are checked before producing a complete preflight. Prompt strings remain verbatim
internally and are excluded from repr/errors/output; reference labels are separate.

Ten synthetic tests cover denied-role/no-read, relabeled test lineage, broken hash links,
missing/duplicate/order defects, source mismatch, exact string preservation, safe output
and non-overwrite. Both actual CLIs verified all 18,909 training and 1,000 validation
rows. The combined suite passed 66 tests under system Python 3.11.9. Exact commands,
source/test/output hashes and scope are in [execution evidence](evidence/p1a-input-preflight-execution-20261117.json);
full logs and text-free exports are under `outputs/continuation-20261117/input-preflight/`.
No network, native tokenizer, model execution or test-source access occurred. V-027
provides the separate independent review; this is not a scientific phase closeout.

### V-027 - Independent development-input boundary and artifact review

The independent reviewer verified D-009's exact access hash and parent/source bindings,
all 19 current source/test hashes against the retained 66-test run, and both text-free
exports against the complete approved populations. The exports are byte-identical to
those populations: all 18,909 training and 1,000 validation identities, order, labels and
hashes are preserved. Fourteen independent synthetic boundary probes passed, including
protected/unsupported-role denial before any read, invalid decision/source rejection and
hidden prompt repr/frozen internal record checks. See [actual review](evidence/p1a-input-independent-review-20261117.json)
and [boundary checks](evidence/p1a-input-boundary-review-20261117.json); script/notes are in
`outputs/continuation-20261117/input-review/`. No actual raw prompt/test source, network or
native runtime was used by the reviewer. No defect was found within the reviewed scope;
this does not establish tokenizer/model behavior or a phase closeout.

### V-028 - Tokenizer-audit preparation and read-only Explorer inventory

The new offline tokenizer/config audit and ten mock tests pass in the 76-test combined
suite; [software identity](evidence/p1a-tokenizer-software-20261117.json) retains exact
source hashes. Native imports were mocked. Independent code/asset review and 3,015
percentile comparisons plus cap/pooling/role-boundary checks passed; [review evidence](evidence/p1a-tokenizer-code-review-20261117.json).
These checks do not establish actual tokenizer execution.

Read-only SSH inventory verified existing Explorer and transfer profiles, the CS5130
allocation, Python 3.13.5 module and relevant scheduler access. The CPU-only batch script
passed bash syntax inspection and Slurm `--test-only` validation; no job was submitted,
and the user's queue was empty afterward. [Inventory](evidence/p1a-explorer-inventory-20261117.json)
records the proposed 2-CPU/8-GiB/20-minute budget and pending route approval. No native
retry, remote staging or security-policy change occurred.

### V-029 - Optimization disabled the initial staging integrity assertions

Independent review demonstrated that the initial stage verifier rejected a synthetic bad
hash normally but reported success under Python -O, because its checks used assert.
[Failure evidence](evidence/p1a-stage-verifier-failure-20261117.json) and the original
verifier/stage-01 are preserved under `outputs/runtime-20261117/`. This was a reusable
verification defect, not corruption of actual staged data or a completed experiment.
No job or transfer had occurred. Corrected evidence is V-030.

### V-030 - Corrected staging verifier and final CPU job package

Explicit checks now remain active under optimized Python; the same bad-hash case fails
normally and under -O. The job also clears inherited HF token/path and Python optimization
variables while using an isolated offline HF cache. [Revalidation](evidence/p1a-stage-verifier-revalidation-20261117.json)
and [final independent package review](evidence/p1a-tokenizer-stage-review-20261117.json)
passed: 50 manifest-listed files plus the manifest, no links/extras, exact hashes and
resource limits. [Final receipt](evidence/p1a-tokenizer-stage-20261117.json) identifies
stage-03, 8,415,316 compressed bytes. Earlier stages remain preserved. The package excludes
credentials, environments, Git metadata, full weights and official-test raw/membership
files. Actual native execution remains pending the requested explicit route authorization.

### V-031 - Explorer startup failures preserved and corrected

Approved R-P1-A-20261117-07 initially submitted jobs 11954782 and 11954830 on c3014.
They failed before environment setup/tokenization: the cluster profile referenced optional
HISTCONTROL under nounset, then the driver used SLURM_SUBMIT_DIR (submission home) instead
of the scheduled --chdir directory. Corrections initialize the profile with optional shell
variables allowed, restore strict checking, bind the actual initial physical cwd and restore
it after initialization. Fresh directories preserved both attempts. Independent stage
comparisons confirm only driver/manifest changes; scientific code/data, budgets and input
validation were unchanged. Logs and execution-01/02 plus retry reviews are retained under
`outputs/runtime-20261117/`. No tokenizer/model output was produced by those attempts.

### V-032 - Cluster proxy environment exposed a mock-test isolation defect

Job 11954889 on c3014 successfully installed the approved audit environment, passed pip
dependency checks and saved its package lock, then stopped at the software gate after
7m57s: 75 of 76 tests passed. The real transport correctly preserved a lowercase cluster
proxy setting that the mock test had not cleared; the test expected its uppercase fake
proxy. No tokenization followed the failed gate. Private raw logs remain ignored in
`outputs/runtime-20261117/attempt-03/runtime-native/`; do not publish the actual proxy value.
A case-sensitive synthetic environment reproduced the failure; the direct Windows probe
did not, because Windows environment keys are case-insensitive. Both observations are
retained under `proxy-test-fix/`. Production proxy/CA handling was not changed.

### V-033 - Hermetic proxy test repaired; installed environment reused

The mock now isolates its environment and tests uppercase, lowercase and combined proxy
precedence while retaining Authorization, CA, no-netrc/no-cookie and response-close
assertions. Local focused checks and all 76 tests passed; [source identity](evidence/p1a-proxy-fixture-revalidation-20261117.json).
Independent review verified the repair and an explicit environment-reuse branch. No
dependencies were reinstalled. Job 11955247 used the preserved attempt-03 environment with
a fresh project/output directory and an 11-minute override. It completed in 45s on c0584,
passed all 76 remote tests and the native audit. Total allocated elapsed time across the
four attempts was 523 seconds, below the approved 20-minute envelope. These timings describe
administrative setup/audit jobs, not classifier performance.

### V-034 - Actual native development tokenizer/configuration audit

R-P1-A-20261117-07 completed on Explorer with Python 3.13.5, Transformers 4.57.1 and
tokenizers 0.22.2. [Native summary](evidence/p1a-native-tokenizer-summary-20261117.json)
and [synthetic checks](evidence/p1a-native-tokenizer-checks-20261117.json) establish the actual
Qwen2TokenizerFast wrapper, resolved two-label Qwen3 configuration, all 26 added-token
identities/flags, NFC canonical equivalence, no automatic boundary-token addition, literal
EOS recognition, left-padding masks and explicit prefix truncation. A 5001-token invented
case shows the explicit uncapped call disables the serialized/previous 5000 cap.

The backend initially retains PAD ID 151643/cap 5000; explicit wrapper padding uses PAD/EOS ID 151645,
and the uncapped/unpadded call clears backend limits. Both eligible development roles were
fully processed with exact IDs/order/raw hashes preserved, and every actual capped encoding
equaled the corresponding uncapped right prefix. No real token vectors/prompts were exported.
Actual config resolves num_labels=2, label2id None and model PAD None. No model object,
weights, logits, precision treatment or test source was loaded. The 512/1024/2048 values
remain diagnostic candidates; no study cap is selected.

### V-035 - Independent native-output and environment validation

The independent [result review](evidence/p1a-native-tokenizer-review-20261117.json) checked
all 19,909 development identities/hashes, output integrity, cap arithmetic and every total/
class aggregate using separate calculations. Five runtime library-source hashes match the
previously pinned official files; synthetic token/mask/default observations are consistent.
[Metadata cross-check](evidence/p1a-native-tokenizer-provenance-20261117.json) confirms all
D-009/D-008/source bindings. The 76-test remote passing log and unchanged package lock/prior
setup hashes verify environment reuse. No discrepancy was found and no native tokenization
was rerun by the reviewer. Real vectors are deliberately absent, so executed prefix checks
remain tied to the reviewed producer code and its hash, alongside independent aggregate
validation. Held-out token coverage and model batching/precision behavior are not established.

### V-036 - Aggregate-only official-test audit preparation

The separate `holdout_lengths.py` command fixes the administrative role, source revision,
source SHA-256, row/class support and exact tokenizer contract. It exports only total
length statistics, a sparse total histogram and provenance. It leaves the development
loader's test-role denial unchanged and computes no caps, class-length or A/B breakdowns.
Nine mock checks, including a duplicate-weighted histogram known answer and isolated
source-mutation guard, brought the suite to 85 passing tests. [Software identity](evidence/p1a-holdout-length-software-20261117.json),
[independent code review](evidence/p1a-holdout-length-code-review-20261117.json) and
[package review](evidence/p1a-holdout-stage-review-20261117.json) establish preparation;
they did not themselves access or tokenize the real test source.

### V-037 - Authorized native official-test administration

Yash separately approved D-011 before transfer/submission. R-P1-A-20261117-08 job 11956265
completed exit 0:0 in 25 seconds on c0617, requesting two CPUs/8 GiB/five minutes. It reused
the verified environment/assets, rechecked dependencies, passed all 85 tests and tokenized
all 23,516 rows of the exact source without padding/truncation. Original bytes and strings
were preserved. Only complete manifest and aggregate summary/histogram were exported.
[Native summary](evidence/p1a-official-test-token-lengths-20261117.json) and
[execution record](evidence/p1a-official-test-length-execution-20261117.json) retain identity,
settings, hardware/allocation, source/helper hashes and scope flags. No classifier, weights,
caps, A/B breakdowns or per-row output occurred. Job elapsed time is not model latency.

### V-038 - Independent aggregate reconstruction and P1-A assessment

[Independent review](evidence/p1a-official-test-length-review-20261117.json) checked the
exact two-file schema, pinned source/revision/support, manifest linkage, five code/helper
hashes and runtime/library/package-lock match to the development audit. The 1,184-bin total
histogram sums to 23,516 rows and 3,983,456 tokens. Independent weighted calculations reproduce
all reported totals/quantiles exactly within the stated floating representation. The 85-test
remote pass is retained. No reviewer reopened raw test text or reran native tokenization.

The separate final assessment at `outputs/runtime-20261117/phase-review/p1a-final-assessment.md`
maps actual evidence to every ROADMAP P1-A requirement and recommends closeout. The
coordinating review accepts that recommendation in PHASE_RECORDS: all 43,425 source rows
now have complete source-length accounting; identities, labels/head contract, eligibility,
partitions, exposure rules and component contracts are established. This closes P1-A only,
not model loading, any precision treatment, pilot/main freeze, test performance or the gate.

### V-039 - Full checkpoint identity, safe transport and pilot stage checks

November 17,P1-B,D-012. Local streaming retrieval checked exactsize1192138968 bytes and full
SHA256 19701022d11e38d39bd77aed7263d2e9ce3a45ae29305248ef3de585f947511c against the pinned
LFS metadata before renaming the complete artifact. Explorer independently recomputed that
hash and pinnedconfig hash after transfer. No credential/provider URL/error body was logged.
Independent review found a future failed-stream credential-reflection retention gap; a
boundary-aware guard now retains the final credential-length window until safe content is
established. Five network-free tests exercise same/cross-chunk reflection, interrupted
streams and size/hash failures;19 combined fetch/header-transport tests passed. The complete
verified model was not redownloaded and is unaffected by this hardening.

Two stage-integrity tests pass normally and under `python -O`; checks reject changed bytes,
protected source filenames and unlisted members. The GPU driver was reviewed for a fresh
package, unchanged environment and three sequential processes in one GPU allocation.
Actual device/native compatibility and prediction completeness are not established by these
checks. Source/targeted tests and subsequent full-suite evidence accompany the pilot stage.

### V-040 - Fixed pilot membership and pre-execution implementation review

PILOT-001's actual membership was independently reconstructed from all 18,909 text-free
training identities and native length records. Full source/hash lineage, six strata,
all 128 selected IDs, original ordering,64/class,16 truncations, schedule/preprocessing
identities and the inference-loader interface match. Review retained at
`outputs/pilot-20261117/review/preparation-review.md`; no raw/test prompts or model outputs
were read for selection or review.

The final reviewed implementation passed 107 local tests and107 tests on GPU job 11959388
before model execution. Tests include source/coverage rejection, finite scores and failure
preservation; native model calls are mocked there. Independent source review additionally
examined exact conversion/head/pooling/runtime checks and the same-allocation driver.
Final inference source SHA256 is 2b82e32e4ccaae83e5079523bf076873ec38ceb723070072e74b8145165b179d.
The exact 50-file stage 02 package and both prior stage snapshots are preserved. Actual native
forward results are separate subsequent evidence, not established by this software review.

### V-041 - Native three-treatment loading, pooling and precision validation

GPU job 11959388 completed on Explorer d4046 / NVIDIA L40S with exit 0:0 in 11m59s.
The complete [run bundle](evidence/p1b-pilot-20261117/comparison.json) retains 128 outputs
per treatment, all run manifests, source/checkpoint identities, actual device/runtime flags,
synthetic checks and named parameter/buffer/module evidence. Independent review found no
blocking validity defect in this bounded batch-one scope.

Checks independently verified all intended IDs, labels kept outside model calls, finite
logits/scores, full prediction/artifact hashes and identical actual token/mask schedules,
code and environment identities. Reference softmax calculations for injection index 1 agreed
within the review's 2e-7 tolerance (maximum observed absolute error 5.96e-8); this tolerance
accounts for FP32 score conversion versus the independent reference, not an acceptance
threshold for changing predictions. Saved decisions exactly match score >= 0.5.

All 311 parameter tensors / 596,051,968 elements match the pinned header contract. FP32 and
FP16 parameters have their requested dtypes; INT8 has exactly 196 converted transformer
projections, with FP16 residual parameters and classifier head. All parameters are frozen,
modules are in evaluation mode, and device placement/strict flags match. FP32 buffers/scales
and synthetic module input/output dtypes are retained rather than pretending every operation
uses the nominal precision. Installed Qwen3/configuration/pooling source hashes match the
previously retrieved official Transformers 4.57.1 bytes; that source explicitly retains FP32
RMSNorm/rotary/attention-softmax work where specified.

Actual synthetic forward/head hooks agree exactly at the final token for plain, interior-EOS,
terminal-EOS and EOS-only cases. The original PAD=None model rejects a padded batch of two
as expected; normal empty/all-masked/malformed inputs are rejected before model calls.
Padded equivalence is not claimed and larger batching is not enabled. All 384 pilot outputs
are complete, with no failed/missing examples silently dropped. Logs passed 107 tests in the
allocated environment; no native correctness issue was observed, not a proof of perfection.

The independent native review and portable artifact references retain scope and limitations.
Timing/memory values are single-pass feasibility measurements; official-test performance,
final threshold selection, deployment safety and gate effectiveness are not validated here.

### V-042 - Independent preliminary analysis and reproducible offline assembly

Independent arithmetic from the128 text-free reference labels and384 predictions reproduced
confusion counts, every quality field, all 4,096 positive/negative AUC pairs per mode,
calibration bins/ECE, paired outcomes, score deltas, CSV values and rounded report tables.
FP32/FP16 each have97 correct; INT8 has 98, with one correction and no introduced error
relative to FP32. The sole changed classification is the untruncated 288-token training
row 3949 near the provisional threshold. This does not make either precision ground truth.

The original evaluator and new `pilot_compare` convenience command both regenerate valid
analyses from the complete runs. Four added offline assembler tests cover mismatched pilot
bindings, incomplete/tampered artifacts and CLI execution; the final local suite has 111
passes. These four tests do not change model execution or metric formulas and do not require
a GPU rerun. The exact executed107-test source package is retained separately from the final
repository source. Portable bundle relocation regenerates comparison/provenance paths while
preserving all prediction and native-evidence bytes. Independent review notes are included
with the bundle; no raw/test prompts were needed for these calculations.

### Final portable-bundle and publication checks for S-20261117-09

The final 47-file text-free bundle inventories 1,363,042 retained bytes (excluding its own
inventory file) and includes the exact 50-file executed source package. All referenced
native/output hashes, the source ZIP member inventory and local Markdown file links verify.
All 47 bundle files in Git's index match the checked working bytes exactly; no configured
Hub credential or forbidden raw-data/weight/environment path is staged. The source archive
was also scanned internally. Raw installation/provider logs remain ignored.

The initial Git whitespace check interpreted retained CRLF line endings as trailing
whitespace. The original diagnostic is preserved under `outputs/pilot-20261117/`.
A bundle-specific `cr-at-eol` whitespace setting now recognizes those intentional endings
while retaining blank-at-EOL, blank-at-EOF and space-before-tab checks. `-text` preserves
all inventoried bytes on every checkout. No evidence was normalized to make a hash pass;
the staged-byte checks and final whitespace check succeed. These are packaging checks,
not additional model experiments or evidence of universal software correctness.

### V-043 - User-requested fresh result recheck and report-gap correction

S-20261117-10, November 17, 2026. Yash asked why INT8 appeared better, whether substantive
report work remained, and for a fresh verification. The [compact recheck evidence](evidence/p1b-recheck-20261117.json)
and [independent standard-library verifier](evidence/p1b-recheck-20261117.py) retain the
observations and method. Original native/prediction artifacts were not changed.

The fresh independent calculation used no project metric implementation or previous review
conclusion. All 384 prediction rows, 46 inventoried members plus the inventory, 50 executed
source payload members and internal hash/compatibility references verify. Confusion counts,
all quality/calibration metrics, paired outcomes, truncation groups and error CSV/JSON agree;
metric comparison tolerance is 1e-12 and the separately defined FP32-softmax reference
comparison uses 1e-7 (maximum observed difference below 5.84e-8). All 111 software tests passed
again, and offline reanalysis reproduced the numeric result sections exactly.

The coordinating check also matched all 128 reference labels and raw-text hashes against
the pinned original training source without displaying prompts, recomputed the full
1,192,138,968-byte checkpoint SHA256, checked the configured benign/jailbreak index mapping,
compared Git/bundle bytes and current inference source against the executed archive, and
rechecked Slurm accounting: job 11959388 remains COMPLETED 0:0, 11m59s on d4046. No model was
rerun, no threshold/membership changed and no official-test source/performance was opened.
Reference-label identity is verified; semantic annotation truth has not been adjudicated.

The sole INT8 correction is the untruncated 288-token training row 3949 at threshold 0.5.
Its FP32/INT8 scores are 0.4914744794/0.5186528563. This increases accuracy by 1/128 while
INT8's AUC decreases: 29 positive-negative rankings are lost and three gained, net 26 of 4096.
No data/analysis mismatch was found. The observations do not establish global superiority,
a beneficial-regularization mechanism or learned-gate benefit.

The measurement review clarified two limitations: all three warmups were short (63, 92, 12 tokens), and the forward timer's exclusions must not be applied to the memory window.
PyTorch peak memory after warmup includes GPU input/forward/score allocations, while the
forward timer excludes transfers/scoring. Raw spikes, including FP16's 493.0451 ms maximum,
remain included; their causes and repeatability are unestablished. Median/p95 calculations
remain valid descriptive values, not a fully warmed repeated performance benchmark.

A derived forward-service rate (N/sum of measured forward durations) is recorded separately
and explicitly excludes any continuous-window/end-to-end throughput claim. The report-gap
assessment corrects the previous handoff: qualitative prompt-level failure investigation and
throughput scope/full profiling remain substantive tasks, although the supplied progress
rubric does not mandate a new GPU experiment, final threshold, Test-A or learned gate by
November 18. REPORTING and RES-004 now make those distinctions and the memory boundary clear.
No existing quality result or raw measurement is invalidated; stronger interpretations remain
unsupported. Full notes/output are preserved under `outputs/recheck-20261117/`.

### V-044 - Offline resource-table regeneration and matched-workload checks

S-20261118-02, November 18, 2026. Hareeshwar's runtime/resource workstream, with Claude Code
assistance. New module `precision_benchmark/resource_summary.py` reads the retained P1-B bundle
without GPU, weights or raw text.

Checks performed by the module on every run: comparison.json -> run.json -> feasibility.json,
environment.json and precision-evidence.json SHA-256 chain; three distinct complete treatments;
identical example IDs, effective token counts and order across treatments; batch size 1; finite
positive durations; one GPU UUID and allocation; recomputed median and nearest-rank p95 exactly
equal to the values recorded natively. On the retained bundle all checks passed. Medians, p95s,
peak allocated memory and derived rates reproduce RES-004/V-043 (25.51/26.27/87.49 ms;
59.68/27.00/93.48 ms; 2482.78/1321.42/932.56 MiB; 31.6177/31.1950/11.1842 ex/s), as do the spike
maxima (FP16 493.0451 ms, INT8 264.0951 ms).

Seven new tests (`tests/test_resource_summary.py`) cover hand-computed synthetic quantiles,
rate, bands and memory; rate not equal to 1/median; tampered-hash, unmatched-workload,
recorded-median and different-device rejection; CLI output and output-directory preservation;
plus a regression against the retained bundle. Full suite: 118 tests ran, all passed (local Windows,
Python 3.13). Outputs are retained in `docs/evidence/p1b-resource-20261118/`; the figure was
visually inspected for overlap. Limits: this validates arithmetic and evidence consistency only. It
does not re-measure hardware or test the RES-006 hypotheses. Automated checks only; human
review pending.


### V-046 — November 28 Part 1 implementation and independent review

Local macOS/Python 3.13 checks: `python3 -m unittest discover -s tests -q` ran 158
tests: 157 passed, one optional requests-dependency test skipped. `bash -n
scripts/run_part1.sbatch` passed. Synthetic integration covers complete validation,
selection, freeze, all three Test-A treatments, report/paired intervals, protected Test-B,
partial failure preservation, rotated profiling and workflow failure handling.

An independent automated reviewer examined threshold/uncertainty, holdout controls and
measurement boundaries. Two P2 evidence-consistency findings were fixed: the embedded
freeze plan/selected candidate now binds to the declared plan/threshold, and profiling
aggregation reconstructs the registered seeded validation subset instead of only comparing
workers to one another. Tamper regressions pass. The reviewer rechecked both fixes and
ran 21 targeted tests successfully, with no remaining actionable finding in reviewed scope.
This is automated review, not an unperformed human contribution or native CUDA validation.
No real FP32 validation, selected numerical threshold, Test-A score, or repeated resource
measurement was produced. Existing pilot evidence is unchanged. GPU execution/access and
actual study registration/closeout remain pending; USAGE contains the runnable handoff.

### V-047 — Pinned input and access evidence recheck, November 30

Recomputed SHA-256 for the checked-in partition summary, base access manifest and
D-009 amendment. All three matched the registered digests. The amendment binds
both parent files and authorizes only eligible training and validation. Its
development role entries agree with the summary and base manifest on names,
source and population hashes, row counts and ordered-ID hashes. Both holdouts
retain pending release status.

Cross-checked the D-008 summary against the source provenance, source audit and
independent membership review. All split counts, class/group counts and reviewed
membership and order hashes agreed. The source audit records integer labels
0 (benign) and 1 (injection), zero blank prompts and zero conflicting-label
groups. The membership review accounts for all 43,425 rows, preserves all 71
duplicate test groups and reports zero cross-population exact-text groups.
All six pairwise intersections in the D-008 summary are zero. The
[v2 recheck](evidence/p1a-partition-guard-review-20261117.json) confirms unchanged
population, exclusion and access bytes from the independently reviewed construction.
The seven pinned tokenizer/configuration hashes in the
[authenticated receipt](evidence/p1a-authenticated-contract-20261117.json)
match the [native tokenizer record](evidence/p1a-native-tokenizer-summary-20261117.json).

Re-ran 40 tests across source auditing, partitioning, input access, tokenizer
auditing and holdout length controls using fixtures. All passed. This session
verified checked-in metadata bytes and reconciled retained audit results. Current
Explorer availability and raw source, population and tokenizer bytes still need
an authorized on-host check. The session accessed only administrative evidence
and fixtures. No protected row files, prompts, tokens or outcomes were opened
and no release changed. Exact-text hashing does not establish near-duplicate
separation or annotation accuracy. Prior external exposure remains unknown.


### V-048 - Pre-pull review and Part 1 release, evidence and runtime corrections

The isolated review of `4a858d4..2acfd82` verified Viraj's partition/access records,
actual local tokenizer assets and deterministic membership construction (43,425 rows,
all six exact-group intersections empty, 71 whole duplicate test groups). His 40 fixture
tests and the full 158-test incoming suite passed. Synthetic probes nonetheless accepted
a changed 0.99 threshold where validation had selected 0.8, a release without profiling,
contradictory logits/scores, failed native checks, and impossible memory records.

The corrected freeze checks the completed validation workflow and rederives its full
selection from the predictions. It also reconstructs the approved rotated profiling
trials, checks their devices and protocol boundaries, and binds a human review of the
same artifacts. Regressions cover self-consistent candidate edits, missing trials, failed
workflows, invalid reviewers, and relocation. Relative references retain the evidence
chain when copying the study. Automated checks do not supply either reviewer's decision.

Capture and reuse now check the pinned checkpoint/tokenizer, module and dtype evidence,
synthetic pooling results, score against two-logit FP32 softmax within 2e-7, execution
flags, memory bounds and effective schedule. Previously verified pilot artifacts for all
three treatments and their 384 logits pass. Hash-consistent negative fixtures fail.
Source identity checks accept LF and CRLF checkouts of the same package and reject an
actual code edit. Each worker records its raw source bytes' hashes separately.

Explorer reported a one-hour sharing maximum, an eight-hour GPU maximum, and login
Python 3.9.25. The corrected driver and instructions use the validated interpreter,
verified source archive and absolute paths. The launch logs preserve dependency, device
and test evidence outside the snapshot. Synthetic checks validate code and workflow
semantics. Actual A100 execution is registered under R-P1-C-20261130-01/02.

The final isolated Windows integration suite passed all 184 tests. It exercises a complete
synthetic 18-trial release chain, relocation and three-treatment Test-A analysis without a
native model. Bash syntax checks passed. A canonical Git export disables autocrlf during
archive creation to preserve source bytes when packaging on Windows. The two real
workflows must separately pass these checks in the approved Explorer environment.


### V-049 - Full validation score and threshold recheck

All 1,000 registered validation IDs, labels and text hashes matched the original source.
A separate automated calculation recomputed injection softmax from both logits and scored
all 1,002 predeclared threshold candidates against the reference labels. The maximum
softmax discrepancy was below 1e-7 and the macro-F1 maximum was unique. Resolved plan,
run, selection and workflow identities are in the [validation receipt](evidence/part1-20261130/validation.json).
The numerical results and review limits are in [the independent recheck](evidence/part1-20261130/validation-independent.json).
This verifies the validation selection for the joint review and does not release Test-A.


### V-050 - Completed repeated profiling and cross-platform evidence review

The verified archive for job 12268119 is identified in [the profile receipt](evidence/part1-20261130/profiling.json).
The Windows checkout opened the Linux-produced plan and revalidated all 18 native trial
manifests, their full source, precision, memory and timing evidence, and both completed
workflows. Reaggregation reproduced `resource.json`. A separate standard-library auditor
reconstructed the expected 128 validation IDs, rotation order, workload, effective shape
coverage and model/runtime evidence. It recomputed the continuous-window rates, medians,
nearest-rank p95s, memory peaks, by-length diagnostics and per-trial rate variation.
The [independent result](evidence/part1-20261130/profile-independent.json) passed 39,147
checks. The run produced 2,304 timed requests. Different allocation IDs and GPU UUIDs
for validation and profiling correspond to matching scientific execution characteristics.
All Test-A release checks still require the actual D-014 joint human review.


### V-052 - Frozen Test-A execution and independent verification

Job 12287348 completed with exit 0:0 in 50m02s on d3233. All three fresh processes
reported complete coverage of the 11,758 registered IDs. The same GPU, execution flags,
input token digest, pinned revisions and common full-precision threshold agree. The
native evidence retains 311 parameter tensors per treatment, 196 converted INT8 projections,
the floating classifier head and runtime synthetic pooling checks. The retrieved archive
hash and the dependencies used to reproduce it are in the [receipt](evidence/part1-20261201/test-a-receipt.json).

The [native auditor](evidence/part1-20261201/reviews/native-verification.json) verified
35,274 predictions and replayed the original analysis. Discrete values matched exactly;
roundoff across the two environments was at most 1.33e-15 in its scientific-field comparison.
The separate [arithmetic auditor](evidence/part1-20261201/reviews/quality-independent.json)
checked IDs, labels, group sizes, independent index-1 softmax, confusion, class metrics,
AUC with ties, Brier/ECE, all paired/truncation/error records, and the frozen 2,000
paired bootstrap draws. Statistical fields agreed within 1e-12 and maximum score
discrepancy against double-reference softmax was below 1e-7. Resampling retained the
11,657 exact-text groups across the two class strata. This checks saved evidence; it
cannot adjudicate reference labels, prior training contamination or deployment utility.

The offline analysis supplement regenerated the complete quality, resource and uncertainty
tables from the relocated review/freeze/workflow references. The paired-contrast and
reliability plots were visually inspected. Pre-existing pilot and development measurements
remain distinct and intact. The full local suite passed all 193 tests. These checks used
automated independent reviewers.


### V-071 — Portable offline verification fixes, December 6

At Shreyas's request, repaired the non-frozen final-check helper: explicit full-run
paths prevent smoke records shadowing real development cost runs; failures retain
diagnostics and return nonzero; missing expected outputs fail. Explicitly named
recomputed summary floats allow 1e-12 relative/absolute roundoff, while discrete fields,
primary Test-B files, bootstrap output and original frozen hashes remain exact. Part 1
quality CSVs are checked at their actual nested output paths.

[Receipt and environment](evidence/verification-maintenance-20261206/receipt.json),
[full replay output](evidence/verification-maintenance-20261206/replay.txt): **311 tests
passed, no skips** (eight new regressions); all **44 replay checks** passed with the
independent bootstrap included; all **127 report/deck numerical checks** passed. The
optional transport and plotting dependencies were installed only in a temporary local
venv. Earlier failure logs remain under ignored outputs/verification-fix-20261206.
Independent automated review of the final changes passed; no human signoff is claimed.
The freeze validator passed and Git comparison confirms no original package, scripts,
Part 1/Part 2 result evidence or frozen gate changed. No new GPU run, gate selection,
Test-B release, commit or push was performed in this maintenance task.

## V-072

**December 14, 2026 · Phase F · Technology and reproducibility audit**

Ran `python3 reproduce.py --output outputs/rubric-final-20261214` on macOS arm64 with
Python 3.13.3. The [portable receipt](evidence/technology-20261214/receipt.json) records
the full run, stage exits, log hashes, dependency file digest and frozen configuration.
The command exited 0 after a fresh package install and dependency check. All 321 tests
passed with zero skips. The synthetic report and plots were explicitly labeled, and
all 13 artifacts matched the hashes in the completion record.

All 44 replay checks passed, including the independent bootstrap. The replay log matched
the [prior verification output](evidence/verification-maintenance-20261206/replay.txt)
byte for byte. All 142 checks of the revised report and slide sources passed, with
output identical to the [stored claims log](evidence/final-check-20261205/claims-output.txt).
No tolerance, frozen configuration, deployed gate, result or scientific implementation
changed. The pre-run and post-run protected file hashes agreed.

The first focused test run exposed unresolved temporary-directory aliases on macOS.
Resolving the temporary fixture roots fixed the test setup without relaxing the output
guard. Tests cover a modified report copy, skipped cases, failed stages and existing
outputs. The validation wrapper passed Bash syntax checks and three tests with stub
measurements and analysis. Independent automated review covered the orchestration and
release boundary. No human signoff is implied. No native GPU job, new held-out release,
Python 3.12 run or hosted CI execution was performed.
