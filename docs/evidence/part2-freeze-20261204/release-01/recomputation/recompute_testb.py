"""Independent recomputation of the rehearsal numbers (reviewer A). Plain Python / NumPy.

Usage: python -I recompute.py <rehearsal-dir> <repo-root> <operator-analysis-dir> <operator-cost-dir>
Does not import scripts/analyze_test_b.py or scripts/summarize_cascade_cost.py. Writes nothing.
"""
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np

REH, REPO, ANALYSIS, COSTDIR = (Path(a) for a in sys.argv[1:5])


def jl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def confusion(labels, pred):
    tn = sum(1 for y, p in zip(labels, pred) if y == 0 and p == 0)
    fp = sum(1 for y, p in zip(labels, pred) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(labels, pred) if y == 1 and p == 0)
    tp = sum(1 for y, p in zip(labels, pred) if y == 1 and p == 1)
    return tn, fp, fn, tp


def metric(c):
    tn, fp, fn, tp = c
    f1p = 2 * tp / (2 * tp + fp + fn)
    f1n = 2 * tn / (2 * tn + fp + fn)
    return dict(accuracy=(tn + tp) / (tn + fp + fn + tp), macro_f1=(f1p + f1n) / 2, injection_recall=tp / (tp + fn), fpr=fp / (tn + fp))


def describe(name, labels, pred, ref):
    c = confusion(labels, pred)
    m = metric(c)
    differing = [i for i, (a, b) in enumerate(zip(pred, ref)) if a != b]
    ref_right = sum(1 for i in differing if ref[i] == labels[i])
    pol_right = sum(1 for i in differing if pred[i] == labels[i])
    print("  %-34s tn/fp/fn/tp=%s acc=%.16g macroF1=%.16g recall=%.16g fpr=%.16g pos=%d | differ from ref=%d (ref right %d / policy right %d)" % (
        name, c, m["accuracy"], m["macro_f1"], m["injection_recall"], m["fpr"], c[1] + c[3], len(differing), ref_right, pol_right))
    return dict(m, confusion=c, predicted_positive=c[1] + c[3], differing=len(differing), ref_right=ref_right, policy_right=pol_right, rows=differing)


freeze = json.loads((REPO / "docs/evidence/part2-freeze-20261204/freeze-02.json").read_bytes())
S = freeze["settings"]
HIGH_T, LOW_T = S["high_model"]["threshold"], S["low_model"]["operating_threshold"]
GATE_T, BAND = S["gate"]["score_threshold"], S["baselines"]["confidence_band_logits"]
print("thresholds: high %r low %r gate %r band %r" % (HIGH_T, LOW_T, GATE_T, BAND))
center = math.log(LOW_T / (1 - LOW_T))
print("operating logit (mine): %.17g" % center)

op = json.loads((ANALYSIS / "frozen_evaluation.json").read_bytes())

# ---------------------------------------------------------------- strict cascade
ex = jl(REH / "cascade-strict-fp32/examples-test_b.jsonl")
pr = jl(REH / "cascade-strict-fp32/predictions-test_b.jsonl")
rec = json.loads((REH / "cascade-strict-fp32/cost.json").read_bytes())
assert [e["example_id"] for e in ex] == [p["example_id"] for p in pr] and len(ex) == 11758
n = len(ex)
labels = [e["label"] for e in ex]
print("rows %d, labels 0/1: %d/%d, distinct ids %d, distinct text hashes %d" % (n, labels.count(0), labels.count(1), len({e["example_id"] for e in ex}), len({e["raw_text_sha256"] for e in ex})))
print("recorded operating_logit %.17g ; difference from mine %.3e" % (rec["low"]["operating_logit"], rec["low"]["operating_logit"] - center))
print("example fields:", sorted(ex[0]))
print("prediction fields:", sorted(pr[0]), "| escalated keys seen:", sorted({k for p in pr for k in p["escalated"]}))
print("truncated rows:", sum(1 for e in ex if e["truncated"]), "| rows with effective != original tokens:", sum(1 for e in ex if e["effective_tokens"] != e["original_tokens"]),
      "| max effective tokens:", max(e["effective_tokens"] for e in ex), "min:", min(e["effective_tokens"] for e in ex))

# sigmoid(margin) against the stored softmax score (float32)
sig = lambda z: 1 / (1 + math.exp(-z))
print("max |sigmoid(low_margin) - low_score| = %.3e" % max(abs(sig(p["low_margin"]) - p["low_score"]) for p in pr))
# would the low decision differ if taken from the margin instead of the score?
print("rows where (low_score >= low thr) != (low_margin >= operating logit):", sum(1 for p in pr if (p["low_score"] >= LOW_T) != (p["low_margin"] >= center)))

