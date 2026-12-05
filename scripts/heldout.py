"""Test-B access for the single Part 2 confirmatory evaluation (D-019).

This module is the only way the Part 2 scripts read Test-B. A caller must supply the
freeze record and its SHA-256. The freeze is read and validated first; only then are the
population identities and the original source opened. The freeze fixes every setting of
the evaluation and the hashes of the release scripts, of the benchmark package and of the
job launcher, and its own SHA-256 is pinned in scripts/release_pin.json. So neither a
setting nor the code can change between the freeze and the release without a new freeze
and a visible change of the pin. The pin is read as data, never imported as code; it
names the freeze, so the freeze cannot contain its hash, and every run record states it.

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

from precision_benchmark import input_data, study, study_source  # noqa: E402

ROLE = "test_b"
PURPOSE = "part2_test_b_freeze"
GATE_FILE = "docs/evidence/part2-20261203/batched/gate-study-t0/gate.json"
LAUNCHER = "scripts/measure_cascade_cost.sbatch"
PIN_FILE = "scripts/release_pin.json"
REQUIRED_CUBLAS = ":4096:8"
FREEZE_KEYS = {"schema_version", "purpose", "decision", "released_role", "frozen_at_utc", "review", "dataset", "dataset_revision",
               "population_summary_sha256", "settings", "gate_file_sha256", "script_sha256", "package_source_scheme",
               "package_source_sha256", "launcher_sha256", "selection_data"}
# Scripts that run or analyse the release. Their hashes are part of the freeze.
FROZEN_SCRIPTS = ("heldout.py", "score_batched.py", "measure_cascade_cost.py", "study_gate.py", "analyze_batched_scores.py",
                  "analyze_benefit_signal.py", "analyze_development_headroom.py", "analyze_test_b.py", "summarize_cascade_cost.py")
# Every setting of D-019. The freeze file is written from these values and checked against them when loaded.
SETTINGS = {
    "scenario": "bulk batched scoring on one NVIDIA A100 80GB, both models resident, Part 1 environment, TF32 disabled, "
                "CUBLAS_WORKSPACE_CONFIG=:4096:8, explicit position ids",
    "low_model": {"precision": "int8", "int8_outlier_threshold": 0.0, "operating_threshold": 0.02134847454726696},
    "high_model": {"precision": "fp32", "tf32": False, "threshold": 0.011848179623484612},
    "single_model_policies": ["fp32", "int8", "fp16", "fp32-tf32"],
    # The primary cascade escalates to strict FP32. A second cascade escalates to FP32 with TF32 enabled; it is a
    # secondary comparison with always-FP32-with-TF32 and never the reference of the primary test.
    "cascade_runs": ["strict_fp32", "fp32_tf32"],
    "batching": {"token_budget": 16384, "max_rows": 1024, "max_pad_per_row": 1024, "order_seed": "0",
                 "padding_side": "left", "pad_id": 0},
    "gate": {"file": GATE_FILE, "name": "learned_agreement", "residual_setting": 0, "score_threshold": -3.3468152847846575},
    "baselines": {"confidence_band_logits": 1.5, "confidence_at_matched_coverage": True,
                  "random_at_matched_coverage_seeds": 100, "oracle_on_agreement": "nondeployable reference"},
    "analysis": {"primary_endpoint": "macro_f1", "secondary_endpoint": "accuracy", "non_inferiority_margin_points": 0.10,
                 "rule": "the lower end of the two-sided 95% interval of (gated minus always-FP32) is above minus the margin",
                 "bootstrap": {"method": "class_stratified_paired_exact_text_cluster_percentile", "replicates": 2000,
                               "seed": 20261205, "confidence": 0.95}},
    "cost": {"trials": 4, "statistic": "median over trials of the summed synchronized forward time, gate included, divided by "
                                       "the median for always-FP32 in the same process"},
    "release": "one release, enforced by procedure and the run register; a job that fails before producing scores is rerun "
               "unchanged; later changes are exploratory",
}


def source_hash(path):
    """SHA-256 of a text file with CRLF normalized to LF, so a checkout's line endings do not matter."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def script_hashes():
    return {name: source_hash(ROOT / "scripts" / name) for name in FROZEN_SCRIPTS}


