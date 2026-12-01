#!/bin/bash
#SBATCH --job-name=pai-part1
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing,gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:30:00
#SBATCH --output=part1-%j.out
#SBATCH --error=part1-%j.err
# Submit from the recorded git-archive snapshot, with logs outside it. Defaults:
# validation sharing,gpu/A100/30min; profile override --time=01:00:00;
# Test-A override --partition=gpu --time=02:00:00 (see USAGE).
# These are candidate ceilings, not runtime guarantees or experiment authorization.
# Arguments:
# environment stage plan plan-sha assets checkpoint access partitions raw-dir output [freeze freeze-sha]
set -euo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 10 || test "$#" -eq 12
readonly run_root="$(pwd -P)"
readonly inference_python="$1/bin/python" stage="$2" plan="$3" plan_sha="$4"
readonly assets="$5" checkpoint="$6" access="$7" partitions="$8" raw_sources="$9" output="${10}"
case "$stage:$#" in
  validate:10|profile:10|test-a:12) ;;
  *) echo 'Use validate/profile with 10 arguments, or test-a with its freeze and hash.' >&2; exit 2 ;;
esac
for path in "$1" "$plan" "$assets" "$checkpoint" "$access" "$partitions" "$raw_sources" "$output"; do
  [[ "$path" = /* ]] || { echo 'Use absolute input/output paths.' >&2; exit 2; }
done
[[ "$plan_sha" =~ ^[0-9a-f]{64}$ ]]
case "$output/" in "$run_root/"*) echo 'Keep run outputs outside the immutable snapshot.' >&2; exit 2 ;; esac
test -x "$inference_python"
test ! -e "$output"
test -f "$run_root/snapshot.json"
umask 077
readonly launch="${output}.launch-${SLURM_JOB_ID}"
mkdir "$launch"
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$run_root"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$launch/offline-cache"
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE
"$inference_python" scripts/part1_snapshot.py check "$run_root" > "$launch/snapshot-check.json"
"$inference_python" -m pip check > "$launch/pip-check.txt" 2>&1
"$inference_python" -m pip freeze > "$launch/environment-lock.txt"
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$launch/gpu-inventory.csv"
"$inference_python" -m unittest discover -s tests -v > "$launch/tests.txt" 2>&1
freeze_args=()
if [ "$#" -eq 12 ]; then
  [[ "${11}" = /* && "${12}" =~ ^[0-9a-f]{64}$ ]]
  freeze_args=(--freeze "${11}" --freeze-sha256 "${12}")
fi
"$inference_python" -m precision_benchmark.study_workflow \
  --stage "$stage" --plan "$plan" --plan-sha256 "$plan_sha" \
  --assets "$assets" --checkpoint "$checkpoint" --access "$access" \
  --partitions "$partitions" --raw-dir "$raw_sources" --output "$output" "${freeze_args[@]}"
