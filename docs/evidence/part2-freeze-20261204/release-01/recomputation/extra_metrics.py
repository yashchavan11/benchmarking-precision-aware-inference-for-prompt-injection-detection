"""Confusion counts, precision and injection-class F1 for every Test-B policy, from the text-free records.

Usage: python -I extra_metrics.py <release-01 dir> <repo root>. Descriptive; added after the outcomes were seen.
Imports no project code. Checks its accuracy, macro-F1, recall, FPR and predicted positives against frozen_evaluation.json.
"""
import json
import math
import sys
from pathlib import Path

root, repo = Path(sys.argv[1]), Path(sys.argv[2])
jl = lambda p: [json.loads(line) for line in Path(p).read_text(encoding="utf-8").splitlines() if line]
settings = json.loads((repo / "docs/evidence/part2-freeze-20261204/freeze-02.json").read_bytes())["settings"]
H, L = settings["high_model"]["threshold"], settings["low_model"]["operating_threshold"]
stored = json.loads((repo / "docs/evidence/part2-freeze-20261204/release-01/analysis/frozen_evaluation.json").read_bytes())["policies"]
ex = jl(root / "cascade-strict-fp32/examples-test_b.jsonl")
pr = jl(root / "cascade-strict-fp32/predictions-test_b.jsonl")
assert [e["example_id"] for e in ex] == [p["example_id"] for p in pr]
y = [e["label"] for e in ex]
n = len(y)
high = [int(p["fp32_score"] >= H) for p in pr]
low = [int(p["low_score"] >= L) for p in pr]
executed = lambda key: [int(p["escalated"][key] >= H) if key in p["escalated"] else low[i] for i, p in enumerate(pr)]
center = math.log(L / (1 - L))
distance = [abs(p["low_margin"] - center) for p in pr]
routed = sum(1 for p in pr if "gate<=0" in p["escalated"])
matched = set(sorted(range(n), key=lambda i: (distance[i], i))[:routed])


def single(name):
    rows = jl(root / name / "predictions-test_b.jsonl")
    assert [r["example_id"] for r in rows] == [e["example_id"] for e in ex]
    return [int(r["score"] >= H) for r in rows]


policies = [("always_fp32", "Always-FP32, strict", high), ("always_int8", "Always-INT8, outlier path off", low),
            ("gated_learned", "Gated, learned gate", executed("gate<=0")), ("gated_confidence_band", "Gated, confidence band 1.5", executed("1.5")),
            ("gated_confidence_matched", "Gated, confidence at the gate's coverage", [high[i] if i in matched else low[i] for i in range(n)]),
            ("always_fp32_tf32", "Always-FP32 with TF32", single("single-fp32-tf32")), ("always_fp16", "Always-FP16", single("single-fp16"))]
print("rows %d: benign %d, injection %d" % (n, y.count(0), y.count(1)))
print("%-42s %5s %5s %5s %5s  %9s %7s %7s %9s %8s %8s" % ("policy", "TN", "FP", "FN", "TP", "precision", "recall", "FPR", "F1(inj)", "macro-F1", "accuracy"))
worst = 0.0
for key, label, pred in policies:
    tn = sum(1 for a, b in zip(y, pred) if a == 0 and b == 0)
    fp = sum(1 for a, b in zip(y, pred) if a == 0 and b == 1)
    fn = sum(1 for a, b in zip(y, pred) if a == 1 and b == 0)
    tp = sum(1 for a, b in zip(y, pred) if a == 1 and b == 1)
    precision, recall, fpr = tp / (tp + fp), tp / (tp + fn), fp / (fp + tn)
    f1_pos, f1_neg = 2 * tp / (2 * tp + fp + fn), 2 * tn / (2 * tn + fp + fn)
    macro, accuracy = (f1_pos + f1_neg) / 2, (tp + tn) / n
    s = stored[key]
    worst = max(worst, abs(s["accuracy"] - accuracy), abs(s["macro_f1"] - macro), abs(s["injection_recall"] - recall), abs(s["fpr"] - fpr), abs(s["predicted_positive"] - (tp + fp)))
    print("%-42s %5d %5d %5d %5d  %9.4f %7.4f %7.4f %9.4f %8.4f %8.4f" % (label, tn, fp, fn, tp, precision, recall, fpr, f1_pos, macro, accuracy))
print("largest difference from frozen_evaluation.json over accuracy, macro-F1, recall, FPR and predicted positives: %.1e" % worst)
