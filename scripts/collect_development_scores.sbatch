#!/bin/bash
#SBATCH --job-name=pai-devscores
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=01:00:00
#SBATCH --output=devscores-%j.out
#SBATCH --error=devscores-%j.err
# Development score collection (scripts/collect_development_scores.py) for Part 2.
# Same allocation shape and thread settings as scripts/run_part1.sbatch.
# Submit with --chdir=<exported code directory>. Arguments:
#   environment checkpoint assets access partitions raw-dir output mode precision [precision ...]
# mode is "smoke" (first 16 rows of each role) or "full". Roles: validation, then training.
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -ge 9 || { echo 'Expected at least 9 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" access="$4" partitions="$5" raw="$6" output="$7" mode="$8"
shift 8
case "$mode" in smoke|full) ;; *) echo 'mode must be smoke or full' >&2; exit 2 ;; esac
for path in "$checkpoint" "$assets" "$access" "$partitions" "$raw" "$output"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
done
test -x "$python" || exit 2
umask 077
mkdir -p "$output" || exit 2
readonly launch="$output/launch-${SLURM_JOB_ID}"
mkdir "$launch" || exit 2
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$run_root"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$launch/offline-cache"
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE
export PAI_SOURCE_COMMIT="$(cat "$run_root/../source-commit.txt" 2>/dev/null || echo unknown)"

"$python" -m pip freeze > "$launch/environment-lock.txt" 2>&1
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$launch/gpu-inventory.csv"
lscpu > "$launch/lscpu.txt" 2>&1

limit=()
[ "$mode" = smoke ] && limit=(--limit 16)
status=0
for precision in "$@"; do
  for role in eligible_validation eligible_training; do
    label="$role-$precision"
    echo "$(date -u +%FT%TZ) start $label" >> "$launch/sequence.txt"
    "$python" scripts/collect_development_scores.py --role "$role" --precision "$precision" \
      --run-id "p2a-dev-$role-$precision-$SLURM_JOB_ID" --assets "$assets" --checkpoint "$checkpoint" \
      --access "$access" --partitions "$partitions" --raw-dir "$raw" \
      --output "$output/$label" "${limit[@]}" > "$launch/$label.log" 2>&1
    code=$?
    echo "$(date -u +%FT%TZ) end $label exit=$code" >> "$launch/sequence.txt"
    [ "$code" -eq 0 ] || status=1
  done
done
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$launch/accounting-at-end.txt" 2>&1
exit "$status"
