"""Hareeshwar's independent recheck of the A100 repeated-profiling archive (V-053).

Stdlib only. Reads docs/evidence/part1-20261130/profiling-evidence.tgz in memory (no
extraction), recomputes resource statistics from the 18 raw trial measurement
files, and checks the archive's aggregate CSV, the rounded HARI_HANDOFF / RES-008
values and the retained V-053 receipt. No project module, model or GPU is used.

Run from the repository root:
    python -I docs/evidence/part1-resource-recheck-20261201.py
The default run is read-only. Use --output PATH to save a separate, fresh receipt.
"""
import argparse
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import tarfile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "docs/evidence/part1-20261130/profiling-evidence.tgz"
ARCHIVE_SHA256 = "bcf59d4ca68b117c07c1c94ddcb302884a4f74ef1606e9d0f610b5c11ece06af"
RETAINED_RECEIPT = Path(__file__).with_suffix(".json")
PRECISIONS = ("fp32", "fp16", "int8")
TRIALS = range(6)
BANDS = ((1, 128), (129, 512), (513, 1024))
MIB = 2 ** 20
# Values quoted in HARI_HANDOFF.md / RES-008 (rounded as published).
PUBLISHED = {
    "fp32": {"fwd": (29.21, 37.83), "e2e": (29.84, 39.08), "rate": 31.45, "range": (31.32, 31.63), "peak": 2482.78},
    "fp16": {"fwd": (31.10, 31.70), "e2e": (31.82, 32.67), "rate": 31.32, "range": (31.02, 31.54), "peak": 1321.42},
    "int8": {"fwd": (107.75, 110.76), "e2e": (108.46, 112.04), "rate": 9.26, "range": (9.20, 9.32), "peak": 932.40},
}


def nearest_rank(values, fraction):
    ordered = sorted(values)
    return ordered[math.ceil(fraction * len(ordered)) - 1]


