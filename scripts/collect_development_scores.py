"""Collect development scores for one precision treatment (Part 2, P2-A input).

Scores eligible training or eligible validation examples with the unchanged Part 1
runner at unpadded batch one, so the predictions are directly comparable with the Part 1
treatments. The guarded development loader refuses every held-out role, so Test-A and
Test-B cannot be scored by this command.

No classification threshold is applied here. Decisions are derived at analysis time from
the saved logits, which keeps one stale threshold from being baked into the predictions.
Each row also keeps the synchronized forward duration of that single request. Those are
descriptive single-pass timings, not a controlled profile.

Run one treatment per fresh process on a GPU node. Never run on a login node.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precision_benchmark import benchmark, input_data, native_evidence, preprocessing, study, study_source  # noqa: E402
from precision_benchmark import tokenizer_audit  # noqa: E402
from precision_benchmark.pilot_inference import (TorchRunner, canonical, digest, file_hash,  # noqa: E402
                                                 verify_checkpoint, write_json)

ROLES = ("eligible_training", "eligible_validation")
PRECISIONS = ("fp32", "fp16", "int8")
PURPOSE = "part2_development_scores"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(output, role, precision, run_id, assets, checkpoint, access, partitions, raw_dir,
        device="cuda:0", limit=None, allow_other_gpu=False, runner_factory=TorchRunner):
    require(role in ROLES, "Only eligible development roles can be scored; no source was opened")
    require(precision in PRECISIONS, "Unsupported precision")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", run_id) is not None, "Invalid run ID")
    require(limit is None or (type(limit) is int and limit > 0), "Invalid row limit")
    output = Path(output)
    require(not output.exists(), "Output must be new")
    population = input_data.load_development(role, access, study.ACCESS_SHA, partitions, raw_dir)
    docs, asset_hashes = tokenizer_audit.verify_assets(assets)
    checkpoint_evidence = verify_checkpoint(checkpoint, assets)
    checkpoint_stat = (Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns)
    package_sources = study_source.sources()
    output.mkdir(parents=True, exist_ok=False)
    job = dict(status="incomplete", purpose=PURPOSE, run_id=run_id, data_role=role, precision=precision,
               expected_rows=len(population.records), completed_rows=0, stage="tokenization",
               started_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "execution.json", job)
    try:
        tokenizer, runtime = tokenizer_audit.load_native(assets, docs["config.json"])
        native_evidence.check_tokenizer(runtime)
        prepared, examples, token_hash = benchmark.prepare(tokenizer, population)
        if limit is not None:
            prepared, examples = prepared[:limit], examples[:limit]
            job["expected_rows"] = len(prepared)
        (output / "examples.jsonl").write_bytes(b"".join(canonical(e) + b"\n" for e in examples))
        job["stage"] = "model_loading"
        write_json(output / "execution.json", job)
        runner = runner_factory(precision, Path(checkpoint).parent, device)
        environment, environment_id = runner.environment()
        native_evidence.check_environment(environment, environment_id)
        require(allow_other_gpu or any(part == "A100" or part.startswith("A100-") for part in environment["gpu_name"].split()),
                "Observed GPU is outside the A100 family used for Part 1")
        write_json(output / "environment.json", environment)
        synthetic = runner.synthetic_checks(tokenizer)
        write_json(output / "synthetic-checks.json", synthetic)
        native_evidence.check_native(precision, environment, environment_id, runner.precision_evidence(),
                                     synthetic, checkpoint_evidence, runtime)
        job["stage"] = "inference"
        write_json(output / "execution.json", job)
        with (output / "predictions.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
            for example_id, ids, mask in prepared:
                job["current_example_id"] = example_id
                result = runner.forward(ids, mask)
                benchmark.check_result(result)
                stream.write(canonical(dict(example_id=example_id, run_id=run_id, score=result["score"],
                                            logits=result["logits"], forward_seconds=result["forward_seconds"])).decode() + "\n")
                job["completed_rows"] += 1
                if job["completed_rows"] % 256 == 0:
                    stream.flush()
                    write_json(output / "execution.json", job)
                del result
        require(job["completed_rows"] == len(prepared), "Coverage incomplete")
        require(runner.environment()[1] == environment_id, "Environment changed during inference")
        require(study_source.sources() == package_sources, "Package source changed during inference")
        require(tokenizer_audit.verify_assets(assets)[1] == asset_hashes, "Tokenizer assets changed")
        require((Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns) == checkpoint_stat, "Checkpoint changed")
        evidence = runner.precision_evidence()
        native_evidence.check_native(precision, environment, environment_id, evidence, synthetic, checkpoint_evidence, runtime)
        write_json(output / "precision-evidence.json", evidence)
        manifest = dict(
            schema_version=1, purpose=PURPOSE, status="complete", run_id=run_id, precision=precision, data_role=role,
            limited_to_first_rows=limit, expected_rows=len(prepared), observed_rows=job["completed_rows"],
            threshold_applied=None, score_semantics="p_injection", batch_size=1,
            model_revision=tokenizer_audit.REVISION, tokenizer_revision=tokenizer_audit.REVISION,
            dataset_revision=input_data.REVISION, preprocessing=preprocessing.PREPROCESSING_OPTIONS,
            preprocessing_id="sha256:" + digest(canonical(preprocessing.PREPROCESSING_OPTIONS)),
            token_schedule_sha256=None if limit is not None else token_hash,
            environment_id=environment_id, execution_characteristics=study.execution_characteristics(environment),
            package_source_scheme=study_source.SCHEME, package_source_sha256=package_sources,
            script_sha256=file_hash(__file__), source_commit=os.environ.get("PAI_SOURCE_COMMIT"),
            checkpoint=checkpoint_evidence, tokenizer_runtime=runtime, input_evidence=population.evidence,
            examples={"path": "examples.jsonl", "sha256": file_hash(output / "examples.jsonl")},
            predictions={"path": "predictions.jsonl", "sha256": file_hash(output / "predictions.jsonl")},
            artifact_sha256={name: file_hash(output / name) for name in
                             ("environment.json", "synthetic-checks.json", "precision-evidence.json")},
            limitations=["Development data only; not a held-out result.",
                         "Unpadded batch one, identical to the Part 1 treatments.",
                         "forward_seconds are single-pass descriptive timings without per-shape warm-up."])
        job.pop("current_example_id", None)
        job.update(status="complete", stage="complete", completed_at_utc=datetime.now(timezone.utc).isoformat())
        write_json(output / "execution.json", job)
        write_json(output / "run.json", manifest)  # completion marker last
        return manifest
    except BaseException as error:
        job.update(status="incomplete", **native_evidence.failure(error))
        if type(error) is ValueError:
            job["failure_reason"] = str(error)
        write_json(output / "execution.json", job)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "assets", "checkpoint", "access", "partitions", "raw-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--precision", choices=PRECISIONS, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--limit", type=int, help="score only the first N rows (smoke test)")
    parser.add_argument("--allow-other-gpu", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run(args.output, args.role, args.precision, args.run_id, args.assets, args.checkpoint,
                     args.access, args.partitions, args.raw_dir, args.device, args.limit, args.allow_other_gpu)
    except Exception as error:
        print("Development scoring did not complete (%s). Inspect execution.json; partial outputs are preserved."
              % type(error).__name__, file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "role": result["data_role"], "precision": result["precision"],
                      "rows": result["observed_rows"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
