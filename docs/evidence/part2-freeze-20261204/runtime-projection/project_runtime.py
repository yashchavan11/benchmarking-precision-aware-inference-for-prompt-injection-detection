"""Projection of the Test-B release's run time from development records and the committed length histogram (V-068).

Usage: python -I project_runtime.py <repository root> <rehearsal-01 directory> <directory holding part-c-01>
The second argument is docs/evidence/part2-freeze-20261204/rehearsal-01/rehearsal-01.tgz extracted, the third is
docs/evidence/part2-20261203/cost/cascade-cost-02.tgz extracted. The output of the run of December 4 is output.txt.
Reads no held-out row file: the official-test lengths come from the committed aggregate histogram (Test-A and Test-B together).
A planning aid, not a measurement and not part of the frozen evaluation.
"""
import io
import json
import statistics
import sys
import tarfile
from datetime import datetime
from pathlib import Path

import numpy as np

repo, rehearsal, cost02 = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(repo))
from scripts import score_batched  # noqa: E402  (pure planner; no data is read by importing it)

BUDGET, MAX_ROWS = 16384, 1024


def plan_shapes(lengths):
    ids = ["r%d" % i for i in range(len(lengths))]
    plan = score_batched.plan_batches(list(lengths), ids, BUDGET, MAX_ROWS, 1024, "0")
    return [(len(batch), max(lengths[i] for i in batch)) for batch in plan]


def features(shapes):
    rows = np.array([r for r, _ in shapes], dtype=float)
    length = np.array([l for _, l in shapes], dtype=float)
    return np.stack([np.ones_like(rows), rows * length, rows * length * length], axis=1)


# ---- 1. per-batch timings of development training rows (batched archive)
archive = tarfile.open(repo / "docs/evidence/part2-20261203/batched/batched-scores-full-01.tgz")
members = {m.name: m for m in archive.getmembers()}


def read_jsonl(name):
    return [json.loads(line) for line in io.TextIOWrapper(archive.extractfile(members[name]), encoding="utf-8") if line.strip()]


first = read_jsonl("full-01/fp32/eligible_training/tnone-pad1024-s0/batches.jsonl")
print("batch record keys:", sorted(first[0]))
print("first batch:", json.dumps(first[0])[:400])
train_examples = read_jsonl("full-01/fp32/eligible_training/examples.jsonl")
val_examples = read_jsonl("full-01/fp32/eligible_validation/examples.jsonl")
train_lengths = [e["effective_tokens"] for e in train_examples]
val_lengths = [e["effective_tokens"] for e in val_examples]
print("training rows %d mean tokens %.1f ; validation rows %d mean tokens %.1f" % (
    len(train_lengths), statistics.mean(train_lengths), len(val_lengths), statistics.mean(val_lengths)))
names = sorted(n for n in members if n.endswith("batches.jsonl") and "eligible_training" in n)
print("training batch files:", [n.replace("full-01/", "").replace("/batches.jsonl", "") for n in names])


# ---- 2. fit a per-batch cost model on training batches, per precision
def fit(run):
    batches = read_jsonl("full-01/%s/batches.jsonl" % run)
    shapes = [(b["rows"], b["max_tokens"]) for b in batches]
    x, y = features(shapes), np.array([b["forward_seconds"] for b in batches])
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    pred = x @ coef
    return coef, float(y.sum()), float(pred.sum()), float(np.abs(pred - y).max()), len(batches), shapes


models = {}
for label, run in (("fp32", "fp32/eligible_training/tnone-pad1024-s0"), ("fp16", "fp16/eligible_training/tnone-pad1024-s0"),
                   ("int8", "int8/eligible_training/t0-pad1024-s0")):
    coef, total, fitted, worst, count, shapes = fit(run)
    models[label] = coef
    print("%s: %d training batches, measured %.2f s, fitted %.2f s, worst batch residual %.3f s, coef %s" % (
        label, count, total, fitted, worst, np.array2string(coef, precision=4)))
train_shapes = plan_shapes(train_lengths)
print("planner reproduces the archive's training plan:", train_shapes == shapes, len(train_shapes), "batches")


def predict(label, shapes):
    return float((features(shapes) @ models[label]).sum()) if shapes else 0.0


# check the model out of sample: validation full passes, and the recorded cost-run medians
val_shapes = plan_shapes(val_lengths)
for label, run in (("fp32", "fp32/eligible_validation/tnone-pad1024-s0"), ("fp16", "fp16/eligible_validation/tnone-pad1024-s0"),
                   ("int8", "int8/eligible_validation/t0-pad1024-s0")):
    measured = sum(b["forward_seconds"] for b in read_jsonl("full-01/%s/batches.jsonl" % run))
    print("validation %s: predicted %.2f s, measured in the batched job %.2f s" % (label, predict(label, val_shapes), measured))
dev = json.loads((cost02 / "part-c-01/cascade-gate-16384/cost.json").read_text(encoding="utf-8"))
for role, shapes_ in (("eligible_training", train_shapes), ("eligible_validation", val_shapes)):
    trials = dev["roles"][role]["trials"]
    high = statistics.median(t["high_forward_seconds"] for t in trials)
    low = statistics.median(t["low_forward_seconds"] for t in trials)
    print("%s cost run: always-high %.2f s (model %.2f), always-low %.2f s (model %.2f)" % (
        role, high, predict("fp32", shapes_), low, predict("int8", shapes_)))
    for policy, item in trials[0]["bands"].items():
        print("   policy %s: routed %d (%.1f%%), escalation forward %.2f s = %.3f of always-high, batches %d" % (
            policy, item["routed"], 100 * item["route_rate"], statistics.median(t["bands"][policy]["escalation_forward_seconds"] for t in trials),
            statistics.median(t["bands"][policy]["escalation_forward_seconds"] for t in trials) / high, item["escalation_batches"]))

