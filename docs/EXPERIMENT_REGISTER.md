# Experiment register

This register is the index of planned and executed experiments and administrative audit runs.
The administrative audits, training pilot, FP32 validation, repeated validation profiling
and frozen Test-A benchmark have completed. The learned-gate experiments remain future work.
Each entry links the machine-readable run manifest and raw outputs described in
[ARCHITECTURE.md](ARCHITECTURE.md), rather than copying prediction tables or prompts here.
The [research protocol](RESEARCH_PROTOCOL.md) governs run comparability;
[EXTENSION.md](EXTENSION.md) supplies routing-specific measurement requirements.

## Run identity and states

A run ID has the form `R-[phase]-[date]-[sequence]`. This is a naming pattern, not an
existing experiment. A rerun receives a new ID and a relationship to its predecessor;
completed artifacts are retained instead of overwritten.

| State | Meaning |
|---|---|
| `planned` | Question, inputs and intended procedure are registered; execution has not begun. |
| `running` | Execution has begun and its current job/process can be identified. |
| `failed` | A recorded error prevented the intended experiment from completing. |
| `incomplete` | Some expected outputs or required validation are missing, even if the process exited normally. |
| `complete` | Expected coverage, output integrity and the run's required checks are established. |
| `invalidated` | A later identified defect withdraws the run's previously accepted validity; retain the cause, affected conclusions and recovery or replacement reference. |
| `excluded` | Retained evidence is not eligible for a specified comparison; the reason and impact are explicit. |
| `superseded` | A later identified run replaces this run for a stated use; its history remains available. |

## Run index

| Run ID | Phase / question | Input membership ID | Treatment / policy | Protocol / decision IDs | State | Manifest / output integrity | Owner / reviewer |
|---|---|---|---|---|---|---|---|
| R-P1-A-20261117-01 | P1-A / source schema, duplicate and overlap audit | ASSET-001 official splits | Administrative processing; no classifier | RESEARCH_PROTOCOL section 3 | complete for bounded audit; no phase closeout | audit-v3 provenance; V-008 | Local automated execution/independent review; human signoff pending |
| R-P1-A-20261117-02 | P1-A / selected checkpoint metadata and labels | ASSET-002 | Public source retrieval; no weights | RESEARCH_PROTOCOL section 1 | incomplete for full asset/label audit | model/summary.json; V-009 | Local automated execution/review; authorized access pending |
| R-P1-A-20261117-03 | P1-A / authenticated pinned configuration contract | ASSET-002 | Approved browser retrieval; no weights | RESEARCH_PROTOCOL section 1 | incomplete; config retained, tokenizer pending | model-browser/retrieval.json; V-012 | Automated execution/artifact review; runtime checks pending |
| R-P1-A-20261117-04 | P1-A / authenticated contract | ASSET-002 | Pinned files/header only | RESEARCH_PROTOCOL section 1 | complete within source/header scope | V-022; model-auth/manifest.json | Independent automated review; runtime pending |
| R-P1-A-20261117-05 | P1-A / D-008 construction | ASSET-001 text-free IDs | Eligibility/A-B administrative | D-008 | complete review-ready construction | V-018?V-021; partitions-v2/summary.json | Independent automated review; human release pending |
| R-P1-A-20261117-06 | P1-A / development input contract | SPLIT-001/002 under D-009 | Raw-to-identity preflight only | D-008/D-009 | complete bounded preflight | V-026/V-027; input-preflight/execution.json | Independent automated review |
| R-P1-A-20261117-07 | P1-A / native development tokenizer | SPLIT-001/002 | CPU configuration/length audit | D-009/D-010 | complete; failures preserved | V-031 through V-035 | Independent native-output review |
| R-P1-A-20261117-08 | P1-A / official-test length administration | ASSET-001 official test | Aggregate original lengths only | D-011 | complete | V-036 through V-038 | Independent aggregate review |

### R-P1-A-20261117-01 — Administrative PromptShield audit

- **Purpose/input/expected output:** Before final inference, establish pinned official schema, class support, duplicates/conflicts, source identities and development-overlap projections. All official splits are eligible only for administrative computation; no model performance is computed or inspected.
- **Execution:** Windows / Python 3.11.9, standard library, no GPU. `precision_benchmark.data_audit` at source hash in V-008; pinned source and all paths/hashes in ASSET-001 and its retained provenance. Actual invocation/history is `outputs/asset-audit-20261117/dataset/execution.json`.
- **State/output:** Complete administrative audit-v3, no active job. All 43,425 intended rows covered; source bytes and all identity/output hashes verified. Original audit-v1/v2 retained; V-007's reusable-cache defect was repaired and V-008 revalidated the final version without changing input data.
- **Evidence/exposure:** V-006–V-008, EXP-002. Full class/group/length summaries, stable text-free identities, empty exclusion list and projected train/validation outputs retained. RESULTS RES-001 scopes the finding. No A/B assignment, eligibility freeze, token-length study, inference result or P1-A completion is implied.
- **Next:** Resolve model access/labels and prior team exposure; review allocation and final eligibility under Q-001–Q-004/Q-013.

### R-P1-A-20261117-02 — Model metadata and access audit

- **Purpose/input:** Establish exact selected-model/tokenizer identity and configuration evidence without weights or performance inspection. Pinned public metadata acquisition completed; required private configuration remained unavailable.
- **Execution/output:** Windows / Python 3.11.9, `python -m precision_benchmark.model_audit --output outputs/asset-audit-20261117/model`; source hash and eight HTTP response hashes in `summary.json`, mirrored in `docs/evidence/p1a-model-metadata-20261117.json`.
- **Incomplete condition:** Four gated requests returned HTTP 401. Script completion/exit zero means the public access audit ran; it does not establish the requested labels/head/tokenizer contract. No process is still running, and there is no checkpoint to resume.
- **Validation/continuation:** V-009, ASSET-002 and Q-012. Obtain authorized access, retrieve pinned configurations in a new artifact location, then verify full model-label semantics. Keep failed responses; do not overwrite them or infer class orientation.

## Run record template

### R-P1-A-20261117-07 - Original native tokenizer/configuration plan (completed below)

