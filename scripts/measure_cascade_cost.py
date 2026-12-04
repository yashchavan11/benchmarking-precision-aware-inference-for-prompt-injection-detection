"""Integrated cost of the batched cascade on development rows (Part 2, D-016 and D-017).

Cascade mode holds both models in one process: the low model (INT8, with the chosen
outlier threshold) scores every row in batches; rows whose low-model margin lies within a
band of the low model's operating threshold are scored again by strict FP32 in their own
batches and take the FP32 decision. Every part is timed in the same process, for several
trials, next to always-FP32 and always-low on the same rows:

    cascade time = low pass over all rows + selection + FP32 pass over the escalated rows

Single mode times one model alone (FP16, FP32, FP32 with TF32 enabled, or INT8) on the
same rows and batches, for the other rows of the results table.

Development rows only: the guarded loader refuses every held-out role. The low model's
operating threshold and the bands are inputs taken from development evidence (RES-018);
nothing is selected here. Batching, padding and pooling are those of score_batched.py.

Run on a GPU node, one mode per fresh process. Never run on a login node.
"""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import analyze_development_headroom as headroom  # noqa: E402
from scripts import score_batched  # noqa: E402

PURPOSE = "part2_cascade_cost_measurement"
SINGLE = ("fp32", "fp16", "int8", "fp32-tf32")
CHECK_BANDS = (0.0, 1.0e9)  # no escalation must equal always-low; full escalation must equal always-FP32


def timed_pass(model, tokens, ids, order_rows, token_budget, max_rows):
    """Score the given rows in planned batches. Returns margins, scores, forward seconds, wall seconds, batches."""
    start = time.perf_counter()
    if not order_rows:
        return {}, {}, 0.0, 0.0, 0
    lengths = [len(tokens[i]) for i in order_rows]
    batches = score_batched.plan_batches(lengths, [ids[i] for i in order_rows], token_budget, max_rows, 1024, "0")
    margins, scores, forward = {}, {}, 0.0
    for batch in batches:
        rows = [order_rows[j] for j in batch]
        logits, probabilities, seconds = model.forward([tokens[i] for i in rows])
        forward += seconds
        for i, pair, score in zip(rows, logits, probabilities):
            margins[i], scores[i] = pair[1] - pair[0], score
    model.sync()
    return margins, scores, forward, time.perf_counter() - start, len(batches)


def decisions_quality(labels, final, reference):
    q = headroom.quality(labels, final)
    return dict(accuracy=q["accuracy"], macro_f1=q["macro_f1"], injection_recall=q["injection_recall"], fpr=q["fpr"],
                decisions_differing_from_fp32=sum(a != b for a, b in zip(final, reference)))


def memory(torch, device):
    return dict(allocated_bytes=torch.cuda.memory_allocated(device), peak_allocated_bytes=torch.cuda.max_memory_allocated(device),
                peak_reserved_bytes=torch.cuda.max_memory_reserved(device))


def median_of(trials, key):
    return statistics.median(t[key] for t in trials)


