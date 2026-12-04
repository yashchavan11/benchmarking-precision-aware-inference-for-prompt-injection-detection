"""Tables from the integrated cascade cost measurement (scripts/measure_cascade_cost.py).

Reads the cost.json records of one batching budget (a cascade record, and optionally
single-model records for FP16 and FP32 with TF32 enabled measured on the same rows and
batches) and writes cascade_cost.json and cascade_cost.md. Times are medians over the
trials of each record. Standard library only; no GPU, weights or credentials.
"""
import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PURPOSE = "part2_cascade_cost_measurement"
CHECK_BANDS = ("0.0", "1000000000.0")


def load(path, mode):
    record = json.loads((Path(path) / "cost.json").read_bytes())
    if record.get("purpose") != PURPOSE or record.get("status") != "complete" or record.get("mode") != mode:
        raise ValueError(f"Not a complete {mode} cost record: {path}")
    if record.get("limited_to_first_rows") is not None:
        raise ValueError(f"Row-limited smoke record cannot be summarized: {path}")
    return record


def scores(path, role, key):
    rows = [json.loads(line) for line in (Path(path) / f"predictions-{role}.jsonl").read_text(encoding="utf-8").splitlines() if line]
    return {row["example_id"]: row[key] for row in rows}


def summarize(cascade_path, single_paths):
    cascade = load(cascade_path, "cascade")
    frozen = cascade["frozen_fp32_threshold"]
    singles = {}
    for path in single_paths:
        record = load(path, "single")
        if record["batching"] != cascade["batching"]:
            raise ValueError(f"Single-model record uses another batching policy: {path}")
        singles[record["precision"]] = (path, record)
    tf32 = bool(cascade["high"]["tf32_matmul"])
    high_name = "FP32 with TF32 enabled" if tf32 else "strict FP32"
    result = dict(schema_version=1, purpose="part2_cascade_cost_summary", batching=cascade["batching"],
                  low=cascade["low"], high=cascade["high"], high_name=high_name, gate=cascade.get("gate"), trials=cascade["trials"],
                  cublas_workspace_config=cascade["cublas_workspace_config"], gpu=cascade["environment"]["gpu_name"],
                  memory_after_loading_low_bytes=cascade["memory_after_loading_low"]["allocated_bytes"],
                  memory_after_loading_both_bytes=cascade["memory_after_loading_both"]["allocated_bytes"], roles={})
    for role, block in cascade["roles"].items():
        trials = block["trials"]
        median = lambda key: statistics.median(t[key] for t in trials)
        fp32_time = median("high_forward_seconds")
        fp32_reference = scores(cascade_path, role, "fp32_score")

        def single_peak(precision, role):
            if precision not in singles or role not in singles[precision][1]["roles"]:
                return None
            return max(t["peak_allocated_bytes"] for t in singles[precision][1]["roles"][role]["trials"])

        rows = [dict(policy="Always-" + high_name, forward_seconds=fp32_time, time_relative_to_fp32=1.0, route_rate=None,
                     accuracy=trials[0]["always_fp32"]["accuracy"], macro_f1=trials[0]["always_fp32"]["macro_f1"],
                     decisions_differing_from_fp32=[0] * len(trials),
                     wall_time_relative_to_fp32=1.0,
                     peak_allocated_bytes=single_peak("fp32-tf32" if tf32 else "fp32", role), note="timed with the low model also resident; "
                     "peak from a separate single-model process when available")]
        for precision, label in (("fp32-tf32", "Always-FP32 with TF32 enabled"), ("fp16", "Always-FP16")):
            if precision not in singles or role not in singles[precision][1]["roles"] or (tf32 and precision == "fp32-tf32"):
                continue
            path, record = singles[precision]
            item = record["roles"][role]
            own = scores(path, role, "score")
            if set(own) != set(fp32_reference):
                raise ValueError(f"{precision} was not measured on the same rows")
            rows.append(dict(policy=label, forward_seconds=item["median_forward_seconds"],
                             time_relative_to_fp32=item["median_forward_seconds"] / fp32_time, route_rate=None,
                             wall_time_relative_to_fp32=item["median_wall_seconds"] / median("high_wall_seconds"),
                             accuracy=item["quality_trial_0"]["accuracy"], macro_f1=item["quality_trial_0"]["macro_f1"],
                             decisions_differing_from_fp32=[sum(int(own[k] >= frozen) != int(v >= frozen) for k, v in fp32_reference.items())],
                             peak_allocated_bytes=max(t["peak_allocated_bytes"] for t in item["trials"]),
                             note="separate process, this model alone"))
        low_time = median("low_forward_seconds")
        rows.append(dict(policy="Always-INT8, outlier threshold %g" % cascade["low"]["int8_outlier_threshold"],
                         forward_seconds=low_time, time_relative_to_fp32=statistics.median(t["always_low_time_relative_to_always_fp32"] for t in trials),
                         route_rate=0.0, accuracy=trials[0]["always_low"]["accuracy"], macro_f1=trials[0]["always_low"]["macro_f1"],
                         decisions_differing_from_fp32=[t["always_low"]["decisions_differing_from_fp32"] for t in trials],
                         wall_time_relative_to_fp32=median("low_wall_seconds") / median("high_wall_seconds"),
                         peak_allocated_bytes=single_peak("int8", role), note="timed with FP32 also resident; peak from a separate "
                         "single-model process when available"))
        def is_band(key):
            try:
                float(key)
                return True
            except ValueError:
                return False

        keys = [k for k in trials[0]["bands"] if k not in CHECK_BANDS]
        for band in sorted((k for k in keys if not is_band(k)), key=lambda k: int(k.split("<=")[1])) + sorted(filter(is_band, keys), key=float):
            items = [t["bands"][band] for t in trials]
            label = ("Gated, confidence band %s logits (baseline)" % band if is_band(band) else
                     "Gated, learned gate (threshold for at most %s differing, out of fold)" % band.split("<=")[1])
            rows.append(dict(policy=label,
                             forward_seconds=statistics.median(i["cascade_forward_seconds"] for i in items),
                             time_relative_to_fp32=statistics.median(i["time_relative_to_always_fp32"] for i in items),
                             wall_time_relative_to_fp32=statistics.median(i["wall_time_relative_to_always_fp32"] for i in items),
                             time_relative_to_fp32_range=[min(i["time_relative_to_always_fp32"] for i in items),
                                                          max(i["time_relative_to_always_fp32"] for i in items)],
                             route_rate=statistics.median(i["route_rate"] for i in items),
                             accuracy=items[0]["accuracy"], macro_f1=items[0]["macro_f1"],
                             decisions_differing_from_fp32=[i["decisions_differing_from_fp32"] for i in items],
                             peak_allocated_bytes=max(i.get("cascade_peak_allocated_bytes", i["memory"]["peak_allocated_bytes"]) for i in items),
                             escalated_decisions_differing_from_the_full_high_pass=[
                                 i.get("escalated_decisions_differing_from_the_full_high_pass") for i in items],
                             note="both models resident; peak over the low pass and the escalation pass"
                             if "cascade_peak_allocated_bytes" in items[0] else "both models resident; peak of the escalation pass only"))
        by_policy = {row["policy"]: row for row in rows}
        for row in rows:
            for other, key in (("Always-FP16", "time_relative_to_fp16"), ("Always-FP32 with TF32 enabled", "time_relative_to_fp32_tf32")):
                if tf32 and key == "time_relative_to_fp32_tf32":
                    row[key] = row["time_relative_to_fp32"]
                    continue
                row[key] = row["forward_seconds"] / by_policy[other]["forward_seconds"] if other in by_policy else None
        checks = [t["checks"] for t in trials if "checks" in t]
        result["roles"][role] = dict(rows=block["rows"], policies=rows, consistency_checks=checks,
                                     fp32_forward_seconds_by_trial=[t["high_forward_seconds"] for t in trials],
                                     low_forward_seconds_by_trial=[t["low_forward_seconds"] for t in trials])
    return result