- **Phase/purpose:** P1-A; verify actual local-file tokenizer/config behavior and development token lengths before choosing pilot preprocessing. No classifier, weights, GPU or test performance.
- **Inputs:** D-009/SPLIT-001/002 training and validation only; pinned ASSET-002 seven-file tokenizer/config bundle. Stage manifest binds 50 files (34,894,817 uncompressed bytes); packaged archive 8,415,316 bytes, SHA-256 `75a505f56cda4381c346e6cf97291a3604b67d258b4486e085ecab9585da71c8`. Credentials, weight payloads and official-test source/membership files are excluded.
- **Candidate environment/budget:** Existing Explorer SSH/transfer profiles verified read-only; account `cs5130.202710`, courses partition, one task/two CPUs, 8 GiB, 20-minute maximum, zero GPUs. Python module 3.13.5 is available; isolated environment will use pinned audit dependencies. Scheduler test-only validation succeeded and created no job; no native execution has occurred.
- **Prepared implementation/checks:** Final local stage-03 supersedes two retained packaging attempts; V-029/V-030 record an optimization-sensitive verifier and its repair. `precision_benchmark.tokenizer_audit`, `scripts/tokenizer_audit.sbatch`, and staging verifier. 76 combined local tests passed; native calls were mocked. Independent source/arithmetic/boundary review passed. Local preparation/evidence is under `outputs/runtime-20261117/`.
- **Expected output/completion:** Complete expected-ID coverage for both development roles, synthetic padding/special-token/truncation checks, explicit untruncated lengths and 512/1024/2048 candidate-cap diagnostics, resolved configuration/library/source identities, retained logs/hashes and independent result review. Real prompts/tokens are not exported; exact synthetic vectors are labeled invented. A successful submission or process exit alone is not completion.
- **State when planned (superseded by completion follow-up):** Explicit alternate-execution-route approval requested after Windows denied the local native library. No remote files staged and no actual job ID. Candidate run root is `/scratch/chavan.yas/precision-aware-inference/tokenizer-audit-20261117-01`; create it only after approval and preserve any existing directory instead of overwriting it.
- **Scientific limits:** No study cap, model-pooling adapter, threshold, inference precision treatment or phase closeout is selected here. Model batching equivalence and GPU compatibility remain later checks. Windows protections remain unchanged.

### R-[phase]-[date]-[sequence] — [question]

- **Owner / date / phase:** [actual values]
- **Purpose and prior hypothesis:** [question and expected mechanism, not a promised result]
- **Experiment type:** [pilot / quality evaluation / measured system profile / offline policy replay / other justified analysis]
- **State and last transition:** [state, time and evidence for the transition]
- **Prerequisites:** [phase gate, protocol freeze and exposure eligibility references]
- **Input identity:** [asset/split records, ordered row-ID hash, labels and exclusions]
- **Model/tokenizer identity:** [asset records and immutable configuration references]
- **Treatment or policy:** [precision/quantization configuration, preprocessing and batch schedule;
  for routing, low/high pair, feature pipeline, fitted gate and operating-point artifacts]
- **Machine-readable manifest:** [location, integrity hash and schema/version]
- **Code/configuration identity when implemented:** [version/commit, uncommitted working-state description and hashes]
- **Execution conditions:** [environment reference, software versions, device/allocation and timing/memory scope]
- **Reproduction and job tracking:** [actual invocation or job-script reference, scheduler/job ID,
  resource allocation, logs, output location and checkpoint/resume procedure]
- **Measurement plan:** [selected metrics, repetitions/resampling, seed, scope and governing decision]
- **Outputs and integrity:** [prediction, timing, manifest and other artifact references/hashes]
- **Coverage and failures:** [expected versus observed IDs, omissions, duplicates, nonfinite values,
  failure reason and diagnostic artifacts]
- **Validation links:** [V-records and any remaining conditions for complete status]
- **Result links:** [RES-records derived from this run]
- **Exposure record:** [revealed information, audience and date; DATA_REGISTRY reference]
- **Relationships:** [matched baselines, candidates, reruns, superseded records and affected conclusions]
- **Exclusion or supersession rationale:** [specified use, reason, uncertainty/claim impact and replacement ID]
- **Next action:** [analysis, diagnosis, justified rerun or closeout]

Interrupted execution is recorded as `incomplete`, with its actual job state and recovery
details. Failed, invalidated and excluded runs remain part of the record. Their status and
diagnostic value are separate from whether their outputs qualify for aggregate conclusions.

### R-P1-A-20261117-03 — Resumed authenticated configuration audit

- **Purpose/phase:** P1-A, verify selected pinned configuration/tokenizer access and declared contract without weights, inference or data-performance inspection. Completion requires retained configurations/tokenizer evidence with validated identities and explicit remaining runtime checks.
- **Conditions/input:** Windows/Python 3.11.9 for local file checks; authorized signed-in Chrome for the exact ASSET-002 revision. No training/validation/test inputs used in retrieval.
- **State/output:** Incomplete. Model config retained and hashed in `outputs/resume-20261117/model-browser/`; receipt in V-012. Tokenizer retrieval attempted but no completed file located. No process to monitor or weight checkpoint to resume.
- **Failure/recovery:** Initial requested save destination was empty; actual download recovered from default Downloads and copied byte-for-byte. Browser automation subsequently stopped on current-URL confidence; no attempt was made to bypass the stop. Local credentials remain absent.
- **Checks/exposure:** V-012 / EXP-003. Config's label orientation is established as a declaration; actual head/pooling/score and treatment execution remain unverified. V-013 is software preparation only and was not used for real authenticated retrieval.
- **Next:** Retain pinned tokenizer assets through authorized browser or local credential path, compare source identity/hashes, then complete the configuration contract. Keep R-P1-A-20261117-02 and its unauthenticated failures intact.

### R-P1-A-20261117-04 — Pinned model/tokenizer contract audit

- **Purpose/data role:** P1-A administrative asset verification only; establish declared labels, actual tensor header and full tokenizer source identity without prompts, tensor payloads or performance.
- **Conditions/execution:** Windows/Python 3.11.9; source audit Transformers 4.57.1; Hub 0.36.2/requests 2.34.2 for authenticated retrieval. Exact invocation/source hash is `outputs/contract-20261117/retrieval-execution.json`; installed package inventory and policy failures are V-017. Browser attempts and failed responses remain preserved.
- **State:** Complete for the bounded source/header audit, V-015/V-016/V-022. All seven intended files verified, header ranges complete, independent review passed. No running process/checkpoint. No tokenizer encoding or classifier execution is claimed; that dependent task remains blocked by Q-015 and pending design/review checks.
- **Artifacts/exposure:** `outputs/contract-20261117/model-auth/`, library evidence and safe compact records linked in ASSET-002; EXP-004. Credentials remain outside the repository. The full checkpoint checksum has not been independently computed.
- **Next:** Use an approved executable runtime for token lengths, explicit wrapper/input behavior and pooling checks before the proposed pilot.

