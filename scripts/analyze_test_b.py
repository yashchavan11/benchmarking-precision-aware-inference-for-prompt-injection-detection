"""Quality analysis of the frozen Part 2 evaluation (D-019).

Reads the records written by scripts/measure_cascade_cost.py under the freeze: the
cascade that escalates to strict FP32, the cascade that escalates to FP32 with TF32
enabled, and the single-model records for FP16 and FP32 with TF32. It reads no dataset
file and no model. The freeze, its pin and the hashes of the release scripts are verified
first, and every score file is checked against the hash its run recorded.

Decisions. The gated policy and the confidence band use the decisions the run actually
executed: an escalated row takes the score its escalation pass returned. Those are
checked against the counts and metrics the run recorded. The other gate baselines
(confidence routing at matched coverage, random routing, the oracle) were not executed;
they are rebuilt from the saved scores, with escalated rows taking the full FP32 pass's
decision.

Intervals use the Part 1 design: a paired, class-stratified bootstrap over exact-text
groups (the same groups resampled for every policy), with the replicates, seed and
confidence of the freeze. There is one confirmatory test: the freeze's non-inferiority
rule for the gated policy against always-FP32 on the primary endpoint. Every other
interval is pointwise, unadjusted and descriptive. Requires NumPy.

The same analysis runs on a rehearsal record (a development role scored under the frozen
configuration); the output says which it is.
"""
import argparse
import json
import math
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
TOLERANCE = 1e-9  # in gate-score or logit units; only for re-deriving which rows a routing rule selected
LIMITATIONS = ["Exact-text groups do not account for undetected template or near-duplicate dependence.",
               "Percentile intervals are pointwise, not simultaneous or multiplicity-adjusted.",
               "Intervals condition on the frozen thresholds, the frozen gate and the observed class strata.",
               "An interval built on a handful of differing decisions is degenerate; read the counts beside it."]


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def load_record(folder, mode, role, freeze, freeze_sha, run):
    """A complete record of the named frozen run for this role, with its score files verified."""
    folder = Path(folder)
    record = json.loads((folder / "cost.json").read_bytes())
    tag = record.get("freeze") or {}
    if record.get("purpose") != PURPOSE or record.get("status") != "complete" or record.get("mode") != mode:
        raise ValueError(f"Not a complete {mode} record: {folder}")
    if tag.get("sha256") != freeze_sha or tag.get("run") != run or record.get("limited_to_first_rows") is not None:
        raise ValueError(f"Record was not produced as the frozen run {run}: {folder}")
    held_out = role == heldout.ROLE
    if tag.get("held_out_release") is not held_out or tag.get("rehearsal_role") != (None if held_out else role) or role not in record["roles"]:
        raise ValueError(f"Record does not hold the role {role}: {folder}")
    if tag.get("launcher_sha256") != freeze["launcher_sha256"] or tag.get("release_pin_sha256") != heldout.pin_hash()             or tag.get("tf32_overrides_absent") is not True or tag.get("software_versions_pinned") is not True:
        raise ValueError(f"Record was not produced through the frozen launcher, pin and environment: {folder}")
    for name, expected in record["files"].items():
        if headroom.sha256_file(folder / name) != expected:
            raise ValueError(f"A score file differs from the hash its run recorded: {folder / name}")
    if {f"examples-{role}.jsonl", f"predictions-{role}.jsonl"} - set(record["files"]):
        raise ValueError(f"The record does not bind its score files: {folder}")
    s = freeze["settings"]
    if record["frozen_fp32_threshold"] != s["high_model"]["threshold"] or record["batching"]["token_budget"] != s["batching"]["token_budget"] \
            or record["batching"]["max_rows"] != s["batching"]["max_rows"] or record["trials"] != s["cost"]["trials"] \
            or not heldout.same(record["package_source_sha256"], freeze["package_source_sha256"])             or record["cublas_workspace_config"] != heldout.REQUIRED_CUBLAS or record["position_ids_explicit"] is not True:
        raise ValueError(f"Record settings, package or environment differ from the freeze: {folder}")
    if mode == "single":
        precision = run.split(":", 1)[1]
        if record["precision"] != precision or record["tf32_matmul"] is not (precision == "fp32-tf32")                 or (precision == "int8" and (record["int8_outlier_threshold"] != s["low_model"]["int8_outlier_threshold"]
                                             or record["int8_modules_set"] != 196)):
            raise ValueError(f"Single-model record does not match the frozen policy {precision}: {folder}")
    if mode == "cascade":
        key = "gate<=%d" % s["gate"]["residual_setting"]
        if record["high"]["tf32_matmul"] is not (run == "fp32_tf32") or record["low"]["int8_outlier_threshold"] != s["low_model"]["int8_outlier_threshold"] \
                or record["low"]["operating_threshold"] != s["low_model"]["operating_threshold"] or record["low"]["int8_modules_set"] != 196 \
                or record["gate"]["score_thresholds"] != {key: s["gate"]["score_threshold"]} \
                or record["bands_logits"] != [s["baselines"]["confidence_band_logits"]]:
            raise ValueError(f"Cascade record does not match the frozen cascade {run}: {folder}")
    return record


