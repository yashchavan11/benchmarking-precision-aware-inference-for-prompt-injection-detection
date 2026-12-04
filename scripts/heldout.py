"""Test-B access for the single Part 2 confirmatory evaluation (D-019).

This module is the only way the Part 2 scripts read Test-B. A caller must supply the
freeze record and its SHA-256. The freeze is read and validated first; only then are the
population identities and the original source opened. The freeze fixes every setting of
the evaluation and the hashes of the scripts that run it, so neither a setting nor the
code can change between the freeze and the release without a new, visibly different
freeze.

The original official test file holds Test-A and Test-B together. As in Part 1, it is
parsed without displaying or exporting anything, and only rows whose verified identities
are in the Test-B membership file are returned. No Test-A row is returned.

Writing the freeze (`python scripts/heldout.py --write-freeze ...`) reads no dataset file.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark import input_data, study  # noqa: E402

ROLE = "test_b"
PURPOSE = "part2_test_b_freeze"
GATE_FILE = "docs/evidence/part2-20261203/batched/gate-study-t0/gate.json"
# Scripts that run or analyse the release. Their hashes are part of the freeze.
FROZEN_SCRIPTS = ("heldout.py", "score_batched.py", "measure_cascade_cost.py", "study_gate.py", "analyze_batched_scores.py",
                  "analyze_benefit_signal.py", "analyze_development_headroom.py", "analyze_test_b.py", "summarize_cascade_cost.py")
# Every setting of D-019. The freeze file is written from these values and checked against them when loaded.
SETTINGS = {
    "scenario": "bulk batched scoring on one NVIDIA A100, both models resident, Part 1 environment, TF32 disabled, "
                "CUBLAS_WORKSPACE_CONFIG=:4096:8",
    "low_model": {"precision": "int8", "int8_outlier_threshold": 0.0, "operating_threshold": 0.02134847454726696},
    "high_model": {"precision": "fp32", "tf32": False, "threshold": 0.011848179623484612},
    "single_model_policies": ["fp32", "int8", "fp16", "fp32-tf32"],
    "batching": {"token_budget": 16384, "max_rows": 1024, "max_pad_per_row": 1024, "order_seed": "0",
                 "padding_side": "left", "pad_id": 0},
    "gate": {"file": GATE_FILE, "name": "learned_agreement", "residual_setting": 0, "score_threshold": -3.3468152847846575},
    "baselines": {"confidence_band_logits": 1.5, "confidence_at_matched_coverage": True,
                  "random_at_matched_coverage_seeds": 100, "oracle_on_agreement": "nondeployable reference"},
    "analysis": {"primary_endpoint": "macro_f1", "secondary_endpoint": "accuracy", "non_inferiority_margin_points": 0.10,
                 "rule": "the lower end of the two-sided 95% interval of (gated minus always-FP32) is above minus the margin",
                 "bootstrap": {"method": "class_stratified_paired_exact_text_cluster_percentile", "replicates": 2000,
                               "seed": 20261205, "confidence": 0.95}},
    "cost": {"trials": 4, "statistic": "median of the summed synchronized forward time, gate included, relative to "
                                       "always-FP32 in the same process"},
    "release": "one release; a job that fails before producing scores is rerun unchanged; later changes are exploratory",
}


def source_hash(path):
    """SHA-256 of a text file with CRLF normalized to LF, so a checkout's line endings do not matter."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def script_hashes():
    return {name: source_hash(ROOT / "scripts" / name) for name in FROZEN_SCRIPTS}


def build_freeze(reviewer, review_basis):
    input_data.require(isinstance(reviewer, str) and reviewer.strip() and isinstance(review_basis, str) and review_basis.strip(),
                       "A named reviewer and the basis of the review are required")
    return dict(schema_version=1, purpose=PURPOSE, decision="D-019", released_role=ROLE,
                frozen_at_utc=datetime.now(timezone.utc).isoformat(),
                review=dict(reviewer=reviewer.strip(), basis=review_basis.strip()),
                dataset=input_data.DATASET, dataset_revision=input_data.REVISION, population_summary_sha256=study.SUMMARY_SHA,
                settings=SETTINGS, gate_file_sha256=source_hash(ROOT / GATE_FILE), script_sha256=script_hashes(),
                selection_data="eligible training and eligible validation only; Test-A selected nothing")


def validate_freeze(freeze):
    require = input_data.require
    require(isinstance(freeze, dict) and freeze.get("schema_version") == 1 and freeze.get("purpose") == PURPOSE
            and freeze.get("decision") == "D-019" and freeze.get("released_role") == ROLE, "Not a Part 2 Test-B freeze")
    require(freeze.get("dataset") == input_data.DATASET and freeze.get("dataset_revision") == input_data.REVISION
            and freeze.get("population_summary_sha256") == study.SUMMARY_SHA, "Freeze names another dataset or population")
    review = freeze.get("review")
    require(isinstance(review, dict) and isinstance(review.get("reviewer"), str) and review["reviewer"].strip()
            and isinstance(review.get("basis"), str) and review["basis"].strip(), "Freeze has no recorded review")
    require(freeze.get("settings") == SETTINGS, "Frozen settings differ from the settings of D-019 in this code")
    require(freeze.get("gate_file_sha256") == source_hash(ROOT / GATE_FILE), "The gate file differs from the frozen gate")
    require(freeze.get("script_sha256") == script_hashes(), "A release script differs from its frozen version")
    return freeze