### R-P1-A-20261117-05 — Approved eligibility and A/B construction

- **Purpose/data role:** Implement D-008 from the retained identity/provenance/receipt hashes; administrative IDs/reference labels only, no model outputs or raw prompt display.
- **State:** Complete for review-ready construction and automated isolation checks. Initial `partitions/` retained; corrected current `partitions-v2/` has identical population/exclusion/access bytes. V-018–V-021 distinguish initial checks, independent actual-membership review, alternate-revision failure and correction. Human scientific review/release remain pending.
- **Conditions/output:** Python 3.11.9 / Windows, standard library; exact commands/environment/source hashes in each directory's `execution.json`. SPLIT-001–004 and compact summary retain all population/file/ordered hashes. All intended source IDs are accounted for; no active job or checkpoint.
- **Exposure/limits:** EXP-004. Exact isolation and class support do not establish unseen external history, near-duplicate independence, statistical power or P1-A completion. No test-performance allocation choice was made after observing results.

### R-P1-A-20261117-06 - Approved development input preflight

- **Purpose/phase:** P1-A input-contract verification and inference component preparation; bind actual development text to the selected identities without model execution.
- **Inputs/authority:** SPLIT-001/002, pinned ASSET-001 source bytes, D-008 construction and explicit D-009 development-access amendment. Only training/validation; no held-out source or outputs.
- **Conditions/execution:** System Python 3.11.9 on Windows, standard library. Exact two CLI commands, source hashes and 66-test run are in `outputs/continuation-20261117/input-preflight/execution.json`.
- **State/output:** Complete bounded input preflight for 18,909 training and 1,000 validation rows. Text-free exports/preflight JSON retained in `training/` and `validation/`; raw text kept verbatim in internal records only. No active job/checkpoint.
- **Checks/limits:** V-026/V-027, EXP-005. Teammate attestations are not a prerequisite under D-009. Token lengths, tokenizer/pooling execution, precision treatment and model quality/resource outcomes remain unverified; Test-A/Test-B freezes unchanged.

### R-P1-A-20261117-07 execution and completion follow-up

D-010 approved the reviewed CPU route. Private scratch roots `tokenizer-audit-20261117-01`
through `-04` preserve all attempts. Jobs11954782/11954830 failed during initialization,
before setup; job 11954889 installed the environment then failed a proxy mock-test gate.
V-031 through V-033 record causes, repairs and compatibility. Fresh job 11955247 reused the
complete environment, requested two CPUs/8 GiB with an 11-minute limit, and completed with exit 0:0
in 45 seconds on c0584. All 76 tests and native synthetic/development checks passed. Combined
allocated elapsed across attempts was 523 seconds; no GPU was requested.

**Current state: complete for native development tokenization.** Local retained outputs,
logs, package locks and environment-reuse receipt are under
`outputs/runtime-20261117/attempt-04/`; prior setup is in `attempt-03/`. Execution-01 through
-04, stage receipts and `retrieval-receipt.json` retain identities and histories. V-035
independently verified full intended coverage and aggregates before RES-003. No active job
remains. Model inference, selected preprocessing cap and official-test token lengths are
not completed by this run.

### R-P1-A-20261117-08 - Prepared aggregate official-test token-length audit

- **Purpose:** Complete the remaining all-source length administration required by the protocol. Fixed pinned official test only, untruncated/unpadded tokenizer call; no classifier, cap comparison, A/B breakdown or development selection.
- **Prepared output:** Total length summary plus sparse total length histogram for independent reconstruction, source/support/runtime hashes and a completion manifest. No row IDs/hashes, prompts or token vectors exported. Existing inference/development test-role guards are unchanged.
- **Candidate execution:** Two CPUs, 8 GiB, five-minute maximum on Explorer courses allocation; reuse the verified environment and existing tokenizer assets without installation. Local code/mock checks pass; separate reviewed package in `outputs/holdout-prep-20261117/` contains the pinned test source and no weights/credentials.
- **State when planned (superseded by completion follow-up):** Additional data-scope approval requested because D-010 explicitly excluded official test. No remote transfer, actual native test processing or submitted job. Completion requires complete 23,516-row support, source/runtime identity checks, internally consistent aggregate histogram/statistics and independent review. Do not claim phase completion from preparation.

### R-P1-A-20261117-08 execution and completion follow-up

D-011 separately authorized the reviewed administrative scope. The 6.4 MB package was
transferred and all member/hash checks passed before actual job 11956265 submission.
Private run root: `/scratch/chavan.yas/precision-aware-inference/holdout-length-audit-20261117-01`.
The job reused the existing environment and tokenizer assets, requested two CPUs/8 GiB/
five minutes, and completed with exit 0:0 in 25 seconds on c0617. The remote suite passed 85 tests.

**Current state: complete within aggregate-only administrative scope.** All 23,516 expected
rows and source class support are accounted for. V-038 independently reconstructs total
statistics from the histogram and verifies all identity/runtime/scope bindings. Local
outputs/logs are `outputs/holdout-prep-20261117/attempt-01/`; execution/retrieval receipts
and reviews are retained beside them. No active job remains. No model performance was
released, no cap selected, and no Test-A/Test-B membership or inference guard changed.

### R-P1-B-20261117-01 - Progress-report inference pilot (preparing)

D-012 authorizes the concrete 128-example eligible-training three-treatment pilot. Purpose:
verify actual checkpoint loading, scoring, pooling and precision handling, then supply
saved predictions and preliminary comparison for the progress report. Same inputs and
runtime, cap 1024/unpadded batch 1/provisional threshold 0.5; no test performance. Exact pilot
membership is being built before inference. Full checkpoint retrieval completed at
`outputs/pilot-20261117/checkpoint-01/`: 1,192,138,968 bytes, SHA256
`19701022d11e38d39bd77aed7263d2e9ce3a45ae29305248ef3de585f947511c`, matching the
previously pinned LFS identity. Receipt preserves safe source/revision facts only; existing
Hub credentials remained outside the repository. CPU environment preparation and GPU
execution are not yet submitted. This planned record will gain actual job IDs and outcomes;
submission alone will not establish completion.

