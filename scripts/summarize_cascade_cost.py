"""Tables from the integrated cascade cost measurement (scripts/measure_cascade_cost.py).

Reads the cost.json records of one batching budget (a cascade record, and optionally
single-model records measured on the same rows and batches in their own processes) and
writes cascade_cost.json and cascade_cost.md. The heading says what was measured: the
data role, and whether the records come from the frozen configuration (a rehearsal on
development data, or the held-out release).

Cost statistic. A policy's time is the median over trials of its summed synchronized
forward time (for a gated policy: the low pass, the gate itself and the escalation pass).
Its relative time is that median divided by the median for the always-high model in the
cascade process. The lowest and highest per-trial ratio are given beside it for policies
timed in that process. A single-model record is timed in its own process, so its ratio
compares two processes; the high model's own-process row shows how much that matters.

Standard library only; no GPU, weights or credentials.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PURPOSE = "part2_cascade_cost_measurement"
CHECK_BANDS = ("0.0", "1000000000.0")
SINGLE_LABELS = (("fp32", "Always-FP32 strict (own process)"), ("fp32-tf32", "Always-FP32 with TF32 enabled (own process)"),
                 ("fp16", "Always-FP16 (own process)"), ("int8", "Always-INT8, outlier path off (own process)"))


def load(path, mode):
    record = json.loads((Path(path) / "cost.json").read_bytes())
    if record.get("purpose") != PURPOSE or record.get("status") != "complete" or record.get("mode") != mode:
        raise ValueError(f"Not a complete {mode} cost record: {path}")
    if record.get("limited_to_first_rows") is not None:
        raise ValueError(f"Row-limited smoke record cannot be summarized: {path}")
    for name, expected in (record.get("files") or {}).items():
        if hashlib.sha256((Path(path) / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"A score file differs from the hash its run recorded: {Path(path) / name}")
    return record


def tag(record):
    """Which freeze and which data a record belongs to; None for a development measurement outside the freeze."""
    freeze = record.get("freeze")
    return None if not freeze else (freeze["sha256"], freeze["held_out_release"], freeze["rehearsal_role"])


def scores(path, role, key):
    rows = [json.loads(line) for line in (Path(path) / f"predictions-{role}.jsonl").read_text(encoding="utf-8").splitlines() if line]
    return {row["example_id"]: row[key] for row in rows}


def is_band(key):
    try:
        float(key)
        return True
    except ValueError:
        return False


def summarize(cascade_path, single_paths):
    cascade = load(cascade_path, "cascade")
    frozen, low_threshold = cascade["frozen_fp32_threshold"], cascade["low"]["operating_threshold"]
    singles = {}
    for path in single_paths:
        record = load(path, "single")
        if record["batching"] != cascade["batching"] or tag(record) != tag(cascade) or record["precision"] in singles:
            raise ValueError(f"Single-model record repeats a model or uses another batching policy, freeze or data role: {path}")
        if record["precision"] == "int8" and record["int8_outlier_threshold"] != cascade["low"]["int8_outlier_threshold"]:
            raise ValueError(f"The INT8 record uses another outlier threshold than the cascade's low model: {path}")
        singles[record["precision"]] = (path, record)
    tf32 = bool(cascade["high"]["tf32_matmul"])
    high_name = "FP32 with TF32 enabled" if tf32 else "strict FP32"
    freeze = cascade.get("freeze")
    result = dict(schema_version=2, purpose="part2_cascade_cost_summary", batching=cascade["batching"],
                  freeze=freeze, held_out=bool(freeze and freeze["held_out_release"]),
                  statistic="median over trials of the summed forward time, divided by the always-high median of the cascade process",
                  low=cascade["low"], high=cascade["high"], high_name=high_name, gate=cascade.get("gate"), trials=cascade["trials"],
                  cublas_workspace_config=cascade["cublas_workspace_config"], gpu=cascade["environment"]["gpu_name"],
                  memory_after_loading_low_bytes=cascade["memory_after_loading_low"]["allocated_bytes"],
                  memory_after_loading_both_bytes=cascade["memory_after_loading_both"]["allocated_bytes"], roles={})
    for role, block in cascade["roles"].items():
        trials = block["trials"]
        median = lambda key: statistics.median(t[key] for t in trials)
        fp32_time, fp32_wall = median("high_forward_seconds"), median("high_wall_seconds")
        reference = scores(cascade_path, role, "fp32_score")
        if len(reference) != block["rows"]:
            raise ValueError(f"The cascade's score file does not hold every row of {role}")

        def single_peak(precision):
            if precision not in singles or role not in singles[precision][1]["roles"]:
                return None
            return max(t["peak_allocated_bytes"] for t in singles[precision][1]["roles"][role]["trials"])

        rows = [dict(key="always_high", policy="Always-%s (in the cascade process)" % high_name, forward_seconds=fp32_time,
                     time_relative_to_fp32=1.0, time_relative_to_fp32_range=[1.0, 1.0], wall_time_relative_to_fp32=1.0, route_rate=None,
                     accuracy=trials[0]["always_fp32"]["accuracy"], macro_f1=trials[0]["always_fp32"]["macro_f1"],
                     decisions_differing_from_fp32=[0] * len(trials),
                     peak_allocated_bytes=single_peak("fp32-tf32" if tf32 else "fp32"),
                     note="timed with the low model also resident; peak from its own single-model process when available")]
        for precision, label in SINGLE_LABELS:
            if precision not in singles or role not in singles[precision][1]["roles"]:
                continue
            path, record = singles[precision]
            item = record["roles"][role]
            own = scores(path, role, "score")
            if set(own) != set(reference) or item.get("batch_plan_sha256") != block.get("batch_plan_sha256"):
                raise ValueError(f"{precision} was not measured on the same rows and batches")
            cut = low_threshold if precision == "int8" else frozen
            rows.append(dict(key="single:" + precision, policy=label, forward_seconds=item["median_forward_seconds"],
                             time_relative_to_fp32=item["median_forward_seconds"] / fp32_time, time_relative_to_fp32_range=None,
                             wall_time_relative_to_fp32=item["median_wall_seconds"] / fp32_wall, route_rate=None,
                             accuracy=item["quality_trial_0"]["accuracy"], macro_f1=item["quality_trial_0"]["macro_f1"],
                             decisions_differing_from_fp32=[sum(int(own[k] >= cut) != int(v >= frozen) for k, v in reference.items())],
                             peak_allocated_bytes=max(t["peak_allocated_bytes"] for t in item["trials"]),
                             note="its own process, this model alone; the ratio compares two processes"))
        low_time = median("low_forward_seconds")
        low_ratios = [t["always_low_time_relative_to_always_fp32"] for t in trials]
        rows.append(dict(key="always_low", policy="Always-INT8, outlier threshold %g (in the cascade process)" % cascade["low"]["int8_outlier_threshold"],
                         forward_seconds=low_time, time_relative_to_fp32=low_time / fp32_time,
                         time_relative_to_fp32_range=[min(low_ratios), max(low_ratios)],
                         wall_time_relative_to_fp32=median("low_wall_seconds") / fp32_wall,
                         route_rate=0.0, accuracy=trials[0]["always_low"]["accuracy"], macro_f1=trials[0]["always_low"]["macro_f1"],
                         decisions_differing_from_fp32=[t["always_low"]["decisions_differing_from_fp32"] for t in trials],
                         peak_allocated_bytes=single_peak("int8"),
                         note="timed with FP32 also resident; peak from its own single-model process when available"))
        keys = [k for k in trials[0]["bands"] if k not in CHECK_BANDS]
        for band in sorted((k for k in keys if not is_band(k)), key=lambda k: int(k.split("<=")[1])) + sorted(filter(is_band, keys), key=float):
            items = [t["bands"][band] for t in trials]
            label = ("Gated, confidence band %s logits (baseline)" % band if is_band(band) else
                     "Gated, learned gate (threshold for at most %s differing, out of fold)" % band.split("<=")[1])
            forward = statistics.median(i["cascade_forward_seconds"] for i in items)
            ratios = [i["time_relative_to_always_fp32"] for i in items]
            rows.append(dict(key=band, policy=label, forward_seconds=forward, time_relative_to_fp32=forward / fp32_time,
                             median_of_per_trial_ratios=statistics.median(ratios), time_relative_to_fp32_range=[min(ratios), max(ratios)],
                             wall_time_relative_to_fp32=statistics.median(i["cascade_wall_seconds"] for i in items) / fp32_wall,
                             selection_seconds=statistics.median(i["selection_seconds"] for i in items),
                             route_rate=statistics.median(i["route_rate"] for i in items),
                             rows_escalated=[i["routed"] for i in items],
                             accuracy=items[0]["accuracy"], macro_f1=items[0]["macro_f1"],
                             decisions_differing_from_fp32=[i["decisions_differing_from_fp32"] for i in items],
                             peak_allocated_bytes=max(i["cascade_peak_allocated_bytes"] if "cascade_peak_allocated_bytes" in i
                                                      else i["memory"]["peak_allocated_bytes"] for i in items),
                             escalated_decisions_differing_from_the_full_high_pass=[
                                 i.get("escalated_decisions_differing_from_the_full_high_pass") for i in items],
                             note="both models resident; peak over the low pass and the escalation pass"
                             if "cascade_peak_allocated_bytes" in items[0] else "both models resident; peak of the escalation pass only"))
        by_key = {row["key"]: row for row in rows}
        for row in rows:
            fp16, with_tf32 = by_key.get("single:fp16"), by_key.get("single:fp32-tf32")
            row["time_relative_to_fp16"] = row["forward_seconds"] / fp16["forward_seconds"] if fp16 else None
            # In a cascade whose high model runs with TF32, the in-process reference already is FP32 with TF32.
            row["time_relative_to_fp32_tf32"] = row["time_relative_to_fp32"] if tf32 else (
                row["forward_seconds"] / with_tf32["forward_seconds"] if with_tf32 else None)
        checks = [t["checks"] for t in trials if "checks" in t]
        result["roles"][role] = dict(rows=block["rows"], policies=rows, consistency_checks=checks,
                                     fp32_forward_seconds_by_trial=[t["high_forward_seconds"] for t in trials],
                                     low_forward_seconds_by_trial=[t["low_forward_seconds"] for t in trials])
    return result


def heading(result):
    freeze = result.get("freeze")
    if not freeze:
        return "# Integrated cascade cost on development rows"
    if result["held_out"]:
        return "# Integrated cascade cost of the frozen evaluation: Test-B, held out (freeze %s)" % freeze["sha256"][:12]
    return "# Integrated cascade cost: REHEARSAL of the frozen configuration on %s (development data; freeze %s)" % (
        freeze["rehearsal_role"], freeze["sha256"][:12])


def markdown(result):
    b = result["batching"]
    out = [heading(result), "",
           "Batches of up to %d tokens and %d rows (%s). Low model: INT8 with outlier threshold %g at operating threshold %.6f. "
           "High model, for escalations and as the reference: %s. GPU %s, cuBLAS workspace setting %s, %d trials." % (
               b["token_budget"], b["max_rows"], b["policy"], result["low"]["int8_outlier_threshold"],
               result["low"]["operating_threshold"], result["high_name"], result["gpu"], result["cublas_workspace_config"] or "unset",
               result["trials"]), "",
           "A time is the median over trials of the summed synchronized forward time; a gated time includes the low pass, the gate "
           "itself and the escalation pass. A relative time is that median divided by the always-high median of the cascade process; "
           "the range is the lowest and highest per-trial ratio. A row marked \"own process\" was timed alone in a separate process, "
           "so its ratio compares two processes. For every row, \"Time vs FP16\" divides by the median of FP16's own process, and so "
           "does \"Time vs FP32 with TF32\" unless the cascade's own high model runs with TF32. The peak memory of the two always-rows "
           "of the cascade process is that model's peak in its own process, where it is alone on the GPU. \"n/a\" means the record "
           "needed for that cell was not supplied.", "",
           "Allocated GPU memory after loading: low model alone %.0f MiB, both models %.0f MiB." % (
               result["memory_after_loading_low_bytes"] / 2 ** 20, result["memory_after_loading_both_bytes"] / 2 ** 20), ""]
    ratio = lambda v: "n/a" if v is None else "%.2f" % v
    spread = lambda v: "n/a" if v is None else "%.2f to %.2f" % tuple(v)
    for role, block in result["roles"].items():
        out += ["## %s (%d rows)" % (role, block["rows"]), "",
                "| Policy | Route rate | Forward time (s) | Time vs always-%s | Per-trial range | Wall time vs always-%s | Time vs FP32 with TF32 "
                "| Time vs FP16 | Accuracy | Macro-F1 | Decisions differing from always-%s, by trial "
                "| Of those: escalated rows deciding differently from the full pass, by trial | Peak allocated (MiB) |" % (
                    result["high_name"], result["high_name"], result["high_name"]),
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for row in block["policies"]:
            mismatched = row.get("escalated_decisions_differing_from_the_full_high_pass")
            out.append("| %s | %s | %.2f | %.2f | %s | %s | %s | %s | %.4f | %.4f | %s | %s | %s |" % (
                row["policy"], "n/a" if row["route_rate"] is None else "%.1f%%" % (100 * row["route_rate"]), row["forward_seconds"],
                row["time_relative_to_fp32"], spread(row.get("time_relative_to_fp32_range")), ratio(row.get("wall_time_relative_to_fp32")),
                ratio(row["time_relative_to_fp32_tf32"]), ratio(row["time_relative_to_fp16"]),
                row["accuracy"], row["macro_f1"], ", ".join(str(v) for v in row["decisions_differing_from_fp32"]),
                "" if mismatched is None else ", ".join("n/a" if v is None else str(v) for v in mismatched),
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