def markdown(result):
    b = result["batching"]
    out = ["# Integrated cascade cost on development rows", "",
           "Batches of up to %d tokens and %d rows (%s). Low model: INT8 with outlier threshold %g at operating threshold %.6f. "
           "High model, for escalations and as the reference: %s. GPU %s, cuBLAS workspace setting %s, %d trials; times are "
           "medians of the summed synchronized forward times, and a gated time includes the gate itself." % (
               b["token_budget"], b["max_rows"], b["policy"], result["low"]["int8_outlier_threshold"],
               result["low"]["operating_threshold"], result["high_name"], result["gpu"], result["cublas_workspace_config"] or "unset",
               result["trials"]), "",
           "Allocated GPU memory after loading: low model alone %.0f MiB, both models %.0f MiB." % (
               result["memory_after_loading_low_bytes"] / 2 ** 20, result["memory_after_loading_both_bytes"] / 2 ** 20), ""]
    ratio = lambda v: "n/a" if v is None else "%.2f" % v
    for role, block in result["roles"].items():
        out += ["## %s (%d rows)" % (role, block["rows"]), "",
                "| Policy | Route rate | Forward time (s) | Time vs always-%s | Wall time vs always-%s | Time vs FP32 with TF32 | Time vs FP16 "
                "| Accuracy | Macro-F1 | Decisions differing from always-%s, by trial | Peak allocated (MiB) |" % (
                    result["high_name"], result["high_name"], result["high_name"]),
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for row in block["policies"]:
            out.append("| %s | %s | %.2f | %.2f | %s | %s | %s | %.4f | %.4f | %s | %s |" % (
                row["policy"], "n/a" if row["route_rate"] is None else "%.1f%%" % (100 * row["route_rate"]), row["forward_seconds"],
                row["time_relative_to_fp32"], ratio(row.get("wall_time_relative_to_fp32")), ratio(row["time_relative_to_fp32_tf32"]),
                ratio(row["time_relative_to_fp16"]),
                row["accuracy"], row["macro_f1"], ", ".join(str(v) for v in row["decisions_differing_from_fp32"]),
                "n/a" if row["peak_allocated_bytes"] is None else "%.0f" % (row["peak_allocated_bytes"] / 2 ** 20)))
        if block["consistency_checks"]:
            out += ["", "Consistency checks (no escalation equals always-INT8; full escalation equals always-FP32): %s." % (
                "passed in every trial" if all(all(c.values()) for c in block["consistency_checks"]) else "FAILED")]
        out.append("")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cascade", type=Path, required=True, help="folder holding a cascade-mode cost.json")
    parser.add_argument("--single", type=Path, nargs="*", default=[], help="folders holding single-mode cost.json records")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = summarize(args.cascade, args.single)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "cascade_cost.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "cascade_cost.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