CPU setup job **11959175** was submitted to Explorer/courses from the hash-verified fresh
`/scratch/chavan.yas/precision-aware-inference/pilot-env-20261117-01` directory. Two CPUs,
16 GiB,20 minute maximum; separate CUDA environment, no model/data/GPU in the setup job.
Exact setup inputs are retained at `outputs/pilot-20261117/setup-stage-01/`.
A100 `sbatch --test-only` estimated November19; this was a scheduler preflight, not a
submitted GPU job. Other documented LLM.int8-compatible devices are being checked within
the same pilot scope/budget. No prediction exists at this checkpoint.

Preparation completed as job 11959175, exit 0:0 in 10m24s on c0584. Package import check
matches the declared Torch 2.9.1+cu126/Transformers 4.57.1/tokenizers 0.22.2/bitsandbytes 0.48.2/
accelerate 1.11.0; pipcheck succeeds. Full logs/install reports/lock are retained locally in
`outputs/pilot-20261117/environment-01/setup-evidence/` (raw provider/proxy logs remain
ignored). The completed old audit environment is unchanged.

Reviewed code passed 107 local tests. Stage01 was preserved when a small fixed-message
failure diagnostic was improved before execution; stage 02 contains the final reviewed
snapshot. Its130082-byte archive SHA256
`eda1261b459b25390bbe562e7e9155aebc8946cc038460f8246386f8e6c778b4` and all 50members/411256 bytes
were verified locally and after safe extraction to `pilot-run-20261117-01/project` on
Explorer. It contains code/syntheticfixtures/text-free pilot only and references previously
verified training/tokenizer/checkpoint files. The sharing partition's L40S preflight offers
an available compatibledevice; choosing it is an availability/runtime choice before any
model results, with all three treatments on one GPU and the same 20 min bound. Earlier A100/T4/
H200 scheduler test-only estimates created no GPU jobs. Native correctness is still pending.

After independent actual membership reconstruction and final source review, GPU job
**11959388** was submitted from the verified stage 02 package: sharing/L40S,one GPU,
4 CPUs,32 GiB,20 min maximum, sequential FP32/FP16/INT8 fresh processes. Native results are
pending; monitor11959388 and retain parent `pilot-11959388.out/.err` plus project/run-output.

### R-P1-B-20261117-01 completion and retained results

GPU job 11959388 completed with exit 0:0 in 11m59s on d4046, one NVIDIA L40S, within the
20-minute limit. All three modes produced128/128 finite predictions and passed native
synthetic/scoring/precision checks. There was one submitted GPU attempt and no failed or
omitted example. Environment setup 11959175 completed separately; no job remains active.
V-041 independently reviews native evidence, and V-042 independently reconstructs the
analysis. RES-004 reports observed quality/resource limitations without assuming benefits.

Local original retrieval is `outputs/pilot-20261117/attempt-01/`; preparation, both stages,
setup reports, full checkpoint, source hashes and reviews remain beside it. The durable
team bundle is [docs/evidence/p1b-pilot-20261117](evidence/p1b-pilot-20261117/comparison.json):
complete text-free predictions, manifests, native evidence, raw feasibility samples,
reproducible offline analysis, package provenance and exact executed source archive.
Raw data, weights, credentials and private installation/proxy logs are excluded from Git.

The original evaluator and offline `pilot_compare` command both completed reanalysis.
Final local software suite 111 passed; the job's exact executed source suite had 107 passes
before the four offline-only assembly checks were added. No inference implementation or
metric formula changed after execution. P1-B is closed for the verified batch-one pilot;
P1-C decisions/main freeze and protected evaluations remain future work.


## R-P1-C-20261130-01 and -02 - D-014 validation and profiling

**Planned.** Yash approved both stages after publication of the review fixes. Stage 01
collects all 1,000 eligible validation predictions in FP32 and computes the D-013
threshold candidates and ties. Stage 02 profiles the deterministic 128-example validation
subset on matched A100 hardware. It retains all 18 fresh-process trials, per-request raw
timings, continuous serial throughput, post-warmup memory, environment and source records.
Validation and profiling use at most 30 and 60 allocated GPU minutes respectively per
initial request. The total approved ceiling across Part 1 is 3.5 GPU-hours. Recovery must
account for elapsed allocations. Submit from an exported, verified source snapshot and
use fresh outputs for every attempt. Completion requires the two checked workflow manifests
and independent regeneration from their underlying evidence. Record job IDs on submission.
Human review and the subsequent release decision are separate steps.


**Submission follow-up.** Commit `5f393bd77c113d553bb356ec06a2d6d36ca7a048` reached
origin/main before plan creation. The exported source archive SHA-256 is
`f15f31d88eebbe5c310c8ba4178ec26baf8b34d4aa519d20c7403e73d6bfdd9a`.
Private Explorer root: `/scratch/chavan.yas/precision-aware-inference/part1-20261130-01`.
Validation job `12268118` and profiling job `12268119` were submitted to `sharing,gpu`
for one A100 each and started on `d3233`. The root contains `code/`, `study/plan/`,
`study/validation/`, `study/profile/`, job launch records and `logs/`. Completion and
release remain subject to artifact checks. No Test-A job was submitted.


**Validation complete.** Job 12268118 completed, exit 0:0, in 3m26s on d3233 (NVIDIA
A100 80GB PCIe). The verified archive has SHA-256
`fa11e98615ee0229786e7dbeb16d648e185854fe22cf0f532a46078d67a2d7da` and can be
retrieved directly from [the team evidence directory](evidence/part1-20261130/README.md).
All 1,000 rows were scored. RES-007 records the selection result. Profiling and the joint
release review were pending at this validation milestone.


**Profiling complete.** Job 12268119 completed with exit 0:0 in 15m31s on d3233 and
retained all 18 trials. V-050 reproduced the profile from the underlying raw samples.
Validation and profiling used 18m57s of single-GPU allocation in total. Both archives,
workflow hashes, logs, result tables and review instructions are in the
[team review packet](evidence/part1-20261130/README.md). The profile archive SHA-256
is `bcf59d4ca68b117c07c1c94ddcb302884a4f74ef1606e9d0f610b5c11ece06af`.
An initial archive-collection command failed from shell quoting before reading the
outputs. The transfer host lacked Slurm accounting, so successful collection used the
login host with the transfer host used for download. The original completed outputs
remain intact. No worker rerun was needed. Neither a real freeze nor a Test-A job has
been created at this checkpoint.


## R-P1-D-20261201-01 - Frozen Test-A benchmark

