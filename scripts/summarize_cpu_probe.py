"""Summarize scripts/probe_cpu_int8.py output: speed, score movement and a first routing look.

Exploratory feasibility summary on eligible TRAINING rows only. To avoid choosing and
judging a threshold on the same rows, the scored subset is split by a hash into a
selection half and an evaluation half; per-model thresholds come from the selection half
with the predeclared Part 1 rule. FP32 is shown two ways: at the frozen Part 1 threshold,
which was selected on the 1,000 validation rows and not on these rows, and at its own
selection-half threshold, which rests on a few hundred rows and is noisy. Nothing here is
a study result. Standard library only.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark import threshold as threshold_rule  # noqa: E402
from precision_benchmark.evaluation import roc_auc  # noqa: E402
from precision_benchmark.uncertainty import percentile  # noqa: E402
from scripts.analyze_development_headroom import frozen_threshold, measured_cascade, quality  # noqa: E402

HIGH = "fp32_cpu"
ROUTE_RATES = (0.0, 0.05, 0.10, 0.20, 0.30, 0.50, 1.0)
BOOTSTRAP = dict(method="class_stratified_paired_row_percentile", replicates=2000, seed=20261203, confidence=0.95)


def score(logits):
    high = max(logits)
    terms = [math.exp(x - high) for x in logits]
    return terms[1] / sum(terms)


def ranks(values):
    """Average ranks; tied values share the mean of their positions."""
    order = sorted(range(len(values)), key=values.__getitem__)
    out, start = [0.0] * len(values), 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for position in range(start, end + 1):
            out[order[position]] = (start + end) / 2 + 1
        start = end + 1
    return out


def auc_difference_interval(labels, low_scores, high_scores):
    """ROC-AUC(low) minus ROC-AUC(high) in points, with a paired bootstrap that resamples rows within each class."""
    strata = [[i for i, label in enumerate(labels) if label == value] for value in (0, 1)]
    rng = random.Random(BOOTSTRAP["seed"])
    draws = []
    for _ in range(BOOTSTRAP["replicates"]):
        rows = [rng.choice(stratum) for stratum in strata for _ in stratum]
        y = [labels[i] for i in rows]
        draws.append(100 * (roc_auc(y, [low_scores[i] for i in rows]) - roc_auc(y, [high_scores[i] for i in rows])))
    return dict(estimate_pp=100 * (roc_auc(labels, low_scores) - roc_auc(labels, high_scores)),
                lower_pp=percentile(draws, 0.025), upper_pp=percentile(draws, 0.975), **BOOTSTRAP)


def compare(labels, low_pred, high_pred, order, cost_steps):
    """Always-low, always-high and confidence routing between them, on the rows given."""
    n = len(labels)
    low_ok = [int(p == t) for p, t in zip(low_pred, labels)]
    high_ok = [int(p == t) for p, t in zip(high_pred, labels)]
    routing = []
    for rate, cost in zip(ROUTE_RATES, cost_steps):
        routed = set(order[:round(rate * n)])
        final = [high_pred[k] if k in routed else low_pred[k] for k in range(n)]
        q = quality(labels, final)
        routing.append(dict(route_rate=len(routed) / n, accuracy=q["accuracy"], macro_f1=q["macro_f1"],
                            helpful=sum(1 for k in routed if high_ok[k] and not low_ok[k]),
                            harmful=sum(1 for k in routed if low_ok[k] and not high_ok[k]),
                            agreement_with_always_high=sum(1 for a, b in zip(final, high_pred) if a == b) / n,
                            measured_cost_relative_to_always_high=cost["cost_relative_to_always_high"]))
    return dict(always_low=quality(labels, low_pred), always_high=quality(labels, high_pred),
                recoverable_low_wrong_high_right=sum(1 for l, h in zip(low_ok, high_ok) if h and not l),
                harmful_low_right_high_wrong=sum(1 for l, h in zip(low_ok, high_ok) if l and not h),
                both_wrong=sum(1 for l, h in zip(low_ok, high_ok) if not l and not h),
                decisions_differing=sum(1 for a, b in zip(low_pred, high_pred) if a != b),
                confidence_routing=routing)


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
    own, at_frozen = quality_block[HIGH]["evaluation_half_at_own_threshold"], quality_block[HIGH]["evaluation_half_at_frozen_part1_threshold"]
    own_note = ("Limited by threshold noise: FP32's own threshold was selected on %d rows and gives macro-F1 %.4f on the "
                "evaluation half, against %.4f at the frozen Part 1 threshold. Not evidence that escalation hurts."
                % (len(select), own["macro_f1"], at_frozen["macro_f1"]))
    pairs = {}
    for low in lows:
        shift = [a - b for a, b in zip(margins[low], margins[HIGH])]
        low_logit = math.log(thresholds[low] / (1 - thresholds[low]))
        y = pick(labels, evaluate)
        low_pred = [int(scores[low][i] >= thresholds[low]) for i in evaluate]
        distance = [abs(margins[low][i] - low_logit) for i in evaluate]
        order = sorted(range(len(evaluate)), key=lambda k: (distance[k], k))
        cost = measured_cascade(pick(seconds[low], evaluate), pick(seconds[HIGH], evaluate), order, ROUTE_RATES)
        versus = lambda high_threshold: compare(y, low_pred, [int(scores[HIGH][i] >= high_threshold) for i in evaluate],
                                                order, cost["confidence_routing"])
        pairs[low] = dict(
            low_minus_high_logit_margin_all_rows=dict(mean=statistics.fmean(shift), standard_deviation=statistics.stdev(shift),
                                                      share_positive=sum(s > 0 for s in shift) / len(shift)),
            margin_correlation_all_rows=statistics.correlation(margins[low], margins[HIGH]),
            margin_rank_correlation_all_rows=statistics.correlation(ranks(margins[low]), ranks(margins[HIGH])),
            roc_auc_low_minus_high_all_rows=auc_difference_interval(labels, scores[low], scores[HIGH]),
            evaluation_rows=len(evaluate), low_threshold_from_selection_half=thresholds[low],
            measured_low_cost_relative_to_high=cost["low_cost_relative_to_always_high"],
            uniform_cost_bound_on_route_rate_for_any_saving=1 - cost["low_cost_relative_to_always_high"],
            measured_break_even_route_rate=cost["break_even_route_rate"],
            cost_note="The uniform-cost bound assumes every routed row costs the average. The measured break-even uses each "
                      "routed row's own FP32 time in confidence-routing order (rows nearest the threshold first).",
            fp32_at_frozen_part1_threshold=dict(
                high_threshold=frozen, note="The frozen Part 1 threshold was selected on validation rows, not on these rows.",
                **versus(frozen)),
            fp32_at_own_selection_half_threshold=dict(high_threshold=thresholds[HIGH], note=own_note, **versus(thresholds[HIGH])))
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
                "Own thresholds come from the selection half; accuracy and macro-F1 are on the evaluation half. The frozen Part 1 "
                "threshold (%.6f) was selected on validation rows with FP32 scores." % s["frozen_part1_threshold"], "",
                "| Model | ROC-AUC, all rows | Accuracy, own threshold | Macro-F1, own threshold | Accuracy, frozen Part 1 threshold | Macro-F1, frozen Part 1 threshold | Mean ms per row |",
                "|---|---:|---:|---:|---:|---:|---:|"]
        for m, q in s["quality"].items():
            out.append("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %.0f |" % (
                m, q["roc_auc_all_rows"], q["evaluation_half_at_own_threshold"]["accuracy"], q["evaluation_half_at_own_threshold"]["macro_f1"],
                q["evaluation_half_at_frozen_part1_threshold"]["accuracy"], q["evaluation_half_at_frozen_part1_threshold"]["macro_f1"],
                q["mean_ms_per_row"]))
        for low, pair in s["pairs_low_then_fp32_cpu"].items():
            shift, auc = pair["low_minus_high_logit_margin_all_rows"], pair["roc_auc_low_minus_high_all_rows"]
            out += ["", "### %s first, FP32 on escalation" % low, "",
                    "All %d rows: logit margin shift against FP32 mean %+.2f (standard deviation %.2f); margin correlation %.3f "
                    "(Pearson), %.3f (rank). ROC-AUC difference %+.2f points, 95%% interval [%+.2f, %+.2f] (paired row bootstrap "
                    "within class, %d draws)." % (
                        t["rows"], shift["mean"], shift["standard_deviation"], pair["margin_correlation_all_rows"],
                        pair["margin_rank_correlation_all_rows"], auc["estimate_pp"], auc["lower_pp"], auc["upper_pp"], auc["replicates"]), "",
                    "Evaluation half (%d rows), %s at its own selection-half threshold. Low costs %.2f of high per row on these "
                    "inputs. Route rate at which the cascade stops saving time: %.2f as a uniform-cost bound, %.2f measured "
                    "with confidence routing." % (
                        pair["evaluation_rows"], low, pair["measured_low_cost_relative_to_high"],
                        pair["uniform_cost_bound_on_route_rate_for_any_saving"], pair["measured_break_even_route_rate"])]
            for key, title in (("fp32_at_frozen_part1_threshold", "FP32 at the frozen Part 1 threshold (not selected on these rows)"),
                               ("fp32_at_own_selection_half_threshold", "FP32 at its own selection-half threshold (threshold-noise limited)")):
                block = pair[key]
                out += ["", "#### %s" % title, "", block["note"], "",
                        "Decisions differ on %d of %d rows (recoverable %d, harmful %d, both wrong %d). Accuracy %.4f (low) against "
                        "%.4f (FP32); macro-F1 %.4f against %.4f." % (
                            block["decisions_differing"], pair["evaluation_rows"], block["recoverable_low_wrong_high_right"],
                            block["harmful_low_right_high_wrong"], block["both_wrong"], block["always_low"]["accuracy"],
                            block["always_high"]["accuracy"], block["always_low"]["macro_f1"], block["always_high"]["macro_f1"]), "",
                        "| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Agreement with always-high | Measured cost vs always-high |",
                        "|---:|---:|---:|---:|---:|---:|---:|"]
                for r in block["confidence_routing"]:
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
    (args.output / "cpu_probe.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "cpu_probe.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
