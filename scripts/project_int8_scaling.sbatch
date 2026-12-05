#!/bin/bash
#SBATCH --job-name=pai-scale
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=00:20:00
#SBATCH --output=scale-%j.out
#SBATCH --error=scale-%j.err
# Layer-level INT8 scaling sweep (scripts/project_int8_scaling.py). Synthetic tensors only:
# no checkpoint, tokenizer or dataset is read. Same allocation shape and thread settings as
# scripts/run_part1.sbatch. Submit with --chdir=<exported code directory>. Arguments:
#   environment output mode
# mode is "smoke" or "full". Each mode runs once with the Part 1 cuBLAS workspace setting
# and once without it (RES-015).
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 3 || { echo 'Expected 3 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" output="$2" mode="$3"
case "$mode" in smoke|full) ;; *) echo 'mode must be smoke or full' >&2; exit 2 ;; esac
[[ "$1" = /* && "$output" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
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
export PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 CUBLAS_WORKSPACE_CONFIG=:4096:8
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE

nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,compute_mode --format=csv > "$output/gpu-inventory.csv"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv > "$output/gpu-other-processes-at-start.csv" 2>&1
uptime > "$output/uptime-at-start.txt" 2>&1
cp "$run_root/../source-commit.txt" "$output/source-commit.txt" 2>/dev/null || true

flags=()
[ "$mode" = smoke ] && flags=(--smoke)
status=0
run() {
  local label="$1"; shift
  echo "$(date -u +%FT%TZ) start $label" >> "$output/sequence.txt"
  "$@" "$python" scripts/project_int8_scaling.py --output "$output/$label.json" "${flags[@]}" > "$output/$label.log" 2>&1
  local code=$?
  echo "$(date -u +%FT%TZ) end $label exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
}
run with-cublas-workspace env
run without-cublas-workspace env -u CUBLAS_WORKSPACE_CONFIG
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