Yash relayed Shreyas's approval on December 1 and instructed execution against the
unchanged D-014 review packet. The freeze (SHA-256
`4c4fc2d14186361066b603dc664efbb18e82ea2b647b30fe875cd84bc7d866df`) binds the exact
joint-review record, plan, completed validation and profiling. Both local and remote
release verification selected 0.011848179623484612 before access to Test-A. Under a
one-hour sharing allocation matched to the original A100 node d3233, job 12287348 runs
11,758 Test-A rows in each of FP32, FP16 and INT8, then assembles the paired analysis.
The source snapshot is 5f393bd, the budget and settings are D-014, and the study root
is `/scratch/chavan.yas/precision-aware-inference/part1-20261130-01/study`. Raw outputs
are in `test-a/`, and launch/scheduler logs are preserved with the study. Submission
and subsequent exposure are recorded separately from verified completion.


**Completion.** Explorer job 12287348 completed on d3233, exit 0:0, in 50m02s (4 CPUs,
32 GiB host RAM, one NVIDIA A100 80GB PCIe). It produced 35,274 predictions, all three
complete run manifests, 2,000 valid draws per comparison/metric and the analysis report.
Together with 3m26s validation and 15m31s profiling this used 1h08m59s of single-GPU
allocation. Collection initially referenced a nonexistent directory for an early FP16
copy; the corrected transfer succeeded, and the final independently hashed archive covers
all three original outputs. No native retry or scientific setting change occurred.
The [Test-A receipt](evidence/part1-20261201/test-a-receipt.json) binds the native/archive
hashes. RES-009, V-052 and the P1-D/P1-E closeouts record interpretation and reuse.


## R-P2-A-20261203-01 - Latency diagnostic for the three precision treatments

**Phase and purpose.** P2-A, under D-015. Establish why the INT8 forward pass is slow and
how latency scales with batch size and sequence length, before any Part 2 pair is chosen.
Verification purpose, no hypothesis test.

**Data role.** No dataset row for the main measurements: inputs are token windows from a
fixed benign passage embedded in `scripts/diagnose_latency.py`. The optional replicate
reuses the registered 128-example validation profile subset for timing only; no score,
logit, label or prediction is retained (EXP-012).

**Conditions.** Node d3233, one NVIDIA A100 80GB PCIe, 4 CPUs (Intel Xeon Gold 5418Y),
32 GiB; Python 3.13.5, torch 2.9.1+cu126, transformers 4.57.1, bitsandbytes 0.48.2;
thread settings as `run_part1.sbatch`. FP32, FP16 and INT8 are built by the unchanged
Part 1 runner. Diagnostic-only variants: INT8 with outlier threshold 0, 4-bit NF4, FP16
with SDPA attention. One fresh process per variant.

**Executions.**

| Job | What ran | Source commit | State |
|---|---|---|---|
| 12368488 | Smoke test of every code path, six variants | `31aa2fa` | Completed, exit 0:0, 2m54s |
| 12373822 | Run 01: full grid and batch-one detail for six variants, then a second round (INT8, FP16, FP32, batch one and validation replicate only) | `7b89092` | Completed, exit 0:0, 21m58s |
| 12374805 | Run 02: the same sequence with the operator profiler as the last phase of each process | `8161dd7` | Completed, exit 0:0, 21m25s |

Explorer root: `/scratch/chavan.yas/precision-aware-inference/part2-diag-20261203-02`
(smoke: `part2-diag-20261203-01`). Retained evidence:
[raw records](evidence/part2-20261203/latency/run-01/) and
[summary](evidence/part2-20261203/latency/summary-01/); run 02 in
[run-02](evidence/part2-20261203/latency/run-02/) and
[summary-02](evidence/part2-20261203/latency/summary-02/) (Explorer root
`part2-diag-20261203-03`). Results: RES-010, RES-011. Checks: V-055, V-060.

**Failure recorded.** Run 01 placed the operator profiler before two timing phases. The
before/after measurement built into the script showed a 15 to 17% slowdown for the rest
of each process. The affected phases are excluded and the script was changed to profile
last (`8161dd7`). No expected value or tolerance was altered.


## R-P2-A-20261203-02 - Paired development scores for the benefit characterization

**Phase and purpose.** P2-A, under D-015. Collect FP32, FP16 and INT8 scores for the same
development examples, so that recoverable errors, harmful reruns and oracle headroom can
be counted for each candidate pair (EXTENSION section 3). Verification and description;
no hypothesis test and no threshold applied during collection.

**Data role.** All 1,000 eligible validation rows and all 18,909 eligible training rows,
through the guarded development loader (EXP-012). No held-out data.

**Conditions.** Node d3233, one NVIDIA A100 80GB PCIe, 4 CPUs, 32 GiB; the unchanged
Part 1 runner, preprocessing and environment; unpadded batch one; one fresh process per
role and treatment. `scripts/collect_development_scores.py` at source commit `9edc16e`.

**Executions.**

| Job | What ran | State |
|---|---|---|
| 12373856 | Smoke test: first rows of each role and treatment | Completed, exit 0:0, 5m10s |
| 12374405 | FP32 and FP16: validation, then training | Completed, exit 0:0, 26m08s |
| 12374728 | INT8: validation, then training | Completed, exit 0:0, 38m28s |

Explorer root: `/scratch/chavan.yas/precision-aware-inference/part2-dev-20261203-01`
(`full-01` holds one folder per role and treatment). Retained evidence:
[score archive, receipt and analyses](evidence/part2-20261203/development/). Results:
RES-013. Checks: V-057.

**Failure recorded.** The first automatic download ran before the INT8 job had finished,
because a dropped connection was read as an empty queue. The partial archive was deleted
before any analysis (V-057).


## R-P2-A-20261203-03 - CPU INT8 feasibility probe

**Phase and purpose.** P2-A, under D-015. Exploratory: is there a setting where an INT8
version of this checkpoint is genuinely faster than floating point, and how far do its
scores move? This informs a scope decision (Q-017). It is not a study treatment.

**Data role.** Fixed benign passage for timing; 512 eligible training rows, chosen by the
hash seed `cpu-probe:20261203`, for score comparison (EXP-013). No validation or held-out
data.

**Conditions.** Node d3204, 8 CPUs (Intel Xeon Platinum 8468, AVX512-VNNI), 32 GiB, no
GPU; torch 2.9.1 `x86` quantized engine; FP32 on CPU and two PyTorch dynamic INT8
variants (per-tensor and per-channel weights) of the same 196 projections.

**Executions.** Job 12374052 (smoke, 1m24s) and job 12374161 (full, 6m18s), both exit
0:0, source commit `dc3bd51`. Explorer root:
`/scratch/chavan.yas/precision-aware-inference/part2-cpu-20261203-01`. Retained evidence:
[probe record and summary](evidence/part2-20261203/cpu-probe/). Result: RES-014.
Check: V-058.


