"""Batched development scoring for the Part 2 batched cascade study (D-016).

Scores eligible validation and eligible training rows in batches with the unchanged
Part 1 treatments. The guarded development loader refuses every held-out role, so Test-A
and Test-B cannot be scored by this command. No classification threshold is applied.

Batching uses only token lengths and stable example ids:

- rows are ordered by token length, then by a hash of (order seed, example id);
- a batch is closed when adding the next row would exceed the token budget (longest row
  times row count), the row limit, or the allowed padding per row;
- shorter rows are padded on the LEFT, the attention mask hides the padding, and explicit
  position ids start at zero at each row's first real token, so the final position is
  always the row's last real token and is the one the score head reads.

A different order seed changes which rows share a batch but not the batch shapes, which
is what the re-batching sensitivity test needs. With padding disallowed the batches hold
rows of one exact length and use the equal-length path validated in RES-011.

For INT8 the LLM.int8 outlier threshold can be changed after loading (6.0 is the study
treatment; 0 disables the outlier path). Each (threshold, padding, seed) combination is a
"pass" with its own folder. Timings are single-pass and descriptive.

Run one precision per fresh process on a GPU node. Never run on a login node.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ROLES = ("eligible_validation", "eligible_training")
PRECISIONS = ("fp32", "fp16", "int8")
PURPOSE = "part2_batched_development_scores"
PAD_ID = 0  # filler only: masked for every real position
STUDY_INT8_THRESHOLD = 6.0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def plan_batches(lengths, ids, token_budget, max_rows, max_pad, order_seed):
    """Deterministic batches (lists of row indexes) from token lengths and stable ids only."""
    require(len(lengths) == len(ids) == len(set(ids)) > 0, "Batch planning needs unique ids for every row")
    require(token_budget >= max(lengths) and max_rows >= 1 and max_pad >= 0, "Invalid batching limits")
    order = sorted(range(len(lengths)),
                   key=lambda i: (lengths[i], hashlib.sha256(f"{order_seed}:{ids[i]}".encode("utf-8")).hexdigest()))
    batches, current = [], []
    for index in order:
        if current and (len(current) + 1 > max_rows or lengths[index] * (len(current) + 1) > token_budget
                        or lengths[index] - lengths[current[0]] > max_pad):
            batches.append(current)
            current = []
        current.append(index)
    batches.append(current)
    return batches


def pad_left(rows, pad_id=PAD_ID):
    """Left-pad token rows. Returns ids, attention mask, zero-based positions of the real tokens, and whether padded."""
    longest = max(len(row) for row in rows)
    ids = [[pad_id] * (longest - len(row)) + list(row) for row in rows]
    mask = [[0] * (longest - len(row)) + [1] * len(row) for row in rows]
    positions = [[0] * (longest - len(row)) + list(range(len(row))) for row in rows]
    return ids, mask, positions, any(len(row) != longest for row in rows)


def parse_pass(text):
    """'threshold:max_pad:seed', for example '6.0:1024:0' or 'none:0:0'."""
    match = re.fullmatch(r"(none|\d+(?:\.\d+)?):(\d+):([A-Za-z0-9]+)", text)
    require(match is not None, f"Invalid pass specification: {text}")
    threshold = None if match.group(1) == "none" else float(match.group(1))
    return dict(threshold=threshold, max_pad=int(match.group(2)), seed=match.group(3),
                label="t%s-pad%s-s%s" % (match.group(1), match.group(2), match.group(3)))


class BatchedModel:
    def __init__(self, runner):
        self.torch, self.model, self.device = runner.torch, runner.model, runner.device
        # Rotary position embeddings depend on relative position only, so a model that does not take explicit
        # positions is still mathematically invariant to left padding; explicit positions remove rounding differences.
        self.accepts_positions = "position_ids" in inspect.signature(self.model.model.forward).parameters
        # When set, each forward also keeps the final hidden state at the last position (the vector the score
        # head reads) as float32 on the host, inside the timed region, for gates that use representation features.
        self.keep_hidden, self.last_hidden = False, None

    def sync(self):
        self.torch.cuda.synchronize(self.device)

    def int8_modules(self):
        return [m for m in self.model.modules() if type(m).__name__ == "Linear8bitLt"]

    def set_int8_threshold(self, value):
        modules = self.int8_modules()
        for module in modules:
            module.state.threshold = float(value)
        return len(modules)

    def forward(self, rows):
        """Logits (float32, one pair per row) and the synchronized forward time for one batch."""
        torch = self.torch
        ids, mask, positions, padded = pad_left(rows)
        inputs = {"input_ids": torch.tensor(ids, dtype=torch.long, device=self.device),
                  "attention_mask": torch.tensor(mask, dtype=torch.long, device=self.device)}
        if padded and self.accepts_positions:
            inputs["position_ids"] = torch.tensor(positions, dtype=torch.long, device=self.device)
        self.sync()
        start = time.perf_counter()
        with torch.inference_mode(), torch.autocast(device_type="cuda", enabled=False):
            hidden = self.model.model(use_cache=False, return_dict=True, **inputs).last_hidden_state
            logits = self.model.score(hidden)[:, -1, :].to(torch.float32)
            if self.keep_hidden:
                self.last_hidden = hidden[:, -1, :].to(torch.float32).cpu()
        self.sync()
        seconds = time.perf_counter() - start
        require(tuple(logits.shape) == (len(rows), 2) and bool(torch.isfinite(logits).all().item()),
                "Batched forward returned unexpected or nonfinite logits")
        scores = torch.softmax(logits, dim=-1)[:, 1]
        return logits.tolist(), scores.tolist(), seconds


def outlier_layers(batched, rows):
    """How many quantized layers take the outlier path on one batch (counts only)."""
    from scripts import diagnose_latency as diag
    stats = diag.outlier_statistics(batched, lambda: batched.forward(rows)[0])
    return None if stats is None else {"modules": stats["modules"],
                                       "modules_with_outlier_columns": stats["modules_with_outlier_columns"]}


def score_pass(batched, prepared, spec, output, run_id, token_budget, max_rows, save_hidden=False):
    ids = [key for key, _, _ in prepared]
    tokens = [list(row) for _, row, _ in prepared]
    lengths = [len(row) for row in tokens]
    batches = plan_batches(lengths, ids, token_budget, max_rows, spec["max_pad"], spec["seed"])
    plan_hash = hashlib.sha256("".join(",".join(ids[i] for i in batch) + "\n" for batch in batches).encode("utf-8")).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    for batch in sorted({0, len(batches) // 2, len(batches) - 1}):  # untimed warm-up on three batch shapes
        batched.forward([tokens[i] for i in batches[batch]])
    middle = [tokens[i] for i in batches[len(batches) // 2]]
    outliers = outlier_layers(batched, middle) if spec["threshold"] is not None else None
    results, batch_rows, hidden_rows = [None] * len(ids), [], [None] * len(ids)
    batched.keep_hidden = save_hidden
    for number, batch in enumerate(batches):
        logits, scores, seconds = batched.forward([tokens[i] for i in batch])
        if save_hidden:
            for position, i in enumerate(batch):
                hidden_rows[i] = batched.last_hidden[position]
        sizes = [lengths[i] for i in batch]
        batch_rows.append(dict(batch=number, rows=len(batch), min_tokens=min(sizes), max_tokens=max(sizes),
                               real_tokens=sum(sizes), padded_tokens=max(sizes) * len(batch), forward_seconds=seconds))
        for position, i in enumerate(batch):
            results[i] = dict(example_id=ids[i], run_id=run_id, score=scores[position], logits=logits[position], batch=number)
    require(all(r is not None for r in results), "Coverage incomplete")
    dump = lambda rows: "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in rows)
    (output / "predictions.jsonl").write_text(dump(results), encoding="utf-8", newline="\n")
    (output / "batches.jsonl").write_text(dump(batch_rows), encoding="utf-8", newline="\n")
    batched.keep_hidden = False
    if save_hidden:  # one float16 row per example, in the order of predictions.jsonl
        import numpy
        numpy.save(output / "hidden.npy", batched.torch.stack(hidden_rows).numpy().astype(numpy.float16))
    total = sum(b["forward_seconds"] for b in batch_rows)
    return dict(batches=len(batches), batch_plan_sha256=plan_hash, total_forward_seconds=total,
                rows_per_second=len(ids) / total, median_rows_per_batch=statistics.median(b["rows"] for b in batch_rows),
                padded_token_share=1 - sum(b["real_tokens"] for b in batch_rows) / sum(b["padded_tokens"] for b in batch_rows),
                outlier_layers_on_middle_batch=outliers)


def run(args):
    from precision_benchmark import benchmark, input_data, native_evidence, preprocessing, study, study_source
    from precision_benchmark import tokenizer_audit
    from precision_benchmark.pilot_inference import TorchRunner, canonical, digest, file_hash, verify_checkpoint, write_json
    specs = [parse_pass(text) for text in args.passes]
    require(len({s["label"] for s in specs}) == len(specs), "Duplicate pass")
    require(all((s["threshold"] is None) == (args.precision != "int8") for s in specs),
            "INT8 passes need a threshold; FP32 and FP16 passes use 'none'")
    require(all(role in ROLES for role in args.roles), "Only eligible development roles can be scored")
    output = Path(args.output)
    require(not output.exists(), "Output must be new")
    docs, asset_hashes = tokenizer_audit.verify_assets(args.assets)
    checkpoint_evidence = verify_checkpoint(args.checkpoint, args.assets)
    package_sources = study_source.sources()
    output.mkdir(parents=True)
    job = dict(status="incomplete", purpose=PURPOSE, precision=args.precision, stage="tokenization", completed_passes=[],
               started_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / "execution.json", job)
    try:
        tokenizer, runtime = tokenizer_audit.load_native(args.assets, docs["config.json"])
        native_evidence.check_tokenizer(runtime)
        populations = {}
        for role in args.roles:
            population = input_data.load_development(role, args.access, study.ACCESS_SHA, args.partitions, args.raw_dir)
            prepared, examples, token_hash = benchmark.prepare(tokenizer, population)
            if args.limit:
                prepared, examples = prepared[:args.limit], examples[:args.limit]
            (output / role).mkdir()
            (output / role / "examples.jsonl").write_bytes(b"".join(canonical(e) + b"\n" for e in examples))
            populations[role] = (prepared, None if args.limit else token_hash, population.evidence)
        job["stage"] = "model_loading"
        write_json(output / "execution.json", job)
        runner = TorchRunner(args.precision, Path(args.checkpoint).parent, args.device)
        environment, environment_id = runner.environment()
        native_evidence.check_environment(environment, environment_id)
        require(any(part == "A100" or part.startswith("A100-") for part in environment["gpu_name"].split()),
                "Observed GPU is outside the A100 family used for Part 1")
        write_json(output / "environment.json", environment)
        synthetic = runner.synthetic_checks(tokenizer)
        evidence = runner.precision_evidence()
        native_evidence.check_native(args.precision, environment, environment_id, evidence, synthetic, checkpoint_evidence, runtime)
        write_json(output / "synthetic-checks.json", synthetic)
        write_json(output / "precision-evidence.json", evidence)
        batched = BatchedModel(runner)
        job["stage"] = "inference"
        for spec in specs:
            changed = batched.set_int8_threshold(spec["threshold"]) if spec["threshold"] is not None else 0
            for role in args.roles:
                prepared, token_hash, input_evidence = populations[role]
                run_id = "p2-batched-%s-%s-%s-%s" % (role, args.precision, spec["label"], os.environ.get("SLURM_JOB_ID", "local"))
                folder = output / role / spec["label"]
                job["current"] = run_id
                write_json(output / "execution.json", job)
                summary = score_pass(batched, prepared, spec, folder, run_id, args.token_budget, args.max_rows, args.save_hidden)
                manifest = dict(
                    schema_version=1, purpose=PURPOSE, status="complete", run_id=run_id, precision=args.precision,
                    data_role=role, int8_outlier_threshold=spec["threshold"], int8_modules_set=changed,
                    study_treatment=spec["threshold"] in (None, STUDY_INT8_THRESHOLD),
                    batching=dict(token_budget=args.token_budget, max_rows=args.max_rows, max_pad_per_row=spec["max_pad"],
                                  order_seed=spec["seed"], padding_side="left", pad_id=PAD_ID,
                                  position_ids="zero-based from each row's first real token when a batch is padded"
                                  if batched.accepts_positions else "model default (not accepted by the model's forward)",
                                  pooling="score head at the final position"),
                    limited_to_first_rows=args.limit or None, observed_rows=len(prepared), threshold_applied=None,
                    score_semantics="p_injection", token_schedule_sha256=token_hash,
                    model_revision=tokenizer_audit.REVISION, dataset_revision=input_data.REVISION,
                    preprocessing_id="sha256:" + digest(canonical(preprocessing.PREPROCESSING_OPTIONS)),
                    environment_id=environment_id, execution_characteristics=study.execution_characteristics(environment),
                    cublas_workspace_config=os.environ.get("CUBLAS_WORKSPACE_CONFIG"),
                    package_source_scheme=study_source.SCHEME, package_source_sha256=package_sources,
                    script_sha256=file_hash(__file__), source_commit=os.environ.get("PAI_SOURCE_COMMIT"),
                    checkpoint=checkpoint_evidence, input_evidence=input_evidence,
                    examples={"path": "../examples.jsonl", "sha256": file_hash(output / role / "examples.jsonl")},
                    predictions={"path": "predictions.jsonl", "sha256": file_hash(folder / "predictions.jsonl")},
                    batch_records={"path": "batches.jsonl", "sha256": file_hash(folder / "batches.jsonl")},
                    hidden_states={"path": "hidden.npy", "sha256": file_hash(folder / "hidden.npy"),
                                   "content": "final hidden state at the last position, float16, one row per example"}
                    if args.save_hidden else None,
                    limitations=["Development data only; not a held-out result.",
                                 "Batched scoring: not the Part 1 unpadded batch-one treatment.",
                                 "Single-pass descriptive timings after a three-batch warm-up."], **summary)
                write_json(folder / "run.json", manifest)  # completion marker last
                job["completed_passes"].append(run_id)
        if args.precision == "int8":
            batched.set_int8_threshold(STUDY_INT8_THRESHOLD)
        require(runner.environment()[1] == environment_id, "Environment changed during inference")
        require(study_source.sources() == package_sources, "Package source changed during inference")
        require(tokenizer_audit.verify_assets(args.assets)[1] == asset_hashes, "Tokenizer assets changed")
        job.pop("current", None)
        job.update(status="complete", stage="complete", completed_at_utc=datetime.now(timezone.utc).isoformat())
        write_json(output / "execution.json", job)
        return job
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
    parser.add_argument("--precision", choices=PRECISIONS, required=True)
    parser.add_argument("--roles", nargs="+", default=list(ROLES))
    parser.add_argument("--passes", nargs="+", required=True, help="threshold:max_pad:seed, e.g. 6.0:1024:0 or none:0:0")
    parser.add_argument("--token-budget", type=int, default=16384)
    parser.add_argument("--max-rows", type=int, default=1024)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--limit", type=int, default=0, help="score only the first N rows of each role (smoke test)")
    parser.add_argument("--save-hidden", action="store_true",
                        help="also save the final hidden state at the last position of every row (hidden.npy)")
    args = parser.parse_args(argv)
    try:
        result = run(args)
    except Exception as error:
        print("Batched scoring did not complete (%s: %s). Inspect execution.json; partial outputs are preserved."
              % (type(error).__name__, error), file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "precision": args.precision, "passes": len(result["completed_passes"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