def run(args):
    from precision_benchmark import benchmark, input_data, native_evidence, study, study_source, tokenizer_audit
    from precision_benchmark.pilot_inference import TorchRunner, file_hash, verify_checkpoint, write_json
    output = Path(args.output)
    if output.exists():
        raise ValueError("Output must be new")
    if any(role not in score_batched.ROLES for role in args.roles):
        raise ValueError("Only eligible development roles can be measured")
    frozen, _ = headroom.frozen_threshold()
    docs, _ = tokenizer_audit.verify_assets(args.assets)
    checkpoint = verify_checkpoint(args.checkpoint, args.assets)
    output.mkdir(parents=True)
    record = dict(schema_version=1, purpose=PURPOSE, status="incomplete", mode=args.mode, started_at_utc=datetime.now(timezone.utc).isoformat(),
                  batching=dict(token_budget=args.token_budget, max_rows=args.max_rows, policy="length-sorted, left-padded (score_batched.py)"),
                  trials=args.trials, limited_to_first_rows=args.limit or None, frozen_fp32_threshold=frozen,
                  cublas_workspace_config=os.environ.get("CUBLAS_WORKSPACE_CONFIG"), source_commit=os.environ.get("PAI_SOURCE_COMMIT"),
                  script_sha256=file_hash(__file__), package_source_sha256=study_source.sources(), checkpoint=checkpoint, roles={})
    write_json(output / "cost.json", record)
    tokenizer, runtime = tokenizer_audit.load_native(args.assets, docs["config.json"])
    native_evidence.check_tokenizer(runtime)
    data = {}
    for role in args.roles:
        population = input_data.load_development(role, args.access, study.ACCESS_SHA, args.partitions, args.raw_dir)
        prepared, examples, _ = benchmark.prepare(tokenizer, population)
        if args.limit:
            prepared, examples = prepared[:args.limit], examples[:args.limit]
        data[role] = dict(ids=[key for key, _, _ in prepared], tokens=[list(row) for _, row, _ in prepared],
                          labels=[e["label"] for e in examples])
    import torch
    device = torch.device(args.device)

    def load(precision):
        runner = TorchRunner("fp32" if precision == "fp32-tf32" else precision, Path(args.checkpoint).parent, args.device)
        return score_batched.BatchedModel(runner), runner

    if args.mode == "single":
        model, runner = load(args.precision)
        if args.precision == "fp32-tf32":
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
        if args.precision == "int8":
            model.set_int8_threshold(args.int8_threshold)
        record.update(precision=args.precision, int8_outlier_threshold=args.int8_threshold if args.precision == "int8" else None,
                      tf32_matmul=torch.backends.cuda.matmul.allow_tf32, environment=runner.environment()[0],
                      memory_after_loading=memory(torch, device))
        for role, block in data.items():
            everything = list(range(len(block["ids"])))
            timed_pass(model, block["tokens"], block["ids"], everything[:min(len(everything), 256)], args.token_budget, args.max_rows)
            trials = []
            for trial in range(args.trials):
                torch.cuda.reset_peak_memory_stats(device)
                margins, scores, forward, wall, batches = timed_pass(model, block["tokens"], block["ids"], everything, args.token_budget, args.max_rows)
                trials.append(dict(trial=trial, forward_seconds=forward, wall_seconds=wall, batches=batches, **memory(torch, device)))
                if trial == 0:
                    (output / f"predictions-{role}.jsonl").write_text("".join(json.dumps(dict(
                        example_id=block["ids"][i], score=scores[i], margin=margins[i]), sort_keys=True) + "\n" for i in everything),
                        encoding="utf-8", newline="\n")
                    final = [int(scores[i] >= (args.low_threshold if args.precision == "int8" else frozen)) for i in everything]
            record["roles"][role] = dict(rows=len(everything), trials=trials, median_forward_seconds=median_of(trials, "forward_seconds"),
                                         median_wall_seconds=median_of(trials, "wall_seconds"),
                                         quality_trial_0=headroom.quality(block["labels"], final))
            write_json(output / "cost.json", record)
    else:
        low, low_runner = load("int8")
        low.set_int8_threshold(args.int8_threshold)
        after_low = memory(torch, device)
        high, high_runner = load("fp32")
        center = headroom.logit(args.low_threshold)
        record.update(low=dict(precision="int8", int8_outlier_threshold=args.int8_threshold, operating_threshold=args.low_threshold,
                               operating_logit=center), high=dict(precision="fp32", tf32_matmul=torch.backends.cuda.matmul.allow_tf32),
                      bands_logits=list(args.bands), environment=high_runner.environment()[0],
                      memory_after_loading_low=after_low, memory_after_loading_both=memory(torch, device))
        for role, block in data.items():
            ids, tokens, labels = block["ids"], block["tokens"], block["labels"]
            everything = list(range(len(ids)))
            warm = everything[:min(len(everything), 256)]
            timed_pass(low, tokens, ids, warm, args.token_budget, args.max_rows)
            timed_pass(high, tokens, ids, warm, args.token_budget, args.max_rows)
            bands = sorted(set(args.bands) | (set(CHECK_BANDS) if role == "eligible_validation" else set()))
            trials = []
            for trial in range(args.trials):
                entry = dict(trial=trial, order="low first" if trial % 2 == 0 else "high first", bands={})

                def high_pass():
                    torch.cuda.reset_peak_memory_stats(device)
                    margins, scores, forward, wall, batches = timed_pass(high, tokens, ids, everything, args.token_budget, args.max_rows)
                    entry.update(high_forward_seconds=forward, high_wall_seconds=wall, high_batches=batches, high_memory=memory(torch, device))
                    return scores

                high_scores = high_pass() if trial % 2 else None
                torch.cuda.reset_peak_memory_stats(device)
                low_margins, low_scores, forward, wall, batches = timed_pass(low, tokens, ids, everything, args.token_budget, args.max_rows)
                entry.update(low_forward_seconds=forward, low_wall_seconds=wall, low_batches=batches, low_memory=memory(torch, device))
                low_pred = [int(low_scores[i] >= args.low_threshold) for i in everything]
                escalated = {}
                for band in bands:
                    torch.cuda.reset_peak_memory_stats(device)
                    start = time.perf_counter()
                    routed = [i for i in everything if abs(low_margins[i] - center) <= band]
                    selection = time.perf_counter() - start
                    _, scores, forward, wall, batches = timed_pass(high, tokens, ids, routed, args.token_budget, args.max_rows)
                    escalated[band] = (routed, scores)
                    entry["bands"][repr(band)] = dict(
                        routed=len(routed), route_rate=len(routed) / len(everything), selection_seconds=selection,
                        escalation_forward_seconds=forward, escalation_wall_seconds=wall, escalation_batches=batches,
                        cascade_forward_seconds=entry["low_forward_seconds"] + selection + forward,
                        cascade_wall_seconds=entry["low_wall_seconds"] + selection + wall, memory=memory(torch, device))
                if high_scores is None:
                    high_scores = high_pass()
                high_pred = [int(high_scores[i] >= frozen) for i in everything]
                entry["always_low"] = decisions_quality(labels, low_pred, high_pred)
                entry["always_fp32"] = decisions_quality(labels, high_pred, high_pred)
                for band, (routed, scores) in escalated.items():
                    final = list(low_pred)
                    for i in routed:
                        final[i] = int(scores[i] >= frozen)
                    item = entry["bands"][repr(band)]
                    item.update(decisions_quality(labels, final, high_pred))
                    item["time_relative_to_always_fp32"] = item["cascade_forward_seconds"] / entry["high_forward_seconds"]
                    item["wall_time_relative_to_always_fp32"] = item["cascade_wall_seconds"] / entry["high_wall_seconds"]
                entry["always_low_time_relative_to_always_fp32"] = entry["low_forward_seconds"] / entry["high_forward_seconds"]
                if role == "eligible_validation":
                    entry["checks"] = dict(
                        no_escalation_equals_always_low=entry["bands"][repr(0.0)]["decisions_differing_from_fp32"]
                        == entry["always_low"]["decisions_differing_from_fp32"] and entry["bands"][repr(0.0)]["routed"] <= 1,
                        full_escalation_equals_always_fp32=entry["bands"][repr(1.0e9)]["decisions_differing_from_fp32"] == 0
                        and entry["bands"][repr(1.0e9)]["routed"] == len(everything))
                    if not all(entry["checks"].values()):  # stop: a dependent job must not start on a broken cascade
                        record["roles"][role] = dict(rows=len(everything), trials=trials + [entry])
                        write_json(output / "cost.json", record)
                        raise ValueError("Cascade consistency check failed: %s" % entry["checks"])
                trials.append(entry)
                if trial == 0:
                    (output / f"predictions-{role}.jsonl").write_text("".join(json.dumps(dict(
                        example_id=ids[i], low_score=low_scores[i], low_margin=low_margins[i], fp32_score=high_scores[i]), sort_keys=True) + "\n"
                        for i in everything), encoding="utf-8", newline="\n")
                record["roles"][role] = dict(rows=len(everything), trials=trials)
                write_json(output / "cost.json", record)
            summary = dict(always_fp32_forward_seconds=median_of(trials, "high_forward_seconds"),
                           always_low_forward_seconds=median_of(trials, "low_forward_seconds"),
                           always_low_time_relative_to_always_fp32=median_of(trials, "always_low_time_relative_to_always_fp32"), bands={})
            for band in bands:
                items = [t["bands"][repr(band)] for t in trials]
                summary["bands"][repr(band)] = dict(
                    route_rate=statistics.median(i["route_rate"] for i in items),
                    cascade_forward_seconds=statistics.median(i["cascade_forward_seconds"] for i in items),
                    time_relative_to_always_fp32=statistics.median(i["time_relative_to_always_fp32"] for i in items),
                    wall_time_relative_to_always_fp32=statistics.median(i["wall_time_relative_to_always_fp32"] for i in items),
                    decisions_differing_from_fp32=[i["decisions_differing_from_fp32"] for i in items],
                    accuracy=[i["accuracy"] for i in items],
                    peak_allocated_bytes=max(i["memory"]["peak_allocated_bytes"] for i in items))
            record["roles"][role]["summary"] = summary
            write_json(output / "cost.json", record)
    record.update(status="complete", completed_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "cost.json", record)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "assets", "checkpoint", "access", "partitions", "raw-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("cascade", "single"), required=True)
    parser.add_argument("--precision", choices=SINGLE, help="single mode: the model to time")
    parser.add_argument("--int8-threshold", type=float, default=0.0, help="LLM.int8 outlier threshold of the INT8 model")
    parser.add_argument("--low-threshold", type=float, required=True, help="operating threshold of the low model (development-selected)")
    parser.add_argument("--bands", type=float, nargs="+", default=[1.0, 1.5, 2.0], help="escalation band widths in logits")
    parser.add_argument("--roles", nargs="+", default=list(score_batched.ROLES))
    parser.add_argument("--token-budget", type=int, default=16384)
    parser.add_argument("--max-rows", type=int, default=1024)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)
    if args.mode == "single" and not args.precision:
        parser.error("single mode needs --precision")
    if not 0 < args.low_threshold < 1 or not math.isfinite(args.low_threshold):
        parser.error("the low model's operating threshold must be a probability")
    result = run(args)
    print(json.dumps({"status": result["status"], "mode": args.mode, "roles": list(result["roles"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
