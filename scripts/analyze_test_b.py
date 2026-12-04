"""Quality analysis of the frozen Part 2 evaluation (D-019).

Reads the records written by scripts/measure_cascade_cost.py under the freeze: the cascade
that escalates to strict FP32 (INT8 and FP32 scores of every row), optionally the cascade
that escalates to FP32 with TF32 enabled, and the single-model records for FP16 and FP32
with TF32. It reads no dataset file and no model. Every policy's decisions are rebuilt by
replay from the saved scores and checked against the counts the run recorded.

Policies: always-FP32 (strict), always-INT8, always-FP16, always-FP32 with TF32, the
gated policy with the learned gate, confidence routing at matched coverage, the frozen
confidence band, random routing at matched coverage, and the oracle on agreement.

Intervals use the Part 1 design: a paired, class-stratified bootstrap over exact-text
groups (the same groups resampled for every policy), with the replicates, seed and
confidence of the freeze. The primary test is the freeze's non-inferiority rule on the
primary endpoint. Requires NumPy.

The same analysis runs on a rehearsal record (a development role scored under the frozen
configuration); the output says which role it is.
"""
import argparse
import json
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark.evaluation import roc_auc  # noqa: E402
from scripts import analyze_development_headroom as headroom  # noqa: E402
from scripts import heldout  # noqa: E402
from scripts.measure_cascade_cost import gate_scores  # noqa: E402

PURPOSE = "part2_cascade_cost_measurement"
METRICS = ("macro_f1", "accuracy", "injection_recall", "fpr")


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def load_record(folder, mode, role, freeze_sha):
    record = json.loads((Path(folder) / "cost.json").read_bytes())
    if record.get("purpose") != PURPOSE or record.get("status") != "complete" or record.get("mode") != mode:
        raise ValueError(f"Not a complete {mode} record: {folder}")
    if not record.get("freeze") or record["freeze"]["sha256"] != freeze_sha:
        raise ValueError(f"Record was not produced under this freeze: {folder}")
    expected = None if role == heldout.ROLE else role
    if record["freeze"]["rehearsal_role"] != expected or role not in record["roles"]:
        raise ValueError(f"Record does not hold the role {role}: {folder}")
    return record


def metrics(counts):
    tn, fp, fn, tp = (float(v) for v in counts)
    f1 = lambda a, b, c: 2 * a / (2 * a + b + c) if 2 * a + b + c else 0.0
    return dict(accuracy=(tn + tp) / (tn + fp + fn + tp), macro_f1=(f1(tp, fp, fn) + f1(tn, fp, fn)) / 2,
                injection_recall=tp / (tp + fn) if tp + fn else 0.0, fpr=fp / (tn + fp) if tn + fp else 0.0)


def paired_intervals(examples, policies, comparisons, replicates, seed, confidence):
    """Paired class-stratified bootstrap over exact-text groups, as precision_benchmark/uncertainty.py.

    policies: name -> list of 0/1 decisions in the order of examples. comparisons: (candidate, reference) pairs.
    Returns candidate-minus-reference differences in percentage points with percentile intervals.
    """
    names = sorted(policies)
    order = sorted(range(len(examples)), key=lambda i: examples[i]["example_id"])
    groups, labels = {}, {}
    for i in order:
        group, label = examples[i]["raw_text_sha256"], examples[i]["label"]
        if labels.setdefault(group, label) != label:
            raise ValueError("Conflicting labels in an exact-text group")
        groups.setdefault(group, []).append(i)
    keys = sorted(groups)
    counts = np.zeros((len(keys), len(names), 4), dtype=np.int64)  # tn, fp, fn, tp per group and policy
    for g, key in enumerate(keys):
        for i in groups[key]:
            for p, name in enumerate(names):
                counts[g, p, 2 * examples[i]["label"] + policies[name][i]] += 1
    strata = [[g for g, key in enumerate(keys) if labels[key] == label] for label in (0, 1)]
    if any(len(s) < 2 for s in strata):
        raise ValueError("Need at least two independent groups per class")
    index = {name: p for p, name in enumerate(names)}
    point = {name: metrics(counts[:, index[name], :].sum(axis=0)) for name in names}
    draws = {pair: {m: [] for m in METRICS} for pair in comparisons}
    rng = random.Random(seed)
    for _ in range(replicates):
        selected = [rng.choice(stratum) for stratum in strata for _ in stratum]
        sampled = counts[selected].sum(axis=0)
        values = {name: metrics(sampled[index[name]]) for name in {n for pair in comparisons for n in pair}}
        for pair in comparisons:
            for m in METRICS:
                draws[pair][m].append(100 * (values[pair[0]][m] - values[pair[1]][m]))
    alpha = (1 - confidence) / 2
    result = {}
    for (candidate, reference), by_metric in draws.items():
        result["%s minus %s" % (candidate, reference)] = {
            m: dict(estimate_pp=100 * (point[candidate][m] - point[reference][m]),
                    lower_pp=float(np.percentile(values, 100 * alpha)), upper_pp=float(np.percentile(values, 100 * (1 - alpha))))
            for m, values in by_metric.items()}
    return dict(groups_per_class=[len(s) for s in strata], rows=len(examples), replicates=replicates, seed=seed,
                confidence=confidence, differences=result)


