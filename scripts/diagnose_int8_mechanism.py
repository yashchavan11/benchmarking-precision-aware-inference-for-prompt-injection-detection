"""Follow-up checks on the INT8 latency mechanism and its batch dependence.

The independent review of the first latency diagnostic left four points open:

1. How much of the LLM.int8 overhead is outlier detection and how much is outlier
   handling? A third threshold setting (very high: detection still runs in every layer,
   but no column is ever an outlier) separates the two at whole-forward level.
2. What does the extra multiply for the outlier columns cost when timed directly, and how
   large is the timing harness itself (empty-step baseline)?
3. Does an INT8 score depend on the other rows of a batch when the batch size is fixed?
   The first diagnostic changed batch size and composition together.
4. Is the outlier path as active on real validation requests as on the synthetic passage?

Development data only. The optional validation phases use the guarded development loader
and keep aggregate statistics only: no text, score, logit or prediction per row is saved.
Builders, harness and hooks are imported unchanged from scripts/diagnose_latency.py.

Run one variant per fresh process. Never run on a login node.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import diagnose_latency as base  # noqa: E402

VARIANTS = ("fp32", "fp16", "int8", "int8-t0", "int8-thigh")
HIGH_THRESHOLD = 6.0e4  # below the largest finite float16 (65504), far above any activation seen
MICRO_TARGET = "model.layers.13.mlp.up_proj"
ROW_TOKENS = 64
COMPOSITION_SEED = "composition:20261203"


def build(variant, checkpoint_dir, device_name):
    if variant != "int8-thigh":
        return base.build(variant, checkpoint_dir, device_name)
    torch, model, loading, description = base.build("int8", checkpoint_dir, device_name)
    changed = 0
    for module in model.modules():
        if type(module).__name__ == "Linear8bitLt":
            module.state.threshold = HIGH_THRESHOLD
            changed += 1
    description["note"] = ("LLM.int8 outlier threshold set to %g after loading: detection and its host readback "
                           "still run in every layer, but no column is treated as an outlier" % HIGH_THRESHOLD)
    description["modules_changed"] = changed
    return torch, model, loading, description


def load_average():
    try:
        return list(os.getloadavg())
    except (AttributeError, OSError):
        return None


def batch_one(h, stream, smoke):
    out = {}
    for length in ((64,) if smoke else (16, 64, 256, 1024)):
        ids, mask = h.tensors([base.window(stream, 0, length)])
        call = lambda ids=ids, mask=mask: h.official(ids, mask)
        h.timed(call, 3)
        out[str(length)] = base.summary(h.timed(call, 3 if smoke else 30))
    return out


def detail(h, stream, smoke):
    ids, mask = h.tensors([base.window(stream, 0, ROW_TOKENS)])
    call = lambda: h.official(ids, mask)
    h.timed(call, 3)
    return {"tokens": ROW_TOKENS, "unhooked_forward_seconds": base.summary(h.timed(call, 3 if smoke else 30)),
            "attribution": base.attribute(h, call, 2 if smoke else 8),
            "outliers": base.outlier_statistics(h, call)}


def micro_extra(h, stream, reps):
    """Direct timing of the outlier-column multiply, with an empty-step baseline."""
    torch = h.torch
    module = dict(h.model.named_modules()).get(MICRO_TARGET)
    if type(module).__name__ != "Linear8bitLt":
        return None
    import bitsandbytes.functional as F
    ops = torch.ops.bitsandbytes
    captured = {}
    handle = module.register_forward_pre_hook(lambda m, a: captured.__setitem__("x", a[0].detach().clone()))
    try:
        ids, mask = h.tensors([base.window(stream, 0, ROW_TOKENS)])
        out = h.official(ids, mask)
        h.sync()
        del out
    finally:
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

    with torch.inference_mode(), torch.autocast(device_type="cuda", enabled=False):
        x = captured["x"]
        threshold = float(module.state.threshold)
        CB, SCB = module.state.CB, module.state.SCB
        A = x.reshape(-1, x.shape[-1]).to(torch.float16)
        CA, SCA, cols = F.int8_vectorwise_quant(A, threshold=threshold)
        steps = {
            "empty_step_baseline": med(lambda: None),
            "full_Linear8bitLt_call": med(lambda: module(x)),
            "int8_vectorwise_quant_total": med(lambda: F.int8_vectorwise_quant(A, threshold=threshold)),
            "int8_scaled_mm_matmul_plus_dequant": med(
                lambda: ops.int8_scaled_mm.default(CA, CB, SCA, SCB, bias=None, dtype=torch.float16)),
        }
        columns = int(cols.numel()) if cols is not None else 0
        if columns:
            sub_a = A[:, cols].contiguous()
            sub_b = F.int8_vectorwise_dequant(CB[:, cols].contiguous(), SCB).to(A.dtype).t()
            plain = ops.int8_scaled_mm.default(CA, CB, SCA, SCB, bias=None, dtype=torch.float16)
            steps["outlier_gather_input_columns"] = med(lambda: A[:, cols].contiguous())
            steps["outlier_dequant_weight_columns"] = med(
                lambda: F.int8_vectorwise_dequant(CB[:, cols].contiguous(), SCB).to(A.dtype).t())
            steps["outlier_addmm"] = med(lambda: plain.addmm(sub_a, sub_b))
            steps["int8_mixed_scaled_mm_total"] = med(lambda: ops.int8_mixed_scaled_mm(A, CA, CB, SCA, SCB, cols, None))
    return {"module": MICRO_TARGET, "input_shape": list(x.shape), "weight_shape": list(CB.shape), "threshold": threshold,
            "outlier_columns": columns, "reps": reps, "steps_seconds_median": steps,
            "note": "Each step is timed alone between two synchronizations, so steps do not add up to the call; "
                    "subtract the empty-step baseline to remove the harness cost."}


def model_margins(h):
    """rows -> list of margins, through the same equal-length batched path at every batch size."""
    def margins(rows):
        ids, mask = h.tensors(rows)
        logits = h.batched(ids, mask).float()
        return (logits[:, 1] - logits[:, 0]).tolist()
    return margins


def composition(margins, pool, anchors, threshold_logit=None):
    """Batch size fixed at eight: does one row's margin depend on the other seven rows?"""
    if len(pool) < 15 or anchors > len(pool):
        raise ValueError("Composition test needs at least 15 rows and no more anchors than rows")
    keys = ("alone_vs_eight_copies", "alone_vs_companions_a", "companions_a_vs_companions_b",
            "companions_a_vs_same_companions_reordered")
    diffs, flips, alone_margins = {k: [] for k in keys}, {k: 0 for k in keys}, []
    n = len(pool)
    for i in range(anchors):
        anchor = pool[i]
        a = [pool[(i + j) % n] for j in range(1, 8)]
        b = [pool[(i + j) % n] for j in range(8, 15)]
        alone = margins([anchor])[0]
        copies = margins([anchor] * 8)[0]
        with_a = margins([anchor] + a)[0]
        with_b = margins([anchor] + b)[0]
        reordered = margins([anchor] + a[::-1])[0]
        alone_margins.append(alone)
        pairs = {keys[0]: (alone, copies), keys[1]: (alone, with_a), keys[2]: (with_a, with_b), keys[3]: (with_a, reordered)}
        for key, (first, second) in pairs.items():
            diffs[key].append(abs(first - second))
            if threshold_logit is not None and (first >= threshold_logit) != (second >= threshold_logit):
                flips[key] += 1
    result = {
        "batch_size": 8, "tokens_per_row": len(pool[0]), "anchors": anchors, "pool_rows": n,
        "max_abs_margin_diff": {k: max(v) for k, v in diffs.items()},
        "median_abs_margin_diff": {k: statistics.median(v) for k, v in diffs.items()},
        "alone_margin_range": [min(alone_margins), max(alone_margins)],
        "note": "The anchor is always the first row. Companions A and B are disjoint sets of seven other rows.",
    }
    if threshold_logit is not None:
        result["frozen_threshold_logit"] = threshold_logit
        result["anchors_positive_alone"] = sum(m >= threshold_logit for m in alone_margins)
        result["decision_changes"] = flips
    return result


