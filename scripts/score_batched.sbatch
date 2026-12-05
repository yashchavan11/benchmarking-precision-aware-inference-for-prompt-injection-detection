#!/bin/bash
#SBATCH --job-name=pai-batched
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:59:00
#SBATCH --output=batched-%j.out
#SBATCH --error=batched-%j.err
# Batched development scoring (scripts/score_batched.py), eligible validation and training
# rows only. Same allocation shape and thread settings as scripts/run_part1.sbatch,
# including the cuBLAS workspace setting (D-016). Submit with --chdir=<exported code
# directory>. Arguments:
#   environment checkpoint assets access partitions raw-dir output mode
# mode is "smoke" (first 96 rows of each role, a few passes) or "full".
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 8 || { echo 'Expected 8 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" access="$4" partitions="$5" raw="$6" output="$7" mode="$8"
case "$mode" in smoke|full) ;; *) echo 'mode must be smoke or full' >&2; exit 2 ;; esac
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

# Passes are threshold:max_pad:seed. max_pad 1024 is the length-sorted padded policy,
# max_pad 0 the exact-length policy. Seeds change which rows share a batch.
if [ "$mode" = smoke ]; then
  limit=(--limit 96)
  float_passes=(none:1024:0 none:0:0)
  int8_passes=(6.0:1024:0 0:1024:0 12:1024:1)
else
  limit=()
  float_passes=(none:1024:0 none:0:0 none:1024:1)
  # Most important first: the study treatment under both policies and five batch
  # compositions, the outlier path off, then other outlier thresholds.
  int8_passes=(6.0:1024:0 6.0:0:0 0:1024:0 6.0:1024:1 6.0:1024:2 6.0:1024:3 6.0:1024:4 0:1024:1
               12:1024:0 8:1024:0 16:1024:0 24:1024:0 10:1024:0 48:1024:0)
fi
status=0
score() {
  local precision="$1"; shift
  echo "$(date -u +%FT%TZ) start $precision" >> "$output/sequence.txt"
  "$python" scripts/score_batched.py --precision "$precision" --output "$output/$precision" --assets "$assets" \
    --checkpoint "$checkpoint" --access "$access" --partitions "$partitions" --raw-dir "$raw" \
    "${limit[@]}" --passes "$@" > "$output/$precision.log" 2>&1
  local code=$?
  echo "$(date -u +%FT%TZ) end $precision exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
}
score fp32 "${float_passes[@]}"
score fp16 "${float_passes[@]}"
score int8 "${int8_passes[@]}"
uptime > "$output/uptime-at-end.txt" 2>&1
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