def nearest_rows(distance, count):
    """The `count` rows nearest the low model's threshold; ties go to the earlier row."""
    return set(sorted(range(len(distance)), key=lambda i: (distance[i], i))[:count])


def analyze(args):
    freeze_sha = headroom.sha256_file(args.freeze)
    freeze = json.loads(Path(args.freeze).read_bytes())
    if freeze.get("settings") != heldout.SETTINGS or freeze.get("purpose") != heldout.PURPOSE:
        raise ValueError("The freeze does not carry the settings of D-019")
    s, role = freeze["settings"], args.role
    frozen, low_threshold = s["high_model"]["threshold"], s["low_model"]["operating_threshold"]
    center = headroom.logit(low_threshold)
    cascade = load_record(args.cascade, "cascade", role, freeze_sha)
    examples = rows(Path(args.cascade) / f"examples-{role}.jsonl")
    scored = rows(Path(args.cascade) / f"predictions-{role}.jsonl")
    if [e["example_id"] for e in examples] != [p["example_id"] for p in scored] or len(examples) != cascade["roles"][role]["rows"]:
        raise ValueError("Examples and predictions do not cover the same rows in the same order")
    n = len(examples)
    labels = [e["label"] for e in examples]
    low_margin = [p["low_margin"] for p in scored]
    low = [int(p["low_score"] >= low_threshold) for p in scored]
    high = [int(p["fp32_score"] >= frozen) for p in scored]
    gate = json.loads((ROOT / s["gate"]["file"]).read_bytes())["gates"][s["gate"]["name"]]
    score = gate_scores(gate, low_margin, [e["effective_tokens"] for e in examples], [e["truncated"] for e in examples], center)
    routed = {i for i in range(n) if score[i] >= s["gate"]["score_threshold"]}
    distance = [abs(m - center) for m in low_margin]
    combine = lambda chosen, top=high: [top[i] if i in chosen else low[i] for i in range(n)]
    policies = {"always_fp32": high, "always_int8": low, "gated_learned": combine(routed),
                "gated_confidence_matched": combine(nearest_rows(distance, len(routed))),
                "gated_confidence_band": combine({i for i in range(n) if distance[i] <= s["baselines"]["confidence_band_logits"]}),
                "oracle_agreement": combine({i for i in range(n) if low[i] != high[i]})}
    route = {"gated_learned": len(routed), "gated_confidence_matched": len(routed),
             "gated_confidence_band": sum(d <= s["baselines"]["confidence_band_logits"] for d in distance),
             "oracle_agreement": sum(a != b for a, b in zip(low, high)), "always_int8": 0}
    # Replay must equal what the run recorded for the learned gate and the band.
    trial = cascade["roles"][role]["trials"][0]
    recorded = {"gated_learned": trial["bands"]["gate<=%d" % s["gate"]["residual_setting"]],
                "gated_confidence_band": trial["bands"][repr(float(s["baselines"]["confidence_band_logits"]))]}
    replay = {name: dict(routed_replay=route[name], routed_recorded=item["routed"],
                         differing_replay=sum(a != b for a, b in zip(policies[name], high)),
                         differing_recorded=item["decisions_differing_from_fp32"]) for name, item in recorded.items()}
    # The execution takes escalated decisions from the escalation pass and the replay from the full FP32 pass. They can
    # differ only for a row that sits on the threshold itself, which the run counts (V-066).
    for name, item in recorded.items():
        replay[name]["tolerance"] = item.get("escalated_decisions_differing_from_the_full_high_pass", 0)
    if any(r["routed_replay"] != r["routed_recorded"] or abs(r["differing_replay"] - r["differing_recorded"]) > r["tolerance"]
           for r in replay.values()):
        raise ValueError(f"Replay disagrees with the recorded execution: {replay}")
    single_scores = {}
    for folder in args.single:
        record = load_record(folder, "single", role, freeze_sha)
        own = {p["example_id"]: p["score"] for p in rows(Path(folder) / f"predictions-{role}.jsonl")}
        if set(own) != {e["example_id"] for e in examples}:
            raise ValueError(f"Single-model record covers other rows: {folder}")
        name = {"fp16": "always_fp16", "fp32-tf32": "always_fp32_tf32"}.get(record["precision"])
        if name:
            single_scores[name] = [own[e["example_id"]] for e in examples]
            policies[name] = [int(v >= frozen) for v in single_scores[name]]
    comparisons = [(name, "always_fp32") for name in policies if name != "always_fp32"] + [("gated_learned", "always_int8"),
                                                                                           ("gated_confidence_matched", "gated_learned")]
    if args.cascade_tf32:
        other = load_record(args.cascade_tf32, "cascade", role, freeze_sha)
        again = rows(Path(args.cascade_tf32) / f"predictions-{role}.jsonl")
        if [p["example_id"] for p in again] != [e["example_id"] for e in examples] or not other["high"]["tf32_matmul"]:
            raise ValueError("The TF32 cascade record does not match")
        tf32 = [int(p["fp32_score"] >= frozen) for p in again]
        low_again = [int(p["low_score"] >= low_threshold) for p in again]
        score_again = gate_scores(gate, [p["low_margin"] for p in again], [e["effective_tokens"] for e in examples],
                                  [e["truncated"] for e in examples], center)
        policies["always_fp32_tf32_in_cascade_process"] = tf32
        policies["gated_learned_tf32"] = [tf32[i] if score_again[i] >= s["gate"]["score_threshold"] else low_again[i] for i in range(n)]
        route["gated_learned_tf32"] = int(sum(v >= s["gate"]["score_threshold"] for v in score_again))
        comparisons += [("gated_learned_tf32", "always_fp32_tf32_in_cascade_process"), ("gated_learned_tf32", "always_fp32")]
    boot = s["analysis"]["bootstrap"]
    intervals = paired_intervals(examples, policies, comparisons, boot["replicates"], boot["seed"], boot["confidence"])
    table = {}
    for name, final in policies.items():
        q = headroom.quality(labels, final)
        table[name] = dict(accuracy=q["accuracy"], macro_f1=q["macro_f1"], injection_recall=q["injection_recall"], fpr=q["fpr"],
                           predicted_positive=q["predicted_positive"], rows_escalated=route.get(name),
                           decisions_differing_from_fp32=sum(a != b for a, b in zip(final, high)),
                           fp32_right_policy_wrong=sum(1 for a, b, y in zip(final, high, labels) if a != y and b == y),
                           policy_right_fp32_wrong=sum(1 for a, b, y in zip(final, high, labels) if a == y and b != y))
    table["always_fp32"]["roc_auc"] = roc_auc(labels, [p["fp32_score"] for p in scored])
    table["always_int8"]["roc_auc"] = roc_auc(labels, [p["low_score"] for p in scored])
    for name, values in single_scores.items():
        table[name]["roc_auc"] = roc_auc(labels, values)
    randoms = []
    for seed in range(s["baselines"]["random_at_matched_coverage_seeds"]):
        final = combine(set(random.Random(seed).sample(range(n), len(routed))))
        q = headroom.quality(labels, final)
        randoms.append(dict(macro_f1=q["macro_f1"], accuracy=q["accuracy"], differing=sum(a != b for a, b in zip(final, high))))
    summary = lambda key: dict(mean=float(np.mean([r[key] for r in randoms])), minimum=min(r[key] for r in randoms),
                               maximum=max(r[key] for r in randoms))
    primary, margin = s["analysis"]["primary_endpoint"], s["analysis"]["non_inferiority_margin_points"]
    tests = {}
    for name in ("gated_learned", "always_int8", "always_fp16", "gated_confidence_matched"):
        if name in policies:
            item = intervals["differences"]["%s minus always_fp32" % name][primary]
            tests[name] = dict(estimate_pp=item["estimate_pp"], lower_pp=item["lower_pp"], upper_pp=item["upper_pp"],
                               non_inferior_to_fp32=item["lower_pp"] > -margin)
    return dict(schema_version=1, purpose="part2_frozen_evaluation_analysis", role=role,
                held_out=role == heldout.ROLE, freeze_sha256=freeze_sha, decision=freeze["decision"], rows=n,
                class_counts={str(c): labels.count(c) for c in (0, 1)}, thresholds=dict(fp32=frozen, int8=low_threshold),
                gate=dict(name=s["gate"]["name"], score_threshold=s["gate"]["score_threshold"], rows_escalated=len(routed),
                          route_rate=len(routed) / n),
                replay_equals_recorded_execution=replay, policies=table,
                random_routing_at_matched_coverage=dict(seeds=len(randoms), rows_escalated=len(routed), macro_f1=summary("macro_f1"),
                                                        accuracy=summary("accuracy"), decisions_differing_from_fp32=summary("differing")),
                intervals=intervals, primary_endpoint=primary, non_inferiority_margin_points=margin,
                non_inferiority=tests, primary_claim_supported=tests["gated_learned"]["non_inferior_to_fp32"])


