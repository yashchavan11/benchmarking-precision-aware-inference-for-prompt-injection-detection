"""Summarize the outputs of scripts/diagnose_latency.py into compact tables.

Reads the per-variant JSON files of one diagnostic job and writes a summary JSON, CSV
tables and a Markdown report. Standard library only; no model or GPU is needed.
"""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import statistics

MAIN = ("fp32", "fp16", "int8")
EXTRA = ("int8-t0", "nf4", "fp16-sdpa")
RES_008_FORWARD_MEDIAN_MS = {"fp32": 29.21, "fp16": 31.10, "int8": 107.75}


def load(directory):
    runs = {}
    for path in sorted(Path(directory).glob("r[12]-*.json")):
        value = json.loads(path.read_bytes())
        if value.get("purpose") != "exploratory_latency_diagnostic":
            raise ValueError(f"Unexpected file: {path.name}")
        runs[path.stem] = value
    if not runs:
        raise ValueError("No diagnostic outputs found")
    return runs


def ms(seconds):
    return 1000.0 * seconds


def fit_line(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    slope = sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x in xs)
    return my - slope * mx, slope


def cell_map(run):
    return {(c["tokens_per_row"], c["batch_size"]): c for c in run["grid"] if c.get("status") == "ok"}


def utilization(directory, runs, node_utc_offset_hours):
    path = Path(directory) / "gpu-utilization.csv"
    if not path.is_file():
        return {}
    samples = []
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.reader(stream):
            if len(row) < 2 or not row[0][:1].isdigit():
                continue
            try:
                stamp = datetime.strptime(row[0].strip(), "%Y/%m/%d %H:%M:%S.%f")
                samples.append((stamp, float(row[1].strip().rstrip(" %"))))
            except ValueError:
                continue
    result = {}
    for label, run in runs.items():
        for phase, times in run.get("phases", {}).items():
            if "completed_at_utc" not in times:
                continue
            # nvidia-smi prints node-local wall time without a zone; phases are UTC.
            shift = timedelta(hours=node_utc_offset_hours)
            start = datetime.fromisoformat(times["started_at_utc"]).astimezone(timezone.utc).replace(tzinfo=None) + shift
            end = datetime.fromisoformat(times["completed_at_utc"]).astimezone(timezone.utc).replace(tzinfo=None) + shift
            values = [u for stamp, u in samples if start <= stamp <= end]
            if values:
                result.setdefault(label, {})[phase] = dict(samples=len(values), mean_percent=statistics.fmean(values),
                                                           max_percent=max(values))
    return result


