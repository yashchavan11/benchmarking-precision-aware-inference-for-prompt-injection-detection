#!/bin/bash
#SBATCH --job-name=pai-part1
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:l40s:1
#SBATCH --time=02:00:00
#SBATCH --output=part1-%j.out
#SBATCH --error=part1-%j.err
# Run from a clean repository checkout. Arguments:
# environment stage plan plan-sha assets checkpoint access partitions raw-dir output [freeze freeze-sha]
set -euo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 10 || test "$#" -eq 12
readonly inference_python="$1/bin/python" stage="$2" plan="$3" plan_sha="$4"
readonly assets="$5" checkpoint="$6" access="$7" partitions="$8" raw_sources="$9" output="${10}"
test -x "$inference_python"
test ! -e "$output"
umask 077
set +u
source /etc/profile
set -u
module load python/3.13.5
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE
"$inference_python" -m pip check
"$inference_python" -m unittest discover -s tests
freeze_args=()
if [ "$#" -eq 12 ]; then
  freeze_args=(--freeze "${11}" --freeze-sha256 "${12}")
fi
"$inference_python" -m precision_benchmark.study_workflow \
  --stage "$stage" --plan "$plan" --plan-sha256 "$plan_sha" \
  --assets "$assets" --checkpoint "$checkpoint" --access "$access" \
  --partitions "$partitions" --raw-dir "$raw_sources" --output "$output" "${freeze_args[@]}"