def metrics(counts):
    tn, fp, fn, tp = (float(v) for v in counts)
    f1 = lambda a, b, c: 2 * a / (2 * a + b + c) if 2 * a + b + c else 0.0
    return dict(accuracy=(tn + tp) / (tn + fp + fn + tp), macro_f1=(f1(tp, fp, fn) + f1(tn, fp, fn)) / 2,
                injection_recall=tp / (tp + fn) if tp + fn else 0.0, fpr=fp / (tn + fp) if tn + fp else 0.0)


def paired_intervals(examples, policies, comparisons, replicates, seed, confidence):
    """Paired class-stratified bootstrap over exact-text groups, as precision_benchmark/uncertainty.py.

    policies: name -> list of 0/1 decisions in the order of examples. comparisons: (candidate, reference) pairs.
    Returns candidate-minus-reference differences in percentage points with two-sided percentile intervals.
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
        a, b = policies[candidate], policies[reference]
        entry = dict(decisions_differing=sum(x != y for x, y in zip(a, b)),
                     candidate_right_reference_wrong=sum(1 for x, y, e in zip(a, b, examples) if x == e["label"] != y),
                     reference_right_candidate_wrong=sum(1 for x, y, e in zip(a, b, examples) if y == e["label"] != x))
        for m, values in by_metric.items():
            lower, upper = float(np.percentile(values, 100 * alpha)), float(np.percentile(values, 100 * (1 - alpha)))
            entry[m] = dict(estimate_pp=100 * (point[candidate][m] - point[reference][m]), lower_pp=lower, upper_pp=upper,
                            includes_zero=lower <= 0 <= upper)
        result["%s minus %s" % (candidate, reference)] = entry
    return dict(method="class_stratified_paired_exact_text_cluster_percentile", groups_per_class=[len(s) for s in strata],
                rows=len(examples), replicates=replicates, seed=seed, confidence=confidence, differences=result,
                limitations=LIMITATIONS)


def nearest_rows(distance, count):
    """The `count` rows nearest the low model's threshold; ties go to the earlier row."""
    return set(sorted(range(len(distance)), key=lambda i: (distance[i], i))[:count])


def executed(scored, low, key, frozen):
    """Decisions the run executed for one policy: an escalated row takes the score its escalation pass returned."""
    routed = {i for i, row in enumerate(scored) if key in row["escalated"]}
    return [int(scored[i]["escalated"][key] >= frozen) if i in routed else low[i] for i in range(len(scored))], routed


def check_execution(name, final, routed, high, labels, recorded):
    """The analysed decisions must be the ones whose counts and metrics the run recorded."""
    q = headroom.quality(labels, final)
    differing = sum(a != b for a, b in zip(final, high))
    mismatched = sum(1 for i in routed if final[i] != high[i])  # escalation pass and full pass decide differently
    if "routed" in recorded and recorded["routed"] != len(routed):
        raise ValueError(f"Recorded and analysed escalation counts differ for {name}")
    if recorded["decisions_differing_from_fp32"] != differing or abs(recorded["accuracy"] - q["accuracy"]) > 1e-12 \
            or abs(recorded["macro_f1"] - q["macro_f1"]) > 1e-12 \
            or recorded.get("escalated_decisions_differing_from_the_full_high_pass", 0) != mismatched:
        raise ValueError(f"Recorded and analysed decisions differ for {name}")
    return dict(rows_escalated=len(routed), decisions_differing_from_the_high_model=differing,
                escalated_decisions_differing_from_the_full_high_pass=mismatched)


