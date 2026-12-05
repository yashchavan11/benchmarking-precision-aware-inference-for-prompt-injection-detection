# Part 2 development evidence, December 3, 2026

Evidence for the P2-A work in session S-20261203-01 (decision D-015). Everything here is
development evidence. No held-out data was read to produce it, and Test-B stays sealed.
All files are text-free: no prompt text is included.

| Folder | What it holds | Records |
|---|---|---|
| `latency/run-01/` | Raw per-variant output of the latency diagnostic (job 12373822): batch and length grid, per-layer attribution, per-step cost of one INT8 layer call, operator counts, the timing-only validation replicate, GPU inventory and utilization samples | R-P2-A-20261203-01, V-055 |
| `latency/summary-01/` | Tables computed from run 01 | RES-010, RES-011 |
| `latency/run-02/`, `latency/summary-02/` | Clean rerun with the profiler last (job 12374805) | V-055, V-060 |
| `latency/mechanism-01/`, `latency/mechanism-summary-01/` | Follow-up INT8 mechanism checks (job 12379531): detection-only threshold, direct timing of the outlier multiply, fixed-batch-size composition test, outlier counts on validation requests, and the same treatments without the cuBLAS workspace setting | R-P2-A-20261203-04, RES-010, RES-011, RES-015, V-060 |
| `latency/scaling-01/`, `latency/scaling-summary-01/` | Layer-level INT8 scaling sweep on synthetic tensors (job 12387478), with and without the cuBLAS workspace setting | R-P2-A-20261203-07, RES-017, V-062 |
| `latency/tf32-01/` | TF32 sensitivity of the FP32 cost baseline (job 12387681): the latency grid for FP32 with TF32 enabled and for strict FP32 in the same job | R-P2-A-20261203-06, RES-016, V-061 |
| `operating-point/` | Operating-point analysis of the published Test-A predictions | RES-012, V-056 |
| `development/` | Paired FP32 / FP16 / INT8 scores for eligible validation and training (`development-scores.tgz` with `receipt.json`), the benefit characterization (`headroom/`) and the benefit signal check (`signal-*/`) | R-P2-A-20261203-02, RES-013, V-057 |
| `batched/` | Batched FP32 / FP16 / INT8 development scores under padded and exact-length batching, INT8 outlier thresholds and batch compositions (`batched-scores-full-01.tgz` with `receipt.json`), and the analysis (`analysis/`) | R-P2-A-20261203-05, RES-018, V-063 |
| `batched/gate-study-t0/`, `batched/gate-study-t0-representation/` | Gate study for the outlier-off INT8 model: confidence band, learned gates and oracles, with the fitted gates (`gate.json`). The second folder adds representation features; the hidden states it was fitted on are not stored here (hashes in R-P2-A-20261204-01) | RES-019, V-064, V-065 |
| `cost/` | Integrated cascade cost on development rows: two archives of cost records with a receipt, and summaries for the learned gate (escalating to strict FP32 and to FP32 with TF32) and for the first, band-only measurement at three batch sizes | R-P2-A-20261204-02, RES-020, V-066 |
| `cpu-probe/` | Raw record and summary of the CPU INT8 feasibility probe | R-P2-A-20261203-03, RES-014, V-058 |
| `slurm-accounting.txt` | Scheduler accounting for the jobs | EXPERIMENT_REGISTER |

## Regenerating the tables

None of these commands needs a GPU, model weights or credentials. Each writes to a new
output directory.

```sh
python scripts/summarize_latency_diagnostic.py --input docs/evidence/part2-20261203/latency/run-01 --output outputs/latency-summary-new
python scripts/summarize_int8_mechanism.py --input docs/evidence/part2-20261203/latency/mechanism-01 --output outputs/int8-mechanism-new
python scripts/analyze_operating_point.py --output outputs/operating-point-new
python scripts/summarize_cpu_probe.py --input docs/evidence/part2-20261203/cpu-probe/probe.json --output outputs/cpu-probe-new
```

The development analyses read the extracted score archive
(`development/development-scores.tgz`; extract it into a new empty directory). The signal
check needs NumPy:

```sh
python scripts/analyze_development_headroom.py --input <extracted>/full-01 --output outputs/development-headroom-new
python scripts/analyze_benefit_signal.py --input <extracted>/full-01 --output outputs/benefit-signal-new --low int8 --high fp32
```

The batched analysis reads both extracted archives (`batched/batched-scores-full-01.tgz`
and the development scores above):

```sh
python scripts/analyze_batched_scores.py --batched <extracted batched>/full-01 --batch-one <extracted>/full-01 --output outputs/batched-analysis-new
python scripts/study_gate.py --batched <extracted batched>/full-01 --low t0-pad1024-s0 --output outputs/gate-study-new
```

The cost summaries read the extracted cost archives (`cost/cascade-cost-01.tgz`, parts a
and b; `cost/cascade-cost-02.tgz`, parts c and d):

```sh
python scripts/summarize_cascade_cost.py --cascade <cost-02>/part-c-01/cascade-gate-16384 --single <cost-01>/part-a-01/fp16-16384 <cost-01>/part-a-01/fp32-tf32-16384 <cost-02>/part-c-01/int8-16384 <cost-02>/part-d-01/fp32-16384 --output outputs/cost-summary-new
```

The committed summaries in `cost/` were written by an earlier version of this script.
The current version, the one frozen for the Test-B evaluation, prints two more columns
(the per-trial range and the escalation check) and separate rows for single models
timed in their own process. So its output is not byte-identical to the committed
summary. Every cell the two tables share is the same: on December 5, 2026 all 160 cells
of `cost/summary-learned-gate-strict-fp32/cascade_cost.md` were compared with the
regenerated table and none differed (V-070). Every other command in this section
reproduces its committed files byte for byte.

## Reading the latency records

- Each `r1-*.json` is one variant in a fresh process: `grid` (batch and length sweep),
  `batch_one_detail` (attribution, outlier activity, per-step cost, operator profile) and
  `validation_replicate`. Each `r2-*.json` is a second, shorter process for the same
  variant with no profiler.
- In run 01 the profiler ran inside `batch_one_detail`. Forwards are 15 to 17% slower for
  the rest of a process after that. Use the grid, the 64-token detail and the `r2-*`
  replicates; do not use run 01's 512-token detail or `r1-*` validation replicates for
  latency claims. Run 02 profiles last, so all of its phases are clean.
- Every record in `run-01`, `run-02` and most of `mechanism-01` was taken with
  `CUBLAS_WORKSPACE_CONFIG=:4096:8`, as in Part 1. The `*-no-cublas-workspace` records
  show what that setting costs (RES-015).
- `int8-t0`, `nf4` and `fp16-sdpa` are diagnostic variants. They are not study treatments.
