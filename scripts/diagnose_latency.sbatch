#!/bin/bash
#SBATCH --job-name=pai-diag
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:45:00
#SBATCH --output=diag-%j.out
#SBATCH --error=diag-%j.err
# Exploratory latency diagnostic (scripts/diagnose_latency.py). Same allocation shape and
# thread settings as scripts/run_part1.sbatch so numbers are comparable with RES-008.
# Submit with --chdir=<exported code directory>. Arguments:
#   environment checkpoint assets output mode [access partitions raw-dir]
# mode is "smoke" (tiny check of every code path) or "full".
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 5 || test "$#" -eq 8 || { echo 'Expected 5 or 8 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" output="$4" mode="$5"
case "$mode" in smoke|full) ;; *) echo 'mode must be smoke or full' >&2; exit 2 ;; esac
for path in "$1" "$checkpoint" "$assets" "$output"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
done
test -x "$python" || exit 2
test ! -e "$output" || { echo 'Output directory must be new.' >&2; exit 2; }
umask 077
mkdir "$output" || exit 2
replicate=()
if [ "$#" -eq 8 ]; then
  replicate=(--access "$6" --partitions "$7" --raw-dir "$8")
fi
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$run_root"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$output/offline-cache"
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE

"$python" -m pip freeze > "$output/environment-lock.txt" 2>&1
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$output/gpu-inventory.csv"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv > "$output/gpu-other-processes-at-start.csv" 2>&1
lscpu > "$output/lscpu.txt" 2>&1
git -C "$run_root" rev-parse HEAD > "$output/source-commit.txt" 2>/dev/null || cp "$run_root/../source-commit.txt" "$output/source-commit.txt" 2>/dev/null || true
nvidia-smi --query-gpu=timestamp,utilization.gpu,utilization.memory,memory.used --format=csv -lms 250 > "$output/gpu-utilization.csv" &
readonly sampler=$!

status=0
run_variant() {
  local label="$1" variant="$2"; shift 2
  echo "$(date -u +%FT%TZ) start $label" >> "$output/sequence.txt"
  "$python" scripts/diagnose_latency.py --variant "$variant" --checkpoint "$checkpoint" --assets "$assets" \
    --output "$output/$label.json" "$@" > "$output/$label.log" 2>&1
  local code=$?
  echo "$(date -u +%FT%TZ) end $label exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
}

if [ "$mode" = smoke ]; then
  for variant in fp16 int8 int8-t0 nf4 fp16-sdpa fp32; do
    run_variant "smoke-$variant" "$variant" --smoke "${replicate[@]}"
  done
else
  # Round 1: full grid and batch-one detail. Round 2: reversed order, batch-one only, as a drift check.
  for variant in fp32 fp16 int8 int8-t0 nf4 fp16-sdpa; do
    run_variant "r1-$variant" "$variant" "${replicate[@]}"
  done
  for variant in int8 fp16 fp32; do
    run_variant "r2-$variant" "$variant" --quick "${replicate[@]}"
  done
fi
kill "$sampler" 2>/dev/null
wait "$sampler" 2>/dev/null
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
