"""P2-A signal check: can information available before the high pass predict when escalation helps?

For one low/high pair this compares, on development data only, four ways of choosing
which requests to escalate at fixed route rates:

- random routing (expected value),
- confidence routing (distance of the low-precision margin from the threshold),
- a small learned model of net benefit, P(low wrong and high right) minus
  P(low right and high wrong), from features the low pass already provides,
- the oracle, which knows the labels and is not deployable.

The learned model is a regularized multinomial logistic regression with fixed settings
(nothing is tuned). It is scored out of fold on eligible training rows (five hash folds)
and, fitted on all training rows, on eligible validation. This is a signal check for
P2-A, not the gate study of P2-C. No held-out data is read. Requires NumPy.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.analyze_development_headroom import frozen_threshold, load_run, require_paired, rows  # noqa: E402

ROUTE_RATES = (0.01, 0.02, 0.05, 0.10, 0.20, 0.30)
FOLDS = 5
L2 = 1e-2
STEPS = 800
FEATURES = ("distance_to_threshold", "signed_margin", "distance_squared", "log_tokens", "truncated")


def features(margins, tokens, truncated, logit_threshold):
    signed = np.asarray(margins) - logit_threshold
    distance = np.abs(signed)
    return np.column_stack([distance, signed, distance ** 2, np.log1p(np.asarray(tokens, dtype=float)),
                            np.asarray(truncated, dtype=float)])


def fit_softmax(x, y, classes=3):
    """Full-batch gradient descent on standardized features; fixed L2, no tuning."""
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1.0
    z = np.column_stack([np.ones(len(x)), (x - mean) / scale])
    weights = np.zeros((z.shape[1], classes))
    onehot = np.eye(classes)[y]
    for _ in range(STEPS):
        logits = z @ weights
        logits -= logits.max(axis=1, keepdims=True)
        prob = np.exp(logits)
        prob /= prob.sum(axis=1, keepdims=True)
        grad = z.T @ (prob - onehot) / len(z)
        grad[1:] += L2 * weights[1:]
        weights -= 1.0 * grad
    return dict(mean=mean, scale=scale, weights=weights)


def net_benefit(model, x):
    z = np.column_stack([np.ones(len(x)), (x - model["mean"]) / model["scale"]])
    logits = z @ model["weights"]
    logits -= logits.max(axis=1, keepdims=True)
    prob = np.exp(logits)
    prob /= prob.sum(axis=1, keepdims=True)
    return prob[:, 2] - prob[:, 0]  # classes: 0 harmful, 1 neutral, 2 helpful


def auc(score, positive):
    order = np.argsort(score, kind="mergesort")
    ranks = np.empty(len(score))
    sorted_score = score[order]
    start = 0
    while start < len(score):
        end = start
        while end + 1 < len(score) and sorted_score[end + 1] == sorted_score[start]:
            end += 1
        ranks[order[start:end + 1]] = (start + end) / 2 + 1
        start = end + 1
    n_pos, n_neg = int(positive.sum()), int((~positive).sum())
    if not n_pos or not n_neg:
        return None
    return float((ranks[positive].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def auc_interval(score, positive, draws=2000, seed=20261203):
    """Percentile 95% interval for a ROC-AUC, resampling rows within each class."""
    rng = np.random.default_rng(seed)
    pos, neg = score[positive], score[~positive]
    if len(pos) < 2 or len(neg) < 2:
        return None
    values = []
    for _ in range(draws):
        a, b = rng.choice(pos, len(pos)), rng.choice(neg, len(neg))
        both = np.concatenate([a, b])
        flag = np.concatenate([np.ones(len(a), bool), np.zeros(len(b), bool)])
        values.append(auc(both, flag))
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]


def curve(benefit, ranking_score, low_correct):
    """Escalate the rows with the largest ranking score first."""
    n = len(benefit)
    order = np.argsort(-ranking_score, kind="mergesort")
    out = []
    for rate in ROUTE_RATES:
        k = round(rate * n)
        chosen = benefit[order[:k]]
        helpful, harmful = int((chosen == 1).sum()), int((chosen == -1).sum())
        out.append(dict(route_rate=k / n, routed=k, helpful=helpful, harmful=harmful, net=helpful - harmful,
                        accuracy=(low_correct + helpful - harmful) / n))
    return out


def evaluate(benefit, scores_by_policy, low_correct, high_correct):
    n = len(benefit)
    total_helpful, total_harmful = int((benefit == 1).sum()), int((benefit == -1).sum())
    result = dict(rows=n, helpful_total=total_helpful, harmful_total=total_harmful,
                  always_low_accuracy=low_correct / n, always_high_accuracy=high_correct / n,
                  oracle_accuracy=(low_correct + total_helpful) / n, policies={})
    for name, score in scores_by_policy.items():
        result["policies"][name] = curve(benefit, score, low_correct)
    result["policies"]["oracle"] = curve(benefit, benefit.astype(float), low_correct)
    result["policies"]["random_expected"] = [
        dict(route_rate=round(rate * n) / n, routed=round(rate * n),
             net=(round(rate * n) / n) * (total_helpful - total_harmful),
             accuracy=(low_correct + (round(rate * n) / n) * (total_helpful - total_harmful)) / n)
        for rate in ROUTE_RATES]
    return result


def prepare(directory, role, low, high, threshold):
    low_run, high_run = load_run(directory, role, low), load_run(directory, role, high)
    require_paired([low_run, high_run])
    examples = rows(Path(directory) / f"{role}-{low}" / "examples.jsonl")
    labels = np.asarray(low_run["labels"])
    low_pred = (np.asarray(low_run["scores"]) >= threshold).astype(int)
    high_pred = (np.asarray(high_run["scores"]) >= threshold).astype(int)
    low_ok, high_ok = (low_pred == labels), (high_pred == labels)
    benefit = high_ok.astype(int) - low_ok.astype(int)
    x = features(low_run["margins"], low_run["tokens"], [e["truncated"] for e in examples], math.log(threshold / (1 - threshold)))
    fold = np.asarray([int(hashlib.sha256(("benefit-signal-fold:" + i).encode()).hexdigest(), 16) % FOLDS for i in low_run["ids"]])
    return dict(x=x, benefit=benefit, low_correct=int(low_ok.sum()), high_correct=int(high_ok.sum()), fold=fold,
                disagree=(low_pred != high_pred))


def analyze(directory, low, high):
    threshold, _ = frozen_threshold()
    train = prepare(directory, "eligible_training", low, high, threshold)
    valid = prepare(directory, "eligible_validation", low, high, threshold)
    target = lambda benefit: benefit + 1  # -1, 0, +1 -> 0, 1, 2
    out_of_fold = np.zeros(len(train["benefit"]))
    for k in range(FOLDS):
        held = train["fold"] == k
        model = fit_softmax(train["x"][~held], target(train["benefit"][~held]))
        out_of_fold[held] = net_benefit(model, train["x"][held])
    final = fit_softmax(train["x"], target(train["benefit"]))
    valid_score = net_benefit(final, valid["x"])
    confidence = lambda block: -block["x"][:, 0]

    def sign_auc(block, score):
        mask = block["benefit"] != 0
        return auc(score[mask], block["benefit"][mask] == 1) if mask.sum() else None

    def sign_interval(block, score):
        mask = block["benefit"] != 0
        return auc_interval(score[mask], block["benefit"][mask] == 1) if mask.sum() else None

    result = dict(
        schema_version=1, purpose="p2a_benefit_signal_check", low=low, high=high, threshold=threshold,
        scope="Eligible training (out of fold) and eligible validation only; fixed settings, nothing tuned; not the P2-C gate study.",
        features=list(FEATURES), model=dict(kind="multinomial logistic regression", l2=L2, steps=STEPS, folds=FOLDS,
                                            classes=["harmful", "neutral", "helpful"]),
        training_out_of_fold=evaluate(train["benefit"], {"confidence": confidence(train), "learned_net_benefit": out_of_fold},
                                      train["low_correct"], train["high_correct"]),
        validation=evaluate(valid["benefit"], {"confidence": confidence(valid), "learned_net_benefit": valid_score},
                            valid["low_correct"], valid["high_correct"]),
        can_the_sign_of_benefit_be_predicted=dict(
            note="ROC-AUC for helpful versus harmful among rows where escalation changes correctness; 0.5 is chance.",
            training_out_of_fold=dict(learned_net_benefit=sign_auc(train, out_of_fold), confidence=sign_auc(train, confidence(train)),
                                      learned_net_benefit_interval_95=sign_interval(train, out_of_fold),
                                      confidence_interval_95=sign_interval(train, confidence(train)),
                                      helpful_rows=int((train["benefit"] == 1).sum()), harmful_rows=int((train["benefit"] == -1).sum())),
            validation=dict(learned_net_benefit=sign_auc(valid, valid_score), confidence=sign_auc(valid, confidence(valid)),
                            helpful_rows=int((valid["benefit"] == 1).sum()), harmful_rows=int((valid["benefit"] == -1).sum()))),
        can_disagreement_be_predicted=dict(
            note="ROC-AUC of confidence (closeness to the threshold) for 'the two treatments decide differently'.",
            training=auc(confidence(train), train["disagree"]), validation=auc(confidence(valid), valid["disagree"])),
        final_model_standardized_weights={name: [float(v) for v in final["weights"][i + 1]] for i, name in enumerate(FEATURES)})
    return result


def markdown(result):
    out = ["# Benefit signal check: %s first, %s on escalation" % (result["low"].upper(), result["high"].upper()), "",
           result["scope"], ""]
    for name, key in (("Eligible training, out of fold", "training_out_of_fold"), ("Eligible validation", "validation")):
        block = result[key]
        out += ["## %s (%d rows)" % (name, block["rows"]), "",
                "Escalation would help on %d rows and hurt on %d. Accuracy: always-low %.4f, always-high %.4f, oracle %.4f." % (
                    block["helpful_total"], block["harmful_total"], block["always_low_accuracy"],
                    block["always_high_accuracy"], block["oracle_accuracy"]), "",
                "| Route rate | Random (expected net) | Confidence: helpful / harmful / net | Learned: helpful / harmful / net | Oracle net |",
                "|---:|---:|---:|---:|---:|"]
        policies = block["policies"]
        for i, step in enumerate(policies["confidence"]):
            learned, oracle, random = policies["learned_net_benefit"][i], policies["oracle"][i], policies["random_expected"][i]
            out.append("| %.0f%% | %+.1f | %d / %d / %+d | %d / %d / %+d | %+d |" % (
                100 * step["route_rate"], random["net"], step["helpful"], step["harmful"], step["net"],
                learned["helpful"], learned["harmful"], learned["net"], oracle["net"]))
        out.append("")
    sign = result["can_the_sign_of_benefit_be_predicted"]
    fmt = lambda v: "n/a" if v is None else "%.3f" % v
    interval = lambda v: "n/a" if v is None else "[%.3f, %.3f]" % tuple(v)
    out += ["## Is the direction of the change predictable?", "",
            "Among rows where escalation changes correctness, ROC-AUC for helpful versus harmful (0.5 is chance). "
            "Training, out of fold (%d helpful and %d harmful rows): learned model %s, 95%% interval %s; confidence alone %s, %s. "
            "Validation has %d helpful and %d harmful rows, too few to read: learned model %s, confidence alone %s." % (
                sign["training_out_of_fold"]["helpful_rows"], sign["training_out_of_fold"]["harmful_rows"],
                fmt(sign["training_out_of_fold"]["learned_net_benefit"]), interval(sign["training_out_of_fold"]["learned_net_benefit_interval_95"]),
                fmt(sign["training_out_of_fold"]["confidence"]), interval(sign["training_out_of_fold"]["confidence_interval_95"]),
                sign["validation"]["helpful_rows"], sign["validation"]["harmful_rows"],
                fmt(sign["validation"]["learned_net_benefit"]), fmt(sign["validation"]["confidence"])), "",
            "Closeness to the threshold predicts that the two treatments will disagree with ROC-AUC %s (training) and %s (validation)." % (
                fmt(result["can_disagreement_be_predicted"]["training"]), fmt(result["can_disagreement_be_predicted"]["validation"])), ""]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--low", default="int8")
    parser.add_argument("--high", default="fp32")
    args = parser.parse_args(argv)
    result = analyze(args.input, args.low, args.high)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "benefit_signal.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    (args.output / "benefit_signal.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