LABELS = {"always_fp32": "Always-FP32 (strict)", "always_int8": "Always-INT8, outlier path off", "always_fp16": "Always-FP16",
          "always_fp32_tf32": "Always-FP32 with TF32", "gated_learned": "Gated, learned gate",
          "gated_confidence_matched": "Gated, confidence routing at the same coverage (baseline)",
          "gated_confidence_band": "Gated, confidence band (baseline)", "oracle_agreement": "Oracle on agreement (not deployable)",
          "gated_learned_tf32": "Gated, learned gate, escalating to FP32 with TF32",
          "always_fp32_tf32_in_cascade_process": "Always-FP32 with TF32 (in the cascade process)"}


def markdown(result):
    where = "Test-B, held out" if result["held_out"] else "REHEARSAL on %s (development data, not a held-out result)" % result["role"]
    out = ["# Frozen Part 2 evaluation: quality", "", "%s. %d rows (%s benign, %s injection). Freeze %s (%s)." % (
               where, result["rows"], result["class_counts"]["0"], result["class_counts"]["1"], result["freeze_sha256"][:12], result["decision"]), "",
           "The learned gate escalated %d rows (%.1f%%). Replay from the saved scores equals the recorded execution." % (
               result["gate"]["rows_escalated"], 100 * result["gate"]["route_rate"]), "",
           "| Policy | Rows escalated | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Decisions differing from FP32 | FP32 right / policy right |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, row in result["policies"].items():
        out.append("| %s | %s | %.4f | %.4f | %.4f | %.4f | %s | %d | %d / %d |" % (
            LABELS.get(name, name), "" if row["rows_escalated"] is None else "%d" % row["rows_escalated"], row["accuracy"], row["macro_f1"],
            row["injection_recall"], row["fpr"], "%.4f" % row["roc_auc"] if "roc_auc" in row else "", row["decisions_differing_from_fp32"],
            row["fp32_right_policy_wrong"], row["policy_right_fp32_wrong"]))
    r = result["random_routing_at_matched_coverage"]
    out += ["", "Random routing at the same coverage, %d seeds: macro-F1 %.4f on average (%.4f to %.4f); decisions differing from FP32 "
            "%.0f on average (%d to %d)." % (r["seeds"], r["macro_f1"]["mean"], r["macro_f1"]["minimum"], r["macro_f1"]["maximum"],
                                            r["decisions_differing_from_fp32"]["mean"], r["decisions_differing_from_fp32"]["minimum"],
                                            r["decisions_differing_from_fp32"]["maximum"]), "",
            "## Paired differences, percentage points, with %d%% intervals" % round(100 * result["intervals"]["confidence"]), "",
            "| Comparison | Macro-F1 | Accuracy | Injection recall | FPR |", "|---|---:|---:|---:|---:|"]
    cell = lambda item: "%+.3f [%+.3f, %+.3f]" % (item["estimate_pp"], item["lower_pp"], item["upper_pp"])
    for name, item in result["intervals"]["differences"].items():
        a, b = name.split(" minus ")
        out.append("| %s minus %s | %s | %s | %s | %s |" % (LABELS.get(a, a), LABELS.get(b, b), cell(item["macro_f1"]), cell(item["accuracy"]),
                                                           cell(item["injection_recall"]), cell(item["fpr"])))
    out += ["", "## Primary test", "",
            "Endpoint: %s. A policy matches FP32 if the lower end of its interval against always-FP32 is above -%.2f points." % (
                result["primary_endpoint"].replace("_", "-"), result["non_inferiority_margin_points"]), "",
            "| Policy | Difference from FP32 | Matches FP32 by the frozen rule |", "|---|---:|---|"]
    for name, item in result["non_inferiority"].items():
        out.append("| %s | %+.3f [%+.3f, %+.3f] | %s |" % (LABELS.get(name, name), item["estimate_pp"], item["lower_pp"], item["upper_pp"],
                                                         "yes" if item["non_inferior_to_fp32"] else "no"))
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--cascade", type=Path, required=True, help="frozen cascade record escalating to strict FP32")
    parser.add_argument("--cascade-tf32", type=Path, help="frozen cascade record escalating to FP32 with TF32")
    parser.add_argument("--single", type=Path, nargs="*", default=[], help="frozen single-model records (FP16, FP32 with TF32)")
    parser.add_argument("--role", default=heldout.ROLE, help="test_b, or the development role of a rehearsal")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = analyze(args)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "frozen_evaluation.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "frozen_evaluation.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
