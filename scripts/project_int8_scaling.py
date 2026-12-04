"""Layer-level scaling sweep: at what model size would an LLM.int8 linear layer beat FP16 or FP32?

Synthetic weights and activations only. No checkpoint, tokenizer or dataset row is read.
The layer is the one the LLM.int8 paper benchmarks: the first feed-forward projection of
a transformer, d -> 4d. For each model dimension d and number of rows (tokens in the
batch) the script times, with synchronized medians:

- fp32_linear, fp16_linear: ordinary linear layers, TF32 disabled as in Part 1;
- fp32_tf32_linear: the FP32 layer with TF32 matrix multiplication enabled (sensitivity);
- int8_as_studied: bitsandbytes Linear8bitLt with outlier threshold 6.0;
- int8_detection_only: the same layer with a threshold no activation reaches;
- int8_no_outlier_path: the same layer with threshold 0;
- int8_matmul_only: the int8 matrix multiply alone, without quantizing or dequantizing.

The last three show what would be gained if the overheads measured in RES-010 were
removed. This is a projection aid for one layer, not a measurement of any real model
larger than the study checkpoint.

Run with --summarize on a login-free machine to turn the JSON record into tables.
Never run the sweep on a login node.
"""
import argparse
import json
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DIMENSIONS = (1024, 2048, 4096, 8192, 12288)
ROWS = (64, 512, 4096, 16384)
VARIANTS = ("fp32_linear", "fp16_linear", "int8_as_studied", "int8_detection_only", "int8_no_outlier_path",
            "int8_matmul_only")
OUTLIER_COLUMN_SHARE = 0.01
HIGH_THRESHOLD = 6.0e4
SEED = 20261203


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def sweep(args):
    import importlib.metadata
    import torch
    import bitsandbytes as bnb
    import bitsandbytes.functional as F
    device = torch.device(args.device)
    torch.cuda.set_device(device)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(SEED)
    ops = torch.ops.bitsandbytes
    props = torch.cuda.get_device_properties(device)
    record = {"schema_version": 1, "purpose": "int8_layer_scaling_sweep", "status": "incomplete",
              "mode": "smoke" if args.smoke else "full", "seed": SEED,
              "layer": "linear d -> 4d, no bias (first feed-forward projection)",
              "outlier_column_share": OUTLIER_COLUMN_SHARE,
              "environment": {"gpu_name": props.name, "hostname": os.uname().nodename if hasattr(os, "uname") else None,
                              "torch": torch.__version__, "bitsandbytes": importlib.metadata.version("bitsandbytes"),
                              "cublas_workspace_config": os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
                              "tf32_matmul": torch.backends.cuda.matmul.allow_tf32,
                              "slurm_job_id": os.environ.get("SLURM_JOB_ID")},
              "cells": []}
    write_json(args.output, record)

    def sync():
        torch.cuda.synchronize(device)

    def median(fn):
        fn()
        sync()
        start = time.perf_counter()
        keep = fn()
        sync()
        first = time.perf_counter() - start
        del keep
        reps = 3 if args.smoke else max(5, min(60, int(1.5 / max(first, 1e-6))))
        samples = []
        for _ in range(reps):
            sync()
            start = time.perf_counter()
            keep = fn()
            sync()
            samples.append(time.perf_counter() - start)
            del keep
        return statistics.median(samples), reps

    dimensions = (1024, 2048) if args.smoke else DIMENSIONS
    rows_list = (64, 512) if args.smoke else ROWS
    with torch.inference_mode(), torch.autocast(device_type="cuda", enabled=False):
        for d in dimensions:
            generator = torch.Generator(device="cpu").manual_seed(SEED + d)
            weight = torch.randn(4 * d, d, generator=generator) / d ** 0.5
            w32 = weight.to(device)
            w16 = weight.to(device, torch.float16)
            layer = bnb.nn.Linear8bitLt(d, 4 * d, bias=False, has_fp16_weights=False, threshold=6.0)
            layer.weight = bnb.nn.Int8Params(weight.clone(), requires_grad=False, has_fp16_weights=False)
            layer = layer.to(device).eval()
            layer.requires_grad_(False)
            outlier_columns = max(2, round(OUTLIER_COLUMN_SHARE * d))
            for rows in rows_list:
                x = torch.randn(rows, d, generator=generator)
                x[:, :outlier_columns] *= 12.0  # these columns exceed the 6.0 threshold in most rows
                x16, x32 = x.to(device, torch.float16), x.to(device)
                cell = {"dimension": d, "rows": rows, "seconds_median": {}, "reps": {}}
                try:
                    layer.state.threshold = 6.0
                    layer(x16)
                    sync()
                    found = int((x16.abs() >= 6.0).any(dim=0).sum().item())
                    cell["outlier_columns"] = found
                    CA, SCA, _ = F.int8_vectorwise_quant(x16.clone(), threshold=0.0)
                    def tf32_linear():
                        torch.backends.cuda.matmul.allow_tf32 = True
                        try:
                            return torch.nn.functional.linear(x32, w32)
                        finally:
                            torch.backends.cuda.matmul.allow_tf32 = False

                    steps = {
                        "fp32_linear": lambda: torch.nn.functional.linear(x32, w32),
                        "fp32_tf32_linear": tf32_linear,
                        "fp16_linear": lambda: torch.nn.functional.linear(x16, w16),
                        "int8_as_studied": lambda: layer(x16),
                        "int8_matmul_only": lambda: ops.int8_linear_matmul.default(CA, layer.state.CB),
                    }
                    for name, fn in steps.items():
                        cell["seconds_median"][name], cell["reps"][name] = median(fn)
                    for name, threshold in (("int8_detection_only", HIGH_THRESHOLD), ("int8_no_outlier_path", 0.0)):
                        layer.state.threshold = threshold
                        cell["seconds_median"][name], cell["reps"][name] = median(lambda: layer(x16))
                    layer.state.threshold = 6.0
                    cell["status"] = "ok"
                    del CA, SCA
                except torch.OutOfMemoryError:
                    cell["status"] = "out_of_memory"
                del x16, x32
                torch.cuda.empty_cache()
                record["cells"].append(cell)
                write_json(args.output, record)
            del layer, w32, w16
            torch.cuda.empty_cache()
    record["status"] = "complete"
    write_json(args.output, record)
    print(json.dumps({"status": record["status"], "cells": len(record["cells"])}))
    return 0


