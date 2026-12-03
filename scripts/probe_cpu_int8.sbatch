#!/bin/bash
#SBATCH --job-name=pai-cpuprobe
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=00:40:00
#SBATCH --output=cpuprobe-%j.out
#SBATCH --error=cpuprobe-%j.err
# Exploratory CPU INT8 feasibility probe (scripts/probe_cpu_int8.py). CPU only, no GPU.
# Submit with --chdir=<exported code directory> and a --constraint for the CPU family.
# Arguments: environment checkpoint assets output mode [access partitions raw-dir]
set -uo pipefail
test -n "${SLURM_JOB_ID:-}"
test "$#" -eq 5 || test "$#" -eq 8 || { echo 'Expected 5 or 8 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" output="$4" mode="$5"
case "$mode" in smoke|full) ;; *) echo 'mode must be smoke or full' >&2; exit 2 ;; esac
test -x "$python" || exit 2
test ! -e "$output" || { echo 'Output directory must be new.' >&2; exit 2; }
umask 077
mkdir "$output" || exit 2
extra=()
[ "$#" -eq 8 ] && extra=(--access "$6" --partitions "$7" --raw-dir "$8")
[ "$mode" = smoke ] && extra+=(--smoke)
set +u
source /etc/profile
set -u
module load python/3.13.5
cd "$run_root"
readonly threads="${SLURM_CPUS_PER_TASK:-8}"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$output/offline-cache" CUDA_VISIBLE_DEVICES=""
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS="$threads" MKL_NUM_THREADS="$threads"
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN HF_TOKEN_PATH PYTHONOPTIMIZE
lscpu > "$output/lscpu.txt" 2>&1
"$python" scripts/probe_cpu_int8.py --checkpoint "$checkpoint" --assets "$assets" --output "$output/probe.json" \
  --threads "$threads" "${extra[@]}" > "$output/probe.log" 2>&1
code=$?
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$code"