def cascade_policies(folder, record, role, examples, s, gate):
    """Low, high and executed gate and band decisions of one cascade record, each checked against the record."""
    frozen, low_threshold = s["high_model"]["threshold"], s["low_model"]["operating_threshold"]
    scored = rows(Path(folder) / f"predictions-{role}.jsonl")
    if [e["example_id"] for e in examples] != [p["example_id"] for p in scored] or len(examples) != record["roles"][role]["rows"]:
        raise ValueError("Examples and predictions do not cover the same rows in the same order")
    labels = [e["label"] for e in examples]
    low = [int(p["low_score"] >= low_threshold) for p in scored]
    high = [int(p["fp32_score"] >= frozen) for p in scored]
    trial = record["roles"][role]["trials"][0]
    gate_key, band_key = "gate<=%d" % s["gate"]["residual_setting"], repr(float(s["baselines"]["confidence_band_logits"]))
    gated, routed = executed(scored, low, gate_key, frozen)
    banded, band_routed = executed(scored, low, band_key, frozen)
    checks = dict(always_int8=check_execution("always-INT8", low, set(), high, labels, trial["always_low"]),
                  always_high=check_execution("always-high", high, set(), high, labels, trial["always_fp32"]),
                  gated_learned=check_execution("the learned gate", gated, routed, high, labels, trial["bands"][gate_key]),
                  gated_confidence_band=check_execution("the confidence band", banded, band_routed, high, labels, trial["bands"][band_key]))
    # The routing rules recomputed from the saved low-model scores must select the rows the run escalated. This machine's
    # arithmetic can differ from the worker's in the last bits, so a row may differ only if it sits on the boundary itself.
    center = record["low"]["operating_logit"]
    if abs(center - headroom.logit(low_threshold)) > 1e-9:
        raise ValueError("The recorded operating logit is not the logit of the frozen operating threshold")
    score = gate_scores(gate, [p["low_margin"] for p in scored], [e["effective_tokens"] for e in examples],
                        [e["truncated"] for e in examples], center)
    band = s["baselines"]["confidence_band_logits"]
    recomputed = {i for i in range(len(scored)) if score[i] >= s["gate"]["score_threshold"]}
    recomputed_band = {i for i, p in enumerate(scored) if abs(p["low_margin"] - center) <= band}
    on_boundary = dict(gate=sorted(recomputed ^ routed), band=sorted(recomputed_band ^ band_routed))
    if any(abs(score[i] - s["gate"]["score_threshold"]) > TOLERANCE for i in on_boundary["gate"]):
        raise ValueError("The gate recomputed from the saved scores does not select the rows the run escalated")
    if any(abs(abs(scored[i]["low_margin"] - center) - band) > TOLERANCE for i in on_boundary["band"]):
        raise ValueError("The band recomputed from the saved scores does not select the rows the run escalated")
    checks["rows_on_a_routing_boundary_where_the_recomputation_differs"] = {k: len(v) for k, v in on_boundary.items()}
    # A frozen run records a failed escalation check instead of stopping (the population has been scored by then).
    checks["escalation_checks_passed_in_every_trial"] = record["roles"][role]["escalation_checks_passed"]
    return dict(scored=scored, labels=labels, low=low, high=high, gated=gated, routed=routed, banded=banded, band_routed=band_routed,
                checks=checks, center=center)


def describe(labels, final, high, low=None, routed=None, own_high=None):
    """One table row. `own_high` is the full high pass of the process that executed the escalations, for executed policies."""
    q = headroom.quality(labels, final)
    row = dict(accuracy=q["accuracy"], macro_f1=q["macro_f1"], injection_recall=q["injection_recall"], fpr=q["fpr"],
               predicted_positive=q["predicted_positive"], rows_escalated=None if routed is None else len(routed),
               decisions_differing_from_fp32=sum(a != b for a, b in zip(final, high)),
               fp32_right_policy_wrong=sum(1 for a, b, y in zip(final, high, labels) if a != y and b == y),
               policy_right_fp32_wrong=sum(1 for a, b, y in zip(final, high, labels) if a == y and b != y))
    if low is not None and routed is not None:  # what escalation changed, relative to keeping the low decision
        row.update(decisions_differing_from_int8=sum(a != b for a, b in zip(final, low)),
                   helpful_escalations=sum(1 for i in routed if low[i] != labels[i] and final[i] == labels[i]),
                   harmful_escalations=sum(1 for i in routed if low[i] == labels[i] and final[i] != labels[i]))
    if own_high is not None:  # an escalated row whose escalation pass decided differently from the same process's full pass
        row["escalated_rows_deciding_differently_from_the_full_pass"] = sum(1 for i in routed if final[i] != own_high[i])
    return row