def validation_inputs(tokenizer, args):
    from precision_benchmark import benchmark, input_data, profiling, study
    population = input_data.load_development("eligible_validation", args.access, study.ACCESS_SHA,
                                             args.partitions, args.raw_dir)
    prepared, _, _ = benchmark.prepare(tokenizer, population)
    profile_ids = {r.example_id for r in profiling.select_population(population).records}
    return prepared, profile_ids


def composition_validation(h, prepared, smoke):
    """Same test on real validation requests cut to their last 64 tokens. Aggregates only."""
    import math
    from scripts.analyze_development_headroom import frozen_threshold
    threshold, _ = frozen_threshold()
    order = sorted((hashlib.sha256((COMPOSITION_SEED + ":" + key).encode()).hexdigest(), key, ids)
                   for key, ids, _ in prepared if len(ids) >= ROW_TOKENS)
    chosen = order[:16 if smoke else 64]
    pool = [ids[-ROW_TOKENS:] for _, _, ids in chosen]
    result = composition(model_margins(h), pool, 2 if smoke else 48, math.log(threshold / (1 - threshold)))
    result.update(data_role="eligible_validation", eligible_rows_with_enough_tokens=len(order),
                  selection_sha256=hashlib.sha256("".join(key + "\n" for _, key, _ in chosen).encode()).hexdigest(),
                  use="Rows cut to their last %d tokens; only the aggregate statistics here are retained" % ROW_TOKENS)
    return result