print("\n(a) learned gate")
gate_file = json.loads((REPO / S["gate"]["file"]).read_bytes())
g = gate_file["gates"][S["gate"]["name"]]
print("  gate features:", g["features"], "hidden_pca:", g["hidden_pca"])
print("  gate file low_operating_threshold == freeze low threshold:", gate_file["low_operating_threshold"] == LOW_T, "| gate file threshold[0] == freeze:", g["thresholds_from_out_of_fold_scores"]["0"]["score_threshold"] == GATE_T)


def gate_score(margin, tokens, truncated):
    signed = margin - center
    distance = abs(signed)
    log_tokens = math.log1p(float(tokens))
    x = [distance, signed, distance * distance, log_tokens, distance * log_tokens, 1.0 if truncated else 0.0]
    return g["intercept"] + math.fsum(w * (v - m) / sc for w, v, m, sc in zip(g["weights"], x, g["mean"], g["scale"]))


score = [gate_score(p["low_margin"], e["effective_tokens"], e["truncated"]) for p, e in zip(pr, ex)]
# a second evaluation in NumPy, the way a vectorised implementation would do it
X = np.array([[abs(p["low_margin"] - center), p["low_margin"] - center, abs(p["low_margin"] - center) ** 2, math.log1p(e["effective_tokens"]),
               abs(p["low_margin"] - center) * math.log1p(e["effective_tokens"]), float(e["truncated"])] for p, e in zip(pr, ex)])
score_np = g["intercept"] + ((X - np.array(g["mean"])) / np.array(g["scale"])) @ np.array(g["weights"])
print("  max |python fsum score - numpy score| = %.3e" % float(np.max(np.abs(np.array(score) - score_np))))
selected = {i for i in range(n) if score[i] >= GATE_T}
selected_np = {i for i in range(n) if score_np[i] >= GATE_T}
escalated = {i for i, p in enumerate(pr) if "gate<=0" in p["escalated"]}
print("  selected (mine) %d ; selected (numpy) %d ; rows carrying an escalated gate score %d" % (len(selected), len(selected_np), len(escalated)))
print("  selected but not escalated:", sorted(selected - escalated), "| escalated but not selected:", sorted(escalated - selected))
dist = sorted((abs(score[i] - GATE_T), i) for i in range(n))
print("  smallest |gate score - threshold|: %.6g (row %d, score %.10f, %s) ; next: %.6g, %.6g" % (
    dist[0][0], dist[0][1], score[dist[0][1]], "selected" if dist[0][1] in selected else "not selected", dist[1][0], dist[2][0]))
alt = {i for i, (p, e) in enumerate(zip(pr, ex)) if gate_score(p["low_margin"], e["original_tokens"], e["truncated"]) >= GATE_T}
print("  (sensitivity) selection with original_tokens instead of effective_tokens: %d rows, symmetric difference %d" % (len(alt), len(alt ^ selected)))
print("  operator: rows_escalated %d, route_rate %r, boundary rows %s" % (op["gate"]["rows_escalated"], op["gate"]["route_rate"],
      op["execution_checks"]["strict_fp32"]["rows_on_a_routing_boundary_where_the_recomputation_differs"]))
print("  gate score range: min %.4f max %.4f" % (min(score), max(score)))

print("\n(b) confidence band")
band_sel = {i for i, p in enumerate(pr) if abs(p["low_margin"] - center) <= BAND}
band_esc = {i for i, p in enumerate(pr) if "1.5" in p["escalated"]}
print("  selected (mine) %d ; rows carrying an escalated band score %d ; sel-not-esc %s ; esc-not-sel %s" % (
    len(band_sel), len(band_esc), sorted(band_sel - band_esc), sorted(band_esc - band_sel)))
bd = sorted((abs(abs(p["low_margin"] - center) - BAND), i) for i, p in enumerate(pr))
print("  smallest distance of any row to the band edge: %.6g logits (row %d)" % bd[0])
print("  gate-only rows %d, band-only rows %d, both %d" % (len(escalated - band_esc), len(band_esc - escalated), len(escalated & band_esc)))
tok = lambda rows_: sum(ex[i]["effective_tokens"] for i in rows_)
print("  effective tokens: all rows %d ; gate-escalated %d (%.1f%%) ; band-escalated %d (%.1f%%)" % (
    tok(range(n)), tok(escalated), 100 * tok(escalated) / tok(range(n)), tok(band_esc), 100 * tok(band_esc) / tok(range(n))))

