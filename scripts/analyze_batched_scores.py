"""Batched development scores: equivalence gates, INT8 outlier-threshold sweep, re-batching sensitivity
and the confidence-band cascade (Part 2, D-016).

Reads the output of scripts/score_batched.py and, for the gates, the batch-one development
scores of R-P2-A-20261203-02. Development data only; nothing here reads held-out data.

- Gates: batched FP32 and FP16 scores against the archived batch-one scores of the same rows.
- Sweep: each INT8 outlier threshold against batched FP32 on the same rows, at the frozen
  threshold and at a label-free matched operating point taken from that pass's own
  validation scores. Training figures are out of sample for every threshold.
- Re-batching: how much an INT8 score, an INT8 decision and a cascade decision change when
  only the batch companions change.
- Cascade: escalate rows whose INT8 margin lies within a band (in logits) of the INT8
  operating threshold; the escalated rows take the FP32 decision.

Cost figures are amortized single-pass forward times (batch time divided by rows) and are
descriptive. The time of the escalated rows is estimated from FP32's amortized per-row time
on the same rows, which ignores the smaller escalation batches; an integrated measurement
is a later step. Standard library only.
"""
import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import analyze_development_headroom as headroom  # noqa: E402

ROLES = ("eligible_validation", "eligible_training")
PURPOSE = "part2_batched_development_scores"
BANDS = (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)
PRIMARY = "pad1024-s0"


def load_pass(root, precision, role, label):
    folder = Path(root) / precision / role / label
    run = json.loads((folder / "run.json").read_bytes())
    if run.get("purpose") != PURPOSE or run.get("status") != "complete":
        raise ValueError(f"Incomplete or unexpected pass: {folder}")
    if run["data_role"] != role or run["precision"] != precision or role not in ROLES:
        raise ValueError(f"Manifest role or precision differs from the folder: {folder}")
    if run.get("limited_to_first_rows") is not None:
        raise ValueError(f"Row-limited smoke pass cannot be analysed: {folder}")
    for key in ("predictions", "batch_records"):
        if headroom.sha256_file(folder / run[key]["path"]) != run[key]["sha256"]:
            raise ValueError(f"{key} differ from the manifest: {folder}")
    examples = headroom.rows(Path(root) / precision / role / "examples.jsonl")
    predictions, batches = headroom.rows(folder / "predictions.jsonl"), headroom.rows(folder / "batches.jsonl")
    if [e["example_id"] for e in examples] != [p["example_id"] for p in predictions] or len(examples) != run["observed_rows"]:
        raise ValueError(f"Coverage or order mismatch: {folder}")
    if any(e["data_role"] != role for e in examples) or any(p["run_id"] != run["run_id"] for p in predictions):
        raise ValueError(f"Rows carry another role or run: {folder}")
    per_row = {b["batch"]: b["forward_seconds"] / b["rows"] for b in batches}
    return dict(run=run, precision=precision, label=label, ids=[e["example_id"] for e in examples],
                labels=[e["label"] for e in examples], tokens=[e["effective_tokens"] for e in examples],
                scores=[p["score"] for p in predictions], margins=[p["logits"][1] - p["logits"][0] for p in predictions],
                seconds=[per_row[p["batch"]] for p in predictions])


def passes_available(root, precision, role):
    folder = Path(root) / precision / role
    return sorted(p.name for p in folder.iterdir() if (p / "run.json").exists()) if folder.exists() else []


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def compare_scores(new, reference, threshold):
    """Largest margin difference and decision changes between two scorings of the same rows."""
    if new["ids"] != reference["ids"]:
        raise ValueError("Scorings do not cover the same rows in the same order")
    diffs = [abs(a - b) for a, b in zip(new["margins"], reference["margins"])]
    return dict(rows=len(diffs), max_abs_margin_difference=max(diffs), median_abs_margin_difference=statistics.median(diffs),
                p99_abs_margin_difference=percentile(diffs, 0.99),
                decisions_differing=sum(int(a >= threshold) != int(b >= threshold) for a, b in zip(new["scores"], reference["scores"])))


def band_cascade(labels, low_margins, low_pred, high_pred, center_logit, widths=BANDS):
    """Escalate rows whose low-precision margin is within `width` logits of the low model's operating threshold."""
    n, out = len(labels), []
    for width in widths:
        routed = [abs(m - center_logit) <= width for m in low_margins]
        final = [h if r else l for l, h, r in zip(low_pred, high_pred, routed)]
        q = headroom.quality(labels, final)
        out.append(dict(
            band_logits=width, routed=sum(routed), route_rate=sum(routed) / n, accuracy=q["accuracy"], macro_f1=q["macro_f1"],
            decisions_differing_from_high=sum(a != b for a, b in zip(final, high_pred)),
            agreement_with_high=sum(a == b for a, b in zip(final, high_pred)) / n,
            helpful=sum(1 for r, l, h, y in zip(routed, low_pred, high_pred, labels) if r and l != y and h == y),
            harmful=sum(1 for r, l, h, y in zip(routed, low_pred, high_pred, labels) if r and l == y and h != y)))
    return out