def summarize(record):
    """Speed of each INT8 variant relative to FP16 and FP32 (above 1 means INT8 is faster)."""
    if record.get("purpose") != "int8_layer_scaling_sweep" or record.get("status") != "complete":
        raise ValueError("Not a complete scaling sweep record")
    rows = []
    for cell in record["cells"]:
        if cell.get("status") != "ok":
            continue
        t = cell["seconds_median"]
        rows.append({"dimension": cell["dimension"], "rows": cell["rows"], "outlier_columns": cell["outlier_columns"],
                     "microseconds": {k: 1e6 * v for k, v in t.items()},
                     "speed_relative_to_fp16": {k: t["fp16_linear"] / t[k] for k in VARIANTS if k.startswith("int8")},
                     "speed_relative_to_fp32": {k: t["fp32_linear"] / t[k] for k in VARIANTS if k.startswith("int8")},
                     "fp16_speed_relative_to_fp32": t["fp32_linear"] / t["fp16_linear"]})
        if "fp32_tf32_linear" in t:
            rows[-1]["speed_relative_to_fp32_tf32"] = {k: t["fp32_tf32_linear"] / t[k] for k in VARIANTS if k.startswith("int8")}
            rows[-1]["fp32_tf32_speed_relative_to_fp32"] = t["fp32_linear"] / t["fp32_tf32_linear"]
    baselines = ["fp16", "fp32"] + (["fp32_tf32"] if rows and all("speed_relative_to_fp32_tf32" in r for r in rows) else [])
    crossover = {}
    for baseline in baselines:
        for count in sorted({r["rows"] for r in rows}):
            faster = [r["dimension"] for r in rows
                      if r["rows"] == count and r["speed_relative_to_" + baseline]["int8_as_studied"] > 1]
            crossover.setdefault(baseline, {})[str(count)] = min(faster) if faster else None
    return {"schema_version": 1, "purpose": "int8_layer_scaling_summary", "environment": record["environment"],
            "layer": record["layer"], "outlier_column_share": record["outlier_column_share"], "cells": rows,
            "smallest_dimension_where_int8_as_studied_is_faster": crossover}


def markdown(summary):
    env = summary["environment"]
    out = ["# INT8 layer scaling sweep", "",
           "One linear layer, d -> 4d, synthetic weights and activations (%.0f%% of input columns are outliers). "
           "GPU %s, bitsandbytes %s, cuBLAS workspace setting %s. A value above 1 means the INT8 variant is faster "
           "than the baseline. This is a projection aid for one layer, not a measurement of a larger model." % (
               100 * summary["outlier_column_share"], env["gpu_name"], env["bitsandbytes"], env["cublas_workspace_config"] or "unset"), ""]
    names = {"fp16": "FP16", "fp32": "FP32 (TF32 disabled)", "fp32_tf32": "FP32 with TF32 enabled"}
    for baseline in summary["smallest_dimension_where_int8_as_studied_is_faster"]:
        out += ["## Speed relative to %s" % names[baseline], "",
                "| Dimension d | Rows | INT8 as studied | Detection only | No outlier path | int8 multiply alone |",
                "|---:|---:|---:|---:|---:|---:|"]
        for r in summary["cells"]:
            s = r["speed_relative_to_" + baseline]
            out.append("| %d | %d | %.2f | %.2f | %.2f | %.2f |" % (
                r["dimension"], r["rows"], s["int8_as_studied"], s["int8_detection_only"], s["int8_no_outlier_path"], s["int8_matmul_only"]))
        cross = summary["smallest_dimension_where_int8_as_studied_is_faster"][baseline]
        out += ["", "Smallest measured dimension at which INT8 as studied is faster than %s: " % names[baseline] +
                "; ".join("%s rows: %s" % (k, v if v is not None else "none") for k, v in cross.items()) + ".", ""]
    out += ["## Call time (microseconds)", "",
            "| Dimension d | Rows | FP32 | FP32 with TF32 | FP16 | INT8 as studied | Detection only | No outlier path | int8 multiply alone |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in summary["cells"]:
        m = r["microseconds"]
        tf32 = "%.0f" % m["fp32_tf32_linear"] if "fp32_tf32_linear" in m else "n/a"
        out.append("| %d | %d | %.0f | %s | %.0f | %.0f | %.0f | %.0f | %.0f |" % (
            r["dimension"], r["rows"], m["fp32_linear"], tf32, m["fp16_linear"], m["int8_as_studied"], m["int8_detection_only"],
            m["int8_no_outlier_path"], m["int8_matmul_only"]))
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new JSON file (sweep) or new directory (--summarize)")
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--summarize", type=Path, help="existing sweep record to turn into tables; no GPU needed")
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit("Output already exists; choose a new path")
    if args.summarize:
        summary = summarize(json.loads(args.summarize.read_bytes()))
        args.output.mkdir(parents=True)
        write_json(args.output / "int8_scaling.json", summary)
        (args.output / "int8_scaling.md").write_text(markdown(summary), encoding="utf-8", newline="\n")
        print(markdown(summary))
        return 0
    return sweep(args)


if __name__ == "__main__":
    raise SystemExit(main())
