"""Check the printed tables (.md) against numbers recomputed from the raw per-row files and per-trial times."""
import json, math, statistics, sys
from pathlib import Path
REH, REPO, ANALYSIS, COSTDIR = (Path(a) for a in sys.argv[1:5])
jl = lambda p: [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l]
fz = json.loads((REPO / "docs/evidence/part2-freeze-20261204/freeze-02.json").read_bytes())["settings"]
H, L = fz["high_model"]["threshold"], fz["low_model"]["operating_threshold"]
ex = jl(REH / "cascade-strict-fp32/examples-test_b.jsonl"); pr = jl(REH / "cascade-strict-fp32/predictions-test_b.jsonl")
pr2 = jl(REH / "cascade-fp32-tf32/predictions-test_b.jsonl")
n = len(ex); y = [e["label"] for e in ex]
high = [int(p["fp32_score"] >= H) for p in pr]; low = [int(p["low_score"] >= L) for p in pr]
dec = lambda rows, lowd, key: [int(p["escalated"][key] >= H) if key in p["escalated"] else lowd[i] for i, p in enumerate(rows)]
def q(pred):
    tn = sum(1 for a, b in zip(y, pred) if a == 0 and b == 0); fp = sum(1 for a, b in zip(y, pred) if a == 0 and b == 1)
    fn = sum(1 for a, b in zip(y, pred) if a == 1 and b == 0); tp = sum(1 for a, b in zip(y, pred) if a == 1 and b == 1)
    return ((tn + tp) / n, (2 * tp / (2 * tp + fp + fn) + 2 * tn / (2 * tn + fp + fn)) / 2, tp / (tp + fn), fp / (tn + fp))
def cells(pred, ref=high):
    a = q(pred); d = [i for i in range(n) if pred[i] != ref[i]]
    return "%.4f | %.4f | %.4f | %.4f" % a, "%d | %d / %d" % (len(d), sum(1 for i in d if ref[i] == y[i]), sum(1 for i in d if pred[i] == y[i]))
md = (ANALYSIS / "frozen_evaluation.md").read_text(encoding="utf-8").splitlines()
fp16 = [int(p["score"] >= H) for p in jl(REH / "single-fp16/predictions-test_b.jsonl")]
tf = [int(p["score"] >= H) for p in jl(REH / "single-fp32-tf32/predictions-test_b.jsonl")]
low2 = [int(p["low_score"] >= L) for p in pr2]; high2 = [int(p["fp32_score"] >= H) for p in pr2]
rows = {"| Always-FP32 (strict) |": high, "| Always-INT8, outlier path off |": low, "| Gated, learned gate |": dec(pr, low, "gate<=0"),
        "| Gated, confidence band (baseline) |": dec(pr, low, "1.5"), "| Always-FP16 |": fp16, "| Always-FP32 with TF32 |": tf}
bad = 0
for label, pred in rows.items():
    line = [l for l in md if l.startswith(label)][0]
    a, b = cells(pred)
    ok = a in line and ("| " + b + " |") in line
    bad += not ok
    print(("ok   " if ok else "DIFF ") + label, "->", a, "|", b)
for label, pred in {"| Always-FP32 with TF32 (in the cascade process) |": high2, "| Gated, learned gate, escalating to FP32 with TF32 |": dec(pr2, low2, "gate<=0")}.items():
    line = [l for l in md if l.startswith(label)][0]
    a = q(pred); exp = "%.4f | %.4f | %d | %d |" % (a[0], a[1], sum(u != v for u, v in zip(pred, high)), sum(u != v for u, v in zip(pred, high2)))
    ok = exp in line; bad += not ok
    print(("ok   " if ok else "DIFF ") + label, "->", exp)
esc = sum(1 for p in pr if "gate<=0" in p["escalated"])
ok = any("The learned gate escalated %d rows (%.1f%%)" % (esc, 100 * esc / n) in l for l in md); bad += not ok
print(("ok   " if ok else "DIFF ") + "headline escalation sentence")
# cost md
cm = (COSTDIR / "cascade_cost.md").read_text(encoding="utf-8").splitlines()
med = statistics.median
tr = json.loads((REH / "cascade-strict-fp32/cost.json").read_bytes())["roles"]["test_b"]["trials"]
hi = [t["high_forward_seconds"] for t in tr]; hw = [t["high_wall_seconds"] for t in tr]
own = {}
for s in ("fp32", "fp32-tf32", "fp16", "int8"):
    b = json.loads((REH / ("single-" + s) / "cost.json").read_bytes())["roles"]["test_b"]["trials"]
    own[s] = (med([t["forward_seconds"] for t in b]), med([t["wall_seconds"] for t in b]))
def expect(label, seconds, ratio_range, wall):
    line = [l for l in cm if l.startswith(label)][0]
    parts = "| %.2f | %.2f | %s | %.2f | %.2f | %.2f |" % (seconds, seconds / med(hi), ratio_range, wall / med(hw), seconds / own["fp32-tf32"][0], seconds / own["fp16"][0])
    ok = parts in line
    print(("ok   " if ok else "DIFF ") + label, "->", parts)
    return not ok
bad += expect("| Always-strict FP32 (in the cascade process) |", med(hi), "1.00 to 1.00", med(hw))
for s, label in (("fp32", "| Always-FP32 strict (own process) |"), ("fp32-tf32", "| Always-FP32 with TF32 enabled (own process) |"), ("fp16", "| Always-FP16 (own process) |"), ("int8", "| Always-INT8, outlier path off (own process) |")):
    bad += expect(label, own[s][0], "n/a", own[s][1])
lo = [t["low_forward_seconds"] for t in tr]; r = [a / b for a, b in zip(lo, hi)]
bad += expect("| Always-INT8, outlier threshold 0 (in the cascade process) |", med(lo), "%.2f to %.2f" % (min(r), max(r)), med([t["low_wall_seconds"] for t in tr]))
for key, label in (("gate<=0", "| Gated, learned gate (threshold for at most 0 differing, out of fold) |"), ("1.5", "| Gated, confidence band 1.5 logits (baseline) |")):
    tot = [t["low_forward_seconds"] + t["bands"][key]["selection_seconds"] + t["bands"][key]["escalation_forward_seconds"] for t in tr]; r = [a / b for a, b in zip(tot, hi)]
    bad += expect(label, med(tot), "%.2f to %.2f" % (min(r), max(r)), med([t["bands"][key]["cascade_wall_seconds"] for t in tr]))
print("printed cells that differ from my numbers:", bad)
