"""Gate study on batched development scores (P2-B and P2-C): which rows should be escalated?

For one low model (an INT8 pass of scripts/score_batched.py) and batched FP32 as the high
model, this compares ways of choosing the rows to escalate, at matched route rates:

- random routing (expected value);
- confidence band: rows whose low-model margin is closest to the low model's threshold;
- learned gate, agreement target: a logistic model of "FP32 will decide differently";
- learned gate, benefit target: the three-class net-benefit model of EXTENSION section 5;
- learned gate with representation features (one declared iteration, when --hidden is
  given): the agreement gate plus the first principal components of the low model's
  final hidden state at the last position;
- oracles on agreement and on benefit, which use information no deployed gate has.

Gate inputs are available before the high pass: the low-model margin, the token length,
the truncation flag and, for the representation gate, the low model's own hidden state.
Learned gates are regularized logistic regressions with fixed settings (nothing tuned),
scored out of fold on eligible training rows (five hash folds; scaling and principal
components are fitted inside each fold) and, fitted on all training rows, on eligible
validation. The low model's operating threshold is the label-free matched point from
validation. No held-out data is read. Requires NumPy.

Declared before the representation iteration was run: the representation gate replaces
the base learned gate only if, out of fold, its ROC-AUC for "FP32 decides differently" is
higher with a bootstrap interval that excludes zero and it lowers the route rate needed
for at most 3 and at most 10 differing decisions.

The fitted gates are also written to gate.json with score thresholds taken from the
out-of-fold scores, so the cost measurement can apply exactly the gate studied here.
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
from scripts.analyze_benefit_signal import fit_softmax  # noqa: E402

RATES = (0.01, 0.02, 0.04, 0.06, 0.08, 0.10, 0.13, 0.15, 0.18, 0.20, 0.25, 0.30)
RESIDUALS = (0, 1, 3, 10, 30)
FOLDS = 5
COMPONENTS = 16
FEATURES = ("distance", "signed", "distance_squared", "log_tokens", "distance_x_log_tokens", "truncated")
HIGH_LABEL = "tnone-" + batched.PRIMARY
BOOTSTRAP_DRAWS, BOOTSTRAP_SEED = 1000, 20261204


def base_features(margins, tokens, truncated, center_logit):
    """The six score-and-length features. Shared with scripts/measure_cascade_cost.py."""
    signed = np.asarray(margins, dtype=float) - center_logit
    distance, log_tokens = np.abs(signed), np.log1p(np.asarray(tokens, dtype=float))
    return np.column_stack([distance, signed, distance ** 2, log_tokens, distance * log_tokens, np.asarray(truncated, dtype=float)])


def pca_fit(hidden, components=COMPONENTS):
    mean, scale = hidden.mean(axis=0), hidden.std(axis=0)
    scale[scale == 0] = 1.0
    _, _, rows = np.linalg.svd((hidden - mean) / scale, full_matrices=False)
    return dict(mean=mean, scale=scale, components=rows[:components])


def pca_apply(pca, hidden):
    return ((hidden - pca["mean"]) / pca["scale"]) @ pca["components"].T


def linear_score(model, x):
    """Log-odds of "FP32 decides differently" from a two-class fit_softmax model."""
    z = np.column_stack([np.ones(len(x)), (x - model["mean"]) / model["scale"]])
    return z @ (model["weights"][:, 1] - model["weights"][:, 0])


def benefit_score(model, x):
    z = np.column_stack([np.ones(len(x)), (x - model["mean"]) / model["scale"]])
    logits = z @ model["weights"]
    logits -= logits.max(axis=1, keepdims=True)
    prob = np.exp(logits)
    prob /= prob.sum(axis=1, keepdims=True)
    return prob[:, 2] - prob[:, 0]


def auc_fast(score, positive):
    negatives, positives = np.sort(score[~positive]), score[positive]
    below = np.searchsorted(negatives, positives, side="left")
    ties = np.searchsorted(negatives, positives, side="right") - below
    return float((below + 0.5 * ties).sum() / (len(positives) * len(negatives)))


def prepare(root, role, low_label, low_threshold, frozen, hidden_root=None):
    low = batched.load_pass(root, "int8", role, low_label)
    high = batched.load_pass(root, "fp32", role, HIGH_LABEL)
    if low["ids"] != high["ids"]:
        raise ValueError("Low and high passes do not cover the same rows")
    examples = headroom.rows(Path(root) / "int8" / role / "examples.jsonl")
    labels = np.asarray(low["labels"])
    low_pred = (np.asarray(low["scores"]) >= low_threshold).astype(int)
    high_pred = (np.asarray(high["scores"]) >= frozen).astype(int)
    x = base_features(low["margins"], low["tokens"], [e["truncated"] for e in examples], headroom.logit(low_threshold))
    fold = np.asarray([int(hashlib.sha256(("gate-study-fold:" + i).encode()).hexdigest(), 16) % FOLDS for i in low["ids"]])
    block = dict(x=x, distance=x[:, 0], disagree=low_pred != high_pred,
                 benefit=(high_pred == labels).astype(int) - (low_pred == labels).astype(int),
                 low_correct=int((low_pred == labels).sum()), high_correct=int((high_pred == labels).sum()), fold=fold, n=len(labels),
                 hidden=None, hidden_check=None)
    if hidden_root is not None:
        folder = Path(hidden_root) / role / low_label
        again = headroom.rows(folder / "predictions.jsonl")
        if [p["example_id"] for p in again] != low["ids"]:
            raise ValueError("Hidden states were collected for other rows or another order")
        difference = max(abs((p["logits"][1] - p["logits"][0]) - m) for p, m in zip(again, low["margins"]))
        if difference > 1e-3:
            raise ValueError(f"The hidden-state pass does not reproduce the low pass (margin difference {difference})")
        block["hidden"] = np.load(folder / "hidden.npy").astype(np.float64)
        if block["hidden"].shape[0] != block["n"] or not np.isfinite(block["hidden"]).all():
            raise ValueError("Hidden states are incomplete or not finite")
        block["hidden_check"] = dict(largest_margin_difference_from_the_low_pass=difference, dimension=int(block["hidden"].shape[1]))
    return block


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
        needed[str(residual)] = dict(routed=k, route_rate=k / n,
                                     score_threshold=None if k == 0 else float(rank_score[order[k - 1]]))
    return dict(at_route_rates=steps, route_rate_needed_for_at_most_this_many_differing_decisions=needed)


def compare_with_band(score, block):
    """Paired class-stratified bootstrap of ROC-AUC and needed route rates, learned gate minus confidence band."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    band, positive = -block["distance"], block["disagree"]
    pos, neg = np.flatnonzero(positive), np.flatnonzero(~positive)

    def needed(values, mask, residual):
        order = np.argsort(-values, kind="mergesort")
        caught = np.concatenate([[0], np.cumsum(mask[order])])
        return int(np.argmax(mask.sum() - caught <= residual)) / len(values)

    auc_diff, route_diff = [], {r: [] for r in (0, 3, 10)}
    for _ in range(BOOTSTRAP_DRAWS):
        index = np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
        mask = positive[index]
        auc_diff.append(auc_fast(score[index], mask) - auc_fast(band[index], mask))
        for residual in route_diff:
            route_diff[residual].append(needed(score[index], mask, residual) - needed(band[index], mask, residual))
    interval = lambda values: [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]
    return dict(roc_auc=auc_fast(score, positive), band_roc_auc=auc_fast(band, positive),
                roc_auc_minus_band=float(np.mean(auc_diff)), roc_auc_minus_band_interval_95=interval(auc_diff),
                needed_route_rate_minus_band={str(r): dict(median=float(np.median(v)), interval_95=interval(v)) for r, v in route_diff.items()})