## R-P2-A-20261203-04 - Follow-up checks on the INT8 mechanism

**Phase and purpose.** P2-A, under D-015. Settle the points the independent review
(V-059) left open in RES-010 and RES-011: separate outlier detection from outlier
handling, time the outlier multiply directly, test batch dependence of INT8 scores at a
fixed batch size, count outlier activity on real requests, and check sensitivity to the
cuBLAS workspace setting and to node load. Verification purpose.

**Data role.** Fixed benign passage for timing. Eligible validation rows for two checks
(EXP-012): requests cut to their last 64 tokens for the composition test, and the 128
profiling requests for outlier counts. Only aggregate statistics are retained.

**Conditions.** Same allocation shape and thread settings as R-P2-A-20261203-01.
Variants, one fresh process each: FP16, INT8, INT8 with the outlier threshold at 0, and
INT8 with a threshold no activation reaches (detection still runs). INT8 is repeated
without `CUBLAS_WORKSPACE_CONFIG`, and INT8 and FP16 are repeated at the end as a drift
check. `scripts/diagnose_int8_mechanism.py` at source commit `f4764da`.

**Executions.**

| Job | What ran | Source commit | State |
|---|---|---|---|
| 12376418 | Smoke test of every code path, five processes | `f4764da` | Completed, exit 0:0, 4m20s |
| 12377205 | Full run, first submission | `f4764da` | Cancelled while pending and replaced, because the smoke run showed INT8 faster without the cuBLAS workspace setting and the run was extended to test FP16 and FP32 too |
| 12379531 | Full run, ten processes: FP16, INT8, detection-only INT8, threshold-0 INT8, FP32, each floating-point and INT8 treatment without the cuBLAS workspace setting, and INT8 and FP16 repeats | `b9eabf9` | Completed, exit 0:0, 13m20s |

Explorer roots: `/scratch/chavan.yas/precision-aware-inference/part2-mech-20261203-01`
(smoke) and `part2-mech-20261203-02` (full). Retained evidence:
[raw records](evidence/part2-20261203/latency/mechanism-01/) and
[summary](evidence/part2-20261203/latency/mechanism-summary-01/). Results: follow-up
paragraphs of RES-010 and RES-011, and RES-015. Checks: V-060.

**Compute used by this session through December 4, 00:07.** A100 time on node d3233:
3h00m05s across 13 jobs (12368488, 12373822, 12373856, 12374405, 12374728, 12374805,
12376418, 12379531, 12387477, 12387478, 12387681, 12388061, 12388267). CPU-only time on
node d3204: 7m42s on 8 CPUs (12374052, 12374161). Scheduler accounting:
[slurm-accounting.txt](evidence/part2-20261203/slurm-accounting.txt).


## R-P2-A-20261203-06 - TF32 sensitivity of the FP32 cost baseline

**Phase and purpose.** P2-A, under D-015 and D-016. The design review (Q-017, condition 7)
asked whether FP32 with TF32 enabled would remove the regime in which INT8 is cheaper
than FP32. Verification purpose; the study baseline stays strict FP32.

**Data role.** None: the fixed benign passage only.

**Conditions and execution.** Same allocation and thread settings as
R-P2-A-20261203-01. `scripts/diagnose_latency.py` full mode for the diagnostic variant
`fp32-tf32` and for strict `fp32`, one fresh process each, source commit `04a186a`. Job
12387681, completed, exit 0:0, 4m37s. Explorer root:
`/scratch/chavan.yas/precision-aware-inference/part2-diag-20261203-04`. Retained
evidence: [raw records](evidence/part2-20261203/latency/tf32-01/). Result: RES-016.
Check: V-061.


## R-P2-A-20261203-07 - Layer-level INT8 scaling sweep for the larger-model projection

**Phase and purpose.** P2-A, under D-016 item 9. Measure how one LLM.int8 linear layer
compares with FP16 and FP32 as the model dimension grows, so the projection in the report
rests on measured components. Verification purpose.

**Data role.** None: synthetic weights and activations only. No checkpoint, tokenizer or
dataset row is read.

**Conditions and execution.** Same allocation and thread settings as
R-P2-A-20261203-01; `scripts/project_int8_scaling.py`, one process with the Part 1 cuBLAS
workspace setting and one without, source commit `04a186a`. Job 12387477 (smoke,
completed, 47s) and job 12387478 (full, completed, exit 0:0, 3m28s). Explorer root:
`/scratch/chavan.yas/precision-aware-inference/part2-scale-20261203-01`. Retained
evidence: [raw records](evidence/part2-20261203/latency/scaling-01/) and
[summaries](evidence/part2-20261203/latency/scaling-summary-01/). Result: RES-017.
Check: V-062.


## R-P2-A-20261203-05 - Batched development scores, padding gate and INT8 outlier-threshold sweep

**Phase and purpose.** P2-A and P2-B input, under D-016. (1) Gate: does FP32 scored in
length-sorted, left-padded batches reproduce its archived batch-one scores? (2) Collect
batched FP32, FP16 and INT8 development scores, because INT8 scores depend on the batch
(RES-011). (3) Explore LLM.int8 outlier thresholds for speed and quality (D-016 item 8).
(4) Measure how INT8 and cascade decisions change with batch composition.

**Data role.** All 1,000 eligible validation rows and all 18,909 eligible training rows,
through the guarded development loader (EXP-012). No held-out data. No threshold is
applied during scoring.

**Conditions.** Node d3233, one NVIDIA A100 80GB PCIe, 4 CPUs, 32 GiB, the Part 1
environment including `CUBLAS_WORKSPACE_CONFIG=:4096:8`, TF32 disabled.
`scripts/score_batched.py` at source commit `5d33f0e`: token budget 16,384 per batch,
rows ordered by length then by a hash of the example id, left padding with explicit
position ids, score head at the final position. One process per precision.

**Passes** (threshold : padding allowed per row : composition seed).

- FP32 and FP16: padded seed 0, exact-length seed 0, padded seed 1.
- INT8: threshold 6.0 (the Part 1 treatment) padded with seeds 0 to 4 and exact-length;
  threshold 0 (outlier path off) padded with seeds 0 and 1; thresholds 8, 10, 12, 16, 24
  and 48 padded with seed 0.

**Executions.**

