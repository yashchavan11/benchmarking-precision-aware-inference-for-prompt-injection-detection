#!/bin/bash
#SBATCH --job-name=pai-diagv
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:20:00
#SBATCH --output=diagv-%j.out
#SBATCH --error=diagv-%j.err
# Full latency diagnostic (scripts/diagnose_latency.py) for a chosen list of variants, on
# the fixed benign passage only: no dataset row is read. Same allocation shape and thread
# settings as scripts/run_part1.sbatch. Submit with --chdir=<exported code directory>.
# Arguments: environment checkpoint assets output variant [variant ...]
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -ge 5 || { echo 'Expected at least 5 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" output="$4"
shift 4
for path in "$python" "$checkpoint" "$assets" "$output"; do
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

nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$output/gpu-inventory.csv"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv > "$output/gpu-other-processes-at-start.csv" 2>&1
uptime > "$output/uptime-at-start.txt" 2>&1
cp "$run_root/../source-commit.txt" "$output/source-commit.txt" 2>/dev/null || true

status=0
for variant in "$@"; do
  echo "$(date -u +%FT%TZ) start $variant" >> "$output/sequence.txt"
  "$python" scripts/diagnose_latency.py --variant "$variant" --checkpoint "$checkpoint" --assets "$assets" \
    --output "$output/r1-$variant.json" > "$output/r1-$variant.log" 2>&1
  code=$?
  echo "$(date -u +%FT%TZ) end $variant exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
done
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
