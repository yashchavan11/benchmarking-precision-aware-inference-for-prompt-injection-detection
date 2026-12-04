#!/bin/bash
#SBATCH --job-name=pai-cost
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:45:00
#SBATCH --output=cost-%j.out
#SBATCH --error=cost-%j.err
# Integrated cascade cost on development rows (scripts/measure_cascade_cost.py). Same
# allocation shape and thread settings as scripts/run_part1.sbatch, including the cuBLAS
# workspace setting (D-016). Submit with --chdir=<exported code directory>. Arguments:
#   environment checkpoint assets access partitions raw-dir output part low-threshold
# part is "smoke", "a" (16,384-token batches: cascade, FP16 alone, FP32 with TF32 alone)
# or "b" (4,096-token batches and batch one: where the cascade is expected to lose).
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 9 || { echo 'Expected 9 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" access="$4" partitions="$5" raw="$6" output="$7" part="$8" low="$9"
case "$part" in smoke|a|b) ;; *) echo 'part must be smoke, a or b' >&2; exit 2 ;; esac
for path in "$1" "$checkpoint" "$assets" "$access" "$partitions" "$raw" "$output"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
done
test -x "$python" || exit 2
test ! -e "$output" || { echo 'Output directory must be new.' >&2; exit 2; }
umask 077
mkdir "$output" || exit 2
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$run_root"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$output/offline-cache"
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE
export PAI_SOURCE_COMMIT="$(cat "$run_root/../source-commit.txt" 2>/dev/null || echo unknown)"

nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$output/gpu-inventory.csv"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv > "$output/gpu-other-processes-at-start.csv" 2>&1
uptime > "$output/uptime-at-start.txt" 2>&1
echo "$PAI_SOURCE_COMMIT" > "$output/source-commit.txt"

status=0
measure() {
  local label="$1"; shift
  echo "$(date -u +%FT%TZ) start $label" >> "$output/sequence.txt"
  "$python" scripts/measure_cascade_cost.py --output "$output/$label" --assets "$assets" --checkpoint "$checkpoint" \
    --access "$access" --partitions "$partitions" --raw-dir "$raw" --low-threshold "$low" --int8-threshold 0 "$@" \
    > "$output/$label.log" 2>&1
  local code=$?
  echo "$(date -u +%FT%TZ) end $label exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
}
case "$part" in
  smoke)
    measure cascade-16384 --mode cascade --limit 96 --trials 1
    measure fp32-tf32-16384 --mode single --precision fp32-tf32 --limit 96 --trials 1
    measure cascade-batch-one --mode cascade --limit 48 --trials 1 --max-rows 1 --roles eligible_validation ;;
  a)
    measure cascade-16384 --mode cascade --trials 3
    measure fp16-16384 --mode single --precision fp16 --trials 3
    measure fp32-tf32-16384 --mode single --precision fp32-tf32 --trials 3 ;;
  b)
    measure cascade-4096 --mode cascade --trials 2 --token-budget 4096
    measure cascade-batch-one --mode cascade --trials 2 --max-rows 1 --roles eligible_validation
    measure fp32-tf32-4096 --mode single --precision fp32-tf32 --trials 2 --token-budget 4096
    measure fp16-4096 --mode single --precision fp16 --trials 2 --token-budget 4096 ;;
esac
uptime > "$output/uptime-at-end.txt" 2>&1
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
