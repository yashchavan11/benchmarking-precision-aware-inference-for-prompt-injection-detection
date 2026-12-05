"""Integrated cost of the batched cascade on development rows (Part 2, D-016 and D-017).

Cascade mode holds both models in one process: the low model (INT8, with the chosen
outlier threshold) scores every row in batches; a gate selects rows, which are scored
again by FP32 in their own batches and take the FP32 decision. The gate is either the
learned gate exported by scripts/study_gate.py (gate.json, with its out-of-fold score
thresholds) or, as the confidence baseline, a band around the low model's operating
threshold. Every part is timed in the same process, for several trials, next to
always-FP32 and always-low on the same rows:

    cascade time = low pass over all rows + gate (features, scoring, selection)
                   + FP32 pass over the escalated rows

The high model is strict FP32 (TF32 disabled) unless --high-tf32 is given, in which case
TF32 is enabled only while the FP32 model runs, and "FP32" in that record means FP32 with
TF32 enabled, both for the escalations and for the always-high reference.

Single mode times one model alone (FP16, FP32, FP32 with TF32 enabled, or INT8) on the
same rows and batches, for the other rows of the results table.

By default only development rows can be measured: the guarded loader refuses every
held-out role, and the low model's operating threshold, the gate and the bands are inputs
taken from development evidence (RES-018, RES-019). Nothing is selected here. Batching,
padding and pooling are those of score_batched.py.

With --freeze and --freeze-sha the script runs the frozen configuration of D-019: every
setting is taken from the freeze record. One of two further flags is then required.
--rehearsal-role ROLE runs it on a development role and does not open Test-B.
--release-test-b runs the single Test-B release; Test-B is read only through
scripts/heldout.py, after the freeze, the launcher, the environment, the assets, the
software versions and the GPU have been checked. The two flags exclude each other, and
neither has a default. A frozen run saves its per-row scores before it checks anything
about them and records a failed check instead of stopping, so that a scored population
always leaves analysable scores.

Run on a GPU node, one mode per fresh process. Never run on a login node.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import analyze_development_headroom as headroom  # noqa: E402
from scripts import score_batched  # noqa: E402

PURPOSE = "part2_cascade_cost_measurement"
SINGLE = ("fp32", "fp16", "int8", "fp32-tf32")
CHECK_BANDS = (0.0, 1.0e9)  # no escalation must equal always-low; full escalation must equal always-FP32
PINNED_VERSIONS = {"torch": "2.9.1", "transformers": "4.57.1", "tokenizers": "0.22.2", "bitsandbytes": "0.48.2", "accelerate": "1.11.0"}
TF32_OVERRIDES = ("TORCH_ALLOW_TF32_CUBLAS_OVERRIDE", "NVIDIA_TF32_OVERRIDE")  # either would change TF32 below the flags this script sets


class CostError(ValueError):
    """Raised by this script with fixed, text-free messages."""


class TF32:
    """Runs a model's forward with TF32 matrix multiplication enabled and restores the strict setting afterwards."""
    def __init__(self, model):
        self.model, self.torch = model, model.torch

    def sync(self):
        self.model.sync()

    def forward(self, rows):
        backends = self.torch.backends
        backends.cuda.matmul.allow_tf32 = backends.cudnn.allow_tf32 = True
        try:
            return self.model.forward(rows)
        finally:
            backends.cuda.matmul.allow_tf32 = backends.cudnn.allow_tf32 = False


def gate_scores(gate, margins, tokens, truncated, center_logit, hidden=None):
    """Scores of the learned gate exported by scripts/study_gate.py; a row is escalated when its score reaches the threshold."""
    import numpy as np
    from scripts.study_gate import base_features
    x = base_features(margins, tokens, truncated, center_logit)
    if gate["hidden_pca"] is not None:
        pca = gate["hidden_pca"]
        x = np.column_stack([x, ((np.asarray(hidden, dtype=float) - np.asarray(pca["mean"])) / np.asarray(pca["scale"]))
                             @ np.asarray(pca["components"]).T])
    return gate["intercept"] + ((x - np.asarray(gate["mean"])) / np.asarray(gate["scale"])) @ np.asarray(gate["weights"])