def summarize(directory, node_utc_offset_hours=-5.0):
    runs = load(directory)
    first = {v: runs.get("r1-" + v) for v in MAIN + EXTRA}
    variants = [v for v in MAIN + EXTRA if first[v]]
    env = first[variants[0]]["environment"]
    grid_rows, batch_one, fits = [], {}, {}
    for v in variants:
        cells = cell_map(first[v])
        for (length, batch), cell in sorted(cells.items()):
            grid_rows.append(dict(variant=v, tokens_per_row=length, batch_size=batch,
                                  median_ms=ms(cell["stats"]["median"]), min_ms=ms(cell["stats"]["min"]),
                                  max_ms=ms(cell["stats"]["max"]), reps=cell["stats"]["n"],
                                  examples_per_second=cell["examples_per_second"],
                                  peak_allocated_mib=cell["peak_allocated_bytes"] / 2**20))
        batch_one[v] = {length: ms(cell["stats"]["median"]) for (length, batch), cell in cells.items() if batch == 1}
        intercept, slope = fit_line(sorted(batch_one[v].items()))
        fits[v] = dict(intercept_ms=intercept, slope_ms_per_token=slope)
    drift = {}
    for v in MAIN:
        second = runs.get("r2-" + v)
        if second and first[v]:
            later = {l: ms(c["stats"]["median"]) for (l, b), c in cell_map(second).items() if b == 1}
            drift[v] = {str(l): dict(round1_ms=batch_one[v][l], round2_ms=later[l],
                                     relative_change=later[l] / batch_one[v][l] - 1) for l in sorted(later)}
    detail = {}
    for v in variants:
        block = first[v].get("batch_one_detail") or {}
        for length, entry in block.items():
            item = dict(unhooked_forward_ms=ms(entry["unhooked_forward_seconds"]["median"]))
            a = entry.get("attribution")
            if a:
                item.update(hooked_total_ms=ms(a["hooked_total_seconds_median"]),
                            projection_ms=ms(a["projection_seconds_median"]), other_ms=ms(a["other_seconds_median"]),
                            projection_calls=a["projection_calls_per_forward"],
                            per_projection_call_us=1e6 * a["projection_seconds_median"] / a["projection_calls_per_forward"],
                            projection_class=a["module_class"],
                            by_kind_ms={k: ms(x) for k, x in a["by_kind_seconds_median"].items()})
            if entry.get("outliers"):
                item["outliers"] = entry["outliers"]
            if entry.get("micro_benchmark"):
                item["micro_us"] = {name: dict(input_shape=m["input_shape"], weight_shape=m["weight_shape"],
                                                outlier_columns=m["outlier_columns"],
                                                steps={k: 1e6 * x for k, x in m["steps_seconds_median"].items()})
                                    for name, m in entry["micro_benchmark"].items()}
            late = ((first[v].get("profile") or {}).get(length) or {})
            p = entry.get("profile") or late.get("profile")
            item["profiler_ran_before_this_detail"] = bool(entry.get("profile")) and length != min(block, key=int)
            if late:
                item["forward_ms_before_and_after_profiler"] = [ms(late["unhooked_forward_seconds_before_profiler"]["median"]),
                                                                ms(late["unhooked_forward_seconds_after_profiler"]["median"])]
            elif "unhooked_forward_seconds_after" in entry:
                item["forward_ms_before_and_after_profiler"] = [ms(entry["unhooked_forward_seconds"]["median"]),
                                                                ms(entry["unhooked_forward_seconds_after"]["median"])]
            if p:
                item["profile"] = dict(gpu_kernel_events_per_forward=p["gpu_kernel_events_per_forward"],
                                       gpu_self_ms_per_forward=p["gpu_self_time_us_per_forward"] / 1000,
                                       cpu_self_ms_per_forward=p["cpu_self_time_us_per_forward"] / 1000,
                                       events_per_forward=p["events_per_forward"],
                                       top_self_cpu=[dict(name=r["name"], count_per_forward=r["count"] / p["forwards_profiled"],
                                                          self_cpu_ms_per_forward=r["self_cpu_us"] / 1000 / p["forwards_profiled"])
                                                     for r in p["top_self_cpu"][:12]])
            detail.setdefault(length, {})[v] = item
    replicate = {}
    for label, run in runs.items():
        value = run.get("validation_replicate")
        if value:
            rows = value["samples"]
            by_band = {}
            for name, lo, hi in (("1-128", 1, 128), ("129-512", 129, 512), ("513-1024", 513, 1024)):
                band = [ms(r["forward_seconds"]) for r in rows if lo <= r["effective_tokens"] <= hi]
                if band:
                    by_band[name] = dict(inputs=len(band), median_ms=statistics.median(band))
            replicate[label] = dict(examples=value["examples"], token_schedule_sha256=value["token_schedule_sha256"],
                                    forward_median_ms=ms(value["forward_seconds"]["median"]),
                                    forward_mean_ms=ms(value["forward_seconds"]["mean"]),
                                    hooked_projection_median_ms=ms(value["hooked_projection_seconds"]["median"]),
                                    hooked_other_median_ms=ms(value["hooked_other_seconds"]["median"]),
                                    by_token_band=by_band,
                                    res_008_forward_median_ms=RES_008_FORWARD_MEDIAN_MS.get(run["variant"]))
    throughput = {}
    for row in grid_rows:
        throughput.setdefault((row["tokens_per_row"], row["batch_size"]), {})[row["variant"]] = row["examples_per_second"]
    ratios = []
    for (length, batch), values in sorted(throughput.items()):
        if all(v in values for v in MAIN):
            # A cascade that runs `low` on every request and `high` on a fraction r is cheaper than
            # always running `high` only if r < 1 - cost(low) / cost(high); cost is 1 / throughput.
            ratios.append(dict(tokens_per_row=length, batch_size=batch,
                               fp32=values["fp32"], fp16=values["fp16"], int8=values["int8"],
                               fp16_over_fp32=values["fp16"] / values["fp32"], int8_over_fp32=values["int8"] / values["fp32"],
                               int8_over_fp16=values["int8"] / values["fp16"],
                               max_route_rate_int8_then_fp32=1 - values["fp32"] / values["int8"],
                               max_route_rate_int8_then_fp16=1 - values["fp16"] / values["int8"],
                               max_route_rate_fp16_then_fp32=1 - values["fp32"] / values["fp16"]))
    paths = {v: {k: first[v]["path_check"][k] for k in first[v]["path_check"] if k != "note"} for v in variants
             if first[v].get("path_check")}
    return dict(
        schema_version=1, purpose="latency_diagnostic_summary",
        scope="Development diagnostic on a fixed benign passage plus a timing-only validation replicate.",
        environment=dict(gpu_name=env["gpu_name"], gpu_uuid=env["gpu_uuid"], cpu_model=env["cpu_model"],
                         cpu_affinity_count=env["cpu_affinity_count"], hostname=env["hostname"],
                         versions=env["versions"], slurm=env["slurm"], flags=first["fp32"]["environment"]["flags"]
                         if first.get("fp32") else env["flags"],
                         bitsandbytes_source_sha256=env["library_source_sha256"]),
        script_sha256=sorted({r["script_sha256"] for r in runs.values()}),
        runs={label: dict(variant=r["variant"], mode=r["mode"], status=r["status"], errors=sorted(r["errors"]),
                          loading_seconds=r["loading_seconds"], started_at_utc=r["started_at_utc"],
                          completed_at_utc=r.get("completed_at_utc")) for label, r in runs.items()},
        batch_one_ms_by_tokens={v: {str(l): x for l, x in sorted(d.items())} for v, d in batch_one.items()},
        batch_one_linear_fit=fits, round_two_drift=drift, batch_one_detail=detail,
        validation_replicate=replicate, grid=grid_rows, throughput_ratios=ratios, path_check=paths,
        node_utc_offset_hours=node_utc_offset_hours,
        gpu_utilization_by_phase=utilization(directory, runs, node_utc_offset_hours))