# ---- 3. the rehearsal's untimed overhead, per process
print()
sequence = {}
for line in (rehearsal / "sequence.txt").read_text(encoding="utf-8").split("\n"):
    parts = line.split()
    if len(parts) >= 3:
        sequence.setdefault(parts[2], {})[parts[1]] = datetime.fromisoformat(parts[0].replace("Z", "+00:00"))
overhead = {}
for name, window in sequence.items():
    record = json.loads((rehearsal / name / "cost.json").read_text(encoding="utf-8"))
    started, completed = datetime.fromisoformat(record["started_at_utc"]), datetime.fromisoformat(record["completed_at_utc"])
    trials = record["roles"]["eligible_validation"]["trials"]
    if record["mode"] == "cascade":
        timed = sum(t["high_wall_seconds"] + t["low_wall_seconds"] + sum(b["escalation_wall_seconds"] + b["selection_seconds"] for b in t["bands"].values())
                    for t in trials)
    else:
        timed = sum(t["wall_seconds"] for t in trials)
    total = (window["end"] - window["start"]).total_seconds()
    before = (started - window["start"]).total_seconds()
    inside = (completed - started).total_seconds()
    overhead[name] = dict(total=total, before=before, inside_untimed=inside - timed, timed=timed, after=(window["end"] - completed).total_seconds())
    print("%-20s total %6.1f s | before record %6.1f | inside, untimed %6.1f | timed %6.1f | after %4.1f" % (
        name, total, before, inside - timed, timed, overhead[name]["after"]))

# ---- 4. a stand-in for Test-B built from the committed histogram of the whole official test split (aggregate; no row file is read)
audit = json.loads((repo / "docs/evidence/p1a-official-test-token-lengths-20261117.json").read_text(encoding="utf-8"))
official = sorted(min(int(length), 1024) for length, count in audit["original_token_length_histogram"].items() for _ in range(count))
print()
print("official test rows in the histogram: %d, mean tokens after the 1,024 cap %.1f, rows at the cap %d" % (
    len(official), statistics.mean(official), sum(1 for v in official if v == 1024)))
TF32_RATIO = 53.80 / 163.25   # FP32 with TF32 against strict FP32, training rows (RES-020)
GATE_SHARE, BAND_SHARE = 16.54 / 163.25, 18.36 / 163.25   # escalation pass against a full strict pass, training rows


def project(lengths, label, escalation_factor=1.0, cold=True):
    shapes = plan_shapes(lengths)
    fp32, fp16, int8 = predict("fp32", shapes), predict("fp16", shapes), predict("int8", shapes)
    tf32 = fp32 * TF32_RATIO
    escalation = (GATE_SHARE + BAND_SHARE) * escalation_factor
    extra = 30.0   # loading 23,516 source rows, membership checks, tokenizing 11,758 rows, writing rows: allowance per process
    base = {name: (item["before"] + item["inside_untimed"] + item["after"]) for name, item in overhead.items()}
    if not cold:
        base["cascade-strict-fp32"] = base["cascade-fp32-tf32"]
    wall = {
        "cascade-strict-fp32": base["cascade-strict-fp32"] + extra + (fp32 + int8) / 8 + 4 * (fp32 + int8 + escalation * fp32),
        "cascade-fp32-tf32": base["cascade-fp32-tf32"] + extra + (tf32 + int8) / 8 + 4 * (tf32 + int8 + escalation * tf32),
        "single-fp16": base["single-fp16"] + extra + fp16 / 8 + 4 * fp16,
        "single-fp32-tf32": base["single-fp32-tf32"] + extra + tf32 / 8 + 4 * tf32,
        "single-int8": base["single-int8"] + extra + int8 / 8 + 4 * int8,
        "single-fp32": base["single-fp32"] + extra + fp32 / 8 + 4 * fp32,
    }
    total = sum(wall.values())
    print("%-46s rows %5d batches %3d mean tokens %.1f | per pass: FP32 %.1f s, TF32 %.1f, INT8 %.1f, FP16 %.1f" % (
        label, len(lengths), len(shapes), statistics.mean(lengths), fp32, tf32, int8, fp16))
    running = 0.0
    for name, seconds in wall.items():
        running += seconds
        print("      %-20s %6.1f s  (%4.1f min), finished after %4.1f min" % (name, seconds, seconds / 60, running / 60))
    print("      TOTAL %.1f min of 60" % (total / 60))
    return total


project(official[0::2], "Test-B stand-in: every second row (even)")
project(official[1::2], "Test-B stand-in: every second row (odd)")
project(official[1::2], "same, escalation passes twice as costly", escalation_factor=2.0)
heavier = sorted(official[1::2])
shift = [min(1024, int(round(v * 1.10))) for v in heavier]
project(shift, "same, every row 10% longer and escalation x2", escalation_factor=2.0)
project(official[1::2], "same as odd, first process warm (not cold)", cold=False)