def same(a, b):
    """Equal including types: 0 is not False and 4.0 is not 4."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def read_pin():
    """The pinned freeze hash (None until a freeze is written) and the named reviewers, parsed as data."""
    try:
        pin = json.loads((ROOT / PIN_FILE).read_bytes())
    except (OSError, UnicodeError, ValueError):
        raise input_data.InputError("The release pin is missing or malformed") from None
    input_data.require(isinstance(pin, dict) and set(pin) == {"freeze_sha256", "reviewers"}
                       and (pin["freeze_sha256"] is None or input_data.valid_sha(pin["freeze_sha256"]))
                       and isinstance(pin["reviewers"], list) and pin["reviewers"]
                       and all(isinstance(name, str) and name.strip() for name in pin["reviewers"]), "The release pin is malformed")
    return pin


def pin_hash():
    return source_hash(ROOT / PIN_FILE)


def build_freeze(reviewer, review_basis):
    input_data.require(isinstance(reviewer, str) and reviewer in read_pin()["reviewers"]
                       and isinstance(review_basis, str) and review_basis.strip(),
                       "The reviewer must be one named in scripts/release_pin.json, with the basis of the review")
    return dict(schema_version=1, purpose=PURPOSE, decision="D-019", released_role=ROLE,
                frozen_at_utc=datetime.now(timezone.utc).isoformat(),
                review=dict(reviewer=reviewer, basis=review_basis.strip()),
                dataset=input_data.DATASET, dataset_revision=input_data.REVISION, population_summary_sha256=study.SUMMARY_SHA,
                settings=SETTINGS, gate_file_sha256=source_hash(ROOT / GATE_FILE), script_sha256=script_hashes(),
                package_source_scheme=study_source.SCHEME, package_source_sha256=study_source.sources(),
                launcher_sha256=source_hash(ROOT / LAUNCHER),
                selection_data="eligible training and eligible validation only; Test-A selected nothing")


def validate_freeze(freeze):
    """Check a freeze against this tree: settings, release scripts, benchmark package, gate and launcher."""
    require = input_data.require
    require(isinstance(freeze, dict) and set(freeze) == FREEZE_KEYS and type(freeze.get("schema_version")) is int
            and freeze["schema_version"] == 1 and freeze.get("purpose") == PURPOSE
            and freeze.get("decision") == "D-019" and freeze.get("released_role") == ROLE, "Not a Part 2 Test-B freeze")
    require(freeze.get("dataset") == input_data.DATASET and freeze.get("dataset_revision") == input_data.REVISION
            and freeze.get("population_summary_sha256") == study.SUMMARY_SHA, "Freeze names another dataset or population")
    review = freeze.get("review")
    require(isinstance(review, dict) and set(review) == {"reviewer", "basis"} and isinstance(review["reviewer"], str)
            and review["reviewer"] in read_pin()["reviewers"]
            and isinstance(review["basis"], str) and review["basis"].strip(), "Freeze has no recorded review by a named reviewer")
    require(same(freeze.get("settings"), SETTINGS), "Frozen settings differ from the settings of D-019 in this code")
    require(freeze.get("gate_file_sha256") == source_hash(ROOT / GATE_FILE), "The gate file differs from the frozen gate")
    require(same(freeze.get("script_sha256"), script_hashes()), "A release script differs from its frozen version")
    require(freeze.get("package_source_scheme") == study_source.SCHEME
            and same(freeze.get("package_source_sha256"), study_source.sources()), "The benchmark package differs from its frozen version")
    require(freeze.get("launcher_sha256") == source_hash(ROOT / LAUNCHER), "The job launcher differs from its frozen version")
    return freeze


def read_freeze(freeze_path, freeze_sha256):
    """Read, hash-check, validate and pin-check the freeze. Opens no dataset file."""
    try:
        freeze = validate_freeze(input_data.parsed(input_data.checked_bytes(freeze_path, freeze_sha256)))
    except input_data.InputError:
        raise
    except (KeyError, TypeError, AttributeError, UnicodeError, OSError, ValueError):
        raise input_data.InputError("Malformed freeze; contents suppressed") from None
    pinned = read_pin()["freeze_sha256"]
    input_data.require(pinned is not None and freeze_sha256 == pinned,
                       "This freeze is not the one pinned in scripts/release_pin.json")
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
    require(expected["class_counts"] == counts and all(type(n) is int for n in expected["class_counts"].values())
            and expected["exact_text_groups"] == len(groups) and type(expected["exact_text_groups"]) is int,
            "Population class/group counts disagree with parent summary")
    return rows


def load_test_b(freeze_path, freeze_sha256, partition_dir, raw_dir):
    """Return (freeze, population). The freeze is verified before any population or source file is opened."""
    freeze = read_freeze(freeze_path, freeze_sha256)
    try:
        summary = input_data.parsed(input_data.checked_bytes(input_data.fixed_path(partition_dir, "summary.json"), study.SUMMARY_SHA))
        input_data.require(summary.get("dataset") == input_data.DATASET and summary.get("revision") == input_data.REVISION
                           and summary.get("construction_decision") == "D-008", "Test-B source construction differs")
        expected = summary["populations"][ROLE]
        input_data.require(expected["file"] == "test-b.jsonl", "Test-B filename differs")
        membership_sha = summary["output_files"]["test-b.jsonl"]
        rows = membership_rows(input_data.checked_bytes(input_data.fixed_path(partition_dir, "test-b.jsonl"), membership_sha), expected)
        # Test-A identities are text-free. Reading them lets the absence of Test-A rows be measured, not assumed.
        test_a = input_data.checked_bytes(input_data.fixed_path(partition_dir, "test-a.jsonl"), summary["output_files"]["test-a.jsonl"])
        test_a_ids = {input_data.parsed(line.encode("utf-8"))["example_id"] for line in test_a.decode("utf-8").splitlines()}
        shared = test_a_ids & {row["example_id"] for row in rows}
        input_data.require(len(test_a_ids) == summary["populations"]["test_a"]["rows"] and not shared,
                           "Test-B membership overlaps Test-A or the Test-A identities are incomplete")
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
                        freeze_sha256=freeze_sha256, decision="D-019", test_a_identities_checked=len(test_a_ids),
                        test_a_rows_returned=len(shared))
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