def validation_outliers(h, prepared, profile_ids, smoke):
    """How many of the 196 quantized layers take the outlier path on real requests (batch one)."""
    rows = []
    selected = [(key, ids) for key, ids, _ in prepared if key in profile_ids]
    for key, ids in (selected[:4] if smoke else selected):
        tensor, mask = h.tensors([ids])
        stats = base.outlier_statistics(h, lambda: h.official(tensor, mask))
        if stats is None:
            return None
        rows.append({"effective_tokens": len(ids), "modules": stats["modules"],
                     "modules_with_outlier_columns": stats["modules_with_outlier_columns"]})
    counts = [r["modules_with_outlier_columns"] for r in rows]
    return {"data_role": "eligible_validation", "subset": "registered 128-example profiling subset",
            "requests": len(rows), "modules": rows[0]["modules"],
            "modules_with_outlier_columns": {"min": min(counts), "median": statistics.median(counts), "max": max(counts)},
            "per_request": sorted(rows, key=lambda r: r["effective_tokens"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", required=True, choices=VARIANTS)
    parser.add_argument("--checkpoint", required=True, type=Path, help="model.safetensors beside config.json")
    parser.add_argument("--assets", required=True, type=Path, help="verified tokenizer asset directory")
    parser.add_argument("--output", required=True, type=Path, help="new JSON file")
    parser.add_argument("--device", default="cuda:0")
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
    result = {"schema_version": 1, "purpose": "int8_mechanism_follow_up", "status": "incomplete",
              "variant": args.variant, "mode": "smoke" if args.smoke else "full", "started_at_utc": base.utc_now(),
              "checkpoint": checkpoint, "script_sha256": base.file_sha256(__file__),
              "base_script_sha256": base.file_sha256(base.__file__), "load_average_at_start": load_average(),
              "phases": {}, "errors": {},
              "scope": "Development diagnostic; not a registered Part 1 measurement."}
    base.write_json(args.output, result)
    tokenizer, _ = tokenizer_audit.load_native(args.assets, docs["config.json"])
    stream, passage_tokens = base.token_stream(tokenizer, tokenizer_audit)
    torch, model, loading, description = build(args.variant, args.checkpoint.parent, args.device)
    device = torch.device(args.device)
    h = base.Harness(torch, model, device)
    environment = base.environment(torch, device, model)
    environment["flags"]["deterministic_algorithms"] = torch.are_deterministic_algorithms_enabled()
    result.update(loading_seconds=loading, build=description, environment=environment,
                  passage={"tokens": passage_tokens, "sha256": hashlib.sha256(base.PASSAGE.encode("utf-8")).hexdigest()})
    base.write_json(args.output, result)

    def phase(name, fn):
        result["phases"][name] = {"started_at_utc": base.utc_now()}
        try:
            value = fn()
        except Exception as error:  # keep the remaining diagnostics; record what failed
            result["errors"][name] = {"type": type(error).__name__, "traceback": traceback.format_exc(limit=6)}
            value = None
            torch.cuda.empty_cache()
        result["phases"][name]["completed_at_utc"] = base.utc_now()
        result[name] = value
        base.write_json(args.output, result)

    for _ in range(3):  # generic warm-up before any measurement
        ids, mask = h.tensors([base.window(stream, 0, ROW_TOKENS)])
        del_me = h.official(ids, mask)
        del del_me
    h.sync()
    phase("batch_one", lambda: batch_one(h, stream, args.smoke))
    phase("detail", lambda: detail(h, stream, args.smoke))
    if args.variant == "int8":
        phase("micro_extra", lambda: micro_extra(h, stream, 5 if args.smoke else 300))
    pool = [base.window(stream, row, ROW_TOKENS) for row in range(32)]
    phase("composition_synthetic", lambda: composition(model_margins(h), pool, 2 if args.smoke else 16))
    if args.access and args.partitions and args.raw_dir:
        prepared, profile_ids = validation_inputs(tokenizer, args)
        phase("composition_validation", lambda: composition_validation(h, prepared, args.smoke))
        if args.variant == "int8":
            phase("validation_outliers", lambda: validation_outliers(h, prepared, profile_ids, args.smoke))
    result.update(status="complete" if not result["errors"] else "complete_with_errors",
                  completed_at_utc=base.utc_now(), load_average_at_end=load_average(),
                  final_allocated_bytes=torch.cuda.memory_allocated(device))
    base.write_json(args.output, result)
    print(json.dumps({"variant": args.variant, "status": result["status"], "errors": sorted(result["errors"])}))
    return 1 if result["errors"] else 0  # a recorded phase error fails the job, so a dependent job does not start


if __name__ == "__main__":
    raise SystemExit(main())
