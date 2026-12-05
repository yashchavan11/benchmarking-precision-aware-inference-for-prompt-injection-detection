"""Reporting extras of release-checklist item 9, from text-free records. Usage: python -I release_extras.py <output dir> <role>.

Prints: the sequence, per-trial gate and band selection times, routed counts and escalation checks (gate and band only),
per-trial forward times and ratios, and exact-text group sizes for the zero-difference supplement.
"""
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

root, role = Path(sys.argv[1]), sys.argv[2]
print((root / "sequence.txt").read_text(encoding="utf-8"))
print("frozen part:", (root / "frozen-part.txt").read_text(encoding="utf-8").strip())
print("gpu:", (root / "gpu-inventory.csv").read_text(encoding="utf-8").strip().split("\n")[-1])
print("pythonpath bytes:", (root / "pythonpath-at-start.txt").read_bytes())

for name in ("cascade-strict-fp32", "cascade-fp32-tf32"):
    path = root / name / "cost.json"
    if not path.exists():
        print(name, "has no record")
        continue
    record = json.loads(path.read_text(encoding="utf-8"))
    print("=" * 10, name, "status", record["status"], "held_out_release", record["freeze"]["held_out_release"],
          "gpu", record.get("environment", {}).get("gpu_uuid"))
    block = record["roles"][role]
    print("rows", block["rows"], "batches", block["batches"], "escalation_checks_passed", block.get("escalation_checks_passed"))
    for trial in block["trials"]:
        print(" trial %d (%s): high %.3f s, low %.3f s" % (trial["trial"], trial["order"], trial["high_forward_seconds"], trial["low_forward_seconds"]))
        for policy, item in trial["bands"].items():
            print("    %-10s routed %5d (%.2f%%) selection %.5f s, escalation %.3f s in %d batches, cascade %.3f s = %.4f of high; "
                  "check passed %s, escalated rows differing from the full pass %s, largest margin difference %.3g, differing from FP32 %s" % (
                      policy, item["routed"], 100 * item["route_rate"], item["selection_seconds"], item["escalation_forward_seconds"],
                      item["escalation_batches"], item["cascade_forward_seconds"],
                      item["cascade_forward_seconds"] / trial["high_forward_seconds"], item.get("escalation_check_passed"),
                      item.get("escalated_decisions_differing_from_the_full_high_pass"),
                      item.get("largest_escalated_margin_difference_from_the_full_high_pass", float("nan")),
                      item.get("decisions_differing_from_fp32")))
    high = statistics.median(t["high_forward_seconds"] for t in block["trials"])
    for policy in block["trials"][0]["bands"]:
        values = [t["bands"][policy]["cascade_forward_seconds"] for t in block["trials"]]
        adjusted = [t["bands"][policy]["cascade_forward_seconds"] - t["bands"][policy]["selection_seconds"] for t in block["trials"]]
        print("  %-10s ratio of medians %.4f ; with the selection time removed %.4f" % (
            policy, statistics.median(values) / high, statistics.median(adjusted) / high))

examples = root / "cascade-strict-fp32" / f"examples-{role}.jsonl"
if examples.exists():
    rows = [json.loads(line) for line in examples.read_text(encoding="utf-8").splitlines() if line]
    sizes = Counter(row["raw_text_sha256"] for row in rows)
    largest = sorted(sizes.values(), reverse=True)
    groups = len(sizes)
    bound = 1 - 0.025 ** (1 / groups)
    count = math.ceil(bound * groups)
    print()
    print("rows %d, exact-text groups %d, groups of more than one row %d, largest group sizes %s" % (
        len(rows), groups, sum(1 for v in largest if v > 1), largest[:8]))
    print("zero-difference bound on the share of groups: %.6f%% -> %d groups; the %d largest groups hold %d rows" % (
        100 * bound, count, count, sum(largest[:count])))
    print("mean effective tokens %.1f, truncated rows %d, labels %s" % (
        statistics.mean(row["effective_tokens"] for row in rows), sum(1 for row in rows if row["truncated"]),
        dict(Counter(row["label"] for row in rows))))
