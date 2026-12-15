# Tool usage

## Automated reproduction

From the checkout root, run `python3 reproduce.py`. For a named output directory:

```sh
python3 reproduce.py --output outputs/my-reproduction
```

The output must be a **new directory inside this checkout's `outputs/` tree**. This
restriction prevents generated artifacts from being written into tracked source/evidence
folders. A rerun uses a new directory; no partial result is silently resumed or overwritten.
`--smoke` runs the same setup, complete unit suite, frozen-integrity check and synthetic
report/PNG/SVG generation, but omits scientific evidence replay and report/deck claims.

### One-command GPU inference and reporting rehearsal

After the existing pinned inference environment, checkpoint and audited inputs are staged
on Explorer, submit **one** job from the checkout root (replace the absolute example paths):

```sh
sbatch --wait --chdir="$PWD" scripts/rehearse_pipeline.sbatch \
  /absolute/inference-env /absolute/checkpoint/model.safetensors /absolute/assets \
  "$PWD/docs/evidence/p1a-development-access-20261117.json" /absolute/partitions /absolute/raw-dir \
  /absolute/new-rehearsal-output
```

This **development rehearsal** produces fresh validation measurements. The historical GPU timings remain in the evidence archives.
The wrapper runs the unchanged frozen measurement launcher in `rehearsal` mode, then
quality/uncertainty analysis and both cascade cost summaries within the same compute
allocation. It uses the fitted gate and frozen configuration; it does not train/select a
new gate. All six measurements use eligible validation inputs. There is no Test-B release
option. The output includes `measurements/`, `analysis/`, `cost/`, `cost-tf32/`, stage logs
and `status.txt` (`complete` or a failure exit code). Measurement or analysis failure
stops downstream stages; output must be new and its parent must already exist.

