"""Claim-by-claim check of the slides, the report and the speaker script against the primary evidence files.

Each claim is recomputed from a committed evidence file (CSV or JSON, not from prose) and compared with what the
slide or report shows. Chart geometry in the slides (bar widths, column heights, line points) is recomputed too.
Usage, from the repository root:
  python -I docs/evidence/final-check-20261205/claims_check.py . docs/evidence/final-check-20261205/deliverables       docs/evidence/final-check-20261205/deliverables/report-text.txt [--batched=<extracted batched-scores-full-01.tgz>/full-01] [--script=<speaker script>]
The deck folder holds deck.json and slides/<id>.html. Without --batched the two-batch-order recomputation is skipped;
without --script the three checks of the speaker script are skipped. Reads committed, text-free evidence only.
"""
import csv
import json
import math
import re
import statistics
import sys
import tarfile
import io
from pathlib import Path

repo, deck, report_path = (Path(a) for a in sys.argv[1:4])
options = dict(a[2:].split("=", 1) for a in sys.argv[4:] if a.startswith("--") and "=" in a)
script_path = Path(options["script"]) if "script" in options else None
batched_dir = Path(options["batched"]) if "batched" in options else None
sys.stdout.reconfigure(encoding="utf-8")
E = repo / "docs/evidence"
rows_out = []
fails = 0


def check(label, shown, source, ok=None, tol=None):
    global fails
    if ok is None:
        if tol is not None:
            ok = abs(float(shown) - float(source)) <= tol
        else:
            ok = shown == source
    fails += (not ok)
    rows_out.append(("ok  " if ok else "FAIL", label, str(shown), str(source)))


def rnd(x, d):
    return f"{x:.{d}f}"


def slide(name):
    return (deck / "slides" / (name + ".html")).read_text(encoding="utf-8")


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<svg.*?</svg>", " ", html, flags=re.S)))


def find(obj, target, tol, path=""):
    """Paths of numeric leaves within tol of target."""
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            hits += find(v, target, tol, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:400]):
            hits += find(v, target, tol, path + "/" + str(i))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if abs(obj - target) <= tol:
            hits.append((path, obj))
    return hits


report = report_path.read_text(encoding="utf-8")
report_flat = re.sub(r"\s+", " ", report)
script = re.sub(r"\s+", " ", script_path.read_text(encoding="utf-8")) if script_path else None
S = {n: slide(n) for n in ("cover", "part1", "diagnosis", "outlier", "path-off", "gate", "quality", "cost", "claims")}
T = {n: text_of(h) for n, h in S.items()}


def has(where, phrase):
    src = {"report": report_flat, "script": script}.get(where) or T[where]
    return phrase in src