def timed_pass(model, tokens, ids, order_rows, token_budget, max_rows, hidden_out=None):
    """Score the given rows in planned batches. Returns margins, scores, forward seconds, wall seconds, batches."""
    start = time.perf_counter()
    if not order_rows:
        return {}, {}, 0.0, 0.0, 0
    lengths = [len(tokens[i]) for i in order_rows]
    batches = score_batched.plan_batches(lengths, [ids[i] for i in order_rows], token_budget, max_rows, 1024, "0")
    margins, scores, forward = {}, {}, 0.0
    for batch in batches:
        rows = [order_rows[j] for j in batch]
        logits, probabilities, seconds = model.forward([tokens[i] for i in rows])
        forward += seconds
        for i, pair, score in zip(rows, logits, probabilities):
            margins[i], scores[i] = pair[1] - pair[0], score
        if hidden_out is not None:
            for position, i in enumerate(rows):
                hidden_out[i] = model.last_hidden[position].numpy()
    model.sync()
    return margins, scores, forward, time.perf_counter() - start, len(batches)


def assemble(low_pred, routed, escalation_scores, escalation_margins, high_scores, high_margins, frozen):
    """Final cascade decisions, and a row-level check of the escalation pass against the same trial's full high pass.

    A routed row takes the decision of the escalation pass; every other row keeps the low decision. If escalated
    results were attached to the wrong rows, the routed rows would disagree with the full pass, which is counted here.
    """
    final, mismatched, largest = list(low_pred), 0, 0.0
    for i in routed:
        final[i] = int(escalation_scores[i] >= frozen)
        mismatched += int(final[i] != int(high_scores[i] >= frozen))
        largest = max(largest, abs(escalation_margins[i] - high_margins[i]))
    return final, mismatched, largest


def software_is_pinned(torch):
    """The Part 1 software versions, checked before any data is opened. The model loaders check them again."""
    import importlib.metadata
    try:
        versions = {name: importlib.metadata.version(name) for name in PINNED_VERSIONS}
    except importlib.metadata.PackageNotFoundError:
        return False
    versions["torch"] = versions["torch"].split("+")[0]
    return versions == PINNED_VERSIONS and torch.version.cuda == "12.6"


def apply_freeze(args, freeze, frozen_threshold):
    """Overwrite every setting with the frozen one.

    The command line can only choose among the runs the freeze names: the cascade to strict FP32, the cascade to FP32
    with TF32 enabled (--high-tf32), or one of the listed single-model policies. Returns the settings and the run's name.
    """
    s = freeze["settings"]
    batching = s["batching"]
    if s["high_model"]["threshold"] != frozen_threshold or s["high_model"]["tf32"] is not False:
        raise CostError("The freeze names another FP32 decision threshold or setting")
    if (batching["max_pad_per_row"], batching["order_seed"], batching["padding_side"], batching["pad_id"]) != (
            1024, "0", "left", score_batched.PAD_ID):
        raise CostError("The frozen batching differs from the batching this script implements")
    if args.mode == "single" and (args.precision not in s["single_model_policies"] or args.high_tf32):
        raise CostError("This single-model policy is not part of the frozen evaluation")
    run_name = "single:" + args.precision if args.mode == "single" else ("fp32_tf32" if args.high_tf32 else "strict_fp32")
    if args.mode == "cascade" and run_name not in s["cascade_runs"]:
        raise CostError("This cascade run is not part of the frozen evaluation")
    args.int8_threshold, args.low_threshold = s["low_model"]["int8_outlier_threshold"], s["low_model"]["operating_threshold"]
    args.token_budget, args.max_rows = batching["token_budget"], batching["max_rows"]
    args.gate, args.gate_name = ROOT / s["gate"]["file"], s["gate"]["name"]
    args.gate_residuals = [s["gate"]["residual_setting"]]
    args.bands = [s["baselines"]["confidence_band_logits"]]
    args.trials, args.limit = s["cost"]["trials"], 0
    return s, run_name