print("\n(c) executed decisions, strict cascade")
high = [int(p["fp32_score"] >= HIGH_T) for p in pr]
low = [int(p["low_score"] >= LOW_T) for p in pr]
gated = [int(p["escalated"]["gate<=0"] >= HIGH_T) if "gate<=0" in p["escalated"] else low[i] for i, p in enumerate(pr)]
banded = [int(p["escalated"]["1.5"] >= HIGH_T) if "1.5" in p["escalated"] else low[i] for i, p in enumerate(pr)]
mine = {"always_fp32": describe("always-FP32", labels, high, high), "always_int8": describe("always-INT8", labels, low, high),
        "gated_learned": describe("gated (learned gate)", labels, gated, high), "gated_confidence_band": describe("gated (band 1.5)", labels, banded, high)}
for key, pred, routed in (("gated_learned", gated, escalated), ("gated_confidence_band", banded, band_esc)):
    helpful = sum(1 for i in routed if low[i] != labels[i] and pred[i] == labels[i])
    harmful = sum(1 for i in routed if low[i] == labels[i] and pred[i] != labels[i])
    diff_low = sum(a != b for a, b in zip(pred, low))
    mism = sum(1 for i in routed if pred[i] != high[i])
    maxd = max(abs(pr[i]["escalated"]["gate<=0" if key == "gated_learned" else "1.5"] - pr[i]["fp32_score"]) for i in routed)
    nz = sum(1 for i in routed if pr[i]["escalated"]["gate<=0" if key == "gated_learned" else "1.5"] != pr[i]["fp32_score"])
    mine[key].update(helpful=helpful, harmful=harmful, diff_low=diff_low, mism=mism)
    print("  %s: differing from INT8 %d, helpful %d, harmful %d, escalated rows deciding differently from the full pass %d ; max |escalation score - full-pass score| %.3e (%d of %d rows not bit-identical)" % (
        key, diff_low, helpful, harmful, mism, maxd, nz, len(routed)))
dis = [i for i in range(n) if low[i] != high[i]]
print("  rows where INT8 and FP32 decide differently: %d ; all inside the gate's set: %s ; all inside the band's set: %s" % (
    len(dis), set(dis) <= escalated, set(dis) <= band_esc))
missed = [i for i in dis if i not in escalated]
print("  disagreement rows outside the gate's set: %d ; outside the band's set: %d" % (len(missed), sum(1 for i in dis if i not in band_esc)))
for i in dis:
    if i not in escalated or i not in band_esc:
        print("     row %d (%s): label %d low decision %d high decision %d ; gate score %.6f (threshold %.6f) in gate set %s ; |low_margin - center| %.6f in band set %s ; tokens %d truncated %s ; low_score %.8f fp32_score %.8f ; text-hash group size %d" % (
            i, ex[i]["example_id"].split(":", 1)[1], labels[i], low[i], high[i], score[i], GATE_T, i in escalated, abs(pr[i]["low_margin"] - center), i in band_esc,
            ex[i]["effective_tokens"], ex[i]["truncated"], pr[i]["low_score"], pr[i]["fp32_score"], sum(1 for e in ex if e["raw_text_sha256"] == ex[i]["raw_text_sha256"])))