def rebatching(margin_lists, center_logit, high_pred=None, widths=BANDS):
    """Change of margins, low decisions and cascade decisions when only the batch companions change."""
    spread = [max(column) - min(column) for column in zip(*margin_lists)]
    low = [[int(m >= center_logit) for m in margins] for margins in margin_lists]
    unstable = sum(1 for column in zip(*low) if len(set(column)) > 1)
    result = dict(compositions=len(margin_lists), rows=len(spread),
                  margin_spread_logits=dict(median=statistics.median(spread), p95=percentile(spread, 0.95),
                                            p99=percentile(spread, 0.99), maximum=max(spread)),
                  rows_with_changing_low_decision=unstable, share_with_changing_low_decision=unstable / len(spread))
    if high_pred is not None:
        result["cascade"] = []
        for width in widths:
            finals = [[h if abs(m - center_logit) <= width else l for m, l, h in zip(margins, preds, high_pred)]
                      for margins, preds in zip(margin_lists, low)]
            changing = sum(1 for column in zip(*finals) if len(set(column)) > 1)
            differing = [sum(a != b for a, b in zip(final, high_pred)) for final in finals]
            result["cascade"].append(dict(band_logits=width, rows_with_changing_final_decision=changing,
                                          decisions_differing_from_high_min=min(differing),
                                          decisions_differing_from_high_max=max(differing)))
    return result