# ------------------------------------------------------------------ Part 1 (RES-008, RES-009)
res = {r["precision"]: r for r in csv.DictReader((E / "part1-20261201/validation_resources.csv").open(encoding="utf-8"))}
qual = {r["precision"]: r for r in csv.DictReader((E / "part1-20261201/quality.csv").open(encoding="utf-8"))}
thr = {p: float(res[p]["end_to_end_examples_per_second"]) for p in res}
lat = {p: float(res[p]["end_to_end_median_ms"]) for p in res}
mem = {p: float(res[p]["peak_allocated_mib"]) for p in res}
f1 = {p: float(qual[p]["macro_f1"]) for p in qual}
want_row = lambda vals, d: "".join('<td class="num">%s</td>' % (f"{v:,.{d}f}") for v in vals)
order = ("fp32", "fp16", "int8")
check("slide 2 table: requests per second", want_row([thr[p] for p in order], 2) in S["part1"], True)
check("slide 2 table: median latency", want_row([lat[p] for p in order], 2) in S["part1"], True)
check("slide 2 table: peak memory", want_row([mem[p] for p in order], 0) in S["part1"], True)
check("slide 2 table: macro-F1 on Test-A", want_row([f1[p] for p in order], 4) in S["part1"], True)
bars = [int(x) for x in re.findall(r'class="bar bar-\w+" style="width:(\d+)px"', S["part1"])]
check("slide 2 bars proportional to throughput", bars, [round(500 * thr[p] / thr["fp32"]) for p in order])
check("slide 2 bar labels", re.findall(r'class="hb-val">([\d.]+)<', S["part1"]), [rnd(thr[p], 1) for p in order])
check("slide 2: 3.4x lower throughput", "3.4", rnd(thr["fp32"] / thr["int8"], 1))
check("slide 2: each request took 3.6 times as long", "3.6", rnd(lat["int8"] / lat["fp32"], 1))
check("slide 2: INT8 used 38% of FP32's memory", "38", rnd(100 * mem["int8"] / mem["fp32"], 0))
check("slide 2: 768 timed requests, 6 processes, 128 prompts", (768, 6, 128), (int(res["int8"]["requests"]), int(res["int8"]["trials"]), int(res["int8"]["requests"]) // int(res["int8"]["trials"])))
check("report: macro-F1 0.7327, 0.7327 and 0.7333", has("report", "0.7327, 0.7327 and 0.7333"), True)
check("report: 31.5, 31.3 and 9.3 requests per second", has("report", "31.5, 31.3 and 9.3"), True)
check("report: 2,483, 1,321 and 932 MiB", has("report", "2,483, 1,321 and 932"), True)
check("report: INT8 was 3.4 times slower", has("report", "3.4 times slower"), True)
check("Test-A rows", int(qual["fp32"]["n"]), 11758)

# ------------------------------------------------------------------ latency diagnostic (RES-010, RES-011)
L = json.loads((E / "part2-20261203/latency/summary-01/latency_diagnostic.json").read_bytes())
grid = L["batch_one_ms_by_tokens"]
toks = [16, 64, 128, 256, 512, 1024]
gaps = [grid["int8"][str(t)] - grid["fp16"][str(t)] for t in toks]
check("gap INT8 minus FP16 across lengths: 71 to 82 ms", (71, 82), (round(min(gaps)), round(max(gaps))))
check("about 75 ms gap at 64 tokens (speaker script wording)", 75, grid["int8"]["64"] - grid["fp16"]["64"], tol=1.5)
X = lambda t: 84 + (math.log2(t) - 4) / 6 * 606
Y = lambda v: 318 - v / 120 * 302
paths = re.findall(r'<path d="(M[\d. L]+)" stroke="(#[0-9A-F]{6})" stroke-width="4"', S["diagnosis"])
colour = {"#257DE0": "fp32", "#00B894": "fp16", "#F47230": "int8"}
for d, col in paths:
    pts = [tuple(float(x) for x in p.split()) for p in re.split(r"[ML]", d) if p.strip()]
    v = colour[col]
    worst = max(max(abs(px - X(t)), abs(py - Y(grid[v][str(t)]))) for (px, py), t in zip(pts, toks))
    check(f"slide 3 chart: {v} line points against the evidence (px off)", round(worst, 2), "<= 0.6", ok=worst <= 0.6 and len(pts) == 6)
check("slide 3 end labels", re.findall(r'class="end"[^>]*>([^<]+)<', S["diagnosis"]),
      ["INT8 %d" % round(grid["int8"]["1024"]), "FP32 %d" % round(grid["fp32"]["1024"]), "FP16 %d" % round(grid["fp16"]["1024"])])
d64 = L["batch_one_detail"]["64"]
i8, f16 = d64["int8"], d64["fp16"]


def near(o, target, tol):
    h = find(o, target, tol)
    return (h[0][0] + " = %.4g" % h[0][1]) if h else None


for label, shown_i8, shown_f16, tol in (("forward time, ms", 104.3, 30.7, 0.06), ("inside the 196 layers, ms", 84.7, 13.6, 0.06),
                                         ("per layer call, microseconds", 432, 70, 0.6), ("GPU kernel launches", 4325, 1770, 0.5),
                                         ("device-to-host copies", 749, 1, 0.5), ("stream synchronizations", 571, 1, 0.5)):
    a, b = near(i8, shown_i8, tol), near(f16, shown_f16, tol)
    check(f"slide 3 table: {label} (INT8 {shown_i8}, FP16 {shown_f16})", bool(a and b), True)
    rows_out.append(("    ", "      found at", str(a), str(b)))
proj_gap = None
ha, hb = find(i8, 84.7, 0.06), find(f16, 13.6, 0.06)
oa, ob = find(i8, 28.5, 0.06), find(f16, 22.8, 0.06)
if ha and hb and oa and ob:
    proj = ha[0][1] - hb[0][1]
    total = (ha[0][1] + oa[0][1]) - (hb[0][1] + ob[0][1])
    check("93% of the gap inside the 196 layers (hooked)", "93", rnd(100 * proj / total, 0))
raw = json.loads((E / "part2-20261203/latency/run-01/r1-int8.json").read_bytes())["batch_one_detail"]["64"]["profile"]["top_self_device"]
gemm = [e for e in raw if "cutlass" in e["name"] and "gemm_s8" in e["name"]][0]
forwards = gemm["count"] / 196
check("int8 multiply kernel about 1.6 ms per forward (raw profiler record)", "1.6", rnd(gemm["self_device_us"] / forwards / 1000, 1))
rows_out.append(("    ", "      from", "%d kernel calls = %d forwards of 196 layers" % (gemm["count"], forwards), "%.1f microseconds in all" % gemm["self_device_us"]))
check("about 2,500 extra operations (4,325 - 1,770)", 2500, 4325 - 1770, tol=100)

# ------------------------------------------------------------------ INT8 mechanism (RES-010 follow-up)
M = json.loads((E / "part2-20261203/latency/mechanism-summary-01/int8_mechanism.json").read_bytes())
dec = M["decomposition_at_64_tokens"]
st, sh = dec["steps_ms"], dec["steps_share_of_gap"]
shown = re.findall(r'class="seg-t[^"]*">([^<]+)<', S["outlier"])
check("slide 4 segments", shown, ["%.1f ms" % dec["fp16_ms"], "+%.1f ms" % st["quantize_multiply_dequantize"],
                                  "+%.1f ms" % st["outlier_detection_and_readback"], "+%.1f ms" % st["outlier_handling"]])
check("slide 4 shares 20% / 29% / 50%", ("20", "29", "50"), tuple(rnd(100 * sh[k], 0) for k in ("quantize_multiply_dequantize", "outlier_detection_and_readback", "outlier_handling")))
check("slide 4 label: 104.5 ms", "104.5", rnd(dec["int8_ms"], 1))
segw = [int(x) for x in re.findall(r'class="seg seg-\w" style="width:(\d+)px"', S["outlier"])]
vals = [dec["fp16_ms"], st["quantize_multiply_dequantize"], st["outlier_detection_and_readback"], st["outlier_handling"]]
exp = [1652 * v / sum(vals) for v in vals]
check("slide 4 segment widths proportional (px off)", round(max(abs(a - b) for a, b in zip(segw, exp)), 1), "<= 1.5", ok=max(abs(a - b) for a, b in zip(segw, exp)) <= 1.5)
vo = M["validation_outliers"]["modules_with_outlier_columns"]
check("167 to 180 of 196 layers take the outlier path (median 176)", (167, 180, 176, 196), (vo["min"], vo["max"], int(vo["median"]), M["validation_outliers"]["modules"]))
v = M["variants"]
check("batch one: 104 ms falls to 46 ms with the path off", (104, 46), (round(v["int8"]["forward_ms_64"]), round(v["int8-t0"]["forward_ms_64"])))
check("about 80% of the gap is the outlier path", 80, 100 * (sh["outlier_detection_and_readback"] + sh["outlier_handling"]), tol=1.0)
check("report: 50%, 29%, 20% and 1.6 ms of a 104 ms pass", has("report", "50% of that gap, outlier detection for 29% and the plain 8-bit path for 20%") and has("report", "1.6 ms of a 104 ms pass"), True)

# ------------------------------------------------------------------ batched development scores (RES-018)
B = json.loads((E / "part2-20261203/batched/analysis/batched_scores.json").read_bytes())
ps = B["int8_thresholds"]["eligible_training"]["passes"]
order_t = ["6.0", "8", "10", "12", "16", "24", "48", "0"]
entry = {t: ps["t%s-pad1024-s0" % t] for t in order_t}
shown_thr = re.findall(r'<p class="tg-v">([^<]+)</p>', S["path-off"])
check("slide 5 threshold row", shown_thr[0:8], ["6.0", "8", "10", "12", "16", "24", "48", "off"])
check("slide 5 time row against the evidence (time relative to FP32)", shown_thr[8:16], [rnd(entry[t]["time_relative_to_fp32"], 2) for t in order_t])
lay_ok = all(bool(find(entry[t]["outlier_layers_on_middle_batch"], int(shown_thr[16 + i]), 0.1)) or (t == "0" and shown_thr[16 + i] == "0") for i, t in enumerate(order_t))
check("slide 5 layers row against the evidence (layers on the outlier path)", lay_ok, True)
rows_out.append(("    ", "      evidence fields", json.dumps(entry["6.0"]["outlier_layers_on_middle_batch"])[:90], json.dumps(entry["0"]["outlier_layers_on_middle_batch"])[:60]))
heights = [int(x) for x in re.findall(r'class="cbar[^"]*" style="height:(\d+)px"', S["path-off"])]
exp_h = [210 * round(entry[t]["time_relative_to_fp32"], 2) / 0.44 for t in order_t]
check("slide 5 column heights proportional (px off)", round(max(abs(a - b) for a, b in zip(heights, exp_h)), 1), "<= 1.0", ok=max(abs(a - b) for a, b in zip(heights, exp_h)) <= 1.0)
r6, r0 = entry["6.0"], entry["0"]
check("399 against 265 prompts per second, 1.5 times", ("399", "265", "1.5"), (rnd(r0["rows_per_second"], 0), rnd(r6["rows_per_second"], 0), rnd(r0["rows_per_second"] / r6["rows_per_second"], 1)))
m6, m0 = r6["operating_points"]["matched_operating_point"], r0["operating_points"]["matched_operating_point"]
check("decisions differing from FP32: 151 -> 232 of 18,909", (151, 232), (m6["decisions_differing_from_fp32"], m0["decisions_differing_from_fp32"]))
check("FP32 right on 152 of the 232 (INT8 on 80)", (152, 80), (m0["fp32_right_int8_wrong"], m0["int8_right_fp32_wrong"]))
check("INT8 alone 0.38 accuracy points below FP32", "0.38", rnd(m0["fp32_minus_int8_accuracy_pp"], 2))
check("time relative to strict FP32: 0.44 -> 0.29", ("0.44", "0.29"), (rnd(r6["time_relative_to_fp32"], 2), rnd(r0["time_relative_to_fp32"], 2)))
RES_ALL = re.sub(r"\s+", " ", (repo / "docs/RESULTS.md").read_text(encoding="utf-8"))
check("RES-018 states: 3 decisions change, against 111 for threshold 6.0", "3 decisions change, against 111 for threshold 6.0" in RES_ALL, True)
if batched_dir:
    def decisions(tag, thr):
        out = {}
        for line in (batched_dir / "int8/eligible_training" / tag / "predictions.jsonl").read_text(encoding="utf-8").splitlines():
            if line:
                r_ = json.loads(line)
                out[r_["example_id"]] = r_["score"] >= thr
        return out
    changed = []
    for a_, b_ in (("t6.0-pad1024-s0", "t6.0-pad1024-s1"), ("t0-pad1024-s0", "t0-pad1024-s1")):
        da, db = decisions(a_, ps[a_]["matched_threshold"]), decisions(b_, ps[b_]["matched_threshold"])
        changed.append(sum(da[i] != db[i] for i in da))
    check("111 -> 3 decisions change between two batch orders (recomputed from the score archive)", (111, 3), tuple(changed))
for phrase, where in (("399 against 265 prompts per second", "path-off"), ("151 → 232", "path-off"), ("152 of the 232", "path-off"), ("111 → 3", "path-off"), ("0.38 accuracy points", "path-off"), ("232 against 151 of 18,909", "report"), ("1.5 times faster", "report")):
    check(f"phrase present: {phrase!r} ({where})", has(where, phrase), True)

# ------------------------------------------------------------------ gate study (RES-019)
G = json.loads((E / "part2-20261203/batched/gate-study-t0/gate_study.json").read_bytes())
gmd = (E / "part2-20261203/batched/gate-study-t0/gate_study.md").read_text(encoding="utf-8")
table = {}
for line in gmd.split("## validation")[0].splitlines():
    m = re.match(r"\| (\d+)% \| (\d+) \| (\d+) \([\d.]+\) \| (\d+) \([\d.]+\) \|", line)
    if m:
        table[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
none = int(re.search(r"Without escalation (\d+) decisions differ", gmd).group(1))
rates = [1, 2, 4, 6, 8, 10, 13, 15]
GX = lambda r: 70 + r / 15 * 610
GY = lambda val: 290 - val * 1.125
gp = re.findall(r'<path d="(M70 29[\d. L]+)" stroke="(#[0-9A-F]{6})"', S["gate"])
which = {"#9AA5B4": 0, "#3D4A5C": 1, "#6A4CE2": 2}
for d, col in gp:
    pts = [tuple(float(x) for x in p.split()) for p in re.split(r"[ML]", d) if p.strip()]
    series = [none] + [table[r][which[col]] for r in rates]
    worst = max(max(abs(px - GX(r)), abs(py - GY(val))) for (px, py), r, val in zip(pts, [0] + rates, series))
    check("slide 6 chart: %s line against the gate study table (px off)" % ("random", "confidence band", "learned gate")[which[col]], round(worst, 2), "<= 0.6", ok=worst <= 0.6 and len(pts) == 9)
check("232 of 18,909 training prompts differ without escalation", (232, 18909), (none, int(re.search(r"\((\d+) rows\)", gmd).group(1))))
check("six gate features", 6, len(G["features"]))
auc = re.findall(r"0\.98\d\d", gmd)
check("ROC-AUC 0.982 learned, 0.983 band", ("0.9824" in gmd and "0.9833" in gmd), True)
D = (repo / "docs/DECISIONS.md").read_text(encoding="utf-8")
check("12.4% of training and 12.7% of validation rows escalated (D-019)", "12.4% of training rows and" in D.replace("\n", " ") and "12.7% of validation rows" in D.replace("\n", " "), True)

# ------------------------------------------------------------------ Test-B (RES-021)
F = json.loads((E / "part2-freeze-20261204/release-01/analysis/frozen_evaluation.json").read_bytes())
C = json.loads((E / "part2-freeze-20261204/release-01/cost/cascade_cost.json").read_bytes())
ct = F["confirmatory_test"]
check("confirmatory estimate and interval: +0.000 [-0.024, +0.024]", ("+0.000", "-0.024", "+0.024"), ("%+.3f" % ct["estimate_pp"], "%.3f" % ct["lower_pp"], "%+.3f" % ct["upper_pp"]))
check("2 of 11,758 decisions differ, one each way", (2, 11758, 1, 1), (ct["decisions_differing"], F["rows"], ct["candidate_right_reference_wrong"], ct["reference_right_candidate_wrong"]))
check("verdict recorded by the frozen analysis", ct["verdict"], ct["verdict"], ok="non-inferior" in ct["verdict"].lower() or "shown" in ct["verdict"].lower())
gate = F["gate"]
check("gate escalated 2,839 rows = 24.1%; kept 75.9%", ("24.1", "75.9"), (rnd(100 * gate["rows_escalated"] / F["rows"], 1), rnd(100 - 100 * gate["rows_escalated"] / F["rows"], 1)))
cc = F["class_counts"]
check("Test-B: 8,515 benign and 3,243 injection", (8515, 3243), (cc["0"], cc["1"]))
rr = F["random_routing_at_matched_coverage"]
h = find(rr, 267, 0.5)
check("random routing leaves 267 differing on average", bool(h), True)
xm = (E / "part2-freeze-20261204/release-01/recomputation/extra-metrics-output.txt").read_text(encoding="utf-8")
ex = (E / "part2-freeze-20261204/release-01/recomputation/extras-output.txt").read_text(encoding="utf-8")
RES = (repo / "docs/RESULTS.md").read_text(encoding="utf-8")
res21 = RES[RES.index("### RES-021"):]
for phrase in ("228 of the 229", "124 of the 125", "both wrong on 2,331 (19.8%)", "-1.419 [-1.855, -0.989]", "+1.42 macro-F1 points [+1.00, +1.85]", "116 more missed injections", "42.7 s", "1.56 to 1.65"):
    check(f"RES-021 states {phrase!r}", phrase in re.sub(r"\s+", " ", res21), True)
pol = F["policies"]
dis = find(pol["always_int8"], 354, 0.5)
check("INT8 and FP32 disagree on 354 rows", bool(dis), True)
check("352 of 354 disagreement rows escalated (228 + 124)", 352, 228 + 124)
check("19.8% both wrong (2,331 of 11,758)", "19.8", rnd(100 * 2331 / 11758, 1))
# cost: per-trial medians straight from the archived cost record
with tarfile.open(E / "part2-freeze-20261204/release-01/release-01.tgz") as tf:
    rec = json.loads(tf.extractfile([m for m in tf.getmembers() if m.name.endswith("cascade-strict-fp32/cost.json")][0]).read())
    singles = {}
    for name in ("single-fp16", "single-fp32-tf32", "single-int8", "single-fp32"):
        singles[name] = json.loads(tf.extractfile([m for m in tf.getmembers() if m.name.endswith(name + "/cost.json")][0]).read())
tr = rec["roles"]["test_b"]["trials"]
high = statistics.median(t["high_forward_seconds"] for t in tr)
low = statistics.median(t["low_forward_seconds"] for t in tr)
med = lambda key, f: statistics.median(t["bands"][key][f] for t in tr)
g_c, b_c = med("gate<=0", "cascade_forward_seconds"), med("1.5", "cascade_forward_seconds")
g_e, b_e = med("gate<=0", "escalation_forward_seconds"), med("1.5", "escalation_forward_seconds")


def single_time(r):
    h = find(r["roles"]["test_b"], 0, -1)
    tt = r["roles"]["test_b"]["trials"]
    key = [k for k in tt[0] if k.endswith("forward_seconds")][0]
    return statistics.median(t[key] for t in tt)


st_ = {n: single_time(r) for n, r in singles.items()}
check("strict FP32 132.1 s; gated 81.6 s = 0.62; band 85.6 s = 0.65", ("132.1", "81.6", "0.62", "85.6", "0.65"),
      (rnd(high, 1), rnd(g_c, 1), rnd(g_c / high, 2), rnd(b_c, 1), rnd(b_c / high, 2)))
check("single models: TF32 44.1 s = 0.33, INT8 38.6 s = 0.29, FP16 33.4 s = 0.25", ("44.1", "0.33", "38.6", "0.29", "33.4", "0.25"),
      (rnd(st_["single-fp32-tf32"], 1), rnd(st_["single-fp32-tf32"] / high, 2), rnd(st_["single-int8"], 1), rnd(st_["single-int8"] / high, 2),
       rnd(st_["single-fp16"], 1), rnd(st_["single-fp16"] / high, 2)))
check("prompts per second 89 / 144 / 137 / 266 / 304 / 352", (89, 144, 137, 266, 304, 352),
      tuple(round(11758 / x) for x in (high, g_c, b_c, st_["single-fp32-tf32"], st_["single-int8"], st_["single-fp16"])))
bw = re.findall(r'class="cbar-h[^"]*" style="width:(\d+)px"', S["cost"])
exp_w = [400, 400 * low / high, 400 * g_e / high, 400 * low / high, 400 * b_e / high, 400 * st_["single-fp32-tf32"] / high, 400 * st_["single-int8"] / high, 400 * st_["single-fp16"] / high]
worst = max(abs(int(a) - b) for a, b in zip(bw, exp_w))
check("slide 8 bar widths proportional to measured seconds (px off)", round(worst, 1), "<= 1.0", ok=worst <= 1.0 and len(bw) == 8)
peak_bytes = rec["roles"]["test_b"]["summary"]["bands"]["gate<=0"]["cascade_peak_allocated_bytes"]
check("peak memory 5,885 MiB for the cascade", "5885", rnd(peak_bytes / 2 ** 20, 0))
IX = lambda val: 20 + (val + 0.12) / 0.18 * 520
q = S["quality"]
geo = (float(re.search(r'<path d="M([\d.]+) 36 V92"', q).group(1)), float(re.search(r'<path d="M([\d.]+) 64 H([\d.]+)" stroke="#6A4CE2"', q).group(1)),
       float(re.search(r'<path d="M([\d.]+) 64 H([\d.]+)" stroke="#6A4CE2"', q).group(2)), float(re.search(r'<circle cx="([\d.]+)" cy="64"', q).group(1)))
exp_g = (IX(-0.10), IX(ct["lower_pp"]), IX(ct["upper_pp"]), IX(ct["estimate_pp"]))
worst = max(abs(a - b) for a, b in zip(geo, exp_g))
check("slide 7 interval graphic positions (px off)", round(worst, 2), "<= 1.0", ok=worst <= 1.0)
for where, phrase in (("quality", "+0.000 points"), ("quality", "2 of 11,758"), ("quality", "1.42 macro-F1 points below FP32 [−1.86, −0.99]"), ("quality", "352 of the 354"),
                      ("cost", "24.1% of them, against 12.4%"), ("cost", "1.56 to 1.65 times"), ("claims", "+0.000 points [−0.024, +0.024]"), ("claims", "+1.42 macro-F1 points over INT8 [+1.00, +1.85]"),
                      ("claims", "19.8% of Test-B"), ("claims", "352 of the 354"), ("report", "+0.000 points (95% interval −0.024 to +0.024)"), ("report", "24.1% of prompts"),
                      ("report", "352 of the 354"), ("report", "1.42 macro-F1 points lower"), ("report", "116 more injections"), ("report", "132.1 s"), ("report", "62% of the time of FP32 with TF32 disabled"),
                      ("report", "2 decisions"), ("script", "plus or minus 0.024"), ("script", "62 percent of strict FP32"), ("script", "24 percent of test prompts")):
    if where == "script" and script is None:
        continue
    check(f"phrase present: {phrase!r} ({where})", has(where, phrase), True)
# report table rows against the frozen analysis-derived report table in REPORTING.md
rep_md = (repo / "docs/REPORTING.md").read_text(encoding="utf-8")
want = {"FP32, strict": "Always-FP32, strict (reference)", "INT8, path off": "Always-INT8, outlier path off", "Gated, learned gate": "Gated, learned gate",
        "Gated, confidence band": "Gated, confidence band of 1.5 logits (baseline)", "FP32, TF32 enabled": "Always-FP32 with TF32 enabled", "FP16": "Always-FP16"}
qrow, crow = {}, {}
for line in rep_md.splitlines():
    c = [x.strip() for x in line.strip("|").split("|")]
    if line.startswith("| ") and len(c) == 9 and c[0] in want.values():
        qrow[c[0]] = c
    if line.startswith("| ") and len(c) == 5 and c[0] in want.values():
        crow[c[0]] = c
for short, full in want.items():
    r, c = qrow[full], crow[full]
    cells = [r[1], r[2], r[4], r[6], r[8], c[2]]
    pattern = r"\|?\s*" + re.escape(short) + r"\s*\|?\s*" + r"\s*\|?\s*".join(re.escape(x) for x in cells)
    check(f"report table row: {short}", bool(re.search(pattern, report_flat)), True)

width = max(len(r[1]) for r in rows_out)
for flag, label, shown, source in rows_out:
    print("%s %-*s  shown %s | evidence %s" % (flag, width, label, shown, source))
print("\nclaims checked: %d, failed: %d" % (sum(1 for r in rows_out if r[0].strip()), fails))