def membership_rows(raw, expected):
    """Verified text-free Test-B identities, in original source order. Mirrors the checks of the Part 1 loader."""
    require, integer, valid_sha = input_data.require, input_data.integer, input_data.valid_sha
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeError:
        raise input_data.InputError("Population identities must be UTF-8") from None
    require(len(lines) == expected["rows"], "Population does not contain the full expected row count")
    rows, ids, previous, groups = [], set(), -1, {}
    for line in lines:
        row = input_data.parsed(line.encode("utf-8"))
        require(set(row) == input_data.IDENTITY_FIELDS, "Population must contain only the approved text-free identity fields")
        require(row["data_role"] == ROLE and row["source_split"] == "test", "Population role or original source split is not Test-B")
        position = row["source_row"]
        require(integer(position) and position > previous, "Population positions must be unique and in original source order")
        require(row["example_id"] == f"{input_data.REVISION}:test:{position}", "Population ID disagrees with pinned original lineage")
        require(row["example_id"] not in ids, "Population contains a duplicate ID")
        require(type(row["label"]) is int and row["label"] in (0, 1), "Population label must be integer 0 or 1")
        require(valid_sha(row["raw_text_sha256"]) and integer(row["unicode_characters"]) and integer(row["utf8_bytes"])
                and row["unicode_characters"] <= row["utf8_bytes"], "Population hash or administrative lengths are invalid")
        key = row["raw_text_sha256"]
        require(key not in groups or groups[key] == row["label"], "Population has conflicting exact-group labels")
        groups[key] = row["label"]
        ids.add(row["example_id"])
        previous = position
        rows.append(row)
    ordered = [row["example_id"] for row in rows]
    require(input_data.id_hash(ordered) == expected["ordered_id_sha256"]
            and input_data.id_hash(sorted(ordered)) == expected["membership_sha256"], "Population ID hashes disagree with expected membership")
    counts = {str(label): sum(r["label"] == label for r in rows) for label in (0, 1)}
    require(expected["class_counts"] == counts and expected["exact_text_groups"] == len(groups),
            "Population class/group counts disagree with parent summary")
    return rows


def load_test_b(freeze_path, freeze_sha256, partition_dir, raw_dir):
    """Return (freeze, population). The freeze is verified before any population or source file is opened."""
    try:
        freeze = validate_freeze(input_data.parsed(input_data.checked_bytes(freeze_path, freeze_sha256)))
        summary = input_data.parsed(input_data.checked_bytes(input_data.fixed_path(partition_dir, "summary.json"), study.SUMMARY_SHA))
        input_data.require(summary.get("dataset") == input_data.DATASET and summary.get("revision") == input_data.REVISION
                           and summary.get("construction_decision") == "D-008", "Test-B source construction differs")
        expected = summary["populations"][ROLE]
        input_data.require(expected["file"] == "test-b.jsonl", "Test-B filename differs")
        membership_sha = summary["output_files"]["test-b.jsonl"]
        rows = membership_rows(input_data.checked_bytes(input_data.fixed_path(partition_dir, "test-b.jsonl"), membership_sha), expected)
        # The original JSON holds Test-A and Test-B. It is parsed without display or export, and only the verified
        # Test-B positions are turned into records.
        source = input_data.parsed(input_data.checked_bytes(input_data.fixed_path(raw_dir, "test.json"),
                                                            summary["original_source_sha256"]["test.json"]), False)
        input_data.require(isinstance(source, list) and len(source) == summary["original_splits"]["test"]["rows"],
                           "Official source count differs")
        records = input_data.source_records(rows, source)
        evidence = dict(data_role=ROLE, expected_rows=len(rows), validated_rows=len(records),
                        class_counts=expected["class_counts"], exact_text_groups=expected["exact_text_groups"],
                        membership_sha256=expected["membership_sha256"], ordered_id_sha256=expected["ordered_id_sha256"],
                        population_sha256=membership_sha, source_sha256=summary["original_source_sha256"]["test.json"],
                        freeze_sha256=freeze_sha256, decision="D-019", test_a_rows_returned=0)
        return freeze, input_data.LoadedDevelopment(tuple(records), tuple(rows), evidence)
    except input_data.InputError:
        raise
    except (KeyError, TypeError, AttributeError, UnicodeError, OSError, ValueError):
        raise input_data.InputError("Malformed freeze, population or source; contents suppressed") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-freeze", type=Path, required=True, help="new freeze file to write; reads no dataset file")
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--review-basis", required=True)
    args = parser.parse_args(argv)
    if args.write_freeze.exists():
        raise SystemExit("Freeze file already exists; a freeze is never overwritten")
    freeze = build_freeze(args.reviewer, args.review_basis)
    validate_freeze(freeze)
    args.write_freeze.parent.mkdir(parents=True, exist_ok=True)
    args.write_freeze.write_text(json.dumps(freeze, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"freeze": str(args.write_freeze), "sha256": hashlib.sha256(args.write_freeze.read_bytes()).hexdigest()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