def analyze(batched_root, batch_one_root):
    frozen, _ = headroom.frozen_threshold()
    logit_frozen = headroom.logit(frozen)
    result = dict(schema_version=1, purpose="part2_batched_score_analysis", frozen_threshold=frozen,
                  scope="Eligible validation and eligible training only. No held-out data.", gates={}, passes={},
                  int8_thresholds={}, rebatching={}, cascade={})
    floats = {}
    for precision in ("fp32", "fp16"):
        for role in ROLES:
            reference = headroom.load_run(batch_one_root, role, precision) if batch_one_root else None
            for label in passes_available(batched_root, precision, role):
                item = load_pass(batched_root, precision, role, label)
                floats[precision, role, label] = item
                run = item["run"]
                result["passes"]["%s/%s/%s" % (precision, role, label)] = {k: run[k] for k in (
                    "batches", "rows_per_second", "padded_token_share", "median_rows_per_batch", "total_forward_seconds")}
                if reference is not None:
                    result["gates"]["%s/%s/%s vs batch one" % (precision, role, label)] = compare_scores(item, reference, frozen)
            base = floats.get((precision, role, "tnone-" + PRIMARY))
            for label in passes_available(batched_root, precision, role):
                if base is not None and label != "tnone-" + PRIMARY:
                    result["gates"]["%s/%s/%s vs %s" % (precision, role, label, "tnone-" + PRIMARY)] = compare_scores(
                        floats[precision, role, label], base, frozen)
    for role in ROLES:
        fp32 = floats.get(("fp32", role, "tnone-" + PRIMARY))
        if fp32 is None:
            continue
        fp16 = floats.get(("fp16", role, "tnone-" + PRIMARY))
        labels, tokens = fp32["labels"], fp32["tokens"]
        high_pred = [int(s >= frozen) for s in fp32["scores"]]
        validation_fp32 = floats.get(("fp32", "eligible_validation", "tnone-" + PRIMARY))
        target = sum(s >= frozen for s in validation_fp32["scores"]) if validation_fp32 else None
        table, groups = {}, {}
        for label in passes_available(batched_root, "int8", role):
            item = load_pass(batched_root, "int8", role, label)
            run = item["run"]
            if item["ids"] != fp32["ids"]:
                raise ValueError("INT8 and FP32 passes do not cover the same rows")
            result["passes"]["int8/%s/%s" % (role, label)] = {k: run[k] for k in (
                "batches", "rows_per_second", "padded_token_share", "median_rows_per_batch", "total_forward_seconds",
                "outlier_layers_on_middle_batch", "int8_outlier_threshold")}
            validation = load_pass(batched_root, "int8", "eligible_validation", label) \
                if label in passes_available(batched_root, "int8", "eligible_validation") else None
            matched, matched_count = (headroom.threshold_matching_positive_count(validation["scores"], target)
                                      if validation is not None and target is not None else (None, None))
            entry = dict(int8_outlier_threshold=run["int8_outlier_threshold"], batching=run["batching"],
                         outlier_layers_on_middle_batch=run["outlier_layers_on_middle_batch"],
                         rows_per_second=run["rows_per_second"],
                         time_relative_to_fp32=run["total_forward_seconds"] / fp32["run"]["total_forward_seconds"],
                         time_relative_to_fp16=None if fp16 is None else run["total_forward_seconds"] / fp16["run"]["total_forward_seconds"],
                         matched_threshold=matched, matched_validation_positives=matched_count, operating_points={})
            for name, value in (("frozen_threshold", frozen), ("matched_operating_point", matched)):
                if value is None:
                    continue
                low_pred = [int(s >= value) for s in item["scores"]]
                pair = headroom.pair_analysis(labels, tokens, item, fp32, low_pred, high_pred, headroom.logit(value))
                quality = headroom.quality(labels, low_pred, item["scores"])
                entry["operating_points"][name] = dict(
                    int8_threshold=value, int8=quality, decisions_differing_from_fp32=pair["disagreements"],
                    fp32_right_int8_wrong=pair["recoverable_low_wrong_high_right"],
                    int8_right_fp32_wrong=pair["harmful_low_right_high_wrong"],
                    fp32_minus_int8_accuracy_pp=pair["net_accuracy_change_if_always_escalated_pp"],
                    mcnemar_exact_p=pair["accuracy_difference_mcnemar_exact_p"], oracle_accuracy=pair["oracle"]["accuracy"],
                    largest_margin_distance_of_a_changed_decision=pair["disagreement_low_margin_distance"]["maximum"],
                    band_cascade=[dict(step, estimated_time_relative_to_fp32=(
                        run["total_forward_seconds"] + sum(s for s, m in zip(fp32["seconds"], item["margins"])
                                                           if abs(m - headroom.logit(value)) <= step["band_logits"]))
                        / fp32["run"]["total_forward_seconds"])
                        for step in band_cascade(labels, item["margins"], low_pred, high_pred, headroom.logit(value))])
            table[label] = entry
            key = (run["int8_outlier_threshold"], run["batching"]["max_pad_per_row"])
            groups.setdefault(key, []).append((label, item, matched))
        result["int8_thresholds"][role] = dict(
            fp32=headroom.quality(labels, high_pred, fp32["scores"]),
            fp16=None if fp16 is None else headroom.quality(labels, [int(s >= frozen) for s in fp16["scores"]], fp16["scores"]),
            fp16_time_relative_to_fp32=None if fp16 is None else fp16["run"]["total_forward_seconds"] / fp32["run"]["total_forward_seconds"],
            fp16_decisions_differing_from_fp32=None if fp16 is None else sum(
                int(a >= frozen) != int(b >= frozen) for a, b in zip(fp16["scores"], fp32["scores"])),
            passes=table)
        for (threshold, max_pad), members in sorted(groups.items()):
            if len(members) < 2:
                continue
            members.sort()
            center = headroom.logit(members[0][2]) if members[0][2] is not None else logit_frozen
            name = "%s/int8 threshold %g, max pad %d" % (role, threshold, max_pad)
            result["rebatching"][name] = dict(
                passes=[m[0] for m in members],
                at_frozen_threshold=rebatching([m[1]["margins"] for m in members], logit_frozen, high_pred),
                at_matched_operating_point=rebatching([m[1]["margins"] for m in members], center, high_pred))
    return result