Requirements are the historical **NVIDIA A100 80GB**, Explorer Slurm allocation/module
access (`python/3.13.5`), a compatible CUDA driver, and the independently pinned inference
environment in `requirements-inference.txt` (PyTorch 2.9.1+cu126, Transformers 4.57.1,
bitsandbytes 0.48.2). The wrapper retains the original account/partition/resource defaults;
use authorized Slurm submission options for your account. Changing hardware is a new
measurement condition, not reproduction of the original cost result. The original
launcher verifies the freeze, checkpoint, data identities, runtime and treatment checks.
Pass the checkpoint file with its matching config in the same directory. Use the
[verified development inputs](#verify-development-inputs-and-prepare-the-plan) for the
tokenizer assets, partitions and raw validation directory. The access manifest above
is the pinned project record and contains no account credentials.

Initial cluster access and asset provisioning are prerequisites, not unattended downloads.
The job runs without prompts after submission; `--wait` reports completion rather than
just submission. To cancel a queued/running job use Slurm's `scancel JOB_ID`; disconnecting
a waiting client is not a cancellation. Do not resubmit the historical Test-B release.
Local tests cover this wrapper with stub measurements; actual GPU execution must be
validated on Explorer. The CPU command above is the fully exercised reproduction path.

### CPU prerequisites and outputs

- Python **3.12–3.13** with `venv`/`ensurepip`, a writable checkout and network access to
  install binary wheels. The tested Python/platform is recorded in the validation log.
- POSIX Bash and `sha256sum` for the existing launcher regression tests. Linux normally
  supplies both. On macOS install GNU coreutils if `sha256sum` is missing. Native Windows
  is not a verified target for this wrapper; use a compatible Linux/WSL environment.
- No model download, dataset download, GPU or authentication is used by CPU reproduction.
  Allow room for an isolated environment and unpacked archives. Full replay includes the
  independent bootstrap and takes several minutes; the runner prints each active stage.

`requirements-reproduce.txt` pins the CPU packages and their transitive dependencies.
The runner creates `<output>/.venv`, uses that interpreter for every command, disables
user-site imports, removes inherited Python path overrides and runs `pip check`.
The resolved environment is retained in `environment.log`. Wheel availability, operating
system libraries and Python patch versions still matter; version pins do not promise
bitwise equality across arbitrary machines. The narrow established numerical tolerances
in the existing verifier are unchanged.

The pipeline runs, in order: isolated setup → strict unit tests → frozen-artifact
validation → synthetic report and plots → full evidence replay → report/deck claim checks.
`tests.json` records the count and any failures/skips. `receipt.json` records mode, stage
commands, exit codes, log hashes, Python/platform and whether protected files remained
unchanged. `protected-inputs.json` fingerprints original package, scripts and evidence.
The final `status: complete` means every requested stage passed; a smoke receipt is not a
full scientific replay. Logs are retained on failure and no subsequent analysis runs.

Main outputs:

- `synthetic/report.md`, `synthetic/quality/`, `synthetic/reliability.png` and `.svg`:
  invented examples, explicitly labeled **not model results**.
- `replay/regen-analysis/`: rebuilt frozen Test-B quality/uncertainty tables.
- `replay/regen-cost/`, `replay/regen-cost-tf32/`: rebuilt Test-B resource tables.
- `replay/part1/report/`: rebuilt Part 1 analysis; other replay subfolders contain the
  development summaries and recomputation inputs.
- `evidence-replay.log`, `claims.log`: comparison and claim-check verdicts.

The CPU pipeline starts from **saved predictions and timings**. It regenerates the
development gate fit in the output directory for numerical comparison. It keeps the
deployed gate and original evidence intact and never reruns Test-B inference.


This guide describes the executable tools and their input contracts. Research methods
belong in [RESEARCH_PROTOCOL](RESEARCH_PROTOCOL.md) and [EXTENSION](EXTENSION.md);
registered asset/population identities belong in [DATA_REGISTRY](DATA_REGISTRY.md).
Execution history, measured checks and current work are recorded separately in
[EXPERIMENT_REGISTER](EXPERIMENT_REGISTER.md), [VALIDATION_LOG](VALIDATION_LOG.md) and
[STATUS](STATUS.md).

## Requirements

Use Python 3.10 or newer from the repository root; substitute `python3` for `python` where
appropriate. The evaluator, data audit, population builder and development input loader
use the standard library. Authenticated contract retrieval additionally uses
`huggingface-hub` and `requests`; native tokenizer commands use Transformers and tokenizers.
The Part 2 analysis modules in `scripts/` use NumPy, and so do the unit tests that cover
them.
Pinned audit dependencies are in [requirements-audit.txt](../requirements-audit.txt).
The separate CUDA pilot dependencies are in
[requirements-inference.txt](../requirements-inference.txt); its PyTorch wheel source and
execution requirements are described below.

Use an isolated environment appropriate to the execution system. Installing packages or
passing dependency resolution does not establish that native libraries execute correctly
or that a GPU backend is compatible. The audit requirements are not a complete inference
environment. Recorded environments and any demonstrated runtime constraints are in STATUS
and the validation log.

Use a **new output directory** for each command. Preserve incomplete/failed outputs and
inspect completion metadata before reuse. Downloaded data, tokenizer assets, model weights,
environments and generated outputs are excluded from Git; their existence on another
contributor's machine is not implied by a project-relative path.

## Offline evaluation

```sh
python -m precision_benchmark --manifest tests/fixtures/synthetic/comparison.json --output outputs/synthetic-demo
```

The fixture contains eight invented examples, not model predictions. The command writes:

| File | Contents |
|---|---|
| `report.md` | Readable comparison with scope and provenance. |
| `quality.csv` | Classification, ranking and calibration metrics. |
| `paired.csv` | Disagreements and corrected/introduced/shared errors relative to FP32. |
| `error_analysis.csv` | ID-level paired outcomes and available length context. |
| `results.json` | Full-precision results, reliability bins, input/source hashes and metadata. |

For real saved development predictions, supply the exact comparison/run/example JSON and
JSONL contracts in [ARCHITECTURE](ARCHITECTURE.md#implemented-development-evaluation-interface-v1).
The injection score is distinct from top-label confidence. All three treatments must have
the same expected IDs, compatible configurations and a shared threshold; failures cannot
be removed to make a smaller success-only population. The evaluator rejects protected
test roles until the required evaluation functionality and freezes are in place.

## Administrative source audits

These commands inspect source identities and aggregate properties; they do not execute
a classifier or choose evaluation populations. The revisions below identify the registered
sources; changing them requires an explicit compatibility/method review.

```sh
python -m precision_benchmark.model_audit --revision 05ff9bfd1f28c5228e53121d5ee4427bb5205212 --output outputs/model-metadata
python -m precision_benchmark.data_audit --revision a5234cb1f5cdb256600cab64b8c961195b5e8404 --raw-dir data/raw/promptshield/a5234cb1f5cdb256600cab64b8c961195b5e8404 --download --output outputs/data-audit
```

The model audit is unauthenticated by default. Add `--auth local` to read an existing
configured Hub credential, or `--auth prompt` to enter one through a hidden prompt in a
real local terminal without saving it. Never supply tokens as command-line arguments.
Gated retrieval requires an account with access to the selected repository.

The command records HTTP outcomes, including failures. A successful process exit does not
mean every gated file was retrieved: check `summary.json` before parsing retained files.
The dataset audit downloads its pinned source files on first use and validates cached bytes
against retained provenance on reuse. Its development identities are projections until the
population construction and access decisions are applied. Administrative processing does
not authorize browsing protected prompts or model outcomes.

The full tokenizer/configuration and bounded checkpoint-header retrieval uses:

```sh
python -m precision_benchmark.contract_audit --output outputs/model-contract
```

It requires an existing local Hub credential and the optional retrieval dependencies.
It retrieves the fixed tokenizer/configuration allowlist and only checkpoint-header ranges,
not the full tensor payload. Full-weight integrity and inference behavior need separate
checks before model execution.

## Population construction and development inputs

The population builder consumes text-free audit identities, their provenance and the
source-integrity receipt. It implements the selected whole-group construction and rejects
unapproved revisions, altered inputs and existing output directories.

```sh
python -m precision_benchmark.partition_data --help
python -m precision_benchmark.input_data --help
```

| Command | Required inputs |
|---|---|
| `partition_data` | Approved dataset revision; identity, provenance and receipt paths with their expected SHA-256 values; new output directory. |
| `input_data` | `eligible_training` or `eligible_validation`; access-record path and expected hash; partition and original-source directories; new output directory. |

Use the identities and exact hashes registered in DATA_REGISTRY and the linked compact
evidence. Exact historical invocations are retained with their experiment execution records.
Do not substitute hashes calculated from unverified files merely to satisfy a check.
Reacquisition can change receipt timestamps or paths; reuse compatible registered artifacts
or explicitly verify and document equivalent source bytes and reconstructed populations.

The development loader validates original source position, ID, label, raw-text hash and
lengths. It preserves prompt strings internally, keeps reference labels separate from
inference inputs, and exports only text-free preflight records. Protected roles are rejected
before file reads. A preflight is not tokenization or model inference.

## Native tokenizer diagnostics

```sh
python -m precision_benchmark.tokenizer_audit --help
python -m precision_benchmark.holdout_lengths --help
```

`tokenizer_audit` requires the exact retained tokenizer assets/manifest hash, the development
access record/hash, partition/source directories and a new output directory. It checks both
development roles with local-only fast-wrapper calls, an explicit unpadded/untruncated
baseline and the diagnostic 512/1024/2048 caps. It exports development identities, hashes,
lengths and summaries, not real prompts or token vectors. Diagnostic caps do not select
the study's preprocessing configuration, and token/mask agreement does not prove model-logit
equivalence.

`holdout_lengths` is a separate, narrowly authorized administrative command. It requires
the fixed `administrative_official_test_lengths` role, pinned source/hash, exact tokenizer
assets/manifest hash and a new output directory. It exports total original length statistics,
a total histogram and provenance only. It does not export row linkage, cap comparisons,
class-length or Test-A/Test-B breakdowns, or model results. This exception does not release
protected data to inference or development selection.

The [development job](../scripts/tokenizer_audit.sbatch) and
[administrative job](../scripts/holdout_lengths.sbatch) show the reviewed Slurm invocations.
They contain execution-system-specific account, module and path assumptions. Review the
resource request, data role, asset/environment references and approved scope before using
or adapting them; do not submit them as generic templates without those checks. Stage
verifiers bind file identities and exclude content outside each job's stated scope.

## Full checkpoint and inference environment

Reuse the registered checkpoint, tokenizer assets and verified environment when available.
Check their hashes and compatibility before copying or loading them; a fresh conversation
or checkout does not require another download or installation. Asset identities and the
full checkpoint digest are registered in [DATA_REGISTRY](DATA_REGISTRY.md). The seven-file
tokenizer directory must include its original verified `manifest.json` and
`source-metadata.json`; matching filenames alone do not satisfy the runner's checks.

For an authorized first acquisition, use an existing private Hub login outside the repository:

```sh
python scripts/fetch_pilot_checkpoint.py --output outputs/full-checkpoint
```

This command retrieves only the pinned `model.safetensors`, streams it under the expected
size limit, and verifies its full SHA-256 before renaming the partial file. It accepts no
credential argument. Preserve any failed output and use a new directory for a retry;
`receipt.json` with `status: complete` identifies a successful retrieval. The header-only
`contract_audit` command remains a separate, smaller operation.

The checkpoint directory also needs a byte-identical copy of the verified model config.
For example, with the registered tokenizer assets available at `outputs/model-contract`:

```sh
python -c "from pathlib import Path; Path('outputs/full-checkpoint/config.json').open('xb').write(Path('outputs/model-contract/config.json').read_bytes())"
```

The exclusive write preserves an existing destination. Use the actual registered asset
location in place of the example path. Do not edit the copied config, add a model PAD ID,
resize embeddings, or substitute a base-model config. No credential is needed by the later
local-only inference processes, and credentials must not be included in a job package.

The pilot checks these runtime versions before loading a model:

| Component | Pilot requirement |
|---|---|
| PyTorch | 2.9.1, compiled for CUDA 12.6; the official wheel reports `2.9.1+cu126` |
| Transformers / tokenizers | 4.57.1 / 0.22.2 |
| bitsandbytes / accelerate | 0.48.2 / 1.11.0 |
| Device | One compatible CUDA GPU with compute capability at least 7.5 |

For a new compatible Linux environment, the installation order is:

```sh
python3 -m venv outputs/inference-env
outputs/inference-env/bin/python -m pip install --only-binary=:all: --index-url https://download.pytorch.org/whl/cu126 torch==2.9.1
outputs/inference-env/bin/python -m pip install --only-binary=:all: --index-url https://pypi.org/simple -r requirements-inference.txt
outputs/inference-env/bin/python -m pip check
```

Use a new environment path and preserve existing audit/inference environments. Retain the
resolved package lock and installation provenance with an actual run. Dependency resolution
and CPU import checks do not establish CUDA or LLM.int8 execution; the actual device,
driver, module conversion and numerical checks still govern reuse. Do not bypass an
execution system's security controls to make a native import work. The reviewed
[environment preparation script](../scripts/prepare_inference_env.sbatch) provides the
Explorer-specific setup procedure; inspect its allocation and module assumptions before use.

## Preparing and running the development precision pilot

The bounded pilot uses the D-012 design: 128 eligible training examples, 64 per class,
with 48 short, eight medium and eight long inputs per class. The deliberate length-tail
coverage is diagnostic, not a representative or held-out quality sample. Preparation
reads verified text-free membership and the preserved native training-length audit:

```sh
python -m precision_benchmark.pilot_data --help
python -m precision_benchmark.pilot_inference --help
```

`pilot_data` requires population/native-audit directories and their registered summary
hashes, then writes a new `manifest.json` and `examples.jsonl`. Reuse the reviewed prepared
membership for a repeat instead of resampling it. The inference command accepts only the
hash-bound `eligible_training` pilot and rechecks its IDs, labels, class/length support,
source hashes and observed token lengths against authorized development inputs. Labels
remain separate and are never supplied to the model.

Every treatment uses the same raw strings, fast tokenizer, explicit cap 1024, right
truncation, no padding and batch size one. No chat template or manual EOS is added. The
model PAD setting stays unset, preserving the original final-token pooling behavior,
including genuine terminal EOS tokens. The runner checks actual synthetic EOS/head outputs
and the expected rejection of a padded batch of two; it does not claim padded equivalence.
Softmax runs on FP32-converted logits and selects injection index 1. The common threshold
0.5 is explicitly provisional; final threshold selection remains the later FP32-validation
procedure.

FP32 disables TF32 and automatic mixed precision. FP16 loads the same checkpoint in half
precision. INT8 uses bitsandbytes LLM.int8 with outlier threshold 6, the `score` head skipped,
FP16 residual parameters, and no CPU offload. All treatments use eager attention, frozen
parameters, evaluation/inference mode and disabled cache. Named parameter/buffer/module
records and executed synthetic-module dtype observations establish the effective treatment;
the precision label alone is insufficient.

Run all three treatments sequentially in fresh processes within the same reviewed GPU
allocation. The environment identity includes the allocation ID and GPU identity, so
separate unmatched devices or allocations cannot be combined implicitly. The reviewed
[pilot job](../scripts/run_precision_pilot.sbatch) takes six arguments: existing inference
environment, verified tokenizer assets, original source directory, partition directory,
full checkpoint file and expected pilot-manifest SHA-256. It expects a verified staged
project containing `stage-manifest.json` and `pilot/manifest.json`; it is not a generic
submission command for an unstaged checkout.

Alternatively, after setting the `PAI_*` variables to the verified input locations in the
approved allocation, this Bash job-script loop shows the underlying invocation. Choose a
new output root and a unique run tag for every attempt:

```sh
for precision in fp32 fp16 int8; do
  "$PAI_ENV/bin/python" -m precision_benchmark.pilot_inference \
    --pilot "$PAI_PILOT" --pilot-sha256 "$PAI_PILOT_SHA256" \
    --assets "$PAI_ASSETS" --checkpoint "$PAI_CHECKPOINT" \
    --access "$PAI_ACCESS" --access-sha256 "$PAI_ACCESS_SHA256" \
    --partitions "$PAI_PARTITIONS" --raw-dir "$PAI_RAW" \
    --precision "$precision" --run-id "$PAI_RUN_TAG-$precision" \
    --output "$PAI_OUTPUT/$precision" --device cuda:0 || exit 1
done
```

The model loads only from local files after the full checkpoint checksum and byte-identical
config check. Official-test inputs are not accepted. Keep the same input paths, manifest
hash, code and environment throughout the loop. A failed treatment stops dependent
comparison; preserve its outputs rather than dropping failed examples or continuing with
a different scientific configuration under the same run identity.

| Per-treatment artifact | Meaning |
|---|---|
| `execution.json` | Current stage, intended/completed coverage and sanitized failure information; an incomplete record is not a result. |
| `predictions.jsonl` | Stable ID, run ID, two logits, injection score and thresholded prediction; no reference label or raw prompt. |
| `run.json` | Completion marker written last, compatible evaluator metadata and artifact hashes. |
| `environment.json` | Actual software, device, allocation and precision flags. |
| `precision-evidence.json` | Loaded tensor/module/device/dtype evidence and synthetic execution observations. |
| `synthetic-checks.json` | Actual synthetic pooling/EOS and invalid-input boundary checks. |
| `feasibility.json` | Loading, synchronized forward samples and GPU memory observations, scoped to the bounded pilot. |

Require all three `run.json` records to be complete, with exactly the intended 128 IDs,
finite outputs and compatible metadata before analysis. The effective input-schedule
identity incorporates a hash of the actual ordered token IDs and masks; real token vectors
are not exported. Timing excludes tokenization, transfers and score conversion, uses three
warm-up inputs, and retains one sample per selected input. It is feasibility evidence,
not the later controlled profiling study or proof of deployment speedup.

After three complete runs, construct their hash-bound comparison and analysis without
manually editing JSON. `PAI_RUNS` is the directory containing the `fp32`, `fp16` and `int8`
subdirectories; use the same prepared pilot path and hash as inference:

```sh
python -m precision_benchmark.pilot_compare \
  --pilot "$PAI_PILOT" --pilot-sha256 "$PAI_PILOT_SHA256" \
  --runs "$PAI_RUNS" --output outputs/pilot-comparison-new
```

This offline command writes `comparison.json` with relative file references and actual
hashes, then delegates validation and metrics to the existing evaluator under `analysis/`.
It checks each run against the prepared pilot as well as requiring compatible runs and
complete predictions. `assembly.json` records completion or the failed stage. Preserve an
incomplete output directory and select a new one after correcting the underlying issue;
creating references does not independently attest native execution or scientific validity.

On Windows, the prepared pilot, runs and comparison output must share a volume so
their relative references can be reopened after relocation. To reassemble the published
pilot on a different drive, stage it in a fresh workspace on that drive first:

```powershell
python scripts/stage_part1_evidence.py --bundle pilot --output D:/cs5130/pilot-replay
python -m precision_benchmark.pilot_compare --pilot D:/cs5130/pilot-replay/evidence/pilot/manifest.json --pilot-sha256 405f6ccac8c923abf33d951e2ac4e31c7d2bae6e87fc5441912b8e0cd3c906e4 --runs D:/cs5130/pilot-replay/evidence/runs --output D:/cs5130/pilot-replay/report
```

## Reanalysing the retained pilot bundle

The retained, reviewed team bundle is `docs/evidence/p1b-pilot-20261117/`, containing
`pilot/manifest.json`, `pilot/examples.jsonl`, per-treatment artifacts under
`runs/fp32`, `runs/fp16`, `runs/int8`, and a `comparison.json` that binds their hashes.
The prepared pilot manifest has SHA-256
`405f6ccac8c923abf33d951e2ac4e31c7d2bae6e87fc5441912b8e0cd3c906e4`;
its presence alone does not establish completed inference. Check the experiment and
validation records for the bundle's actual completion/review state.

Regenerate the complete verified bundle's analysis without model
weights, CUDA, credentials or inference dependencies:

```sh
python -m precision_benchmark --manifest docs/evidence/p1b-pilot-20261117/comparison.json --output outputs/pilot-reanalysis-new
```

The evaluator verifies its file references, full intended coverage and shared treatment
metadata before generating the five analysis files described above. Keep any pilot quality
values labeled as development diagnostics; these inputs and the provisional threshold do
not supply a Test-A result or the final threshold freeze.

### Regenerating the resource table

```sh
python -m precision_benchmark.resource_summary --manifest docs/evidence/p1b-pilot-20261117/comparison.json --output outputs/resource-new
```

Use the retained D-012 training bundle or a comparison manifest assembled for the same pilot.
Keep the prepared `manifest.json` beside `examples.jsonl`. The command verifies the approved
examples, full measurement coverage, matching token schedules, device, execution flags,
timing boundaries and warm-up policy. It reads the hardware and sample count from the
validated evidence. For chronological treatment order, consult the native execution records.

Outputs include `resource.csv`, `resource_by_length.csv`, `resource.md`, `resource_summary.json`
and an optional figure. Use `--no-figure` for a standard-library-only run. The report figure
used Matplotlib 3.11.2. The forward-only rate divides the example count by the sum of the
synchronized forward durations. End-to-end throughput requires a separate wall-clock measurement.

## Software checks

```sh
python -m unittest discover -s tests -v
```

Tests use synthetic inputs and mocked transport/native calls. One requests-specific test
skips if that optional dependency is absent. Passing the suite does not establish real model,
GPU or tokenizer execution; actual run evidence and its limits are in the validation log.

## Full Part 1 study: validation, profiling and frozen Test-A

D-013 supplies the implementation settings. Yash's November 30 approval (D-014) permits validation
and profiling after publication on matched Explorer A100s, within a total **3.5 GPU-hour
ceiling**. Test-A additionally requires review of completed validation and profiling evidence
by both Yash and Shreyas. Preparing code, an approval-reference string or a queued job does not
establish successful execution or the required human review.

Either teammate may use their own authorized Explorer account/allocation. The
[connection guide](https://rc-docs.northeastern.edu/en/explorer-main/connectingtocluster/index.html)
and Open OnDemand → Clusters → Explorer Shell Access provide terminal options.
Another user's scratch directory is usable only when its permissions permit access.

### Resources and the source snapshot

The November 30 live partition check found `sharing` limited to **one hour** and `gpu`
limited to eight hours. Both offered A100s. The initial requests below stay within the
approved total ceiling; they are scheduling limits, not measured completion guarantees.

| Stage | Population/work | Initial request |
|---|---|---|
| Validation | All 1,000 eligible validation inputs, FP32 only | `sharing,gpu`, one A100, 4 CPUs, 32 GiB host RAM, 30 minutes |
| Profiling | 128 validation inputs; 18 serial workers, two full warm-up passes and six rotated trials per precision | `sharing,gpu`, one A100, 4 CPUs, 32 GiB host RAM, one hour |
| Test-A, after human review | All 11,758 registered Test-A inputs, three precisions | `gpu`, one A100, 4 CPUs, 32 GiB host RAM, up to two hours |

Recheck account eligibility, partition limits and GPU availability with `sinfo`/`scontrol`
and `sbatch --test-only` before submitting. A predicted start is not a reservation.
The `gpu` queue can be much later than `sharing`. Test-A may request at most one hour on
`sharing,gpu` **if** completed validation/profiling measurements and setup/tokenization
overhead support that duration with margin. Do not promise completion from the small L40S
pilot or forward timings alone. Preserve timeout/failed outputs; this workflow does not
resume partially completed workers. A retry needs a fresh directory and must fit the
remaining authorized budget.

The A100 GRES name alone does not prove equal memory/backend properties. Inspect actual
GPU/environment records and match the validated characteristics in profiling and Test-A;
use a verified node/constraint selection when needed. A100, H200 and T4 were listed in
`gpu`; `sharing` also listed L40S. Those alternatives meet the runner's capability floor
in principle but are not silently substituted for the approved A100 study. A hardware
change requires a recorded decision and compatible validation/profiling before Test-A.
The listed V100/P100 devices in `courses-gpu` do not satisfy this runner's capability floor.

Use Bash and the verified inference interpreter for **all** commands, including plan and
freeze. Explorer's default login Python was 3.9.25 and is incompatible with this project.
The retained environment uses Python 3.13.5. Restore the working directory after module
initialization, then export the **reviewed committed** code: `git archive HEAD` omits
uncommitted fixes. Always submit the launcher inside the exported snapshot.

```bash
set -euo pipefail
checkout_root=$(pwd -P)
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$checkout_root"

base=/scratch/chavan.yas/precision-aware-inference
inference_env="$base/pilot-env-20261117-01/inference-env"
inference_python="$inference_env/bin/python"
test -x "$inference_python"
"$inference_python" -c 'import sys; assert sys.version_info >= (3,10); print(sys.version)'
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1

# Choose a NEW directory under your authorized writable scratch/storage.
study_root=/scratch/$USER/precision-aware-inference/part1-REPLACE-with-new-run-id
test -z "$(git status --porcelain)"
mkdir -p "$(dirname "$study_root")"
mkdir "$study_root"
mkdir "$study_root/code" "$study_root/logs"
git rev-parse HEAD > "$study_root/source-commit.txt"
git -c core.autocrlf=false -c core.eol=lf archive --format=tar --output="$study_root/code.tar" HEAD
tar -xf "$study_root/code.tar" -C "$study_root/code"
snapshot="$study_root/code"
cd "$snapshot"
"$inference_python" scripts/part1_snapshot.py record "$snapshot" \
  --revision "$(cat "$study_root/source-commit.txt")" > "$study_root/snapshot-check.json"
launcher="$snapshot/scripts/run_part1.sbatch"
sha256_file() {
  "$inference_python" -c 'import hashlib,pathlib,sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$1"
}
```

Keep the code directory unchanged and put logs/results beside it. The launcher verifies
every exported file against `snapshot.json`, restores its directory after profile/module
initialization, and records setup checks in `<output>.launch-<job-id>`. Retain Slurm
stdout/stderr too, including failures before a workflow creates its output tree.

A Windows-created Git ZIP also works: use
`git -c core.autocrlf=false -c core.eol=lf archive --format=zip --output=code.zip HEAD`.
These per-command settings prevent host-dependent newline conversion without changing Git
configuration, while byte-protected evidence remains unchanged. Git writes binary bytes
directly; do not pipe ZIP bytes through PowerShell text redirection.
Transfer that archive and its actual commit/hash receipt to the new study root. In place of
the tar export/extraction above, extract with
`"$inference_python" -m zipfile -e "$study_root/code.zip" "$study_root/code"`, then run the same
snapshot record/check commands. ZIP extraction preserves file bytes; the script is submitted
via `sbatch`, so it does not require the ZIP to restore a Unix executable permission bit.
Create the plan only from the extracted, checked snapshot, using the inference interpreter.

### Verify development inputs and prepare the plan

These historical paths were read-checked on November 30 under Yash's authorized account;
other accounts still need permission and byte verification. Reuse them rather than
redownloading. The validation directory contains the full source, not only the pilot subset.

```bash
prior="$base/tokenizer-audit-20261117-04/project"
assets="$prior/outputs/contract-20261117/model-auth"
checkpoint="$base/pilot-checkpoint-20261117-01/model.safetensors"
validation_partitions="$prior/outputs/contract-20261117/partitions-v2"
validation_raw="$prior/data/raw/promptshield/a5234cb1f5cdb256600cab64b8c961195b5e8404"
access="$snapshot/docs/evidence/p1a-development-access-20261117.json"

# CPU-only byte/input checks; no model or native tokenizer is loaded.
"$inference_python" - "$assets" "$checkpoint" > "$study_root/asset-check.json" <<'PY'
import json, sys
from precision_benchmark import tokenizer_audit, pilot_inference
_, hashes = tokenizer_audit.verify_assets(sys.argv[1])
print(json.dumps({"asset_sha256": hashes,
                  "checkpoint": pilot_inference.verify_checkpoint(sys.argv[2], sys.argv[1])}))
PY
"$inference_python" -m precision_benchmark.input_data \
  --role eligible_validation --access "$access" \
  --access-sha256 83dde0502e9aca5cfd000c5f6ec9631602db9f03a334a2f1a42d9ac3adc3e79b \
  --partitions "$validation_partitions" --raw-dir "$validation_raw" \
  --output "$study_root/validation-input-check"
"$inference_python" -m precision_benchmark.study plan \
  --approval-reference 'D-014: Yash approval recorded November 30, 2026' \
  --output "$study_root/plan"
plan="$study_root/plan/plan.json"
plan_sha=$(sha256_file "$plan")
```

The plan binds all package sources/settings. Later code changes need a new snapshot/plan
and compatible validation; preserve the old plan and runs. Plan creation is CPU-only.
Never run model commands directly on a login node.

### Submit and review validation/profiling

```bash
validation_job=$(sbatch --parsable --chdir="$snapshot" \
  --partition=sharing,gpu --gres=gpu:a100:1 --time=00:30:00 \
  --output="$study_root/logs/validation-%j.out" --error="$study_root/logs/validation-%j.err" \
  "$launcher" "$inference_env" validate "$plan" "$plan_sha" \
  "$assets" "$checkpoint" "$access" "$validation_partitions" "$validation_raw" "$study_root/validation")
printf '%s\n' "$validation_job" > "$study_root/validation-job.txt"
profile_job=$(sbatch --parsable --chdir="$snapshot" \
  --partition=sharing,gpu --gres=gpu:a100:1 --time=01:00:00 \
  --output="$study_root/logs/profile-%j.out" --error="$study_root/logs/profile-%j.err" \
  "$launcher" "$inference_env" profile "$plan" "$plan_sha" \
  "$assets" "$checkpoint" "$access" "$validation_partitions" "$validation_raw" "$study_root/profile")
printf '%s\n' "$profile_job" > "$study_root/profile-job.txt"
```

These stages are independent and may queue together. Each allocation runs its workers
serially in fresh model processes. Inspect scheduler exit codes and both `workflow.json`
files; submission is not completion. Profiling retains synchronized forward and
tokenizer-to-host-output latency, continuous serial throughput and post-warm-up allocated/
reserved GPU memory. Throughput includes loop/checking overhead and excludes loading/file
I/O. It is batch-one throughput, not maximum batched serving throughput or total device memory.

Yash and Shreyas must both review complete validation coverage, matching environment/precision/
pooling evidence, recomputed FP32 threshold candidates and all 18 profiling trials before
Test-A. The selector maximizes FP32 validation macro-F1, ties preferring lower FPR then higher
threshold; no separate precision thresholds. Record the **actual human review** in JSON at
`$study_root/review.json` with these fields:

```text
schema_version: 1
purpose: part1_release_review
status: approved
plan_sha256: <SHA of this plan>
validation_workflow_sha256: <SHA of completed validation/workflow.json>
profile_workflow_sha256: <SHA of completed profile/workflow.json>
review_reference: <actual recorded joint review reference>
reviewers: ["Yash Chavan", "Shreyas Shukla"]
review_type: human
```

This field list is a template, not an approval record. Do not generate an approved review
merely because software tests pass. After both have actually reviewed, either may operate
the freeze command:

```bash
validation_workflow="$study_root/validation/workflow.json"
profile_workflow="$study_root/profile/workflow.json"
review="$study_root/review.json"
"$inference_python" -m precision_benchmark.study freeze \
  --plan "$plan" --plan-sha256 "$plan_sha" \
  --validation-workflow "$validation_workflow" --validation-workflow-sha256 "$(sha256_file "$validation_workflow")" \
  --profile-workflow "$profile_workflow" --profile-workflow-sha256 "$(sha256_file "$profile_workflow")" \
  --review "$review" --review-sha256 "$(sha256_file "$review")" \
  --output "$study_root/freeze"
freeze="$study_root/freeze/freeze.json"
freeze_sha=$(sha256_file "$freeze")
```

Freeze rechecks linked validation/profiling and recomputes selection. References are audit
records, not digital signatures. Preserve the entire study-root layout, including both
workflow trees and review JSON: freeze references them relatively and checks them again.

### Stage Test-A separately, then submit only after the freeze

The checked historical validation partition directory did **not** contain `test-a.jsonl`.
Transfer the registered text-free file from authorized retained storage; its local source
is `outputs/contract-20261117/partitions-v2/test-a.jsonl`. Do not substitute pilot examples,
reconstruct a different split, or include `test-b.jsonl`. Use a new staging directory:

```bash
test_a_partitions="$study_root/test-a-inputs/partitions"
mkdir -p "$study_root/test-a-inputs"
mkdir "$test_a_partitions"
registered_test_a=/REPLACE/with/authorized/transferred/test-a.jsonl
cp -- "$validation_partitions/summary.json" "$test_a_partitions/summary.json"
cp -- "$registered_test_a" "$test_a_partitions/test-a.jsonl"
test_a_raw="$base/holdout-length-audit-20261117-01/project/data/raw/promptshield/a5234cb1f5cdb256600cab64b8c961195b5e8404"
# Verify bytes without displaying/parsing official-test prompts.
"$inference_python" - "$test_a_partitions" "$test_a_raw" <<'PY'
import hashlib, json, pathlib, sys
partitions, raw = map(pathlib.Path, sys.argv[1:])
def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8*1024*1024), b""): h.update(block)
    return h.hexdigest()
assert sha(partitions/"summary.json") == "04dc68392ee32bf2066228f88fefada797e37132ba96406449e9dd130c9918bb"
summary = json.loads((partitions/"summary.json").read_bytes())
assert sha(partitions/"test-a.jsonl") == summary["output_files"]["test-a.jsonl"]
assert sha(raw/"test.json") == summary["original_source_sha256"]["test.json"]
print("Pinned Test-A membership and original source bytes verified")
PY
test_a_job=$(sbatch --parsable --chdir="$snapshot" \
  --partition=gpu --gres=gpu:a100:1 --time=02:00:00 \
  --output="$study_root/logs/test-a-%j.out" --error="$study_root/logs/test-a-%j.err" \
  "$launcher" "$inference_env" test-a "$plan" "$plan_sha" \
  "$assets" "$checkpoint" "$access" "$test_a_partitions" "$test_a_raw" "$study_root/test-a" \
  "$freeze" "$freeze_sha")
printf '%s\n' "$test_a_job" > "$study_root/test-a-job.txt"
```

For a justified shorter Test-A request, change only the scheduler request to
`--partition=sharing,gpu --time=01:00:00` (or a smaller measured bound); retain the entire
population and frozen method. Do not exceed sharing's one-hour limit. Test-B is never
released: the original test JSON contains both subsets, so its bytes are parsed by the
guarded loader, but only registered Test-A examples enter tokenization/model inference.

Retain `validation/threshold.json`, `freeze/freeze.json`, `review.json`,
`profile/resource.csv`, `profile/resource.json`, all per-worker provenance/raw samples,
and `test-a/comparison/analysis/report.md` plus results/error tables. Preserve launch and
scheduler logs even when a stage fails. Register actual jobs, device/runtime, hashes,
exposure and outcomes before closing P1-C/P1-D.

The Test-A analysis uses 2,000 class-stratified paired exact-text-cluster bootstrap draws,
seed 20261128 and 95% pointwise percentile intervals for candidate-minus-FP32 differences.
These condition on the recorded model/population; they do not correct multiple comparisons
or measure independent model-training variability. Do not tune against Test-A outcomes.

### Handoff branch: verify the development evidence and export the final analysis

Run the following from the handoff checkout. Keep the Explorer execution snapshot in its
original directory. Extract both development archives as described in the [review packet](evidence/part1-20261130/README.md):

```sh
python scripts/verify_part1_development.py --study-root /path/to/extracted/study
```

For the actual completed comparison, preserve the relative paths between the three runs,
freeze, human review and both development workflows. Point the reporting tool to the
resulting comparison file and give it a fresh output directory:

```sh
python scripts/part1_analysis_pack.py --comparison /path/to/study/test-a/comparison/comparison.json --output outputs/part1-final-analysis
```

With Matplotlib available, this writes PNG and SVG reliability plots with bin counts,
quality and error tables, paired intervals, truncation subgroups, verified development
resource measurements and provenance. The `complete.json` file marks a successful export.
Use `--plot-packages PATH` for a separate plotting installation or `--no-plots` for a
tabular preview. To rehearse offline, use `--comparison tests/fixtures/synthetic/comparison.json`
and a separate output directory. Its outputs carry the synthetic-fixture label.

If your Windows output drive differs from the checkout or the extracted evidence, the
following commands restore the published validation, profiling, release and Test-A
archives to that drive, check their lengths and SHA-256 receipts, and rebuild the tables.
Choose a fresh workspace on a local volume you control. Move the whole workspace together
to keep the relative references in the report usable.

```powershell
python scripts/stage_part1_evidence.py --bundle test-a --output D:/cs5130/part1-replay
python scripts/part1_analysis_pack.py --comparison D:/cs5130/part1-replay/evidence/study/test-a/comparison/comparison.json --output D:/cs5130/part1-replay/report --no-plots
```

For the synthetic rehearsal, copy the complete `tests/fixtures/synthetic/` directory to
the intended output drive and pass its `comparison.json`. To independently check the
published A100 resource receipt in place, run
`python -I docs/evidence/part1-resource-recheck-20261201.py`. Its default only reads
the archive and receipt. Add `--output PATH` to save a new receipt at an unused filename.

[Hari's development handoff](HARI_HANDOFF.md) links the verified figure and raw trials.
The [operator notes](evidence/part1-20261130/test-a-operator.md) specify the actual
Explorer layout and scheduling constraints for this study.

## Part 2: batched cascade, gate study and frozen evaluation

The Part 2 code is in `scripts/`. The analysis commands in this section run offline from
committed, text-free evidence and need only NumPy. The scoring and timing commands need
the inference environment of the Full Part 1 section and a CUDA GPU. Run those through
their Slurm launchers and never on a login node.

### Rebuild the held-out Test-B tables

```sh
mkdir -p outputs/test-b-replay
tar -xzf docs/evidence/part2-freeze-20261204/release-01/release-01.tgz -C outputs/test-b-replay
python scripts/analyze_test_b.py --freeze docs/evidence/part2-freeze-20261204/freeze-02.json --cascade outputs/test-b-replay/release-01/cascade-strict-fp32 --cascade-tf32 outputs/test-b-replay/release-01/cascade-fp32-tf32 --single outputs/test-b-replay/release-01/single-fp16 outputs/test-b-replay/release-01/single-fp32-tf32 outputs/test-b-replay/release-01/single-int8 outputs/test-b-replay/release-01/single-fp32 --role test_b --output outputs/test-b-analysis
python scripts/summarize_cascade_cost.py --cascade outputs/test-b-replay/release-01/cascade-strict-fp32 --single outputs/test-b-replay/release-01/single-fp16 outputs/test-b-replay/release-01/single-fp32-tf32 outputs/test-b-replay/release-01/single-int8 outputs/test-b-replay/release-01/single-fp32 --output outputs/test-b-cost
```

The analysis first verifies the freeze record, its pin in `scripts/release_pin.json` and
the hashes of the frozen scripts, so it stops if one of those files has been edited. The
outputs match the committed copies in
`docs/evidence/part2-freeze-20261204/release-01/analysis/` and `cost/`. The scripts in
that folder's `recomputation/` directory recompute the reported numbers without importing
the analysis code; each states its arguments in its first lines.

### Rebuild the development tables

The commands are listed in the
[Part 2 development evidence](evidence/part2-20261203/README.md#regenerating-the-tables).
They cover the latency and mechanism summaries, the operating-point analysis, the
development headroom, the batched scores, the gate study and the development cost
summary. The gate study recreates the fit in a new output directory. Platform roundoff can change
serialized floats; the verifier compares approved numerical summaries within its existing
1e-12 tolerance and separately checks the original frozen gate hash exactly.

### Scoring and timing on a GPU

Submit each launcher with `sbatch --chdir=<exported code directory>`. All paths are
absolute and the output directory must be new.

| Launcher | What it runs | Arguments |
|---|---|---|
| `scripts/score_batched.sbatch` | Batched FP32, FP16 and INT8 scores for the eligible training and validation rows (`score_batched.py`) | `environment checkpoint assets access partitions raw-dir output mode`, where mode is `smoke` or `full` |
| `scripts/collect_hidden.sbatch` | One INT8 pass that also saves the final hidden state, for the gate study's representation features | `environment checkpoint assets access partitions raw-dir output [limit]` |
| `scripts/measure_cascade_cost.sbatch` | The cascade and the single-model policies, timed on the same batches (`measure_cascade_cost.py`) | Development parts `a` to `d`: `environment checkpoint assets access partitions raw-dir output part low-threshold [gate.json]`. Frozen parts: `environment checkpoint assets access partitions raw-dir output part freeze.json freeze-sha256` |

The gate is then fitted and studied offline from the batched scores:

```sh
python scripts/study_gate.py --batched <output directory of score_batched.sbatch> --low t0-pad1024-s0 --output outputs/gate-study
```

The frozen parts of `measure_cascade_cost.sbatch` take every setting from the freeze
record. `rehearsal` runs the frozen configuration on the eligible validation rows and
does not open Test-B. `release` is the single Test-B release. It was run once, on
December 4, 2026 (RES-021); it leaves a marker that refuses a second release, and it must
not be submitted again. `scripts/heldout.py` is the only loader that returns Test-B rows,
and only to a command that carries the SHA-256 of the freeze file and the explicit
`--release-test-b` flag. The commands, paths and hashes of each job that was run are in
[EXPERIMENT_REGISTER](EXPERIMENT_REGISTER.md).
