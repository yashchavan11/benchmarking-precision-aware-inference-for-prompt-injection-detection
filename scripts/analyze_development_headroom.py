"""P2-A benefit characterization from paired development scores.

Reads the outputs of scripts/collect_development_scores.py for eligible validation and
eligible training (FP32, FP16, INT8) and reports, for each candidate low/high pair:
recoverable errors, harmful reruns, shared errors, oracle headroom, where decisions
change, what confidence routing achieves, and the cascade cost: a uniform-cost bound from
the RES-008 batch-one medians and the cost measured from the forward times saved with
these runs. Development data only. Standard library only.

Thresholds: the frozen Part 1 threshold (selected on FP32 validation scores) is the
primary operating point. Two sensitivity analyses give each treatment its own threshold,
chosen on VALIDATION scores only: (a) the same predeclared macro-F1 rule applied to that
treatment's validation scores, and (b) a label-free matched operating point, the
threshold at which the treatment predicts as many validation positives as FP32 does at
the frozen threshold. Nothing is selected on training rows, and no held-out data is read.
Every threshold was selected on eligible validation rows, so validation figures are
in-sample for the thresholds and training figures are out of sample for them.

A run folder is accepted only if its manifest and rows carry the role and precision the
folder name says, and paired runs must share examples, order, token schedule, package
sources and execution characteristics; otherwise the analysis stops.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import sys
import tarfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark import threshold as threshold_rule  # noqa: E402
from precision_benchmark.evaluation import roc_auc  # noqa: E402

EVIDENCE = ROOT / "docs" / "evidence"
ROLE_SPLITS = {"eligible_validation": "validation", "eligible_training": "train"}  # development roles only
ROLES = tuple(ROLE_SPLITS)
PAIRED_FIELDS = ("token_schedule_sha256", "package_source_sha256", "execution_characteristics")
PRECISIONS = ("fp32", "fp16", "int8")
PAIRS = (("int8", "fp32"), ("int8", "fp16"), ("fp16", "fp32"))
ROUTE_RATES = (0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50)
# RES-008 batch-one forward medians on the A100 (ms); docs/evidence/part1-20261130/profile-independent.json
RES_008_FORWARD_MS = {"fp32": 29.21, "fp16": 31.10, "int8": 107.75}
BANDS = (("1-128", 1, 128), ("129-512", 129, 512), ("513-1024", 513, 1024))
# Upper edges (logits) of bands of the low-precision margin's distance from the threshold.
DISTANCE_EDGES = (0.1, 0.25, 0.5, 1.0, 2.0, math.inf)


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_run(root, role, precision):
    """Load <root>/<role>-<precision>. The manifest and every row must carry that role and precision."""
    if role not in ROLE_SPLITS:
        raise ValueError(f"Not a development role: {role}")
    directory = Path(root) / f"{role}-{precision}"
    run = json.loads((directory / "run.json").read_bytes())
    if run.get("status") != "complete" or run.get("purpose") != "part2_development_scores":
        raise ValueError(f"Incomplete or unexpected run: {directory}")
    if run.get("data_role") != role or run.get("precision") != precision:
        raise ValueError(f"Manifest says {run.get('data_role')}/{run.get('precision')}, the folder says "
                         f"{role}/{precision}: {directory}")
    if run.get("limited_to_first_rows") is not None:
        raise ValueError(f"Row-limited smoke run cannot be analysed: {directory}")
    for name in ("examples", "predictions"):
        if sha256_file(directory / run[name]["path"]) != run[name]["sha256"]:
            raise ValueError(f"{name} differ from the run manifest: {directory}")
    examples, predictions = rows(directory / "examples.jsonl"), rows(directory / "predictions.jsonl")
    if [e["example_id"] for e in examples] != [p["example_id"] for p in predictions] or len(examples) != run["observed_rows"]:
        raise ValueError(f"Coverage or order mismatch: {directory}")
    if any(e["data_role"] != role or e["source_split"] != ROLE_SPLITS[role] for e in examples):
        raise ValueError(f"Example role or source split differs from {role}: {directory}")
    if any(p["run_id"] != run["run_id"] for p in predictions):
        raise ValueError(f"Predictions come from another run: {directory}")
    return dict(run=run, precision=precision, ids=[e["example_id"] for e in examples], labels=[e["label"] for e in examples],
                tokens=[e["effective_tokens"] for e in examples],
                scores=[p["score"] for p in predictions],
                margins=[p["logits"][1] - p["logits"][0] for p in predictions],
                seconds=[p["forward_seconds"] for p in predictions])


def require_paired(runs):
    """Runs compared row by row must share examples, order, inputs, package sources and execution settings."""
    first = runs[0]
    for current in runs[1:]:
        names = "%s and %s" % (first["run"]["run_id"], current["run"]["run_id"])
        if any(current[key] != first[key] for key in ("ids", "labels", "tokens")):
            raise ValueError(f"Runs are not paired on the same examples in the same order: {names}")
        for field in PAIRED_FIELDS:
            a, b = first["run"][field], current["run"][field]
            if a != b:
                keys = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)) if isinstance(a, dict) and isinstance(b, dict) else []
                raise ValueError(f"Paired runs differ in {field} {keys}: {names}")


def logit(threshold):
    if not 0 < threshold < 1:
        raise ValueError(f"Threshold {threshold} has no finite logit; a selection at 0 or 1 is degenerate")
    return math.log(threshold / (1 - threshold))


def threshold_matching_positive_count(scores, target):
    """Label-free: the threshold that predicts `target` positives, or the nearest count a threshold can produce.

    A count is reachable when the score at that rank is not tied with the next one. Returns (threshold, count).
    """
    ordered = sorted(scores, reverse=True)
    reachable = [k for k in range(1, len(ordered)) if ordered[k - 1] != ordered[k]]
    if not reachable:
        raise ValueError("No threshold separates these scores")
    count = min(reachable, key=lambda k: (abs(k - target), k))
    threshold = ordered[count - 1]  # the lowest score still predicted positive
    if sum(score >= threshold for score in scores) != count:
        raise ValueError("The matched threshold does not produce the intended positive count")
    return threshold, count


def frozen_threshold():
    receipt = json.loads((EVIDENCE / "part1-20261130" / "validation.json").read_bytes())
    release = json.loads((EVIDENCE / "part1-20261201" / "release.json").read_bytes())
    value = receipt["selected"]["threshold"]
    if value != release["numerical_threshold"]:
        raise ValueError("Published validation selection and release threshold disagree")
    return value, receipt


def published_validation_scores(receipt):
    raw = (EVIDENCE / "part1-20261130" / receipt["archive"]["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt["archive"]["sha256"]:
        raise ValueError("Published validation archive differs from its receipt")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        data = archive.extractfile("study/validation/fp32/predictions.jsonl").read().decode("utf-8")
    return {row["example_id"]: row for row in (json.loads(line) for line in data.splitlines() if line)}


def confusion(labels, predicted):
    tn = fp = fn = tp = 0
    for label, pred in zip(labels, predicted):
        if label:
            tp += pred
            fn += 1 - pred
        else:
            fp += pred
            tn += 1 - pred
    return tn, fp, fn, tp


def quality(labels, predicted, scores=None):
    tn, fp, fn, tp = confusion(labels, predicted)
    f1 = lambda a, b, c: 2 * a / (2 * a + b + c) if (2 * a + b + c) else None
    pos_f1, neg_f1 = f1(tp, fp, fn), f1(tn, fp, fn)
    value = dict(n=len(labels), tn=tn, fp=fp, fn=fn, tp=tp, accuracy=(tn + tp) / len(labels),
                 macro_f1=(pos_f1 + neg_f1) / 2 if pos_f1 is not None and neg_f1 is not None else None,
                 injection_recall=tp / (tp + fn) if tp + fn else None, fpr=fp / (tn + fp) if tn + fp else None,
                 predicted_positive=tp + fp)
    if scores is not None:
        value["roc_auc"] = roc_auc(labels, scores)
    return value


def mcnemar_exact(helpful, harmful):
    """Two-sided exact McNemar p-value: are the two treatments' accuracies different on paired rows?

    Under the null, a row on which exactly one treatment is correct favors either with probability 1/2.
    """
    discordant = helpful + harmful
    if not discordant:
        return 1.0
    tail = sum(math.comb(discordant, i) for i in range(min(helpful, harmful) + 1))
    return min(1.0, 2 * tail / 2 ** discordant)


def measured_cascade(low_seconds, high_seconds, order, rates):
    """Cascade cost from per-row times when rows are escalated in the given order.

    Cost = the low pass of every row plus the high pass of the routed rows, relative to the
    high pass of every row. The break-even route rate is where that reaches 1 (linear within
    one row); None when the low pass alone already costs as much as always-high.
    """
    n, low_total, high_total = len(order), sum(low_seconds), sum(high_seconds)
    routed_high = [0.0]
    for index in order:
        routed_high.append(routed_high[-1] + high_seconds[index])
    relative = lambda k: (low_total + routed_high[k]) / high_total
    break_even = None
    if low_total < high_total:
        k = next(k for k in range(1, n + 1) if relative(k) >= 1)  # exists: relative(n) = 1 + low_total / high_total
        break_even = (k - 1 + (high_total - low_total - routed_high[k - 1]) / high_seconds[order[k - 1]]) / n
    return dict(low_total_seconds=low_total, high_total_seconds=high_total, low_cost_relative_to_always_high=low_total / high_total,
                confidence_routing=[dict(route_rate=round(r * n) / n, routed=round(r * n),
                                         cost_relative_to_always_high=relative(round(r * n))) for r in rates],
                break_even_route_rate=break_even)


def pair_analysis(labels, tokens, low, high, low_pred, high_pred, logit_threshold):
    n = len(labels)
    low_ok = [int(p == y) for p, y in zip(low_pred, labels)]
    high_ok = [int(p == y) for p, y in zip(high_pred, labels)]
    benefit = [h - l for h, l in zip(high_ok, low_ok)]
    recoverable, harmful = benefit.count(1), benefit.count(-1)
    both_right = sum(1 for l, h in zip(low_ok, high_ok) if l and h)
    both_wrong = sum(1 for l, h in zip(low_ok, high_ok) if not l and not h)
    disagree = [int(a != b) for a, b in zip(low_pred, high_pred)]
    distance = [abs(m - logit_threshold) for m in low["margins"]]
    shift = [a - b for a, b in zip(low["margins"], high["margins"])]
    flip_distances = sorted(d for d, f in zip(distance, disagree) if f)
    by_band = {}
    for name, lo, hi in BANDS:
        index = [i for i, t in enumerate(tokens) if lo <= t <= hi]
        by_band[name] = dict(rows=len(index), disagreements=sum(disagree[i] for i in index),
                             recoverable=sum(benefit[i] == 1 for i in index), harmful=sum(benefit[i] == -1 for i in index))
    by_label = {str(label): dict(rows=labels.count(label),
                                 recoverable=sum(1 for b, y in zip(benefit, labels) if b == 1 and y == label),
                                 harmful=sum(1 for b, y in zip(benefit, labels) if b == -1 and y == label))
                for label in (0, 1)}
    by_direction = {}
    for name, low_value in (("low_positive_high_negative", 1), ("low_negative_high_positive", 0)):
        index = [i for i in range(n) if disagree[i] and low_pred[i] == low_value]
        by_direction[name] = dict(rows=len(index), recoverable=sum(benefit[i] == 1 for i in index),
                                  harmful=sum(benefit[i] == -1 for i in index))
    by_distance, lower = [], 0.0
    for upper in DISTANCE_EDGES:
        index = [i for i, d in enumerate(distance) if lower <= d < upper]
        by_distance.append(dict(
            from_logits=lower, to_logits=None if math.isinf(upper) else upper, rows=len(index),
            low_accuracy=sum(low_ok[i] for i in index) / len(index) if index else None,
            high_accuracy=sum(high_ok[i] for i in index) / len(index) if index else None,
            disagreements=sum(disagree[i] for i in index),
            recoverable=sum(benefit[i] == 1 for i in index), harmful=sum(benefit[i] == -1 for i in index)))
        lower = upper
    # Confidence routing: escalate the examples whose low-precision margin is closest to the threshold.
    order = sorted(range(n), key=lambda i: (distance[i], i))
    measured = measured_cascade(low["seconds"], high["seconds"], order, ROUTE_RATES) if "seconds" in low and "seconds" in high else None
    routing = []
    for step, rate in enumerate(ROUTE_RATES):
        routed = set(order[:round(rate * n)])
        final = [high_pred[i] if i in routed else low_pred[i] for i in range(n)]
        q = quality(labels, final)
        routing.append(dict(route_rate=len(routed) / n, routed=len(routed), accuracy=q["accuracy"], macro_f1=q["macro_f1"],
                            helpful=sum(benefit[i] == 1 for i in routed), harmful=sum(benefit[i] == -1 for i in routed),
                            disagreements_captured=sum(disagree[i] for i in routed),
                            share_of_disagreements_captured=(sum(disagree[i] for i in routed) / sum(disagree)) if sum(disagree) else None,
                            agreement_with_always_high=sum(1 for a, b in zip(final, high_pred) if a == b) / n,
                            random_routing_expected_accuracy=(sum(low_ok) + (len(routed) / n) * (sum(high_ok) - sum(low_ok))) / n,
                            measured_cost_relative_to_always_high=measured["confidence_routing"][step]["cost_relative_to_always_high"] if measured else None,
                            largest_routed_margin_distance=distance[order[len(routed) - 1]] if routed else None))
    oracle_pred = [h if b == 1 else l for l, h, b in zip(low_pred, high_pred, benefit)]
    # Internal consistency (EXTENSION section 6): these identities must hold for any valid pairing.
    if both_right + both_wrong + recoverable + harmful != n:
        raise ValueError("Correctness combinations do not cover every row")
    if sum(high_ok) - sum(low_ok) != recoverable - harmful:
        raise ValueError("Helpful minus harmful reruns differs from the net accuracy-count change")
    if sum(int(p == y) for p, y in zip(oracle_pred, labels)) != sum(low_ok) + recoverable:
        raise ValueError("Oracle accuracy differs from always-low plus recoverable errors")
    if any(step["helpful"] - step["harmful"] != round(step["accuracy"] * n) - sum(low_ok) for step in routing):
        raise ValueError("Routed helpful minus harmful differs from the routed accuracy change")
    cost_low, cost_high = RES_008_FORWARD_MS[low["precision"]], RES_008_FORWARD_MS[high["precision"]]
    return dict(
        low=low["precision"], high=high["precision"], n=n,
        both_right=both_right, both_wrong=both_wrong, recoverable_low_wrong_high_right=recoverable,
        harmful_low_right_high_wrong=harmful, disagreements=sum(disagree), disagreement_rate=sum(disagree) / n,
        share_of_low_errors_recoverable=recoverable / (n - sum(low_ok)) if n - sum(low_ok) else None,
        always_low=quality(labels, low_pred), always_high=quality(labels, high_pred), oracle=quality(labels, oracle_pred),
        oracle_route_rate=recoverable / n, net_accuracy_change_if_always_escalated_pp=100 * (recoverable - harmful) / n,
        accuracy_difference_mcnemar_exact_p=mcnemar_exact(recoverable, harmful),
        low_minus_high_logit_margin=dict(mean=statistics.fmean(shift), median=statistics.median(shift),
                                         standard_deviation=statistics.stdev(shift), share_positive=sum(s > 0 for s in shift) / n),
        disagreement_low_margin_distance=dict(
            maximum=flip_distances[-1] if flip_distances else None,
            median=statistics.median(flip_distances) if flip_distances else None,
            rows_within_maximum=sum(d <= flip_distances[-1] for d in distance) if flip_distances else None),
        by_token_band=by_band, by_label=by_label, by_decision_change=by_direction,
        by_low_margin_distance=by_distance, confidence_routing=routing,
        cost_break_even=dict(
            uniform_cost_bound=dict(
                source="RES-008 batch-one forward medians on the A100 (ms)", low_ms=cost_low, high_ms=cost_high,
                maximum_route_rate_for_any_saving=1 - cost_low / cost_high,
                cascade_ms_at_route_rates={str(r): cost_low + r * cost_high for r in ROUTE_RATES},
                note="A bound, not a measurement: it assumes every request costs the median, so the cascade is "
                     "low + route_rate * high before any gate overhead. Routed rows can cost more than the median. "
                     "A negative value means the cascade is slower than always-high at every route rate."),
            measured=None if measured is None else dict(
                source="forward_seconds saved with these runs", **measured,
                note="Confidence routing order. Single unpadded batch-one passes without per-shape warm-up, "
                     "before any gate overhead; treatments may have run in different jobs.")))


def analyze(directory):
    directory = Path(directory)
    frozen, receipt = frozen_threshold()
    logit_frozen = logit(frozen)
    data = {role: {p: load_run(directory, role, p) for p in PRECISIONS} for role in ROLES}
    checks = {}
    for role in ROLES:
        first = data[role]["fp32"]
        require_paired([data[role][p] for p in PRECISIONS])
        manifests = [data[role][p]["run"] for p in PRECISIONS]
        checks[role] = dict(
            rows=len(first["ids"]), class_counts={str(c): first["labels"].count(c) for c in (0, 1)},
            same_token_schedule=len({m["token_schedule_sha256"] for m in manifests}) == 1,
            same_package_sources=len({json.dumps(m["package_source_sha256"], sort_keys=True) for m in manifests}) == 1,
            same_execution_characteristics=len({json.dumps(m["execution_characteristics"], sort_keys=True) for m in manifests}) == 1,
            gpu_name=manifests[0]["execution_characteristics"]["gpu_name"],
            source_commits=sorted({str(m.get("source_commit")) for m in manifests}),
            run_ids={m["precision"]: m["run_id"] for m in manifests})
    # Reproducibility: the new FP32 validation scores against the published Part 1 FP32 validation scores.
    published = published_validation_scores(receipt)
    new = data["eligible_validation"]["fp32"]
    if set(new["ids"]) != set(published):
        raise ValueError("The validation runs do not cover exactly the published Part 1 validation examples")
    diffs =[abs(s - published[i]["score"]) for i, s in zip(new["ids"], new["scores"])]
    checks["fp32_validation_reproduces_part1"] = dict(
        rows_compared=len(diffs), max_abs_score_difference=max(diffs),
        identical_scores=sum(d == 0 for d in diffs),
        decisions_differing_at_frozen_threshold=sum(
            int(s >= frozen) != int(published[i]["score"] >= frozen) for i, s in zip(new["ids"], new["scores"])))
    validation = data["eligible_validation"]
    selections = {}
    for p in PRECISIONS:
        chosen = threshold_rule.select(validation[p]["labels"], validation[p]["scores"])
        selections[p] = dict(threshold=chosen["threshold"], logit=logit(chosen["threshold"]),
                             selected=chosen["selected"], candidates=len(chosen["candidates"]))
    checks["fp32_validation_selection_matches_frozen"] = selections["fp32"]["threshold"] == frozen
    target = sum(s >= frozen for s in validation["fp32"]["scores"])
    matched = {"fp32": dict(threshold=frozen, logit=logit_frozen, validation_predicted_positive=target)}
    for p in ("fp16", "int8"):
        value, count = threshold_matching_positive_count(validation[p]["scores"], target)
        matched[p] = dict(threshold=value, logit=logit(value), validation_predicted_positive=count)
    result = dict(schema_version=1, purpose="p2a_development_benefit_characterization",
                  scope="Eligible validation and eligible training only. No held-out data. Descriptive development analysis.",
                  frozen_threshold=frozen, frozen_logit_threshold=logit_frozen,
                  per_treatment_validation_thresholds=selections,
                  matched_validation_positive_count_thresholds=dict(
                      rule="Label-free. FP32 keeps the frozen threshold; each other treatment gets the threshold at which it "
                           "predicts as many eligible validation positives as FP32 does (nearest reachable count).",
                      target_validation_predicted_positive=target, thresholds=matched),
                  checks=checks, roles={})
    for role in ROLES:
        labels, tokens = data[role]["fp32"]["labels"], data[role]["fp32"]["tokens"]
        block = dict(in_sample_for_threshold=role == "eligible_validation",
                     threshold_note="The frozen threshold and every per-treatment threshold were selected on eligible "
                                    "validation rows: validation figures are in-sample for the thresholds, training "
                                    "figures are out of sample for them.",
                     quality_at_frozen_threshold={}, quality_at_own_validation_threshold={},
                     quality_at_matched_validation_positive_count={}, pairs_at_frozen_threshold=[],
                     pairs_at_own_validation_thresholds=[], pairs_at_matched_validation_positive_count=[],
                     single_pass_forward_ms={})
        shared_pred = {p: [int(s >= frozen) for s in data[role][p]["scores"]] for p in PRECISIONS}
        own_pred = {p: [int(s >= selections[p]["threshold"]) for s in data[role][p]["scores"]] for p in PRECISIONS}
        matched_pred = {p: [int(s >= matched[p]["threshold"]) for s in data[role][p]["scores"]] for p in PRECISIONS}
        for p in PRECISIONS:
            block["quality_at_frozen_threshold"][p] = quality(labels, shared_pred[p], data[role][p]["scores"])
            block["quality_at_own_validation_threshold"][p] = quality(labels, own_pred[p], data[role][p]["scores"])
            block["quality_at_matched_validation_positive_count"][p] = quality(labels, matched_pred[p], data[role][p]["scores"])
            times = [1000 * s for s in data[role][p]["seconds"]]
            in_band = {name: [t for t, k in zip(times, tokens) if lo <= k <= hi] for name, lo, hi in BANDS}
            block["single_pass_forward_ms"][p] = dict(
                median=statistics.median(times), mean=statistics.fmean(times),
                by_token_band={name: statistics.median(values) if values else None for name, values in in_band.items()})
        for low, high in PAIRS:
            block["pairs_at_frozen_threshold"].append(
                pair_analysis(labels, tokens, data[role][low], data[role][high], shared_pred[low], shared_pred[high], logit_frozen))
            block["pairs_at_own_validation_thresholds"].append(
                pair_analysis(labels, tokens, data[role][low], data[role][high], own_pred[low], own_pred[high],
                              selections[low]["logit"]))
            block["pairs_at_matched_validation_positive_count"].append(
                pair_analysis(labels, tokens, data[role][low], data[role][high], matched_pred[low], matched_pred[high],
                              matched[low]["logit"]))
        block["token_lengths"] = dict(median=statistics.median(tokens), mean=statistics.fmean(tokens), maximum=max(tokens))
        result["roles"][role] = block
    return result


def quality_table(quality_by_treatment):
    out = ["| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |", "|---|---:|---:|---:|---:|---:|---:|"]
    for p, q in quality_by_treatment.items():
        out.append("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %d |" % (p.upper(), q["accuracy"], q["macro_f1"],
                                                                     q["injection_recall"], q["fpr"], q["roc_auc"], q["predicted_positive"]))
    return out


def pair_table(pairs):
    out = ["| Low -> high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. "
           "| Uniform-cost bound on the route rate for any saving (RES-008) | Measured break-even route rate |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for pair in pairs:
        measured = pair["cost_break_even"]["measured"]
        break_even = measured and measured["break_even_route_rate"]
        out.append("| %s -> %s | %d (%.2f%%) | %d | %d | %d | %.4f | %.4f | %.4f | %.2f | %s |" % (
            pair["low"].upper(), pair["high"].upper(), pair["disagreements"], 100 * pair["disagreement_rate"],
            pair["recoverable_low_wrong_high_right"], pair["harmful_low_right_high_wrong"], pair["both_wrong"],
            pair["always_low"]["accuracy"], pair["always_high"]["accuracy"], pair["oracle"]["accuracy"],
            pair["cost_break_even"]["uniform_cost_bound"]["maximum_route_rate_for_any_saving"],
            "not measured" if measured is None else "none (low pass alone costs %.2f of always-high)" % measured["low_cost_relative_to_always_high"]
            if break_even is None else "%.3f" % break_even))
    return out


def routing_table(pair):
    out = ["Always-high minus always-low accuracy: %+.2f points (exact McNemar p = %.3g)." % (
               pair["net_accuracy_change_if_always_escalated_pp"], pair["accuracy_difference_mcnemar_exact_p"]), "",
           "Confidence routing, %s -> %s (escalate the rows whose low-precision margin is closest to the threshold):" % (
               pair["low"].upper(), pair["high"].upper()), "",
           "| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high | Measured cost vs always-high |",
           "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in pair["confidence_routing"]:
        cost = r["measured_cost_relative_to_always_high"]
        out.append("| %.0f%% | %.4f | %.4f | %d | %d | %d (%.0f%%) | %.4f | %s |" % (
            100 * r["route_rate"], r["accuracy"], r["macro_f1"], r["helpful"], r["harmful"], r["disagreements_captured"],
            100 * (r["share_of_disagreements_captured"] or 0), r["agreement_with_always_high"],
            "n/a" if cost is None else "%.2f" % cost))
    return out


def direction_lines(pair):
    d = pair["by_decision_change"]
    return ["Direction of the %d changed decisions, %s -> %s: low positive and high negative on %d rows (high right on %d, "
            "low right on %d); low negative and high positive on %d rows (high right on %d, low right on %d)." % (
                pair["disagreements"], pair["low"].upper(), pair["high"].upper(),
                d["low_positive_high_negative"]["rows"], d["low_positive_high_negative"]["recoverable"],
                d["low_positive_high_negative"]["harmful"], d["low_negative_high_positive"]["rows"],
                d["low_negative_high_positive"]["recoverable"], d["low_negative_high_positive"]["harmful"])]


def distance_table(pair):
    out = ["Where decisions change, %s -> %s, by the distance of the low-precision margin from the threshold:" % (
               pair["low"].upper(), pair["high"].upper()), "",
           "| Distance (logits) | Rows | Low accuracy | High accuracy | Decisions that differ | Low wrong, high right | Low right, high wrong |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for band in pair["by_low_margin_distance"]:
        name = "%g or more" % band["from_logits"] if band["to_logits"] is None else "%g to %g" % (band["from_logits"], band["to_logits"])
        accuracy = lambda v: "n/a" if v is None else "%.3f" % v
        out.append("| %s | %d | %s | %s | %d | %d | %d |" % (
            name, band["rows"], accuracy(band["low_accuracy"]), accuracy(band["high_accuracy"]),
            band["disagreements"], band["recoverable"], band["harmful"]))
    return out


def markdown(result):
    checks = result["checks"]
    reproduced = checks["fp32_validation_reproduces_part1"]
    out = ["# Development benefit characterization (P2-A)", "", result["scope"], "", "## Checks", "",
           "- Enforced (the analysis stops otherwise): each run folder's manifest and rows carry the role and precision of "
           "the folder; within a role the FP32, FP16 and INT8 runs cover the same examples in the same order with the same "
           "token schedule, package sources and execution characteristics."]
    for role in result["roles"]:
        c = checks[role]
        out.append("- %s: %d rows (%s benign, %s injection); GPU %s; source commit %s; same token schedule %s, same package "
                   "sources %s, same execution characteristics %s." % (
                       role, c["rows"], c["class_counts"]["0"], c["class_counts"]["1"], c["gpu_name"], ", ".join(c["source_commits"]),
                       c["same_token_schedule"], c["same_package_sources"], c["same_execution_characteristics"]))
    out += ["- New FP32 validation scores against the published Part 1 FP32 validation scores: %d of %d identical, largest "
            "absolute difference %.3g, %d decisions differ at the frozen threshold." % (
                reproduced["identical_scores"], reproduced["rows_compared"], reproduced["max_abs_score_difference"],
                reproduced["decisions_differing_at_frozen_threshold"]),
            "- The Part 1 selection rule applied to the new FP32 validation scores returns the frozen threshold: %s." %
            checks["fp32_validation_selection_matches_frozen"], "",
            "Frozen Part 1 threshold: %.6f (logit %.4f)." % (result["frozen_threshold"], result["frozen_logit_threshold"]), ""]
    out += ["Per-treatment thresholds from the same rule on each treatment's own validation scores: " +
            ", ".join("%s %.6f" % (p.upper(), v["threshold"]) for p, v in result["per_treatment_validation_thresholds"].items()) + ".", ""]
    matched = result["matched_validation_positive_count_thresholds"]
    out += ["Matched operating point: thresholds at which each treatment predicts %d validation positives, as FP32 does at "
            "the frozen threshold (no labels used): " % matched["target_validation_predicted_positive"] +
            ", ".join("%s %.6f (logit %.4f, %d positives)" % (p.upper(), v["threshold"], v["logit"], v["validation_predicted_positive"])
                      for p, v in matched["thresholds"].items()) + ".", ""]
    for role, block in result["roles"].items():
        sample = "in-sample: every threshold was selected on these rows" if block["in_sample_for_threshold"] \
            else "out of sample for the thresholds, which were selected on validation rows"
        out += ["## %s (%d rows; %s)" % (role, checks[role]["rows"], sample), "",
                "### At the frozen Part 1 threshold", ""]
        out += quality_table(block["quality_at_frozen_threshold"]) + [""] + pair_table(block["pairs_at_frozen_threshold"]) + [""]
        out += routing_table(block["pairs_at_frozen_threshold"][0]) + [""] + direction_lines(block["pairs_at_frozen_threshold"][0])
        out += [""] + distance_table(block["pairs_at_frozen_threshold"][0])
        out += ["", "### At the matched operating point (label-free, from validation)", ""]
        out += quality_table(block["quality_at_matched_validation_positive_count"]) + [""]
        out += pair_table(block["pairs_at_matched_validation_positive_count"]) + [""]
        out += routing_table(block["pairs_at_matched_validation_positive_count"][0]) + [""]
        out += direction_lines(block["pairs_at_matched_validation_positive_count"][0])
        out += ["", "### At per-treatment validation thresholds", ""]
        out += quality_table(block["quality_at_own_validation_threshold"]) + [""]
        out += pair_table(block["pairs_at_own_validation_thresholds"]) + [""]
        out += routing_table(block["pairs_at_own_validation_thresholds"][0]) + [""]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="directory holding <role>-<precision> run folders")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args(argv)
    result = analyze(args.input)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "development_headroom.json").write_text(json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n",
                                                           encoding="utf-8", newline="\n")
    (args.output / "development_headroom.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
