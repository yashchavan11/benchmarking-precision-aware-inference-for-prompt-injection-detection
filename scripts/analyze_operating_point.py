"""Is INT8's Test-A macro-F1 edge better detection, or a shifted operating point?

Descriptive post hoc analysis of the already published, already seen Part 1 Test-A
predictions (RES-009). It selects nothing: no threshold, policy or model choice for any
later evaluation is taken from this output. Standard library only.

The shared Part 1 threshold was selected on FP32 validation scores. If another treatment
shifts scores systematically, it runs at a different operating point under that shared
threshold. This script separates the two effects by comparing INT8 with FP32 moved to the
same number of predicted positives, and with a threshold-free ranking metric.

The bootstrap reuses the Part 1 design and random sequence (class-stratified paired
exact-text clusters, 2,000 draws, seed 20261128), so the frozen-threshold intervals
reproduce the published ones exactly; that is checked.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import random
import statistics
import sys
import tarfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark.evaluation import roc_auc  # noqa: E402
from precision_benchmark.uncertainty import DEFAULTS, percentile  # noqa: E402

PACKET = ROOT / "docs" / "evidence" / "part1-20261201"
PRECISIONS = ("fp32", "fp16", "int8")


def load_published():
    receipt = json.loads((PACKET / "test-a-receipt.json").read_bytes())
    raw = (PACKET / receipt["archive"]["path"]).read_bytes()
    if len(raw) != receipt["archive"]["bytes"] or hashlib.sha256(raw).hexdigest() != receipt["archive"]["sha256"]:
        raise ValueError("Published Test-A archive differs from its receipt")
    members = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for name in ["study/test-a/comparison/comparison.json", "study/test-a/fp32/examples.jsonl"] + [
                f"study/test-a/{p}/predictions.jsonl" for p in PRECISIONS]:
            members[name] = archive.extractfile(name).read()
    for precision in PRECISIONS:
        observed = hashlib.sha256(members[f"study/test-a/{precision}/predictions.jsonl"]).hexdigest()
        if observed != receipt["runs"][precision]["predictions_sha256"]:
            raise ValueError("Published predictions differ from the receipt")
    rows = lambda raw_bytes: [json.loads(line) for line in raw_bytes.decode("utf-8").splitlines() if line]
    examples = rows(members["study/test-a/fp32/examples.jsonl"])
    ids = [row["example_id"] for row in examples]
    scores, margins = {}, {}
    for precision in PRECISIONS:
        predictions = rows(members[f"study/test-a/{precision}/predictions.jsonl"])
        if [row["example_id"] for row in predictions] != ids:
            raise ValueError("Prediction order differs from examples")
        scores[precision] = [row["score"] for row in predictions]
        margins[precision] = [row["logits"][1] - row["logits"][0] for row in predictions]
    threshold = json.loads(members["study/test-a/comparison/comparison.json"])["threshold"]
    return receipt, examples, scores, margins, threshold


def counts(labels, predicted):
    tn = fp = fn = tp = 0
    for label, pred in zip(labels, predicted):
        if label:
            tp += pred
            fn += 1 - pred
        else:
            fp += pred
            tn += 1 - pred
    return tn, fp, fn, tp


def from_counts(c):
    tn, fp, fn, tp = c
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, predicted_positive=tp + fp, accuracy=(tn + tp) / sum(c),
                macro_f1=(2 * tp / (2 * tp + fp + fn) + 2 * tn / (2 * tn + fp + fn)) / 2,
                injection_recall=tp / (tp + fn), fpr=fp / (tn + fp))


def threshold_for_positive_count(scores, k):
    """Cut between the k-th and (k+1)-th largest score; requires 0 < k < n and no tie across the cut."""
    ordered = sorted(scores, reverse=True)
    if not 0 < k < len(ordered):
        raise ValueError("The positive count must be between 1 and n - 1")
    if ordered[k - 1] == ordered[k]:
        raise ValueError("Tie at the requested operating point")
    cut = (ordered[k - 1] + ordered[k]) / 2
    if cut <= ordered[k]:  # adjacent floats: the midpoint rounded down onto the lower score
        cut = ordered[k - 1]
    if sum(score >= cut for score in scores) != k:
        raise ValueError("The cut does not produce the requested positive count")
    return cut


def achievable_counts(scores):
    """Positive counts some threshold produces exactly: ranks that are not followed by a tied score."""
    ordered = sorted(scores, reverse=True)
    return {rank for rank in range(1, len(ordered) + 1) if rank == len(ordered) or ordered[rank] != ordered[rank - 1]}


def matched_counts(grid, score_lists):
    """For each grid point, the nearest positive count every score list can produce exactly (the lower one on a tie)."""
    common = sorted(set.intersection(*(achievable_counts(scores) for scores in score_lists)))
    return {point: min(common, key=lambda count: (abs(count - point), count)) for point in grid}


def macro_f1_curve(labels, scores, grid):
    """Macro-F1 when exactly k examples are predicted positive, for each k in grid (skipping ties)."""
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    positives, total_pos, result = 0, sum(labels), {}
    wanted = set(grid)
    for rank, index in enumerate(order, start=1):
        positives += labels[index]
        if rank in wanted and (rank == len(order) or scores[order[rank]] != scores[index]):
            tp, fp = positives, rank - positives
            fn, tn = total_pos - tp, len(labels) - total_pos - fp
            result[rank] = (2 * tp / (2 * tp + fp + fn) + 2 * tn / (2 * tn + fp + fn)) / 2
    return result


def best_macro_f1(labels, scores):
    """Largest macro-F1 over every exact positive count. The threshold itself is deliberately not returned."""
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    positives, total_pos, best = 0, sum(labels), (0.0, None)
    for rank, index in enumerate(order, start=1):
        positives += labels[index]
        if rank < len(order) and scores[order[rank]] == scores[index]:
            continue
        tp, fp = positives, rank - positives
        fn, tn = total_pos - tp, len(labels) - total_pos - fp
        value = (2 * tp / (2 * tp + fp + fn) + 2 * tn / (2 * tn + fp + fn)) / 2
        if value > best[0]:
            best = (value, rank)
    return dict(macro_f1=best[0], predicted_positive=best[1])


def analyze(replicates=DEFAULTS["replicates"], seed=DEFAULTS["seed"]):
    receipt, examples, scores, margins, threshold = load_published()
    labels = [row["label"] for row in examples]
    n = len(labels)
    logit_threshold = math.log(threshold / (1 - threshold))
    frozen = {p: from_counts(counts(labels, [int(s >= threshold) for s in scores[p]])) for p in PRECISIONS}
    for p in PRECISIONS:
        frozen[p]["roc_auc"] = roc_auc(labels, scores[p])
    shift = [a - b for a, b in zip(margins["int8"], margins["fp32"])]
    by_class = {name: [d for d, y in zip(shift, labels) if y == label] for name, label in (("benign", 0), ("injection", 1))}
    k = frozen["int8"]["predicted_positive"]
    matched_threshold = threshold_for_positive_count(scores["fp32"], k)
    matched_pred = [int(s >= matched_threshold) for s in scores["fp32"]]
    matched = from_counts(counts(labels, matched_pred))
    mean_shift = statistics.fmean(shift)
    shifted_logit = logit_threshold - mean_shift
    shifted_pred = [int(m >= shifted_logit) for m in margins["fp32"]]
    shifted = from_counts(counts(labels, shifted_pred))
    debiased_pred = [int(m - mean_shift >= logit_threshold) for m in margins["int8"]]
    debiased = from_counts(counts(labels, debiased_pred))
    fp32_pred = [int(s >= threshold) for s in scores["fp32"]]
    int8_pred = [int(s >= threshold) for s in scores["int8"]]
    # Score ties (INT8 has many) make some positive counts unreachable by any threshold. Each grid point is
    # compared at the nearest count both treatments can produce exactly; the count used is reported.
    grid = list(range(1000, 8001, 250))
    used = matched_counts(grid, [scores["fp32"], scores["int8"]])
    curves = {p: macro_f1_curve(labels, scores[p], used.values()) for p in ("fp32", "int8")}
    curve_rows = [dict(grid_point=g, predicted_positive=used[g], fp32_macro_f1=curves["fp32"][used[g]],
                       int8_macro_f1=curves["int8"][used[g]],
                       int8_minus_fp32_pp=100 * (curves["int8"][used[g]] - curves["fp32"][used[g]])) for g in grid]
    exact_rows = [r for r in curve_rows if r["predicted_positive"] == r["grid_point"]]

    # Part 1 bootstrap design and random sequence (precision_benchmark/uncertainty.py).
    groups = {}
    for index in sorted(range(n), key=lambda i: examples[i]["example_id"]):
        groups.setdefault(examples[index]["raw_text_sha256"], []).append(index)
    strata = [[groups[g] for g in sorted(groups) if labels[groups[g][0]] == label] for label in (0, 1)]
    policies = {"int8_frozen": int8_pred, "fp32_frozen": fp32_pred, "fp32_matched": matched_pred}
    names = {"macro_f1_int8_minus_fp32_frozen": ("int8_frozen", "fp32_frozen", "macro_f1"),
             "accuracy_int8_minus_fp32_frozen": ("int8_frozen", "fp32_frozen", "accuracy"),
             "injection_recall_int8_minus_fp32_frozen": ("int8_frozen", "fp32_frozen", "injection_recall"),
             "fpr_int8_minus_fp32_frozen": ("int8_frozen", "fp32_frozen", "fpr"),
             "macro_f1_int8_frozen_minus_fp32_matched": ("int8_frozen", "fp32_matched", "macro_f1"),
             "accuracy_int8_frozen_minus_fp32_matched": ("int8_frozen", "fp32_matched", "accuracy")}
    point = {name: from_counts(counts(labels, pred)) for name, pred in policies.items()}
    draws = {name: [] for name in list(names) + ["roc_auc_int8_minus_fp32"]}
    rng = random.Random(seed)
    for _ in range(replicates):
        selected = [rng.choice(stratum) for stratum in strata for _ in stratum]
        rows = [index for group in selected for index in group]
        sample_labels = [labels[i] for i in rows]
        sampled = {name: from_counts(counts(sample_labels, [pred[i] for i in rows])) for name, pred in policies.items()}
        for name, (a, b, metric) in names.items():
            draws[name].append(100 * (sampled[a][metric] - sampled[b][metric]))
        draws["roc_auc_int8_minus_fp32"].append(100 * (roc_auc(sample_labels, [scores["int8"][i] for i in rows])
                                                       - roc_auc(sample_labels, [scores["fp32"][i] for i in rows])))
    intervals = {}
    for name, values in draws.items():
        if name in names:
            a, b, metric = names[name]
            estimate = 100 * (point[a][metric] - point[b][metric])
        else:
            estimate = 100 * (frozen["int8"]["roc_auc"] - frozen["fp32"]["roc_auc"])
        intervals[name] = dict(estimate_pp=estimate, lower_pp=percentile(values, 0.025), upper_pp=percentile(values, 0.975))

    published = {}
    with (PACKET / "paired_intervals.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["precision"] == "int8":
                published[row["metric"]] = tuple(float(row[k]) for k in ("estimate_pp", "lower_pp", "upper_pp"))
    reproduced = {}
    for metric in ("macro_f1", "accuracy", "injection_recall", "fpr"):
        mine = intervals[f"{metric}_int8_minus_fp32_frozen"]
        reproduced[metric] = all(math.isclose(a, b, rel_tol=0, abs_tol=1e-9) for a, b in
                                 zip((mine["estimate_pp"], mine["lower_pp"], mine["upper_pp"]), published[metric]))
    return dict(
        schema_version=1, purpose="descriptive_post_hoc_operating_point_analysis",
        scope="Seen Part 1 Test-A predictions (RES-009). Selects nothing for any later evaluation.",
        source=dict(packet="docs/evidence/part1-20261201", archive_sha256=receipt["archive"]["sha256"],
                    job_id=receipt["job_id"]),
        rows=n, injections=sum(labels), threshold=threshold, logit_threshold=logit_threshold,
        frozen_threshold=frozen,
        int8_minus_fp32_logit_margin=dict(
            mean=mean_shift, median=statistics.median(shift), standard_deviation=statistics.stdev(shift),
            share_positive=sum(d > 0 for d in shift) / n,
            mean_benign=statistics.fmean(by_class["benign"]), mean_injection=statistics.fmean(by_class["injection"])),
        fp32_at_int8_predicted_positive_count=dict(threshold=matched_threshold,
            logit_threshold_shift=math.log(matched_threshold / (1 - matched_threshold)) - logit_threshold, **matched),
        fp32_threshold_lowered_by_mean_shift=dict(logit_threshold=shifted_logit, **shifted),
        int8_with_mean_shift_removed=dict(decisions_differing_from_fp32=sum(a != b for a, b in zip(debiased_pred, fp32_pred)),
                                          **debiased),
        best_test_a_macro_f1_descriptive={p: best_macro_f1(labels, scores[p]) for p in PRECISIONS},
        best_test_a_macro_f1_descriptive_note="Description of seen Test-A data. The label-optimal thresholds are not "
                                              "recorded and are never used to select anything.",
        macro_f1_at_equal_predicted_positive_counts=dict(
            grid=dict(first=grid[0], last=grid[-1], step=250, points=len(grid)),
            rows=curve_rows, grid_points=len(curve_rows),
            mean_int8_minus_fp32_pp=statistics.fmean(r["int8_minus_fp32_pp"] for r in curve_rows),
            int8_better_at=sum(r["int8_minus_fp32_pp"] > 0 for r in curve_rows),
            equal_at=sum(r["int8_minus_fp32_pp"] == 0 for r in curve_rows),
            fp32_better_at=sum(r["int8_minus_fp32_pp"] < 0 for r in curve_rows),
            grid_points_matched_exactly=len(exact_rows),
            grid_points_moved_by_score_ties=[dict(grid_point=r["grid_point"], predicted_positive=r["predicted_positive"])
                                             for r in curve_rows if r not in exact_rows],
            mean_int8_minus_fp32_pp_exact_points=statistics.fmean(r["int8_minus_fp32_pp"] for r in exact_rows),
            int8_better_at_exact_points=sum(r["int8_minus_fp32_pp"] > 0 for r in exact_rows),
            distinct_scores={p: len(set(scores[p])) for p in ("fp32", "int8")},
            note="A grid point whose exact count a score tie makes unreachable is compared at the nearest count both "
                 "treatments can produce exactly."),
        bootstrap=dict(method=DEFAULTS["method"], replicates=replicates, seed=seed, confidence=0.95,
                       groups_per_class=[len(s) for s in strata], intervals=intervals,
                       reproduces_published_frozen_intervals=reproduced,
                       note="The matched FP32 threshold is fixed from the full sample; its selection is not resampled."),
        limitations=["Test-A is seen data; this is description, not confirmation.",
                     "Pointwise intervals, not adjusted for multiple comparisons.",
                     "Exact-text groups do not capture near-duplicate dependence."])


def report(result):
    f, m = result["frozen_threshold"], result["fp32_at_int8_predicted_positive_count"]
    iv = result["bootstrap"]["intervals"]
    line = lambda name: "%+.3f [%+.3f, %+.3f]" % (iv[name]["estimate_pp"], iv[name]["lower_pp"], iv[name]["upper_pp"])
    shift = result["int8_minus_fp32_logit_margin"]
    curve = result["macro_f1_at_equal_predicted_positive_counts"]
    best = result["best_test_a_macro_f1_descriptive"]
    moved = curve["grid_points_moved_by_score_ties"]
    text = [
        "# INT8 versus FP32 on Test-A: operating point or detection quality?",
        "",
        "Descriptive post hoc analysis of the published, already seen Part 1 Test-A predictions.",
        "Nothing here selects a threshold or policy for any later evaluation.",
        "",
        "| Policy | Predicted positive | Macro-F1 | Accuracy | Injection recall | FPR |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, row in (("FP32 at the frozen threshold", f["fp32"]), ("INT8 at the frozen threshold", f["int8"]),
                       ("FP32 at INT8's number of predicted positives", m),
                       ("INT8 with its mean logit shift removed", result["int8_with_mean_shift_removed"])):
        text.append("| %s | %d | %.6f | %.6f | %.6f | %.6f |" % (label, row["predicted_positive"], row["macro_f1"],
                                                               row["accuracy"], row["injection_recall"], row["fpr"]))
    text += [
        "",
        "INT8 minus FP32 logit margin: mean %+.4f, standard deviation %.4f, positive on %.1f%% of rows "
        "(benign %+.4f, injection %+.4f)." % (shift["mean"], shift["standard_deviation"], 100 * shift["share_positive"],
                                              shift["mean_benign"], shift["mean_injection"]),
        "",
        "| Contrast (percentage points, 95% paired cluster bootstrap) | Estimate [interval] |",
        "|---|---|",
        "| Macro-F1, INT8 minus FP32, both at the frozen threshold | %s |" % line("macro_f1_int8_minus_fp32_frozen"),
        "| Macro-F1, INT8 at the frozen threshold minus FP32 at the same number of positives | %s |"
        % line("macro_f1_int8_frozen_minus_fp32_matched"),
        "| Accuracy, INT8 at the frozen threshold minus FP32 at the same number of positives | %s |"
        % line("accuracy_int8_frozen_minus_fp32_matched"),
        "| ROC-AUC, INT8 minus FP32 | %s |" % line("roc_auc_int8_minus_fp32"),
        "",
        "At equal numbers of predicted positives on a grid from %d to %d in steps of %d, all %d of %d grid points were "
        "compared: INT8 has the higher macro-F1 at %d, FP32 at %d, and they are equal at %d (mean difference %+.3f points)."
        % (curve["grid"]["first"], curve["grid"]["last"], curve["grid"]["step"], curve["grid_points"], curve["grid"]["points"],
           curve["int8_better_at"], curve["fp32_better_at"], curve["equal_at"], curve["mean_int8_minus_fp32_pp"]),
        "",
        "%d grid points were matched at the exact count (INT8 higher at %d, mean difference %+.3f points). At the other %d "
        "a score tie makes the exact count unreachable (INT8 has %d distinct scores, FP32 %d), so both treatments were "
        "compared at the nearest count both can produce exactly: %s."
        % (curve["grid_points_matched_exactly"], curve["int8_better_at_exact_points"], curve["mean_int8_minus_fp32_pp_exact_points"],
           len(moved), curve["distinct_scores"]["int8"], curve["distinct_scores"]["fp32"],
           ", ".join("%d at %d" % (m["grid_point"], m["predicted_positive"]) for m in moved)),
        "",
        "Largest Test-A macro-F1 at any threshold (description of seen data, never used for selection): "
        + "; ".join("%s %.6f at %d predicted positives (%d at the frozen threshold)" % (
            p.upper(), best[p]["macro_f1"], best[p]["predicted_positive"], f[p]["predicted_positive"]) for p in best) + ".",
        "",
        "Published frozen-threshold intervals reproduced exactly: %s." % result["bootstrap"]["reproduces_published_frozen_intervals"],
        "",
    ]
    return "\n".join(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args(argv)
    result = analyze()
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "operating_point.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n",
                                                      encoding="utf-8", newline="\n")
    (args.output / "operating_point.md").write_text(report(result), encoding="utf-8", newline="\n")
    print(report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
