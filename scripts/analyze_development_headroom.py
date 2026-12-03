"""P2-A benefit characterization from paired development scores.

Reads the outputs of scripts/collect_development_scores.py for eligible validation and
eligible training (FP32, FP16, INT8) and reports, for each candidate low/high pair:
recoverable errors, harmful reruns, shared errors, oracle headroom, where decisions
change, what confidence routing achieves, and the cost break-even implied by measured
batch-one latencies. Development data only. Standard library only.

Thresholds: the frozen Part 1 threshold (selected on FP32 validation scores) is the
primary operating point. Per-treatment thresholds are also selected with the same
predeclared rule on each treatment's own VALIDATION scores, as a sensitivity analysis.
Nothing is selected on training rows, and no held-out data is read.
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
ROLES = ("eligible_validation", "eligible_training")
PRECISIONS = ("fp32", "fp16", "int8")
PAIRS = (("int8", "fp32"), ("int8", "fp16"), ("fp16", "fp32"))
ROUTE_RATES = (0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50)
# RES-008 batch-one forward medians on the A100 (ms); docs/evidence/part1-20261130/profile-independent.json
RES_008_FORWARD_MS = {"fp32": 29.21, "fp16": 31.10, "int8": 107.75}
BANDS = (("1-128", 1, 128), ("129-512", 129, 512), ("513-1024", 513, 1024))


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_run(directory):
    directory = Path(directory)
    run = json.loads((directory / "run.json").read_bytes())
    if run.get("status") != "complete" or run.get("purpose") != "part2_development_scores":
        raise ValueError(f"Incomplete or unexpected run: {directory}")
    if run.get("limited_to_first_rows") is not None:
        raise ValueError(f"Row-limited smoke run cannot be analysed: {directory}")
    for name in ("examples", "predictions"):
        if sha256_file(directory / run[name]["path"]) != run[name]["sha256"]:
            raise ValueError(f"{name} differ from the run manifest: {directory}")
    examples, predictions = rows(directory / "examples.jsonl"), rows(directory / "predictions.jsonl")
    if [e["example_id"] for e in examples] != [p["example_id"] for p in predictions] or len(examples) != run["observed_rows"]:
        raise ValueError(f"Coverage or order mismatch: {directory}")
    if any(e["data_role"] != run["data_role"] for e in examples):
        raise ValueError("Example role differs from run role")
    return dict(run=run, ids=[e["example_id"] for e in examples], labels=[e["label"] for e in examples],
                tokens=[e["effective_tokens"] for e in examples],
                scores=[p["score"] for p in predictions],
                margins=[p["logits"][1] - p["logits"][0] for p in predictions],
                seconds=[p["forward_seconds"] for p in predictions])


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
    # Confidence routing: escalate the examples whose low-precision margin is closest to the threshold.
    order = sorted(range(n), key=lambda i: (distance[i], i))
    routing = []
    for rate in ROUTE_RATES:
        routed = set(order[:round(rate * n)])
        final = [high_pred[i] if i in routed else low_pred[i] for i in range(n)]
        q = quality(labels, final)
        routing.append(dict(route_rate=len(routed) / n, routed=len(routed), accuracy=q["accuracy"], macro_f1=q["macro_f1"],
                            helpful=sum(benefit[i] == 1 for i in routed), harmful=sum(benefit[i] == -1 for i in routed),
                            disagreements_captured=sum(disagree[i] for i in routed),
                            share_of_disagreements_captured=(sum(disagree[i] for i in routed) / sum(disagree)) if sum(disagree) else None,
                            agreement_with_always_high=sum(1 for a, b in zip(final, high_pred) if a == b) / n,
                            random_routing_expected_accuracy=(sum(low_ok) + (len(routed) / n) * (sum(high_ok) - sum(low_ok))) / n,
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
        low_minus_high_logit_margin=dict(mean=statistics.fmean(shift), median=statistics.median(shift),
                                         standard_deviation=statistics.stdev(shift), share_positive=sum(s > 0 for s in shift) / n),
        disagreement_low_margin_distance=dict(
            maximum=flip_distances[-1] if flip_distances else None,
            median=statistics.median(flip_distances) if flip_distances else None,
            rows_within_maximum=sum(d <= flip_distances[-1] for d in distance) if flip_distances else None),
        by_token_band=by_band, by_label=by_label, confidence_routing=routing,
        cost_break_even=dict(
            source="RES-008 batch-one forward medians on the A100 (ms)", low_ms=cost_low, high_ms=cost_high,
            maximum_route_rate_for_any_saving=1 - cost_low / cost_high,
            cascade_ms_at_route_rates={str(r): cost_low + r * cost_high for r in ROUTE_RATES},
            note="Cascade cost per request is low + route_rate * high, before any gate overhead. "
                 "A negative maximum route rate means the cascade is slower than always-high at every route rate."))


def analyze(directory):
    directory = Path(directory)
    frozen, receipt = frozen_threshold()
    logit_frozen = math.log(frozen / (1 - frozen))
    data = {role: {p: dict(load_run(directory / f"{role}-{p}"), precision=p) for p in PRECISIONS} for role in ROLES}
    checks = {}
    for role in ROLES:
        first = data[role]["fp32"]
        for p in PRECISIONS:
            current = data[role][p]
            if current["ids"] != first["ids"] or current["labels"] != first["labels"]:
                raise ValueError("Runs are not paired on the same examples")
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
    diffs = [abs(s - published[i]["score"]) for i, s in zip(new["ids"], new["scores"])]
    checks["fp32_validation_reproduces_part1"] = dict(
        rows_compared=len(diffs), max_abs_score_difference=max(diffs),
        identical_scores=sum(d == 0 for d in diffs),
        decisions_differing_at_frozen_threshold=sum(
            int(s >= frozen) != int(published[i]["score"] >= frozen) for i, s in zip(new["ids"], new["scores"])))
    validation = data["eligible_validation"]
    selections = {}
    for p in PRECISIONS:
        chosen = threshold_rule.select(validation[p]["labels"], validation[p]["scores"])
        selections[p] = dict(threshold=chosen["threshold"], logit=math.log(chosen["threshold"] / (1 - chosen["threshold"])),
                             selected=chosen["selected"], candidates=len(chosen["candidates"]))
    checks["fp32_validation_selection_matches_frozen"] = selections["fp32"]["threshold"] == frozen
    result = dict(schema_version=1, purpose="p2a_development_benefit_characterization",
                  scope="Eligible validation and eligible training only. No held-out data. Descriptive development analysis.",
                  frozen_threshold=frozen, frozen_logit_threshold=logit_frozen,
                  per_treatment_validation_thresholds=selections, checks=checks, roles={})
    for role in ROLES:
        labels, tokens = data[role]["fp32"]["labels"], data[role]["fp32"]["tokens"]
        block = dict(quality_at_frozen_threshold={}, quality_at_own_validation_threshold={}, pairs_at_frozen_threshold=[],
                     pairs_at_own_validation_thresholds=[], single_pass_forward_ms={})
        shared_pred = {p: [int(s >= frozen) for s in data[role][p]["scores"]] for p in PRECISIONS}
        own_pred = {p: [int(s >= selections[p]["threshold"]) for s in data[role][p]["scores"]] for p in PRECISIONS}
        for p in PRECISIONS:
            block["quality_at_frozen_threshold"][p] = quality(labels, shared_pred[p], data[role][p]["scores"])
            block["quality_at_own_validation_threshold"][p] = quality(labels, own_pred[p], data[role][p]["scores"])
            times = [1000 * s for s in data[role][p]["seconds"]]
            block["single_pass_forward_ms"][p] = dict(
                median=statistics.median(times), mean=statistics.fmean(times),
                by_token_band={name: statistics.median([t for t, k in zip(times, tokens) if lo <= k <= hi] or [float("nan")])
                               for name, lo, hi in BANDS})
        for low, high in PAIRS:
            block["pairs_at_frozen_threshold"].append(
                pair_analysis(labels, tokens, data[role][low], data[role][high], shared_pred[low], shared_pred[high], logit_frozen))
            block["pairs_at_own_validation_thresholds"].append(
                pair_analysis(labels, tokens, data[role][low], data[role][high], own_pred[low], own_pred[high],
                              selections[low]["logit"]))
        block["token_lengths"] = dict(median=statistics.median(tokens), mean=statistics.fmean(tokens), maximum=max(tokens))
        result["roles"][role] = block
    return result


def markdown(result):
    out = ["# Development benefit characterization (P2-A)", "", result["scope"], "",
           "Frozen Part 1 threshold: %.6f (logit %.4f)." % (result["frozen_threshold"], result["frozen_logit_threshold"]), ""]
    out += ["Per-treatment thresholds from the same rule on each treatment's own validation scores: " +
            ", ".join("%s %.6f" % (p.upper(), v["threshold"]) for p, v in result["per_treatment_validation_thresholds"].items()) + ".", ""]
    for role, block in result["roles"].items():
        out += ["## %s (%d rows)" % (role, result["checks"][role]["rows"]), "",
                "| Treatment | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Predicted positive |", "|---|---:|---:|---:|---:|---:|---:|"]
        for p, q in block["quality_at_frozen_threshold"].items():
            out.append("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %d |" % (p.upper(), q["accuracy"], q["macro_f1"],
                                                                         q["injection_recall"], q["fpr"], q["roc_auc"], q["predicted_positive"]))
        out += ["", "| Low → high | Decisions that differ | Low wrong, high right | Low right, high wrong | Both wrong | Always-low acc. | Always-high acc. | Oracle acc. | Max route rate for any time saving |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for pair in block["pairs_at_frozen_threshold"]:
            out.append("| %s → %s | %d (%.2f%%) | %d | %d | %d | %.4f | %.4f | %.4f | %.2f |" % (
                pair["low"].upper(), pair["high"].upper(), pair["disagreements"], 100 * pair["disagreement_rate"],
                pair["recoverable_low_wrong_high_right"], pair["harmful_low_right_high_wrong"], pair["both_wrong"],
                pair["always_low"]["accuracy"], pair["always_high"]["accuracy"], pair["oracle"]["accuracy"],
                pair["cost_break_even"]["maximum_route_rate_for_any_saving"]))
        pair = block["pairs_at_frozen_threshold"][0]
        out += ["", "Confidence routing, %s → %s (escalate the rows whose low-precision margin is closest to the threshold):" % (
                    pair["low"].upper(), pair["high"].upper()), "",
                "| Route rate | Accuracy | Macro-F1 | Helpful | Harmful | Disagreements captured | Agreement with always-high |",
                "|---:|---:|---:|---:|---:|---:|---:|"]
        for r in pair["confidence_routing"]:
            out.append("| %.0f%% | %.4f | %.4f | %d | %d | %d (%.0f%%) | %.4f |" % (
                100 * r["route_rate"], r["accuracy"], r["macro_f1"], r["helpful"], r["harmful"], r["disagreements_captured"],
                100 * (r["share_of_disagreements_captured"] or 0), r["agreement_with_always_high"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="directory holding <role>-<precision> run folders")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args(argv)
    result = analyze(args.input)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "development_headroom.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n",
                                                           encoding="utf-8", newline="\n")
    (args.output / "development_headroom.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