def recompute():
    checks = []

    def check(name, condition):
        checks.append({"check": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    raw = ARCHIVE.read_bytes()
    check("archive sha256 matches handoff", hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA256)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        def load(name):
            return json.loads(tar.extractfile(name).read())
        resource_csv = list(csv.DictReader(io.StringIO(tar.extractfile("study/profile/resource.csv").read().decode())))
        trials = {p: [] for p in PRECISIONS}
        schedule, devices, start_order = None, set(), {}
        for t in TRIALS:
            starts = {}
            for p in PRECISIONS:
                base = f"study/profile/trial-{t}-{p}/"
                m, env, ex = load(base + "measurements.json"), load(base + "environment.json"), load(base + "execution.json")
                devices.add((env.get("gpu_name"), env.get("gpu_uuid"), env.get("allocation_id")))
                rows = [(s["example_id"], s["effective_tokens"]) for s in m["samples"]]
                schedule = schedule or rows
                check(f"trial {t} {p}: same 128 inputs/lengths/order", rows == schedule and len(rows) == 128)
                check(f"trial {t} {p}: batch size 1", all(s["batch_size"] == 1 for s in m["samples"]))
                check(f"trial {t} {p}: recorded rate = n / wall window",
                      abs(len(rows) / m["wall_seconds"] - m["throughput_examples_per_second"]) < 1e-9)
                check(f"trial {t} {p}: two warm-up passes over every measured shape",
                      m["warmup"]["passes"] == 2 and m["warmup"]["requests"] == 256
                      and set(m["warmup"]["effective_shapes"]) == {n for _, n in rows})
                starts[p] = ex.get("started_at_utc")
                trials[p].append(m)
            start_order[t] = sorted(PRECISIONS, key=starts.get)
    check("one GPU and allocation for all 18 trials", len(devices) == 1)
    check("treatment order rotates across trials", len({tuple(o) for o in start_order.values()}) == 3)

    csv_by = {row["precision"]: row for row in resource_csv}
    summary = {}
    for p in PRECISIONS:
        ms = trials[p]
        fwd = [s["forward_seconds"] * 1e3 for m in ms for s in m["samples"]]
        e2e = [s["end_to_end_seconds"] * 1e3 for m in ms for s in m["samples"]]
        rates = [len(m["samples"]) / m["wall_seconds"] for m in ms]
        aggregate = sum(len(m["samples"]) for m in ms) / math.fsum(m["wall_seconds"] for m in ms)
        peak = max(m["memory"]["peak_allocated_bytes"] for m in ms) / MIB
        bands = {}
        for low, high in BANDS:
            values = [s["end_to_end_seconds"] * 1e3 for m in ms for s in m["samples"] if low <= s["effective_tokens"] <= high]
            distinct = len({s["example_id"] for s in ms[0]["samples"] if low <= s["effective_tokens"] <= high})
            bands[f"{low}-{high}"] = {"distinct_inputs": distinct, "timed_requests": len(values),
                                      "median_ms": statistics.median(values), "p95_ms": nearest_rank(values, 0.95)}
        row = {"timed_requests": len(fwd),
               "forward_median_ms": statistics.median(fwd), "forward_p95_ms": nearest_rank(fwd, 0.95),
               "end_to_end_median_ms": statistics.median(e2e), "end_to_end_p95_ms": nearest_rank(e2e, 0.95),
               "median_e2e_minus_forward_ms": statistics.median(a - b for a, b in zip(e2e, fwd)),
               "aggregate_requests_per_s": aggregate, "trial_rate_min": min(rates), "trial_rate_max": max(rates),
               "trial_rate_cv_percent": statistics.stdev(rates) / statistics.mean(rates) * 100,
               "peak_allocated_mib": peak, "length_bands_end_to_end": bands}
        c = csv_by[p]
        check(f"{p}: matches archive resource.csv",
              all(abs(row[a] - float(c[b])) < 1e-9 for a, b in (
                  ("forward_median_ms", "forward_median_ms"), ("forward_p95_ms", "forward_p95_ms"),
                  ("end_to_end_median_ms", "end_to_end_median_ms"), ("end_to_end_p95_ms", "end_to_end_p95_ms"),
                  ("aggregate_requests_per_s", "end_to_end_examples_per_second"),
                  ("peak_allocated_mib", "peak_allocated_mib"))))
        pub = PUBLISHED[p]
        check(f"{p}: matches published handoff values (2 dp)",
              (round(row["forward_median_ms"], 2), round(row["forward_p95_ms"], 2)) == pub["fwd"]
              and (round(row["end_to_end_median_ms"], 2), round(row["end_to_end_p95_ms"], 2)) == pub["e2e"]
              and round(aggregate, 2) == pub["rate"]
              and (round(min(rates), 2), round(max(rates), 2)) == pub["range"]
              and round(peak, 2) == pub["peak"])
        summary[p] = row
    lengths = [n for _, n in schedule]
    return {
        "scope": ("Independent stdlib recheck of the retained A100 profiling archive by Hareeshwar's workstream "
                  "(Claude Code-assisted). Arithmetic/consistency only; no new measurement."),
        "archive": {"path": "docs/evidence/part1-20261130/profiling-evidence.tgz", "sha256": ARCHIVE_SHA256},
        "workload": {"distinct_inputs": len(schedule), "distinct_lengths": len(set(lengths)),
                     "length_min": min(lengths), "length_median": statistics.median(lengths),
                     "length_max": max(lengths), "device": list(sorted(devices)[0]),
                     "trial_start_order": {str(t): o for t, o in start_order.items()}},
        "ratios_vs_fp32": {p: {"peak_allocated": summary[p]["peak_allocated_mib"] / summary["fp32"]["peak_allocated_mib"],
                               "end_to_end_median": summary[p]["end_to_end_median_ms"] / summary["fp32"]["end_to_end_median_ms"],
                               "aggregate_rate": summary[p]["aggregate_requests_per_s"] / summary["fp32"]["aggregate_requests_per_s"]}
                           for p in PRECISIONS},
        "treatments": summary,
        "checks": checks,
        "all_passed": all(c["passed"] for c in checks),
    }


def main():
    parser = argparse.ArgumentParser(description="Verify the retained V-053 A100 resource receipt.")
    parser.add_argument("--output", type=Path, help="Optional new JSON file for this recheck.")
    args = parser.parse_args()

    result = recompute()
    retained = json.loads(RETAINED_RECEIPT.read_text(encoding="utf-8"))
    del retained["generated_utc"]
    if json.dumps(retained, sort_keys=True) != json.dumps(result, sort_keys=True):
        raise ValueError(f"Recomputed evidence differs from {RETAINED_RECEIPT.name}")

    if args.output is not None:
        result["generated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        data = json.dumps(result, indent=2, sort_keys=True) + "\n"
        stream = args.output.open("x", encoding="utf-8", newline="\n")
        try:
            with stream:
                stream.write(data)
        except OSError:
            args.output.unlink()
            raise
        print(f"Wrote fresh receipt to {args.output}")
    print(f"{len(result['checks'])} checks passed. Recomputed evidence matches {RETAINED_RECEIPT.name}.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, AssertionError) as error:
        raise SystemExit(f"Resource recheck failed: {error}") from error
