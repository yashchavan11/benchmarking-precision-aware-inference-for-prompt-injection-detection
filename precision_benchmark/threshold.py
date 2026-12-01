"""Select a common threshold from complete FP32 validation predictions only."""
import argparse
from fractions import Fraction
from pathlib import Path

from . import artifacts, input_data, study_source
from .evaluation import binary, probability
from .pilot_inference import write_json

RULE = {"objective": "macro_f1", "candidates": "unique_scores_plus_0_and_1",
        "tie_break": ["lower_fpr", "higher_threshold"], "positive": "score >= threshold"}


def select(labels, scores):
    """O(n log n) sweep; exact rational comparisons make ties deterministic."""
    labels, scores = list(labels), list(scores)
    artifacts.require(len(labels) == len(scores) and bool(labels), "Nonempty matched labels/scores required")
    for label in labels:
        binary(label)
    for score in scores:
        probability(score)
    positives, negatives = sum(labels), len(labels) - sum(labels)
    artifacts.require(positives > 0 and negatives > 0, "Threshold selection requires both classes")
    ordered = sorted(zip(scores, labels))
    tp, fp, tn, fn, index = positives, negatives, 0, 0, 0
    rows, best = [], None
    for threshold in sorted(set(scores) | {0.0, 1.0}):
        while index < len(ordered) and ordered[index][0] < threshold:
            if ordered[index][1]:
                tp -= 1
                fn += 1
            else:
                fp -= 1
                tn += 1
            index += 1
        f1 = (Fraction(2 * tp, 2 * tp + fp + fn) + Fraction(2 * tn, 2 * tn + fp + fn)) / 2
        fpr = Fraction(fp, negatives)
        row = dict(threshold=threshold, macro_f1=float(f1), fpr=float(fpr), tp=tp, fp=fp, tn=tn, fn=fn)
        rows.append(row)
        key = (f1, -fpr, threshold)
        if best is None or key > best[0]:
            best = (key, row)
    return {"rule": RULE, "threshold": best[1]["threshold"], "selected": best[1],
            "candidates": rows, "n": len(labels), "class_counts": {"0": negatives, "1": positives}}


def from_run(run_path, expected_sha256):
    run_path = Path(run_path)
    run = input_data.parsed(input_data.checked_bytes(run_path, expected_sha256))
    artifacts.require(run.get("data_role") == "eligible_validation" and run.get("precision") == "fp32"
                      and run.get("status") == "complete", "Only complete FP32 validation runs may select thresholds")
    artifacts.require(run.get("threshold_rule") == RULE, "Run must bind the predeclared selection rule")
    from .benchmark import validate_run
    validate_run(run_path, expected_sha256)
    examples = artifacts.read_rows(artifacts.checked_file(run_path.parent, run.get("examples"), {}))
    predictions = artifacts.read_rows(artifacts.checked_file(run_path.parent, run.get("predictions"), {}))
    provenance = {"run": expected_sha256, "examples": run["examples"]["sha256"],
                  "predictions": run["predictions"]["sha256"]}
    artifacts.require(set(examples) == set(predictions) and len(examples) == run.get("expected_rows") == run.get("observed_rows"),
                      "Validation run must cover every expected example")
    for key, row in examples.items():
        artifacts.require(row.get("data_role") == "eligible_validation" and row.get("source_split") == "validation"
                          and predictions[key].get("run_id") == run.get("run_id"), "Validation lineage/run mismatch")
    ids = sorted(examples)
    result = select([examples[k]["label"] for k in ids], [predictions[k]["score"] for k in ids])
    result.update(schema_version=1, data_role="eligible_validation", precision="fp32",
                  plan_sha256=run.get("plan_sha256"), population_id=run.get("population_id"),
                  source_sha256=provenance, run_sha256=expected_sha256,
                  selector_sha256=study_source.canonical_sha256(__file__), status="selected")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    result = from_run(args.run, args.run_sha256)
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "threshold.json", result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
