"""Tables from the follow-up INT8 mechanism checks (scripts/diagnose_int8_mechanism.py).

Reads the per-process JSON records of one job and writes int8_mechanism.json and
int8_mechanism.md. Standard library only; no GPU, weights or credentials.
"""
import argparse
import json
from pathlib import Path

ORDER = ("fp32", "fp16", "int8-t0", "int8-thigh", "int8", "fp32-no-cublas-workspace", "fp16-no-cublas-workspace",
         "int8-no-cublas-workspace", "int8-repeat", "fp16-repeat")
COMPARISONS = ("alone_vs_eight_copies", "alone_vs_companions_a", "companions_a_vs_companions_b",
               "companions_a_vs_same_companions_reordered")


def ms(seconds):
    return 1e3 * seconds


def load(directory, allow_smoke=False):
    records = {}
    for label in ORDER:
        path = Path(directory) / f"{label}.json"
        if path.exists():
            record = json.loads(path.read_bytes())
            if record.get("purpose") != "int8_mechanism_follow_up" or (record.get("mode") != "full" and not allow_smoke):
                raise ValueError(f"Unexpected record: {path}")
            if record.get("status") != "complete":
                raise ValueError(f"Incomplete record or recorded errors: {path}")
            records[label] = record
    for needed in ("fp16", "int8-t0", "int8-thigh", "int8"):
        if needed not in records:
            raise ValueError(f"Missing record: {needed}")
    return records


def summarize(records):
    rows = {}
    for label, record in records.items():
        detail = record["detail"]
        attribution = detail["attribution"]
        outliers = detail["outliers"]
        rows[label] = {
            "variant": record["variant"],
            "forward_ms_by_tokens": {k: ms(v["median"]) for k, v in record["batch_one"].items()},
            "forward_ms_64": ms(detail["unhooked_forward_seconds"]["median"]),
            "hooked_projection_ms": ms(attribution["projection_seconds_median"]),
            "hooked_other_ms": ms(attribution["other_seconds_median"]),
            "microseconds_per_projection_call": 1e6 * attribution["projection_seconds_median"] / attribution["projection_calls_per_forward"],
            "layers_with_outlier_columns": None if outliers is None else outliers["modules_with_outlier_columns"],
            "cublas_workspace_config": record["environment"]["thread_env"]["CUBLAS_WORKSPACE_CONFIG"],
            "deterministic_algorithms": record["environment"]["flags"]["deterministic_algorithms"],
            "load_average_start_end": [record.get("load_average_at_start"), record.get("load_average_at_end")],
            "host": record["environment"]["hostname"], "gpu_uuid": record["environment"]["gpu_uuid"],
        }
    fp16, plain, detect, full = (rows[k]["forward_ms_64"] for k in ("fp16", "int8-t0", "int8-thigh", "int8"))
    gap = full - fp16
    steps = {"quantize_multiply_dequantize": plain - fp16, "outlier_detection_and_readback": detect - plain,
             "outlier_handling": full - detect}
    decomposition = {"tokens": 64, "fp16_ms": fp16, "int8_ms": full, "gap_ms": gap,
                     "steps_ms": steps, "steps_share_of_gap": {k: v / gap for k, v in steps.items()},
                     "note": "Whole-forward medians from separate processes: FP16, INT8 with the outlier threshold at 0, "
                             "INT8 with a threshold no activation reaches, and the study INT8 treatment."}
    composition = {}
    for key in ("composition_synthetic", "composition_validation"):
        composition[key] = {label: record[key] for label, record in records.items() if record.get(key)}
    micro = records["int8"].get("micro_extra")
    if micro:
        baseline = micro["steps_seconds_median"]["empty_step_baseline"]
        micro = dict(micro, microseconds_minus_baseline={
            k: 1e6 * (v - baseline) for k, v in micro["steps_seconds_median"].items() if k != "empty_step_baseline"},
            baseline_microseconds=1e6 * baseline)
    return {"schema_version": 1, "purpose": "int8_mechanism_follow_up_summary", "variants": rows,
            "decomposition_at_64_tokens": decomposition, "micro_extra": micro, "composition": composition,
            "validation_outliers": records["int8"].get("validation_outliers"),
            "source_records": {label: {"script_sha256": r["script_sha256"], "base_script_sha256": r["base_script_sha256"],
                                       "started_at_utc": r["started_at_utc"]} for label, r in records.items()}}


