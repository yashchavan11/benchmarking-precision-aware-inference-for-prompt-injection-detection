"""My own bootstrap (no repository import) for every comparison the operator reports, all four metrics."""
import json, math, random, sys
from pathlib import Path
REH, REPO, ANALYSIS = (Path(a) for a in sys.argv[1:4])
jl = lambda p: [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l]
fz = json.loads((REPO / "docs/evidence/part2-freeze-20261204/freeze-02.json").read_bytes())["settings"]
H, L, boot = fz["high_model"]["threshold"], fz["low_model"]["operating_threshold"], fz["analysis"]["bootstrap"]
ex = jl(REH / "cascade-strict-fp32/examples-test_b.jsonl")
pr = jl(REH / "cascade-strict-fp32/predictions-test_b.jsonl"); pr2 = jl(REH / "cascade-fp32-tf32/predictions-test_b.jsonl")
n = len(ex); labels = [e["label"] for e in ex]; ids = [e["example_id"] for e in ex]
high = [int(p["fp32_score"] >= H) for p in pr]; low = [int(p["low_score"] >= L) for p in pr]
ex_dec = lambda rows, lowd, key: [int(p["escalated"][key] >= H) if key in p["escalated"] else lowd[i] for i, p in enumerate(rows)]
low2 = [int(p["low_score"] >= L) for p in pr2]; high2 = [int(p["fp32_score"] >= H) for p in pr2]
center = math.log(L / (1 - L)); dist = [abs(p["low_margin"] - center) for p in pr]
k = sum(1 for p in pr if "gate<=0" in p["escalated"])
matched = set(sorted(range(n), key=lambda i: (dist[i], i))[:k])
pol = {"always_fp32": high, "always_int8": low, "gated_learned": ex_dec(pr, low, "gate<=0"), "gated_confidence_band": ex_dec(pr, low, "1.5"),
       "gated_confidence_matched": [high[i] if i in matched else low[i] for i in range(n)], "oracle_agreement": [high[i] if low[i] != high[i] else low[i] for i in range(n)],
       "always_fp16": [int(p["score"] >= H) for p in jl(REH / "single-fp16/predictions-test_b.jsonl")],
       "always_fp32_tf32": [int(p["score"] >= H) for p in jl(REH / "single-fp32-tf32/predictions-test_b.jsonl")],
       "always_fp32_tf32_in_cascade": high2, "gated_learned_tf32": ex_dec(pr2, low2, "gate<=0")}
groups = {}
for i in sorted(range(n), key=lambda i: ids[i]):
    groups.setdefault(ex[i]["raw_text_sha256"], []).append(i)
keys = sorted(groups); strata = [[g for g in keys if labels[groups[g][0]] == c] for c in (0, 1)]
def met(pred, rows):
    tn = fp = fn = tp = 0
    for i in rows:
        if labels[i]: tp += pred[i]; fn += 1 - pred[i]
        else: fp += pred[i]; tn += 1 - pred[i]
    f = lambda a, b, c: 2 * a / (2 * a + b + c) if 2 * a + b + c else 0.0
    return dict(accuracy=(tn + tp) / (tn + fp + fn + tp), macro_f1=(f(tp, fp, fn) + f(tn, fp, fn)) / 2, injection_recall=tp / (tp + fn) if tp + fn else 0.0, fpr=fp / (tn + fp) if tn + fp else 0.0)
rng = random.Random(boot["seed"]); samples = []
for _ in range(boot["replicates"]):
    chosen = [rng.choice(s) for s in strata for _ in s]
    samples.append([i for g in chosen for i in groups[g]])
cache = {}
def draws(name):
    if name not in cache:
        cache[name] = [met(pol[name], rows) for rows in samples]
    return cache[name]
def pct(vals, p):
    o = sorted(vals); pos = (len(o) - 1) * p; a, b = math.floor(pos), math.ceil(pos)
    return o[a] + (o[b] - o[a]) * (pos - a)
op = json.loads((ANALYSIS / "frozen_evaluation.json").read_bytes())["intervals"]["differences"]
alpha = (1 - boot["confidence"]) / 2; worst = 0.0; count = 0
for name, item in op.items():
    a, b = name.split(" minus ")
    pa, pb = met(pol[a], range(n)), met(pol[b], range(n))
    line = []
    for m in ("macro_f1", "accuracy", "injection_recall", "fpr"):
        d = [100 * (x[m] - y[m]) for x, y in zip(draws(a), draws(b))]
        mine = (100 * (pa[m] - pb[m]), pct(d, alpha), pct(d, 1 - alpha))
        diff = max(abs(mine[0] - item[m]["estimate_pp"]), abs(mine[1] - item[m]["lower_pp"]), abs(mine[2] - item[m]["upper_pp"]))
        worst = max(worst, diff); count += 3
        if m == "macro_f1": line = mine
    cnt = (sum(x != y for x, y in zip(pol[a], pol[b])), sum(1 for x, y, l in zip(pol[a], pol[b], labels) if x == l != y), sum(1 for x, y, l in zip(pol[a], pol[b], labels) if y == l != x))
    ok = cnt == (item["decisions_differing"], item["candidate_right_reference_wrong"], item["reference_right_candidate_wrong"])
    print("%-58s macro-F1 %+.4f [%+.4f, %+.4f] ; counts %s equal operator: %s" % (name, line[0], line[1], line[2], cnt, ok))
print("comparisons %d ; numbers compared %d ; largest |mine - operator| %.3e" % (len(op), count, worst))