def decisions_quality(labels, final, reference):
    q = headroom.quality(labels, final)
    return dict(accuracy=q["accuracy"], macro_f1=q["macro_f1"], injection_recall=q["injection_recall"], fpr=q["fpr"],
                decisions_differing_from_fp32=sum(a != b for a, b in zip(final, reference)))


def memory(torch, device):
    return dict(allocated_bytes=torch.cuda.memory_allocated(device), peak_allocated_bytes=torch.cuda.max_memory_allocated(device),
                peak_reserved_bytes=torch.cuda.max_memory_reserved(device))


def median_of(trials, key):
    return statistics.median(t[key] for t in trials)


def run(args):
    from precision_benchmark import benchmark, input_data, native_evidence, study, study_source, tokenizer_audit
    from precision_benchmark.pilot_inference import TorchRunner, file_hash, verify_checkpoint, write_json
    output = Path(args.output)
    if output.exists():
        raise CostError("Output must be new")
    frozen, _ = headroom.frozen_threshold()
    freeze = settings = run_name = None
    release = bool(args.freeze) and args.release_test_b is True
    if args.freeze:
        from scripts import heldout
        if release == (args.rehearsal_role is not None):
            raise CostError("A frozen run needs exactly one of --release-test-b and --rehearsal-role")
        if not release and args.rehearsal_role not in score_batched.ROLES:
            raise CostError("A rehearsal runs on an eligible development role")
        # Everything that can refuse a frozen run is checked before any dataset file is opened.
        freeze = heldout.read_freeze(args.freeze, args.freeze_sha)
        settings, run_name = apply_freeze(args, freeze, frozen)
        if os.environ.get("CUBLAS_WORKSPACE_CONFIG") != heldout.REQUIRED_CUBLAS:
            raise CostError("The frozen evaluation requires CUBLAS_WORKSPACE_CONFIG=" + heldout.REQUIRED_CUBLAS)
        if any(name in os.environ for name in TF32_OVERRIDES):
            raise CostError("The frozen evaluation refuses an environment that overrides TF32")
        # The launcher states the hash of the script Slurm is executing; it must be the frozen launcher.
        if os.environ.get("PAI_LAUNCHER_SHA256") != freeze["launcher_sha256"]:
            raise CostError("The frozen evaluation runs only through its frozen launcher")
    elif args.release_test_b or args.rehearsal_role is not None or any(role not in score_batched.ROLES for role in args.roles):
        raise CostError("Only eligible development roles can be measured without a freeze")
    docs, _ = tokenizer_audit.verify_assets(args.assets)
    checkpoint = verify_checkpoint(args.checkpoint, args.assets)
    import torch
    device = torch.device(args.device)
    if freeze is not None:
        if not software_is_pinned(torch):
            raise CostError("The frozen evaluation requires the pinned Part 1 software versions")
        gpu = torch.cuda.get_device_properties(device).name
        if "A100" not in gpu or "80GB" not in gpu:
            raise CostError("The frozen evaluation runs on an NVIDIA A100 80GB")
    if release:
        _, population = heldout.load_test_b(args.freeze, args.freeze_sha, args.partitions, args.raw_dir)
        populations = {heldout.ROLE: population}
    else:
        roles = [args.rehearsal_role] if freeze is not None else args.roles
        populations = {role: input_data.load_development(role, args.access, study.ACCESS_SHA, args.partitions, args.raw_dir)
                       for role in roles}
    output.mkdir(parents=True)
    record = dict(schema_version=1, purpose=PURPOSE, status="incomplete", mode=args.mode, started_at_utc=datetime.now(timezone.utc).isoformat(),
                  batching=dict(token_budget=args.token_budget, max_rows=args.max_rows, policy="length-sorted, left-padded (score_batched.py)"),
                  trials=args.trials, limited_to_first_rows=args.limit or None, frozen_fp32_threshold=frozen,
                  cublas_workspace_config=os.environ.get("CUBLAS_WORKSPACE_CONFIG"), source_commit=os.environ.get("PAI_SOURCE_COMMIT"),
                  script_sha256=file_hash(__file__), package_source_sha256=study_source.sources(), checkpoint=checkpoint,
                  supporting_script_sha256={name: file_hash(ROOT / "scripts" / name) for name in (
                      "score_batched.py", "study_gate.py", "analyze_development_headroom.py")},
                  freeze=None if freeze is None else dict(sha256=args.freeze_sha, decision=freeze["decision"], run=run_name,
                                                          rehearsal_role=None if release else args.rehearsal_role,
                                                          held_out_release=release, release_pin_sha256=heldout.pin_hash(),
                                                          launcher_sha256=os.environ.get("PAI_LAUNCHER_SHA256"),
                                                          tf32_overrides_absent=True, software_versions_pinned=True), roles={})
    write_json(output / "cost.json", record)
    tokenizer, runtime = tokenizer_audit.load_native(args.assets, docs["config.json"])
    native_evidence.check_tokenizer(runtime)
    data = {}
    for role, population in populations.items():
        prepared, examples, _ = benchmark.prepare(tokenizer, population)
        if args.limit:
            prepared, examples = prepared[:args.limit], examples[:args.limit]
        data[role] = dict(ids=[key for key, _, _ in prepared], tokens=[list(row) for _, row, _ in prepared],
                          labels=[e["label"] for e in examples], truncated=[e["truncated"] for e in examples])
        # Text-free reference rows and the batch plan, recorded before any model is loaded.
        (output / f"examples-{role}.jsonl").write_text("".join(json.dumps(e, sort_keys=True) + "\n" for e in examples),
                                                      encoding="utf-8", newline="\n")
        plan = score_batched.plan_batches([len(row) for row in data[role]["tokens"]], data[role]["ids"],
                                          args.token_budget, args.max_rows, 1024, "0")
        record["roles"][role] = dict(rows=len(prepared), input_evidence=population.evidence, batches=len(plan),
                                     batch_plan_sha256=hashlib.sha256("".join(
                                         ",".join(data[role]["ids"][i] for i in batch) + "\n" for batch in plan).encode()).hexdigest())
    plans = {role: dict(record["roles"][role]) for role in data}
    write_json(output / "cost.json", record)

    def load(precision):
        runner = TorchRunner("fp32" if precision == "fp32-tf32" else precision, Path(args.checkpoint).parent, args.device)
        name = runner.environment()[0]["gpu_name"]
        if not any(part == "A100" or part.startswith("A100-") for part in name.split()):
            raise CostError("Observed GPU is outside the A100 family used for Part 1")
        model = score_batched.BatchedModel(runner)
        if freeze is not None and not model.accepts_positions:
            raise CostError("The frozen evaluation requires explicit position ids, which this model does not accept")
        return model, runner

    def set_outlier_threshold(model):
        changed = model.set_int8_threshold(args.int8_threshold)
        if changed != 196:
            raise CostError(f"Expected to set the outlier threshold on 196 quantized layers, set {changed}")
        return changed

    def warm_up(model, block):
        # Every eighth row in length order: the batches have the shapes of the real plan, at an eighth of its cost.
        rows = sorted(range(len(block["ids"])), key=lambda i: len(block["tokens"][i]))[::8]
        timed_pass(model, block["tokens"], block["ids"], rows, args.token_budget, args.max_rows)

    if args.mode == "single":
        model, runner = load(args.precision)
        if args.precision == "fp32-tf32":
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
        changed = set_outlier_threshold(model) if args.precision == "int8" else None
        record.update(precision=args.precision, int8_outlier_threshold=args.int8_threshold if args.precision == "int8" else None,
                      int8_modules_set=changed,
                      tf32_matmul=torch.backends.cuda.matmul.allow_tf32, environment=runner.environment()[0],
                      memory_after_loading=memory(torch, device))
        for role, block in data.items():
            everything = list(range(len(block["ids"])))
            warm_up(model, block)
            trials = []
            for trial in range(args.trials):
                torch.cuda.reset_peak_memory_stats(device)
                margins, scores, forward, wall, batches = timed_pass(model, block["tokens"], block["ids"], everything, args.token_budget, args.max_rows)
                trials.append(dict(trial=trial, forward_seconds=forward, wall_seconds=wall, batches=batches, **memory(torch, device)))
                if trial == 0:
                    (output / f"predictions-{role}.jsonl").write_text("".join(json.dumps(dict(
                        example_id=block["ids"][i], score=scores[i], margin=margins[i]), sort_keys=True) + "\n" for i in everything),
                        encoding="utf-8", newline="\n")
                    final = [int(scores[i] >= (args.low_threshold if args.precision == "int8" else frozen)) for i in everything]
                    saved = dict(file=f"predictions-{role}.jsonl", sha256=file_hash(output / f"predictions-{role}.jsonl"))
                    record["roles"][role] = dict(plans[role], rows=len(everything), trial_0_scores=saved, trials=trials)
                    write_json(output / "cost.json", record)
            record["roles"][role] = dict(plans[role], rows=len(everything), trial_0_scores=saved, trials=trials,
                                         median_forward_seconds=median_of(trials, "forward_seconds"),
                                         median_wall_seconds=median_of(trials, "wall_seconds"),
                                         quality_trial_0=headroom.quality(block["labels"], final))
            write_json(output / "cost.json", record)
    else:
        low, low_runner = load("int8")
        changed = set_outlier_threshold(low)
        after_low = memory(torch, device)
        high, high_runner = load("fp32")
        if args.high_tf32:
            high = TF32(high)
        center = headroom.logit(args.low_threshold)
        gate, gate_thresholds = None, {}
        if args.gate:
            gate_file = json.loads(Path(args.gate).read_bytes())
            if gate_file["low_operating_threshold"] != args.low_threshold:
                raise CostError("The gate was fitted for another low-model operating threshold")
            gate = gate_file["gates"][args.gate_name]
            gate_thresholds = {"gate<=%d" % r: gate["thresholds_from_out_of_fold_scores"][str(r)]["score_threshold"]
                               for r in args.gate_residuals}
            if settings is not None and list(gate_thresholds.values()) != [settings["gate"]["score_threshold"]]:
                raise CostError("The gate file's threshold differs from the frozen gate threshold")
            low.keep_hidden = gate["hidden_pca"] is not None
        record.update(low=dict(precision="int8", int8_outlier_threshold=args.int8_threshold, int8_modules_set=changed,
                               operating_threshold=args.low_threshold, operating_logit=center),
                      high=dict(precision="fp32", tf32_matmul=bool(args.high_tf32),
                                tf32_flag_between_forwards=bool(torch.backends.cuda.matmul.allow_tf32)),
                      bands_logits=list(args.bands), environment=high_runner.environment()[0],
                      gate=None if gate is None else dict(file_sha256=file_hash(args.gate), name=args.gate_name, features=gate["features"],
                                                          score_thresholds=gate_thresholds),
                      memory_after_loading_low=after_low, memory_after_loading_both=memory(torch, device))
        for role, block in data.items():
            ids, tokens, labels, truncated = block["ids"], block["tokens"], block["labels"], block["truncated"]
            lengths = [len(row) for row in tokens]
            everything = list(range(len(ids)))
            warm_up(low, block)
            warm_up(high, block)
            bands = sorted(set(args.bands) | (set(CHECK_BANDS) if role == "eligible_validation" else set()))
            policies = [repr(band) for band in bands] + list(gate_thresholds)
            trials, saved = [], None
            role_record = lambda entries: dict(plans[role], rows=len(everything), trial_0_scores=saved, trials=entries)
            for trial in range(args.trials):
                entry = dict(trial=trial, order="low first" if trial % 2 == 0 else "high first", bands={})

                def high_pass():
                    torch.cuda.reset_peak_memory_stats(device)
                    margins, scores, forward, wall, batches = timed_pass(high, tokens, ids, everything, args.token_budget, args.max_rows)
                    entry.update(high_forward_seconds=forward, high_wall_seconds=wall, high_batches=batches, high_memory=memory(torch, device))
                    return scores, margins

                high_scores, high_margins = high_pass() if trial % 2 else (None, None)
                torch.cuda.reset_peak_memory_stats(device)
                hidden = {} if low.keep_hidden else None
                low_margins, low_scores, forward, wall, batches = timed_pass(low, tokens, ids, everything, args.token_budget, args.max_rows, hidden)
                entry.update(low_forward_seconds=forward, low_wall_seconds=wall, low_batches=batches, low_memory=memory(torch, device))
                low_pred = [int(low_scores[i] >= args.low_threshold) for i in everything]
                escalated = {}
                for policy in policies:
                    torch.cuda.reset_peak_memory_stats(device)
                    start = time.perf_counter()
                    if policy in gate_thresholds:  # learned gate: features, score and selection are all inside the timed region
                        values = gate_scores(gate, [low_margins[i] for i in everything], lengths, truncated, center,
                                             None if hidden is None else [hidden[i] for i in everything])
                        routed = [i for i in everything if values[i] >= gate_thresholds[policy]]
                    else:
                        routed = [i for i in everything if abs(low_margins[i] - center) <= float(policy)]
                    selection = time.perf_counter() - start
                    margins, scores, forward, wall, batches = timed_pass(high, tokens, ids, routed, args.token_budget, args.max_rows)
                    escalated[policy] = (routed, scores, margins)
                    entry["bands"][policy] = dict(
                        routed=len(routed), route_rate=len(routed) / len(everything), selection_seconds=selection,
                        escalation_forward_seconds=forward, escalation_wall_seconds=wall, escalation_batches=batches,
                        cascade_forward_seconds=entry["low_forward_seconds"] + selection + forward,
                        cascade_wall_seconds=entry["low_wall_seconds"] + selection + wall, memory=memory(torch, device))
                    entry["bands"][policy]["cascade_peak_allocated_bytes"] = max(
                        entry["low_memory"]["peak_allocated_bytes"], entry["bands"][policy]["memory"]["peak_allocated_bytes"])
                if high_scores is None:
                    high_scores, high_margins = high_pass()
                high_pred = [int(high_scores[i] >= frozen) for i in everything]
                if trial == 0:
                    # Saved before anything is checked, so a scored population always leaves its scores. Per row: the low
                    # score, the full high-pass score, and for every policy that escalated the row the score the
                    # escalation pass actually returned, so the executed decisions can be analysed.
                    executed = {i: {} for i in everything}
                    for policy, (routed, scores, _) in escalated.items():
                        if policy not in {repr(band) for band in CHECK_BANDS}:
                            for i in routed:
                                executed[i][policy] = scores[i]
                    (output / f"predictions-{role}.jsonl").write_text("".join(json.dumps(dict(
                        example_id=ids[i], low_score=low_scores[i], low_margin=low_margins[i], fp32_score=high_scores[i],
                        escalated=executed[i]), sort_keys=True) + "\n" for i in everything), encoding="utf-8", newline="\n")
                    saved = dict(file=f"predictions-{role}.jsonl", sha256=file_hash(output / f"predictions-{role}.jsonl"))
                    record["roles"][role] = role_record(trials)
                    write_json(output / "cost.json", record)
                entry["always_low"] = decisions_quality(labels, low_pred, high_pred)
                entry["always_fp32"] = decisions_quality(labels, high_pred, high_pred)
                for policy, (routed, scores, margins) in escalated.items():
                    final, mismatched, largest = assemble(low_pred, routed, scores, margins, high_scores, high_margins, frozen)
                    item = entry["bands"][policy]
                    item.update(decisions_quality(labels, final, high_pred))
                    item.update(escalated_decisions_differing_from_the_full_high_pass=mismatched,
                                largest_escalated_margin_difference_from_the_full_high_pass=largest)
                    # Strict FP32 is batch-invariant to 1e-4 logits (V-063), so a larger margin difference means a wrong
                    # row mapping. A decision can still differ for a row that sits on the threshold itself: the frozen
                    # threshold equals one validation row's batch-one score (V-066). With TF32 the margin tolerance is
                    # looser, but a mapping error would still show as widespread disagreement.
                    violated = (not args.high_tf32 and largest > 1e-3) or mismatched > max(2, 0.005 * len(routed))
                    item["escalation_check_passed"] = not violated
                    # Outside a freeze this stops the job, so that dependent development work does not build on a broken
                    # cascade. A frozen run records the failure and continues: the population has been scored, the
                    # analysis works from the executed scores and reports the failed check.
                    if violated and freeze is None:
                        record["roles"][role] = role_record(trials + [entry])
                        write_json(output / "cost.json", record)
                        raise CostError(f"Escalation pass disagrees with the full high pass on routed rows ({policy}: {mismatched}, {largest})")
                    item["time_relative_to_always_fp32"] = item["cascade_forward_seconds"] / entry["high_forward_seconds"]
                    item["wall_time_relative_to_always_fp32"] = item["cascade_wall_seconds"] / entry["high_wall_seconds"]
                entry["always_low_time_relative_to_always_fp32"] = entry["low_forward_seconds"] / entry["high_forward_seconds"]
                if role == "eligible_validation":
                    entry["checks"] = dict(
                        no_escalation_equals_always_low=entry["bands"][repr(0.0)]["decisions_differing_from_fp32"]
                        == entry["always_low"]["decisions_differing_from_fp32"] and entry["bands"][repr(0.0)]["routed"] <= 1,
                        full_escalation_equals_always_fp32=entry["bands"][repr(1.0e9)]["decisions_differing_from_fp32"] == 0
                        and entry["bands"][repr(1.0e9)]["routed"] == len(everything))
                    if not all(entry["checks"].values()):  # stop: a dependent job must not start on a broken cascade
                        record["roles"][role] = role_record(trials + [entry])
                        write_json(output / "cost.json", record)
                        raise CostError("Cascade consistency check failed: %s" % entry["checks"])
                trials.append(entry)
                record["roles"][role] = role_record(trials)
                write_json(output / "cost.json", record)
            summary = dict(always_fp32_forward_seconds=median_of(trials, "high_forward_seconds"),
                           always_low_forward_seconds=median_of(trials, "low_forward_seconds"),
                           always_low_time_relative_to_always_fp32=median_of(trials, "always_low_time_relative_to_always_fp32"), bands={})
            for policy in policies:
                items = [t["bands"][policy] for t in trials]
                summary["bands"][policy] = dict(
                    route_rate=statistics.median(i["route_rate"] for i in items),
                    cascade_forward_seconds=statistics.median(i["cascade_forward_seconds"] for i in items),
                    time_relative_to_always_fp32=statistics.median(i["time_relative_to_always_fp32"] for i in items),
                    wall_time_relative_to_always_fp32=statistics.median(i["wall_time_relative_to_always_fp32"] for i in items),
                    decisions_differing_from_fp32=[i["decisions_differing_from_fp32"] for i in items],
                    accuracy=[i["accuracy"] for i in items],
                    escalated_decisions_differing_from_the_full_high_pass=[i["escalated_decisions_differing_from_the_full_high_pass"] for i in items],
                    cascade_peak_allocated_bytes=max(i["cascade_peak_allocated_bytes"] for i in items))
            record["roles"][role]["summary"] = summary
            record["roles"][role]["escalation_checks_passed"] = all(
                t["bands"][policy]["escalation_check_passed"] for t in trials for policy in policies)
            write_json(output / "cost.json", record)
    if study_source.sources() != record["package_source_sha256"]:
        raise CostError("Package source changed during the run")
    record.update(status="complete", completed_at_utc=datetime.now(timezone.utc).isoformat(),
                  position_ids_explicit=True if freeze is not None else None,
                  files={path.name: file_hash(path) for path in sorted(output.glob("*.jsonl"))})
    write_json(output / "cost.json", record)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "assets", "checkpoint", "access", "partitions", "raw-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("cascade", "single"), required=True)
    parser.add_argument("--precision", choices=SINGLE, help="single mode: the model to time")
    parser.add_argument("--int8-threshold", type=float, default=0.0, help="LLM.int8 outlier threshold of the INT8 model")
    parser.add_argument("--low-threshold", type=float, help="operating threshold of the low model (development-selected); "
                        "taken from the freeze when --freeze is given")
    parser.add_argument("--bands", type=float, nargs="*", default=[1.0, 1.5, 2.0],
                        help="confidence-baseline band widths in logits around the low model's operating threshold")
    parser.add_argument("--gate", type=Path, help="gate.json written by scripts/study_gate.py")
    parser.add_argument("--gate-name", default="learned_agreement")
    parser.add_argument("--gate-residuals", type=int, nargs="+", default=[0, 3, 10],
                        help="which out-of-fold score thresholds of the gate to measure (at most this many differing decisions)")
    parser.add_argument("--high-tf32", action="store_true", help="run the FP32 model with TF32 enabled (escalations and always-high)")
    parser.add_argument("--freeze", type=Path, help="freeze record of D-019: run the frozen configuration")
    parser.add_argument("--freeze-sha", help="SHA-256 of the freeze record")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--rehearsal-role", help="with --freeze: run the frozen configuration on this development role; Test-B is not opened")
    target.add_argument("--release-test-b", action="store_true", help="with --freeze: run the single Test-B release")
    parser.add_argument("--roles", nargs="+", default=list(score_batched.ROLES))
    parser.add_argument("--token-budget", type=int, default=16384)
    parser.add_argument("--max-rows", type=int, default=1024)
    parser.add_argument("--trials", type=int, default=4, help="an even number balances low-first and high-first trials")
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)
    if args.mode == "single" and not args.precision:
        parser.error("single mode needs --precision")
    if bool(args.freeze) != bool(args.freeze_sha):
        parser.error("--freeze and --freeze-sha go together")
    if args.freeze and args.release_test_b == (args.rehearsal_role is not None):
        parser.error("a frozen run needs exactly one of --release-test-b and --rehearsal-role")
    if args.rehearsal_role is not None and args.rehearsal_role not in score_batched.ROLES:
        parser.error("--rehearsal-role must name an eligible development role")
    if not args.freeze and (args.release_test_b or args.rehearsal_role is not None):
        parser.error("--release-test-b and --rehearsal-role need --freeze and --freeze-sha")
    if not args.freeze and (args.low_threshold is None or not math.isfinite(args.low_threshold) or not 0 < args.low_threshold < 1):
        parser.error("the low model's operating threshold must be a probability")
    try:
        result = run(args)
    except Exception as error:
        # Prompts may be in memory. Only this project's fixed messages are printed; provider messages are suppressed.
        from precision_benchmark import input_data
        own = isinstance(error, (input_data.InputError, CostError))
        print("Cost measurement did not complete (%s%s). Partial outputs are preserved." % (
            type(error).__name__, ": " + str(error) if own else ""), file=sys.stderr)
        return 2
    failed = [role for role, block in result["roles"].items() if block.get("escalation_checks_passed") is False]
    print(json.dumps({"status": result["status"], "mode": args.mode, "roles": list(result["roles"]),
                      "escalation_check_failed_and_recorded_for": failed}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