def zero_difference_supplement(labels, high, groups, level, margin, endpoint):
    """What the sample size supports when no decision differs. Not part of the frozen rule.

    With no differing decision the bootstrap interval is [0, 0] whatever the number of rows. The exact one-sided upper
    bound on the share of exact-text groups whose decision differs is 1 - level**(1/groups). The worst case turns that
    many of the high model's correct decisions into errors, split between the classes in the most harmful way.
    """
    q = headroom.quality(labels, high)
    tn, fp, fn, tp = q["tn"], q["fp"], q["fn"], q["tp"]
    bound = 1 - level ** (1 / groups)
    decisions = math.ceil(bound * len(labels))
    worst = min(metrics((tn - (decisions - missed), fp + decisions - missed, fn + missed, tp - missed))[endpoint]
                for missed in range(decisions + 1) if missed <= tp and decisions - missed <= tn)
    change = 100 * (worst - metrics((tn, fp, fn, tp))[endpoint])
    return dict(exact_text_groups=groups, one_sided_level=level, upper_bound_on_the_share_of_groups_differing=bound,
                decisions_at_that_share=decisions, worst_case_change_pp=change, worst_case_inside_the_margin=change > -margin)


def analyze(args):
    freeze_sha = headroom.sha256_file(args.freeze)
    freeze = heldout.read_freeze(args.freeze, freeze_sha)  # validates settings, scripts, package, gate, launcher and the pin
    s, role = freeze["settings"], args.role
    held_out = role == heldout.ROLE
    frozen = s["high_model"]["threshold"]
    gate = json.loads((ROOT / s["gate"]["file"]).read_bytes())["gates"][s["gate"]["name"]]
    record = load_record(args.cascade, "cascade", role, freeze, freeze_sha, "strict_fp32")
    examples = rows(Path(args.cascade) / f"examples-{role}.jsonl")
    plan_hash = record["roles"][role]["batch_plan_sha256"]
    main = cascade_policies(args.cascade, record, role, examples, s, gate)
    labels, low, high, n = main["labels"], main["low"], main["high"], len(examples)
    distance = [abs(p["low_margin"] - main["center"]) for p in main["scored"]]
    combine = lambda chosen: [high[i] if i in chosen else low[i] for i in range(n)]
    matched = nearest_rows(distance, len(main["routed"]))
    oracle = {i for i in range(n) if low[i] != high[i]}
    policies = {"always_fp32": high, "always_int8": low, "gated_learned": main["gated"], "gated_confidence_band": main["banded"],
                "gated_confidence_matched": combine(matched), "oracle_agreement": combine(oracle)}
    table = {"always_fp32": describe(labels, high, high), "always_int8": describe(labels, low, high),
             "gated_learned": describe(labels, main["gated"], high, low, main["routed"], high),
             "gated_confidence_band": describe(labels, main["banded"], high, low, main["band_routed"], high),
             "gated_confidence_matched": describe(labels, policies["gated_confidence_matched"], high, low, matched),
             "oracle_agreement": describe(labels, policies["oracle_agreement"], high, low, oracle)}
    table["always_fp32"]["roc_auc"] = roc_auc(labels, [p["fp32_score"] for p in main["scored"]])
    table["always_int8"]["roc_auc"] = roc_auc(labels, [p["low_score"] for p in main["scored"]])
    singles = {}
    for folder in args.single:
        precision = json.loads((Path(folder) / "cost.json").read_bytes()).get("precision")
        name = {"fp16": "always_fp16", "fp32-tf32": "always_fp32_tf32"}.get(precision)
        if name is None:
            continue  # FP32 and INT8 single records carry cost and memory only; their decisions come from the cascade record
        if name in singles:
            raise ValueError(f"Two single-model records for {precision}")
        single = load_record(folder, "single", role, freeze, freeze_sha, "single:" + precision)
        own = {p["example_id"]: p["score"] for p in rows(Path(folder) / f"predictions-{role}.jsonl")}
        if set(own) != {e["example_id"] for e in examples} or single["roles"][role]["batch_plan_sha256"] != plan_hash:
            raise ValueError(f"Single-model record covers other rows or another batch plan: {folder}")
        singles[name] = [own[e["example_id"]] for e in examples]
        policies[name] = [int(v >= frozen) for v in singles[name]]
        table[name] = describe(labels, policies[name], high)
        table[name]["roc_auc"] = roc_auc(labels, singles[name])
    comparisons = [(name, "always_fp32") for name in policies if name != "always_fp32"]
    comparisons += [("gated_learned", "always_int8"), ("gated_confidence_matched", "gated_learned")]
    execution = {"strict_fp32": main["checks"]}
    secondary = None
    if args.cascade_tf32:
        other = load_record(args.cascade_tf32, "cascade", role, freeze, freeze_sha, "fp32_tf32")
        if other["roles"][role]["batch_plan_sha256"] != plan_hash:
            raise ValueError("The TF32 cascade used another batch plan")
        tf = cascade_policies(args.cascade_tf32, other, role, examples, s, gate)
        execution["fp32_tf32"] = tf["checks"]
        policies["always_fp32_tf32_in_cascade"], policies["gated_learned_tf32"] = tf["high"], tf["gated"]
        secondary = {"always_fp32_tf32_in_cascade": describe(labels, tf["high"], high),
                     "gated_learned_tf32": describe(labels, tf["gated"], high, tf["low"], tf["routed"], tf["high"])}
        secondary["gated_learned_tf32"]["decisions_differing_from_fp32_with_tf32"] = sum(a != b for a, b in zip(tf["gated"], tf["high"]))
        comparisons += [("gated_learned_tf32", "always_fp32_tf32_in_cascade"), ("gated_learned_tf32", "always_fp32"),
                        ("always_fp32_tf32_in_cascade", "always_fp32")]
    missing = [name for name, present in (("the FP16 single record", "always_fp16" in singles),
                                          ("the FP32-with-TF32 single record", "always_fp32_tf32" in singles),
                                          ("the TF32 cascade record", secondary is not None)) if not present]
    if held_out and missing and not getattr(args, "allow_missing_secondary", False):
        raise ValueError("The held-out analysis needs the FP16 and FP32-with-TF32 single records and the TF32 cascade record; "
                         "--allow-missing-secondary reports without them and stamps the output incomplete")
    boot = s["analysis"]["bootstrap"]
    intervals = paired_intervals(examples, policies, comparisons, boot["replicates"], boot["seed"], boot["confidence"])
    randoms = []
    for seed in range(s["baselines"]["random_at_matched_coverage_seeds"]):
        final = combine(set(random.Random(seed).sample(range(n), len(main["routed"]))))
        q = headroom.quality(labels, final)
        randoms.append(dict(macro_f1=q["macro_f1"], accuracy=q["accuracy"], differing=sum(a != b for a, b in zip(final, high))))
    spread = lambda key: dict(mean=float(np.mean([r[key] for r in randoms])), minimum=min(r[key] for r in randoms),
                              maximum=max(r[key] for r in randoms))
    primary, margin = s["analysis"]["primary_endpoint"], s["analysis"]["non_inferiority_margin_points"]
    rule = lambda name: dict(intervals["differences"]["%s minus always_fp32" % name][primary],
                             lower_end_above_minus_margin=intervals["differences"]["%s minus always_fp32" % name][primary]["lower_pp"] > -margin)
    confirmatory = rule("gated_learned")
    versus_fp32 = intervals["differences"]["gated_learned minus always_fp32"]
    confirmatory.update(
        decisions_differing=versus_fp32["decisions_differing"],
        candidate_right_reference_wrong=versus_fp32["candidate_right_reference_wrong"],
        reference_right_candidate_wrong=versus_fp32["reference_right_candidate_wrong"],
        verdict="non-inferiority at %.2f points shown" % margin if confirmatory["lower_end_above_minus_margin"]
        else "non-inferiority at %.2f points not shown" % margin,
        decisions_differing_from_fp32=table["gated_learned"]["decisions_differing_from_fp32"],
        near_the_boundary=abs(confirmatory["lower_pp"] + margin) < 0.005,
        zero_difference_supplement=zero_difference_supplement(labels, high, sum(intervals["groups_per_class"]),
                                                              (1 - boot["confidence"]) / 2, margin, primary)
        if table["gated_learned"]["decisions_differing_from_fp32"] == 0 else None)
    return dict(
        schema_version=1, purpose="part2_frozen_evaluation_analysis", role=role, held_out=held_out, freeze_sha256=freeze_sha,
        decision=freeze["decision"], frozen_script_sha256=freeze["script_sha256"], gate_file_sha256=freeze["gate_file_sha256"],
        rows=n, class_counts={str(c): labels.count(c) for c in (0, 1)}, batch_plan_sha256=plan_hash,
        thresholds=dict(fp32=frozen, int8=s["low_model"]["operating_threshold"]),
        gate=dict(name=s["gate"]["name"], score_threshold=s["gate"]["score_threshold"], rows_escalated=len(main["routed"]),
                  route_rate=len(main["routed"]) / n),
        execution_checks=execution, decision_sources=dict(
            executed=["always_fp32", "always_int8", "gated_learned", "gated_confidence_band", "always_fp16", "always_fp32_tf32",
                      "gated_learned_tf32", "always_fp32_tf32_in_cascade"],
            rebuilt_from_saved_scores=["gated_confidence_matched", "oracle_agreement", "random routing"]),
        policies=table, secondary_tf32_cascade=secondary, missing_secondary_records=missing,
        random_routing_at_matched_coverage=dict(seeds=len(randoms), rows_escalated=len(main["routed"]), macro_f1=spread("macro_f1"),
                                                accuracy=spread("accuracy"), decisions_differing_from_fp32=spread("differing")),
        intervals=intervals, primary_endpoint=primary, secondary_endpoint=s["analysis"]["secondary_endpoint"],
        non_inferiority_margin_points=margin, confirmatory_test=confirmatory,
        same_rule_applied_descriptively={name: rule(name) for name in ("always_int8", "always_fp16", "gated_confidence_matched",
                                                                       "gated_confidence_band") if name in policies},
        reading=["One confirmatory test: the gated policy against always-FP32 on the primary endpoint, at one-sided 2.5%.",
                 "Shown means non-inferior within the margin, not equivalent or identical; not shown does not mean inferior.",
                 "Every other interval is pointwise, unadjusted and descriptive.",
                 "The TF32 cascade rows are secondary: their reference is FP32 with TF32 enabled, not the frozen high model."])