def markdown(result):
    out = ["# Batched development scores (Part 2, D-016)", "", result["scope"], "",
           "## Gates: batched scores against other scorings of the same rows", "",
           "| Comparison | Rows | Largest margin difference (logits) | 99th percentile | Decisions differing at the frozen threshold |",
           "|---|---:|---:|---:|---:|"]
    for name, gate in result["gates"].items():
        out.append("| %s | %d | %.6f | %.6f | %d |" % (name, gate["rows"], gate["max_abs_margin_difference"],
                                                     gate["p99_abs_margin_difference"], gate["decisions_differing"]))
    out += ["", "## Passes", "", "| Pass | Batches | Median rows per batch | Padding share | Rows per second |", "|---|---:|---:|---:|---:|"]
    for name, item in result["passes"].items():
        out.append("| %s | %d | %.1f | %.1f%% | %.0f |" % (name, item["batches"], item["median_rows_per_batch"],
                                                          100 * item["padded_token_share"], item["rows_per_second"]))
    for role, block in result["int8_thresholds"].items():
        fp32, fp16 = block["fp32"], block["fp16"]
        out += ["", "## INT8 outlier thresholds on %s" % role, "",
                "FP32 batched: accuracy %.4f, macro-F1 %.4f, ROC-AUC %.4f." % (fp32["accuracy"], fp32["macro_f1"], fp32["roc_auc"])]
        if fp16:
            out.append("FP16 batched: accuracy %.4f, macro-F1 %.4f, ROC-AUC %.4f; %d decisions differ from FP32; time %.2f of FP32." % (
                fp16["accuracy"], fp16["macro_f1"], fp16["roc_auc"], block["fp16_decisions_differing_from_fp32"],
                block["fp16_time_relative_to_fp32"]))
        for point, title in (("matched_operating_point", "matched operating point (label-free, from validation)"),
                             ("frozen_threshold", "frozen Part 1 threshold")):
            out += ["", "At the %s:" % title, "",
                    "| Pass | Outlier threshold | Layers with outliers | Time vs FP32 | Time vs FP16 | Accuracy | Macro-F1 | ROC-AUC "
                    "| Differ from FP32 | FP32 right / INT8 right | FP32 minus INT8 accuracy (points) | McNemar p |",
                    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for label, entry in block["passes"].items():
                op = entry["operating_points"].get(point)
                if not op:
                    continue
                layers = entry["outlier_layers_on_middle_batch"]
                out.append("| %s | %g | %s | %.2f | %s | %.4f | %.4f | %.4f | %d | %d / %d | %+.2f | %.3g |" % (
                    label, entry["int8_outlier_threshold"], "n/a" if not layers else "%d of %d" % (
                        layers["modules_with_outlier_columns"], layers["modules"]),
                    entry["time_relative_to_fp32"], "n/a" if entry["time_relative_to_fp16"] is None else "%.2f" % entry["time_relative_to_fp16"],
                    op["int8"]["accuracy"], op["int8"]["macro_f1"], op["int8"]["roc_auc"], op["decisions_differing_from_fp32"],
                    op["fp32_right_int8_wrong"], op["int8_right_fp32_wrong"], op["fp32_minus_int8_accuracy_pp"], op["mcnemar_exact_p"]))
        for label, entry in block["passes"].items():
            op = entry["operating_points"].get("matched_operating_point") or entry["operating_points"].get("frozen_threshold")
            if not op or not label.endswith(PRIMARY):
                continue
            out += ["", "Confidence-band cascade, %s first and FP32 on escalation (band around the INT8 operating threshold %.6f):" % (
                        label, op["int8_threshold"]), "",
                    "| Band (logits) | Route rate | Accuracy | Macro-F1 | Decisions differing from FP32 | Helpful / harmful | Estimated time vs FP32 |",
                    "|---:|---:|---:|---:|---:|---:|---:|"]
            for step in op["band_cascade"]:
                out.append("| %.2f | %.1f%% | %.4f | %.4f | %d | %d / %d | %.2f |" % (
                    step["band_logits"], 100 * step["route_rate"], step["accuracy"], step["macro_f1"],
                    step["decisions_differing_from_high"], step["helpful"], step["harmful"], step["estimated_time_relative_to_fp32"]))
    out += ["", "## Re-batching: the same rows with different batch companions", ""]
    for name, block in result["rebatching"].items():
        for point, title in (("at_matched_operating_point", "matched operating point"), ("at_frozen_threshold", "frozen threshold")):
            item = block[point]
            spread = item["margin_spread_logits"]
            out += ["%s, %d compositions, %s: margin spread median %.4f, 95th percentile %.4f, maximum %.4f logits; "
                    "%d of %d rows (%.2f%%) change their INT8 decision." % (
                        name, item["compositions"], title, spread["median"], spread["p95"], spread["maximum"],
                        item["rows_with_changing_low_decision"], item["rows"], 100 * item["share_with_changing_low_decision"]), ""]
            if "cascade" in item:
                out += ["| Band (logits) | Rows whose cascade decision changes | Decisions differing from FP32, least to most |", "|---:|---:|---:|"]
                out += ["| %.2f | %d | %d to %d |" % (c["band_logits"], c["rows_with_changing_final_decision"],
                                                     c["decisions_differing_from_high_min"], c["decisions_differing_from_high_max"])
                        for c in item["cascade"]]
                out.append("")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batched", type=Path, required=True, help="output directory of scripts/score_batched.sbatch")
    parser.add_argument("--batch-one", type=Path, help="directory holding the batch-one <role>-<precision> run folders")
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args(argv)
    result = analyze(args.batched, args.batch_one)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "batched_scores.json").write_text(json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n",
                                                     encoding="utf-8", newline="\n")
    (args.output / "batched_scores.md").write_text(markdown(result), encoding="utf-8", newline="\n")
    print(markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
