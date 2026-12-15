#!/bin/bash
#SBATCH --job-name=pai-rehearse
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=01:00:00
#SBATCH --output=rehearsal-%j.out
#SBATCH --error=rehearsal-%j.err
# Run the unchanged frozen launcher on validation, then analyse within this allocation.
set -euo pipefail
[[ -n "${SLURM_JOB_ID:-}" ]] || { echo 'Run under Slurm.' >&2; exit 2; }
[[ "$#" -eq 7 ]] || { echo 'Expected: environment checkpoint assets access partitions raw-dir NEW-output' >&2; exit 2; }
readonly root="$(pwd -P)" python="$1/bin/python" output="$7"
for path in "$@"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths for all arguments.' >&2; exit 2; }
done
[[ -x "$python" && ! -e "$output" ]] || { echo 'Need an executable inference Python and a new output directory.' >&2; exit 2; }
for path in "$2" "$3" "$4" "$5" "$6"; do
  [[ -e "$path" ]] || { echo "Missing input: $path" >&2; exit 2; }
done
readonly freeze="$root/docs/evidence/part2-freeze-20261204/freeze-02.json"
[[ -f "$freeze" && -f "$root/scripts/measure_cascade_cost.sbatch" ]] || { echo 'Submit with --chdir set to the repository root.' >&2; exit 2; }
umask 077
mkdir "$output"
trap 'code=$?; if [[ "$code" -eq 0 ]]; then echo complete; else echo "failed exit=$code"; fi > "$output/status.txt"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
set +u
source /etc/profile
set -u
module load python/3.13.5
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH PYTHONHOME PYTHONOPTIMIZE
readonly freeze_sha="$(sha256sum "$freeze" | cut -d' ' -f1)"
readonly measurements="$output/measurements"
bash "$root/scripts/measure_cascade_cost.sbatch" "$1" "$2" "$3" "$4" "$5" "$6" \
  "$measurements" rehearsal "$freeze" "$freeze_sha" > "$output/measurements.log" 2>&1
singles=("$measurements/single-fp16" "$measurements/single-fp32-tf32" "$measurements/single-int8" "$measurements/single-fp32")
"$python" "$root/scripts/analyze_test_b.py" --freeze "$freeze" --role eligible_validation \
  --cascade "$measurements/cascade-strict-fp32" --cascade-tf32 "$measurements/cascade-fp32-tf32" \
  --single "${singles[@]}" --output "$output/analysis" > "$output/analysis.log" 2>&1
"$python" "$root/scripts/summarize_cascade_cost.py" --cascade "$measurements/cascade-strict-fp32" \
  --single "${singles[@]}" --output "$output/cost" > "$output/cost.log" 2>&1
"$python" "$root/scripts/summarize_cascade_cost.py" --cascade "$measurements/cascade-fp32-tf32" \
  --single "${singles[@]}" --output "$output/cost-tf32" > "$output/cost-tf32.log" 2>&1