| Job | What ran | State |
|---|---|---|
| 12388061 | Smoke: first 96 rows of each role, a few passes per precision | Completed, exit 0:0, 3m42s. All passes finite. Padded FP32 against batch one on those rows: largest margin difference 0.000027 logits, no decision change. Padded FP16: 0.024, no decision change. |
| 12388267 | Full run: 40 passes (6 FP32, 6 FP16, 28 INT8) | Completed, exit 0:0, 33m48s |

Explorer root: `/scratch/chavan.yas/precision-aware-inference/part2-batched-20261203-01`.
Analysis: `scripts/analyze_batched_scores.py`. Retained evidence:
[score archive, receipt and analysis](evidence/part2-20261203/batched/). Result: RES-018.
Check: V-063.


## R-P2-A-20261204-01 - Hidden states of the outlier-off INT8 pass for the gate study

**Phase and purpose.** P2-C, under D-016 and D-017. Collect the low model's final hidden
state at the last position for every development row, as representation features for
the second learned-gate iteration (EXTENSION section 5). Verification of a declared
hypothesis: the hidden state says something about how far the INT8 margin is from
FP32's.

**Data role.** All eligible validation and training rows, guarded development loader
(EXP-012). No held-out data.

**Conditions and execution.** `scripts/score_batched.py --save-hidden`, INT8 with
outlier threshold 0, the primary batching (length-sorted, padded, seed 0), source commit
`af6bb63`. Job 12390336, completed, exit 0:0, 2m16s. Explorer root:
`/scratch/chavan.yas/precision-aware-inference/part2-hidden-20261204-01`. The pass
reproduces the margins of the archived pass exactly. The hidden-state files are 38.7 MB
and 2.0 MB and are not stored in the repository; their SHA-256 values are
`36dbbcdf18796b49ee8f687a6aa1e6dba25c93028a82b8ccdfe1703377ec6362` (training) and
`25aca798daaef6a9dac5ff7fcc7de7ace721b3fb372235ee12ce19b486d484ef` (validation). The
fitted gate, including its 16 components, is in
[gate.json](evidence/part2-20261203/batched/gate-study-t0-representation/gate.json).
Result: RES-019, iteration 2.


## R-P2-A-20261204-02 - Integrated cascade cost on development rows

**Phase and purpose.** P2-D preparation, under D-016 to D-018. Replace the estimated
cascade time of RES-018 with a measurement: both models resident, the gate and the real
escalated batches timed, next to every single-model policy on the same rows. Measured
system profile; no hypothesis test.

**Data role.** All eligible validation and training rows, guarded development loader
(EXP-012). No held-out data. The low model's operating threshold (0.021348...) and the
gate come from development evidence (RES-018, RES-019).

**Conditions.** Node d3233, one NVIDIA A100 80GB PCIe, the Part 1 environment including
the cuBLAS workspace setting. `scripts/measure_cascade_cost.py`; low model INT8 with
outlier threshold 0; batches of up to 16,384 tokens unless stated.

**Executions.**

| Job | What ran | Source commit | State |
|---|---|---|---|
| 12389891 | Smoke, confidence band only | `573d4a9` | Completed, 3m10s |
| 12389919 | Part a: band cascade (3 trials), FP16 alone, FP32 with TF32 alone | `b260af8` | Completed, exit 0:0, 23m01s |
| 12389920 | Part b: band cascade at 4,096-token batches and at batch one (validation), with FP16 and TF32 singles | `b260af8` | Completed, exit 0:0, 21m55s |
| 12390773 | Smoke, learned gate, with the row-level checks added after V-065 | `85bee75` | Completed, 3m38s |
| 12390782 | Part c: learned-gate cascade to strict FP32 (4 trials), INT8 alone, exact-length pass of the low model | `85bee75` | Completed, exit 0:0, 28m10s |
| 12391013 | Part d: learned-gate cascade to FP32 with TF32 enabled (4 trials), strict FP32 alone | `85bee75` | Completed, exit 0:0, 17m38s |

Explorer roots: `/scratch/chavan.yas/precision-aware-inference/part2-cost-20261204-01`
(parts a, b) and `part2-cost-20261204-02` (parts c, d). Retained evidence:
[archives, receipt and summaries](evidence/part2-20261203/cost/). Result: RES-020.
Check: V-066.

**Compute used by this session through December 4, 01:53.** A100 time on node d3233:
4h39m53s across 20 completed jobs. CPU-only time on node d3204: 7m42s on 8 CPUs.
Scheduler accounting: [slurm-accounting.txt](evidence/part2-20261203/slurm-accounting.txt).

## R-P2-D-20261204-03 - Rehearsal of the frozen Part 2 configuration on validation rows

**Phase and purpose.** P2-D, under D-019 and its Amendment A1. Verification, not a
result: run the frozen configuration end to end on development rows before Test-B is
read. It is the first real execution of the release path (freeze and pin checks,
launcher identity, per-row executed scores, six measurements) and of the frozen
analysis on real records. Completion: all six measurements complete, the frozen
analysis accepts them, the counts agree with the development measurement of RES-020
(127 of 1,000 rows escalated, 0 decisions differing from FP32), the escalation checks
pass in both cascade records, and the job's recorded `PYTHONPATH` is empty.

