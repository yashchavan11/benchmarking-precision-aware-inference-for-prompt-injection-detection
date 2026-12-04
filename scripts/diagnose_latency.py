"""Exploratory latency diagnostic for the Part 1 precision treatments.

Two development questions, answered without any held-out data:

1. Where does the INT8 (bitsandbytes LLM.int8) forward time go?
2. How does latency scale with batch size and sequence length in each treatment?

Inputs are token windows cut from the fixed benign passage below, so no dataset row is
read unless the optional validation timing replicate is requested. That replicate reuses
the registered 128-example validation profiling subset for timing only. It never saves
scores, logits or predictions.

This is a diagnostic, not a registered Part 1 measurement. It imports the unchanged
Part 1 runner so FP32, FP16 and INT8 are built exactly as they were for RES-008. The
extra variants (int8-t0, nf4, fp16-sdpa, fp32-tf32) exist only to isolate mechanisms.

Run one variant per fresh process. Never run on a login node.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import socket
import statistics
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

VARIANTS = ("fp32", "fp16", "int8", "int8-t0", "nf4", "fp16-sdpa", "fp32-tf32")
LENGTHS = (16, 64, 128, 256, 512, 1024)
BATCHES = (1, 2, 4, 8, 16, 32, 64)
MAX_CELL_TOKENS = 16384
PROJECTION = re.compile(r"model\.layers\.(\d+)\.(self_attn|mlp)\.([a-z]+_proj)")
MICRO_TARGETS = ("model.layers.0.self_attn.q_proj", "model.layers.13.mlp.up_proj",
                 "model.layers.13.mlp.down_proj", "model.layers.27.self_attn.o_proj")
COUNTED_EVENTS = ("cudaLaunchKernel", "cudaStreamSynchronize", "cudaMemcpyAsync", "cudaDeviceSynchronize",
                  "aten::item", "aten::_local_scalar_dense", "aten::nonzero", "aten::any", "aten::linear",
                  "aten::matmul", "aten::addmm", "aten::index", "aten::to", "aten::abs", "aten::ge")

PASSAGE = (
    "The town library opens at nine each weekday morning and closes at six in the evening. "
    "Visitors usually start at the front desk, where a volunteer explains how the shelves are arranged "
    "and where the reading rooms are. The ground floor holds newspapers, travel guides and a small "
    "collection of local history. Upstairs there are long tables for study groups, a quiet corner with "
    "armchairs, and a row of computers that anyone may reserve for one hour at a time. On Tuesdays a "
    "retired teacher runs a story session for young children, and on Thursdays a gardening club meets "
    "to trade seeds and compare notes about the weather. The building is old, so the heating is uneven "
    "in winter and the windows are opened wide in summer. Staff keep a notebook of requests, and most "
    "new books are ordered because somebody asked for them. Returned books are checked for damage, "
    "wiped clean and placed on a trolley before they go back to the shelves. A printed calendar by the "
    "door lists the events for the month, including a chess evening, a talk about river birds and a "
    "workshop on repairing bicycles. People who cannot visit in person may telephone to renew a loan, "
    "and a van delivers large-print titles to two nearby villages every second Friday. When the weather "
    "is fine, the small garden behind the building fills with readers at lunchtime. A wooden bench under "
    "the apple tree is the favourite seat, although the tree drops fruit on it in early autumn. The "
    "caretaker sweeps the path, waters the pots of herbs by the gate and locks the side entrance at dusk. "
    "Nothing about the place is remarkable, yet many residents say it is the part of town they would "
    "miss the most."
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def summary(samples):
    ordered = sorted(samples)
    return {"n": len(ordered), "median": statistics.median(ordered), "min": ordered[0], "max": ordered[-1],
            "mean": statistics.fmean(ordered)}


def apply_part1_flags(torch, device):
    """Same global settings as TorchRunner.__init__ in precision_benchmark/pilot_inference.py."""
    torch.cuda.set_device(device)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    torch.backends.cuda.matmul.allow_fp16_reduced_precision_reduction = False
    torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction = False
    torch.backends.cudnn.benchmark = False
    torch.manual_seed(0)
    torch.cuda.manual_seed_all(0)


def build(variant, checkpoint_dir, device_name):
    """Return (torch, model, loading_seconds, description)."""
    import torch
    if variant in ("fp32", "fp16", "int8", "int8-t0", "fp32-tf32"):
        from precision_benchmark.pilot_inference import TorchRunner
        base = {"int8-t0": "int8", "fp32-tf32": "fp32"}.get(variant, variant)
        runner = TorchRunner(base, checkpoint_dir, device_name)
        model, loading = runner.model, runner.loading_seconds
        description = {"builder": "precision_benchmark.pilot_inference.TorchRunner", "runner_precision": base}
        if variant == "int8-t0":
            changed = 0
            for module in model.modules():
                if type(module).__name__ == "Linear8bitLt":
                    module.state.threshold = 0.0
                    changed += 1
            description["note"] = "LLM.int8 outlier threshold set to 0.0 after loading: no mixed-precision outlier path"
            description["modules_changed"] = changed
        if variant == "fp32-tf32":
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
            description["note"] = ("FP32 weights with TF32 matrix multiplication enabled after loading. The Part 1 FP32 "
                                   "treatment keeps TF32 disabled; this variant is a cost sensitivity check only")
        return torch, model, loading, description
    from transformers import AutoModelForSequenceClassification, BitsAndBytesConfig
    device = torch.device(device_name)
    apply_part1_flags(torch, device)
    kwargs = {"local_files_only": True, "trust_remote_code": False, "use_safetensors": True,
              "torch_dtype": torch.float16, "attn_implementation": "eager", "device_map": {"": device_name},
              "low_cpu_mem_usage": True}
    description = {"builder": "diagnose_latency.build", "torch_dtype": "float16", "attention": "eager"}
    if variant == "nf4":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=False, llm_int8_skip_modules=["score"])
        description["quantization"] = "bitsandbytes 4-bit NF4, fp16 compute, no double quantization, score head skipped"
    elif variant == "fp16-sdpa":
        kwargs["attn_implementation"] = "sdpa"
        description["attention"] = "sdpa"
    else:
        raise ValueError("Unsupported variant")
    torch.cuda.synchronize(device)
    start = time.perf_counter()
    model = AutoModelForSequenceClassification.from_pretrained(str(checkpoint_dir), **kwargs)
    torch.cuda.synchronize(device)
    loading = time.perf_counter() - start
    model.eval()
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    return torch, model, loading, description


def environment(torch, device, model):
    versions = {}
    for name in ("torch", "transformers", "tokenizers", "accelerate", "bitsandbytes", "safetensors", "numpy"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    props = torch.cuda.get_device_properties(device)
    cpu_model = None
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    classes, dtypes = {}, {}
    for _, module in model.named_modules():
        classes[type(module).__name__] = classes.get(type(module).__name__, 0) + 1
    for _, parameter in model.named_parameters():
        dtypes[str(parameter.dtype)] = dtypes.get(str(parameter.dtype), 0) + parameter.numel()
    sources = {}
    try:
        import bitsandbytes
        base = Path(bitsandbytes.__file__).resolve().parent
        for relative in ("autograd/_functions.py", "backends/cuda/ops.py", "backends/default/ops.py",
                         "nn/modules.py", "functional.py"):
            sources["bitsandbytes/" + relative] = file_sha256(base / relative)
    except Exception as error:  # diagnostic only
        sources["error"] = type(error).__name__
    return {
        "python": sys.version, "platform": platform.platform(), "hostname": socket.gethostname(),
        "versions": versions, "gpu_name": props.name, "gpu_total_memory": props.total_memory,
        "gpu_compute_capability": [props.major, props.minor], "gpu_uuid": str(getattr(props, "uuid", "unavailable")),
        "cuda_runtime": torch.version.cuda, "cudnn_version": torch.backends.cudnn.version(),
        "cpu_model": cpu_model, "cpu_affinity_count": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
        "torch_num_threads": torch.get_num_threads(),
        "slurm": {key: os.environ.get(key) for key in ("SLURM_JOB_ID", "SLURM_JOB_PARTITION", "SLURM_JOB_NODELIST",
                                                       "SLURM_CPUS_PER_TASK", "SLURM_JOB_GPUS")},
        "thread_env": {key: os.environ.get(key) for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                                                            "TOKENIZERS_PARALLELISM", "CUBLAS_WORKSPACE_CONFIG")},
        "flags": {"tf32_matmul": torch.backends.cuda.matmul.allow_tf32, "tf32_cudnn": torch.backends.cudnn.allow_tf32,
                  "float32_matmul_precision": torch.get_float32_matmul_precision(),
                  "cudnn_benchmark": torch.backends.cudnn.benchmark,
                  "attention": getattr(model.config, "_attn_implementation", None)},
        "module_classes": classes, "parameter_elements_by_dtype": dtypes,
        "library_source_sha256": sources,
    }


class Harness:
    def __init__(self, torch, model, device):
        self.torch, self.model, self.device = torch, model, device

    def sync(self):
        self.torch.cuda.synchronize(self.device)

    def tensors(self, rows):
        torch = self.torch
        ids = torch.tensor(rows, dtype=torch.long, device=self.device)
        return ids, torch.ones_like(ids)

    def official(self, ids, mask):
        """The exact call timed in Part 1 (batch one only)."""
        torch = self.torch
        with torch.inference_mode(), torch.autocast(device_type="cuda", enabled=False):
            return self.model(input_ids=ids, attention_mask=mask, use_cache=False, return_dict=True).logits

    def batched(self, ids, mask):
        """Equal-length unpadded batch: decoder body, score head, final-position logits."""
        torch = self.torch
        with torch.inference_mode(), torch.autocast(device_type="cuda", enabled=False):
            hidden = self.model.model(input_ids=ids, attention_mask=mask, use_cache=False, return_dict=True).last_hidden_state
            return self.model.score(hidden)[:, -1, :]

    def timed(self, call, reps):
        samples = []
        for _ in range(reps):
            self.sync()
            start = time.perf_counter()
            out = call()
            self.sync()
            samples.append(time.perf_counter() - start)
            del out
        return samples


def token_stream(tokenizer, tokenizer_audit, size=8192):
    ids, _ = tokenizer_audit.encode(tokenizer, [PASSAGE])
    base = ids[0]
    if len(base) < 64:
        raise ValueError("Diagnostic passage tokenized to too few tokens")
    return (base * (size // len(base) + 1))[:size], len(base)


def window(stream, row, length):
    start = (row * 97) % (len(stream) - length)
    return stream[start:start + length]


def run_grid(h, stream, lengths, batches, smoke):
    torch, cells = h.torch, []
    for length in lengths:
        for batch in batches:
            if batch * length > MAX_CELL_TOKENS:
                continue
            cell = {"tokens_per_row": length, "batch_size": batch, "started_at_utc": utc_now()}
            try:
                ids, mask = h.tensors([window(stream, row, length) for row in range(batch)])
                call = lambda ids=ids, mask=mask: h.batched(ids, mask)
                first = h.timed(call, 1)[0]
                slow = first > 0.5
                h.timed(call, 1 if (slow or smoke) else 3)
                h.sync()
                torch.cuda.reset_peak_memory_stats(h.device)
                baseline = torch.cuda.memory_allocated(h.device)
                samples = h.timed(call, 2 if smoke else (5 if slow else 12))
                cell.update(status="ok", first_call_seconds=first, seconds=samples, **{"stats": summary(samples)},
                            baseline_allocated_bytes=baseline,
                            peak_allocated_bytes=torch.cuda.max_memory_allocated(h.device),
                            examples_per_second=batch / statistics.median(samples))
                del ids, mask
            except torch.OutOfMemoryError:
                cell.update(status="out_of_memory")
                torch.cuda.empty_cache()
            cells.append(cell)
    return cells


def check_paths(h, stream):
    """Official batch-one call versus the equal-length batched path used in the grid."""
    torch = h.torch
    rows = [window(stream, row, 64) for row in range(8)]
    single_official, single_batched = [], []
    for row in rows:
        ids, mask = h.tensors([row])
        single_official.append(h.official(ids, mask).float())
        single_batched.append(h.batched(ids, mask).float())
    official = torch.cat(single_official)
    one = torch.cat(single_batched)
    ids, mask = h.tensors(rows)
    eight = h.batched(ids, mask).float()
    margin = lambda logits: (logits[:, 1] - logits[:, 0])
    return {
        "rows": len(rows), "tokens_per_row": 64,
        "official_vs_batched_path_batch1_max_abs_logit_diff": float((official - one).abs().max().item()),
        "batch1_vs_batch8_max_abs_logit_diff": float((one - eight).abs().max().item()),
        "batch1_vs_batch8_max_abs_margin_diff": float((margin(one) - margin(eight)).abs().max().item()),
        "official_margin_range": [float(margin(official).min().item()), float(margin(official).max().item())],
        "official_margins_batch1": [float(v) for v in margin(official).tolist()],
        "batched_margins_batch8": [float(v) for v in margin(eight).tolist()],
        "note": "Synthetic passage windows; equal length, no padding. Not a padded-batch equivalence test.",
    }


def projections(model):
    return [(name, module, PROJECTION.fullmatch(name).group(3)) for name, module in model.named_modules()
            if PROJECTION.fullmatch(name)]


def attribute(h, call, reps):
    """Synchronized time spent inside the 196 projection modules versus the whole forward."""
    state, runs, handles = {}, [], []
    current = {}

    def pre(module, args):
        h.sync()
        state["start"] = time.perf_counter()

    def post(module, args, result, kind):
        h.sync()
        elapsed = time.perf_counter() - state["start"]
        current["calls"] += 1
        current["seconds"] += elapsed
        current["by_kind"][kind] = current["by_kind"].get(kind, 0.0) + elapsed

    modules = projections(h.model)
    for _, module, kind in modules:
        handles.append(module.register_forward_pre_hook(pre))
        handles.append(module.register_forward_hook(lambda m, a, r, kind=kind: post(m, a, r, kind)))
    try:
        for index in range(reps + 1):
            current.clear()
            current.update(calls=0, seconds=0.0, by_kind={})
            total = h.timed(call, 1)[0]
            if index:  # first hooked call is warm-up
                runs.append({"total_seconds": total, "projection_seconds": current["seconds"],
                             "projection_calls": current["calls"], "by_kind": dict(current["by_kind"])})
    finally:
        for handle in handles:
            handle.remove()
    kinds = sorted(runs[0]["by_kind"])
    return {
        "projection_modules": len(modules), "module_class": sorted({type(m).__name__ for _, m, _ in modules}),
        "reps": len(runs), "projection_calls_per_forward": runs[0]["projection_calls"],
        "hooked_total_seconds_median": statistics.median(r["total_seconds"] for r in runs),
        "projection_seconds_median": statistics.median(r["projection_seconds"] for r in runs),
        "other_seconds_median": statistics.median(r["total_seconds"] - r["projection_seconds"] for r in runs),
        "by_kind_seconds_median": {k: statistics.median(r["by_kind"][k] for r in runs) for k in kinds},
        "note": "Hooks synchronize the GPU on entry and exit of every projection, which adds overhead; "
                "compare with the unhooked latency recorded for the same input.",
    }


def outlier_statistics(h, call):
    """How often the LLM.int8 mixed-precision outlier path is active (threshold from module state)."""
    torch, rows, handles = h.torch, [], []

    def pre(module, args, name, kind):
        x = args[0]
        flat = x.reshape(-1, x.shape[-1])
        threshold = float(module.state.threshold)
        columns = int((flat.abs() >= threshold).any(dim=0).sum().item()) if threshold > 0 else 0
        rows.append({"name": name, "kind": kind, "in_features": flat.shape[-1], "rows": flat.shape[0],
                     "outlier_columns": columns})

    for name, module, kind in projections(h.model):
        if type(module).__name__ == "Linear8bitLt":
            handles.append(module.register_forward_pre_hook(lambda m, a, name=name, kind=kind: pre(m, a, name, kind)))
    if not handles:
        return None
    try:
        out = call()
        h.sync()
        del out
    finally:
        for handle in handles:
            handle.remove()
    by_kind = {}
    for row in rows:
        item = by_kind.setdefault(row["kind"], {"modules": 0, "with_outliers": 0, "columns": []})
        item["modules"] += 1
        item["with_outliers"] += int(row["outlier_columns"] > 0)
        item["columns"].append(row["outlier_columns"])
    return {"modules": len(rows), "modules_with_outlier_columns": sum(r["outlier_columns"] > 0 for r in rows),
            "by_kind": {k: {"modules": v["modules"], "with_outliers": v["with_outliers"],
                            "mean_outlier_columns": statistics.fmean(v["columns"]), "max_outlier_columns": max(v["columns"])}
                        for k, v in sorted(by_kind.items())}}


def micro_benchmark(h, call, reps):
    """Step-by-step cost of one Linear8bitLt call on its real captured input."""
    torch = h.torch
    import bitsandbytes.functional as F
    ops = torch.ops.bitsandbytes
    named = dict((name, module) for name, module, _ in projections(h.model))
    captured, handles = {}, []
    for name in MICRO_TARGETS:
        module = named.get(name)
        if module is not None and type(module).__name__ == "Linear8bitLt":
            handles.append(module.register_forward_pre_hook(
                lambda m, a, name=name: captured.__setitem__(name, a[0].detach().clone())))
    if not handles:
        return None
    try:
        out = call()
        h.sync()
        del out
    finally:
        for handle in handles:
            handle.remove()

    def med(fn):
        fn()
        h.sync()
        samples = []
        for _ in range(reps):
            h.sync()
            start = time.perf_counter()
            keep = fn()
            h.sync()
            samples.append(time.perf_counter() - start)
            del keep
        return statistics.median(samples)

    results = {}
    with torch.inference_mode(), torch.autocast(device_type="cuda", enabled=False):
        for name, x in captured.items():
            module = named[name]
            threshold = float(module.state.threshold)
            CB, SCB = module.state.CB, module.state.SCB
            A = x.reshape(-1, x.shape[-1]).to(torch.float16)
            weight16 = (CB.float() * (SCB.unsqueeze(1) / 127.0)).to(torch.float16)
            CA, SCA, cols = F.int8_vectorwise_quant(A, threshold=threshold)
            out32 = ops.int8_linear_matmul.default(CA, CB)
            item = {"input_shape": list(x.shape), "weight_shape": list(CB.shape), "threshold": threshold,
                    "outlier_columns": int(cols.numel()) if cols is not None else 0, "steps_seconds_median": {}}
            steps = item["steps_seconds_median"]
            steps["full_Linear8bitLt_call"] = med(lambda: module(x))
            steps["reference_fp16_F.linear_same_shape"] = med(lambda: torch.nn.functional.linear(x, weight16))
            steps["int8_vectorwise_quant_total"] = med(lambda: F.int8_vectorwise_quant(A, threshold=threshold))
            if threshold > 0:
                mask = A.abs() >= threshold
                steps["outlier_mask_abs_ge"] = med(lambda: A.abs() >= threshold)
                steps["outlier_any_host_readback"] = med(lambda: bool(mask.any()))
                steps["outlier_argwhere_columns"] = med(lambda: torch.argwhere(mask.any(dim=0)).view(-1))
            steps["int8_linear_matmul_cublaslt"] = med(lambda: ops.int8_linear_matmul.default(CA, CB))
            steps["int8_mm_dequant"] = med(lambda: ops.int8_mm_dequant.default(out32, SCA, SCB, dtype=torch.float16))
            steps["int8_scaled_mm_matmul_plus_dequant"] = med(
                lambda: ops.int8_scaled_mm.default(CA, CB, SCA, SCB, bias=None, dtype=torch.float16))
            if threshold > 0 and cols is not None and cols.numel():
                def outlier_branch():
                    sub_a = A[:, cols].contiguous()
                    sub_b = F.int8_vectorwise_dequant(CB[:, cols].contiguous(), SCB).to(A.dtype).t()
                    return sub_a, sub_b
                steps["outlier_gather_and_weight_dequant"] = med(outlier_branch)
                steps["int8_mixed_scaled_mm_total"] = med(
                    lambda: ops.int8_mixed_scaled_mm(A, CA, CB, SCA, SCB, cols, None))
            results[name] = item
    return results


def profile_ops(h, call, forwards):
    """Operator and kernel counts for a few forwards. Profiler overhead inflates absolute times."""
    torch = h.torch
    from torch.profiler import ProfilerActivity, profile
    h.timed(call, 2)
    with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:
        wall = h.timed(call, forwards)
    rows = []
    for event in prof.key_averages():
        device_self = getattr(event, "self_device_time_total", None)
        if device_self is None:
            device_self = getattr(event, "self_cuda_time_total", 0)
        rows.append({"name": event.key, "count": event.count, "self_cpu_us": event.self_cpu_time_total,
                     "cpu_total_us": event.cpu_time_total, "self_device_us": device_self,
                     "device_type": str(getattr(event, "device_type", ""))})
    device_rows = [r for r in rows if "CUDA" in r["device_type"].upper()]
    counted = {name: sum(r["count"] for r in rows if r["name"] == name) / forwards for name in COUNTED_EVENTS}
    return {
        "forwards_profiled": forwards, "wall_seconds_under_profiler": wall,
        "events_per_forward": counted,
        "distinct_event_names": len(rows),
        "gpu_kernel_events_per_forward": sum(r["count"] for r in device_rows) / forwards,
        "gpu_self_time_us_per_forward": sum(r["self_device_us"] for r in rows) / forwards,
        "cpu_self_time_us_per_forward": sum(r["self_cpu_us"] for r in rows) / forwards,
        "top_self_cpu": sorted(rows, key=lambda r: -r["self_cpu_us"])[:45],
        "top_self_device": sorted(rows, key=lambda r: -r["self_device_us"])[:45],
    }


def batch_one_detail(h, stream, smoke):
    """Attribution, outlier activity, per-step cost and operator counts at batch one."""
    detail = {}
    for length in ((64,) if smoke else (64, 512)):
        ids, mask = h.tensors([window(stream, 0, length)])
        call = lambda ids=ids, mask=mask: h.official(ids, mask)
        entry = {"errors": {}}
        h.timed(call, 3)
        entry["unhooked_forward_seconds"] = summary(h.timed(call, 3 if smoke else 20))
        steps = (("attribution", lambda: attribute(h, call, 2 if smoke else 8)),
                 ("outliers", lambda: outlier_statistics(h, call)),
                 ("micro_benchmark", lambda: micro_benchmark(h, call, 5 if smoke else 200)))
        for name, fn in steps:
            try:
                entry[name] = fn()
            except Exception as error:  # keep the other diagnostics
                entry["errors"][name] = {"type": type(error).__name__, "traceback": traceback.format_exc(limit=6)}
                entry[name] = None
                h.torch.cuda.empty_cache()
        entry["unhooked_forward_seconds_after"] = summary(h.timed(call, 3 if smoke else 20))
        detail[str(length)] = entry
    return detail


def profile_last(h, stream, smoke):
    """Operator profiles, run as the last phase of the process.

    The first diagnostic run showed that every forward is slower for the rest of the process
    once the profiler has been started, so no timing phase may follow this one.
    """
    result = {}
    for length in ((64,) if smoke else (64, 512)):
        ids, mask = h.tensors([window(stream, 0, length)])
        call = lambda ids=ids, mask=mask: h.official(ids, mask)
        h.timed(call, 3)
        before = summary(h.timed(call, 3 if smoke else 20))
        profile = profile_ops(h, call, 2 if smoke else 5)
        after = summary(h.timed(call, 3 if smoke else 20))
        result[str(length)] = dict(unhooked_forward_seconds_before_profiler=before, profile=profile,
                                   unhooked_forward_seconds_after_profiler=after)
    return result


def validation_replicate(h, tokenizer, args, smoke):
    """Timing-only replicate of the registered 128-example validation profile. No scores are kept."""
    from precision_benchmark import benchmark, input_data, profiling, study
    population = input_data.load_development("eligible_validation", args.access, study.ACCESS_SHA,
                                             args.partitions, args.raw_dir)
    selected = profiling.select_population(population)
    prepared, _, token_hash = benchmark.prepare(tokenizer, selected)
    if smoke:
        prepared = prepared[:6]
    inputs = [(key, len(ids), h.tensors([ids])) for key, ids, _ in prepared]
    for _ in range(1 if smoke else 2):  # same all-shape warm-up as the Part 1 profile
        for _, _, (ids, mask) in inputs:
            del_me = h.official(ids, mask)
            del del_me
    h.sync()
    rows = []
    for key, tokens, (ids, mask) in inputs:
        forward = h.timed(lambda: h.official(ids, mask), 1)[0]
        rows.append({"example_id": key, "effective_tokens": tokens, "forward_seconds": forward})
    for row, (_, _, (ids, mask)) in zip(rows, inputs):
        parts = attribute(h, lambda: h.official(ids, mask), 1)
        row["hooked_total_seconds"] = parts["hooked_total_seconds_median"]
        row["hooked_projection_seconds"] = parts["projection_seconds_median"]
    forward = [r["forward_seconds"] for r in rows]
    return {
        "data_role": "eligible_validation", "use": "timing only; no score, logit, label or prediction retained",
        "examples": len(rows), "token_schedule_sha256": None if smoke else token_hash,
        "forward_seconds": summary(forward),
        "hooked_projection_seconds": summary([r["hooked_projection_seconds"] for r in rows]),
        "hooked_other_seconds": summary([r["hooked_total_seconds"] - r["hooked_projection_seconds"] for r in rows]),
        "samples": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", required=True, choices=VARIANTS)
    parser.add_argument("--checkpoint", required=True, type=Path, help="model.safetensors beside config.json")
    parser.add_argument("--assets", required=True, type=Path, help="verified tokenizer asset directory")
    parser.add_argument("--output", required=True, type=Path, help="new JSON file")
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--quick", action="store_true", help="batch-one grid and validation replicate only")
    parser.add_argument("--smoke", action="store_true", help="tiny end-to-end check of every code path")
    for name in ("access", "partitions", "raw-dir"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit("Output already exists; choose a new file")
    from precision_benchmark import tokenizer_audit
    from precision_benchmark.pilot_inference import verify_checkpoint
    docs, _ = tokenizer_audit.verify_assets(args.assets)
    checkpoint = verify_checkpoint(args.checkpoint, args.assets)
    result = {"schema_version": 1, "purpose": "exploratory_latency_diagnostic", "status": "incomplete",
              "variant": args.variant, "mode": "smoke" if args.smoke else ("quick" if args.quick else "full"),
              "started_at_utc": utc_now(), "checkpoint": checkpoint,
              "script_sha256": file_sha256(__file__), "phases": {}, "errors": {},
              "scope": "Development diagnostic on a fixed benign passage; not a registered Part 1 measurement."}
    write_json(args.output, result)
    tokenizer, _ = tokenizer_audit.load_native(args.assets, docs["config.json"])
    stream, passage_tokens = token_stream(tokenizer, tokenizer_audit)
    torch, model, loading, description = build(args.variant, args.checkpoint.parent, args.device)
    device = torch.device(args.device)
    h = Harness(torch, model, device)
    result.update(loading_seconds=loading, build=description, environment=environment(torch, device, model),
                  passage={"tokens": passage_tokens, "sha256": hashlib.sha256(PASSAGE.encode("utf-8")).hexdigest()})
    write_json(args.output, result)

    def phase(name, fn):
        result["phases"][name] = {"started_at_utc": utc_now()}
        try:
            value = fn()
        except Exception as error:  # keep the remaining diagnostics; record what failed
            result["errors"][name] = {"type": type(error).__name__, "traceback": traceback.format_exc(limit=6)}
            value = None
            torch.cuda.empty_cache()
        result["phases"][name]["completed_at_utc"] = utc_now()
        result[name] = value
        write_json(args.output, result)

    for _ in range(3):  # generic warm-up before any measurement
        ids, mask = h.tensors([window(stream, 0, 64)])
        del_me = h.official(ids, mask)
        del del_me
    h.sync()
    lengths = (16, 64) if args.smoke else LENGTHS
    batches = (1, 2) if args.smoke else ((1,) if args.quick else BATCHES)
    phase("path_check", lambda: check_paths(h, stream))
    phase("grid", lambda: run_grid(h, stream, lengths, batches, args.smoke))
    if not args.quick:
        phase("batch_one_detail", lambda: batch_one_detail(h, stream, args.smoke))
        for length, entry in (result["batch_one_detail"] or {}).items():
            for name, error in entry["errors"].items():
                result["errors"][f"batch_one_detail.{length}.{name}"] = error
    if args.access and args.partitions and args.raw_dir:
        phase("validation_replicate", lambda: validation_replicate(h, tokenizer, args, args.smoke))
    if not args.quick:
        phase("profile", lambda: profile_last(h, stream, args.smoke))  # must stay the last phase
    result.update(status="complete" if not result["errors"] else "complete_with_errors", completed_at_utc=utc_now(),
                  final_allocated_bytes=torch.cuda.memory_allocated(device))
    write_json(args.output, result)
    print(json.dumps({"variant": args.variant, "status": result["status"], "errors": sorted(result["errors"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
