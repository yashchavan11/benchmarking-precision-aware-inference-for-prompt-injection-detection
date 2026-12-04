"""Gate study on batched development scores (P2-B and P2-C): which rows should be escalated?

For one low model (an INT8 pass of scripts/score_batched.py) and batched FP32 as the high
model, this compares ways of choosing the rows to escalate, at matched route rates:

- random routing (expected value);
- confidence band: rows whose low-model margin is closest to the low model's threshold;
- learned gate, agreement target: a logistic model of "FP32 will decide differently";
- learned gate, benefit target: the three-class net-benefit model of EXTENSION section 5;
- oracles on agreement and on benefit, which use information no deployed gate has.

Gate inputs are available before the high pass: the low-model margin, the token length and
the truncation flag. Learned gates are regularized logistic regressions with fixed
settings (nothing tuned), scored out of fold on eligible training rows (five hash folds)
and, fitted on all training rows, on eligible validation. The low model's operating
threshold is the label-free matched point from validation. No held-out data is read.
Requires NumPy.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import analyze_batched_scores as batched  # noqa: E402
from scripts import analyze_development_headroom as headroom  # noqa: E402
from scripts.analyze_benefit_signal import auc, fit_softmax  # noqa: E402

RATES = (0.01, 0.02, 0.04, 0.06, 0.08, 0.10, 0.13, 0.15, 0.18, 0.20, 0.25, 0.30)
RESIDUALS = (0, 1, 3, 10, 30)
FOLDS = 5
FEATURES = ("distance", "signed", "distance_squared", "log_tokens", "distance_x_log_tokens", "truncated")
HIGH_LABEL = "tnone-" + batched.PRIMARY


def probabilities(model, x):
    z = np.column_stack([np.ones(len(x)), (x - model["mean"]) / model["scale"]])
    logits = z @ model["weights"]
    logits -= logits.max(axis=1, keepdims=True)
    prob = np.exp(logits)
    return prob / prob.sum(axis=1, keepdims=True)


def prepare(root, role, low_label, low_threshold, frozen):
    low = batched.load_pass(root, "int8", role, low_label)
    high = batched.load_pass(root, "fp32", role, HIGH_LABEL)
    if low["ids"] != high["ids"]:
        raise ValueError("Low and high passes do not cover the same rows")
    examples = headroom.rows(Path(root) / "int8" / role / "examples.jsonl")
    labels = np.asarray(low["labels"])
    low_pred = (np.asarray(low["scores"]) >= low_threshold).astype(int)
    high_pred = (np.asarray(high["scores"]) >= frozen).astype(int)
    signed = np.asarray(low["margins"]) - headroom.logit(low_threshold)
    distance, log_tokens = np.abs(signed), np.log1p(np.asarray(low["tokens"], dtype=float))
    x = np.column_stack([distance, signed, distance ** 2, log_tokens, distance * log_tokens,
                         np.asarray([e["truncated"] for e in examples], dtype=float)])
    fold = np.asarray([int(hashlib.sha256(("gate-study-fold:" + i).encode()).hexdigest(), 16) % FOLDS for i in low["ids"]])
    return dict(x=x, distance=distance, disagree=low_pred != high_pred,
                benefit=(high_pred == labels).astype(int) - (low_pred == labels).astype(int),
                low_correct=int((low_pred == labels).sum()), high_correct=int((high_pred == labels).sum()), fold=fold, n=len(labels))


def evaluate(rank_score, block, rates=RATES, residuals=RESIDUALS):
    """Escalate the rows with the largest ranking score first."""
    order = np.argsort(-rank_score, kind="mergesort")
    n, total = block["n"], int(block["disagree"].sum())
    caught = np.concatenate([[0], np.cumsum(block["disagree"][order])])
    helpful = np.concatenate([[0], np.cumsum(block["benefit"][order] == 1)])
    harmful = np.concatenate([[0], np.cumsum(block["benefit"][order] == -1)])
    steps = []
    for rate in rates:
        k = round(rate * n)
        steps.append(dict(route_rate=k / n, routed=k, decisions_differing_from_fp32=int(total - caught[k]),
                          helpful=int(helpful[k]), harmful=int(harmful[k]),
                          accuracy=(block["low_correct"] + int(helpful[k]) - int(harmful[k])) / n))
    needed = {}
    for residual in residuals:
        k = int(np.argmax(total - caught <= residual))  # first k that leaves at most `residual` differing decisions
        needed[str(residual)] = dict(routed=k, route_rate=k / n)
    return dict(at_route_rates=steps, route_rate_needed_for_at_most_this_many_differing_decisions=needed)


def analyze(root, low_label):
    frozen, _ = headroom.frozen_threshold()
    validation_low = batched.load_pass(root, "int8", "eligible_validation", low_label)
    validation_high = batched.load_pass(root, "fp32", "eligible_validation", HIGH_LABEL)
    target = sum(s >= frozen for s in validation_high["scores"])
    low_threshold, matched_count = headroom.threshold_matching_positive_count(validation_low["scores"], target)
    train = prepare(root, "eligible_training", low_label, low_threshold, frozen)
    valid = prepare(root, "eligible_validation", low_label, low_threshold, frozen)
    out_of_fold = {"learned_agreement": np.zeros(train["n"]), "learned_benefit": np.zeros(train["n"])}
    for k in range(FOLDS):
        held = train["fold"] == k
        agreement = fit_softmax(train["x"][~held], train["disagree"][~held].astype(int), classes=2)
        benefit = fit_softmax(train["x"][~held], train["benefit"][~held] + 1, classes=3)
        out_of_fold["learned_agreement"][held] = probabilities(agreement, train["x"][held])[:, 1]
        probs = probabilities(benefit, train["x"][held])
        out_of_fold["learned_benefit"][held] = probs[:, 2] - probs[:, 0]
    final_agreement = fit_softmax(train["x"], train["disagree"].astype(int), classes=2)
    final_benefit = fit_softmax(train["x"], train["benefit"] + 1, classes=3)
    valid_probs = probabilities(final_benefit, valid["x"])
    scores = {
        "training_out_of_fold": (train, {"confidence_band": -train["distance"], **out_of_fold}),
        "validation": (valid, {"confidence_band": -valid["distance"],
                               "learned_agreement": probabilities(final_agreement, valid["x"])[:, 1],
                               "learned_benefit": valid_probs[:, 2] - valid_probs[:, 0]}),
    }
    result = dict(schema_version=1, purpose="p2_gate_study_batched", low_pass=low_label, high_pass="fp32/" + HIGH_LABEL,
                  scope="Eligible training (out of fold) and eligible validation; fixed settings, nothing tuned; no held-out data.",
                  low_operating_threshold=low_threshold, low_threshold_rule="validation positives matched to FP32, label-free",
                  matched_validation_positives=matched_count, frozen_fp32_threshold=frozen, features=list(FEATURES),
                  model=dict(kind="regularized logistic regression", folds=FOLDS), blocks={})
    for name, (block, policies) in scores.items():
        total, n = int(block["disagree"].sum()), block["n"]
        entry = dict(rows=n, decisions_differing_from_fp32_without_escalation=total,
                     helpful_total=int((block["benefit"] == 1).sum()), harmful_total=int((block["benefit"] == -1).sum()),
                     always_low_accuracy=block["low_correct"] / n, always_fp32_accuracy=block["high_correct"] / n, policies={})
        for policy, score in policies.items():
            entry["policies"][policy] = evaluate(score, block)
        entry["policies"]["oracle_agreement"] = evaluate(block["disagree"].astype(float), block)
        entry["policies"]["oracle_benefit"] = evaluate(block["benefit"].astype(float), block)
        entry["random_expected_differing"] = [dict(route_rate=round(r * n) / n, decisions_differing_from_fp32=total * (1 - round(r * n) / n))
                                              for r in RATES]
        entry["roc_auc_for_fp32_decides_differently"] = {policy: auc(score, block["disagree"]) for policy, score in policies.items()
                                                         if policy != "learned_benefit"}
        result["blocks"][name] = entry
    result["final_agreement_gate"] = dict(
        standardized_weights={name: float(final_agreement["weights"][i + 1, 1] - final_agreement["weights"][i + 1, 0])
                              for i, name in enumerate(FEATURES)},
        intercept=float(final_agreement["weights"][0, 1] - final_agreement["weights"][0, 0]),
        mean=[float(v) for v in final_agreement["mean"]], scale=[float(v) for v in final_agreement["scale"]])
    return result


def markdown(result):
    out = ["# Gate study on batched development scores", "", result["scope"], "",
           "Low model: %s at operating threshold %.6f (%s). High model: %s at the frozen threshold." % (
               result["low_pass"], result["low_operating_threshold"], result["low_threshold_rule"], result["high_pass"]), ""]
    names = (("confidence_band", "Confidence band"), ("learned_agreement", "Learned, agreement target"),
             ("learned_benefit", "Learned, benefit target"), ("oracle_agreement", "Oracle on agreement"))
    for key, block in result["blocks"].items():
        out += ["## %s (%d rows)" % (key.replace("_", " "), block["rows"]), "",
                "Without escalation %d decisions differ from FP32 (FP32 right on %d, the low model on %d). Accuracy: low model %.4f, "
                "FP32 %.4f." % (block["decisions_differing_from_fp32_without_escalation"], block["helpful_total"], block["harmful_total"],
                                block["always_low_accuracy"], block["always_fp32_accuracy"]), "",
                "Decisions still differing from FP32, and accuracy, by route rate:", "",
                "| Route rate | Random (expected) | " + " | ".join(label for _, label in names) + " |",
                "|---:|---:|" + "---:|" * len(names)]
        for i, random in enumerate(block["random_expected_differing"]):
            cells = []
            for name, _ in names:
                step = block["policies"][name]["at_route_rates"][i]
                cells.append("%d (%.4f)" % (step["decisions_differing_from_fp32"], step["accuracy"]))
            out.append("| %.0f%% | %.0f | %s |" % (100 * random["route_rate"], random["decisions_differing_from_fp32"], " | ".join(cells)))
        out += ["", "Route rate needed to leave at most this many decisions different from FP32:", "",
                "| At most | " + " | ".join(label for _, label in names) + " |", "|---:|" + "---:|" * len(names)]
        for residual in RESIDUALS:
            out.append("| %d | %s |" % (residual, " | ".join(
                "%.1f%%" % (100 * block["policies"][name]["route_rate_needed_for_at_most_this_many_differing_decisions"][str(residual)]["route_rate"])
                for name, _ in names)))
        aucs = block["roc_auc_for_fp32_decides_differently"]
        out += ["", "ROC-AUC for predicting that FP32 decides differently: confidence band %.4f, learned agreement gate %.4f." % (
            aucs["confidence_band"], aucs["learned_agreement"]), ""]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batched", type=Path, required=True)
    parser.add_argument("--low", default="t0-" + batched.PRIMARY, help="INT8 pass label, e.g. t0-pad1024-s0")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = analyze(args.batched, args.low)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "gate_study.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "gate_study.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