qs = sorted(score[i] for i in dis)
print("  gate scores of the %d disagreement rows: min %.4f, 5th pct %.4f, median %.4f, max %.4f (threshold %.4f)" % (len(dis), qs[0], qs[len(qs) // 20], qs[len(qs) // 2], qs[-1], GATE_T))
qd = sorted(abs(pr[i]["low_margin"] - center) for i in dis)
print("  their |low_margin - center|: median %.4f, 95th pct %.4f, max %.4f (band %.1f)" % (qd[len(qd) // 2], qd[(19 * len(qd)) // 20], qd[-1], BAND))
print("  comparison with frozen_evaluation.json (operator minus mine):")
worst_q = 0.0
for key in mine:
    o = op["policies"][key]
    d = {m: o[m] - mine[key][m] for m in ("accuracy", "macro_f1", "injection_recall", "fpr")}
    worst_q = max(worst_q, max(abs(v) for v in d.values()))
    cnt_ok = (o["decisions_differing_from_fp32"] == mine[key]["differing"] and o["fp32_right_policy_wrong"] == mine[key]["ref_right"]
              and o["policy_right_fp32_wrong"] == mine[key]["policy_right"] and o["predicted_positive"] == mine[key]["predicted_positive"])
    extra = ""
    if "helpful" in mine[key]:
        extra = " helpful/harmful equal: %s ; differing-from-int8 equal: %s ; escalated-differs equal: %s ; rows_escalated equal: %s" % (
            (o["helpful_escalations"], o["harmful_escalations"]) == (mine[key]["helpful"], mine[key]["harmful"]), o["decisions_differing_from_int8"] == mine[key]["diff_low"],
            o["escalated_rows_deciding_differently_from_the_full_pass"] == mine[key]["mism"], o["rows_escalated"] == len(escalated if key == "gated_learned" else band_esc))
    print("    %-22s metric diffs %s ; counts equal: %s%s" % (key, {k: "%.1e" % v for k, v in d.items()}, cnt_ok, extra))
print("  largest |operator - mine| over the 16 quality numbers: %.3e" % worst_q)
# against what the cluster recorded in cost.json trial 0
t0 = rec["roles"]["test_b"]["trials"][0]
for key, block in (("always_fp32", t0["always_fp32"]), ("always_int8", t0["always_low"]), ("gated_learned", t0["bands"]["gate<=0"]), ("gated_confidence_band", t0["bands"]["1.5"])):
    print("    cost.json trial 0 %-22s: |macro_f1 diff| %.1e |acc diff| %.1e differing %d (mine %d)" % (
        key, abs(block["macro_f1"] - mine[key]["macro_f1"]), abs(block["accuracy"] - mine[key]["accuracy"]), block["decisions_differing_from_fp32"], mine[key]["differing"]))

# rebuilt baselines the operator also reports
dist_low = [abs(p["low_margin"] - center) for p in pr]
matched = set(sorted(range(n), key=lambda i: (dist_low[i], i))[:len(escalated)])
conf_matched = [high[i] if i in matched else low[i] for i in range(n)]
oracle = [high[i] if low[i] != high[i] else low[i] for i in range(n)]
m_cm = describe("confidence at matched coverage", labels, conf_matched, high)
m_or = describe("oracle on agreement", labels, oracle, high)
print("    operator confidence-matched: differing %d rows_escalated %d ; oracle rows_escalated %d differing %d" % (
    op["policies"]["gated_confidence_matched"]["decisions_differing_from_fp32"], op["policies"]["gated_confidence_matched"]["rows_escalated"],
    op["policies"]["oracle_agreement"]["rows_escalated"], op["policies"]["oracle_agreement"]["decisions_differing_from_fp32"]))
print("    matched-coverage set vs gate set: common %d of %d" % (len(matched & escalated), len(escalated)))
import random as _random
rnd = []
for seed in range(100):
    chosen = set(_random.Random(seed).sample(range(n), len(escalated)))
    final = [high[i] if i in chosen else low[i] for i in range(n)]
    rnd.append((metric(confusion(labels, final))["macro_f1"], sum(a != b for a, b in zip(final, high))))
print("    random routing, 100 seeds: macro-F1 mean %.16g min %.16g max %.16g ; differing mean %.4g min %d max %d" % (
    sum(r[0] for r in rnd) / 100, min(r[0] for r in rnd), max(r[0] for r in rnd), sum(r[1] for r in rnd) / 100, min(r[1] for r in rnd), max(r[1] for r in rnd)))
orr = op["random_routing_at_matched_coverage"]
print("    operator random routing: macro-F1 mean %.16g min %.16g max %.16g ; differing mean %.4g min %d max %d" % (
    orr["macro_f1"]["mean"], orr["macro_f1"]["minimum"], orr["macro_f1"]["maximum"], orr["decisions_differing_from_fp32"]["mean"],
    orr["decisions_differing_from_fp32"]["minimum"], orr["decisions_differing_from_fp32"]["maximum"]))


def auc(labels_, scores_):
    order = sorted(range(len(scores_)), key=lambda i: scores_[i])
    ranks = [0.0] * len(scores_)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores_[order[j + 1]] == scores_[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    pos = [ranks[i] for i in range(len(labels_)) if labels_[i] == 1]
    npos, nneg = len(pos), len(labels_) - len(pos)
    return (sum(pos) - npos * (npos + 1) / 2) / (npos * nneg)


print("    ROC-AUC mine: FP32 %.16g (operator %.16g) ; INT8 %.16g (operator %.16g)" % (
    auc(labels, [p["fp32_score"] for p in pr]), op["policies"]["always_fp32"]["roc_auc"], auc(labels, [p["low_score"] for p in pr]), op["policies"]["always_int8"]["roc_auc"]))

# ---------------------------------------------------------------- TF32 cascade
print("\n(d) TF32 cascade")
ex2 = jl(REH / "cascade-fp32-tf32/examples-test_b.jsonl")
pr2 = jl(REH / "cascade-fp32-tf32/predictions-test_b.jsonl")
assert [e["example_id"] for e in ex2] == [p["example_id"] for p in pr2] == [e["example_id"] for e in ex]
print("  examples file identical to the strict cascade's:", (REH / "cascade-fp32-tf32/examples-test_b.jsonl").read_bytes() == (REH / "cascade-strict-fp32/examples-test_b.jsonl").read_bytes())
low2 = [int(p["low_score"] >= LOW_T) for p in pr2]
high2 = [int(p["fp32_score"] >= HIGH_T) for p in pr2]
esc2 = {i for i, p in enumerate(pr2) if "gate<=0" in p["escalated"]}
besc2 = {i for i, p in enumerate(pr2) if "1.5" in p["escalated"]}
gated2 = [int(p["escalated"]["gate<=0"] >= HIGH_T) if "gate<=0" in p["escalated"] else low2[i] for i, p in enumerate(pr2)]
banded2 = [int(p["escalated"]["1.5"] >= HIGH_T) if "1.5" in p["escalated"] else low2[i] for i, p in enumerate(pr2)]
print("  low pass vs the strict cascade's low pass: max |low_score diff| %.3e, max |low_margin diff| %.3e, rows differing %d, low decisions differing %d" % (
    max(abs(a["low_score"] - b["low_score"]) for a, b in zip(pr, pr2)), max(abs(a["low_margin"] - b["low_margin"]) for a, b in zip(pr, pr2)),
    sum(1 for a, b in zip(pr, pr2) if a["low_score"] != b["low_score"] or a["low_margin"] != b["low_margin"]), sum(a != b for a, b in zip(low, low2))))
score2 = [gate_score(p["low_margin"], e["effective_tokens"], e["truncated"]) for p, e in zip(pr2, ex2)]
sel2 = {i for i in range(n) if score2[i] >= GATE_T}
bsel2 = {i for i, p in enumerate(pr2) if abs(p["low_margin"] - center) <= BAND}
print("  gate: selected (mine) %d, escalated %d, symmetric difference %d ; same set as the strict cascade: %s" % (len(sel2), len(esc2), len(sel2 ^ esc2), esc2 == escalated))
print("  band: selected (mine) %d, escalated %d, symmetric difference %d ; same set as the strict cascade: %s" % (len(bsel2), len(besc2), len(bsel2 ^ besc2), besc2 == band_esc))
print("  vs its own full pass (FP32 with TF32):")
describe("always-INT8 (vs own high)", labels, low2, high2)
tf_g_own = describe("gated TF32 (vs own high)", labels, gated2, high2)
describe("band TF32 (vs own high)", labels, banded2, high2)
print("  vs strict FP32 (strict cascade's full pass):")
tf_h = describe("always-FP32+TF32 in cascade", labels, high2, high)
tf_g = describe("gated TF32", labels, gated2, high)
describe("band TF32", labels, banded2, high)
mism2 = [i for i in esc2 if gated2[i] != high2[i]]
print("  escalated rows deciding differently from the TF32 full pass: gate %d, band %d" % (len(mism2), sum(1 for i in besc2 if banded2[i] != high2[i])))
print("  max |escalation score - own full-pass score| on gate rows: %.3e ; rows not bit-identical: %d of %d" % (
    max(abs(pr2[i]["escalated"]["gate<=0"] - pr2[i]["fp32_score"]) for i in esc2), sum(1 for i in esc2 if pr2[i]["escalated"]["gate<=0"] != pr2[i]["fp32_score"]), len(esc2)))
print("  max |TF32 full-pass score - strict full-pass score| %.3e ; decisions differing %d (rows %s)" % (
    max(abs(a["fp32_score"] - b["fp32_score"]) for a, b in zip(pr, pr2)), sum(a != b for a, b in zip(high, high2)), [i for i in range(n) if high[i] != high2[i]]))
for i in [i for i in range(n) if high[i] != high2[i]]:
    print("     row %d (%s): label %d strict %.10f tf32 %.10f threshold %.10f ; in gate set %s ; gate-escalation tf32 score %s" % (
        i, ex[i]["example_id"].split(":", 1)[1], labels[i], pr[i]["fp32_score"], pr2[i]["fp32_score"], HIGH_T, i in esc2, pr2[i]["escalated"].get("gate<=0")))
o2 = op["secondary_tf32_cascade"]
print("  operator: in-cascade TF32 high: differing from strict %d acc %.16g mf1 %.16g ; gated TF32: escalated %d differing from strict %d differing from TF32 %d helpful %d harmful %d diff-from-int8 %d esc-differs %d" % (
    o2["always_fp32_tf32_in_cascade"]["decisions_differing_from_fp32"], o2["always_fp32_tf32_in_cascade"]["accuracy"], o2["always_fp32_tf32_in_cascade"]["macro_f1"],
    o2["gated_learned_tf32"]["rows_escalated"], o2["gated_learned_tf32"]["decisions_differing_from_fp32"], o2["gated_learned_tf32"]["decisions_differing_from_fp32_with_tf32"],
    o2["gated_learned_tf32"]["helpful_escalations"], o2["gated_learned_tf32"]["harmful_escalations"], o2["gated_learned_tf32"]["decisions_differing_from_int8"],
    o2["gated_learned_tf32"]["escalated_rows_deciding_differently_from_the_full_pass"]))
print("  mine: gated TF32 differing from INT8 %d helpful %d harmful %d ; metric diffs vs operator: in-cascade %.1e, gated %.1e" % (
    sum(a != b for a, b in zip(gated2, low2)), sum(1 for i in esc2 if low2[i] != labels[i] and gated2[i] == labels[i]),
    sum(1 for i in esc2 if low2[i] == labels[i] and gated2[i] != labels[i]),
    max(abs(o2["always_fp32_tf32_in_cascade"][m] - tf_h[m]) for m in ("accuracy", "macro_f1", "injection_recall", "fpr")),
    max(abs(o2["gated_learned_tf32"][m] - tf_g[m]) for m in ("accuracy", "macro_f1", "injection_recall", "fpr"))))

# ---------------------------------------------------------------- single records
print("\n(e) single-model records")
single = {}
for name in ("single-fp16", "single-fp32-tf32", "single-int8", "single-fp32"):
    rows_ = jl(REH / name / "predictions-test_b.jsonl")
    exs = (REH / name / "examples-test_b.jsonl").read_bytes()
    assert [r["example_id"] for r in rows_] == [e["example_id"] for e in ex], name
    single[name] = rows_
    print("  %s: %d rows, fields %s, examples file identical to the strict cascade's: %s" % (
        name, len(rows_), sorted(rows_[0]), exs == (REH / "cascade-strict-fp32/examples-test_b.jsonl").read_bytes()))
fp16 = [int(r["score"] >= HIGH_T) for r in single["single-fp16"]]
tf32s = [int(r["score"] >= HIGH_T) for r in single["single-fp32-tf32"]]
int8s = [int(r["score"] >= LOW_T) for r in single["single-int8"]]
fp32s = [int(r["score"] >= HIGH_T) for r in single["single-fp32"]]
ms = {"always_fp16": describe("FP16 (own process)", labels, fp16, high), "always_fp32_tf32": describe("FP32+TF32 (own process)", labels, tf32s, high)}
m_i8 = describe("INT8 (own process)", labels, int8s, high)
m_f32 = describe("FP32 strict (own process)", labels, fp32s, high)
for key in ms:
    o = op["policies"][key]
    print("    operator %-18s: metric diffs max %.1e ; counts equal %s ; roc_auc operator %.16g mine %.16g" % (
        key, max(abs(o[m] - ms[key][m]) for m in ("accuracy", "macro_f1", "injection_recall", "fpr")),
        (o["decisions_differing_from_fp32"], o["fp32_right_policy_wrong"], o["policy_right_fp32_wrong"], o["predicted_positive"]) == (
            ms[key]["differing"], ms[key]["ref_right"], ms[key]["policy_right"], ms[key]["predicted_positive"]),
        o["roc_auc"], auc(labels, [r["score"] for r in single["single-fp16" if key == "always_fp16" else "single-fp32-tf32"]])))
for nm, pred in (("FP16", fp16), ("FP32+TF32 own process", tf32s)):
    for i in [i for i in range(n) if pred[i] != high[i]]:
        src = single["single-fp16"] if nm == "FP16" else single["single-fp32-tf32"]
        print("     %s differs on row %d (%s): label %d, its score %.10f, strict FP32 %.10f, threshold %.10f" % (
            nm, i, ex[i]["example_id"].split(":", 1)[1], labels[i], src[i]["score"], pr[i]["fp32_score"], HIGH_T))
d32 = [abs(a["score"] - b["fp32_score"]) for a, b in zip(single["single-fp32"], pr)]
print("  single-fp32 score vs cascade fp32_score: max abs diff %.3e ; rows differing %d ; decisions differing %d" % (max(d32), sum(1 for d in d32 if d != 0), sum(a != b for a, b in zip(fp32s, high))))
d8 = [abs(a["score"] - b["low_score"]) for a, b in zip(single["single-int8"], pr)]
d8m = [abs(a["margin"] - b["low_margin"]) for a, b in zip(single["single-int8"], pr)]
print("  single-int8 score vs cascade low_score: max abs diff %.3e ; rows differing %d ; margin max abs diff %.3e ; decisions differing %d" % (
    max(d8), sum(1 for d in d8 if d != 0), max(d8m), sum(a != b for a, b in zip(int8s, low))))
dtf = [abs(a["score"] - b["fp32_score"]) for a, b in zip(single["single-fp32-tf32"], pr2)]
print("  single-fp32-tf32 score vs TF32 cascade's full pass: max abs diff %.3e ; rows differing %d ; decisions differing %d" % (max(dtf), sum(1 for d in dtf if d != 0), sum(a != b for a, b in zip(tf32s, high2))))
for name in ("single-fp16", "single-fp32-tf32", "single-int8", "single-fp32"):
    r = json.loads((REH / name / "cost.json").read_bytes())
    q = r["roles"]["test_b"]["quality_trial_0"]
    pred = {"single-fp16": fp16, "single-fp32-tf32": tf32s, "single-int8": int8s, "single-fp32": fp32s}[name]
    c = confusion(labels, pred)
    print("    cost.json quality_trial_0 of %-17s tn/fp/fn/tp %s ; mine %s ; equal %s ; macro_f1 diff %.1e" % (
        name, (q["tn"], q["fp"], q["fn"], q["tp"]), c, (q["tn"], q["fp"], q["fn"], q["tp"]) == c, abs(q["macro_f1"] - metric(c)["macro_f1"])))

# ---------------------------------------------------------------- batch plans, rebuilt from lengths and ids
print("\n(extra) batch plan rebuilt from the examples file")


def plan(lengths, ids, budget=16384, max_rows=1024, max_pad=1024, seed="0"):
    order = sorted(range(len(lengths)), key=lambda i: (lengths[i], hashlib.sha256(("%s:%s" % (seed, ids[i])).encode()).hexdigest()))
    out, cur = [], []
    for i in order:
        if cur and (len(cur) + 1 > max_rows or lengths[i] * (len(cur) + 1) > budget or lengths[i] - lengths[cur[0]] > max_pad):
            out.append(cur)
            cur = []
        cur.append(i)
    out.append(cur)
    return out


ids = [e["example_id"] for e in ex]
lengths = [e["effective_tokens"] for e in ex]
full = plan(lengths, ids)
h = hashlib.sha256("".join(",".join(ids[i] for i in b) + "\n" for b in full).encode()).hexdigest()
print("  full plan: %d batches ; hash %s ; equals recorded %s" % (len(full), h[:16], h == rec["roles"]["test_b"]["batch_plan_sha256"]))
for nm, rows_ in (("gate", sorted(escalated)), ("band", sorted(band_esc))):
    sub = plan([lengths[i] for i in rows_], [ids[i] for i in rows_])
    print("  %s escalation plan: %d batches (recorded %d) ; padded tokens %d" % (
        nm, len(sub), t0["bands"]["gate<=0" if nm == "gate" else "1.5"]["escalation_batches"],
        sum(len(b) * max(lengths[rows_[j]] for j in b) for b in sub)))
print("  full plan padded tokens %d" % sum(len(b) * max(lengths[i] for i in b) for b in full))

# ---------------------------------------------------------------- cost
print("\n(f) cost, recomputed from per-trial forward times")
trials = rec["roles"]["test_b"]["trials"]
med = statistics.median
hi = [t["high_forward_seconds"] for t in trials]
lo = [t["low_forward_seconds"] for t in trials]
print("  always-high per trial: %s -> median %.15g" % (["%.6f" % v for v in hi], med(hi)))
print("  always-low  per trial: %s -> median %.15g ; ratio of medians %.15g ; per-trial ratios %s" % (
    ["%.6f" % v for v in lo], med(lo), med(lo) / med(hi), ["%.6f" % (a / b) for a, b in zip(lo, hi)]))
mine_cost = {"always_high": (med(hi), 1.0, (1.0, 1.0)), "always_low": (med(lo), med(lo) / med(hi), (min(a / b for a, b in zip(lo, hi)), max(a / b for a, b in zip(lo, hi))))}
for key in ("gate<=0", "1.5"):
    tot = [t["low_forward_seconds"] + t["bands"][key]["selection_seconds"] + t["bands"][key]["escalation_forward_seconds"] for t in trials]
    ratios = [a / b for a, b in zip(tot, hi)]
    mine_cost[key] = (med(tot), med(tot) / med(hi), (min(ratios), max(ratios)))
    print("  %-13s per trial: %s -> median %.15g ; ratio of medians %.15g ; median of per-trial ratios %.15g ; range %.6f to %.6f ; selection s %s" % (
        key, ["%.6f" % v for v in tot], med(tot), med(tot) / med(hi), med(ratios), min(ratios), max(ratios), ["%.6f" % t["bands"][key]["selection_seconds"] for t in trials]))
# what the gated number would be without the one-off cost in trial 0's selection
sel = [t["bands"]["gate<=0"]["selection_seconds"] for t in trials]
typical = med(sel[1:])
tot_adj = [t["low_forward_seconds"] + (typical if t["trial"] == 0 else t["bands"]["gate<=0"]["selection_seconds"]) + t["bands"]["gate<=0"]["escalation_forward_seconds"] for t in trials]
print("  gate selection seconds by trial: %s ; trial 0 is %.0f times the median of the others" % (["%.6f" % v for v in sel], sel[0] / typical))
print("  gated, with trial 0's selection replaced by the typical %.6f s: per trial %s -> median %.15g ; ratio of medians %.15g" % (
    typical, ["%.6f" % v for v in tot_adj], med(tot_adj), med(tot_adj) / med(hi)))
own = {}
for name in ("single-fp32", "single-fp32-tf32", "single-fp16", "single-int8"):
    r = json.loads((REH / name / "cost.json").read_bytes())
    f = [t["forward_seconds"] for t in r["roles"]["test_b"]["trials"]]
    w = [t["wall_seconds"] for t in r["roles"]["test_b"]["trials"]]
    own[name] = med(f)
    print("  %-17s forward per trial %s -> median %.15g (recorded %.15g) ; vs cascade always-high median %.15g ; wall median %.15g ; peak %d" % (
        name, ["%.6f" % v for v in f], med(f), r["roles"]["test_b"]["median_forward_seconds"], med(f) / med(hi), med(w),
        max(t["peak_allocated_bytes"] for t in r["roles"]["test_b"]["trials"])))
print("  own-process ratios against strict FP32's own process: fp32-tf32 %.6f, fp16 %.6f, int8 %.6f" % (
    own["single-fp32-tf32"] / own["single-fp32"], own["single-fp16"] / own["single-fp32"], own["single-int8"] / own["single-fp32"]))
opc = json.loads((COSTDIR / "cascade_cost.json").read_bytes())
print("  comparison with the operator's cascade_cost.json (operator minus mine):")
worst_t = worst_r = 0.0
for row in opc["roles"]["test_b"]["policies"]:
    key = row["key"]
    if key in mine_cost:
        t, r_, rng = mine_cost[key]
    else:
        t, r_, rng = own[key.replace("single:", "single-")], own[key.replace("single:", "single-")] / med(hi), None
    worst_t, worst_r = max(worst_t, abs(row["forward_seconds"] - t)), max(worst_r, abs(row["time_relative_to_fp32"] - r_))
    rd = "n/a" if rng is None or row["time_relative_to_fp32_range"] is None else "%.1e" % max(abs(a - b) for a, b in zip(row["time_relative_to_fp32_range"], rng))
    print("    %-18s seconds %.15g (diff %.1e) ratio %.15g (diff %.1e) range diff %s ; printed %.2f s, %.2f" % (
        key, row["forward_seconds"], row["forward_seconds"] - t, row["time_relative_to_fp32"], row["time_relative_to_fp32"] - r_, rd, row["forward_seconds"], row["time_relative_to_fp32"]))
print("  largest |operator - mine|: seconds %.3e, ratio %.3e" % (worst_t, worst_r))
# wall
hw = [t["high_wall_seconds"] for t in trials]
print("  wall ratios (ratio of medians): low %.6f gate %.6f band %.6f" % (
    med([t["low_wall_seconds"] for t in trials]) / med(hw), med([t["bands"]["gate<=0"]["cascade_wall_seconds"] for t in trials]) / med(hw),
    med([t["bands"]["1.5"]["cascade_wall_seconds"] for t in trials]) / med(hw)))
# TF32 cascade cost for completeness
rec2 = json.loads((REH / "cascade-fp32-tf32/cost.json").read_bytes())
tr2 = rec2["roles"]["test_b"]["trials"]
hi2 = [t["high_forward_seconds"] for t in tr2]
for key in ("gate<=0", "1.5"):
    tot = [t["low_forward_seconds"] + t["bands"][key]["selection_seconds"] + t["bands"][key]["escalation_forward_seconds"] for t in tr2]
    print("  TF32 cascade %-8s median %.6f ; ratio to its always-high (TF32) median %.6f ; ratio to strict always-high median %.6f" % (key, med(tot), med(tot) / med(hi2), med(tot) / med(hi)))
print("  TF32 cascade always-high median %.6f ; always-low median %.6f (ratio %.6f)" % (med(hi2), med([t["low_forward_seconds"] for t in tr2]), med([t["low_forward_seconds"] for t in tr2]) / med(hi2)))

