#!/bin/bash
#SBATCH --job-name=pai-mech
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:30:00
#SBATCH --output=mech-%j.out
#SBATCH --error=mech-%j.err
# Follow-up INT8 mechanism checks (scripts/diagnose_int8_mechanism.py). Same allocation
# shape and thread settings as scripts/run_part1.sbatch.
# Submit with --chdir=<exported code directory>. Arguments:
#   environment checkpoint assets output mode access partitions raw-dir
# mode is "smoke" (tiny check of every code path) or "full".
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 8 || { echo 'Expected 8 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" output="$4" mode="$5"
case "$mode" in smoke|full) ;; *) echo 'mode must be smoke or full' >&2; exit 2 ;; esac
for path in "$1" "$checkpoint" "$assets" "$output" "$6" "$7" "$8"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
done
test -x "$python" || exit 2
test ! -e "$output" || { echo 'Output directory must be new.' >&2; exit 2; }
umask 077
mkdir "$output" || exit 2
readonly data=(--access "$6" --partitions "$7" --raw-dir "$8")
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$run_root"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$output/offline-cache"
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE

nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$output/gpu-inventory.csv"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv > "$output/gpu-other-processes-at-start.csv" 2>&1
uptime > "$output/uptime-at-start.txt" 2>&1
cp "$run_root/../source-commit.txt" "$output/source-commit.txt" 2>/dev/null || true

status=0
run_variant() {
  local label="$1" variant="$2"; shift 2
  local flags=()
  [ "$mode" = smoke ] && flags=(--smoke)
  echo "$(date -u +%FT%TZ) start $label" >> "$output/sequence.txt"
  "$@" "$python" scripts/diagnose_int8_mechanism.py --variant "$variant" --checkpoint "$checkpoint" --assets "$assets" \
    --output "$output/$label.json" "${flags[@]}" "${data[@]}" > "$output/$label.log" 2>&1
  local code=$?
  echo "$(date -u +%FT%TZ) end $label exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
}

for variant in fp16 int8 int8-thigh int8-t0; do
  run_variant "$variant" "$variant" env
done
# Same INT8 treatment without the cuBLAS workspace setting, as an environment sensitivity check.
run_variant int8-no-cublas-workspace int8 env -u CUBLAS_WORKSPACE_CONFIG
if [ "$mode" = full ]; then
  # The smoke run showed INT8 faster without that setting, so the floating-point treatments are checked too.
  run_variant fp32 fp32 env
  run_variant fp16-no-cublas-workspace fp16 env -u CUBLAS_WORKSPACE_CONFIG
  run_variant fp32-no-cublas-workspace fp32 env -u CUBLAS_WORKSPACE_CONFIG
  # Second INT8 and FP16 processes at the end as a drift check.
  run_variant int8-repeat int8 env
  run_variant fp16-repeat fp16 env
fi
uptime > "$output/uptime-at-end.txt" 2>&1
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