def markdown(s):
    out = ["# Latency diagnostic summary", "", s["scope"], "",
           "GPU: %s. CPU: %s (%s cores allocated). torch %s, transformers %s, bitsandbytes %s." % (
               s["environment"]["gpu_name"], s["environment"]["cpu_model"], s["environment"]["cpu_affinity_count"],
               s["environment"]["versions"]["torch"], s["environment"]["versions"]["transformers"],
               s["environment"]["versions"]["bitsandbytes"]), ""]
    variants = list(s["batch_one_ms_by_tokens"])
    lengths = list(s["batch_one_ms_by_tokens"][variants[0]])
    out += ["## Batch one: forward latency by sequence length (median ms)", "",
            "| Variant | " + " | ".join(lengths) + " tokens | fixed part (ms) | per token (ms) |",
            "|---|" + "---:|" * (len(lengths) + 2)]
    for v in variants:
        fit = s["batch_one_linear_fit"][v]
        out.append("| %s | %s | %.1f | %.4f |" % (v, " | ".join("%.1f" % s["batch_one_ms_by_tokens"][v][l] for l in lengths),
                                                  fit["intercept_ms"], fit["slope_ms_per_token"]))
    for length, block in s["batch_one_detail"].items():
        out += ["", "## Where the forward time goes at batch one, %s tokens" % length, "",
                "| Variant | Unhooked forward (ms) | Inside 196 projections (ms) | Everything else (ms) | Per projection call (µs) | GPU kernels per forward | Host synchronizations per forward |",
                "|---|---:|---:|---:|---:|---:|---:|"]
        for v, item in block.items():
            profile = item.get("profile", {})
            events = profile.get("events_per_forward", {})
            out.append("| %s | %.1f | %.1f | %.1f | %.0f | %.0f | %.0f |" % (
                v, item["unhooked_forward_ms"], item.get("projection_ms", float("nan")), item.get("other_ms", float("nan")),
                item.get("per_projection_call_us", float("nan")), profile.get("gpu_kernel_events_per_forward", float("nan")),
                events.get("cudaStreamSynchronize", float("nan"))))
    rep = s["validation_replicate"]
    if rep:
        out += ["", "## Timing-only replicate of the 128-example validation profile", "",
                "| Run | Forward median (ms) | RES-008 forward median (ms) | Inside projections (ms, hooked) | Everything else (ms, hooked) |",
                "|---|---:|---:|---:|---:|"]
        for label, item in rep.items():
            reference = item["res_008_forward_median_ms"]
            out.append("| %s | %.2f | %s | %.1f | %.1f |" % (label, item["forward_median_ms"],
                                                             "%.2f" % reference if reference else "n/a",
                                                             item["hooked_projection_median_ms"], item["hooked_other_median_ms"]))
    out += ["", "## Throughput by batch size and length (examples per second)", "",
            "| Tokens | Batch | FP32 | FP16 | INT8 | FP16 / FP32 | INT8 / FP32 | INT8 / FP16 |", "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in s["throughput_ratios"]:
        out.append("| %d | %d | %.1f | %.1f | %.1f | %.2f | %.2f | %.2f |" % (
            r["tokens_per_row"], r["batch_size"], r["fp32"], r["fp16"], r["int8"],
            r["fp16_over_fp32"], r["int8_over_fp32"], r["int8_over_fp16"]))
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="directory holding r1-*.json and r2-*.json")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--node-utc-offset-hours", type=float, default=-5.0,
                        help="UTC offset of the compute node clock used by nvidia-smi (default: US Eastern standard time)")
    args = parser.parse_args(argv)
    result = summarize(args.input, args.node_utc_offset_hours)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "latency_diagnostic.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n",
                                                         encoding="utf-8", newline="\n")
    with (args.output / "grid.csv").open("w", encoding="utf-8", newline="\n") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(result["grid"][0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(result["grid"])
    (args.output / "latency_diagnostic.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