def markdown(result):
    out = ["# INT8 mechanism follow-up", "",
           "Batch one, official call path, fixed benign passage unless stated. Medians of 30 forwards.", "",
           "## Forward latency by variant", "",
           "| Record | 16 tokens (ms) | 64 | 256 | 1,024 | Per projection call under hooks (µs) | Layers with outlier columns |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for label in ORDER:
        row = result["variants"].get(label)
        if not row:
            continue
        by = row["forward_ms_by_tokens"]
        layers = "n/a" if row["layers_with_outlier_columns"] is None else str(row["layers_with_outlier_columns"])
        cell = lambda tokens: "%.1f" % by[tokens] if tokens in by else "n/a"
        out.append("| %s | %s | %s | %s | %s | %.0f | %s |" % (
            label, cell("16"), cell("64"), cell("256"), cell("1024"), row["microseconds_per_projection_call"], layers))
    d = result["decomposition_at_64_tokens"]
    out += ["", "## Where the INT8 minus FP16 gap comes from (64 tokens)", "",
            "FP16 %.1f ms, INT8 %.1f ms, gap %.1f ms." % (d["fp16_ms"], d["int8_ms"], d["gap_ms"]), "",
            "| Step added | ms | Share of gap |", "|---|---:|---:|"]
    names = {"quantize_multiply_dequantize": "Quantize, int8 multiply, dequantize (threshold 0)",
             "outlier_detection_and_readback": "Outlier detection and host readback (threshold never reached)",
             "outlier_handling": "Outlier handling: column listing, gather, extra multiply (study treatment)"}
    for key, label in names.items():
        out.append("| %s | %.1f | %.0f%% |" % (label, d["steps_ms"][key], 100 * d["steps_share_of_gap"][key]))
    micro = result["micro_extra"]
    if micro:
        out += ["", "## One layer call, steps timed alone (%s, %d outlier columns)" % (micro["module"], micro["outlier_columns"]), "",
                "Empty-step baseline %.1f µs, already subtracted below. Steps do not add up to the call." % micro["baseline_microseconds"], "",
                "| Step | µs |", "|---|---:|"]
        out += ["| %s | %.0f |" % (k, v) for k, v in micro["microseconds_minus_baseline"].items()]
    for key, title in (("composition_synthetic", "fixed passage windows"), ("composition_validation", "validation requests cut to their last 64 tokens")):
        block = result["composition"].get(key)
        if not block:
            continue
        first = next(iter(block.values()))
        out += ["", "## Does a row's margin depend on the rest of the batch? (%s)" % title, "",
                "Batch size fixed at eight, %d anchors, %d tokens per row. Largest absolute change in the anchor's logit margin"
                "%s." % (first["anchors"], first["tokens_per_row"],
                         "; in brackets, decisions that change at the frozen threshold" if "decision_changes" in first else ""), "",
                "| Record | Alone vs eight copies | Alone vs with companions A | Companions A vs B | Companions A vs A reordered |",
                "|---|---:|---:|---:|---:|"]
        for label in ORDER:
            item = block.get(label)
            if not item:
                continue
            cell = lambda k: "%.6f%s" % (item["max_abs_margin_diff"][k], " [%d]" % item["decision_changes"][k] if "decision_changes" in item else "")
            out.append("| %s | %s |" % (label, " | ".join(cell(k) for k in COMPARISONS)))
        if "anchors_positive_alone" in first:
            out += ["", "Anchors scored positive alone: " + ", ".join(
                "%s %d of %d" % (label, item["anchors_positive_alone"], item["anchors"]) for label, item in block.items()) + "."]
    outliers = result["validation_outliers"]
    if outliers:
        counts = outliers["modules_with_outlier_columns"]
        out += ["", "## Outlier path on real requests", "",
                "On the %d validation profiling requests, the number of quantized layers (of %d) with outlier columns was "
                "%d at the minimum, %s at the median and %d at the maximum." % (
                    outliers["requests"], outliers["modules"], counts["min"], "%g" % counts["median"], counts["max"])]
    out += ["", "## Environment sensitivity", "",
            "| Record | cuBLAS workspace setting | Forward at 64 tokens (ms) | Load average at start |", "|---|---|---:|---|"]
    for label in ORDER:
        row = result["variants"].get(label)
        if row:
            load = row["load_average_start_end"][0]
            out.append("| %s | %s | %.1f | %s |" % (label, row["cublas_workspace_config"] or "unset", row["forward_ms_64"],
                                                 "n/a" if not load else "%.1f" % load[0]))
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-smoke", action="store_true", help="accept smoke records, to test this script only")
    args = parser.parse_args(argv)
    result = summarize(load(args.input, args.allow_smoke))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "int8_mechanism.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "int8_mechanism.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