def export_gate(model, pca, thresholds):
    return dict(features=list(FEATURES) + (["hidden_pc%d" % i for i in range(len(pca["components"]))] if pca else []),
                mean=[float(v) for v in model["mean"]], scale=[float(v) for v in model["scale"]],
                weights=[float(v) for v in (model["weights"][1:, 1] - model["weights"][1:, 0])],
                intercept=float(model["weights"][0, 1] - model["weights"][0, 0]),
                hidden_pca=None if pca is None else dict(mean=[float(v) for v in pca["mean"]], scale=[float(v) for v in pca["scale"]],
                                                        components=[[float(v) for v in row] for row in pca["components"]]),
                score="intercept + sum(weights * (features - mean) / scale); escalate when score >= threshold",
                thresholds_from_out_of_fold_scores=thresholds)


def analyze(root, low_label, hidden_root=None):
    frozen, _ = headroom.frozen_threshold()
    validation_low = batched.load_pass(root, "int8", "eligible_validation", low_label)
    validation_high = batched.load_pass(root, "fp32", "eligible_validation", HIGH_LABEL)
    target = sum(s >= frozen for s in validation_high["scores"])
    low_threshold, matched_count = headroom.threshold_matching_positive_count(validation_low["scores"], target)
    train = prepare(root, "eligible_training", low_label, low_threshold, frozen, hidden_root)
    valid = prepare(root, "eligible_validation", low_label, low_threshold, frozen, hidden_root)
    with_hidden = train["hidden"] is not None
    out_of_fold = {"learned_agreement": np.zeros(train["n"]), "learned_benefit": np.zeros(train["n"])}
    if with_hidden:
        out_of_fold["learned_agreement_representation"] = np.zeros(train["n"])
    target_agreement, target_benefit = train["disagree"].astype(int), train["benefit"] + 1
    for k in range(FOLDS):
        held = train["fold"] == k
        out_of_fold["learned_agreement"][held] = linear_score(fit_softmax(train["x"][~held], target_agreement[~held], classes=2), train["x"][held])
        out_of_fold["learned_benefit"][held] = benefit_score(fit_softmax(train["x"][~held], target_benefit[~held], classes=3), train["x"][held])
        if with_hidden:
            pca = pca_fit(train["hidden"][~held])
            inside = np.column_stack([train["x"][~held], pca_apply(pca, train["hidden"][~held])])
            outside = np.column_stack([train["x"][held], pca_apply(pca, train["hidden"][held])])
            out_of_fold["learned_agreement_representation"][held] = linear_score(fit_softmax(inside, target_agreement[~held], classes=2), outside)
    final = {"learned_agreement": (fit_softmax(train["x"], target_agreement, classes=2), None)}
    final_benefit = fit_softmax(train["x"], target_benefit, classes=3)
    validation_scores = {"confidence_band": -valid["distance"], "learned_agreement": linear_score(final["learned_agreement"][0], valid["x"]),
                         "learned_benefit": benefit_score(final_benefit, valid["x"])}
    if with_hidden:
        pca = pca_fit(train["hidden"])
        model = fit_softmax(np.column_stack([train["x"], pca_apply(pca, train["hidden"])]), target_agreement, classes=2)
        final["learned_agreement_representation"] = (model, pca)
        validation_scores["learned_agreement_representation"] = linear_score(model, np.column_stack([valid["x"], pca_apply(pca, valid["hidden"])]))
    scores = {"training_out_of_fold": (train, {"confidence_band": -train["distance"], **out_of_fold}), "validation": (valid, validation_scores)}
    result = dict(schema_version=2, purpose="p2_gate_study_batched", low_pass=low_label, high_pass="fp32/" + HIGH_LABEL,
                  scope="Eligible training (out of fold) and eligible validation; fixed settings, nothing tuned; no held-out data.",
                  low_operating_threshold=low_threshold, low_threshold_rule="validation positives matched to FP32, label-free",
                  matched_validation_positives=matched_count, frozen_fp32_threshold=frozen, features=list(FEATURES),
                  representation=dict(used=with_hidden, components=COMPONENTS if with_hidden else None, check=train["hidden_check"]),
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
        result["blocks"][name] = entry
    result["learned_against_band_out_of_fold"] = {policy: compare_with_band(score, train) for policy, score in out_of_fold.items()
                                                  if policy != "learned_benefit"}
    gates = {}
    for policy, (model, pca) in final.items():
        needed = result["blocks"]["training_out_of_fold"]["policies"][policy]["route_rate_needed_for_at_most_this_many_differing_decisions"]
        gates[policy] = export_gate(model, pca, {k: dict(score_threshold=v["score_threshold"], out_of_fold_route_rate=v["route_rate"])
                                                 for k, v in needed.items()})
    gate_file = dict(schema_version=1, purpose="p2_learned_gate", low_pass=low_label, low_operating_threshold=low_threshold,
                     frozen_fp32_threshold=frozen, target="FP32 decides differently from the low model",
                     fitted_on="all eligible training rows; thresholds from out-of-fold scores", gates=gates)
    return result, gate_file


def markdown(result):
    out = ["# Gate study on batched development scores", "", result["scope"], "",
           "Low model: %s at operating threshold %.6f (%s). High model: %s at the frozen threshold." % (
               result["low_pass"], result["low_operating_threshold"], result["low_threshold_rule"], result["high_pass"]), ""]
    names = [("confidence_band", "Confidence band"), ("learned_agreement", "Learned, agreement target"),
             ("learned_benefit", "Learned, benefit target")]
    if result["representation"]["used"]:
        names.append(("learned_agreement_representation", "Learned, agreement target with representation"))
        out += ["Representation features: %d principal components of the low model's %d-dimensional final hidden state at the last "
                "position." % (result["representation"]["components"], result["representation"]["check"]["dimension"]), ""]
    names.append(("oracle_agreement", "Oracle on agreement"))
    for key, block in result["blocks"].items():
        out += ["## %s (%d rows)" % (key.replace("_", " "), block["rows"]), "",
                "Without escalation %d decisions differ from FP32 (FP32 right on %d, the low model on %d). Accuracy: low model %.4f, "
                "FP32 %.4f." % (block["decisions_differing_from_fp32_without_escalation"], block["helpful_total"], block["harmful_total"],
                                block["always_low_accuracy"], block["always_fp32_accuracy"]), "",
                "Decisions still differing from FP32, and accuracy, by route rate:", "",
                "| Route rate | Random (expected) | " + " | ".join(label for _, label in names) + " |",
                "|---:|---:|" + "---:|" * len(names)]
        for i, random in enumerate(block["random_expected_differing"]):
            cells = ["%d (%.4f)" % (block["policies"][name]["at_route_rates"][i]["decisions_differing_from_fp32"],
                                   block["policies"][name]["at_route_rates"][i]["accuracy"]) for name, _ in names]
            out.append("| %.0f%% | %.0f | %s |" % (100 * random["route_rate"], random["decisions_differing_from_fp32"], " | ".join(cells)))
        out += ["", "Route rate needed to leave at most this many decisions different from FP32:", "",
                "| At most | " + " | ".join(label for _, label in names) + " |", "|---:|" + "---:|" * len(names)]
        for residual in RESIDUALS:
            out.append("| %d | %s |" % (residual, " | ".join(
                "%.1f%%" % (100 * block["policies"][name]["route_rate_needed_for_at_most_this_many_differing_decisions"][str(residual)]["route_rate"])
                for name, _ in names)))
        out.append("")
    out += ["## Learned gates against the confidence band, out of fold", "",
            "Paired bootstrap within class, %d draws. Negative route-rate differences favor the learned gate." % BOOTSTRAP_DRAWS, "",
            "| Gate | ROC-AUC | Band ROC-AUC | Difference [95% interval] | Needed route rate for 0 / 3 / 10 differing, gate minus band, points [95% interval] |",
            "|---|---:|---:|---:|---|"]
    for policy, item in result["learned_against_band_out_of_fold"].items():
        routes = "; ".join("%+.2f [%+.2f, %+.2f]" % (100 * item["needed_route_rate_minus_band"][r]["median"],
                                                     100 * item["needed_route_rate_minus_band"][r]["interval_95"][0],
                                                     100 * item["needed_route_rate_minus_band"][r]["interval_95"][1]) for r in ("0", "3", "10"))
        out.append("| %s | %.4f | %.4f | %+.4f [%+.4f, %+.4f] | %s |" % (
            policy, item["roc_auc"], item["band_roc_auc"], item["roc_auc_minus_band"], *item["roc_auc_minus_band_interval_95"], routes))
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batched", type=Path, required=True)
    parser.add_argument("--low", default="t0-" + batched.PRIMARY, help="INT8 pass label, e.g. t0-pad1024-s0")
    parser.add_argument("--hidden", type=Path, help="INT8 folder of a score_batched.py run made with --save-hidden for the same pass")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result, gate_file = analyze(args.batched, args.low, args.hidden)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "gate_study.json").write_text(json.dumps(result, indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "gate.json").write_text(json.dumps(gate_file, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (args.output / "gate_study.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
