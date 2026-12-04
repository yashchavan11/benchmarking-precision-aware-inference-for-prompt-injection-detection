#!/bin/bash
#SBATCH --job-name=pai-hidden
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:15:00
#SBATCH --output=hidden-%j.out
#SBATCH --error=hidden-%j.err
# One batched INT8 pass (outlier path off, primary batching, seed 0) over the eligible
# development rows that also saves the final hidden state at the last position, for the
# gate study's representation features (scripts/score_batched.py --save-hidden).
# Submit with --chdir=<exported code directory>. Arguments:
#   environment checkpoint assets access partitions raw-dir output [limit]
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 7 || test "$#" -eq 8 || { echo 'Expected 7 or 8 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" access="$4" partitions="$5" raw="$6" output="$7"
for path in "$1" "$checkpoint" "$assets" "$access" "$partitions" "$raw" "$output"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
done
test -x "$python" || exit 2
test ! -e "$output" || { echo 'Output directory must be new.' >&2; exit 2; }
umask 077
mkdir "$output" || exit 2
limit=()
[ "$#" -eq 8 ] && limit=(--limit "$8")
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
echo "$PAI_SOURCE_COMMIT" > "$output/source-commit.txt"
echo "$(date -u +%FT%TZ) start int8" >> "$output/sequence.txt"
"$python" scripts/score_batched.py --precision int8 --output "$output/int8" --assets "$assets" --checkpoint "$checkpoint" \
  --access "$access" --partitions "$partitions" --raw-dir "$raw" --passes 0:1024:0 --save-hidden "${limit[@]}" > "$output/int8.log" 2>&1
code=$?
echo "$(date -u +%FT%TZ) end int8 exit=$code" >> "$output/sequence.txt"
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$code"