ENDPOINTS = {"macro_f1": "macro-F1", "accuracy": "accuracy"}
LABELS = {"always_fp32": "Always-FP32 (strict)", "always_int8": "Always-INT8, outlier path off", "always_fp16": "Always-FP16",
          "always_fp32_tf32": "Always-FP32 with TF32", "gated_learned": "Gated, learned gate",
          "gated_confidence_matched": "Gated, confidence routing at the same coverage (baseline)",
          "gated_confidence_band": "Gated, confidence band (baseline)", "oracle_agreement": "Oracle on agreement (not deployable)",
          "gated_learned_tf32": "Gated, learned gate, escalating to FP32 with TF32",
          "always_fp32_tf32_in_cascade": "Always-FP32 with TF32 (in the cascade process)"}


def markdown(result):
    where = "Test-B, held out" if result["held_out"] else "REHEARSAL on %s (development data, not a held-out result)" % result["role"]
    gate = result["execution_checks"]["strict_fp32"]["gated_learned"]
    out = ["# Frozen Part 2 evaluation: quality", "", "%s. %d rows (%s benign, %s injection). Freeze %s (%s)." % (
               where, result["rows"], result["class_counts"]["0"], result["class_counts"]["1"], result["freeze_sha256"][:12], result["decision"]), "",
           "The learned gate escalated %d rows (%.1f%%). The analysed decisions are the executed ones and reproduce the counts and "
           "metrics the run recorded; %d escalated decisions differ from the same trial's full FP32 pass." % (
               result["gate"]["rows_escalated"], 100 * result["gate"]["route_rate"],
               gate["escalated_decisions_differing_from_the_full_high_pass"]), "",
           "| Policy | Rows escalated | Accuracy | Macro-F1 | Injection recall | FPR | ROC-AUC | Decisions differing from FP32 "
           "| Of those: FP32 right / policy right | Helpful / harmful escalations | Escalated rows deciding differently from the full FP32 pass |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    failed = [run for run, checks in result["execution_checks"].items() if checks["escalation_checks_passed_in_every_trial"] is not True]
    if failed:
        out[2:2] = ["**WARNING: in the cascade run(s) %s an escalation pass disagreed with the same trial's full pass beyond the run's "
                    "tolerance. The run recorded this and continued. The analysis below uses the executed scores; read the count of "
                    "escalated rows deciding differently from the full pass.**" % ", ".join(failed), ""]
    if result["missing_secondary_records"]:
        out[2:2] = ["**INCOMPLETE: not supplied: %s. The confirmatory test does not use them; the rows and comparisons that depend "
                    "on them are absent.**" % ", ".join(result["missing_secondary_records"]), ""]

    def line(name, row):
        return "| %s | %s | %.4f | %.4f | %.4f | %.4f | %s | %d | %d / %d | %s | %s |" % (
            LABELS.get(name, name), "" if row["rows_escalated"] is None else "%d" % row["rows_escalated"], row["accuracy"], row["macro_f1"],
            row["injection_recall"], row["fpr"], "%.4f" % row["roc_auc"] if "roc_auc" in row else "", row["decisions_differing_from_fp32"],
            row["fp32_right_policy_wrong"], row["policy_right_fp32_wrong"],
            "%d / %d" % (row["helpful_escalations"], row["harmful_escalations"]) if "helpful_escalations" in row else "",
            row.get("escalated_rows_deciding_differently_from_the_full_pass", ""))

    out += [line(name, row) for name, row in result["policies"].items()]
    out += ["", "ROC-AUC is given for single-model policies only; a gated policy has no single score. Confidence routing at the same "
            "coverage, the oracle and random routing were not executed: they are rebuilt from the saved scores."]
    r = result["random_routing_at_matched_coverage"]
    out += ["", "Random routing at the same coverage, %d seeds: macro-F1 %.4f on average (%.4f to %.4f); decisions differing from FP32 "
            "%.0f on average (%d to %d)." % (r["seeds"], r["macro_f1"]["mean"], r["macro_f1"]["minimum"], r["macro_f1"]["maximum"],
                                            r["decisions_differing_from_fp32"]["mean"], r["decisions_differing_from_fp32"]["minimum"],
                                            r["decisions_differing_from_fp32"]["maximum"])]
    c = result["confirmatory_test"]
    out += ["", "## Confirmatory test", "",
            "Primary endpoint: %s. Rule: the lower end of the two-sided %d%% interval of (gated minus always-FP32) is above -%.2f points." % (
                ENDPOINTS[result["primary_endpoint"]], round(100 * result["intervals"]["confidence"]), result["non_inferiority_margin_points"]), "",
            "Gated minus always-FP32: %+.4f points, interval [%+.4f, %+.4f]; %d decisions differ (gated right on %d, FP32 right on %d). "
            "**Result: %s.**" % (c["estimate_pp"], c["lower_pp"], c["upper_pp"], c["decisions_differing"],
                                 c["candidate_right_reference_wrong"], c["reference_right_candidate_wrong"], c["verdict"])]
    if c["near_the_boundary"]:
        out.append("The lower end is within 0.005 points of the margin: the verdict sits at the boundary.")
    z = c["zero_difference_supplement"]
    if z is not None:
        out += ["", "No decision differs, so the bootstrap interval is [0, 0] and the frozen rule gives this verdict at any sample size. "
                "Supplement, not part of the frozen rule: with %d exact-text groups and none differing, the share of groups whose decision "
                "differs is below %.4f%% at one-sided %.1f%% confidence. If that many decisions (%d) all differed in the most harmful way, "
                "%s would fall by %.4f points, which is %s the %.2f-point margin." % (
                    z["exact_text_groups"], 100 * z["upper_bound_on_the_share_of_groups_differing"], 100 * (1 - z["one_sided_level"]),
                    z["decisions_at_that_share"], ENDPOINTS[result["primary_endpoint"]], -z["worst_case_change_pp"],
                    "inside" if z["worst_case_inside_the_margin"] else "OUTSIDE", result["non_inferiority_margin_points"])]
    out += ["", "## The same rule applied descriptively (not confirmatory)", "",
            "| Policy | Difference from always-FP32, %s (points) | Lower end above -%.2f |" % (ENDPOINTS[result["primary_endpoint"]],
                                                                                          result["non_inferiority_margin_points"]), "|---|---:|---|"]
    for name, item in result["same_rule_applied_descriptively"].items():
        out.append("| %s | %+.4f [%+.4f, %+.4f] | %s |" % (LABELS.get(name, name), item["estimate_pp"], item["lower_pp"], item["upper_pp"],
                                                         "yes" if item["lower_end_above_minus_margin"] else "no"))
    out += ["", "## Paired differences, percentage points (pointwise, descriptive)", "",
            "| Comparison | Decisions differing (first right / second right) | Macro-F1 (primary) | Accuracy (secondary) | Injection recall | FPR |",
            "|---|---:|---:|---:|---:|---:|"]
    cell = lambda item: "%+.3f [%+.3f, %+.3f]%s" % (item["estimate_pp"], item["lower_pp"], item["upper_pp"], " *" if item["includes_zero"] else "")
    for name, item in result["intervals"]["differences"].items():
        a, b = name.split(" minus ")
        out.append("| %s minus %s | %d (%d / %d) | %s | %s | %s | %s |" % (
            LABELS.get(a, a), LABELS.get(b, b), item["decisions_differing"], item["candidate_right_reference_wrong"],
            item["reference_right_candidate_wrong"], cell(item["macro_f1"]), cell(item["accuracy"]), cell(item["injection_recall"]), cell(item["fpr"])))
    versus = result["intervals"]["differences"]["gated_learned minus always_int8"]
    out += ["", "An asterisk marks an interval that includes zero.",
            "Gated against always-INT8: macro-F1 %+.3f points [%+.3f, %+.3f], which %s zero." % (
                versus["macro_f1"]["estimate_pp"], versus["macro_f1"]["lower_pp"], versus["macro_f1"]["upper_pp"],
                "includes" if versus["macro_f1"]["includes_zero"] else "excludes")]
    if result["secondary_tf32_cascade"]:
        out += ["", "## Secondary: escalating to FP32 with TF32 enabled", "",
                "| Policy | Rows escalated | Accuracy | Macro-F1 | Decisions differing from strict FP32 | Decisions differing from FP32 with TF32 "
                "| Of those: escalated rows deciding differently from the full pass |",
                "|---|---:|---:|---:|---:|---:|---:|"]
        for name, row in result["secondary_tf32_cascade"].items():
            out.append("| %s | %s | %.4f | %.4f | %d | %s | %s |" % (
                LABELS.get(name, name), "" if row["rows_escalated"] is None else "%d" % row["rows_escalated"], row["accuracy"], row["macro_f1"],
                row["decisions_differing_from_fp32"], row.get("decisions_differing_from_fp32_with_tf32", 0),
                row.get("escalated_rows_deciding_differently_from_the_full_pass", "")))
        out += ["", "With TF32 enabled a row's score depends on the batch it is scored in. An escalated row can therefore decide differently "
                "in its escalation pass and in the full pass of the same process. Such rows are counted in the last column; they are rows "
                "the gate did escalate, not rows it missed."]
    out += ["", "## How to read this", ""] + ["- " + text for text in result["reading"] + result["intervals"]["limitations"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--cascade", type=Path, required=True, help="frozen cascade record escalating to strict FP32")
    parser.add_argument("--cascade-tf32", type=Path, help="frozen cascade record escalating to FP32 with TF32")
    parser.add_argument("--single", type=Path, nargs="*", default=[], help="frozen single-model records")
    parser.add_argument("--role", default=heldout.ROLE, help="test_b, or the development role of a rehearsal")
    parser.add_argument("--allow-missing-secondary", action="store_true",
                        help="held-out analysis only: report without a secondary record that could not be produced; the output is stamped incomplete")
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
