#!/bin/bash
#SBATCH --job-name=pai-cost
#SBATCH --account=cs5130.202710
#SBATCH --partition=sharing
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:a100:1
#SBATCH --time=01:00:00
#SBATCH --output=cost-%j.out
#SBATCH --error=cost-%j.err
# Integrated cascade cost on development rows (scripts/measure_cascade_cost.py). Same
# allocation shape and thread settings as scripts/run_part1.sbatch, including the cuBLAS
# workspace setting (D-016). Submit with --chdir=<exported code directory>. Arguments:
#   environment checkpoint assets access partitions raw-dir output part low-threshold [gate.json]
# Parts with the confidence band as the only routing rule (first measurement):
#   "smoke"; "a" (16,384-token batches: cascade, FP16 alone, FP32 with TF32 alone);
#   "b" (4,096-token batches and batch one: where the cascade is expected to lose).
# Parts with the learned gate of gate.json as the routing rule and the band as baseline:
#   "smoke2"; "c" (escalation to strict FP32, INT8 alone, and an exact-length pass of the
#   low model); "d" (escalation to FP32 with TF32 enabled, and strict FP32 alone).
# Parts of the frozen evaluation (D-019). Every setting comes from the freeze record, so
# the ninth and tenth arguments are the freeze file and its SHA-256 instead:
#   environment checkpoint assets access partitions raw-dir output part freeze.json freeze-sha256
#   "rehearsal" runs the frozen configuration on the eligible validation rows and does not
#   open Test-B. "release" is the single Test-B release; submit it once. Both run the same
#   six measurements in the same order and stop at the first one that fails.
#   Recovery only (D-019 item 10): an eleventh argument, a comma-separated list of
#   measurement names, runs just those measurements. It is for a measurement that has no
#   complete record after a failed job; a measurement with a complete record is not rerun.
#   A full release leaves a marker beside the staged Test-B identities. A second full
#   release from the same inputs is refused, and a recovery needs that marker.
set -uo pipefail
test -n "${SLURM_JOB_ID:-}" || { echo 'Run under Slurm.' >&2; exit 2; }
test "$#" -ge 9 && test "$#" -le 11 || { echo 'Expected 9 to 11 arguments.' >&2; exit 2; }
readonly run_root="$(pwd -P)"
readonly python="$1/bin/python" checkpoint="$2" assets="$3" access="$4" partitions="$5" raw="$6" output="$7" part="$8" low="$9"
readonly gate="${10:-}" only="${11:-}"
readonly measurements="cascade-strict-fp32 cascade-fp32-tf32 single-fp16 single-fp32-tf32 single-int8 single-fp32"
target=()
case "$part" in smoke|a|b) ;; smoke2|c|d) test -f "$gate" || { echo 'This part needs a gate file.' >&2; exit 2; } ;;
  rehearsal|release)
    # Here "$low" is the freeze file and "$gate" its SHA-256.
    [[ "$low" = /* ]] && test -f "$low" || { echo 'A frozen part needs the absolute path of the freeze file.' >&2; exit 2; }
    [[ "$gate" =~ ^[0-9a-f]{64}$ ]] || { echo 'A frozen part needs the SHA-256 of the freeze file.' >&2; exit 2; }
    if [ "$part" = release ]; then target=(--release-test-b); else target=(--rehearsal-role eligible_validation); fi
    if [ "$#" -eq 11 ]; then
      # An empty or malformed list must never mean "everything": that would run the whole release again.
      [[ "$only" =~ ^[a-z0-9-]+(,[a-z0-9-]+)*$ ]] || { echo 'The measurement list must be comma-separated measurement names.' >&2; exit 2; }
      for name in ${only//,/ }; do
        [[ " $measurements " = *" $name "* ]] || { echo "Unknown measurement: $name" >&2; exit 2; }
      done
    fi ;;
  *) echo 'part must be smoke, a, b, smoke2, c, d, rehearsal or release' >&2; exit 2 ;; esac
case "$part" in rehearsal|release) ;; *) test "$#" -le 10 || { echo 'Only a frozen part takes a measurement list.' >&2; exit 2; } ;; esac
for path in "$1" "$checkpoint" "$assets" "$access" "$partitions" "$raw" "$output"; do
  [[ "$path" = /* ]] || { echo 'Use absolute paths.' >&2; exit 2; }
done
test -x "$python" || exit 2
test ! -e "$output" || { echo 'Output directory must be new.' >&2; exit 2; }
umask 077
if [ "$part" = release ]; then
  readonly marker="$partitions/test-b-release-started.txt"
  if [ -z "$only" ]; then
    ( set -o noclobber; echo "job $SLURM_JOB_ID started $(date -u +%FT%TZ) output $output" > "$marker" ) 2>/dev/null       || { echo 'A Test-B release has already been started from these inputs; only a recovery with a measurement list may follow.' >&2; exit 2; }
  else
    test -f "$marker" || { echo 'A measurement list is for recovery after a started release.' >&2; exit 2; }
    echo "job $SLURM_JOB_ID recovery of $only started $(date -u +%FT%TZ) output $output" >> "$marker"
  fi
fi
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
# Either variable would change TF32 below the flags the scripts set.
unset TORCH_ALLOW_TF32_CUBLAS_OVERRIDE NVIDIA_TF32_OVERRIDE
# Bytecode is never written, and is read only from this new, empty directory: a stale cache cannot run in place of a source file.
export PYTHONPYCACHEPREFIX="$output/pycache"
# The hash of the script Slurm is executing (its spooled copy). A frozen run requires it to be the frozen launcher.
export PAI_LAUNCHER_SHA256="$(sha256sum "$0" | cut -d' ' -f1)"
printf '%s
' "${PYTHONPATH:-}" > "$output/pythonpath-at-start.txt"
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
# One measurement of the frozen evaluation. No setting is passed: the script takes them all from the freeze.
frozen() {
  local label="$1"; shift
  if [ -n "$only" ] && [[ ",$only," != *",$label,"* ]]; then
    echo "$(date -u +%FT%TZ) not requested $label" >> "$output/sequence.txt"; return
  fi
  [ "$status" -eq 0 ] || { echo "$(date -u +%FT%TZ) skipped $label after an earlier failure" >> "$output/sequence.txt"; return; }
  echo "$(date -u +%FT%TZ) start $label" >> "$output/sequence.txt"
  "$python" scripts/measure_cascade_cost.py --output "$output/$label" --assets "$assets" --checkpoint "$checkpoint"     --access "$access" --partitions "$partitions" --raw-dir "$raw" --freeze "$low" --freeze-sha "$gate" "${target[@]}" "$@"     > "$output/$label.log" 2>&1
  local code=$?
  echo "$(date -u +%FT%TZ) end $label exit=$code" >> "$output/sequence.txt"
  [ "$code" -eq 0 ] || status=1
}
case "$part" in
  rehearsal|release)
    echo "$part ${only:-all measurements}" > "$output/frozen-part.txt"
    frozen cascade-strict-fp32 --mode cascade
    frozen cascade-fp32-tf32 --mode cascade --high-tf32
    frozen single-fp16 --mode single --precision fp16
    frozen single-fp32-tf32 --mode single --precision fp32-tf32
    frozen single-int8 --mode single --precision int8
    frozen single-fp32 --mode single --precision fp32 ;;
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
  smoke2)
    measure cascade-gate-16384 --mode cascade --limit 96 --trials 2 --gate "$gate" --bands 1.5
    measure cascade-gate-tf32-16384 --mode cascade --limit 96 --trials 2 --gate "$gate" --bands 1.5 --high-tf32
    measure int8-16384 --mode single --precision int8 --limit 96 --trials 1 ;;
  c)
    measure cascade-gate-16384 --mode cascade --trials 4 --gate "$gate" --bands 1.5
    measure int8-16384 --mode single --precision int8 --trials 3
    echo "$(date -u +%FT%TZ) start int8-exact-length" >> "$output/sequence.txt"
    "$python" scripts/score_batched.py --precision int8 --output "$output/int8-exact-length" --assets "$assets"       --checkpoint "$checkpoint" --access "$access" --partitions "$partitions" --raw-dir "$raw" --passes 0:0:0       > "$output/int8-exact-length.log" 2>&1 || status=1
    echo "$(date -u +%FT%TZ) end int8-exact-length" >> "$output/sequence.txt" ;;
  d)
    measure cascade-gate-tf32-16384 --mode cascade --trials 4 --gate "$gate" --bands 1.5 --high-tf32
    measure fp32-16384 --mode single --precision fp32 --trials 2 ;;
esac
uptime > "$output/uptime-at-end.txt" 2>&1
sacct -j "$SLURM_JOB_ID" -X --format=JobID,Partition,NodeList,AllocTRES%60,Elapsed,State > "$output/accounting-at-end.txt" 2>&1
exit "$status"