**Data role.** Eligible validation, 1,000 rows, guarded development loader. Test-B is
not opened: the launcher's `rehearsal` part passes `--rehearsal-role
eligible_validation`, and no held-out file is in the directories given to the job.

**Conditions.** Freeze record `freeze-02.json` (SHA-256 `7e2d1ae3…63b5`), source commit
`5f29e52`, node d3233 requested, one A100. Every setting comes from the freeze.

**Executions.**

| Job | What ran | Source commit | State |
|---|---|---|---|
| 12403866 | Launcher part `rehearsal`: cascade to strict FP32, cascade to FP32 with TF32, FP16, FP32 with TF32, INT8 and FP32 alone | `5f29e52` | Completed December 4, exit 0. Queued 14:29 to 17:07 US Eastern, ran 12m09s on d3233 (NVIDIA A100 80GB PCIe, no other process on the card at start) |

Explorer root: `/scratch/chavan.yas/precision-aware-inference/part2-frozen-20261204-02`
(code export `code/`, output `rehearsal-01/`).

**Outcome.** Completion condition met; checks in V-068. All six measurements ended with
exit 0 in the frozen order, and the frozen analysis accepted the six records. The gate
escalated 127 of 1,000 rows and no executed decision differs from always-FP32, as in
RES-020. The escalation checks passed for every policy in every trial of both cascade
records. The recorded `PYTHONPATH` is empty. Relative times agree with the development
measurement on the same rows. As ratios of medians: gated 0.527 of always-strict FP32
(development 0.524), confidence band 0.516 (0.517), INT8 alone 0.292 (0.292). The gated
0.527 holds a one-off 0.28 s in trial 0, the first import of the gate code inside the
timed selection; without it the ratio is 0.524. An independent automated recomputation
reproduced every number and found the per-row scores bit-identical to five earlier
jobs (V-068). This is development data and adds no result; RES-020 stands.

Evidence: `docs/evidence/part2-freeze-20261204/rehearsal-01/` (archive with receipt,
`analysis/`, `cost/`). A two-minute GPU inventory job on d3204 (12408236, no model and
no data) was submitted while this job queued and cancelled unstarted once it ran.

## R-P2-E-20261204-04 - Frozen Part 2 evaluation on Test-B (completed December 4)

**Phase and purpose.** P2-E, under D-019 with Amendment A1. The single confirmatory
evaluation. One test: the gated policy is non-inferior to always-FP32 on macro-F1 if
the lower end of the two-sided 95% interval of their difference is above -0.10 points.
Everything else is descriptive, including cost.

**Data role.** Test-B, 11,758 rows, through `scripts/heldout.py` only. Never read
before this run.

**Conditions.** Freeze record `freeze-02.json` (SHA-256 `7e2d1ae3…63b5`); the same
code export, Python environment, checkpoint and assets as the rehearsal
R-P2-D-20261204-03; node d3233, one A100 80GB; launcher part `release`, 60-minute limit.

**State.** Completed. Submitted once, on December 4, after Yash's authorization (D-019,
release authorization) and the access entry EXP-014. No second submission and no
recovery.

**Executions.**

| Job | What ran | Source commit | State |
|---|---|---|---|
| 12412893 | Launcher part `release`, all six measurements, ten arguments, no `--time` option, `--nodelist=d3233` | `5f29e52` | Completed December 4, exit 0. Submitted 19:33 US Eastern, ran 19:53 to 20:42 (49m07s) on d3233 (NVIDIA A100 80GB PCIe, `GPU-96058d34…`, no other process on the card at start) |

Inputs: `/scratch/chavan.yas/precision-aware-inference/part2-frozen-20261204-02/inputs/`
(`partitions/` with the summary and the Test-B and Test-A identities, `raw/` with the
official test source), copies made at 19:32. Output: `release-01/` beside it. Checked
before submission: the four staged files have the hashes of the committed summary; the
input directory holds no link and no release marker and is writable; the output
directory did not exist; the code export is identical to its archive (SHA-256
`3f130f74…33b8`) apart from the rehearsal's two empty Slurm log files, and its launcher
and freeze record have the frozen hashes; the submitting shell had an empty
`PYTHONPATH` and no TF32 variable.

**Expected run time.** About 48 minutes of the 60-minute limit, 54 under pessimistic
assumptions (V-068, `docs/evidence/part2-freeze-20261204/runtime-projection/`). The
strict cascade, which carries the confirmatory result, should finish after about 19 to
22 minutes. If the limit is reached, items 6 and 7 apply to the measurements left.

**Checklist before submission** (from the reviews recorded in V-067 and V-068).

1. The rehearsal completed all six measurements, the frozen analysis accepted them,
   and its recorded `PYTHONPATH` is empty. Done (V-068).
2. Stage copies (not links) of `summary.json`, `test-a.jsonl`, `test-b.jsonl` in a new
   `inputs/partitions` directory and `test.json` in `inputs/raw`; log the access in
   DATA_REGISTRY first. Confirm the directory is writable and holds no
   `test-b-release-started.txt`. Before submitting, check the SHA-256 of each staged
   file against the committed summary `docs/evidence/p1a-partitions-20261117.json`
   (the loader makes the same check after the marker is written): `summary.json`
   `04dc6839…18bb`, `test-b.jsonl` `d72d911f…a961`, `test-a.jsonl` `8c1a9645…b780`,
   `test.json` `526207c2…bc70`.
3. Confirm the output's parent directory exists and the output directory does not.
4. Submit once, from the same shell environment as the rehearsal, with ten arguments:
   the rehearsal's submission line with the two input directories, the output
   directory and the part changed, `--nodelist=d3233` kept, and no `--time` option, so
   that the launcher's 60 minutes apply.
5. If the job ends before the strict cascade has scores, the marker still exists: the
   first release is then the measurement list naming all six, registered as such.
6. Recovery uses the measurement list for measurements without a complete record
   only. A measurement with a complete record is never listed.
7. A record counts only inside the launcher's output directory, beside
   `sequence.txt`, `frozen-part.txt` and the accounting file, with a matching marker line.
8. If the analysis prints a failed-check warning, repeat it beside the cost table.
9. When reporting (from V-068): give the gate's selection time by trial beside the
   cost table and name the trial-0 one-off if it appears; cite the escalation check
   for the gate and the band only, after confirming that each escalated at least one
   row; if no decision differs, state the supplement's count of decisions as an
   approximation, because Test-B has groups of more than one row (the largest has 8).

**Outcome.** Result RES-021; checks V-069. All six measurements ended with exit 0 in
the frozen order on the first submission, so checklist items 5 to 7 were not needed.
The frozen analysis accepted the six records and printed no failed-check warning
(item 8). The declared test passed: gated minus always-FP32 macro-F1 is +0.000 points
[-0.024, +0.024], above the -0.10 margin; 2 of 11,758 decisions differ. The gate
escalated 2,839 rows (24.1%); the gated policy took 0.62 of strict FP32's forward time
(TF32 disabled), against 0.33 for FP32 with TF32 enabled alone and 0.25 for FP16
alone. Item 9: the gate's selection time by trial is in RES-021 (0.094 s in the first
trial with the one-off import, 0.004 to 0.005 s after); both rules escalated rows in
every trial, so their escalation checks are cited; two decisions differ, so the
zero-difference supplement does not apply. The run time was 49m07s against the 48
minutes projected.

Evidence: `docs/evidence/part2-freeze-20261204/release-01/` (archive of the output
directory with receipt and checksum list, `analysis/`, `cost/`, `cost-tf32/`,
`recomputation/`, final accounting). On Explorer the output is `release-01/` under the
root above, with `release-01.tgz`, `release-01.sha256` and `release-01-accounting.txt`
beside it. The staged inputs and the release marker remain in `inputs/` (EXP-014).

**Compute.** 49m07s of A100 time for this job; 12m09s for the rehearsal. With the
4h39m53s recorded above, the session has used 5h41m09s of A100 time.
