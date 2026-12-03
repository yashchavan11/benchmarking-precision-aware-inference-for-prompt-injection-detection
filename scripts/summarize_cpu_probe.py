"""Summarize scripts/probe_cpu_int8.py output: speed, score movement and a first routing look.

Exploratory feasibility summary on eligible TRAINING rows only. To avoid choosing and
judging a threshold on the same rows, the scored subset is split by a hash into a
selection half and an evaluation half; per-model thresholds come from the selection half
with the predeclared Part 1 rule. Nothing here is a study result. Standard library only.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark import threshold as threshold_rule  # noqa: E402
from precision_benchmark.evaluation import roc_auc  # noqa: E402
from scripts.analyze_development_headroom import frozen_threshold, quality  # noqa: E402

HIGH = "fp32_cpu"
ROUTE_RATES = (0.0, 0.05, 0.10, 0.20, 0.30, 0.50, 1.0)


def score(logits):
    high = max(logits)
    terms = [math.exp(x - high) for x in logits]
    return terms[1] / sum(terms)


def summarize(path):
    probe = json.loads(Path(path).read_bytes())
    if probe.get("status") != "complete" or probe.get("purpose") != "exploratory_cpu_int8_probe":
        raise ValueError("Incomplete or unexpected probe output")
    frozen, _ = frozen_threshold()
    models = list(probe["batch_one_seconds"])
    lows = [m for m in models if m != HIGH]
    latency = {m: {length: 1000 * v["median"]
                   for length, v in sorted(probe["batch_one_seconds"][m].items(), key=lambda item: int(item[0]))}
               for m in models}
    result = dict(
        schema_version=1, purpose="cpu_int8_probe_summary",
        scope="Exploratory feasibility probe on a CPU node; eligible training rows only; not a study result.",
        cpu=probe["cpu"], threads=probe["threads"], hostname=probe["hostname"], slurm=probe["slurm"],
        versions=probe["versions"], quantized_engine=probe["quantized_engine"], builds=probe["builds"],
        batch_one_latency_ms=latency,
        speedup_over_fp32={m: {length: latency[HIGH][length] / latency[m][length] for length in latency[m]} for m in lows},
        synthetic_margin_shift={m: statistics.fmean(a - b for a, b in zip(probe["synthetic_margins"][m], probe["synthetic_margins"][HIGH]))
                                for m in lows})
    subset = probe.get("training_subset")
    if not subset:
        return result
    rows = subset["samples"]
    labels = [r["label"] for r in rows]
    margins = {m: [r["logits"][m][1] - r["logits"][m][0] for r in rows] for m in models}
    scores = {m: [score(r["logits"][m]) for r in rows] for m in models}
    seconds = {m: [r["seconds"][m] for r in rows] for m in models}
    half = [int(hashlib.sha256(("cpu-probe-select:" + r["example_id"]).encode()).hexdigest(), 16) % 2 for r in rows]
    select = [i for i, h in enumerate(half) if h == 0]
    evaluate = [i for i, h in enumerate(half) if h == 1]
    pick = lambda values, index: [values[i] for i in index]
    thresholds = {m: threshold_rule.select(pick(labels, select), pick(scores[m], select))["threshold"] for m in models}
    quality_block = {}
    for m in models:
        quality_block[m] = dict(
            roc_auc_all_rows=roc_auc(labels, scores[m]),
            own_threshold_from_selection_half=thresholds[m],
            evaluation_half_at_own_threshold=quality(pick(labels, evaluate), [int(scores[m][i] >= thresholds[m]) for i in evaluate]),
            evaluation_half_at_frozen_part1_threshold=quality(pick(labels, evaluate), [int(scores[m][i] >= frozen) for i in evaluate]),
            total_seconds_all_rows=sum(seconds[m]), mean_ms_per_row=1000 * statistics.fmean(seconds[m]))
    pairs = {}
    for low in lows:
        shift = [a - b for a, b in zip(margins[low], margins[HIGH])]
        low_logit = math.log(thresholds[low] / (1 - thresholds[low]))
        y = pick(labels, evaluate)
        low_pred = [int(scores[low][i] >= thresholds[low]) for i in evaluate]
        high_pred = [int(scores[HIGH][i] >= thresholds[HIGH]) for i in evaluate]
        low_ok = [int(p == t) for p, t in zip(low_pred, y)]
        high_ok = [int(p == t) for p, t in zip(high_pred, y)]
        distance = [abs(margins[low][i] - low_logit) for i in evaluate]
        order = sorted(range(len(evaluate)), key=lambda k: (distance[k], k))
        high_total = sum(seconds[HIGH][i] for i in evaluate)
        low_total = sum(seconds[low][i] for i in evaluate)
        routing = []
        for rate in ROUTE_RATES:
            routed = set(order[:round(rate * len(evaluate))])
            final = [high_pred[k] if k in routed else low_pred[k] for k in range(len(evaluate))]
            q = quality(y, final)
            cost = low_total + sum(seconds[HIGH][evaluate[k]] for k in routed)
            routing.append(dict(route_rate=len(routed) / len(evaluate), accuracy=q["accuracy"], macro_f1=q["macro_f1"],
                                helpful=sum(1 for k in routed if high_ok[k] and not low_ok[k]),
                                harmful=sum(1 for k in routed if low_ok[k] and not high_ok[k]),
                                agreement_with_always_high=sum(1 for a, b in zip(final, high_pred) if a == b) / len(evaluate),
                                measured_cost_relative_to_always_high=cost / high_total))
        pairs[low] = dict(
            low_minus_high_logit_margin=dict(mean=statistics.fmean(shift), standard_deviation=statistics.stdev(shift),
                                             share_positive=sum(s > 0 for s in shift) / len(shift)),
            margin_correlation=statistics.correlation(margins[low], margins[HIGH]),
            evaluation_rows=len(evaluate),
            recoverable_low_wrong_high_right=sum(1 for l, h in zip(low_ok, high_ok) if h and not l),
            harmful_low_right_high_wrong=sum(1 for l, h in zip(low_ok, high_ok) if l and not h),
            both_wrong=sum(1 for l, h in zip(low_ok, high_ok) if not l and not h),
            decisions_differing=sum(1 for a, b in zip(low_pred, high_pred) if a != b),
            measured_low_cost_relative_to_high=low_total / high_total,
            maximum_route_rate_for_any_saving=1 - low_total / high_total,
            confidence_routing=routing)
    result.update(training_subset=dict(rows=len(rows), class_counts={str(c): labels.count(c) for c in (0, 1)},
                                       selection_half_rows=len(select), evaluation_half_rows=len(evaluate),
                                       median_tokens=statistics.median(r["effective_tokens"] for r in rows)),
                  frozen_part1_threshold=frozen, quality=quality_block, pairs_low_then_fp32_cpu=pairs)
    return result


def markdown(s):
    out = ["# CPU INT8 feasibility probe", "", s["scope"], "",
           "CPU: %s, %d threads. torch %s. Quantized engine: %s." % (s["cpu"]["model"], s["threads"], s["versions"]["torch"], s["quantized_engine"]), "",
           "## Batch-one latency (median ms) on a fixed benign passage", ""]
    lengths = list(s["batch_one_latency_ms"]["fp32_cpu"])
    out += ["| Model | " + " | ".join(l + " tokens" for l in lengths) + " |", "|---|" + "---:|" * len(lengths)]
    for m, values in s["batch_one_latency_ms"].items():
        out.append("| %s | %s |" % (m, " | ".join("%.0f" % values[l] for l in lengths)))
    for m, values in s["speedup_over_fp32"].items():
        out.append("| %s speedup over FP32 | %s |" % (m, " | ".join("%.2fx" % values[l] for l in lengths)))
    if "quality" in s:
        t = s["training_subset"]
        out += ["", "## %d training rows (selection half %d, evaluation half %d)" % (t["rows"], t["selection_half_rows"], t["evaluation_half_rows"]), "",
                "| Model | ROC-AUC, all rows | Accuracy, own threshold | Macro-F1, own threshold | Macro-F1, frozen Part 1 threshold | Mean ms per row |",
                "|---|---:|---:|---:|---:|---:|"]
        for m, q in s["quality"].items():
            out.append("| %s | %.4f | %.4f | %.4f | %.4f | %.0f |" % (
                m, q["roc_auc_all_rows"], q["evaluation_half_at_own_threshold"]["accuracy"], q["evaluation_half_at_own_threshold"]["macro_f1"],
                q["evaluation_half_at_frozen_part1_threshold"]["macro_f1"], q["mean_ms_per_row"]))
        for low, pair in s["pairs_low_then_fp32_cpu"].items():
            out += ["", "### %s first, FP32 on escalation (evaluation half, own thresholds)" % low, "",
                    "Low costs %.2f of high per row on these inputs; decisions differ on %d of %d rows (recoverable %d, harmful %d, both wrong %d)." % (
                        pair["measured_low_cost_relative_to_high"], pair["decisions_differing"], pair["evaluation_rows"],
                        pair["recoverable_low_wrong_high_right"], pair["harmful_low_right_high_wrong"], pair["both_wrong"]), "",
                    "| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |",
                    "|---:|---:|---:|---:|---:|---:|---:|"]
            for r in pair["confidence_routing"]:
                out.append("| %.0f%% | %.4f | %.4f | %d | %d | %.4f | %.2f |" % (
                    100 * r["route_rate"], r["accuracy"], r["macro_f1"], r["helpful"], r["harmful"],
                    r["agreement_with_always_high"], r["measured_cost_relative_to_always_high"]))
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="probe.json")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args(argv)
    result = summarize(args.input)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "cpu_probe.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    (args.output / "cpu_probe.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
